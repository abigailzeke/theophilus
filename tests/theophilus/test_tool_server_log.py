"""Every method of the Tool server is recorded, one tool_server · request
for each request, by its HTTP method, its JSON-RPC method, its status, the
tool and what came of a call, and its level; and the search's own call of
the memory, as the composition root wires it (docs/theophilus.md, 8.2)."""

import socket
import threading

import pytest

from fakes import FakeMemory
from log_support import eventually, fake_log  # noqa: F401
from test_tool_server import ROWS, Server, host, initialize
from theophilus.guardrails import Decided, allow, deny
from theophilus.recording import Correlation, Recorder
from theophilus.tool_server import SEARCH_TOOL

PERMISSION = "approve"


def requests(log, count):
    return eventually(lambda: len(log.named("tool_server", "request")) >=
                      count and log.named("tool_server", "request")) or \
        log.named("tool_server", "request")


def described(entry):
    assert entry.outcome == ("failed" if entry.level == "error" else
                             "refused" if entry.fields["status"] >= 400
                             else "ok")
    return (entry.fields.get("method"), entry.fields.get("rpc"),
            entry.fields.get("status"), entry.fields.get("tool"),
            entry.fields.get("result"), entry.level)


@pytest.fixture
def served(fake_log):
    decisions = []

    def permissions(tool_name, input, tool_use_id):
        return decisions.pop(0)

    recorder = Recorder(fake_log)
    memory = FakeMemory(rows=ROWS)
    server = Server(recorder.proxy(memory, "tool_server", "memory",
                                   stamp="current"),
                    permission_tool=PERMISSION, permissions=permissions,
                    log=fake_log)
    server.fake = memory
    server.decisions = decisions
    yield server
    server.stop()


def test_the_protocols_own_methods_are_debug(served, fake_log):
    served.rpc("initialize", initialize("2025-11-25"))
    served.post({"jsonrpc": "2.0", "method": "notifications/initialized"})
    served.rpc("ping")
    served.rpc("tools/list")
    served.rpc("server/discover", {},
               headers={"MCP-Protocol-Version": "2026-07-28"})
    served.rpc("unknown/method")
    assert [described(entry) for entry in requests(fake_log, 6)] == [
        ("POST", "initialize", 200, None, None, "debug"),
        ("POST", "notifications/initialized", 202, None, None, "debug"),
        ("POST", "ping", 200, None, None, "debug"),
        ("POST", "tools/list", 200, None, None, "debug"),
        ("POST", "server/discover", 400, None, None, "debug"),
        ("POST", "-", 200, None, None, "debug")]
    assert all(entry.duration_ms is not None
               for entry in fake_log.named("tool_server", "request"))


def test_each_result_of_a_search_is_a_call_at_info(served, fake_log):
    served.call({"words": "SENTINEL boat"})
    served.fake.rows = ()
    served.call({"entity": "Ana Lima"})
    served.call({"entity": "Ana", "words": "both"})
    served.fake.close()
    served.call({"date": "2026-12-11"})
    assert [described(entry) for entry in requests(fake_log, 4)] == [
        ("POST", "tools/call", 200, SEARCH_TOOL, result, "info")
        for result in ("rows", "empty", "refused", "memory_unavailable")]
    retrieved = fake_log.named("tool_server", "memory.retrieve")
    assert [(entry.fields.get("key"), entry.fields.get("rows"),
             entry.outcome, entry.level) for entry in retrieved] == [
        ("words", sum(row.kind != "more" for row in ROWS), "ok", "info"),
        ("entity", 0, "ok", "info"),
        (None, None, "SearchRefused", "warning"),
        ("date", None, "MemoryUnavailable", "error")]
    entries = repr(fake_log.entries)
    for words in ("SENTINEL", "Ana", "2026-12-11"):
        assert words not in entries


def test_a_permission_call_is_recorded_with_its_answer_and_its_call(
        served, fake_log):
    served.decisions += [Decided(allow(), "grant"),
                         Decided(deny("No."), "no_turn")]
    for call in ("toolu_01A", "a call ID that is no word"):
        served.call({"tool_name": "Bash", "input": {"command": "ls"},
                     "tool_use_id": call}, name=PERMISSION)
    first, second = requests(fake_log, 2)
    assert described(first) == ("POST", "tools/call", 200, PERMISSION,
                                "allow", "info")
    assert described(second)[4] == "deny"
    assert first.fields["call"] == "toolu_01A"
    assert "call" not in second.fields


