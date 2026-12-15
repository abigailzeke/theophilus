"""Guardrails (docs/theophilus.md, 8.1): localhost offered nothing for the web
fetch tool; a queue and a thread for each watcher, so that one that blocks
holds nothing else; every request denied after a stop;
dangerouslyDisableSandbox read as absent when false; and a waiting request
allowed at once by the grant another answer saved. Turning the setting that
allows every shell command on or off settles no waiting request
(docs/theophilus.md, 8.1). Time is held by a clock the test passes in, and the
date by a fixed one."""

import threading
import time
from datetime import datetime, timedelta, timezone

import pytest

from fakes import FakeLog
from log_support import eventually
from theophilus.guardrails import (
    ENDED,
    Guardrails,
    Settled,
    Waiting,
    host_of,
    subjects_of,
)
from theophilus.user_settings import Grant, UserSettings

NOW = datetime(2026, 12, 11, 9, 0, tzinfo=timezone(timedelta(hours=8)))
ALLOW = {"behavior": "allow"}
GIT = {"command": "git status", "description": "Show the tree's state"}


class Kit:
    def __init__(self, directory, **given):
        self.settings = UserSettings(directory)
        self.guardrails = Guardrails(
            self.settings, own_tools="mcp__theophilus__",
            search_tool="mcp__theophilus__search_memory", turn_limit=600,
            clock=lambda: 5000.0, now=lambda: NOW, **given)
        self.told = []
        self.unwatch = self.guardrails.watch(self.told.append)

    @property
    def events(self):
        assert self.guardrails.told(2)
        return self.told

    def ask(self, tool="Bash", input=None):
        return self.guardrails.request(tool, GIT if input is None else input,
                                       "toolu_01")


@pytest.fixture
def kit(tmp_path):
    made = Kit(tmp_path)
    yield made
    made.unwatch(drain=2)


def within(seconds, call, *args):
    """Runs call on a thread of its own, and gives whether it returned
    within seconds, and what it gave."""
    given = []
    thread = threading.Thread(target=lambda: given.append(call(*args)),
                              daemon=True)
    thread.start()
    thread.join(seconds)
    return (not thread.is_alive()), given


# localhost.


@pytest.mark.parametrize("url", [
    "http://localhost:8642/api/messages", "https://localhost/",
    "http://LOCALHOST./x", "https://app.localhost/", "https://a.b.localhost",
])
def test_localhost_and_a_host_under_it_are_offered_nothing(url):
    assert host_of(url) is None
    assert subjects_of("WebFetch", {"url": url, "prompt": "x"}) is None


@pytest.mark.parametrize("url, host", [
    ("https://localhost.example.com/", "localhost.example.com"),
    ("https://mylocalhost/", "mylocalhost"),
    ("https://localhosts.example/", "localhosts.example"),
])
def test_a_host_that_only_holds_the_word_is_its_own(url, host):
    assert host_of(url) == host


def test_a_saved_localhost_grant_covers_nothing(kit):
    kit.settings.save_grants([{"id": "0" * 32, "tool": "WebFetch",
                               "host": "localhost"}])
    with kit.guardrails.turn():
        asked = kit.ask("WebFetch", {"url": "http://localhost:8642/",
                                     "prompt": "x"})
        assert asked.wait(0) is None
        assert kit.guardrails.waiting()[0].offered == ()


# A queue and a thread for each watcher.


def test_a_watcher_that_blocks_holds_nothing_else(kit):
    blocked = threading.Event()
    release = threading.Event()

    def stuck(event):
        blocked.set()
        release.wait(5)

    unwatch = kit.guardrails.watch(stuck)
    try:
        with kit.guardrails.turn():
            first = kit.ask()
            assert blocked.wait(2)
            # A request, a listing and an answer.
            done, [second] = within(0.5, kit.ask, "Write", {
                "file_path": "/w/a.md", "content": ""})
            assert done
            done, [listed] = within(0.5, kit.guardrails.waiting)
            assert done and [one.id for one in listed] == [first.id,
                                                           second.id]
            done, _ = within(0.5, kit.guardrails.answer, first.id, "deny")
            assert done
            # The permission tool's wait, and a closed connection.
            done, [answer] = within(0.5, second.wait, 0)
            assert done and answer is None
            done, _ = within(0.5, second.withdraw, "connection_closed")
            assert done
            third = kit.ask("Write", {"file_path": "/w/b.md", "content": ""})
        # The turn's end got here, and now a stop.
        done, _ = within(0.5, kit.guardrails.stop)
        assert done
        assert third.wait(0) == {"behavior": "deny", "message": ENDED}
        # The other watcher was told everything meanwhile.
        for _ in range(200):
            if len(kit.told) >= 6:
                break
            time.sleep(0.01)
        assert len(kit.told) == 6
        assert kit.guardrails.told(0.2) is False
    finally:
        release.set()
        unwatch(drain=2)


