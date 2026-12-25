"""Guardrails: the order in which a permission request is answered, what
a grant is and what it covers, what is offered, a waiting request and its
answers, its withdrawals, and its time. Time is held by a clock the test
passes in, and the date by a fixed one, so that no test waits on the real
clock or depends on the day it runs."""

import json
import re
import threading
from datetime import datetime, timedelta, timezone

import pytest

from fakes import FakeLog
from log_support import eventually
from theophilus import guardrails as guardrails_module
from theophilus.guardrails import (
    ENDED,
    NO_TURN,
    NOT_CALLABLE,
    REFUSED,
    SUBJECT_LIMIT,
    TIMED_OUT,
    TOO_MANY,
    UNREADABLE,
    WAITING_LIMIT,
    WATCHER_QUEUE,
    AlreadyAnswered,
    Guardrails,
    NotOffered,
    Settled,
    UnknownGrant,
    UnknownRequest,
    Waiting,
    Withdrawn,
    host_of,
    subjects_of,
)
from theophilus.notices import HELD
from theophilus.user_settings import FILE_NAME, Grant, UserSettings

NOW = datetime(2026, 12, 11, 9, 0, tzinfo=timezone(timedelta(hours=8)))
LIMIT = 600
OWN = "mcp__theophilus__"
SEARCH = "mcp__theophilus__search_memory"
ALLOW = {"behavior": "allow"}

BASH = {"command": "git status", "description": "Show the tree's state"}
WRITE = {"file_path": "/workspace/florence.md", "content": "Day one"}
FETCH = {"url": "https://www.trenitalia.com/en.html",
         "prompt": "What does the fare cost?"}


class Clock:
    """Seconds that go forward only when the test moves them."""

    def __init__(self):
        self.seconds = 5000.0

    def __call__(self):
        return self.seconds


class Kit:
    """Guardrails over User settings in a directory of the test's, with
    its clock, and every event it gives kept."""

    def __init__(self, directory, **given):
        self.clock = Clock()
        self.settings = UserSettings(directory)
        self.guardrails = Guardrails(
            self.settings, own_tools=OWN, unasked=(SEARCH,),
            turn_limit=LIMIT, clock=self.clock, now=lambda: NOW, **given)
        self.told = []
        self.unwatch = self.guardrails.watch(self.told.append)

    @property
    def events(self):
        """Every event told so far, once each has reached the watcher on
        its own thread."""
        assert self.guardrails.told(2)
        return self.told

    def ask(self, tool="Bash", input=None, tool_use_id="toolu_01"):
        return self.guardrails.request(tool, BASH if input is None
                                       else input, tool_use_id)

    def saved(self):
        return [grant.key for grant in self.settings.read().saved_grants]

    def file(self):
        path = self.settings.path
        return path.read_text() if path.exists() else None


@pytest.fixture
def kit(tmp_path):
    made = Kit(tmp_path)
    yield made
    made.unwatch(drain=2)


def result(asked):
    return asked.wait(0)


def is_deny(answer, message):
    return answer == {"behavior": "deny", "message": message}


# The order of the answer.


def test_the_search_tool_is_allowed_and_no_other_own_tool(kit):
    assert result(kit.ask(SEARCH, {"words": "boat"})) == ALLOW
    kit.settings.add_grants([Grant("mcp__theophilus__approve")])
    with kit.guardrails.turn():
        for name in ("mcp__theophilus__approve", "mcp__theophilus__other",
                     "mcp__theophilus__search_memory2"):
            assert is_deny(result(kit.ask(name, {})), NOT_CALLABLE)
    assert kit.guardrails.waiting() == ()
    assert kit.events == []


def test_with_the_setting_on_no_shell_request_is_allowed_by_it(kit):
    kit.settings.set_every_shell_command(True)
    shell = [{"command": command} for command in
             ("rm -rf x", "echo $(curl x) > y", "sudo a")] + \
        [{"command": "x", "dangerouslyDisableSandbox": True}]
    for input in shell:
        assert is_deny(result(kit.ask("Bash", input)), NO_TURN)
    assert is_deny(result(kit.ask("Write", WRITE)), NO_TURN)
    assert kit.events == []
    with kit.guardrails.turn():
        assert kit.guardrails.run_starts() is True
        asked = [kit.ask("Bash", input) for input in shell]
        assert [result(each) for each in asked] == [None] * len(shell)
        assert [waiting.offered for waiting in kit.guardrails.waiting()] == \
            [()] * len(shell)