@pytest.mark.parametrize("lines, body, status", [
    (["POST /mcp HTTP/1.0", "HOST", "Content-Type: application/json",
      "Content-Length: 1"], b"{", 400),
    (["POST /mcp HTTP/1.0", "HOST", "Origin: http://evil.example",
      "Content-Type: application/json", "Content-Length: 2"], b"{}", 403),
    (["POST /other HTTP/1.0", "HOST"], b"", 404),
    # A GET of the endpoint is the stream the protocol lets a server
    # refuse, kept below a warning: test_tool_server_stream_refused.py.
    (["PUT /mcp HTTP/1.0", "HOST"], b"", 405),
    (["POST /mcp HTTP/1.0", "HOST", "Content-Type: application/json"], b"",
     411),
    (["POST /mcp HTTP/1.0", "HOST", "Content-Type: application/json",
      "Content-Length: 99999999"], b"", 413),
    (["POST /mcp HTTP/1.0", "HOST", "Content-Type: text/plain",
      "Content-Length: 2"], b"{}", 415),
    (["POST /mcp HTTP/1.0", "Host: evil.example"], b"", 421),
    (["BREW /mcp HTTP/1.0", "HOST"], b"", 501),
], ids=["not json", "origin", "path", "method", "no length", "too large",
        "not json's type", "host", "unknown method"])
def test_each_refusal_is_recorded_once(served, fake_log, lines, body,
                                       status):
    lines = [f"Host: {host(served.tools)}" if line == "HOST" else line
             for line in lines]
    with socket.create_connection(served.tools.address,
                                  timeout=10) as connection:
        connection.sendall("\r\n".join(lines).encode() + b"\r\n\r\n" + body)
        while connection.recv(65536):
            pass
    [entry] = requests(fake_log, 1)
    assert entry.fields["status"] == status
    assert entry.level == ("error" if status >= 500 else "warning")
    assert entry.outcome == ("failed" if status >= 500 else "refused")
    assert "evil" not in repr(fake_log.entries)


def test_its_search_is_stamped_with_the_message_being_answered(served,
                                                               fake_log):
    recorder = served.tools.memory._recorder
    served.tools.log = recorder.stamped()
    served.tools.begin = recorder.bound
    recorder._set_current(Correlation(message_id="m-3", session="s-1"))
    served.call({"words": "boat"})
    [request] = requests(fake_log, 1)
    [retrieved] = fake_log.named("tool_server", "memory.retrieve")
    assert (request.message_id, retrieved.message_id) == ("m-3", "m-3")
    assert retrieved.session == "s-1"


class Slow(FakeMemory):
    """A memory whose search waits until it is let go."""

    def __init__(self):
        super().__init__(rows=ROWS)
        self.started = threading.Event()
        self.go = threading.Event()

    def retrieve(self, search):
        self.started.set()
        self.go.wait(5)
        return super().retrieve(search)


def test_a_call_that_outlives_its_turn_stays_with_its_own(fake_log):
    recorder = Recorder(fake_log)
    slow = Slow()
    server = Server(recorder.proxy(slow, "tool_server", "memory",
                                   stamp="current"),
                    log=recorder.stamped(), begin=recorder.bound)
    try:
        first = Correlation(message_id="m-1", session="s-1")
        recorder._set_current(first)
        calling = threading.Thread(target=lambda: server.call(
            {"words": "boat"}))
        calling.start()
        assert slow.started.wait(5)
        recorder._clear_current(first)
        recorder._set_current(Correlation(message_id="m-2", session="s-1"))
        slow.go.set()
        calling.join(5)
    finally:
        server.stop()
    [request] = requests(fake_log, 1)
    [retrieved] = fake_log.named("tool_server", "memory.retrieve")
    assert (request.message_id, retrieved.message_id) == ("m-1", "m-1")


def test_a_request_with_no_turn_running_as_it_arrives_belongs_to_none(
        fake_log):
    recorder = Recorder(fake_log)
    server = Server(recorder.proxy(FakeMemory(rows=ROWS), "tool_server",
                                   "memory", stamp="current"),
                    log=recorder.stamped(), begin=recorder.bound)
    try:
        server.call({"words": "boat"})
    finally:
        server.stop()
    assert all(entry.message_id is None for entry in requests(fake_log, 1))
