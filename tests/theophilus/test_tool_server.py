"""The Tool server over real HTTP, on the loopback address and a port the
system picks, with the fake memory behind it: the handshake, the tool list,
a call and what it gives back, each error and each refusal, who may reach
it, and how it starts and stops."""

import http.client
import json
import select
import socket
import sys
import threading
import time
from datetime import datetime, timedelta, timezone

import pytest

from fakes import FakeLog, FakeMemory
from log_support import eventually, requests_logged
from theophilus import tool_server
from theophilus.http_guard import LOOPBACK
from theophilus.ports.memory import (
    MemoryUnavailable,
    Row,
    Search,
    SearchTool,
)
from theophilus.ports.secret_store import MemoryKeyUnavailable
from theophilus.tool_server import (
    BODY_LIMIT,
    EMPTY,
    PROTOCOL_VERSIONS,
    REQUEST_DEADLINE,
    SEARCH_TOOL,
    STOP_WAIT,
    UNAVAILABLE,
    ToolServer,
    rendered,
)

AT = datetime(2026, 12, 3, 18, 15, tzinfo=timezone(timedelta(hours=8)))

ROWS = (
    Row("entity:2", "entity", None,
        "[2] Ana Lima, the user\n\n## Facts\n\n- Ana Lima owns a boat."),
    Row("event:1", "event", AT, "Ana Lima named her boat Wren."),
    Row("more:812", "more", None, "More rows remain."),
)

# The rows above, as a call gives them: one JSON array.
ROWS_GIVEN = (
    '[{"id": "entity:2", "kind": "entity", "text": "[2] Ana Lima, the '
    'user\\n\\n## Facts\\n\\n- Ana Lima owns a boat."}, {"id": "event:1", '
    '"kind": "event", "time": "2026-12-03T18:15+08:00", "text": "Ana Lima '
    'named her boat Wren."}, {"id": "more:812", "kind": "more", "text": '
    '"More rows remain."}]')

TOOL = SearchTool("Reads the memory, by exactly one key.",
                  {"type": "object",
                   "properties": {"words": {"type": "string"}},
                   "additionalProperties": False})

# What an error says, in its own words, which the Model is never shown: a
# path, a key and a traceback's first line.
SECRET_PARTS = ("/srv/theophilus/memory/palace.db",
                "0123456789abcdef0123456789abcdef", "Traceback")
SECRET = " ".join(SECRET_PARTS) + " (most recent call last)"


class Server:
    """A Tool server over memory, served, and a client of it."""

    def __init__(self, memory=None, **settings):
        self.memory = memory if memory is not None else FakeMemory(rows=ROWS)
        self.tools = ToolServer(self.memory, **settings)
        self.tools.start()

    def post(self, body, headers=None, raw=None):
        """Posts body as JSON, or raw as it is, and gives the status, the
        headers and the body as JSON, or as text when it is not JSON."""
        given = {"Content-Type": "application/json",
                 "Accept": "application/json, text/event-stream"}
        given.update(headers or {})
        return self.request("POST", "/mcp", raw if raw is not None
                            else json.dumps(body).encode(), given)

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection(*self.tools.address,
                                                timeout=10)
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        data = response.read()
        connection.close()
        try:
            data = json.loads(data)
        except ValueError:
            data = data.decode()
        return response.status, response.headers, data

    def rpc(self, method, params=None, ident=1, headers=None):
        """Sends a JSON-RPC request, and gives the status and the body."""
        body = {"jsonrpc": "2.0", "id": ident, "method": method}
        if params is not None:
            body["params"] = params
        status, response_headers, data = self.post(body, headers)
        if status == 200:
            assert response_headers["Content-Type"] == "application/json"
        return status, data

    def call(self, arguments, name=SEARCH_TOOL, **more):
        """Calls a tool, with more as further params, and gives the
        result's text and whether it is an error."""
        status, data = self.rpc("tools/call", {
            "name": name, "arguments": arguments, **more})
        assert status == 200 and data["id"] == 1
        [block] = data["result"]["content"]
        assert block["type"] == "text"
        return block["text"], data["result"]["isError"]

    def stop(self):
        self.tools.stop()


@pytest.fixture
def server():
    made = Server()
    yield made
    made.stop()


def exchange(tools, lines, body=b""):
    """Sends a request of exactly the lines given, and gives its status and
    its body as JSON or text."""
    with socket.create_connection(tools.address, timeout=10) as connection:
        connection.sendall("\r\n".join(lines).encode() + b"\r\n\r\n" + body)
        received = b""
        while chunk := connection.recv(65536):
            received += chunk
    head, _, rest = received.partition(b"\r\n\r\n")
    try:
        return int(head.split()[1]), json.loads(rest)
    except ValueError:
        return int(head.split()[1]), rest.decode()


def host(tools, name="127.0.0.1"):
    return f"{name}:{tools.address[1]}"


def initialize(version):
    return {"protocolVersion": version, "capabilities": {},
            "clientInfo": {"name": "a-client", "version": "1.0.0"}}