def test_with_the_setting_off_a_shell_request_is_not_allowed_by_it(kit):
    kit.settings.set_every_shell_command(True)
    kit.settings.set_every_shell_command(False)
    assert is_deny(result(kit.ask("Bash", {"command": "rm x"})), NO_TURN)


@pytest.mark.parametrize("grant, tool, input", [
    (Grant("Bash", "git"), "Bash", BASH),
    (Grant("Write", "/workspace/florence.md"), "Write", WRITE),
    (Grant("Edit", "/workspace/florence.md"), "Edit",
     {"file_path": "/workspace/florence.md", "old_string": "a",
      "new_string": "b", "replace_all": False}),
    (Grant("Read", "/etc/hosts"), "Read", {"file_path": "/etc/hosts"}),
    (Grant("WebFetch", "www.trenitalia.com"), "WebFetch", FETCH),
    (Grant("WebSearch"), "WebSearch", {"query": "fares", "mode": "standard"}),
    (Grant("mcp__fares__check"), "mcp__fares__check",
     {"anything": [1, 2], "at": {"all": None}}),
], ids=lambda value: value.tool if isinstance(value, Grant) else None)
def test_a_request_a_saved_grant_covers_is_allowed_outside_a_turn(
        kit, grant, tool, input):
    kit.settings.add_grants([grant])
    assert result(kit.ask(tool, input)) == ALLOW
    assert kit.events == []


def test_outside_a_turn_a_request_no_grant_covers_is_denied_and_never_listed(
        kit):
    assert is_deny(result(kit.ask()), NO_TURN)
    assert kit.guardrails.waiting() == ()
    assert kit.events == []
    assert kit.file() is None


def test_during_a_turn_a_request_is_put_to_the_user_and_waits(kit):
    with kit.guardrails.turn():
        asked = kit.ask("Write", WRITE)
        assert asked.wait(0) is None
        [waiting] = kit.guardrails.waiting()
        assert waiting.tool == "Write"
        assert waiting.input is WRITE
        assert waiting.offered == (Grant("Write", "/workspace/florence.md"),)
        assert kit.events == [waiting]


def test_thirty_two_requests_wait_and_one_more_is_denied_and_never_listed(
        kit):
    with kit.guardrails.turn():
        asked = [kit.ask("Read", {"file_path": f"/etc/f{number}"})
                 for number in range(32)]
        assert all(each.wait(0) is None for each in asked)
        over = kit.ask("Read", {"file_path": "/etc/f32"})
        assert is_deny(result(over), TOO_MANY)
        assert len(kit.guardrails.waiting()) == 32
        kit.guardrails.answer(asked[0].id, "deny")
        assert kit.ask("Read", {"file_path": "/etc/f33"}).wait(0) is None


def test_every_request_that_may_wait_is_told_to_a_watcher_that_is_behind(
        kit):
    """Each request that waits is an event as it is raised and another as it
    is settled, one "Always allow" settling every one it covers: a watcher
    that has delivered none of them yet is not dropped, nor is a stream of
    notices closed as behind."""
    assert 2 * WAITING_LIMIT < min(WATCHER_QUEUE, HELD)
    held = threading.Event()
    heard = []
    unwatch = kit.guardrails.watch(
        lambda event: (held.wait(5), heard.append(event)))
    with kit.guardrails.turn():
        asked = [kit.ask("Bash", {"command": f"git show {number}"})
                 for number in range(WAITING_LIMIT)]
        kit.guardrails.answer(asked[0].id, "always")
        assert [result(each) for each in asked] == [ALLOW] * WAITING_LIMIT
    held.set()
    assert unwatch(drain=5)
    assert len(heard) == 2 * WAITING_LIMIT


# Answers.


def test_allow_returns_an_allow_and_saves_nothing(kit):
    with kit.guardrails.turn():
        asked = kit.ask()
        answered = kit.guardrails.answer(asked.id, "allow")
        assert result(asked) == ALLOW
        assert (answered.answer, answered.saved) == ("allow", ())
        assert kit.file() is None
        assert kit.events[-1] == Settled(asked.id, answer="allow",
                                         by="user")
        assert kit.guardrails.waiting() == ()
    # The same request asks again.
    with kit.guardrails.turn():
        assert kit.ask().wait(0) is None