def test_each_watcher_is_told_in_order_on_its_own_thread(kit):
    threads = []
    second = []

    def noting(event):
        threads.append(threading.current_thread())
        second.append(event)

    kit.guardrails.watch(noting)
    with kit.guardrails.turn():
        asked = [kit.ask("Read", {"file_path": f"/etc/{n}"})
                 for n in range(5)]
        for each in asked[::2]:
            kit.guardrails.answer(each.id, "allow")
    assert kit.events == second
    assert [type(event) for event in second] == [Waiting] * 5 + \
        [Settled] * 5
    assert threading.current_thread() not in threads
    assert len(set(threads)) == 1


def test_a_watcher_whose_queue_fills_is_dropped_and_the_rest_go_on(
        tmp_path):
    # The kit's own watcher keeps the default queue, which the seven events
    # here cannot fill, however late its thread runs; the stuck watcher,
    # watched after, holds four. With four for both, the kit's own was
    # dropped too whenever its thread did not run during the five requests.
    kit = Kit(tmp_path)
    kit.guardrails.log = FakeLog()
    kit.guardrails.watcher_queue = 4
    blocked = threading.Event()
    release = threading.Event()
    stuck_told = []

    def stuck(event):
        stuck_told.append(event)
        blocked.set()
        release.wait(5)

    unwatch = kit.guardrails.watch(stuck)
    with kit.guardrails.turn():
        first = kit.ask()
        assert blocked.wait(2)
        # One event in flight, four queued, and the sixth drops it.
        for number in range(5):
            kit.ask("Read", {"file_path": f"/etc/{number}"})
        assert len(kit.events) == 6
        assert kit.guardrails.log.names().count(
            ("guardrails", "watcher_dropped")) == 1
        kit.guardrails.answer(first.id, "allow")
        assert len(kit.events) == 7
    release.set()
    assert unwatch(drain=2) is True
    assert stuck_told == [kit.told[0]]
    assert kit.guardrails.told(1) is True


def test_unwatch_with_a_drain_gives_what_was_queued_and_ends(kit):
    gate = threading.Event()
    told = []

    def slow(event):
        gate.wait(5)
        told.append(event)

    unwatch = kit.guardrails.watch(slow)
    with kit.guardrails.turn():
        kit.ask()
        kit.ask("Write", {"file_path": "/w/a.md", "content": ""})
        assert unwatch(drain=0.1) is False
        gate.set()
        assert unwatch(drain=2) is True
        kit.ask("Read", {"file_path": "/etc/hosts"})
    assert [type(event) for event in told] == [Waiting, Waiting]


def test_a_watcher_that_fails_goes_on_being_told(kit):
    kit.guardrails.log = FakeLog()
    told = []

    def failing(event):
        told.append(event)
        raise RuntimeError("/secret/path")

    kit.guardrails.watch(failing)
    with kit.guardrails.turn():
        kit.ask()
    assert len(kit.events) == 2
    assert len(told) == 2
    failed = eventually(lambda: len(kit.guardrails.log.entries) >= 2 and
                        kit.guardrails.log.named("guardrails",
                                                 "watcher_failed"))
    assert [entry.fields["error"] for entry in failed] == ["RuntimeError"] * 2
    assert "/secret/path" not in repr(kit.guardrails.log.entries)


# After a stop.


@pytest.mark.parametrize("tool, input", [
    ("Bash", GIT), ("mcp__theophilus__search_memory", {"words": "boat"}),
    ("WebSearch", {"query": "fares"}), (None, None),
])
def test_after_a_stop_every_request_is_denied(kit, tool, input):
    kit.settings.add_grants([Grant("Bash", "git"), Grant("WebSearch")])
    kit.settings.set_every_shell_command(True)
    kit.guardrails.stop()
    assert kit.guardrails.request(tool, input).wait(0) == \
        {"behavior": "deny", "message": ENDED}


# dangerouslyDisableSandbox.


def test_a_shell_request_with_the_sandbox_kept_reads_as_one_without_it(kit):
    kit.settings.add_grants([Grant("Bash", "git")])
    asked = kit.ask("Bash", {**GIT, "dangerouslyDisableSandbox": False})
    assert asked.wait(0) == ALLOW
    assert subjects_of("Bash", {"command": "npm test",
                                "dangerouslyDisableSandbox": False}) == \
        (Grant("Bash", "npm"),)


