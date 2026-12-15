"""The Tool server over the real memory: Mind Palace through the Memory
port's adapter, holding a made-up session consolidated with canned answers
(tool_server_support.py). A search gives the memory's rows, and a search
that arrives on the server's thread while a message's run is in flight
neither fails nor waits for the turn to end (docs/theophilus.md, 5.2 and
6.2.1, steps 18 to 24; docs/mind-palace.md, 5.2, one lock)."""

import http.client
import json
import threading
import time
from datetime import timedelta

import pytest

from theophilus.ports.provider import Reply
from theophilus.tool_server import EMPTY, SEARCH_TOOL, ToolServer
from theophilus.use_cases.chat_turn import chat_turn
from tool_server_support import (
    AT,
    EPISODES,
    EVENT,
    FACT,
    LARK_AND_ANA,
    filled_memory,
)


@pytest.fixture
def memory(tmp_path):
    made = filled_memory(tmp_path / "memory")
    yield made
    made.close()


@pytest.fixture
def tools(memory):
    server = ToolServer(memory)
    server.start()
    yield server
    server.stop()


def call(tools, arguments, timeout=10):
    """Calls the search tool over HTTP, and gives the result's text and
    whether it is an error."""
    connection = http.client.HTTPConnection(*tools.address, timeout=timeout)
    connection.request("POST", "/mcp", body=json.dumps({
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": SEARCH_TOOL, "arguments": arguments}}).encode(),
        headers={"Content-Type": "application/json",
                 "MCP-Protocol-Version": "2025-11-25"})
    response = connection.getresponse()
    data = json.loads(response.read())
    connection.close()
    assert response.status == 200
    [block] = data["result"]["content"]
    return block["text"], data["result"]["isError"]


def test_a_search_by_words_gives_the_memorys_rows(tools):
    text, error = call(tools, {"words": "boat"})
    assert error is False
    rows = json.loads(text)
    at = "2026-12-03T18:15+08:00"
    assert [(row["id"], row["kind"], row.get("time")) for row in rows] == [
        ("entity:2", "entity", None), ("event:1", "event", at),
        ("episode:2", "episode", at), ("episode:1", "episode", at)]
    assert f"- {FACT}" in rows[0]["text"]
    assert [row["text"] for row in rows[1:]] == [EVENT, EPISODES[1],
                                                 EPISODES[0]]


def test_a_search_by_entity_and_a_row_opened_give_the_memorys_rows(tools):
    text, error = call(tools, {"entity": "Ana Lima"})
    rows = json.loads(text)
    assert not error
    assert rows[0]["id"] == "entity:2"
    assert rows[0]["text"].startswith("[2] Ana Lima, the user")
    assert {"id": "relationship:1", "kind": "relationship",
            "text": "Lark [1] and Ana Lima [2]"} in rows
    text, error = call(tools, {"of": "event:1"})
    assert not error
    assert [row["text"] for row in json.loads(text)] == list(EPISODES)


def test_a_search_of_the_real_memory_that_finds_nothing_says_so(tools):
    assert call(tools, {"words": "lighthouse"}) == (EMPTY, False)


def test_a_search_the_real_memory_refuses_gives_its_reason(tools):
    text, error = call(tools, {"words": "boat", "entity": "Ana Lima"})
    assert error is True
    assert text.startswith("The memory refused this search: ")
    text, error = call(tools, {"of": "event:99"})
    assert error is True and "event:99" in text


class SearchingProvider:
    """A provider whose run, like Claude Code's, calls the search tool on
    the Tool server while the message's turn waits for its reply."""

    def __init__(self, tools):
        self.tools = tools
        self.found = None
        self.took = None

    def submit(self, submission, on_text=None):
        began = time.monotonic()
        self.found = call(self.tools, {"words": "Wren"}, timeout=5)
        self.took = time.monotonic() - began
        return Reply("Your boat is called Wren.", None, None)

    def background(self, prompt, schema):
        raise AssertionError("no memory prompt is run")


def test_a_search_during_a_turn_neither_fails_nor_waits_for_it(memory, tools):
    provider = SearchingProvider(tools)
    sessions = iter(f"session-{number}" for number in range(2, 9))
    clock = iter(AT + timedelta(days=1, minutes=minute)
                 for minute in range(9))
    turn = threading.Thread(target=chat_turn, args=(
        "What is my boat called?", "m-1"), kwargs=dict(
        memory=memory, provider=provider, names=lambda: LARK_AND_ANA,
        new_session=lambda: next(sessions), clock=lambda: next(clock)))
    turn.start()
    turn.join(15)
    assert not turn.is_alive()
    text, error = provider.found
    assert error is False and EVENT in text
    assert provider.took < 5
    # The turn went on to its end, and recorded the reply.
    assert [message.text for message in memory.read_messages(2)] == [
        "Your boat is called Wren.", "What is my boat called?"]