def test_always_saves_exactly_the_grants_offered_and_allows(kit):
    kit.settings.add_grants([Grant("Bash", "git")])
    with kit.guardrails.turn():
        asked = kit.ask("Bash", {"command": "git add . && npm test | tee"})
        [waiting] = kit.guardrails.waiting()
        assert waiting.offered == (Grant("Bash", "npm"), Grant("Bash", "tee"))
        answered = kit.guardrails.answer(asked.id, "always")
        assert result(asked) == ALLOW
        assert [grant.key for grant in answered.saved] == [
            ("Bash", "npm"), ("Bash", "tee")]
        assert all(grant.id for grant in answered.saved)
    assert kit.saved() == [("Bash", "git"), ("Bash", "npm"), ("Bash", "tee")]
    assert result(kit.ask("Bash", {"command": "npm test; tee x"})) == ALLOW


def test_deny_refuses_and_saves_nothing(kit):
    with kit.guardrails.turn():
        asked = kit.ask()
        kit.guardrails.answer(asked.id, "deny")
        assert is_deny(result(asked), REFUSED)
    assert kit.file() is None
    assert kit.events[-1] == Settled(asked.id, answer="deny", by="user")


def test_an_id_never_given_is_refused(kit):
    with kit.guardrails.turn():
        kit.ask()
        for ident in ("0" * 32, "", None, 7):
            with pytest.raises(UnknownRequest):
                kit.guardrails.answer(ident, "allow")
    assert kit.file() is None


def test_a_second_answer_is_refused_and_saves_nothing(kit):
    with kit.guardrails.turn():
        asked = kit.ask()
        kit.guardrails.answer(asked.id, "allow")
        for answer in ("allow", "always", "deny"):
            with pytest.raises(AlreadyAnswered):
                kit.guardrails.answer(asked.id, answer)
        assert result(asked) == ALLOW
    assert kit.file() is None


def test_an_answer_after_a_withdrawal_is_refused_and_saves_nothing(kit):
    with kit.guardrails.turn():
        asked = kit.ask()
        asked.withdraw("connection_closed")
        with pytest.raises(Withdrawn):
            kit.guardrails.answer(asked.id, "always")
    assert kit.file() is None
    assert is_deny(result(asked), ENDED)


def test_always_where_it_was_not_offered_is_refused_and_the_request_waits(
        kit):
    with kit.guardrails.turn():
        asked = kit.ask("Bash", {"command": "echo $(curl x)"})
        [waiting] = kit.guardrails.waiting()
        assert waiting.offered == ()
        with pytest.raises(NotOffered):
            kit.guardrails.answer(asked.id, "always")
        assert asked.wait(0) is None
        assert kit.file() is None
        kit.guardrails.answer(asked.id, "allow")
        assert result(asked) == ALLOW
    assert kit.file() is None


def test_an_answer_that_is_not_one_of_the_three_is_refused(kit):
    with kit.guardrails.turn():
        asked = kit.ask()
        for answer in ("yes", "Allow", None):
            with pytest.raises(ValueError):
                kit.guardrails.answer(asked.id, answer)
        assert asked.wait(0) is None


def test_a_save_that_fails_leaves_the_request_waiting(kit, monkeypatch):
    def failing(grants):
        raise OSError("the disk is full")

    with kit.guardrails.turn():
        asked = kit.ask()
        monkeypatch.setattr(kit.settings, "add_grants", failing)
        with pytest.raises(OSError):
            kit.guardrails.answer(asked.id, "always")
        assert asked.wait(0) is None
        kit.guardrails.answer(asked.id, "deny")
        assert is_deny(result(asked), REFUSED)


def test_the_first_of_answers_given_at_once_settles_and_the_rest_refused(
        kit):
    with kit.guardrails.turn():
        asked = kit.ask()
        outcomes = []
        go = threading.Barrier(6)

        def answering(answer):
            go.wait(5)
            try:
                outcomes.append(kit.guardrails.answer(asked.id, answer)
                                .answer)
            except AlreadyAnswered:
                outcomes.append("refused")

        threads = [threading.Thread(target=answering, args=(answer,))
                   for answer in ("always", "deny", "allow") * 2]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(5)
    assert sorted(outcomes).count("refused") == 5
    [first] = [outcome for outcome in outcomes if outcome != "refused"]
    assert kit.saved() == ([("Bash", "git")] if first == "always" else [])


