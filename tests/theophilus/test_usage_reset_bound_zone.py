"""A reading the Claude Code adapter accepts is one GET /api/usage can
serve, in any time zone the process runs in.

The adapter once took a reset up to the last second a datetime holds in
UTC, which the process's own zone, east of UTC, put past the year 9999. A
reset is now held to a week's window: after the moment its event is read,
and at most a week after it. So that last second reports nothing, and a
reset at the bound is served."""

import time as clock_time
from datetime import datetime, timezone

import pytest

from fakes import FakeLog
from test_api_server import World
from test_claude_code import LATER, LATER_REPLY, FakeRunner
from test_claude_code_usage import LAST, carrying, reporting, week_of
from theophilus.notices import NoticeBoard

# The last second a datetime holds, in seconds since 1970.
LAST_SECOND = int(datetime(9999, 12, 31, 23, 59, 59,
                           tzinfo=timezone.utc).timestamp())


@pytest.fixture
def east(monkeypatch):
    """The process's own zone set east of UTC, for the test alone."""
    monkeypatch.setenv("TZ", "Asia/Singapore")
    clock_time.tzset()
    yield
    monkeypatch.undo()
    clock_time.tzset()


def test_a_reset_at_the_last_second_a_datetime_holds_reports_nothing(east):
    reading, reported = reporting(FakeRunner(carrying(
        "message-usage", week_of(utilization=0.42, resetsAt=LAST_SECOND))))
    assert reading.submit(LATER).text == LATER_REPLY
    assert reported == []


def test_a_reset_at_the_adapters_bound_is_served_east_of_utc(east):
    reading, reported = reporting(FakeRunner(carrying(
        "message-usage", week_of(utilization=0.42, resetsAt=LAST))))
    reading.submit(LATER)
    assert len(reported) == 1
    world = World([], usage=lambda: reported[-1],
                  notices=NoticeBoard(first=0), log=FakeLog())
    try:
        status, _, data = world.request("GET", "/api/usage")
    finally:
        world.server.stop()
    assert status == 200, data
    assert datetime.fromisoformat(data["usage"]["resets_at"]) == \
        datetime.fromtimestamp(LAST, timezone.utc)