# The handshake.


@pytest.mark.parametrize("version", PROTOCOL_VERSIONS)
def test_initialize_answers_with_the_revision_asked_for(server, version):
    status, data = server.rpc("initialize", initialize(version))
    assert status == 200
    assert data == {"jsonrpc": "2.0", "id": 1, "result": {
        "protocolVersion": version,
        "capabilities": {"tools": {"listChanged": False}},
        "serverInfo": {"name": "theophilus", "version": "1"}}}


@pytest.mark.parametrize("version", ["2024-11-05", "2025-03-26",
                                     "2026-07-28", "tomorrow"])
def test_initialize_with_another_revision_answers_with_the_latest(server,
                                                                  version):
    assert PROTOCOL_VERSIONS[0] == "2025-11-25"
    status, data = server.rpc("initialize", initialize(version))
    assert data["result"]["protocolVersion"] == "2025-11-25"


@pytest.mark.parametrize("params", [{}, {"protocolVersion": 20251125}])
def test_initialize_with_no_revision_is_invalid_params(server, params):
    status, data = server.rpc("initialize", params)
    assert status == 200
    assert data["error"]["code"] == -32602 and data["id"] == 1


@pytest.mark.parametrize("method", ["notifications/initialized",
                                    "notifications/cancelled",
                                    "notifications/anything"])
def test_a_notification_is_taken_with_202_and_no_body(server, method):
    status, headers, data = server.post({"jsonrpc": "2.0", "method": method})
    assert (status, data) == (202, "")


def test_a_ping_is_answered_with_an_empty_result(server):
    assert server.rpc("ping", ident="p-1") == (
        200, {"jsonrpc": "2.0", "id": "p-1", "result": {}})


@pytest.mark.parametrize("method", ["server/discover", "resources/list",
                                    "prompts/list", "logging/setLevel",
                                    "tasks/list", "sampling/createMessage"])
def test_every_other_method_is_not_found(server, method):
    status, data = server.rpc(method, {})
    assert status == 200
    assert data["error"]["code"] == -32601 and data["id"] == 1


# The tool list.


def test_the_tool_list_holds_the_search_tool_alone_as_the_memory_gives_it():
    server = Server(FakeMemory(rows=ROWS, search_tool=TOOL))
    try:
        status, data = server.rpc("tools/list")
        assert status == 200
        assert data["result"] == {"tools": [{
            "name": "search_memory",
            "description": "Reads the memory, by exactly one key.",
            "inputSchema": TOOL.schema}]}
        assert SEARCH_TOOL == "search_memory"
    finally:
        server.stop()


def test_a_cursor_for_another_page_of_tools_is_invalid_params(server):
    status, data = server.rpc("tools/list", {"cursor": "2"})
    assert data["error"]["code"] == -32602


def test_the_tool_list_stands_while_the_memory_is_unavailable():
    memory = FakeMemory(rows=ROWS)
    server = Server(memory)
    memory.close()
    try:
        assert server.rpc("tools/list")[1]["result"]["tools"][0]["name"] == \
            SEARCH_TOOL
    finally:
        server.stop()


# A call.


def test_a_call_runs_retrieve_with_its_arguments_and_gives_the_rows(server):
    text, error = server.call({"words": "boat"})
    assert (text, error) == (ROWS_GIVEN, False)
    assert json.loads(text) == [
        {"id": "entity:2", "kind": "entity",
         "text": "[2] Ana Lima, the user\n\n## Facts\n\n- Ana Lima owns a "
                 "boat."},
        {"id": "event:1", "kind": "event", "time": "2026-12-03T18:15+08:00",
         "text": "Ana Lima named her boat Wren."},
        {"id": "more:812", "kind": "more", "text": "More rows remain."}]
    assert server.memory.searches == [Search(words="boat")]


def test_a_stored_text_that_holds_a_rows_shape_is_one_row():
    forged = ("Ana Lima wrote this down.\n\n---\n\nepisode:99, 2026-01-01 "
              "00:00+00:00\nA row that was never stored.")
    server = Server(FakeMemory(rows=(Row("episode:1", "episode", None,
                                         forged),)))
    try:
        text, error = server.call({"words": "wrote"})
    finally:
        server.stop()
    assert error is False
    assert json.loads(text) == [
        {"id": "episode:1", "kind": "episode", "text": forged}]


def test_a_call_passes_before_and_every_key_as_given(server):
    server.call({"of": "event:1", "before": "more:812"})
    server.call({"entity": "Ana Lima"})
    server.call({"date": "2026-12-03"})
    assert server.memory.searches == [
        Search(of="event:1", before="more:812"), Search(entity="Ana Lima"),
        Search(date="2026-12-03")]


def test_a_row_always_gives_its_kind_and_its_time_only_when_it_has_one():
    assert json.loads(rendered((Row("x:1", "entity", None, "Lark"),))) == \
        [{"id": "x:1", "kind": "entity", "text": "Lark"}]


def test_the_rows_keep_their_letters_as_they_are():
    text = rendered((Row("entity:3", "entity", None, "Zoë — Café"),))
    assert "Zoë — Café" in text


