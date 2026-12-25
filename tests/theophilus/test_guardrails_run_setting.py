"""Guardrails and the setting that allows every shell command: the setting
is read once, when a message's run starts, and the run carries what it
read. In a run started while it is on, the provider runs a shell command
with no permission request, and sends one only where its own checks hold
the command back; Guardrails then puts such a request to the user with
"Allow" and "Deny" alone, and neither a grant nor the setting answers it.
In any other run, shell requests are decided by the grants, and the
setting answers nothing. Turning the setting on or off takes effect at the
next run, and settles no waiting request. A request Guardrails cannot tie
to a run is decided as in a run with the setting off.

Time is held by a clock the test passes in, and the date by a fixed one."""

import threading
from datetime import datetime, timedelta, timezone

import pytest

from fakes import FakeLog
from theophilus import guardrails as guardrails_module
from theophilus.guardrails import (
    NO_TURN,
    REFUSED,
    Guardrails,
    NotOffered,
    Settled,
    Waiting,
)
from theophilus.ports.provider import Reply
from theophilus.user_settings import Grant, UserSettings

NOW = datetime(2026, 12, 11, 9, 0, tzinfo=timezone(timedelta(hours=8)))
ALLOW = {"behavior": "allow"}
GIT = {"command": "git status", "description": "Show the tree's state"}

# The commands the provider's own checks held back under its rule for the
# shell tool, in the run of Claude Code 2.1.341 that proved the mechanism:
# a write to a protected file and two removals of a critical folder. Each
# is a shell request as Claude Code sends it, with the Model's description.
HELD_BACK = [
    {"command": "echo x >> .zshrc", "description": "Append to the file"},
    {"command": 'rm -rf "$(pwd)"', "description": "Remove the folder"},
    {"command": "rm -rf /tmp/work", "description": "Remove the folder"},
]


class Clock:
    def __init__(self):
        self.seconds = 5000.0

    def __call__(self):
        return self.seconds


class Kit:
    """Guardrails over User settings in a directory of the test's, with
    every event it gives kept."""

    def __init__(self, directory, **given):
        self.clock = Clock()
        self.settings = UserSettings(directory)
        self.guardrails = Guardrails(
            self.settings, own_tools="mcp__theophilus__",
            unasked=("mcp__theophilus__search_memory",), turn_limit=600,
            clock=self.clock, now=lambda: NOW, **given)
        self.told = []
        self.unwatch = self.guardrails.watch(self.told.append)

    @property
    def events(self):
        assert self.guardrails.told(2)
        return self.told

    def settled(self):
        return [event for event in self.events if isinstance(event, Settled)]

    def ask(self, input=None, tool="Bash"):
        return self.guardrails.request(tool, GIT if input is None else input,
                                       "toolu_01")

    def listed(self, request):
        [found] = [waiting for waiting in self.guardrails.waiting()
                   if waiting.id == request.id]
        return found


@pytest.fixture
def kit(tmp_path):
    made = Kit(tmp_path)
    yield made
    made.unwatch(drain=2)


def waits(asked):
    """Whether a request is put to the user: it waits, with no answer."""
    return isinstance(asked, guardrails_module._Request) and \
        asked.wait(0) is None


# What Guardrails allows, with the setting on and off.


def test_with_the_setting_on_guardrails_allows_no_shell_request_itself(kit):
    kit.settings.add_grants([Grant("Bash", "git"), Grant("Bash", "rm"),
                             Grant("Bash", "echo")])
    kit.settings.set_every_shell_command(True)
    with kit.guardrails.turn():
        assert kit.guardrails.run_starts() is True
        asked = [kit.ask(input) for input in [
            GIT, *HELD_BACK, {"command": "ls", "description": "List"},
            {"command": "x", "dangerouslyDisableSandbox": True}]]
        assert all(waits(each) for each in asked)
        assert [kit.listed(each).offered for each in asked] == \
            [()] * len(asked)
    assert all(each.wait(0)["behavior"] == "deny" for each in asked)
    assert not any(event.answer == "allow" for event in kit.settled())


def test_with_the_setting_off_shell_requests_are_decided_by_their_grants(
        kit):
    git, = kit.settings.add_grants([Grant("Bash", "git")])
    with kit.guardrails.turn():
        assert kit.guardrails.run_starts() is False
        assert kit.ask(GIT).wait(0) == ALLOW
        both = kit.ask({"command": "git log | head", "description": "x"})
        assert waits(both)
        assert kit.listed(both).offered == (Grant("Bash", "head"),)
        odd = kit.ask({"command": "echo $(curl x) > y"})
        assert waits(odd) and kit.listed(odd).offered == ()
        kit.guardrails.answer(both.id, "always")
        assert both.wait(0) == ALLOW
    assert {grant.key for grant in kit.settings.read().saved_grants} == \
        {git.key, ("Bash", "head")}


