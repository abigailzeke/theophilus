"""What Claude Code sends, recorded from real runs of the version the
recording names, and sent again here byte for byte: the way it opens, its
calls of the two read tools, and the older handshake it falls back to when a
server refuses it. The key and the host are this test's own."""

import http.client
import json
from pathlib import Path

import pytest

from support import AGENT_KEY, record

RECORDED = json.loads((Path(__file__).parent / "recordings" /
                       "claude-code.json").read_text(encoding="utf-8"))


@pytest.fixture
def send(server):
    def send(name, key=AGENT_KEY):
        request = RECORDED["requests"][name]
        own = {"<key>": f"Bearer {key}", "<host>": f"127.0.0.1:{server.port}"}
        connection = http.client.HTTPConnection("127.0.0.1", server.port,
                                                timeout=10)
        connection.putrequest("POST", "/mcp", skip_host=True,
                              skip_accept_encoding=True)
        for header, value in request["headers"]:
            connection.putheader(header, own.get(value, value))
        connection.endheaders(request["body"].encode("utf-8"))
        answer = connection.getresponse()
        held = json.loads(answer.read())
        connection.close()
        return answer.status, held
    return send


def test_it_opens_and_finds_the_agents_tools(send):
    status, held = send("discover")
    assert status == 200
    assert held["result"]["supportedVersions"] == ["2026-07-28"]
    status, held = send("list")
    assert status == 200
    assert [tool["name"] for tool in held["result"]["tools"]] == \
        ["search_text", "read_message", "read_moments", "read_instructions",
         "keep_moment", "edit_instructions"]


def test_its_search_finds_a_message_and_its_read_opens_it(send, memory):
    text = "the piano tuner comes on thursday, his name is Mr Abelard"
    record(memory, *["something else"] * 5, text)
    status, held = send("search")
    assert status == 200 and held["result"]["isError"] is False
    [row] = held["result"]["structuredContent"]["rows"]
    assert (row["id"], row["text"]) == ("message:6", text)
    status, held = send("read")
    assert status == 200
    assert held["result"]["structuredContent"]["message"]["text"] == text


def test_with_a_wrong_key_both_its_ways_of_opening_are_refused(send):
    for name in ("discover", "initialize"):
        status, held = send(name, key="0" * 64)
        assert (status, held["error"]["code"]) == (401, -32600)


def test_its_older_handshake_is_told_the_revision(send):
    status, held = send("initialize")
    assert (status, held["error"]["code"]) == (400, -32020)
    assert "2026-07-28" in held["error"]["message"]
