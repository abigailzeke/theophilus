"""The two eras of the protocol: a client that opens with initialize has the
same two operations as one of the newest revision, and no session is kept for
either."""

import json

import pytest

from support import AGENT_KEY, EDIT, READ, Agent, send

OLDER = "2025-11-25"


@pytest.fixture
def port(serve, pad):
    return serve(pad).port


@pytest.mark.parametrize("mode, revision", [("auto", "2026-07-28"),
                                            ("legacy", OLDER)])
def test_the_page_is_written_and_read_in_each_era(port, mode, revision):
    agent = Agent(port, mode=mode)

    async def all_of_it(client):
        listed = await client.list_tools()
        await client.call_tool(EDIT, {"add": "milk"})
        return client.protocol_version, [
            each.name for each in listed.tools], (
                await client.call_tool(READ)).structured_content["text"]
    assert agent.ask(all_of_it) == (revision, [READ, EDIT], "milk")


def older(port, method, params=None, id=1, more=()):
    """A request as an older client sends it, with no handshake before it."""
    asked = {"jsonrpc": "2.0", "method": method, "params": params or {}}
    if id is not None:
        asked["id"] = id
    return send(port, [
        ("Host", f"127.0.0.1:{port}"),
        ("Authorization", f"Bearer {AGENT_KEY}"),
        ("Content-Type", "application/json"),
        ("Accept", "application/json, text/event-stream"), *more],
        json.dumps(asked).encode())


def test_no_session_is_kept_for_a_client_that_opens_with_initialize(port):
    status, said, body = older(port, "initialize", {
        "protocolVersion": OLDER, "capabilities": {},
        "clientInfo": {"name": "a test", "version": "1"}})
    assert status == 200 and OLDER.encode() in body
    assert "mcp-session-id" not in said
    status, said, _ = older(port, "notifications/initialized", id=None)
    assert status == 202 and "mcp-session-id" not in said
    # Whoever comes next, with no handshake or with a session of another
    # service's, is answered all the same.
    for more in ([], [("MCP-Protocol-Version", OLDER)],
                 [("Mcp-Session-Id", "a" * 32)]):
        status, said, body = older(port, "tools/list", more=more)
        assert status == 200 and READ.encode() in body
        assert "mcp-session-id" not in said


def test_there_is_no_stream_to_open_and_no_session_to_end(port):
    for method in ("GET", "DELETE"):
        status, said, _ = send(port, [
            ("Host", f"127.0.0.1:{port}"),
            ("Authorization", f"Bearer {AGENT_KEY}"),
            ("Accept", "text/event-stream")], method=method)
        assert (status, said["allow"]) == (405, "POST")
