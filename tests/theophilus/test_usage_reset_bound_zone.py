"""A reading the Claude Code adapter accepts is one GET /api/usage can
serve, in any time zone the process runs in.

The adapter takes a reset up to RESET_BOUNDS[1], the last second a
datetime holds in UTC; the route gives the reset in the process's own
zone, where that second may fall past the year 9999."""

import time as clock_time
from datetime import datetime, timezone

import pytest

from fakes import FakeLog
from test_api_server import World
from test_claude_code import LATER, FakeRunner
from test_claude_code_usage import carrying, reporting, week_of
from theophilus.adapters.outbound.claude_code import RESET_BOUNDS
from theophilus.notices import NoticeBoard


@pytest.fixture
def east(monkeypatch):
    """The process's own zone set east of UTC, for the test alone."""
    monkeypatch.setenv("TZ", "Asia/Singapore")
    clock_time.tzset()
    yield
    monkeypatch.undo()
    clock_time.tzset()


def test_the_latest_reset_the_adapter_accepts_is_served_east_of_utc(east):
    reading, reported = reporting(FakeRunner(carrying(
        "message-usage", week_of(utilization=0.42,
                                 resetsAt=RESET_BOUNDS[1]))))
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
        datetime.fromtimestamp(RESET_BOUNDS[1], timezone.utc)