@pytest.mark.parametrize("value", [True, "false", 0, None, [], {}])
def test_a_shell_request_with_the_sandbox_not_kept_is_covered_by_nothing(
        kit, value):
    kit.settings.add_grants([Grant("Bash", "git")])
    with kit.guardrails.turn():
        asked = kit.ask("Bash", {**GIT, "dangerouslyDisableSandbox": value})
        assert asked.wait(0) is None
        assert kit.guardrails.waiting()[0].offered == ()


def test_the_sandbox_field_is_read_for_bash_alone():
    assert subjects_of("Write", {"file_path": "/w/a", "content": "",
                                 "dangerouslyDisableSandbox": False}) is None


# A request allowed by the grant another answer saved.


def test_always_allows_every_other_request_its_grants_now_cover(kit):
    with kit.guardrails.turn():
        first = kit.ask("Read", {"file_path": "/etc/hosts"})
        same = kit.ask("Read", {"file_path": "/etc/hosts", "offset": 5})
        other = kit.ask("Read", {"file_path": "/etc/passwd"})
        write = kit.ask("Write", {"file_path": "/etc/hosts", "content": ""})
        kit.guardrails.answer(first.id, "always")
        assert first.wait(0) == ALLOW
        assert same.wait(0) == ALLOW
        assert other.wait(0) is None and write.wait(0) is None
        assert [waiting.id for waiting in kit.guardrails.waiting()] == \
            [other.id, write.id]
        settled = [event for event in kit.events
                   if isinstance(event, Settled)]
    assert settled[:2] == [Settled(first.id, answer="always", by="user"),
                           Settled(same.id, answer="allow", by="grant")]


def test_a_line_is_allowed_by_grants_only_when_all_its_families_are_saved(
        kit):
    with kit.guardrails.turn():
        git = kit.ask("Bash", {"command": "git status"})
        both = kit.ask("Bash", {"command": "git log | head"})
        again = kit.ask("Bash", {"command": "git diff && git status"})
        kit.guardrails.answer(git.id, "always")
        assert again.wait(0) == ALLOW
        assert both.wait(0) is None
        head = kit.ask("Bash", {"command": "head -n 1 x"})
        kit.guardrails.answer(head.id, "always")
        assert both.wait(0) == ALLOW
    assert {event.id: event.by for event in kit.events
            if isinstance(event, Settled)} == {
        git.id: "user", again.id: "grant", head.id: "user", both.id: "grant"}


def test_allow_and_deny_settle_nothing_else(kit):
    with kit.guardrails.turn():
        first = kit.ask("Read", {"file_path": "/etc/hosts"})
        same = kit.ask("Read", {"file_path": "/etc/hosts"})
        kit.guardrails.answer(first.id, "allow")
        assert same.wait(0) is None
        third = kit.ask("Read", {"file_path": "/etc/hosts"})
        kit.guardrails.answer(same.id, "deny")
        assert third.wait(0) is None


def test_an_mcp_grant_saved_allows_the_same_tool_waiting(kit):
    with kit.guardrails.turn():
        kit.guardrails.run_tools(["mcp__fares__check"])
        first = kit.ask("mcp__fares__check", {"route": "Pisa"})
        second = kit.ask("mcp__fares__check", {"route": "Siena"})
        kit.guardrails.answer(first.id, "always")
        assert second.wait(0) == ALLOW


# The setting turned on or off, while a request waits.


def test_turning_the_setting_on_settles_no_shell_request_waiting(kit):
    with kit.guardrails.turn():
        plain = kit.ask("Bash", GIT)
        odd = kit.ask("Bash", {"command": "echo $(curl x) > y"})
        write = kit.ask("Write", {"file_path": "/w/a.md", "content": ""})
        kit.guardrails.set_every_shell_command(True)
        assert plain.wait(0) is None and odd.wait(0) is None
        assert write.wait(0) is None
        assert [waiting.id for waiting in kit.guardrails.waiting()] == \
            [plain.id, odd.id, write.id]
        assert [event for event in kit.events
                if isinstance(event, Settled)] == []
    assert kit.settings.read().every_shell_command is True


def test_turning_the_setting_off_settles_nothing(kit):
    with kit.guardrails.turn():
        asked = kit.ask("Bash", GIT)
        kit.guardrails.set_every_shell_command(False)
        assert asked.wait(0) is None
