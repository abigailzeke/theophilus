"""The account's usage, through the API server, over real HTTP: GET
/api/usage says whether the provider's runs report the usage, and gives
the one a run last reported, the window's length, the share spent and when
it resets, in UTC whatever the process's own zone, or says there is none;
it is read again by the App on a notice, as the other reads are, so it
carries Theophilus-Notice; it is held to the checks of every other route;
and nothing of it is logged."""

import inspect
import json
import time as clock_time
from datetime import datetime, timedelta, timezone

import pytest

from fakes import FakeLog
from log_support import requests_logged
from test_api_server import World
from theophilus.adapters.inbound.api_server import (
    NOTICE_HEADER,
    NOTICED_READS,
    ROUTES,
    USAGE,
    ApiServer,
)
from theophilus.notices import NoticeBoard
from theophilus.ports.provider import Usage

RESETS = datetime(2026, 12, 21, 1, tzinfo=timezone.utc)
WEEK = Usage(604800, 0.42, RESETS)


class Held:
    """The usage the composition root holds: None until a run has reported
    one."""

    def __init__(self, usage=None):
        self.usage = usage

    def __call__(self):
        return self.usage


@pytest.fixture
def held():
    return Held()


@pytest.fixture(params=["Asia/Singapore", "America/Los_Angeles"],
                ids=["east of utc", "west of utc"])
def zone(request, monkeypatch):
    """The process's own zone set east, then west, of UTC, for the test
    alone."""
    monkeypatch.setenv("TZ", request.param)
    clock_time.tzset()
    yield
    monkeypatch.undo()
    clock_time.tzset()


@pytest.fixture
def world(held):
    made = World([], usage=held, notices=NoticeBoard(first=0), log=FakeLog())
    yield made
    made.server.stop()


def test_the_route_is_a_read_the_app_makes_again_on_a_notice():
    assert ROUTES[USAGE] == ("GET",)
    assert USAGE == "/api/usage"
    assert USAGE in NOTICED_READS


def test_before_any_run_has_reported_one_it_says_there_is_none(world):
    status, headers, data = world.request("GET", "/api/usage")
    assert status == 200
    assert headers["Content-Type"] == "application/json"
    assert headers["Cache-Control"] == "no-store"
    assert data == {"reports_usage": True, "usage": None}


def test_with_a_provider_whose_runs_report_none_it_says_so_and_gives_none(
        world, held):
    world.server.reports_usage = False
    assert world.request("GET", "/api/usage")[2] == \
        {"reports_usage": False, "usage": None}
    # One kept from another provider's run is not this one's.
    held.usage = WEEK
    assert world.request("GET", "/api/usage")[2] == \
        {"reports_usage": False, "usage": None}


def test_the_server_takes_its_usage_as_it_takes_its_neighbours():
    given = inspect.signature(ApiServer).parameters
    for name in ("usage", "reports_usage"):
        assert given[name].default is inspect.Parameter.empty
        assert given[name].kind is given["mcp_servers"].kind


def test_it_gives_the_window_the_share_and_when_it_resets(world, held):
    held.usage = WEEK
    status, _, data = world.request("GET", "/api/usage")
    assert status == 200
    assert data["reports_usage"] is True
    assert set(data["usage"]) == {"window", "used", "resets_at"}
    assert (data["usage"]["window"], data["usage"]["used"]) == (604800, 0.42)
    resets = datetime.fromisoformat(data["usage"]["resets_at"])
    assert resets == RESETS and resets.utcoffset() is not None


@pytest.mark.parametrize("given", [
    RESETS, RESETS.astimezone(timezone(timedelta(hours=8)))],
    ids=["held in utc", "held east of utc"])
def test_the_reset_is_given_in_utc_whatever_the_process_zone(zone, world,
                                                             held, given):
    held.usage = Usage(604800, 0.42, given)
    resets = world.request("GET", "/api/usage")[2]["usage"]["resets_at"]
    assert resets == "2026-12-21T01:00:00+00:00"


def test_a_later_reading_replaces_the_first(world, held):
    held.usage = WEEK
    world.request("GET", "/api/usage")
    held.usage = Usage(604800, 0.5, RESETS + timedelta(days=7))
    data = world.request("GET", "/api/usage")[2]
    assert data["usage"]["used"] == 0.5
    assert datetime.fromisoformat(data["usage"]["resets_at"]) == \
        RESETS + timedelta(days=7)


def test_the_read_says_the_last_notice_announced_as_it_began(world, held):
    held.usage = WEEK
    world.server.notices.announce("reply_ended")
    world.server.notices.announce("memory")
    status, headers, _ = world.request("GET", "/api/usage")
    assert (status, headers[NOTICE_HEADER]) == (200, "2")


@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE"])
def test_it_takes_a_read_alone(world, method):
    status, headers, data = world.request(method, "/api/usage", {})
    assert (status, data["error"]) == (405, "method_not_allowed")
    assert headers["Allow"] == "GET"


def test_it_is_held_to_the_host_check(world):
    status, _, _ = world.request("GET", "/api/usage",
                                 headers={"Host": "elsewhere.example"})
    assert status == 421


def test_a_read_that_fails_says_so_and_names_nothing(world):
    def broken():
        raise RuntimeError("seven_day 0.42")
    world.server.usage = broken
    status, _, data = world.request("GET", "/api/usage")
    assert (status, data["error"]) == (500, "failed")
    assert "seven_day" not in data["message"]


def test_each_read_is_logged_as_a_request_and_nothing_of_the_usage(world,
                                                                    held):
    held.usage = WEEK
    world.request("GET", "/api/usage")
    assert requests_logged(world.server.log) == ["GET /api/usage 200"]
    logged = json.dumps([entry.fields for entry in world.server.log.entries],
                        default=str)
    assert "0.42" not in logged and "604800" not in logged
    assert "2026-12-21" not in logged