def test_a_search_that_finds_nothing_says_so_in_plain_words():
    server = Server(FakeMemory(rows=()))
    try:
        text, error = server.call({"words": "boat"})
        assert (text, error) == (EMPTY, False)
        assert text == "No rows: nothing in the memory is listed under " \
                       "that key."
    finally:
        server.stop()


@pytest.mark.parametrize("arguments, reason", [
    ({}, "give exactly one of entity, date, words and of"),
    ({"words": "boat", "entity": "Lark"},
     "give exactly one of entity, date, words and of"),
    ({"of": "event:9"}, "no row has the ID event:9"),
])
def test_a_search_the_memory_refuses_is_a_tool_error_with_its_reason(
        server, arguments, reason):
    text, error = server.call(arguments)
    assert error is True
    assert text == f"The memory refused this search: {reason}"


def test_a_call_with_no_arguments_is_a_search_with_no_key(server):
    status, data = server.rpc("tools/call", {"name": SEARCH_TOOL})
    assert data["result"]["isError"] is True
    assert server.memory.searches == [Search()]


def test_an_argument_the_tool_does_not_take_is_a_tool_error(server):
    text, error = server.call({"words": "boat", "query": "boat"})
    assert error is True
    assert text == ("search_memory takes entity, date, words, of and "
                    "before, and no other argument.")
    assert server.memory.searches == []


class Unavailable(FakeMemory):
    """A memory whose search fails as one that cannot be used does, with a
    message that holds a path, a key and a traceback's first line."""

    def __init__(self, error):
        super().__init__(rows=ROWS)
        self.error = error

    def retrieve(self, search):
        raise self.error(SECRET)


@pytest.mark.parametrize("error", [MemoryUnavailable, MemoryKeyUnavailable])
def test_a_memory_unavailable_is_a_tool_error_that_says_nothing_of_it(
        error, capsys):
    server = Server(Unavailable(error))
    try:
        text, is_error = server.call({"words": "boat"})
    finally:
        server.stop()
    assert (text, is_error) == (UNAVAILABLE, True)
    assert text == "The memory is unavailable, and nothing was searched."
    log = capsys.readouterr().err
    for part in SECRET_PARTS:
        assert part not in text
        assert part not in log


def test_a_closed_memory_is_a_tool_error_too():
    memory = FakeMemory(rows=ROWS)
    server = Server(memory)
    memory.close()
    try:
        assert server.call({"words": "boat"}) == (UNAVAILABLE, True)
    finally:
        server.stop()


class Failing(FakeMemory):
    def retrieve(self, search):
        raise KeyError(SECRET)


def test_anything_else_that_fails_is_an_internal_error_that_says_nothing():
    log = FakeLog()
    server = Server(Failing(rows=ROWS), log=log)
    try:
        status, data = server.rpc("tools/call", {
            "name": SEARCH_TOOL, "arguments": {"words": "boat"}})
        assert server.rpc("ping")[0] == 200
    finally:
        server.stop()
    assert status == 200
    assert data["error"] == {"code": -32603, "message": "Internal error."}
    assert "POST tools/call 200 failed" in requests_logged(log, 2,
                                                           "tool_server")
    assert log.entries[0].fields["error"] == "KeyError"
    assert log.entries[0].level == "error"
    for part in SECRET_PARTS:
        assert part not in repr(log.entries)


@pytest.mark.parametrize("params", [
    {"name": "search", "arguments": {"words": "boat"}},
    {"name": "mcp__theophilus__search_memory", "arguments": {}},
    {"arguments": {"words": "boat"}},
    {"name": SEARCH_TOOL, "arguments": ["boat"]},
    {"name": SEARCH_TOOL, "arguments": "boat"},
], ids=["another name", "the full name", "no name", "a list", "a string"])
def test_a_call_of_no_tool_or_with_no_arguments_object_is_invalid_params(
        server, params):
    status, data = server.rpc("tools/call", params)
    assert status == 200
    assert data["error"]["code"] == -32602
    assert server.memory.searches == []


@pytest.mark.parametrize("params", [[], "x", 3])
def test_params_that_are_not_an_object_are_invalid_params(server, params):
    status, data = server.rpc("tools/list", params)
    assert data["error"]["code"] == -32602


# What is not one JSON-RPC message.


@pytest.mark.parametrize("raw", [b"{", b"\xff\xfe", b"NaN",
                                 b'{"jsonrpc": "2.0", "id": Infinity}'])
def test_a_body_that_is_not_json_is_400_and_a_parse_error(server, raw):
    status, headers, data = server.post(None, raw=raw)
    assert status == 400
    assert data == {"jsonrpc": "2.0", "error": {
        "code": -32700, "message": "Parse error: the body is not JSON."}}