# Withdrawals.


def test_the_turns_end_withdraws_what_waits(kit):
    with kit.guardrails.turn():
        asked = kit.ask()
    assert is_deny(result(asked), ENDED)
    assert kit.events[-1] == Settled(asked.id, withdrawn="turn_ended")
    assert kit.guardrails.waiting() == ()
    with pytest.raises(Withdrawn):
        kit.guardrails.answer(asked.id, "allow")
    assert kit.file() is None


def test_a_stop_withdraws_what_waits_and_denies_what_comes_after(kit):
    with kit.guardrails.turn():
        asked = kit.ask()
        kit.guardrails.stop()
        assert is_deny(result(asked), ENDED)
        assert kit.events[-1] == Settled(asked.id, withdrawn="stopping")
        assert is_deny(result(kit.ask()), ENDED)
    assert kit.file() is None


def test_once_its_run_is_being_ended_a_turn_asks_for_nothing_more(kit):
    kit.settings.add_grants([Grant("WebSearch")])
    with kit.guardrails.turn():
        asked = kit.ask()
        kit.guardrails.run_ends()
        assert is_deny(result(asked), ENDED)
        assert kit.events[-1] == Settled(asked.id, withdrawn="run_ending")
        with pytest.raises(Withdrawn):
            kit.guardrails.answer(asked.id, "allow")
        # The same call, sent again as a new one, and what is allowed
        # unasked at any other time.
        for tool, input in (("Bash", BASH), ("WebSearch", {"query": "boat"}),
                            (SEARCH, {"words": "boat"})):
            again = kit.ask(tool, input)
            assert is_deny(result(again), ENDED)
            assert again.by == "run_ending"
        assert kit.guardrails.waiting() == ()
    assert len(kit.events) == 2
    # The next turn asks as before.
    assert result(kit.ask("WebSearch", {"query": "boat"})) == ALLOW
    with kit.guardrails.turn():
        assert result(kit.ask("WebSearch", {"query": "boat"})) == ALLOW
        assert result(kit.ask()) is None
        assert len(kit.guardrails.waiting()) == 1


def test_a_run_that_ends_outside_a_turn_ends_no_turns_requests(kit):
    kit.guardrails.run_ends()
    with kit.guardrails.turn():
        assert result(kit.ask()) is None


def test_a_closed_connection_withdraws_its_request(kit):
    with kit.guardrails.turn():
        asked = kit.ask()
        asked.withdraw("connection_closed")
        assert is_deny(result(asked), ENDED)
        assert kit.events[-1] == Settled(asked.id,
                                         withdrawn="connection_closed")
        assert kit.guardrails.waiting() == ()
        asked.withdraw("connection_closed")
        assert len([event for event in kit.events
                    if isinstance(event, Settled)]) == 1


def test_a_request_is_withdrawn_two_minutes_before_the_turns_limit(kit):
    with kit.guardrails.turn():
        kit.clock.seconds += 100
        asked = kit.ask()
        [waiting] = kit.guardrails.waiting()
        assert waiting.withdrawn_at == NOW + timedelta(seconds=380)
        assert waiting.seconds_left == 380
        kit.clock.seconds += 379.5
        assert asked.wait(0) is None
        assert kit.guardrails.waiting()[0].seconds_left == 0.5
        kit.clock.seconds += 0.5
        assert is_deny(asked.wait(0), TIMED_OUT)
        assert kit.events[-1] == Settled(asked.id, withdrawn="timed_out")
        with pytest.raises(Withdrawn):
            kit.guardrails.answer(asked.id, "allow")


def test_an_answer_past_the_time_limit_is_refused_before_it_is_polled(kit):
    with kit.guardrails.turn():
        asked = kit.ask()
        kit.clock.seconds += LIMIT
        with pytest.raises(Withdrawn):
            kit.guardrails.answer(asked.id, "always")
        assert is_deny(result(asked), TIMED_OUT)
    assert kit.file() is None


