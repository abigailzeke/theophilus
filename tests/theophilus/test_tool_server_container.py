"""The whole path of a memory search against the real provider: the real
memory, holding a made-up session consolidated with canned answers, the
Tool server on this machine's loopback address, and the adapter starting
Claude Code in the proof container, as its agent account, by the
container's launcher. Since the composition root does not wire the Tool server
yet, the test puts the parts together itself. Skipped unless
THEOPHILUS_PROOF_CONTAINER names the running container, as in

    THEOPHILUS_PROOF_CONTAINER=theophilus-proof pytest -s \\
        tests/theophilus/test_tool_server_container.py

Inside the container, Claude Code reaches this machine's loopback address
at host.docker.internal, which Docker Desktop forwards to it, and sends
that name, with the port, as the Host: the Tool server is given it, and
listens on the loopback address alone, on a port above 20000. The context
the run is given holds nothing of the boat, so its name is only in the
memory. The run uses the smallest model, at most five turns, and keeps the
account's connectors and plugins out: one message, which looks for its
conversation and then starts it, so two starts of Claude Code. The search
tool is loaded from the start, so the agent calls it with no ToolSearch
before it. With -s, it prints what Claude Code listed at its start, the
agent's calls, the rows it was given and its answer."""

import json
import os
import random
import uuid

import pytest

import theophilus.tool_server as tool_server
from theophilus.adapters.outbound.claude_code import (
    ChildProcessRunner,
    ClaudeCodeProvider,
)
from theophilus.ports.provider import Submission
from tool_server_support import BOAT, filled_memory

CONTAINER = os.environ.get("THEOPHILUS_PROOF_CONTAINER")

# The search tool, by its full name, which a message's run allows unasked.
ALLOWED_TOOL = f"mcp__theophilus__{tool_server.SEARCH_TOOL}"

pytestmark = pytest.mark.skipif(
    not CONTAINER, reason="needs the proof container: set "
                          "THEOPHILUS_PROOF_CONTAINER to its name")

CONTEXT = ("# The profile of Lark, the agent\n\nLark is a calm, brief agent.\n\n"
           "# The profile of Ana Lima, the user\n\nAna Lima lives in Westbury "
           "and likes old maps.")
QUESTION = ("What name did I give my sailing boat? Look it up in your memory, "
            "and answer in one short sentence.")

# How the container reaches this machine's loopback address.
HOST = "host.docker.internal"


class Recording:
    """A Runner that keeps every line of every run's output."""

    def __init__(self, runner):
        self.runner = runner
        self.lines = []

    def start(self, args, input, cwd):
        return _Teed(self.runner.start(args, input, cwd), self.lines)


class _Teed:
    def __init__(self, run, lines):
        self.run = run
        self.lines = lines

    def output(self):
        for line in self.run.output():
            self.lines.append(line)
            yield line

    def wait(self):
        return self.run.wait()

    def errors(self):
        return self.run.errors()

    def stop(self):
        self.run.stop()


def served(memory):
    """The Tool server over memory, on the loopback address and a port
    above 20000, answering to the name the container reaches it by."""
    for _ in range(20):
        port = random.randint(20001, 60999)
        try:
            return tool_server.ToolServer(memory, port=port,
                                          hosts=[f"{HOST}:{port}"])
        except OSError:
            continue
    raise AssertionError("no port above 20000 was free")


def test_the_agent_searches_the_memory_and_answers_from_it(tmp_path,
                                                           monkeypatch):
    seen = []
    parse = tool_server._Handler.parse_request

    def noted(handler):
        taken = parse(handler)
        headers = getattr(handler, "headers", None)
        seen.append((headers.get("Host") if headers else None,
                     headers.get("MCP-Protocol-Version") if headers else None,
                     taken))
        return taken

    monkeypatch.setattr(tool_server._Handler, "parse_request", noted)
    memory = filled_memory(tmp_path / "memory")
    tools = served(memory)
    tools.start()
    port = tools.address[1]
    try:
        assert tools.address[0] == "127.0.0.1" and port > 20000
        runner = Recording(ChildProcessRunner(
            ("docker", "exec", "-i", "-u", "theophilus", CONTAINER,
             "run-as-agent", "claude")))
        provider = ClaudeCodeProvider(
            runner, tool_server=f"http://{HOST}:{port}/mcp",
            search_tool=tool_server.SEARCH_TOOL, connectors=False,
            model="haiku", max_turns=5, timeout=180)
        reply = provider.submit(Submission(
            f"container-search-{uuid.uuid4()}", CONTEXT, QUESTION))
    finally:
        tools.stop()
        memory.close()
    events = [json.loads(line) for line in runner.lines
              if line.startswith("{")]
    init = next(event for event in events if event.get("type") == "system"
                and event.get("subtype") == "init")
    calls = [block for event in events if event.get("type") == "assistant"
             for block in event["message"]["content"]
             if block.get("type") == "tool_use"]
    results = [block for event in events if event.get("type") == "user"
               for block in (event.get("message") or {}).get("content") or []
               if isinstance(block, dict)
               and block.get("type") == "tool_result"]
    result = [event for event in events if event.get("type") == "result"][-1]
    print("\nmcp_servers:", init.get("mcp_servers"))
    print("tools, MCP:", [name for name in init["tools"]
                          if name.startswith("mcp__")])
    print("tools, built-in:", [name for name in init["tools"]
                               if not name.startswith("mcp__")])
    print("model:", init.get("model"))
    for call in calls:
        print("call:", call["name"], json.dumps(call["input"]))
    for given in results:
        print("given:", json.dumps(given.get("content"))[:1500])
    print("answer:", reply.text)
    print("permission_denials:", result.get("permission_denials"))
    print("requests seen (Host, MCP-Protocol-Version, taken):", seen)
    assert ALLOWED_TOOL in init["tools"]
    names = [call["name"] for call in calls]
    assert ALLOWED_TOOL in names
    # Loaded from the start: no ToolSearch before the first search.
    assert "ToolSearch" not in names[:names.index(ALLOWED_TOOL)]
    assert not result.get("permission_denials")
    assert BOAT.lower() in reply.text.lower()
    assert {host for host, _, taken in seen if taken} == {f"{HOST}:{port}"}
