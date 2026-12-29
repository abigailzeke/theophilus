"""The connections, through the API server over real HTTP, with the
real Connections over a real User settings on a temporary directory, and a
Claude Code configuration file of the test's own: the connections read, a
server added, refused, copied and removed, the account's connectors turned
on and off, each write announced; the routes held to the checks of every
other; and a marker planted as a secret in every place an
entry can hold one, searched for in every response and every log entry."""

import json
from datetime import datetime, timedelta, timezone

import pytest

from fakes import FakeLog
from log_support import requests_logged
from test_api_server import World
from theophilus.adapters.inbound.api_server import (
    ACCOUNT_CONNECTORS,
    CONNECTION,
    CONNECTIONS,
    FOUND_CONNECTIONS,
    NOTICED_READS,
    ROUTES,
)
from theophilus.adapters.outbound.claude_code_servers import (
    ClaudeCodeServers,
)
from theophilus.connections import TOLD, Connections
from theophilus.notices import NoticeBoard
from theophilus.recording import Recorder
from theophilus.user_settings import UserSettings

MARKER = "SECRET-MARKER-5b2e91d0"
AT = datetime(2026, 12, 13, 14, 2, tzinfo=timezone(timedelta(hours=8)))
# A marker in an argument, in a URL's path and port's
# place, and in a header's name too, since an argument and a path can each
# hold a key, and nothing of an entry but its name, its kind, its command's
# last part with a count of its arguments or its URL's scheme and host,
# and its variables' names leaves the server.
MAIL = {"type": "stdio", "command": "uvx",
        "args": ["workspace-mcp", "--single-user", f"--api-key={MARKER}"],
        "env": {"GOOGLE_OAUTH_CLIENT_ID": f"id-{MARKER}",
                "GOOGLE_OAUTH_CLIENT_SECRET": MARKER}}
BOARD = {"type": "http", "url": f"https://u:{MARKER}@board.example:9443/"
                                f"{MARKER}/mcp?token={MARKER}#{MARKER}",
         "headers": {"Authorization": f"Bearer {MARKER}",
                     f"X-{MARKER}": "1"},
         "headersHelper": f"echo {MARKER}"}


class Place:
    """A world of its own: the Settings file, the Claude Code file, the
    log, the notices and the server."""

    def __init__(self, tmp_path, offer=True, deployment=True, given=None):
        self.log = FakeLog()
        recorder = Recorder(self.log)
        self.settings = UserSettings(tmp_path / "settings")
        (tmp_path / "settings").mkdir()
        self.file = tmp_path / ".claude.json"
        self.file.write_text(json.dumps(given if given is not None else {
            "mcpServers": {"personal-mail": MAIL, "board": BOARD,
                           "local": {"type": "sdk"}}}))
        self.notices = NoticeBoard(first=0)
        self.connections = Connections(
            recorder.proxy(self.settings, "api_server", "user_settings"),
            found=ClaudeCodeServers(self.file).read if offer else None,
            deployment=deployment)
        self.world = World([], connections=self.connections,
                           notices=self.notices, log=self.log,
                           mcp_servers=lambda: self.seen)
        self.seen = None
        self.responses = []

    def request(self, method, path, body=None, **given):
        status, headers, data = self.world.request(method, path, body,
                                                   **given)
        self.responses.append((status, dict(headers), json.dumps(data)))
        return status, data


@pytest.fixture
def place(tmp_path):
    made = Place(tmp_path)
    yield made
    made.world.server.stop()


def program(name="recipes", **more):
    return {"name": name, "command": "uvx",
            "args": ["recipes-mcp", "--dir", "~/Recipes",
                     f"--token={MARKER}"],
            "env": {"RECIPES_KEY": MARKER}, **more}


# ------------------------------------------------------------- the routes

def test_the_routes_and_their_methods():
    assert ROUTES[CONNECTIONS] == ("GET", "POST")
    assert ROUTES[CONNECTION] == ("DELETE",)
    assert ROUTES[FOUND_CONNECTIONS] == ("POST",)
    assert ROUTES[ACCOUNT_CONNECTORS] == ("PUT",)
    assert not {CONNECTIONS, ACCOUNT_CONNECTORS} & NOTICED_READS


def test_a_read_gives_the_servers_the_connectors_and_what_is_found(place):
    status, data = place.request("GET", "/api/connections")
    assert status == 200
    assert data == {
        "servers": [],
        "connectors": {"on": True, "chosen": None, "deployment": True},
        "found": [{"name": "personal-mail", "kind": "program",
                   "command": "uvx", "arguments": 3, "scheme": None,
                   "host": None},
                  {"name": "board", "kind": "url", "command": None,
                   "arguments": None, "scheme": "https",
                   "host": "board.example"}]}


def test_with_no_file_named_nothing_is_offered(tmp_path):
    place = Place(tmp_path, offer=False)
    try:
        assert place.request("GET", "/api/connections")[1]["found"] is None
    finally:
        place.world.server.stop()


