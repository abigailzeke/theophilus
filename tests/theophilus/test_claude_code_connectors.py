"""The account's connectors in a message's run, through the
Claude Code adapter, replayed through the fake runner of
test_claude_code.py.

With the connectors on, a message's run is started without
--strict-mcp-config, which skips every server but those of --mcp-config,
the account's connectors among them, and with Claude Code's startup made to
wait for them: MCP_CONNECTION_NONBLOCKING and MCP_CONNECT_TIMEOUT_MS, in the
env block of the run's --settings, which is no limit on the wait (up to
about thirty seconds while a connector does not answer).
Nothing else comes in with them: what the environment could bring is shut
in the same block, and the run still loads no settings source, by
--setting-sources with an empty value, which is what keeps out a server of
the configuration directory's .claude.json, of user or of local scope, one
of a .mcp.json in the Workspace or above it, and every plugin's, as runs of
Claude Code 2.1.337 showed. With the connectors off,
in the run of the first words and in every memory prompt, a run is started
as before.

And what each message's run saw: the MCP servers its system/init event
names, handed to on_servers, each with its name, its state and its source
as Claude Code gives them, and where it came from: the Tool server, the
MCP server list, the account, or anywhere else. The recordings' init
events are given servers where a test needs them, in the shape runs of
Claude Code 2.1.337 gave: {"name", "status", "source"}."""

import json

import pytest

from test_claude_code import (
    LATER,
    MESSAGE_ENV,
    PROMPT,
    SCHEMA,
    WAITED_FOR,
    FakeRunner,
    provider,
    recorded,
    value,
)
from theophilus.adapters.outbound.claude_code import (
    CONNECT_BATCH_MS,
    CONNECTORS_ENV,
    SUBAGENT_MODEL,
    SUBAGENT_MODEL_FORCE,
    ClaudeCodeProvider,
)
from theophilus.ports.provider import SUBAGENTS, Submission

WAITED = {"MCP_CONNECTION_NONBLOCKING": "0",
          "MCP_CONNECT_TIMEOUT_MS": str(CONNECT_BATCH_MS)}
FARES = {"name": "fares", "type": "http", "url": "https://fares.example/mcp"}
WORDS = Submission("first-words-session", "", "Write your first words.",
                   tools=False)

# The servers a run of Claude Code 2.1.337 named with the connectors on, the
# connectors' names made up: the Tool server and a server of the list by
# --mcp-config, as "dynamic", and two connectors, as "claudeai", one of
# them not signed in.
SEEN = [{"name": "theophilus", "status": "connected", "source": "dynamic"},
        {"name": "fares", "status": "pending", "source": "dynamic"},
        {"name": "claude.ai Example Mail", "status": "connected",
         "source": "claudeai"},
        {"name": "claude.ai Example Board", "status": "needs-auth",
         "source": "claudeai"}]


def with_servers(recording, servers):
    """recording, its system/init event naming servers."""
    lines = []
    for line in recording["stdout"]:
        event = json.loads(line)
        if event.get("type") == "system" and event.get("subtype") == "init":
            event["mcp_servers"] = servers
            line = json.dumps(event)
        lines.append(line)
    return {**recording, "stdout": lines}


def message_args(**settings):
    runner = FakeRunner(recorded("message-resumed"))
    provider(runner, **settings).submit(LATER)
    [(args, _, _)] = runner.starts
    return args


def settings_of(args):
    return json.loads(value(args, "--settings"))


# -------------------------------------------- 1. the connectors, waited for

def test_with_the_connectors_on_a_message_is_not_held_to_its_own_servers():
    args = message_args(connectors=True)
    assert "--strict-mcp-config" not in args
    assert "disableClaudeAiConnectors" not in settings_of(args)


def test_with_the_connectors_on_startup_waits_for_them():
    args = message_args(connectors=True)
    assert settings_of(args)["env"] == MESSAGE_ENV
    assert {name: CONNECTORS_ENV[name] for name in WAITED} == WAITED
    assert CONNECT_BATCH_MS == 5000


def test_the_wait_sits_beside_the_subagents_model():
    args = message_args(connectors=True,
                        chosen_models=lambda: {SUBAGENTS: "haiku"})
    assert settings_of(args)["env"] == {
        **MESSAGE_ENV, SUBAGENT_MODEL: "haiku",
        SUBAGENT_MODEL_FORCE: "1"}


def test_with_the_connectors_off_a_message_waits_for_none():
    args = message_args(connectors=False)
    assert "--strict-mcp-config" in args
    assert settings_of(args) == {"autoMemoryEnabled": False,
                                 "disableAllHooks": True,
                                 "autoCompactEnabled": False,
                                 "disableClaudeAiConnectors": True,
                                 **WAITED_FOR}


@pytest.mark.parametrize("connectors", [True, False])
def test_the_first_words_have_no_server_and_no_connector(connectors):
    runner = FakeRunner(recorded("message-resumed"))
    provider(runner, connectors=connectors).submit(WORDS)
    [(args, _, _)] = runner.starts
    assert "--strict-mcp-config" in args and "--mcp-config" not in args
    assert settings_of(args) == {"autoMemoryEnabled": False,
                                 "disableAllHooks": True,
                                 "autoCompactEnabled": False,
                                 "disableClaudeAiConnectors": True}


@pytest.mark.parametrize("connectors", [True, False])
def test_a_memory_prompt_has_no_server_and_no_connector(connectors):
    runner = FakeRunner(recorded("background"))
    provider(runner, connectors=connectors).background(PROMPT, SCHEMA)
    [(args, _, _)] = runner.starts
    assert "--strict-mcp-config" in args and "--mcp-config" not in args
    assert settings_of(args) == {"autoMemoryEnabled": False,
                                 "disableAllHooks": True,
                                 "disableClaudeAiConnectors": True}


