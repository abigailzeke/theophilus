"""The Provider port's adapter for Claude Code, for permission requests:
the Tool server's entry carries a timeout 60 seconds longer than the run's
own, so that Claude Code never cuts a request waiting for the user first;
the names of the tools it allows unasked come from whoever makes the
adapter, as the permission tool's does; and the tool list of each
message's run is handed out as the run starts. Run against recordings of
Claude Code 2.1.341, replayed through the fake runner of
test_claude_code.py."""

import ast
import json
from pathlib import Path

import pytest

from test_claude_code import LATER, FakeRunner, changed, recorded, value
from theophilus.adapters.outbound import claude_code
from theophilus.adapters.outbound.claude_code import (
    ENTRY_MARGIN,
    ClaudeCodeProvider,
)
from theophilus.run_limits import Limits

URL = "http://127.0.0.1:24680/mcp"
INIT_TOOLS = ("Bash", "Edit", "Read", "ToolSearch", "Write",
              "mcp__theophilus__proof_value")


def entry(args):
    return json.loads(value(args, "--mcp-config"))["mcpServers"]["theophilus"]


@pytest.mark.parametrize("ceiling, milliseconds", [
    (600, 660000), (0.05, 60050), (180, 240000), (1.5, 61500),
])
def test_the_tool_servers_entry_waits_a_minute_longer_than_the_run(
        ceiling, milliseconds):
    runner = FakeRunner(recorded("message-resumed"))
    ClaudeCodeProvider(runner, tool_server=URL, permission_tool="approve",
                       limits=Limits(ceiling=ceiling)).submit(LATER)
    [(args, _, _)] = runner.starts
    assert entry(args) == {"type": "http", "url": URL, "alwaysLoad": True,
                           "timeout": milliseconds}
    assert isinstance(entry(args)["timeout"], int)
    assert ENTRY_MARGIN == 60


def test_a_run_with_no_limit_gives_the_entry_none():
    runner = FakeRunner(recorded("message-resumed"))
    ClaudeCodeProvider(runner, tool_server=URL).submit(LATER)
    [(args, _, _)] = runner.starts
    assert "timeout" not in entry(args)


def test_no_other_servers_entry_is_given_a_timeout():
    runner = FakeRunner(recorded("message-resumed"))
    ClaudeCodeProvider(runner, tool_server=URL, limits=Limits(ceiling=600),
                       mcp_servers=lambda: [
                           {"name": "fares", "type": "http",
                            "url": "https://fares.example/mcp"}]).submit(LATER)
    [(args, _, _)] = runner.starts
    assert json.loads(value(args, "--mcp-config"))["mcpServers"]["fares"] == \
        {"type": "http", "url": "https://fares.example/mcp"}


def test_a_memory_prompt_has_no_tool_server_and_no_entry():
    runner = FakeRunner(recorded("background"))
    ClaudeCodeProvider(runner, tool_server=URL, unasked=("search_memory",),
                       timeout=300).background(
        "Give the number of wheels a bicycle has.",
        {"type": "object", "properties": {"wheels": {"type": "integer"}}})
    [(args, _, _)] = runner.starts
    assert "--mcp-config" not in args and "--allowedTools" not in args


def test_the_tool_allowed_unasked_is_the_one_it_is_given():
    runner = FakeRunner(recorded("message-resumed"))
    ClaudeCodeProvider(runner, tool_server=URL, unasked=("find_in_memory",),
                       permission_tool="decide").submit(LATER)
    [(args, _, _)] = runner.starts
    assert value(args, "--allowedTools") == "mcp__theophilus__find_in_memory"
    assert value(args, "--permission-prompt-tool") == \
        "mcp__theophilus__decide"


def test_with_no_tool_given_unasked_nothing_is_allowed_unasked():
    runner = FakeRunner(recorded("message-resumed"))
    ClaudeCodeProvider(runner, tool_server=URL,
                       permission_tool="approve").submit(LATER)
    [(args, _, _)] = runner.starts
    assert "--allowedTools" not in args


def test_a_tool_given_unasked_with_no_tool_server_allows_nothing():
    runner = FakeRunner(recorded("message-resumed"))
    ClaudeCodeProvider(runner, unasked=("search_memory",)).submit(LATER)
    [(args, _, _)] = runner.starts
    assert "--allowedTools" not in args


def test_the_adapter_no_longer_reaches_into_the_tool_server():
    source = Path(claude_code.__file__).read_text(encoding="utf-8")
    imported = {node.module for node in ast.walk(ast.parse(source))
                if isinstance(node, ast.ImportFrom)}
    assert "theophilus.tool_server" not in imported
    assert not hasattr(claude_code, "ALLOWED_TOOL")
    assert not hasattr(claude_code, "SEARCH_TOOL")


def test_each_message_runs_tool_list_is_handed_out():
    told = []
    runner = FakeRunner(recorded("message-resume-not-found"),
                        recorded("message-slash-unmatched"))
    ClaudeCodeProvider(runner, tool_server=URL,
                       on_tools=told.append).submit(LATER)
    assert told and all(isinstance(tools, tuple) for tools in told)
    runner = FakeRunner(recorded("message-resumed"))
    told = []
    ClaudeCodeProvider(runner, on_tools=told.append).submit(LATER)
    assert told == [INIT_TOOLS]


def test_a_tool_list_that_is_not_a_list_of_names_hands_out_names_alone():
    told = []

    def odd(event):
        if event.get("subtype") == "init":
            event["tools"] = ["Bash", 7, None, "mcp__fares__check"]
        return event

    runner = FakeRunner(changed("message-resumed", odd))
    ClaudeCodeProvider(runner, on_tools=told.append).submit(LATER)
    assert told == [("Bash", "mcp__fares__check")]

    def none(event):
        if event.get("subtype") == "init":
            event["tools"] = "Bash"
        return event

    told.clear()
    ClaudeCodeProvider(FakeRunner(changed("message-resumed", none)),
                       on_tools=told.append).submit(LATER)
    assert told == []


def test_a_memory_prompts_tool_list_is_not_handed_out():
    told = []
    ClaudeCodeProvider(FakeRunner(recorded("background")),
                       on_tools=told.append).background(
        "Give the number of wheels a bicycle has.",
        {"type": "object", "properties": {"wheels": {"type": "integer"}}})
    assert told == []