def test_a_program_and_a_url_are_added_and_shown(place):
    status, data = place.request("POST", "/api/connections", program())
    assert status == 200
    status, data = place.request("POST", "/api/connections", {
        "name": "weather", "url": "https://mcp.example.com/weather"})
    assert status == 200
    assert data["servers"] == [
        {"name": "recipes", "kind": "program", "command": "uvx",
         "arguments": 4, "scheme": None, "host": None,
         "env": ["RECIPES_KEY"], "left_out": None},
        {"name": "weather", "kind": "url", "command": None,
         "arguments": None, "scheme": "https", "host": "mcp.example.com",
         "env": [], "left_out": None}]
    assert place.settings.read().mcp_servers[0]["env"] == \
        {"RECIPES_KEY": MARKER}


def test_a_program_needs_no_arguments_or_variables(place):
    status, data = place.request("POST", "/api/connections",
                                 {"name": "notes", "command": "notes-mcp"})
    assert status == 200
    assert place.settings.read().mcp_servers == [
        {"name": "notes", "type": "stdio", "command": "notes-mcp",
         "args": []}]


@pytest.mark.parametrize("name, kind, status", [
    ("", "name_missing", 400), ("claude.ai Gmail", "name_connector", 400),
    ("Theophilus", "name_tool_server", 400), ("my notes", "name_form", 400),
    ("Recipes", "name_taken", 409),
])
def test_a_name_refused_says_why_and_which_field(place, name, kind, status):
    place.request("POST", "/api/connections", program())
    got, data = place.request("POST", "/api/connections",
                              {"name": name, "url": "https://x.example/m"})
    assert (got, data) == (status, {"error": kind, "message": TOLD[kind][1],
                                    "field": "name"})
    assert len(place.settings.read().mcp_servers) == 1


@pytest.mark.parametrize("body, field", [
    (program(command=""), "command"), (program(args="-y"), "args"),
    (program(env={"1": MARKER}), "env"), ({"name": "w", "url": "w"}, "url"),
])
def test_a_field_refused_says_which(place, body, field):
    status, data = place.request("POST", "/api/connections", body)
    assert (status, data["field"]) == (400, field)
    assert MARKER not in json.dumps(data)


@pytest.mark.parametrize("body", [
    {"name": "x"}, {"name": "x", "url": "https://x.example", "env": {}},
    {"name": "x", "command": "y", "headers": {}}, [], "x",
])
def test_a_body_of_another_shape_is_refused(place, body):
    status, data = place.request("POST", "/api/connections", body)
    assert (status, data["error"]) == (400, "bad_request")


def test_a_server_is_removed_by_its_name(place):
    place.request("POST", "/api/connections", program())
    status, data = place.request("DELETE", "/api/connections/recipes")
    assert (status, data["servers"]) == (200, [])
    status, data = place.request("DELETE", "/api/connections/recipes")
    assert (status, data["error"]) == (404, "unknown_connection")


def test_a_name_in_the_route_is_read_with_its_percent_signs(place):
    place.settings.save_mcp_servers([{"name": "by hand", "command": "x"}])
    status, data = place.request("DELETE", "/api/connections/by%20hand")
    assert (status, data["servers"]) == (200, [])
    assert place.request("DELETE", "/api/connections/%ff")[0] == 404


def test_a_found_server_is_copied_whole_and_no_longer_offered(place):
    status, data = place.request("POST", "/api/found-connections",
                                 {"name": "personal-mail"})
    assert status == 200
    assert place.settings.read().mcp_servers == [
        {"name": "personal-mail", **MAIL}]
    assert data["servers"][0]["env"] == ["GOOGLE_OAUTH_CLIENT_ID",
                                         "GOOGLE_OAUTH_CLIENT_SECRET"]
    assert [each["name"] for each in data["found"]] == ["board"]
    status, data = place.request("POST", "/api/found-connections",
                                 {"name": "personal-mail"})
    assert (status, data["error"]) == (404, "not_offered")


@pytest.mark.parametrize("name", ["local", "nothing-here"])
def test_one_not_offered_is_not_copied(place, name):
    status, data = place.request("POST", "/api/found-connections",
                                 {"name": name})
    assert (status, data["error"]) == (404, "not_offered")
    assert place.settings.read().mcp_servers == []


@pytest.mark.parametrize("on", [False, True])
def test_the_account_connectors_are_set_as_the_users_choice(place, on):
    status, data = place.request("PUT", "/api/account-connectors",
                                 {"on": on})
    assert (status, data["connectors"]) == (200, {
        "on": on, "chosen": on, "deployment": True})
    assert place.settings.read().connectors is on


@pytest.mark.parametrize("body", [{"on": "off"}, {"on": 1}, {}, [],
                                  {"on": True, "more": 1}])
def test_the_switch_takes_true_or_false_alone(place, body):
    status, data = place.request("PUT", "/api/account-connectors", body)
    assert (status, data["error"]) == (400, "bad_request")
    assert place.settings.read().connectors is None


def test_each_write_is_announced_as_a_change_of_the_settings(place):
    before = place.notices.number()
    place.request("POST", "/api/connections", program())
    place.request("PUT", "/api/account-connectors", {"on": False})
    place.request("POST", "/api/found-connections", {"name": "board"})
    place.request("DELETE", "/api/connections/recipes")
    assert place.notices.number() == before + 4
    place.request("POST", "/api/connections", program(name=""))
    place.request("GET", "/api/connections")
    assert place.notices.number() == before + 4