def test_a_provider_made_with_its_runner_alone_has_the_connectors():
    runner = FakeRunner(recorded("message-resumed"))
    ClaudeCodeProvider(runner).submit(LATER)
    [(args, _, _)] = runner.starts
    assert "--strict-mcp-config" not in args
    assert settings_of(args)["env"] == MESSAGE_ENV


# ------------------------------------------ 2. and nothing else with them

def test_with_the_connectors_on_no_settings_source_is_loaded():
    args = message_args(connectors=True)
    assert args.count("--setting-sources=") == 1
    assert not any(arg.startswith("--setting-sources") and
                   arg != "--setting-sources=" for arg in args)
    assert not {"--plugin-dir", "--plugin-url", "--add-dir",
                "--agents"} & set(args)


def test_with_the_connectors_on_the_run_is_given_the_two_lists_alone():
    args = message_args(connectors=True, mcp_servers=lambda: [FARES])
    assert json.loads(value(args, "--mcp-config")) == {"mcpServers": {
        "fares": {"type": "http", "url": "https://fares.example/mcp"},
        "theophilus": {"type": "http", "url": "http://127.0.0.1:8765/mcp",
                       "alwaysLoad": True}}}


# ------------------------------------------------ 4. what each run saw

def seen(recording_servers, **settings):
    """What on_servers was handed for one message's run whose init named
    recording_servers."""
    handed = []
    runner = FakeRunner(with_servers(recorded("message-resumed"),
                                     recording_servers))
    provider(runner, connectors=True, on_servers=handed.append,
             mcp_servers=lambda: [FARES], **settings).submit(LATER)
    return handed


def test_each_server_the_run_named_is_handed_with_where_it_came_from():
    assert seen(SEEN) == [(
        {"name": "theophilus", "status": "connected", "source": "dynamic",
         "from": "tool_server"},
        {"name": "fares", "status": "pending", "source": "dynamic",
         "from": "server_list"},
        {"name": "claude.ai Example Mail", "status": "connected",
         "source": "claudeai", "from": "account"},
        {"name": "claude.ai Example Board", "status": "needs-auth",
         "source": "claudeai", "from": "account"})]


def test_a_server_from_anywhere_else_is_said_as_other():
    assert seen([
        {"name": "planted", "status": "connected", "source": "user"},
        {"name": "plugin:x:y", "status": "connected", "source": "plugin"},
        {"name": "unknown", "status": "connected", "source": "dynamic"},
        {"name": "fares", "status": "connected", "source": "project"},
    ]) == [(
        {"name": "planted", "status": "connected", "source": "user",
         "from": "other"},
        {"name": "plugin:x:y", "status": "connected", "source": "plugin",
         "from": "other"},
        {"name": "unknown", "status": "connected", "source": "dynamic",
         "from": "other"},
        {"name": "fares", "status": "connected", "source": "project",
         "from": "other"})]


def test_a_name_is_never_taken_for_a_source():
    # A connector named like a server of the list, or like the Tool server,
    # is the account's: the source decides, and the name never does.
    assert [server["from"] for server in seen([
        {"name": "theophilus", "status": "connected", "source": "claudeai"},
        {"name": "fares", "status": "connected", "source": "claudeai"},
    ])[0]] == ["account", "account"]


def test_with_no_source_the_names_the_run_was_given_decide():
    assert [server["from"] for server in seen([
        {"name": "theophilus", "status": "connected"},
        {"name": "fares", "status": "connected"},
        {"name": "claude.ai Example Mail", "status": "connected"},
    ])[0]] == ["tool_server", "server_list", "other"]


def test_an_entry_that_is_not_a_server_is_left_out():
    assert seen(["fares", {"status": "connected"}, {"name": 3},
                 {"name": "fares", "status": 7, "source": ["x"]}]) == [(
        {"name": "fares", "status": None, "source": None,
         "from": "server_list"},)]


@pytest.mark.parametrize("name", ["", " ", " \t\n"], ids=ascii)
def test_a_server_with_no_name_is_left_out_and_a_named_one_kept(name):
    # By the one rule of what a server's name is, whoever lists it.
    assert [[server["name"] for server in servers] for servers in seen([
        {"name": name, "status": "connected", "source": "claudeai"},
        {"name": "claude.ai Example Mail", "status": "connected",
         "source": "claudeai"},
        {"name": name, "status": "connected", "source": "dynamic"},
        {"name": " fares", "status": "connected", "source": "dynamic"}])
        ] == [["claude.ai Example Mail", " fares"]]


def test_a_run_that_named_none_hands_none():
    assert seen([]) == [()]


def test_what_on_servers_raises_never_stops_the_run():
    def refuses(servers):
        raise RuntimeError("no")
    runner = FakeRunner(with_servers(recorded("message-resumed"), SEEN))
    reply = provider(runner, connectors=True, on_servers=refuses).submit(
        LATER)
    assert reply.text


def test_the_first_words_and_a_memory_prompt_hand_nothing():
    handed = []
    runner = FakeRunner(with_servers(recorded("message-resumed"), SEEN))
    provider(runner, connectors=True, on_servers=handed.append).submit(WORDS)
    runner = FakeRunner(with_servers(recorded("background"), SEEN))
    provider(runner, connectors=True, on_servers=handed.append).background(
        PROMPT, SCHEMA)
    assert handed == []
