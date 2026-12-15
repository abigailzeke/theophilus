"""The Provider port's adapter for Claude Code and the Tool server's search
tool: with a Tool server, every message's run allows the search tool
unasked, by --allowedTools and its full name, and nothing else of the
server; with none, nothing is allowed; a memory prompt allows nothing. Run
against a recording of Claude Code 2.1.341, replayed through the fake
runner of test_claude_code.py (docs/theophilus.md, 5.2 and 6.2.1, steps
18 to 24)."""

import http.client
import json

import pytest

from fakes import FakeMemory
from test_claude_code import LATER, FakeRunner, recorded, value
from theophilus.adapters.outbound.claude_code import ClaudeCodeProvider
from theophilus.tool_server import SEARCH_TOOL, ToolServer

URL = "http://127.0.0.1:24680/mcp"

# The search tool, by its full name, which a message's run allows unasked.
ALLOWED_TOOL = f"mcp__theophilus__{SEARCH_TOOL}"


@pytest.mark.parametrize("settings", [
    {"tool_server": URL, "search_tool": SEARCH_TOOL},
    {"tool_server": URL, "search_tool": SEARCH_TOOL,
     "permission_tool": "approve", "connectors": False},
], ids=["a tool server", "a tool server and its permission tool"])
def test_with_a_tool_server_the_search_tool_alone_is_allowed_unasked(
        settings):
    runner = FakeRunner(recorded("message-resume-not-found"),
                        recorded("message-slash-unmatched"))
    ClaudeCodeProvider(runner, **settings).submit(LATER)
    assert len(runner.starts) == 2
    for args, _, _ in runner.starts:
        assert args.count("--allowedTools") == 1
        assert value(args, "--allowedTools") == \
            "mcp__theophilus__search_memory"
        at = args.index("--allowedTools")
        # The flag takes several values: the next argument is a flag of
        # its own, so it names the one tool.
        assert args[at + 2].startswith("--")
        assert json.loads(value(args, "--mcp-config"))["mcpServers"][
            "theophilus"] == {"type": "http", "url": URL, "alwaysLoad": True}
        assert not any(arg in ("mcp__theophilus", "mcp__theophilus__*")
                       for arg in args)
        assert "--dangerously-skip-permissions" not in args
        assert value(args, "--permission-mode") == "default"


def test_the_tool_servers_tools_alone_are_loaded_from_the_start():
    runner = FakeRunner(recorded("message-resumed"))
    ClaudeCodeProvider(runner, tool_server=URL, mcp_servers=lambda: [
        {"name": "fares", "type": "http",
         "url": "https://fares.example/mcp"}]).submit(LATER)
    [(args, _, _)] = runner.starts
    assert json.loads(value(args, "--mcp-config")) == {"mcpServers": {
        "fares": {"type": "http", "url": "https://fares.example/mcp"},
        "theophilus": {"type": "http", "url": URL, "alwaysLoad": True}}}


def test_the_permission_tool_is_never_allowed_unasked():
    runner = FakeRunner(recorded("message-resumed"))
    ClaudeCodeProvider(runner, tool_server=URL, search_tool=SEARCH_TOOL,
                       permission_tool="approve").submit(LATER)
    [(args, _, _)] = runner.starts
    assert value(args, "--permission-prompt-tool") == \
        "mcp__theophilus__approve"
    assert value(args, "--allowedTools") == "mcp__theophilus__search_memory"


def test_with_no_tool_server_nothing_is_allowed_unasked():
    runner = FakeRunner(recorded("message-resumed"))
    ClaudeCodeProvider(runner, mcp_servers=lambda: [
        {"name": "fares", "type": "http",
         "url": "https://fares.example/mcp"}]).submit(LATER)
    [(args, _, _)] = runner.starts
    assert "--allowedTools" not in args
    assert not any("search_memory" in arg for arg in args)


def test_a_memory_prompt_allows_nothing_even_with_a_tool_server():
    runner = FakeRunner(recorded("background"))
    ClaudeCodeProvider(runner, tool_server=URL,
                       search_tool=SEARCH_TOOL).background(
        "Give the number of wheels a bicycle has.",
        {"type": "object", "properties": {"wheels": {"type": "integer"}}})
    [(args, _, _)] = runner.starts
    assert "--allowedTools" not in args
    assert value(args, "--tools") == ""


def test_the_tool_allowed_is_the_one_the_tool_server_lists():
    server = ToolServer(FakeMemory())
    server.start()
    try:
        connection = http.client.HTTPConnection(*server.address, timeout=10)
        connection.request("POST", "/mcp", body=json.dumps(
            {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).encode(),
            headers={"Content-Type": "application/json"})
        [tool] = json.loads(connection.getresponse().read())["result"][
            "tools"]
        connection.close()
    finally:
        server.stop()
    assert ALLOWED_TOOL == f"mcp__theophilus__{tool['name']}"
    assert tool["name"] == SEARCH_TOOL