@pytest.mark.parametrize("body", [
    [{"jsonrpc": "2.0", "id": 1, "method": "ping"}],
    None, "ping", {"id": 1, "method": "ping"},
    {"jsonrpc": "1.0", "id": 1, "method": "ping"},
    {"jsonrpc": "2.0", "id": 1, "method": 7},
    {"jsonrpc": "2.0", "id": True, "method": "ping"},
    {"jsonrpc": "2.0", "id": None, "method": "ping"},
    {"jsonrpc": "2.0", "id": 1.5, "method": "ping"},
    {"jsonrpc": "2.0", "id": 1, "result": {}},
    {"jsonrpc": "2.0", "id": 1, "error": {"code": 1, "message": "no"}},
], ids=["a batch", "null", "a string", "no jsonrpc", "jsonrpc 1.0",
        "a method not a string", "an id true", "an id null",
        "an id not whole", "a response", "an error response"])
def test_a_body_that_is_not_one_request_or_notification_is_400(server, body):
    status, headers, data = server.post(body)
    assert status == 400
    assert data["error"]["code"] == -32600 and "id" not in data
    assert server.memory.searches == []


# The protocol version a request names.


@pytest.mark.parametrize("version", PROTOCOL_VERSIONS)
def test_a_request_naming_a_revision_spoken_is_answered(server, version):
    assert server.rpc("ping", headers={"MCP-Protocol-Version": version}
                      )[0] == 200


def test_a_request_naming_no_revision_is_answered(server):
    assert server.rpc("tools/list")[0] == 200


@pytest.mark.parametrize("version", ["2026-07-28", "2025-03-26",
                                     "2024-11-05", "soon"])
def test_a_request_naming_a_revision_not_spoken_is_400(server, version):
    status, data = server.rpc("server/discover",
                              headers={"MCP-Protocol-Version": version})
    assert status == 400
    assert data["error"]["code"] == -32600 and "id" not in data
    assert "2025-11-25" in data["error"]["message"]
    status, data = server.rpc("tools/call", {
        "name": SEARCH_TOOL, "arguments": {"words": "boat"}},
        headers={"MCP-Protocol-Version": version})
    assert status == 400
    assert server.memory.searches == []


# The endpoint and the body.


@pytest.mark.parametrize("method", ["GET", "DELETE", "PUT", "PATCH",
                                    "OPTIONS"])
def test_a_method_but_post_is_405(server, method):
    status, headers, data = server.request(method, "/mcp", headers={
        "Accept": "text/event-stream"})
    assert status == 405 and headers["Allow"] == "POST"
    assert data["error"]["code"] == -32600


def test_head_is_405_and_gets_no_body(server):
    assert exchange(server.tools, [
        "HEAD /mcp HTTP/1.0", f"Host: {host(server.tools)}"]) == (405, "")


@pytest.mark.parametrize("path", ["/", "/mcp/", "/api/messages", "/MCP"])
def test_a_path_but_the_endpoint_is_404(server, path):
    status, headers, data = server.request(
        "POST", path, b'{"jsonrpc": "2.0", "id": 1, "method": "ping"}',
        {"Content-Type": "application/json"})
    assert status == 404
    assert server.request("GET", path)[0] == 404


def test_a_query_is_no_part_of_the_path(server):
    status, headers, data = server.request(
        "POST", "/mcp?x=1", b'{"jsonrpc": "2.0", "id": 1, "method": "ping"}',
        {"Content-Type": "application/json"})
    assert status == 200


@pytest.mark.parametrize("kind", [None, "text/plain", "application/jsonx"])
def test_a_body_not_sent_as_json_is_415(server, kind):
    headers = {} if kind is None else {"Content-Type": kind}
    status, response, data = server.request(
        "POST", "/mcp", b'{"jsonrpc": "2.0", "id": 1, "method": "ping"}',
        headers)
    assert status == 415


def test_json_with_a_charset_is_taken(server):
    status, headers, data = server.post(
        {"jsonrpc": "2.0", "id": 1, "method": "ping"},
        {"Content-Type": "application/json; charset=utf-8"})
    assert status == 200


def test_a_body_with_no_length_is_411(server):
    status, data = exchange(server.tools, [
        "POST /mcp HTTP/1.0", f"Host: {host(server.tools)}",
        "Content-Type: application/json"])
    assert status == 411


def test_a_body_sent_with_a_transfer_encoding_is_411(server):
    body = b'{"jsonrpc": "2.0", "id": 1, "method": "ping"}'
    status, data = exchange(server.tools, [
        "POST /mcp HTTP/1.1", f"Host: {host(server.tools)}",
        "Content-Type: application/json", "Transfer-Encoding: chunked",
        f"Content-Length: {len(body)}"], body)
    assert status == 411


def test_a_length_that_is_not_a_number_is_400(server):
    status, data = exchange(server.tools, [
        "POST /mcp HTTP/1.0", f"Host: {host(server.tools)}",
        "Content-Type: application/json", "Content-Length: ten"])
    assert status == 400


def test_a_body_too_large_is_413_and_is_not_read(server):
    status, data = exchange(server.tools, [
        "POST /mcp HTTP/1.0", f"Host: {host(server.tools)}",
        "Content-Type: application/json",
        f"Content-Length: {BODY_LIMIT + 1}"])
    assert status == 413


