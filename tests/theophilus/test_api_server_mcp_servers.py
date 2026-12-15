"""What the latest message's run saw, through the API server, over real
HTTP: GET /api/mcp-servers gives the MCP servers that
run's system/init event named, each with its name, its state and its source
as Claude Code gave them, and where it came from, the account's connectors
told apart from the servers of the user's own list, with when it was seen;
it is read again by the App on a notice, as the other reads are, so it
carries Theophilus-Notice; and it is held to the checks of every other
route."""

from datetime import datetime, timedelta, timezone

import pytest

from fakes import FakeLog
from log_support import requests_logged
from test_api_server import World
from theophilus.adapters.inbound.api_server import (
    MCP_SERVERS,
    NOTICE_HEADER,
    NOTICED_READS,
    ROUTES,
)
from theophilus.notices import NoticeBoard

AT = datetime(2026, 12, 13, 11, 7, 41, tzinfo=timezone(timedelta(hours=8)))
SERVERS = ({"name": "theophilus", "status": "connected", "source": "dynamic",
            "from": "tool_server"},
           {"name": "fares", "status": "pending", "source": "dynamic",
            "from": "server_list"},
           {"name": "claude.ai Example Mail", "status": "connected",
            "source": "claudeai", "from": "account"},
           {"name": "claude.ai Example Board", "status": "needs-auth",
            "source": "claudeai", "from": "account"})


class Seen:
    """The servers the composition root holds, as the latest run saw
    them: None until a message's run has started."""

    def __init__(self, seen=None):
        self.seen = seen

    def __call__(self):
        return self.seen


@pytest.fixture
def seen():
    return Seen()


@pytest.fixture
def world(seen):
    made = World([], mcp_servers=seen, notices=NoticeBoard(first=0),
                 log=FakeLog())
    yield made
    made.server.stop()


def test_the_route_is_a_read_the_app_makes_again_on_a_notice():
    assert ROUTES[MCP_SERVERS] == ("GET",)
    assert MCP_SERVERS == "/api/mcp-servers"
    assert MCP_SERVERS in NOTICED_READS


def test_before_any_run_it_gives_no_server_and_no_time(world):
    status, headers, data = world.request("GET", "/api/mcp-servers")
    assert status == 200
    assert headers["Content-Type"] == "application/json"
    assert headers["Cache-Control"] == "no-store"
    assert data == {"servers": [], "seen_at": None, "connectors": None}


def test_it_gives_each_server_the_latest_run_named_with_when(world, seen):
    seen.seen = (AT, SERVERS, None)
    status, _, data = world.request("GET", "/api/mcp-servers")
    assert status == 200
    # The read also gives each server's tools, none told here, and whether
    # the run had the account's connectors on, not known here.
    assert data == {"servers": [{**server, "tools": None}
                                for server in SERVERS],
                    "seen_at": "2026-12-13T11:07:41+08:00",
                    "connectors": None}


def test_a_connector_and_a_server_of_the_list_are_told_apart(world, seen):
    seen.seen = (AT, SERVERS, None)
    servers = world.request("GET", "/api/mcp-servers")[2]["servers"]
    assert [server["name"] for server in servers
            if server["from"] == "account"] == \
        ["claude.ai Example Mail", "claude.ai Example Board"]
    assert [server["name"] for server in servers
            if server["from"] == "server_list"] == ["fares"]


def test_the_read_says_the_last_notice_announced_as_it_began(world, seen):
    seen.seen = (AT, SERVERS, None)
    world.server.notices.announce("servers")
    world.server.notices.announce("settings")
    status, headers, _ = world.request("GET", "/api/mcp-servers")
    assert (status, headers[NOTICE_HEADER]) == (200, "2")


@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE"])
def test_it_takes_a_read_alone(world, method):
    status, headers, data = world.request(method, "/api/mcp-servers", {})
    assert (status, data["error"]) == (405, "method_not_allowed")
    assert headers["Allow"] == "GET"


def test_it_is_held_to_the_host_check(world):
    status, _, _ = world.request("GET", "/api/mcp-servers",
                                 headers={"Host": "elsewhere.example"})
    assert status == 421


def test_a_read_that_fails_says_so_and_names_nothing(world, seen):
    def broken():
        raise RuntimeError("claude.ai Example Mail")
    world.server.mcp_servers = broken
    status, _, data = world.request("GET", "/api/mcp-servers")
    assert (status, data["error"]) == (500, "failed")
    assert "Example" not in data["message"]


def test_each_read_is_logged_as_a_request(world, seen):
    seen.seen = (AT, SERVERS, None)
    world.request("GET", "/api/mcp-servers")
    assert requests_logged(world.server.log) == ["GET /api/mcp-servers 200"]
