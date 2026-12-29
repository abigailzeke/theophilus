"""The tool registry's sources (theophilus.tool_sources): what each part
that knows of tools tells, in the registry's words, and what they tell
together. The servers' names are made up."""

import json

import pytest

from theophilus.adapters.outbound.claude_code import (
    FROM_ACCOUNT,
    FROM_OTHER,
    FROM_SERVER_LIST,
    FROM_TOOL_SERVER,
    TOOLS,
)
from theophilus.claude_code_tools import AGENT, name_problem
from theophilus.connections import Connections
from theophilus.tool_registry import (
    ACCOUNT,
    BUILT_IN,
    CONNECTED,
    CONNECTION,
    DISABLED,
    FAILED,
    MODULE,
    NEEDS_SIGN_IN,
    NOT_SEEN,
    OWN,
    PENDING,
    Entry,
    Tool,
    ToolRegistry,
)
from theophilus.tool_sources import (
    built_in,
    connections,
    last_run,
    modules,
    own,
    unseen,
)
from theophilus.user_settings import UserSettings

KINDS = {FROM_TOOL_SERVER: OWN, FROM_SERVER_LIST: CONNECTION,
         FROM_ACCOUNT: ACCOUNT}


def server(name, status="connected", came_from=FROM_ACCOUNT, tools=()):
    """A server as a run's are kept once it has started."""
    return {"name": name, "status": status, "source": None,
            "from": came_from,
            "tools": None if tools is None else list(tools)}


# The built-in tools.


def test_each_built_in_tool_has_an_entry_of_its_own_but_the_subagents():
    assert AGENT in TOOLS
    entries = built_in(TOOLS)
    assert [entry.id for entry in entries] == [
        f"built-in:{name}" for name in TOOLS if name != AGENT]
    assert len(entries) == 9
    assert {(entry.kind, entry.state) for entry in entries} == \
        {(BUILT_IN, CONNECTED)}
    assert entries[0] == Entry("built-in:Read", BUILT_IN, "Read", CONNECTED,
                               (Tool("Read", "Read"),))


def test_a_built_in_tool_is_titled_in_sentence_case():
    assert [entry.title for entry in built_in(TOOLS)] == [
        "Read", "Write", "Edit", "Glob", "Grep", "Bash", "Web search",
        "Web fetch", "Tool search"]


# The Tool server.


def test_the_tool_server_is_one_entry_with_the_agents_tools():
    assert own(["search_memory", "present_file"]) == (Entry(
        "own:theophilus", OWN, "Theophilus", None,
        (Tool("search_memory", "mcp__theophilus__search_memory"),
         Tool("present_file", "mcp__theophilus__present_file"))),)


# The user's connections.


def test_a_connection_is_known_by_its_name_alone():
    assert connections(["fares", None, ""]) == (
        Entry("connection:fares", CONNECTION, "fares"),)


@pytest.mark.parametrize("name", [
    "theophilus", "Theophilus ", "claude.ai Example Mail", "claude_ai_mail",
    "two__names", "  ", "\t", 3])
def test_a_connection_that_every_run_leaves_out_is_not_registered(name):
    # As a file changed by hand may name one: the adapter's own rule.
    assert name_problem(name) is not None
    assert [entry.title for entry in connections([name, "fares"])] == [
        "fares"]


def test_a_connection_with_a_modules_id_is_not_registered():
    assert [entry.title for entry in connections(
        ["lamp.oil", "LAMP_oil", "fares"], ("Lamp.oil",))] == ["fares"]


# The modules.


def test_a_module_is_one_entry_by_its_id_and_its_title():
    assert modules([("lamp.oil", "Lamp Oil"), ("wick", "The wick")]) == (
        Entry("module:lamp.oil", MODULE, "Lamp Oil"),
        Entry("module:wick", MODULE, "The wick"))


def test_a_module_that_the_last_look_missed_has_failed_whatever_a_run_said():
    titles = [("lamp", "Lamp"), ("wick", "Wick")]
    named = {"name": "lamp", "status": "connected", "from": "module",
             "tools": ["fill"]}

    def read(missed):
        registry = ToolRegistry((
            lambda: modules(titles, missed),
            lambda: last_run([named], {"module": MODULE})))
        return [(entry.title, entry.state) for entry in registry.read()]
    assert read(()) == [("Lamp", CONNECTED), ("Wick", NOT_SEEN)]
    assert read(("lamp",)) == [("Lamp", FAILED), ("Wick", NOT_SEEN)]


def test_what_a_run_said_of_a_module_gives_its_tools():
    registry = ToolRegistry((
        lambda: modules([("lamp.oil", "Lamp Oil")]),
        lambda: last_run([{
            "name": "lamp.oil", "status": "connected", "from": "module",
            "tools": ["fill"]}], {"module": MODULE})))
    [entry] = registry.read()
    assert entry == Entry("module:lamp.oil", MODULE, "Lamp Oil", CONNECTED,
                          (Tool("fill", "mcp__lamp_oil__fill"),))


def test_a_module_that_is_no_longer_installed_is_no_tool():
    assert unseen("module:lamp") is None
    assert ToolRegistry((lambda: last_run([{
        "name": "lamp", "status": "connected", "from": "module",
        "tools": []}], {"module": MODULE}),)).read() == ()