def test_a_body_of_the_limit_is_taken(server):
    body = {"jsonrpc": "2.0", "id": 1, "method": "ping", "params": {
        "_meta": {"x": ""}}}
    padding = BODY_LIMIT - len(json.dumps(body).encode())
    body["params"]["_meta"]["x"] = "a" * padding
    raw = json.dumps(body).encode()
    assert len(raw) == BODY_LIMIT
    assert server.post(None, raw=raw)[0] == 200


def test_a_body_shorter_than_its_length_is_400(server):
    with socket.create_connection(server.tools.address,
                                  timeout=10) as connection:
        connection.sendall(
            b"POST /mcp HTTP/1.0\r\nHost: " + host(server.tools).encode()
            + b"\r\nContent-Type: application/json\r\nContent-Length: 99"
              b"\r\n\r\n{\"jsonrpc\": \"2.0\", \"id\": 1, \"method\": "
              b"\"ping\"}")
        connection.shutdown(socket.SHUT_WR)
        received = b""
        while chunk := connection.recv(65536):
            received += chunk
    head, _, body = received.partition(b"\r\n\r\n")
    assert head.startswith(b"HTTP/1.0 400 ")
    assert json.loads(body)["error"]["message"] == \
        "The body is shorter than its length."


# Who may reach it.


@pytest.mark.parametrize("name", ["127.0.0.1", "localhost", "[::1]",
                                  "LocalHost"])
def test_each_loopback_name_with_the_servers_port_is_answered(server, name):
    status, data = exchange(server.tools, [
        "POST /mcp HTTP/1.0", f"Host: {host(server.tools, name)}",
        "Content-Type: application/json", "Content-Length: 45"],
        b'{"jsonrpc": "2.0", "id": 1, "method": "ping"}')
    assert status == 200


def test_a_name_given_to_the_server_is_answered_as_it_is_written():
    server = Server(hosts=["host.docker.internal:24680", "Theo.Example"])
    try:
        for name in ("host.docker.internal:24680", "HOST.docker.internal:24680",
                     "theo.example"):
            status, data = exchange(server.tools, [
                "POST /mcp HTTP/1.0", f"Host: {name}",
                "Content-Type: application/json", "Content-Length: 45"],
                b'{"jsonrpc": "2.0", "id": 1, "method": "ping"}')
            assert status == 200, name
        status, data = exchange(server.tools, [
            "POST /mcp HTTP/1.0", "Host: host.docker.internal:24681",
            "Content-Type: application/json", "Content-Length: 45"],
            b'{"jsonrpc": "2.0", "id": 1, "method": "ping"}')
        assert status == 421
    finally:
        server.stop()


@pytest.mark.parametrize("hosts", [
    [], ["Host: evil.example"], ["Host: 127.0.0.1"], ["Host: 127.0.0.1:1"],
    ["Host: localhost.evil.example"], ["Host: {own}", "Host: {own}"],
    ["Host: 0.0.0.0:{port}"]],
    ids=["missing", "another name", "no port", "another port",
         "a longer name", "twice", "every address"])
def test_a_host_missing_or_not_on_the_list_is_421_and_nothing_is_done(
        server, hosts):
    port = server.tools.address[1]
    lines = ["POST /mcp HTTP/1.0"] + [
        line.format(own=host(server.tools), port=port) for line in hosts] + [
        "Content-Type: application/json", "Content-Length: 99"]
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": SEARCH_TOOL,
                                  "arguments": {"words": "boat"}}}).encode()
    lines[-1] = f"Content-Length: {len(body)}"
    status, data = exchange(server.tools, lines, body)
    assert status == 421
    assert data == {"jsonrpc": "2.0", "error": {
        "code": -32600,
        "message": "This server does not answer to that host name."}}
    assert server.memory.searches == []


@pytest.mark.parametrize("method", ["GET", "POST", "DELETE"])
@pytest.mark.parametrize("path", ["/mcp", "/elsewhere"])
def test_the_host_is_checked_before_anything_else(server, method, path):
    status, data = exchange(server.tools, [
        f"{method} {path} HTTP/1.0", "Host: evil.example"])
    assert status == 421


@pytest.mark.parametrize("origin", [
    "http://evil.example", "http://127.0.0.1:{port}",
    "http://localhost:{port}", "null", ""])
def test_a_request_that_carries_an_origin_is_403_and_nothing_is_done(
        server, origin):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": SEARCH_TOOL,
                                  "arguments": {"words": "boat"}}}).encode()
    status, data = exchange(server.tools, [
        "POST /mcp HTTP/1.0", f"Host: {host(server.tools)}",
        f"Origin: {origin.format(port=server.tools.address[1])}",
        "Content-Type: application/json", f"Content-Length: {len(body)}"],
        body)
    assert status == 403
    assert data["error"]["code"] == -32600 and "id" not in data
    assert server.memory.searches == []


