"""A stand-in for Claude Code, as a program: `python module_claude.py FOLDER`,
which Theophilus starts with the arguments of a run, as
THEOPHILUS_PROVIDER_COMMAND has it.

It calls the tools that the test has written for the next message in
FOLDER/calls.json, one after the other, as Claude Code does: each by its line
in the stream, then by a request to the permission tool with the call's ID,
and then, where that allows it, by the call itself, over MCP, to the server
that the run was given, with the same ID. The name of a call is mcp__, the
server's name, __ and the tool's, with each character of the two outside
A-Z, a-z, 0-9, "_" and "-" made "_", as Claude Code 2.1.357 names it, and the
server is asked by the tool's own name. A call is {"server", "tool",
"given"}, with "subagent" where a subagent makes it, and "unseen" where the
stream never gives it, as where the agent's shell makes it. The reply is what
each call was answered, a line each, or READY for none. What each process was
started with, and what came of its calls, is a line of FOLDER/runs.jsonl.

A conversation that is not there is begun by the process after, as Claude
Code has it: one whose --resume names none ends at once. No model is called."""

import asyncio
import json
import re
import sys
import urllib.request
import uuid
from pathlib import Path

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

RECORDINGS = Path(__file__).with_name("recordings")
READY = "Nothing was asked of any tool."


def recorded(name):
    return json.loads((RECORDINGS / f"{name}.json").read_text("utf-8"))


def full_name(server, tool):
    return "__".join(["mcp", *(re.sub(r"[^A-Za-z0-9_-]", "_", name)
                               for name in (server, tool))])


def value(args, flag):
    return args[args.index(flag) + 1]


def say(*events):
    for event in events:
        print(json.dumps(event), flush=True)


def permitted(url, tool, name, given, ident):
    """The answer of the Tool server's permission tool to a call."""
    asked = urllib.request.Request(url, json.dumps({
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": tool, "arguments": {
            "tool_name": name, "input": given, "tool_use_id": ident}}
    }).encode(), {"Content-Type": "application/json",
                  "mcp-protocol-version": "2025-11-25"})
    with urllib.request.urlopen(asked, timeout=60) as answer:
        return json.loads(
            json.load(answer)["result"]["content"][0]["text"])


async def asked_of(server, call):
    """What call gives of a server of the run, by the SDK's client."""
    async with httpx2.AsyncClient(headers=server.get("headers", {}),
                                  trust_env=False, timeout=60) as http, \
            Client(streamable_http_client(server["url"], http_client=http)
                   ) as client:
        return await call(client)


def tools_of(server):
    """The names of a server's tools, or None where it cannot be reached."""
    async def every(client):
        found, page = [], await client.list_tools()
        while True:
            found += [tool.name for tool in page.tools]
            if page.next_cursor is None:
                return found
            page = await client.list_tools(cursor=page.next_cursor)
    try:
        return asyncio.run(asked_of(server, every))
    except Exception:
        return None


def called(server, name, given, ident):
    result = asyncio.run(asked_of(server, lambda client: client.call_tool(
        name, given, meta={"claudecode/toolUseId": ident})))
    return " ".join(block.text for block in result.content)


def main(folder, args):
    text = sys.stdin.read()
    servers = {} if "--mcp-config" not in args else json.loads(
        Path(value(args, "--mcp-config")).read_text())["mcpServers"]
    run = {"args": args, "text": text, "servers": servers, "results": []}
    begun = folder / "conversations"
    known = begun.read_text().split() if begun.exists() else []
    if "--resume" in args and value(args, "--resume") not in known:
        with (folder / "runs.jsonl").open("a") as runs:
            print(json.dumps(run), file=runs)
        missing = recorded("message-resume-not-found")
        print(*missing["stdout"], sep="\n")
        print(missing["stderr"], file=sys.stderr)
        return missing["code"]
    if "--session-id" in args:
        with begun.open("a") as held:
            print(value(args, "--session-id"), file=held)
    init, *_, result = [json.loads(line) for line in
                        recorded("message-resumed")["stdout"]]
    offered = {name: tools_of(server) for name, server in servers.items()}
    say({**init, "tools": ["Read", *(
        full_name(name, tool) for name, tools in offered.items()
        for tool in tools or ())],
        "mcp_servers": [{"name": name, "source": "dynamic",
                         "status": "failed" if tools is None else "connected"}
                        for name, tools in offered.items()]})
    calls = folder / "calls.json"
    for call in json.loads(calls.read_text()) if calls.exists() else []:
        name = full_name(call["server"], call["tool"])
        ident = f"toolu_{uuid.uuid4().hex}"
        whose = {"parent_tool_use_id": None} if "subagent" not in call else {
            "parent_tool_use_id": "toolu_started",
            "agent_id": call["subagent"]}
        if not call.get("unseen"):
            say({"type": "assistant", **whose, "message": {
                "role": "assistant", "content": [{
                    "type": "tool_use", "id": ident, "name": name,
                    "input": call["given"]}]}})
        answer = permitted(
            servers["theophilus"]["url"], value(
                args, "--permission-prompt-tool").rpartition("__")[2],
            name, call["given"], ident)
        came = answer.get("message") if answer["behavior"] == "deny" else \
            called(servers[call["server"]], call["tool"], call["given"],
                   ident)
        run["results"].append({"id": ident, "answer": answer, "came": came})
        say({"type": "user", **whose, "message": {
            "role": "user", "content": [{
                "type": "tool_result", "tool_use_id": ident,
                "is_error": answer["behavior"] == "deny",
                "content": came}]}})
    reply = "\n".join(each["came"] for each in run["results"]) or READY
    with (folder / "runs.jsonl").open("a") as runs:
        print(json.dumps(run), file=runs)
    say({"type": "stream_event", "event": {
        "type": "content_block_delta", "index": 0,
        "delta": {"type": "text_delta", "text": reply}},
        "parent_tool_use_id": None},
        {"type": "assistant", "parent_tool_use_id": None, "message": {
            "role": "assistant", "model": init["model"],
            "content": [{"type": "text", "text": reply}]}},
        {**result, "result": reply})
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), sys.argv[2:]))