def test_nothing_else_of_a_connection_reaches_an_entry(tmp_path):
    settings = UserSettings(tmp_path)
    settings.add_mcp_server({
        "name": "fares", "type": "stdio", "command": "/opt/secret-place/uvx",
        "args": ["--token", "secret-argument"],
        "env": {"SECRET_NAME": "secret-value"}})
    settings.add_mcp_server({
        "name": "trains", "type": "http",
        "url": "https://secret-host.example/mcp?key=secret-key",
        "headers": {"Authorization": "secret-header"}})
    entries = connections(each["name"]
                          for each in Connections(settings).servers())
    assert [entry.title for entry in entries] == ["fares", "trains"]
    assert "secret" not in repr(entries).casefold()


# The servers the latest run named.


@pytest.mark.parametrize("said, state", [
    ("connected", CONNECTED), ("needs-auth", NEEDS_SIGN_IN),
    ("failed", FAILED), ("pending", PENDING), ("disabled", DISABLED),
    ("restarting", None), (None, None)])
def test_each_state_is_turned_into_the_registrys(said, state):
    [entry] = last_run([server("claude.ai Example Mail", said)], KINDS)
    assert entry.state == state


def test_a_connector_is_titled_without_claude_codes_prefix():
    entries = last_run([server("claude.ai Example Mail"),
                        server("claude.ai"), server("claude.ai ")], KINDS)
    assert [(entry.id, entry.title) for entry in entries] == [
        ("account:claude.ai Example Mail", "Example Mail"),
        ("account:claude.ai", "claude.ai"),
        ("account:claude.ai ", "claude.ai ")]


def test_a_connectors_tools_have_the_names_they_are_called_by():
    [entry] = last_run([server("claude.ai Example Mail",
                               tools=["search_threads"])], KINDS)
    assert entry.tools == (Tool(
        "search_threads", "mcp__claude_ai_Example_Mail__search_threads"),)


def test_a_server_listed_elsewhere_is_told_of_with_no_title():
    entries = last_run([
        server("theophilus", came_from=FROM_TOOL_SERVER, tools=["approve"]),
        server("fares", came_from=FROM_SERVER_LIST, tools=["search"])], KINDS)
    assert [(entry.id, entry.title, entry.state) for entry in entries] == [
        ("own:theophilus", None, CONNECTED),
        ("connection:fares", None, CONNECTED)]


def test_a_server_from_anywhere_else_is_left_out():
    assert last_run([server("planted", came_from=FROM_OTHER)], KINDS) == ()


@pytest.mark.parametrize("state, listed, known", [
    ("connected", [], True), ("needs-auth", [], False),
    ("failed", [], False), ("needs-auth", ["sign_in"], True),
    ("connected", None, False)])
def test_what_a_server_offers_is_known_once_a_run_could_list_it(
        state, listed, known):
    [entry] = last_run([server("claude.ai Example Mail", state,
                               tools=listed)], KINDS)
    assert (entry.tools is not None) == known


def test_a_kind_turned_off_since_is_disabled_whatever_the_run_found():
    entries = last_run([
        server("fares", came_from=FROM_SERVER_LIST),
        server("claude.ai Example Mail", "needs-auth")], KINDS, (ACCOUNT,))
    assert [entry.state for entry in entries] == [CONNECTED, DISABLED]


# A tool that no source names now.


def test_a_connector_no_run_has_named_yet_is_not_seen():
    assert unseen("account:claude.ai Example Mail") == Entry(
        "account:claude.ai Example Mail", ACCOUNT, "Example Mail", NOT_SEEN)


def test_a_connector_no_run_has_named_is_disabled_while_they_are_off():
    mail = unseen("account:claude.ai Example Mail", (ACCOUNT,))
    assert mail.state == DISABLED
    assert unseen("account:claude.ai Example Mail",
                  (CONNECTION,)).state == NOT_SEEN
    assert unseen("connection:fares", (CONNECTION, ACCOUNT)) is None


@pytest.mark.parametrize("id", [
    "connection:fares", "built-in:Read", "own:theophilus", "account:",
    "account", "calendar", ""])
def test_any_other_tool_that_is_not_named_is_no_longer_there(id):
    assert unseen(id) is None


# The four together, in the composition's order.


def together(listed, seen):
    return ToolRegistry((
        lambda: own(["search_memory", "present_file"]),
        lambda: connections(listed), lambda: last_run(seen, KINDS),
        lambda: built_in(TOOLS))).read()


def test_the_permission_tool_is_not_registered_even_if_a_run_lists_it():
    entries = together([], [server(
        "theophilus", came_from=FROM_TOOL_SERVER,
        tools=["approve", "present_file", "search_memory"])])
    assert entries[0].id == "own:theophilus"
    assert entries[0].state == CONNECTED
    assert [tool.name for tool in entries[0].tools] == ["search_memory",
                                                        "present_file"]
    assert "approve" not in repr(entries)


def test_a_connection_removed_since_the_run_is_not_registered():
    seen = [server("fares", came_from=FROM_SERVER_LIST, tools=["search"]),
            server("trains", "failed", came_from=FROM_SERVER_LIST)]
    entries = [entry for entry in together(["trains", "ferries"], seen)
               if entry.kind == CONNECTION]
    assert [(entry.title, entry.state) for entry in entries] == [
        ("trains", FAILED), ("ferries", NOT_SEEN)]


def test_every_entry_can_be_told_from_every_other_by_its_id():
    # One name under three kinds.
    entries = together(["Read", "fares"], [server("fares"), server("Read")])
    ids = [entry.id for entry in entries]
    assert len(set(ids)) == len(ids) == 1 + 2 + 2 + 9
    assert json.dumps(ids)