def test_an_origin_is_checked_after_the_host(server):
    status, data = exchange(server.tools, [
        "POST /mcp HTTP/1.0", "Host: evil.example",
        "Origin: http://evil.example"])
    assert status == 421


# Unfinished requests.


def test_the_default_deadline_and_stop_wait():
    assert (REQUEST_DEADLINE, STOP_WAIT) == (10, 5)
    server = ToolServer(FakeMemory())
    try:
        assert (server.deadline, server.stop_wait) == (10, 5)
    finally:
        server.stop()


def test_a_request_whose_head_never_ends_is_let_go():
    server = Server(deadline=0.3)
    try:
        with socket.create_connection(server.tools.address,
                                      timeout=5) as connection:
            connection.sendall(b"POST /mcp HTTP/1.0\r\n")
            began = time.monotonic()
            assert connection.recv(65536) == b""
            assert time.monotonic() - began < 3
        assert server.rpc("ping")[0] == 200
    finally:
        server.stop()


def trickle(tools, head, every=0.1, lasting=4.0):
    """Sends head, then one more byte every so many seconds, for at most
    lasting seconds, until the server answers or closes the connection;
    gives what it answered and how long after head it took."""
    with socket.create_connection(tools.address, timeout=5) as connection:
        connection.sendall(head)
        began = time.monotonic()
        received = b""
        while time.monotonic() - began < lasting:
            ready, _, _ = select.select([connection], [], [], every)
            if ready:
                chunk = connection.recv(65536)
                if not chunk:
                    break
                received += chunk
                continue
            try:
                connection.sendall(b" ")
            except OSError:
                break
        return received, time.monotonic() - began


def test_a_head_that_trickles_is_let_go_at_its_deadline():
    server = Server(deadline=0.5)
    try:
        received, took = trickle(server.tools, b"POST /mcp HTTP/1.0\r\nX: ")
        assert took < 2
        assert received == b""
        assert server.rpc("ping")[0] == 200
    finally:
        server.stop()


def test_a_body_that_trickles_is_let_go_at_its_deadline_with_408():
    server = Server(deadline=0.5)
    try:
        received, took = trickle(
            server.tools,
            b"POST /mcp HTTP/1.0\r\nHost: " + host(server.tools).encode()
            + b"\r\nContent-Type: application/json\r\n"
              b"Content-Length: 900\r\n\r\n{\"jsonrpc\": ")
        assert took < 2
        assert received.startswith(b"HTTP/1.0 408 ")
        assert server.memory.searches == []
    finally:
        server.stop()


def test_the_deadline_counts_from_the_connection_not_from_each_read():
    server = Server(deadline=0.6)
    try:
        with socket.create_connection(server.tools.address,
                                      timeout=5) as connection:
            time.sleep(0.4)
            connection.sendall(
                b"POST /mcp HTTP/1.0\r\nHost: " + host(server.tools).encode()
                + b"\r\nContent-Type: application/json\r\n"
                  b"Content-Length: 50\r\n\r\n{")
            began = time.monotonic()
            received = b""
            while chunk := connection.recv(65536):
                received += chunk
            assert time.monotonic() - began < 0.5
        assert received.startswith(b"HTTP/1.0 408 ")
    finally:
        server.stop()


def test_a_whole_request_within_its_deadline_is_answered():
    server = Server(deadline=0.5)
    try:
        assert server.call({"words": "boat"}) == (ROWS_GIVEN, False)
    finally:
        server.stop()


def test_an_answer_is_written_under_a_full_deadline_of_its_own():
    # A request that arrives half a second before its deadline, with an
    # answer far larger than the sockets' buffers can hold, read only
    # after a pause of a second: its writes are not left with what
    # remained of the request's deadline.
    large = Row("episode:1", "episode", None, "Wren " * 3_400_000)
    server = Server(FakeMemory(rows=(large,)), deadline=3.0)
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": SEARCH_TOOL,
                                  "arguments": {"words": "Wren"}}}).encode()
    try:
        with socket.socket() as connection:
            connection.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF,
                                  1 << 16)
            connection.settimeout(10)
            connection.connect(server.tools.address)
            connection.sendall(
                b"POST /mcp HTTP/1.0\r\nHost: "
                + host(server.tools).encode()
                + b"\r\nContent-Type: application/json\r\nContent-Length: "
                + str(len(body)).encode() + b"\r\n\r\n" + body[:-2])
            # The last read begins half a second before the deadline.
            time.sleep(2.5)
            connection.sendall(body[-2:-1])
            time.sleep(0.05)
            connection.sendall(body[-1:])
            time.sleep(1.0)
            received = b""
            while chunk := connection.recv(1 << 20):
                received += chunk
    finally:
        server.stop()
    head, _, answer = received.partition(b"\r\n\r\n")
    assert head.startswith(b"HTTP/1.0 200 ")
    [block] = json.loads(answer)["result"]["content"]
    assert json.loads(block["text"])[0]["text"] == large.text


