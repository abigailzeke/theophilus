"""The Provider port's adapter for Claude Code: no run loads a settings
source of the provider's own, and hooks are off in every run. Every run
the adapter starts, a message's run, its start anew when the conversation
is not found, and a memory prompt, with the setting that allows every
shell command on and off, passes --setting-sources= as one argument with
an empty value, and "disableAllHooks": true in the one object it passes to
--settings: the flags a run of Claude Code 2.1.337 took, with no hook run
and no instruction file or rule loaded, on a Mac. Everything about MCP
servers and the account's connectors is as before. Run against the
recordings of Claude Code 2.1.341, replayed through the fake runner of
test_claude_code.py."""

import json

import pytest

from test_claude_code import (
    LATER,
    PROMPT,
    SCHEMA,
    SLASH_CLEAR,
    WAITED_FOR,
    WITH_CONNECTORS,
    FakeRunner,
    provider,
    recorded,
    value,
)
from theophilus.adapters.outbound.claude_code import (
    ClaudeCodeProvider,
)

NO_SOURCE = "--setting-sources="


def starts(kind, on, connectors=False):
    """The arguments of each start of one run of kind: "message", one
    start that continues the conversation; "anew", the two starts of a
    message whose conversation is not found; or "memory", a memory
    prompt."""
    if kind == "memory":
        runner = FakeRunner(recorded("background"))
        provider(runner, connectors=connectors,
                 every_shell_command=lambda: on).background(PROMPT, SCHEMA)
    elif kind == "anew":
        runner = FakeRunner(recorded("message-resume-not-found"),
                            recorded("message-slash-as-text"))
        provider(runner, connectors=connectors,
                 every_shell_command=lambda: on).submit(SLASH_CLEAR)
    else:
        runner = FakeRunner(recorded("message-resumed"))
        provider(runner, connectors=connectors,
                 every_shell_command=lambda: on).submit(LATER)
    return [args for args, _, _ in runner.starts]


KINDS = [("message", True), ("message", False), ("anew", True),
         ("anew", False), ("memory", True), ("memory", False)]


@pytest.mark.parametrize("kind, on", KINDS)
def test_no_run_loads_a_settings_source(kind, on):
    for args in starts(kind, on):
        assert args.count(NO_SOURCE) == 1
        assert "--setting-sources" not in args
        assert "project" not in args
        assert args.index(NO_SOURCE) == args.index("--verbose") + 1


@pytest.mark.parametrize("kind, on", KINDS)
@pytest.mark.parametrize("connectors", [True, False])
def test_hooks_are_off_in_every_run(kind, on, connectors):
    for args in starts(kind, on, connectors):
        assert args.count("--settings") == 1
        settings = json.loads(value(args, "--settings"))
        assert settings["disableAllHooks"] is True
        assert settings["autoMemoryEnabled"] is False
        # The connectors as before: kept out only by their own setting, in
        # a message's run, and always in a memory prompt's.
        kept_out = kind == "memory" or not connectors
        assert settings.get("disableClaudeAiConnectors") is \
            (True if kept_out else None)
        # A message's run says how it uses subagents and, with the
        # connectors on, waits for them.
        assert set(settings) == {"autoMemoryEnabled", "disableAllHooks"} | \
            ({"disableClaudeAiConnectors"} if kept_out else set()) | \
            (set() if kind == "memory" else
             {"autoCompactEnabled", *WAITED_FOR})
        assert settings.get("env") == (
            None if kind == "memory" else
            (WAITED_FOR if kept_out else WITH_CONNECTORS)["env"])


@pytest.mark.parametrize("kind, on", KINDS)
def test_the_mcp_flags_are_as_they_were(kind, on):
    for args in starts(kind, on):
        assert "--strict-mcp-config" in args
        if kind == "memory":
            assert "--mcp-config" not in args
        else:
            assert json.loads(value(args, "--mcp-config")) == {
                "mcpServers": {"theophilus": {
                    "type": "http", "url": "http://127.0.0.1:8765/mcp",
                    "alwaysLoad": True}}}


def test_a_messages_run_under_the_setting_word_for_word():
    [args] = starts("message", True)
    assert args[:11] == [
        "-p", "--output-format", "stream-json", "--verbose", NO_SOURCE,
        "--strict-mcp-config", "--disable-slash-commands", "--model",
        "haiku", "--max-turns", "3"]
    assert value(args, "--settings") == json.dumps(
        {"autoMemoryEnabled": False, "disableAllHooks": True,
         "autoCompactEnabled": False, "disableClaudeAiConnectors": True,
         "permissions": {"deny": ["Agent(web-fetch)"]},
         "env": {"CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1",
                 "CLAUDE_CODE_FORK_SUBAGENT": "0",
                 "CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH": "1"}})


def test_a_memory_prompt_word_for_word():
    [args] = starts("memory", False)
    assert args[:15] == [
        "-p", "--output-format", "stream-json", "--verbose", NO_SOURCE,
        "--strict-mcp-config", "--disable-slash-commands", "--model",
        "haiku", "--max-turns", "3", "--tools", "", "--no-session-persistence",
        "--settings"]
    assert args[15] == json.dumps(
        {"autoMemoryEnabled": False, "disableAllHooks": True,
         "disableClaudeAiConnectors": True})


def test_a_provider_made_with_nothing_but_its_runner_keeps_them_too():
    runner = FakeRunner(recorded("message-resumed"))
    ClaudeCodeProvider(runner).submit(LATER)
    [(args, _, _)] = runner.starts
    assert NO_SOURCE in args and "--setting-sources" not in args
    assert json.loads(value(args, "--settings")) == {
        "autoMemoryEnabled": False, "disableAllHooks": True,
        "autoCompactEnabled": False, **WITH_CONNECTORS}