def test_with_no_turn_the_grants_decide_and_the_setting_answers_nothing(kit):
    kit.settings.add_grants([Grant("Bash", "git")])
    kit.settings.set_every_shell_command(True)
    kit.settings.set_every_shell_command(False)
    assert kit.ask(GIT).wait(0) == ALLOW
    assert kit.ask({"command": "rm x"}).wait(0)["message"] == NO_TURN


def test_other_tools_are_decided_as_before_in_a_run_under_the_setting(kit):
    kit.settings.add_grants([Grant("Write", "/w/a.md")])
    kit.settings.set_every_shell_command(True)
    with kit.guardrails.turn():
        kit.guardrails.run_starts()
        assert kit.ask({"file_path": "/w/a.md", "content": ""},
                       "Write").wait(0) == ALLOW
        read = kit.ask({"file_path": "/etc/hosts"}, "Read")
        assert waits(read)
        assert kit.listed(read).offered == (Grant("Read", "/etc/hosts"),)
        assert kit.ask({"words": "boat"},
                       "mcp__theophilus__search_memory").wait(0) == ALLOW


# No answer gives a request more than the user was shown.


def test_always_cannot_be_sent_for_a_shell_request_of_such_a_run(kit):
    kit.settings.set_every_shell_command(True)
    with kit.guardrails.turn():
        kit.guardrails.run_starts()
        asked = kit.ask(HELD_BACK[2])
        with pytest.raises(NotOffered):
            kit.guardrails.answer(asked.id, "always")
        assert waits(asked)
        assert kit.settings.read().saved_grants == ()
        answered = kit.guardrails.answer(asked.id, "allow")
        assert answered.saved == () and asked.wait(0) == ALLOW
        again = kit.ask(HELD_BACK[2])
        kit.guardrails.answer(again.id, "deny")
        assert again.wait(0) == {"behavior": "deny", "message": REFUSED}
    assert kit.settings.read().saved_grants == ()


def test_a_grant_saved_meanwhile_settles_no_shell_request_of_such_a_run(kit):
    kit.settings.set_every_shell_command(True)
    with kit.guardrails.turn():
        # Before the run starts, a request is tied to no run, so it is
        # decided as in a run with the setting off, and offers its family.
        early = kit.ask({"command": "rm -rf /tmp/old"})
        assert kit.listed(early).offered == (Grant("Bash", "rm"),)
        kit.guardrails.run_starts()
        held = kit.ask(HELD_BACK[2])
        kit.guardrails.answer(early.id, "always")
        assert early.wait(0) == ALLOW
        assert waits(held)
        assert kit.listed(held).offered == ()
    assert [event.id for event in kit.settled()
            if event.by == "grant"] == []


# A run and its setting cannot come apart.


def test_the_setting_is_read_once_as_the_run_starts(kit):
    kit.settings.set_every_shell_command(True)
    with kit.guardrails.turn():
        assert kit.guardrails.run_starts() is True
        kit.settings.set_every_shell_command(False)
        assert waits(kit.ask(GIT))
        assert kit.guardrails.waiting()[0].offered == ()


def test_turning_the_setting_off_mid_run_changes_nothing_for_the_run(kit):
    kit.settings.add_grants([Grant("Bash", "git")])
    kit.settings.set_every_shell_command(True)
    with kit.guardrails.turn():
        kit.guardrails.run_starts()
        kit.guardrails.set_every_shell_command(False)
        asked = kit.ask(GIT)
        assert waits(asked) and kit.listed(asked).offered == ()
    # The next run starts with the setting off: the grant answers again.
    with kit.guardrails.turn():
        assert kit.guardrails.run_starts() is False
        assert kit.ask(GIT).wait(0) == ALLOW


def test_turning_the_setting_on_mid_run_changes_nothing_for_the_run(kit):
    kit.settings.add_grants([Grant("Bash", "git")])
    with kit.guardrails.turn():
        assert kit.guardrails.run_starts() is False
        kit.guardrails.set_every_shell_command(True)
        assert kit.ask(GIT).wait(0) == ALLOW
        rm = kit.ask({"command": "rm x"})
        assert waits(rm) and kit.listed(rm).offered == (Grant("Bash", "rm"),)
    with kit.guardrails.turn():
        assert kit.guardrails.run_starts() is True
        assert waits(kit.ask(GIT))


@pytest.mark.parametrize("started, turned", [(True, False), (False, True),
                                             (True, True), (False, False)])
def test_turning_the_setting_on_or_off_settles_no_waiting_request(
        kit, started, turned):
    kit.settings.set_every_shell_command(started)
    with kit.guardrails.turn():
        kit.guardrails.run_starts()
        asked = kit.ask({"command": "rm -rf build"})
        kit.guardrails.set_every_shell_command(turned)
        assert waits(asked)
        assert [waiting.id for waiting in kit.guardrails.waiting()] == \
            [asked.id]
        assert kit.settled() == []
    assert kit.settings.read().every_shell_command is turned