def test_a_write_from_another_origin_is_refused(place):
    status, data = place.request(
        "POST", "/api/connections", program(),
        headers={"Origin": "https://elsewhere.example"})
    assert status == 403
    assert place.settings.read().mcp_servers == []


def test_a_settings_file_that_cannot_be_read_is_said(place):
    place.settings.path.write_text("not json")
    status, data = place.request("GET", "/api/connections")
    assert (status, data["error"]) == (500, "settings_unreadable")


def test_each_request_is_logged_by_its_route_never_its_name(place):
    place.request("POST", "/api/connections", program())
    place.request("DELETE", "/api/connections/recipes")
    assert requests_logged(place.log) == [
        "POST /api/connections 200",
        "DELETE /api/connections/<name> 200"]


def test_the_settings_changes_are_logged_by_the_servers_name_alone(place):
    place.request("POST", "/api/connections", program())
    place.request("PUT", "/api/account-connectors", {"on": False})
    place.request("DELETE", "/api/connections/recipes")
    kept = [(entry.name, dict(entry.fields)) for entry in place.log.entries
            if entry.component == "user_settings" and
            entry.name != "user_settings.read"]
    assert kept == [
        ("user_settings.add_mcp_server",
         {"caller": "api_server", "server": "recipes", "created": True}),
        ("user_settings.set_connectors", {"caller": "api_server",
                                          "on": False}),
        ("user_settings.remove_mcp_server",
         {"caller": "api_server", "server": "recipes", "removed": True})]


# ----------------------------------------- the run's servers, with tools

def test_the_runs_servers_carry_their_tools_and_whether_connectors_were_on(
        place):
    place.seen = (AT, ({"name": "claude.ai Gmail", "status": "connected",
                        "source": "claudeai", "from": "account",
                        "tools": ["search_threads", "get_thread"]},
                       {"name": "board", "status": "failed",
                        "source": "dynamic", "from": "server_list",
                        "tools": []}), True)
    status, data = place.request("GET", "/api/mcp-servers")
    assert status == 200
    assert data["connectors"] is True
    assert [server["tools"] for server in data["servers"]] == \
        [["search_threads", "get_thread"], []]


# ------------------------------------------------- no secret comes back

def test_no_secret_comes_back_in_any_response_or_log_entry(place):
    # Planted: a copied program's variables, a copied URL's user, query,
    # fragment, header and headers' helper, and an added program's
    # variable; then everything read, refused, written and removed.
    place.request("POST", "/api/found-connections", {"name": "personal-mail"})
    place.request("POST", "/api/found-connections", {"name": "board"})
    place.request("POST", "/api/connections", program())
    place.request("POST", "/api/connections", program())
    place.request("POST", "/api/connections",
                  program(name="other", env={"BAD NAME": MARKER}))
    place.request("POST", "/api/connections",
                  {"name": "u", "url": f"ftp://{MARKER}"})
    place.request("POST", "/api/connections",
                  {"name": f"{MARKER} x", "url": "https://x.example/mcp"})
    # Refused for their names, with a marker in an argument and a path.
    place.request("POST", "/api/connections", program(name="theophilus"))
    place.request("POST", "/api/connections",
                  {"name": "claude_ai_x",
                   "url": f"https://x.example/{MARKER}/mcp"})
    place.request("POST", "/api/connections",
                  {"name": "x", "command": f"{MARKER} --key {MARKER}"})
    place.request("POST", "/api/found-connections", {"name": MARKER})
    place.request("DELETE", f"/api/connections/{MARKER}")
    place.request("PUT", "/api/account-connectors", {"on": MARKER})
    place.request("GET", "/api/connections")
    place.request("DELETE", "/api/connections/recipes")
    place.request("GET", "/api/connections")
    # The secrets are kept, written once, for the provider's adapter: the
    # two copied entries' ten, the removed program's gone with it.
    written = place.settings.path.read_text()
    assert written.count(MARKER) == 10
    statuses = [status for status, _, _ in place.responses]
    assert statuses == [200, 200, 200, 409, 400, 400, 400, 400, 400, 400,
                        404, 404, 400, 200, 200, 200]
    for status, headers, body in place.responses:
        assert MARKER not in body, (status, body)
        assert MARKER not in json.dumps(headers)
    assert place.log.entries
    for entry in place.log.entries:
        assert MARKER not in repr(entry), entry
    # The search finds what is there: the two copied servers, as they are
    # shown, are in the read.
    last = json.loads(place.responses[-1][2])
    assert last["servers"] == [
        {"name": "personal-mail", "kind": "program", "command": "uvx",
         "arguments": 3, "scheme": None, "host": None,
         "env": ["GOOGLE_OAUTH_CLIENT_ID", "GOOGLE_OAUTH_CLIENT_SECRET"],
         "left_out": None},
        {"name": "board", "kind": "url", "command": None, "arguments": None,
         "scheme": "https", "host": "board.example", "env": [],
         "left_out": None}]