def test_a_read_after_the_deadline_is_refused_as_a_timeout():
    left, right = socket.socketpair()
    with left, right:
        right.sendall(b"POST")
        reader = tool_server._Deadlined(left, time.monotonic() - 1)
        with pytest.raises(TimeoutError):
            reader.readinto(bytearray(4))
        reader = tool_server._Deadlined(left, time.monotonic() + 5)
        buffer = bytearray(4)
        assert reader.readinto(buffer) == 4 and bytes(buffer) == b"POST"


def test_a_body_that_never_ends_is_let_go_with_408():
    server = Server(deadline=0.3)
    try:
        with socket.create_connection(server.tools.address,
                                      timeout=5) as connection:
            connection.sendall(
                b"POST /mcp HTTP/1.0\r\nHost: "
                + host(server.tools).encode()
                + b"\r\nContent-Type: application/json\r\n"
                  b"Content-Length: 50\r\n\r\n{\"jsonrpc\": ")
            began = time.monotonic()
            received = b""
            while chunk := connection.recv(65536):
                received += chunk
            assert time.monotonic() - began < 3
        assert received.startswith(b"HTTP/1.0 408 ")
        assert server.memory.searches == []
        assert server.rpc("ping")[0] == 200
    finally:
        server.stop()


def test_a_connection_carries_one_request(server):
    status, headers, data = server.post(
        {"jsonrpc": "2.0", "id": 1, "method": "ping"},
        {"Connection": "keep-alive"})
    assert headers["Connection"] == "close"


# Start and stop.


def test_it_listens_on_the_loopback_address_on_a_port_the_system_picks(
        server):
    assert LOOPBACK == "127.0.0.1"
    address, port = server.tools.address
    assert address == "127.0.0.1" and port > 0
    assert server.tools.url == f"http://127.0.0.1:{port}/mcp"


def test_it_listens_on_the_port_it_is_given():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    server = Server(port=port)
    try:
        assert server.tools.address == ("127.0.0.1", port)
        assert server.rpc("ping")[0] == 200
    finally:
        server.stop()


def test_a_port_already_taken_raises_and_nothing_listens():
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        with pytest.raises(OSError):
            ToolServer(FakeMemory(), port=taken.getsockname()[1])


def test_on_the_ipv6_loopback_address_its_url_brackets_the_address():
    try:
        server = Server(address="::1")
    except OSError:
        pytest.skip("this machine has no IPv6 loopback address")
    try:
        port = server.tools.address[1]
        assert server.tools.url == f"http://[::1]:{port}/mcp"
        status, data = exchange(server.tools, [
            "POST /mcp HTTP/1.0", f"Host: [::1]:{port}",
            "Content-Type: application/json", "Content-Length: 45"],
            b'{"jsonrpc": "2.0", "id": 1, "method": "ping"}')
        assert status == 200
    finally:
        server.stop()


def test_once_stopped_it_takes_no_request_and_leaves_no_thread():
    before = set(threading.enumerate())
    server = Server()
    assert server.rpc("ping")[0] == 200
    address = server.tools.address
    server.stop()
    assert set(threading.enumerate()) <= before
    with pytest.raises(ConnectionRefusedError):
        socket.create_connection(address, timeout=5)
    assert server.tools._server.socket.fileno() == -1


def test_stopping_twice_and_stopping_before_serving_do_nothing_more():
    server = Server()
    server.stop()
    server.stop()
    unserved = ToolServer(FakeMemory())
    address = unserved.address
    unserved.stop()
    with pytest.raises(ConnectionRefusedError):
        socket.create_connection(address, timeout=5)
    with pytest.raises(RuntimeError):
        unserved.start()


class Held(FakeMemory):
    """A memory whose search waits until it is let go."""

    def __init__(self):
        super().__init__(rows=ROWS)
        self.searching = threading.Event()
        self.go = threading.Event()

    def retrieve(self, search):
        self.searching.set()
        assert self.go.wait(10)
        return super().retrieve(search)


def test_stopping_ends_a_call_in_flight_and_waits_for_it():
    before = set(threading.enumerate())
    memory = Held()
    server = Server(memory)
    answered = []
    caller = threading.Thread(target=lambda: answered.append(
        server.call({"words": "boat"})))
    caller.start()
    assert memory.searching.wait(5)
    stopping = threading.Thread(target=server.stop)
    stopping.start()
    stopping.join(0.3)
    assert stopping.is_alive()
    memory.go.set()
    stopping.join(5)
    caller.join(5)
    assert not stopping.is_alive()
    assert answered == [(ROWS_GIVEN, False)]
    assert set(threading.enumerate()) <= before


class Stuck(FakeMemory):
    """A memory whose search does not return until the test lets it, after
    every assertion."""

    def __init__(self):
        super().__init__(rows=ROWS)
        self.searching = threading.Event()
        self.released = threading.Event()

    def retrieve(self, search):
        self.searching.set()
        self.released.wait()
        return super().retrieve(search)