def test_a_listing_withdraws_what_is_past_its_time(kit):
    with kit.guardrails.turn():
        asked = kit.ask()
        kit.clock.seconds += LIMIT - 120
        assert kit.guardrails.waiting() == ()
        assert is_deny(result(asked), TIMED_OUT)


def test_a_request_too_late_in_the_turn_is_denied_and_never_listed(kit):
    with kit.guardrails.turn():
        kit.clock.seconds += LIMIT - 120
        assert is_deny(result(kit.ask()), TIMED_OUT)
        assert kit.guardrails.waiting() == ()
    assert kit.events == []


def test_one_turn_at_a_time(kit):
    with kit.guardrails.turn():
        with pytest.raises(RuntimeError):
            with kit.guardrails.turn():
                pass
        assert kit.ask().wait(0) is None


# What is never empty, and what never reaches Claude Code.


def test_no_deny_has_an_empty_message_or_an_id(kit):
    denies = []
    denies.append(result(kit.ask()))
    denies.append(result(kit.ask("mcp__theophilus__approve", {})))
    denies.append(result(kit.ask(None, {})))
    with kit.guardrails.turn():
        asked = [kit.ask("Read", {"file_path": f"/etc/{n}"})
                 for n in range(WAITING_LIMIT)]
        denies.append(result(kit.ask("Read", {"file_path": "/etc/x"})))
        kit.guardrails.answer(asked[0].id, "deny")
        asked[1].withdraw("connection_closed")
        kit.clock.seconds += LIMIT
        kit.guardrails.waiting()
        ids = [each.id for each in asked]
    with kit.guardrails.turn():
        late = kit.ask()
    kit.guardrails.stop()
    stopped = kit.ask()
    with pytest.raises(ValueError):
        guardrails_module.deny("")
    denies += [result(each) for each in asked] + [result(late),
                                                   result(stopped)]
    messages = {answer["message"] for answer in denies}
    assert messages == {NO_TURN, NOT_CALLABLE, UNREADABLE, TOO_MANY,
                        REFUSED, ENDED, TIMED_OUT}
    for answer in denies:
        assert answer["behavior"] == "deny" and answer["message"].strip()
        assert set(answer) == {"behavior", "message"}
        for ident in ids + [late.id]:
            assert ident not in json.dumps(answer)


def test_a_request_id_is_128_random_bits_from_secrets(kit, monkeypatch):
    sizes = []
    real = guardrails_module.secrets.token_hex

    def counted(size):
        sizes.append(size)
        return real(size)

    monkeypatch.setattr(guardrails_module.secrets, "token_hex", counted)
    with kit.guardrails.turn():
        first, second = kit.ask(), kit.ask("Write", WRITE)
    assert sizes == [16, 16]
    assert first.id != second.id
    assert all(re.fullmatch(r"[0-9a-f]{32}", each.id)
               for each in (first, second))


def test_an_id_taken_already_is_never_given_twice(tmp_path):
    given = iter(["a" * 32, "a" * 32, "b" * 32])
    kit = Kit(tmp_path, new_id=lambda: next(given))
    with kit.guardrails.turn():
        assert (kit.ask().id, kit.ask("Write", WRITE).id) == ("a" * 32,
                                                              "b" * 32)


def test_the_tool_use_id_routes_nothing(kit):
    with kit.guardrails.turn():
        first = kit.ask(tool_use_id="toolu_same")
        second = kit.ask(tool_use_id="toolu_same")
        kit.guardrails.answer(first.id, "deny")
        assert second.wait(0) is None
        assert "toolu_same" not in (first.id, second.id)


def test_a_request_that_cannot_be_read_is_denied(kit):
    with kit.guardrails.turn():
        for tool, input in ((None, {}), ("Bash", None), ("Bash", "ls"),
                            (["Bash"], {})):
            assert is_deny(result(kit.guardrails.request(tool, input)),
                           UNREADABLE)
        assert kit.guardrails.waiting() == ()


# What a grant covers, and what is offered.


