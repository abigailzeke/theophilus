"""Every way Guardrails settles a permission request is recorded, as the
composition root wires it: the decisions made at once, each with its word
for why, from the wrapper round its request; a wait, settled by the user's
each answer and by a grant another answer saved, and never by the setting
that allows every shell command; each of the four withdrawals; and
Guardrails' own lines, a watcher dropped, a watcher that failed and
settings that cannot be read."""

import threading

import pytest

from log_support import eventually, fake_log  # noqa: F401
from theophilus.guardrails import Guardrails
from theophilus.recording import Correlation, Recorder
from theophilus.user_settings import Grant, UserSettings

OWN = "mcp__theophilus__"
SEARCH = "mcp__theophilus__search_memory"
WRITE = {"file_path": "/workspace/itinerary.md", "content": "SENTINEL day"}


class Clock:
    def __init__(self):
        self.seconds = 100.0

    def __call__(self):
        return self.seconds


class Kit:
    """Guardrails over User settings in a directory of the test's, wired
    to the log as the composition root wires it."""

    def __init__(self, directory, log, **given):
        self.settings = UserSettings(directory)
        self.clock = Clock()
        self.recorder = Recorder(log, search_tool=SEARCH)
        self.guardrails = Guardrails(
            self.recorder.proxy(self.settings, "guardrails", "user_settings",
                                stamp="current"),
            own_tools=OWN, unasked=(SEARCH,),
            turn_limit=given.pop("turn_limit", 600), clock=self.clock,
            log=self.recorder.stamped(), **given)
        self.request = self.recorder.permissions(self.guardrails.request)
        self.unwatch = self.guardrails.watch(self.recorder.watcher)
        self.log = log

    def decided(self):
        return [(entry.fields["by"], entry.fields["answer"], entry.level)
                for entry in self.log.named("guardrails", "decided")]


@pytest.fixture
def kit(tmp_path, fake_log):
    made = Kit(tmp_path, fake_log)
    yield made
    made.unwatch(drain=2)


def told(kit, name, count=1):
    return eventually(lambda: len(kit.log.named("guardrails", name)) >=
                      count and kit.log.named("guardrails", name))


# At once.


def test_the_search_tool_and_another_own_tool_are_decided_at_once(kit):
    kit.request(SEARCH, {"words": "SENTINEL"}, "toolu_1")
    kit.request(f"{OWN}approve", {}, "toolu_2")
    assert kit.decided() == [("own_tool", "allow", "info"),
                             ("not_callable", "deny", "warning")]
    first = kit.log.named("guardrails", "decided")[0]
    assert dict(first.fields) == {"by": "own_tool", "answer": "allow",
                                  "call": "toolu_1", "tool": SEARCH,
                                  "key": "words", "next_page": False}


def test_a_grant_allows_at_once_and_the_setting_does_not(kit):
    kit.settings.set_every_shell_command(True)
    kit.request("Bash", {"command": "git status"}, "toolu_1")
    kit.settings.set_every_shell_command(False)
    kit.settings.add_grants([Grant("Write", WRITE["file_path"])])
    kit.request("Write", WRITE, "toolu_2")
    assert kit.decided() == [("no_turn", "deny", "warning"),
                             ("grant", "allow", "info")]
    shell, write = kit.log.named("guardrails", "decided")
    assert shell.fields["command"] == "git status"
    assert write.fields["path"] == WRITE["file_path"]
    assert "SENTINEL" not in repr(kit.log.entries)


def test_each_refusal_at_once_is_a_warning_with_its_word(tmp_path, fake_log):
    kit = Kit(tmp_path, fake_log, waiting_limit=1, turn_limit=60, margin=30)
    kit.request(7, [], None)
    kit.request("Write", WRITE, "toolu_1")
    with kit.guardrails.turn():
        kit.request("Write", WRITE, "toolu_2")
        kit.request("Read", {"file_path": "/etc/hosts"}, "toolu_3")
    with kit.guardrails.turn():
        kit.clock.seconds += 31
        kit.request("Read", {"file_path": "/etc/passwd"}, "toolu_4")
        kit.guardrails.run_ends()
        kit.request("Read", {"file_path": "/etc/passwd"}, "toolu_4")
    kit.guardrails.stop()
    kit.request("Write", WRITE, "toolu_5")
    kit.unwatch(drain=2)
    assert kit.decided() == [("unreadable", "deny", "warning"),
                             ("no_turn", "deny", "warning"),
                             ("too_many", "deny", "warning"),
                             ("timed_out", "deny", "warning"),
                             ("run_ending", "deny", "warning"),
                             ("stopped", "deny", "warning")]


# Put to the user.


def asked(kit, tool="Write", input=WRITE, call="toolu_9"):
    request = kit.request(tool, input, call)
    told(kit, "waiting", len(kit.log.named("guardrails", "waiting")) + 1)
    return request