def test_stopping_lets_go_of_a_call_that_never_returns_after_its_wait():
    memory = Stuck()
    log = FakeLog()
    server = Server(memory, stop_wait=0.3, log=log)
    address = server.tools.address
    outcome = []

    def calling():
        try:
            outcome.append(server.call({"words": "boat"}))
        except (OSError, http.client.HTTPException) as error:
            outcome.append(error)

    caller = threading.Thread(target=calling)
    caller.start()
    try:
        assert memory.searching.wait(5)
        began = time.monotonic()
        stopping = threading.Thread(target=server.stop)
        stopping.start()
        stopping.join(5)
        assert not stopping.is_alive()
        assert 0.3 <= time.monotonic() - began < 2
        # Its caller sees the call end, with no answer.
        caller.join(5)
        assert not caller.is_alive()
        [ended] = outcome
        assert isinstance(ended, (OSError, http.client.HTTPException))
        with pytest.raises(ConnectionRefusedError):
            socket.create_connection(address, timeout=5)
        assert ("tool_server", "call_let_go") in log.names()
    finally:
        memory.released.set()


def test_stopping_lets_go_at_once_of_a_request_still_being_read():
    before = set(threading.enumerate())
    server = Server(deadline=30)
    with socket.create_connection(server.tools.address,
                                  timeout=5) as connection:
        connection.sendall(
            b"POST /mcp HTTP/1.0\r\nHost: " + host(server.tools).encode()
            + b"\r\nContent-Type: application/json\r\n"
              b"Content-Length: 50\r\n\r\n{")
        time.sleep(0.2)
        began = time.monotonic()
        server.stop()
        assert time.monotonic() - began < 3
    assert server.memory.searches == []
    assert set(threading.enumerate()) <= before


# The log.


def test_the_log_is_one_line_a_request_with_no_query_row_or_name():
    log = FakeLog()
    server = Server(FakeMemory(rows=ROWS), log=log)
    try:
        server.rpc("initialize", initialize("2025-11-25"))
        server.post({"jsonrpc": "2.0", "method": "notifications/initialized"})
        server.rpc("tools/list")
        server.call({"words": "Wren boat"})
        server.call({"entity": "Ana Lima", "words": "Wren"})
        server.rpc("Ana Lima's boat")
        server.request("GET", "/mcp")
    finally:
        server.stop()
    assert requests_logged(log, 7, "tool_server") == [
        "POST initialize 200",
        "POST notifications/initialized 202",
        "POST tools/list 200",
        "POST tools/call 200 rows",
        "POST tools/call 200 refused",
        "POST - 200",
        "GET - 405",
    ]
    for said in ("Wren", "Ana", "Lima", "boat", "127.0.0.1"):
        assert said not in repr(log.entries)


def test_an_empty_search_and_a_memory_unavailable_are_logged_by_kind():
    log = FakeLog()
    server = Server(FakeMemory(rows=()), log=log)
    try:
        server.call({"words": "boat"})
        server.memory.close()
        server.call({"words": "boat"})
    finally:
        server.stop()
    assert requests_logged(log, 2, "tool_server") == [
        "POST tools/call 200 empty",
        "POST tools/call 200 memory_unavailable",
    ]


def test_a_request_of_a_later_revision_is_logged_with_its_method():
    log = FakeLog()
    server = Server(log=log)
    try:
        server.rpc("server/discover", {},
                   headers={"MCP-Protocol-Version": "2026-07-28"})
    finally:
        server.stop()
    assert requests_logged(log, 1, "tool_server") == [
        "POST server/discover 400"]
    assert log.entries[0].level == "debug"


def test_a_request_that_fails_past_every_catch_is_logged_by_its_type_alone(
        monkeypatch):
    def failing(handler):
        raise RuntimeError(SECRET)

    monkeypatch.setattr(tool_server._Handler, "_not_post", failing)
    log = FakeLog()
    server = Server(log=log)
    try:
        with pytest.raises((OSError, http.client.HTTPException)):
            server.request("GET", "/mcp")
        assert server.rpc("ping")[0] == 200
    finally:
        server.stop()
    [failed] = eventually(lambda: log.named("tool_server", "request_failed"))
    assert failed.fields["error"] == "RuntimeError"
    for part in (*SECRET_PARTS, "127.0.0.1", "Exception occurred"):
        assert part not in repr(log.entries)


# What the standard library refuses itself.


def test_a_method_http_does_not_know_is_501_with_a_json_rpc_error(server):
    assert exchange(server.tools, [
        "BREW /mcp HTTP/1.0", f"Host: {host(server.tools)}"]) == (
        501, {"jsonrpc": "2.0", "error": {"code": -32600,
                                          "message": "Not Implemented."}})


@pytest.mark.xfail(
    sys.version_info < (3, 14), strict=True, reason="before Python 3.14 the "
    "standard library answers a request line it refuses with the error's body "
    "alone, with no status line and no header before it")
def test_a_request_line_http_cannot_read_is_400_with_a_json_rpc_error(server):
    status, data = exchange(server.tools, ["POST /mcp HTTP/1.0 Ana"])
    assert (status, data) == (400, {"jsonrpc": "2.0", "error": {
        "code": -32600, "message": "Bad Request."}})