def test_a_family_saved_covers_a_line_only_when_every_command_is_of_one(kit):
    kit.settings.add_grants([Grant("Bash", "git")])
    assert result(kit.ask("Bash", {"command": "git log | git status"})) \
        == ALLOW
    with kit.guardrails.turn():
        assert kit.ask("Bash", {"command": "git log | head"}).wait(0) is None
        assert kit.ask("Bash", {"command": "/usr/bin/git status"}
                       ).wait(0) is None
        assert kit.ask("Bash", {"command": "git log > out"}).wait(0) is None
        offered = [waiting.offered for waiting in kit.guardrails.waiting()]
    assert offered == [(Grant("Bash", "head"),),
                       (Grant("Bash", "/usr/bin/git"),), ()]


def test_the_known_fields_of_bash_and_no_other(kit):
    kit.settings.add_grants([Grant("Bash", "git")])
    known = {"command": "git status", "description": "Show it",
             "timeout": 120000, "run_in_background": True}
    assert result(kit.ask("Bash", known)) == ALLOW
    with kit.guardrails.turn():
        for field in ("cwd", "env"):
            asked = kit.ask("Bash", {**known, field: False})
            assert asked.wait(0) is None
        assert all(waiting.offered == ()
                   for waiting in kit.guardrails.waiting())


@pytest.mark.parametrize("tool, input", [
    ("Write", {**WRITE, "mode": "0644"}),
    ("Edit", {"file_path": "/w/a", "old_string": "a", "new_string": "b",
              "backup": True}),
    ("Read", {"file_path": "/etc/hosts", "follow": True}),
    ("WebFetch", {**FETCH, "headers": {}}),
    ("WebSearch", {"query": "x", "region": "it"}),
])
def test_a_field_the_table_does_not_know_is_covered_and_offered_nothing(
        kit, tool, input):
    assert subjects_of(tool, input) is None
    kit.settings.add_grants([Grant("Write", "/workspace/florence.md"),
                             Grant("Edit", "/w/a"),
                             Grant("Read", "/etc/hosts"),
                             Grant("WebFetch", "www.trenitalia.com"),
                             Grant("WebSearch")])
    with kit.guardrails.turn():
        assert kit.ask(tool, input).wait(0) is None
        [waiting] = kit.guardrails.waiting()
        assert waiting.offered == ()


@pytest.mark.parametrize("input", [
    {"file_path": "/etc/hosts"},
    {"file_path": "/etc/hosts", "offset": 1, "limit": 20},
    {"file_path": "/etc/a.pdf", "pages": "1-5"},
    {"file_path": "/etc/hosts", "allow_large": True},
])
def test_each_known_field_of_read_is_taken(input):
    assert subjects_of("Read", input) == (Grant("Read", input["file_path"]),)


@pytest.mark.parametrize("path", [
    "/workspace/florence.md", "/a", "/workspace/café.md",
    "/workspace/with space.md", "/workspace/.hidden",
    "/workspace/a..b",
])
def test_an_absolute_normalised_path_is_offered(path):
    assert subjects_of("Write", {"file_path": path, "content": ""}) == \
        (Grant("Write", path),)


@pytest.mark.parametrize("path", [
    "workspace/florence.md", "./florence.md", "/workspace/./florence.md",
    "/workspace/../home/.bashrc", "/workspace//florence.md",
    "//workspace/florence.md", "/workspace/", "/", "", "~/florence.md",
    "/workspace/a\nb", "/workspace/a‮b", "/workspace/\ud800",
    "/" + "a" * SUBJECT_LIMIT, 7, None,
])
def test_a_path_that_is_not_absolute_and_normalised_is_offered_nothing(
        path):
    for tool in ("Write", "Edit", "Read"):
        assert subjects_of(tool, {"file_path": path}) is None


def test_a_path_at_the_limit_is_offered():
    path = "/" + "a" * (SUBJECT_LIMIT - 1)
    assert subjects_of("Read", {"file_path": path}) == (Grant("Read", path),)


def test_write_and_edit_grants_are_their_own(kit):
    kit.settings.add_grants([Grant("Write", "/workspace/florence.md")])
    edit = {"file_path": "/workspace/florence.md", "old_string": "a",
            "new_string": "b"}
    with kit.guardrails.turn():
        assert kit.ask("Edit", edit).wait(0) is None
        assert kit.ask("Read", {"file_path": "/workspace/florence.md"}
                       ).wait(0) is None