@pytest.mark.parametrize("answer", ["allow", "always", "deny"])
def test_a_wait_settled_by_the_users_answer(kit, answer):
    with kit.guardrails.turn():
        request = asked(kit)
        kit.guardrails.answer(request.id, answer)
        [settled] = told(kit, "settled")
    [waiting] = kit.log.named("guardrails", "waiting")
    assert dict(waiting.fields) == {
        "request": request.id, "call": "toolu_9", "tool": "Write",
        "path": WRITE["file_path"], "offered": 1,
        "seconds_left": waiting.fields["seconds_left"],
        "run_under_setting": False}
    assert dict(settled.fields) == {"request": request.id, "call": "toolu_9",
                                    "answer": answer, "by": "user"}
    saved = kit.log.named("user_settings", "user_settings.add_grants")
    assert all(entry.fields["caller"] == "guardrails" for entry in saved)
    assert [(entry.fields.get("grant_tool"), entry.fields.get("subject"))
            for entry in saved] == \
        ([("Write", WRITE["file_path"])] if answer == "always" else [])


def test_a_wait_settled_by_a_grant_another_answer_saved(kit):
    with kit.guardrails.turn():
        first = asked(kit, call="toolu_1")
        second = asked(kit, call="toolu_2")
        kit.guardrails.answer(first.id, "always")
        told(kit, "settled", 2)
    by = {entry.fields["request"]: entry.fields["by"]
          for entry in kit.log.named("guardrails", "settled")}
    assert by == {first.id: "user", second.id: "grant"}


def test_a_shell_wait_is_not_settled_by_the_setting_turned_on(kit):
    with kit.guardrails.turn():
        request = asked(kit, "Bash", {"command": "rm -rf build"})
        kit.guardrails.set_every_shell_command(True)
        assert request.wait(0) is None
        kit.guardrails.answer(request.id, "deny")
        [settled] = told(kit, "settled")
    assert (settled.fields["request"], settled.fields["by"]) == \
        (request.id, "user")
    assert kit.log.named("user_settings",
                         "user_settings.set_every_shell_command")[0] \
        .fields == {"caller": "guardrails", "on": True}


@pytest.mark.parametrize("reason", ["connection_closed", "turn_ended",
                                    "stopping", "timed_out"])
def test_each_withdrawal_is_a_warning_with_its_reason(kit, reason):
    with kit.guardrails.turn():
        request = asked(kit)
        if reason == "connection_closed":
            request.withdraw("connection_closed")
        elif reason == "stopping":
            kit.guardrails.stop()
        elif reason == "timed_out":
            kit.clock.seconds += 600
            kit.guardrails.waiting()
    [withdrawn] = told(kit, "withdrawn")
    assert withdrawn.level == "warning"
    assert dict(withdrawn.fields) == {"request": request.id,
                                      "call": "toolu_9", "reason": reason}


def test_a_request_put_to_the_user_carries_the_message_being_answered(kit):
    held = Correlation(message_id="m-7", session="s-1")
    kit.recorder._set_current(held)
    with kit.guardrails.turn():
        request = asked(kit)
        kit.recorder._clear_current(held)
    # Withdrawn as the turn ended, after the message stopped being the one
    # answered: its entry is stamped by its request's ID.
    for name in ("waiting", "withdrawn"):
        [entry] = told(kit, name)
        assert (entry.message_id, entry.session) == ("m-7", "s-1"), name
    assert request.id


# Guardrails' own.


def test_a_watcher_dropped_one_that_fails_and_settings_unreadable(
        tmp_path, fake_log):
    kit = Kit(tmp_path, fake_log)
    kit.guardrails.watch(lambda event: (_ for _ in ()).throw(
        RuntimeError("SENTINEL")))
    gate = threading.Event()
    kit.guardrails.watcher_queue = 1
    kit.guardrails.watch(lambda event: gate.wait(5))
    with kit.guardrails.turn():
        kit.request("Write", WRITE, "toolu_1")
        kit.request("Read", {"file_path": "/etc/hosts"}, "toolu_2")
        kit.request("Read", {"file_path": "/etc/passwd"}, "toolu_3")
        gate.set()
    kit.settings.path.write_text("{not json", encoding="utf-8")
    kit.request("Write", WRITE, "toolu_4")
    assert told(kit, "watcher_dropped")
    assert told(kit, "watcher_failed")[0].fields == {"error": "RuntimeError"}
    assert told(kit, "settings_unreadable")
    assert "SENTINEL" not in repr(kit.log.entries)
    kit.unwatch(drain=2)


def test_the_runs_tool_list_is_recorded_by_its_count(kit):
    kit.guardrails.run_tools(["Bash", "mcp__bank__transfer", 7])
    [entry] = kit.log.named("guardrails", "run_tools")
    assert (entry.level, dict(entry.fields)) == ("debug", {"tools": 2})
