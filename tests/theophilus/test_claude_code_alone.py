"""The Provider port's adapter for Claude Code with no Tool server and no
permission tool, as Theophilus starts it until the Tool server and
Guardrails stand: the agent has no tool of Theophilus's, and a call that
needs approval is denied by Claude Code itself. And the agent's built-in
tools, which every message's run names by --tools. Run against a recording of
Claude Code 2.1.341, replayed through the fake runner of
test_claude_code.py."""

import json

import pytest

from test_claude_code import LATER, LATER_REPLY, FakeRunner, recorded, value
from theophilus.adapters.outbound.claude_code import (
    TOOLS,
    ClaudeCodeProvider,
)


def test_with_no_tool_server_no_server_of_theophilus_is_configured():
    runner = FakeRunner(recorded("message-resumed"))
    reply = ClaudeCodeProvider(runner).submit(LATER)
    assert reply.text == LATER_REPLY
    [(args, _, _)] = runner.starts
    assert json.loads(value(args, "--mcp-config")) == {"mcpServers": {}}
    assert "--permission-prompt-tool" not in args
    assert value(args, "--permission-mode") == "default"
    # With the connectors on, by default, the run is not held to its own
    # servers, so that they reach it.
    assert "--strict-mcp-config" not in args


def test_with_no_tool_server_the_mcp_server_list_is_still_passed():
    runner = FakeRunner(recorded("message-resumed"))
    ClaudeCodeProvider(runner, mcp_servers=lambda: [
        {"name": "fares", "type": "http",
         "url": "https://fares.example/mcp"}]).submit(LATER)
    [(args, _, _)] = runner.starts
    assert json.loads(value(args, "--mcp-config")) == {"mcpServers": {
        "fares": {"type": "http", "url": "https://fares.example/mcp"}}}


def test_with_no_tool_server_its_name_is_still_reserved():
    # Left out of the run, where it once failed the message: the name stays
    # the Tool server's.
    runner = FakeRunner(recorded("message-resumed"))
    ClaudeCodeProvider(runner, mcp_servers=lambda: [
        {"name": "theophilus", "type": "http",
         "url": "https://other.example/mcp"}]).submit(LATER)
    [(args, _, _)] = runner.starts
    assert json.loads(value(args, "--mcp-config")) == {"mcpServers": {}}


def test_a_tool_server_with_no_permission_tool_is_configured_alone():
    runner = FakeRunner(recorded("message-resumed"))
    ClaudeCodeProvider(runner, tool_server="http://127.0.0.1:9000/mcp"
                       ).submit(LATER)
    [(args, _, _)] = runner.starts
    assert json.loads(value(args, "--mcp-config")) == {"mcpServers": {
        "theophilus": {"type": "http", "url": "http://127.0.0.1:9000/mcp",
                       "alwaysLoad": True}}}
    assert "--permission-prompt-tool" not in args


def test_a_permission_tool_needs_the_tool_server_it_is_served_from():
    with pytest.raises(ValueError):
        ClaudeCodeProvider(FakeRunner(), permission_tool="approve")


# The agent's built-in tools.


@pytest.mark.parametrize("settings", [
    {}, {"tool_server": "http://127.0.0.1:9000/mcp",
         "permission_tool": "approve", "connectors": False}],
    ids=["alone", "with the tool server"])
def test_every_message_runs_with_the_designs_built_in_tools_alone(settings):
    runner = FakeRunner(recorded("message-resume-not-found"),
                        recorded("message-slash-unmatched"))
    ClaudeCodeProvider(runner, **settings).submit(LATER)
    for args, _, _ in runner.starts:
        assert args.count("--tools") == 1
        assert value(args, "--tools") == \
            "Read,Write,Edit,Glob,Grep,Bash,WebSearch,WebFetch,ToolSearch," \
            "Agent"


def test_the_tools_name_the_one_that_starts_subagents_and_none_that_schedules(
        ):
    assert set(TOOLS) == {"Read", "Write", "Edit", "Glob", "Grep", "Bash",
                          "WebSearch", "WebFetch", "ToolSearch", "Agent"}


def test_a_memory_prompt_still_has_no_tool():
    runner = FakeRunner(recorded("background"))
    ClaudeCodeProvider(runner).background(
        "Give the colour of a ripe lemon, in one word, and the number of "
        "legs a spider has.", {"type": "object"})
    [(args, _, _)] = runner.starts
    assert args.count("--tools") == 1 and value(args, "--tools") == ""