@pytest.mark.parametrize("url, host", [
    ("https://www.trenitalia.com/en.html", "www.trenitalia.com"),
    ("http://example.com", "example.com"),
    ("HTTPS://Example.COM./a?b#c", "example.com"),
    ("https://example.com:8443/x", "example.com"),
    ("https://xn--caf-dma.example/", "xn--caf-dma.example"),
    ("https://1.2.3.example/", "1.2.3.example"),
])
def test_a_url_gives_its_host(url, host):
    assert host_of(url) == host
    assert subjects_of("WebFetch", {"url": url, "prompt": "x"}) == \
        (Grant("WebFetch", host),)


@pytest.mark.parametrize("url", [
    "ftp://example.com/", "file:///etc/passwd", "example.com",
    "http:example.com", "https:/example.com", "https:///example.com",
    "https://user@example.com/", "https://user:pw@example.com/",
    "https://example.com\\@evil.example/", "https://ex\\ample.com/",
    "https://127.0.0.1/", "https://[::1]/", "https://0x7f.1/",
    "https://2130706433/", "https://10.0.0.1:8080/",
    "https://café.example/", "https://ex%61mple.com/",
    "https://exa mple.com/", "https://example.com/a b",
    "https://exa\tmple.com/", "https://example.com/\x00",
    "https://ex​ample.com/", "https://a..b/", "https://-a.example/",
    "https://a_b.example/", "https://example.com:99999/",
    "https://example.com:8a/", "https://" + "a" * 600 + ".com/",
    "https://", None, 7,
])
def test_a_url_that_names_no_plain_host_is_offered_nothing(url):
    assert host_of(url) is None
    assert subjects_of("WebFetch", {"url": url, "prompt": "x"}) is None


def test_a_host_saved_covers_every_path_and_query_on_it(kit):
    kit.settings.add_grants([Grant("WebFetch", "example.com")])
    for url in ("https://example.com/", "http://EXAMPLE.com/a?q=1",
                "https://example.com.:443/b"):
        assert result(kit.ask("WebFetch", {"url": url, "prompt": "x"})) == \
            ALLOW
    with kit.guardrails.turn():
        assert kit.ask("WebFetch", {"url": "https://www.example.com/",
                                    "prompt": "x"}).wait(0) is None


def test_an_mcp_tool_in_the_runs_tool_list_is_offered_the_tool(kit):
    with kit.guardrails.turn():
        kit.guardrails.run_tools(["Bash", "mcp__fares__check"])
        kit.ask("mcp__fares__check", {"route": "Pisa"})
        [waiting] = kit.guardrails.waiting()
        assert waiting.offered == (Grant("mcp__fares__check"),)


def test_an_mcp_tool_not_in_the_runs_tool_list_is_offered_no_always(kit):
    with kit.guardrails.turn():
        kit.guardrails.run_tools(["Bash", "mcp__fares__check"])
        asked = kit.ask("mcp__bank__transfer", {"to": "x"})
        [waiting] = kit.guardrails.waiting()
        assert waiting.offered == ()
        with pytest.raises(NotOffered):
            kit.guardrails.answer(asked.id, "always")
    assert kit.file() is None


def test_the_runs_tool_list_belongs_to_its_turn(kit):
    with kit.guardrails.turn():
        kit.guardrails.run_tools(["mcp__fares__check"])
    with kit.guardrails.turn():
        kit.ask("mcp__fares__check", {})
        assert kit.guardrails.waiting()[0].offered == ()


def test_a_tool_list_given_between_turns_is_no_turns(kit):
    kit.guardrails.run_tools(["mcp__fares__check"])
    with kit.guardrails.turn():
        kit.ask("mcp__fares__check", {})
        assert kit.guardrails.waiting()[0].offered == ()


@pytest.mark.parametrize("name", [
    "mcp__fares__*", "mcp__*__check", "mcp__fares__chеck",
    "mcp__fares", "mcp____check", "mcp__fa res__check",
    "mcp__fares__" + "a" * SUBJECT_LIMIT,
])
def test_an_mcp_name_that_could_read_as_more_is_offered_nothing(kit, name):
    with kit.guardrails.turn():
        kit.guardrails.run_tools([name])
        kit.ask(name, {})
        assert kit.guardrails.waiting()[0].offered == ()


