"""The service's log as a host reads it, by read_log: a page at a time, in the
order of its numbers, while lines are added and whatever is wrong with
some."""

import json
from datetime import UTC, datetime, timedelta

import pytest

from palace.core import limits
from palace.service_log import ServiceLog
from support import AGENT_KEY, Client


@pytest.fixture
def path(tmp_path, server):
    """The log's file, which the server has made."""
    return tmp_path / "log.jsonl"


@pytest.fixture
def fill(service_log):
    """Adds so many lines, each with its place for a fact."""
    def fill(count):
        for place in range(1, count + 1):
            service_log.add("model_called", place=place)
    return fill


def _read(host, after, limit=200):
    """The numbers of the entries of one call, and its next."""
    page = host.call("read_log", after=after, limit=limit).held
    return [entry["number"] for entry in page["entries"]], page["next"]


def _refusal(answer):
    told = json.loads(answer.failure)
    assert told["message"].endswith(".")
    return told.pop("message"), told


def test_an_entry_is_the_line_with_its_time_as_every_tool_gives_one(
        host, service_log):
    service_log.add("started", release="1", memory_opened=True)
    [entry] = host.call("read_log", after=None, limit=1).held["entries"]
    given = datetime.fromisoformat(entry.pop("time"))
    assert timedelta() <= datetime.now(UTC) - given < timedelta(minutes=1)
    assert given.utcoffset() == timedelta()
    assert entry == {"number": 1, "kind": "started", "facts": {
        "release": "1", "memory_opened": True}}


def test_a_time_is_told_to_the_millisecond_with_its_offset(host, path):
    path.write_text('{"number":1,"time":"2026-12-24T02:30:00.120Z",'
                    '"kind":"a","facts":{}}\n')
    [entry] = host.call("read_log", after=None, limit=1).held["entries"]
    assert entry["time"] == "2026-12-24T02:30:00.120+00:00"


def test_the_newest_are_given_oldest_first(host, fill):
    assert _read(host, None) == ([], None)
    fill(5)
    assert _read(host, None, 3) == ([3, 4, 5], None)
    assert _read(host, None, 5) == ([1, 2, 3, 4, 5], None)
    assert _read(host, None, 200) == ([1, 2, 3, 4, 5], None)


def test_a_log_is_read_from_its_first_line_to_its_last(host, fill):
    """More of them than one call gives."""
    fill(limits.LOG_ENTRIES * 2 + 50)
    found, after, calls = [], 0, 0
    while after is not None and calls < 9:
        numbers, after = _read(host, after)
        found += numbers
        calls += 1
    assert found == list(range(1, 451)) and calls == 3


def test_next_is_there_only_where_the_log_holds_more_already(
        host, fill, service_log):
    fill(4)
    assert _read(host, 0, 2) == ([1, 2], 2)
    assert _read(host, 2, 2) == ([3, 4], None)
    assert _read(host, 2, 1) == ([3], 3)
    # A line added between two calls is in the next one.
    service_log.add("stopped")
    assert _read(host, 4) == ([5], None)


def test_a_number_past_the_newest_has_nothing_after_it_yet(host, fill):
    fill(2)
    for after in (2, 3, 10 ** 30):
        assert _read(host, after) == ([], None)


def test_a_number_older_than_what_is_kept_goes_on_from_the_oldest(
        tmp_path, serve, memory, host):
    """After a start that dropped the lines before it."""
    now = datetime.now(UTC)
    for days in (200, 150, 10, 5):
        ServiceLog(tmp_path / "log.jsonl",
                   clock=lambda days=days: now - timedelta(days=days)
                   ).add("a")
    ServiceLog(tmp_path / "log.jsonl")
    for after in (0, 1, 2):
        assert _read(host, after) == ([3, 4], None)


@pytest.mark.parametrize("cut", [
    '{"number":3,"time":"2026-12-24T02:3', '{"number":3}', "Zelda", "",
    '{"number":3,"time":"2026-12-24T02:30:00Z","kind":"a","facts":[]}',
    '{"number":3,"time":"2026-12-24T02:30:00","kind":"a","facts":{}}'])
def test_a_line_that_is_not_whole_is_passed_over(host, fill, path, cut):
    """At the end, as a stop or a write under way leaves one, and before
    others."""
    fill(2)
    with open(path, "a") as file:
        file.write(cut)
    assert _read(host, None) == ([1, 2], None)
    assert _read(host, 1, 1) == ([2], None)
    with open(path, "a") as file:
        file.write('\n{"number":4,"time":"2026-12-24T02:30:00Z","kind":"a",'
                   '"facts":{}}\n')
    assert _read(host, 1) == ([2, 4], None)
    assert _read(host, None, 1) == ([4], None)


@pytest.mark.parametrize("wrong, reason", [("a folder", "failed"),
                                           ("gone", "no_access"),
                                           ("closed", "no_access")])
def test_a_file_that_cannot_be_read_is_storage_unavailable(
        host, path, wrong, reason):
    if wrong == "closed":
        path.chmod(0)
        try:
            path.read_bytes()
            pytest.skip("this account reads every file")
        except PermissionError:
            pass
    else:
        path.unlink()
        if wrong == "a folder":
            path.mkdir()
    said, told = _refusal(host.call("read_log", after=None, limit=1))
    assert told == {"kind": "storage_unavailable", "reason": reason}
    assert "cannot be read" in said and str(path) not in said


@pytest.mark.parametrize("arguments, word", [
    ({}, "after is missing"), ({"after": None}, "limit is missing"),
    ({"limit": 5}, "after is missing"),
    ({"after": None, "limit": 0}, "limit is at least 1"),
    ({"after": None, "limit": 201}, "limit is at most 200"),
    ({"after": None, "limit": None}, "limit is a whole number"),
    ({"after": None, "limit": "5"}, "limit is a whole number"),
    ({"after": -1, "limit": 5}, "after is at least 0"),
    ({"after": "1", "limit": 5}, "after is a whole number or null"),
    ({"after": True, "limit": 5}, "after is a whole number or null"),
    ({"after": 1.0, "limit": 5}, "after is a whole number or null"),
    ({"after": 1, "limit": 5, "kind": "a"}, "after, limit")])
def test_an_argument_that_does_not_fit_is_refused(host, arguments, word):
    said, told = _refusal(host.call("read_log", **arguments))
    assert told == {"kind": "invalid_argument"} and word in said


def test_the_agents_key_reads_none_of_it(server, fill):
    fill(1)
    answer = Client(server.port, AGENT_KEY).call("read_log", after=None,
                                                 limit=1)
    assert answer.status == 403 and b"model_called" not in answer.body
