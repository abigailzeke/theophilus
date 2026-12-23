"""The subagents, through the API server, over real HTTP: GET
/api/subagents gives the latest list, each subagent with its times in UTC
whatever the process's own zone, or none; it is read again by the App on a
notice, so it carries Theophilus-Notice; it is held to the checks of every
other route; and nothing of a subagent is logged."""

import inspect
import json
from datetime import datetime, timedelta, timezone

import pytest

from fakes import FakeLog
from log_support import requests_logged
from test_api_server import World
from theophilus.adapters.inbound.api_server import (
    NOTICE_HEADER,
    NOTICED_READS,
    ROUTES,
    SUBAGENTS,
    ApiServer,
)
from theophilus.notices import NoticeBoard
from theophilus.ports.provider import DONE, WORKING, Subagent

EAST = timezone(timedelta(hours=8))
AT = datetime(2026, 12, 23, 22, 5, 9, 250000, tzinfo=EAST)
HELD = ("session-1", (
    Subagent("a-1", "Read the notes", "Reading plan.md", DONE, AT,
             AT + timedelta(minutes=2)),
    Subagent("a-2", "", None, WORKING, AT + timedelta(minutes=1),
             parent="a-1")))


class Held:
    """The list the host holds."""

    def __init__(self):
        self.held = (None, ())

    def __call__(self):
        return self.held


@pytest.fixture
def held():
    return Held()


@pytest.fixture
def world(held):
    made = World([], subagents=held, notices=NoticeBoard(first=0),
                 log=FakeLog())
    yield made
    made.server.stop()


def test_the_route_is_a_read_the_app_makes_again_on_a_notice():
    assert SUBAGENTS == "/api/subagents"
    assert ROUTES[SUBAGENTS] == ("GET",)
    assert SUBAGENTS in NOTICED_READS


def test_before_any_run_has_started_one_there_is_none(world):
    status, headers, data = world.request("GET", "/api/subagents")
    assert status == 200
    assert headers["Content-Type"] == "application/json"
    assert headers["Cache-Control"] == "no-store"
    assert data == {"session": None, "subagents": []}


def test_the_server_takes_them_as_it_takes_their_neighbours():
    given = inspect.signature(ApiServer).parameters
    assert given["subagents"].default is inspect.Parameter.empty
    assert given["subagents"].kind is given["mcp_servers"].kind


def test_each_is_given_whole_in_the_order_they_started(world, held):
    held.held = HELD
    assert world.request("GET", "/api/subagents")[2] == {
        "session": "session-1", "subagents": [
            {"id": "a-1", "title": "Read the notes",
             "step": "Reading plan.md", "state": "done",
             "started_at": "2026-12-23T14:05:09.250+00:00",
             "ended_at": "2026-12-23T14:07:09.250+00:00", "parent": None},
            {"id": "a-2", "title": "", "step": None, "state": "working",
             "started_at": "2026-12-23T14:06:09.250+00:00",
             "ended_at": None, "parent": "a-1"}]}


def test_the_read_says_the_last_notice_announced_as_it_began(world, held):
    held.held = HELD
    world.server.notices.announce("subagents")
    world.server.notices.announce("subagents")
    status, headers, _ = world.request("GET", "/api/subagents")
    assert (status, headers[NOTICE_HEADER]) == (200, "2")


@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE"])
def test_it_takes_a_read_alone(world, method):
    status, headers, data = world.request(method, "/api/subagents", {})
    assert (status, data["error"]) == (405, "method_not_allowed")
    assert headers["Allow"] == "GET"


def test_it_is_held_to_the_host_check(world):
    status, _, _ = world.request("GET", "/api/subagents",
                                 headers={"Host": "elsewhere.example"})
    assert status == 421


def test_each_read_is_logged_as_a_request_and_nothing_of_a_subagent(world,
                                                                    held):
    held.held = HELD
    world.request("GET", "/api/subagents")
    assert requests_logged(world.server.log) == ["GET /api/subagents 200"]
    logged = json.dumps([entry.fields for entry in world.server.log.entries],
                        default=str)
    for told in ("Read the notes", "plan.md", "a-1", "session-1"):
        assert told not in logged