def test_web_search_is_offered_the_tool(kit):
    with kit.guardrails.turn():
        kit.ask("WebSearch", {"query": "fares", "mode": "standard",
                              "allowed_domains": ["trenitalia.com"]})
        assert kit.guardrails.waiting()[0].offered == (Grant("WebSearch"),)


def test_a_tool_the_table_does_not_name_is_offered_nothing(kit):
    with kit.guardrails.turn():
        for tool in ("Agent", "Glob", "NotebookEdit", "bash"):
            kit.ask(tool, {})
        assert all(waiting.offered == ()
                   for waiting in kit.guardrails.waiting())


@pytest.mark.parametrize("command", [
    "git\x7f status", "git status \ud800", "a" * (SUBJECT_LIMIT + 1),
    "gît status",
])
def test_a_family_that_cannot_be_shown_is_offered_nothing(kit, command):
    with kit.guardrails.turn():
        kit.ask("Bash", {"command": command})
        assert kit.guardrails.waiting()[0].offered == ()


def test_the_subject_saved_is_the_subject_shown(kit):
    with kit.guardrails.turn():
        asked = kit.ask("Write", {"file_path": "/workspace/Café.md",
                                  "content": ""})
        [waiting] = kit.guardrails.waiting()
        kit.guardrails.answer(asked.id, "always")
    assert kit.saved() == [("Write", "/workspace/Café.md")]
    assert waiting.offered[0].subject == "/workspace/Café.md"


def test_settings_that_cannot_be_read_cover_nothing_and_the_user_is_asked(
        kit):
    kit.guardrails.log = FakeLog()
    kit.settings.path.write_text("{not json", encoding="utf-8")
    with kit.guardrails.turn():
        assert kit.ask().wait(0) is None
    assert is_deny(result(kit.ask()), NO_TURN)
    assert ("guardrails", "settings_unreadable") in kit.guardrails.log.names()


# The watchers.


def test_a_watcher_is_told_each_wait_and_each_settling_in_order(kit):
    with kit.guardrails.turn():
        first = kit.ask()
        second = kit.ask("Write", WRITE)
        kit.guardrails.answer(second.id, "allow")
    assert [type(event) for event in kit.events] == [Waiting, Waiting,
                                                     Settled, Settled]
    assert [event.id for event in kit.events] == [first.id, second.id,
                                                  second.id, first.id]
    assert kit.events[3] == Settled(first.id, withdrawn="turn_ended")


def test_a_watcher_stopped_is_told_nothing_more_and_one_that_fails_is_logged(
        kit):
    kit.guardrails.log = FakeLog()
    told = []
    unwatch = kit.guardrails.watch(told.append)

    def failing(event):
        raise RuntimeError("/secret/path")

    kit.guardrails.watch(failing)
    with kit.guardrails.turn():
        kit.ask()
        assert unwatch(drain=2) is True
        kit.ask("Write", WRITE)
    assert len(told) == 1
    assert len(kit.events) == 4
    failed = eventually(lambda: kit.guardrails.log.named("guardrails",
                                                          "watcher_failed"))
    assert failed[0].fields["error"] == "RuntimeError"
    assert "/secret/path" not in repr(kit.guardrails.log.entries)


def test_grants_are_listed_and_removed_through_it(kit):
    git, = kit.settings.add_grants([Grant("Bash", "git")])
    assert kit.guardrails.grants() == (git,)
    kit.guardrails.remove_grant(git.id)
    assert kit.guardrails.grants() == ()
    with pytest.raises(UnknownGrant):
        kit.guardrails.remove_grant(git.id)
    kit.guardrails.set_every_shell_command(True)
    assert kit.guardrails.every_shell_command() is True


def test_each_tool_called_unasked_must_be_one_of_the_tool_servers(tmp_path):
    with pytest.raises(ValueError):
        Guardrails(UserSettings(tmp_path), own_tools="mcp__theophilus__",
                   unasked=("mcp__other__search_memory",), turn_limit=1)


def test_nothing_is_written_to_the_settings_but_by_always(kit):
    with kit.guardrails.turn():
        for answer in ("allow", "deny"):
            kit.guardrails.answer(kit.ask().id, answer)
        kit.ask("Write", WRITE).withdraw("connection_closed")
        kit.ask()
    assert not (kit.settings.path.parent / FILE_NAME).exists()