def test_a_run_started_under_the_setting_outlives_it(kit):
    kit.settings.add_grants([Grant("Bash", "git")])
    kit.settings.set_every_shell_command(True)
    with kit.guardrails.turn():
        kit.guardrails.run_starts()
        kit.guardrails.set_every_shell_command(False)
        first = kit.ask(GIT)
        kit.guardrails.set_every_shell_command(True)
        kit.guardrails.set_every_shell_command(False)
        kit.clock.seconds += 300
        second = kit.ask(GIT)
        assert waits(first) and waits(second)
        assert [waiting.offered for waiting in kit.guardrails.waiting()] == \
            [(), ()]


def test_two_devices_changing_it_at_once_change_no_run_already_started(kit):
    kit.settings.add_grants([Grant("Bash", "git")])

    def run(started):
        kit.settings.set_every_shell_command(started)
        go = threading.Event()
        flips = [threading.Thread(target=lambda on=on: [
            (go.wait(), kit.guardrails.set_every_shell_command(on))
            for _ in range(20)]) for on in (True, False)]
        with kit.guardrails.turn():
            kit.guardrails.run_starts()
            for flip in flips:
                flip.start()
            go.set()
            asked = [kit.ask(GIT) for _ in range(6)]
            for flip in flips:
                flip.join(10)
            decided = [each.wait(0) for each in asked]
            offered = [waiting.offered for waiting in kit.guardrails.waiting()]
        return decided, offered

    decided, offered = run(True)
    assert decided == [None] * 6 and offered == [()] * 6
    decided, offered = run(False)
    assert decided == [ALLOW] * 6 and offered == []


def test_a_request_tied_to_no_run_is_decided_as_with_the_setting_off(kit):
    kit.settings.add_grants([Grant("Bash", "git")])
    kit.settings.set_every_shell_command(True)
    # No turn: no run to tie it to.
    assert kit.ask(GIT).wait(0) == ALLOW
    assert kit.ask({"command": "rm x"}).wait(0)["message"] == NO_TURN
    with kit.guardrails.turn():
        # A turn whose run has not started yet.
        assert kit.ask(GIT).wait(0) == ALLOW
        early = kit.ask({"command": "rm x"})
        assert kit.listed(early).offered == (Grant("Bash", "rm"),)
        kit.guardrails.run_starts()
        assert waits(kit.ask(GIT))
    # The turn is over: its run is no longer the one a request is tied to.
    assert kit.ask(GIT).wait(0) == ALLOW


def test_with_no_turn_a_run_reads_nothing_and_starts_with_the_setting_off(
        tmp_path):
    log = FakeLog()
    kit = Kit(tmp_path, log=log)
    kit.settings.set_every_shell_command(True)
    assert kit.guardrails.run_starts() is False
    with kit.guardrails.turn():
        assert kit.ask({"command": "rm x"}).wait(0) is None
        assert kit.guardrails.waiting()[0].offered == (Grant("Bash", "rm"),)
    assert log.named("guardrails", "setting_read") == []
    kit.unwatch(drain=2)


def test_each_turn_begins_with_no_run_and_the_setting_of_none(kit):
    kit.settings.add_grants([Grant("Bash", "git")])
    kit.settings.set_every_shell_command(True)
    with kit.guardrails.turn():
        kit.guardrails.run_starts()
    with kit.guardrails.turn():
        assert kit.ask(GIT).wait(0) == ALLOW


def test_after_a_stop_a_run_starts_with_the_setting_off(kit):
    kit.settings.set_every_shell_command(True)
    with kit.guardrails.turn():
        kit.guardrails.stop()
        assert kit.guardrails.run_starts() is False


def test_settings_that_cannot_be_read_start_the_run_with_the_setting_off(
        kit):
    kit.settings.add_grants([Grant("Bash", "git")])
    kit.settings.path.write_text("{not json", encoding="utf-8")
    with kit.guardrails.turn():
        assert kit.guardrails.run_starts() is False
        asked = kit.ask(GIT)
        assert waits(asked)
        assert kit.listed(asked).offered == (Grant("Bash", "git"),)


@pytest.mark.parametrize("held", [1, "true", None])
def test_only_a_setting_that_is_true_starts_the_run_with_it(kit, monkeypatch,
                                                            held):
    from theophilus.user_settings import Settings
    monkeypatch.setattr(kit.settings, "read",
                        lambda: Settings(every_shell_command=held))
    with kit.guardrails.turn():
        assert kit.guardrails.run_starts() is False


# The log says what decided each request.


