"""An entry of the MCP server list with no name: one whose name is
missing, is not text, or is blank once trimmed. Such an entry is written
into the Settings file by hand, since the form refuses it.

A message's run leaves it out and the reply goes on, as with any other
name the one rule of claude_code_tools.name_problem refuses. The log says
so at warning, with the reason "no_name" and no server's name. The form
refuses such a name for that same reason, as "name_missing", and User
settings refuses to add such an entry."""

import json

import pytest

from fakes import FakeLog
from first_words_support import WordsRefused
from log_support import eventually
from test_claude_code import LATER, FakeRunner, provider, recorded, value
from test_composition import placed, started  # noqa: F401
from test_composition import request as composition_request
from theophilus.claude_code_tools import TOOL_SERVER, name_problem
from theophilus.connections import TOLD, ConnectionRefused, Connections
from theophilus.recording import Recorder
from theophilus.user_settings import UserSettings

URL = {"type": "http", "url": "https://x.example/mcp"}
FARES = {"name": "fares", "type": "http", "url": "https://fares.example/mcp"}

# Each entry with no name, and the server's name its log entry keeps.
NO_NAMES = [
    ({}, None),
    ({"name": None}, None),
    ({"name": ""}, None),
    ({"name": 3}, None),
    ({"name": ["fares"]}, None),
    ({"name": " \t"}, " \t"),
]
IDS = ["missing", "null", "empty", "a number", "a list", "blank"]


@pytest.mark.parametrize("entry, kept", NO_NAMES, ids=IDS)
def test_a_run_leaves_it_out_and_the_reply_goes_on(entry, kept):
    log = FakeLog()
    runner = FakeRunner(recorded("message-resumed"))
    reply = provider(runner, mcp_servers=lambda: [{**entry, **URL}, FARES],
                     on_activity=Recorder(log).activity).submit(LATER)
    assert reply.text
    [(args, _, _)] = runner.starts
    assert set(json.loads(value(args, "--mcp-config"))["mcpServers"]) == \
        {"fares", TOOL_SERVER}
    skips = [(logged.level, dict(logged.fields)) for logged in log.entries
             if (logged.component, logged.name) ==
             ("provider", "server_skipped")]
    named = {} if kept is None else {"server": kept}
    assert skips == [("warning", {**named, "reason": "no_name"})]


@pytest.mark.parametrize("name", [given.get("name") for given, _ in NO_NAMES],
                         ids=IDS)
def test_the_form_refuses_it_for_the_reason_a_run_leaves_it_out(
        tmp_path, name):
    connections = Connections(UserSettings(tmp_path))
    assert name_problem(name) == "no_name"
    with pytest.raises(ConnectionRefused) as refused:
        connections.add_url(name, "https://x.example/mcp")
    assert (refused.value.kind, str(refused.value)) == \
        ("name_missing", TOLD["name_missing"][1])


@pytest.mark.parametrize("name", [given.get("name") for given, _ in NO_NAMES],
                         ids=IDS)
def test_user_settings_refuses_to_add_it_for_the_same_reason(tmp_path, name):
    settings = UserSettings(tmp_path)
    with pytest.raises(ValueError):
        settings.add_mcp_server({"name": name, **URL})
    assert settings.read().mcp_servers == []


def test_user_settings_adds_a_name_the_rule_refuses_for_another_reason(
        tmp_path):
    # The form refuses it, and a run leaves it out; the store keeps what
    # it is given.
    settings = UserSettings(tmp_path)
    assert settings.add_mcp_server({"name": "claude.ai Gmail", **URL})
    assert [entry["name"] for entry in settings.read().mcp_servers] == \
        ["claude.ai Gmail"]


def test_a_message_is_answered_with_one_in_the_settings_file(tmp_path,
                                                             started):
    (tmp_path / "settings").mkdir(mode=0o700)
    UserSettings(tmp_path / "settings").save_mcp_servers([URL, FARES])
    runner = FakeRunner(recorded("message-resumed"))
    theophilus = started(placed(tmp_path), runner=WordsRefused(runner))
    composition_request(theophilus, "PUT", "/api/names",
                        {"agent": "Lark", "user": "Ana"})
    _, stream = composition_request(
        theophilus, "POST", "/api/messages", {"id": "m-1", "text": "Hello."})
    assert stream[-1][0] == "reply"
    assert eventually(lambda: [
        dict(kept.entry.fields) for kept in theophilus.log.read(
            level="warning", components=frozenset({"provider"})).entries
        if kept.entry.name == "server_skipped"]) == [{"reason": "no_name"}]
