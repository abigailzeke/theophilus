"""A submission with no tools through the Claude Code adapter, replayed
through the fake runner as test_claude_code.py replays the rest: the run has
no built-in tool, no MCP server, none of the account's connectors, no
permission tool and nothing allowed unasked, reads neither the MCP server
list nor the setting that allows every shell command, and hands its tool
list to no one; it is a message's run in every other way, in the
session's conversation and in the Workspace, with the session context
appended (docs/theophilus.md, 5.4)."""

import json

from test_claude_code import (
    CONTEXT,
    FakeRunner,
    conversation,
    provider,
    recorded,
    value,
)
from theophilus.adapters.outbound.claude_code import TOOLS
from theophilus.ports.provider import Submission

SESSION = "first-words-session"
INSTRUCTION = "This is Theophilus, the program you run in, and not the user."
WORDS = Submission(SESSION, CONTEXT, INSTRUCTION, tools=False)
WORKSPACE = "/Users/sample/Theophilus"


class Counted:
    """A callable that counts its calls and gives what it is given."""

    def __init__(self, gives):
        self.gives = gives
        self.calls = 0

    def __call__(self, *args):
        self.calls += 1
        return self.gives


def started(submission=WORDS, **settings):
    """The starts of one submission's runs, a conversation not found and
    then begun, with the reply and the pieces streamed."""
    runner = FakeRunner(recorded("message-resume-not-found"),
                        recorded("message-slash-as-text"))
    pieces = []
    chosen = provider(runner, workspace=WORKSPACE, **settings)
    reply = chosen.submit(submission, pieces.append)
    return runner.starts, reply, pieces


def test_a_run_with_no_tools_has_no_tool_no_server_and_no_connector():
    starts, _, _ = started()
    for args, _, _ in starts:
        assert value(args, "--tools") == ""
        assert "--mcp-config" not in args
        assert "--strict-mcp-config" in args
        assert "--allowedTools" not in args
        assert "--permission-prompt-tool" not in args
        assert json.loads(value(args, "--settings")) == {
            "autoMemoryEnabled": False, "disableAllHooks": True,
            "autoCompactEnabled": False, "disableClaudeAiConnectors": True}


def test_a_run_with_no_tools_is_in_the_sessions_conversation_and_workspace():
    starts, reply, pieces = started()
    (resume, _, first_cwd), (new, text, second_cwd) = starts
    assert value(resume, "--resume") == value(new, "--session-id") == \
        conversation(SESSION)
    assert first_cwd == second_cwd == WORKSPACE
    assert f"--append-system-prompt={CONTEXT}" in new
    assert text == INSTRUCTION
    assert reply.text and "".join(pieces) == reply.text


def test_a_run_with_no_tools_reads_neither_the_list_nor_the_setting():
    servers = Counted([{"name": "calendar", "type": "http",
                        "url": "https://example.com/mcp"}])
    setting = Counted(True)
    tools = Counted(None)
    starts, _, _ = started(mcp_servers=servers, every_shell_command=setting,
                           on_tools=tools, connectors=True)
    assert (servers.calls, setting.calls, tools.calls) == (0, 0, 0)
    assert all("Bash" not in args for args, _, _ in starts)


def test_a_message_keeps_its_tools_beside_a_run_with_none():
    message = Submission(SESSION, CONTEXT, INSTRUCTION)
    starts, _, _ = started(message)
    for args, _, _ in starts:
        assert value(args, "--tools") == ",".join(TOOLS)
        assert "--mcp-config" in args
        assert "--permission-prompt-tool" in args