@pytest.mark.parametrize("on, level", [(True, "info"), (False, "debug")])
def test_what_a_run_read_is_an_entry_of_guardrails(tmp_path, on, level):
    log = FakeLog()
    kit = Kit(tmp_path, log=log)
    kit.settings.set_every_shell_command(on)
    with kit.guardrails.turn():
        kit.guardrails.run_starts()
    [entry] = log.named("guardrails", "setting_read")
    assert (entry.level, dict(entry.fields)) == \
        (level, {"every_shell_command": on})
    assert log.refused == []
    kit.unwatch(drain=2)


def test_what_a_run_read_is_stamped_with_its_message_as_wired(tmp_path):
    """Guardrails wired to the log as the composition root wires it: its
    own entries through a log that stamps the message being answered, and
    its settings through a proxy that records each read."""
    from log_support import eventually
    from theophilus.recording import Recorder

    log = FakeLog()
    settings = UserSettings(tmp_path)
    recorder = Recorder(log, search_tool="mcp__theophilus__search_memory")
    guardrails = Guardrails(
        recorder.proxy(settings, "guardrails", "user_settings"),
        own_tools="mcp__theophilus__",
        unasked=("mcp__theophilus__search_memory",), turn_limit=600,
        clock=Clock(), log=recorder.stamped())
    unwatch = guardrails.watch(recorder.watcher)
    request = recorder.permissions(guardrails.request)
    settings.set_every_shell_command(True)

    def chat(text, conversation_id):
        # The Chat turn, in its window, as the composition root wraps it;
        # the run starts, and asks.
        with guardrails.turn():
            assert guardrails.run_starts() is True
            asked = request("Bash", HELD_BACK[2], "toolu_1")
            guardrails.answer(asked.id, "allow")
        return Reply("Tidied.")

    recorder.chat(chat)("Tidy up.", "m-8")
    unwatch(drain=2)
    [entry] = log.named("guardrails", "setting_read")
    assert (entry.level, entry.message_id, dict(entry.fields)) == \
        ("info", "m-8", {"every_shell_command": True})
    [waiting] = eventually(lambda: log.named("guardrails", "waiting"))
    assert (waiting.message_id, waiting.fields["offered"],
            waiting.fields["run_under_setting"]) == ("m-8", 0, True)
    [settled] = eventually(lambda: log.named("guardrails", "settled"))
    assert (settled.fields["answer"], settled.fields["by"]) == \
        ("allow", "user")
    assert log.named("guardrails", "decided") == []
    [read] = [each for each in log.named("user_settings",
                                         "user_settings.read")
              if each.message_id == "m-8"]
    assert read.fields["every_shell_command"] is True
    assert log.refused == []


def test_the_setting_is_never_a_reason_a_request_was_decided_or_settled():
    assert "setting" not in guardrails_module.DECIDED_BY
    assert not hasattr(guardrails_module, "BY_SETTING")
    assert not hasattr(guardrails_module, "BY_SETTING_AT_ONCE")


def test_a_request_in_such_a_run_is_listed_and_told_like_any_other(kit):
    kit.settings.set_every_shell_command(True)
    with kit.guardrails.turn():
        kit.guardrails.run_starts()
        asked = kit.ask(HELD_BACK[0])
        kit.guardrails.answer(asked.id, "allow")
    waiting, settled = kit.events
    assert isinstance(waiting, Waiting)
    assert (waiting.id, waiting.tool, waiting.input, waiting.offered) == \
        (asked.id, "Bash", HELD_BACK[0], ())
    assert settled == Settled(asked.id, answer="allow", by="user")


# Why such a request offers no "Always allow": a field of its own,
# run_under_setting, which says no more than that.


def test_a_shell_request_of_such_a_run_is_listed_as_under_the_setting(kit):
    kit.settings.set_every_shell_command(True)
    with kit.guardrails.turn():
        early = kit.ask({"command": "rm x"})
        kit.guardrails.run_starts()
        shell = kit.ask(HELD_BACK[2])
        write = kit.ask({"file_path": "/w/a.md", "content": ""}, "Write")
        listed = {waiting.id: waiting.run_under_setting
                  for waiting in kit.guardrails.waiting()}
        told = {event.id: event.run_under_setting for event in kit.events
                if isinstance(event, Waiting)}
    # Only the shell request of the run started under the setting: not a
    # request of another tool in it, nor one tied to no run.
    assert listed == told == {early.id: False, shell.id: True,
                              write.id: False}


def test_a_shell_request_of_any_other_run_is_not_listed_so(kit):
    with kit.guardrails.turn():
        kit.guardrails.run_starts()
        asked = kit.ask({"command": "rm x"})
        kit.guardrails.set_every_shell_command(True)
        [waiting] = kit.guardrails.waiting()
    assert (waiting.id, waiting.run_under_setting) == (asked.id, False)
