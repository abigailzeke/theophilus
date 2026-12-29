"""What Claude Code sends, recorded from real runs of the version the
recording names, and sent again here byte for byte: the way it opens, its
calls of each of the agent's tools, and the older handshake it falls back to
when a server refuses it. The key and the host are this test's own."""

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


def _held(answer):
    """A tool's own result."""
    status, held = answer
    assert status == 200 and held["result"]["isError"] is False
    return held["result"]["structuredContent"]


def test_it_opens_and_finds_the_agents_tools(send):
    status, held = send("discover")
    assert status == 200
    assert held["result"]["supportedVersions"] == ["2026-07-28"]
    status, held = send("list")
    assert status == 200
    assert [tool["name"] for tool in held["result"]["tools"]] == \
        ["search_text", "read_message", "read_profile", "list_what_happened",
         "read_event", "list_episodes", "read_episode", "read_moments",
         "read_instructions", "keep_moment", "edit_instructions"]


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


def test_its_search_finds_a_word_inside_a_sentence_without_spaces(send,
                                                                  memory):
    """Asked in English, with the one word in Japanese."""
    text = ("\u6628\u65e5\u306f\u6e2f\u3067\u7530\u4e2d\u3055\u3093"
            "\u306b\u4f1a\u3063\u305f")
    record(memory, "something else", text)
    [row] = _held(send("search_japanese"))["rows"]
    assert (row["id"], row["text"]) == ("message:2", text)


def test_its_edit_is_of_the_instructions_it_read(send):
    """Told something for good. The call sent once more, as after a stop,
    makes no second version."""
    assert _held(send("instructions"))["instructions"] == {
        "version": 0, "text": ""}
    for _ in range(2):
        assert _held(send("edit"))["version"] == 1
    assert _held(send("instructions"))["instructions"]["text"] == (
        "Always write temperatures in Celsius for the user, never in "
        "Fahrenheit.")


def test_it_keeps_a_moment_and_replaces_one(send, memory):
    """What it chose to keep, unasked, and what it sent when there was no
    room for another."""
    for _ in range(2):
        assert _held(send("keep"))["moment_id"] == "moment:1"
    memory.keep_moment("Something else", "Why", "moment:1")
    for _ in range(2):
        assert _held(send("replace")) == {
            "moment_id": "moment:1", "version": 3, "count": 1, "limit": 30}
    [row] = _held(send("moments"))["rows"]
    assert row["what"].startswith("The user played the cello today")


def test_with_a_wrong_key_both_its_ways_of_opening_are_refused(send):
    for name in ("discover", "initialize"):
        status, held = send(name, key="0" * 64)
        assert (status, held["error"]["code"]) == (401, -32600)


def test_its_older_handshake_is_told_the_revision(send):
    status, held = send("initialize")
    assert (status, held["error"]["code"]) == (400, -32020)
    assert "2026-07-28" in held["error"]["message"]
