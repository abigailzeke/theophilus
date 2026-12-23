"""What each request is answered, by the table of the design, on a running
server: each case by itself, and then the order in which a request that is
wrong in several ways is refused."""

import base64
import http.client
import json
import select
import socket
import threading
import time

import pytest

from palace.core.memory import Memory
from palace.inbound.mcp_server import McpServer
from palace.outbound.sqlite import SqliteDatabase
from palace.ports.db import OutOfTime, StorageUnavailable
from support import (
    AGENT_KEY,
    CAPABILITIES,
    HOST_KEY,
    META,
    REVISION,
    SERVER,
    VERSION,
    Client,
    message,
    said,
)

DISCOVER = message("server/discover")
LIST = message("tools/list")
SEARCH = message("tools/call", {"name": "search_text",
                                "arguments": {"words": "harbour"}})


# HTTP, before a body is read.

@pytest.mark.parametrize("path", ["/", "/mcp/", "/mcps", "/MCP",
                                  "/.well-known/oauth-protected-resource"])
def test_another_path_is_not_found(agent, path):
    assert agent.send(DISCOVER, path=path).status == 404


def test_the_loopback_names_at_the_port_are_answered(server, agent):
    for name in ("127.0.0.1", "localhost", "LOCALHOST", "[::1]"):
        answer = agent.send(DISCOVER, host=f"{name}:{server.port}")
        assert answer.status == 200


@pytest.mark.parametrize("host", [
    None, "", "example.com", "127.0.0.1", "127.0.0.1:1", "localhost:80",
    "palace:8643"])
def test_another_host_is_forbidden(agent, host):
    assert agent.send(DISCOVER, host=host).status == 403


def test_a_host_the_settings_name_is_answered(memory, serve):
    server = serve(memory, hosts=["Palace:8643"])
    agent = Client(server.port, AGENT_KEY)
    assert agent.send(DISCOVER, host="palace:8643").status == 200
    assert agent.send(DISCOVER, host="palace").status == 403


@pytest.mark.parametrize("origin", [
    "http://127.0.0.1", "null", "", "https://example.com"])
def test_any_origin_is_forbidden(agent, origin):
    assert agent.send(DISCOVER, origin=origin).status == 403


@pytest.mark.parametrize("method", ["GET", "DELETE", "PUT", "PATCH",
                                    "OPTIONS", "HEAD", "BREW"])
def test_any_method_but_post_is_not_allowed(agent, method):
    answer = agent.send(method=method)
    assert answer.status == 405
    assert answer.headers["Allow"] == "POST"


@pytest.mark.parametrize("given", [
    None, "", "Bearer", "Bearer ", f"Bearer {'0' * 64}",
    f"Bearer {AGENT_KEY[:-1]}", f"Bearer {AGENT_KEY}0", AGENT_KEY,
    f"Basic {AGENT_KEY}", "Bearer caf\xe9"])
def test_a_missing_and_a_wrong_key_are_refused_alike(agent, given):
    answer = agent.send(DISCOVER, authorization=given)
    assert answer.status == 401
    # No more than that: which of the two it was is not said, and nothing
    # sends the client to a sign-in.
    assert answer.headers["WWW-Authenticate"] == "Bearer"
    assert answer.body == agent.send(DISCOVER, authorization=None).body


@pytest.mark.parametrize("type_", [None, "text/plain", "application/jsonl",
                                   "multipart/form-data"])
def test_a_body_not_sent_as_json_is_refused(agent, type_):
    assert agent.send(DISCOVER, content_type=type_).status == 415


def test_a_type_may_name_its_characters(agent):
    assert agent.send(DISCOVER, content_type="Application/JSON; "
                                             "charset=utf-8").status == 200


def test_a_body_with_no_length_is_refused(agent):
    assert agent.send(DISCOVER, content_length=None).status == 411
    assert agent.send(DISCOVER, content_length=None,
                      transfer_encoding="chunked").status == 411


def test_a_length_that_is_no_number_is_refused(agent):
    for length in ("-5", "0x10", "1.5", ""):
        answer = agent.send(DISCOVER, content_length=length)
        assert (answer.status, answer.code) == (400, -32600)


def test_a_body_over_eight_mebibytes_is_refused(agent):
    largest = 8 * 1024 * 1024
    padded = json.dumps(DISCOVER).encode()
    assert agent.send(DISCOVER, body=padded.ljust(largest)).status == 200
    answer = agent.send(DISCOVER, body=padded.ljust(largest + 1))
    assert answer.status == 413


def _raw(port, *pieces, wait=0.0):
    """Send the pieces, a wait before each but the first, and return the
    status line that comes back, or nothing."""
    with socket.create_connection(("127.0.0.1", port), timeout=10) as caller:
        for place, piece in enumerate(pieces):
            time.sleep(wait if place else 0)
            try:
                caller.sendall(piece)
            except OSError:
                break
        try:
            return caller.recv(65536).partition(b"\r\n")[0]
        except ConnectionResetError:
            return b""


HEAD = (f"POST /mcp HTTP/1.1\r\nHost: localhost:%d\r\nAuthorization: Bearer "
        f"{AGENT_KEY}\r\nContent-Type: application/json\r\n"
        f"Content-Length: 100\r\n\r\n")


@pytest.mark.parametrize("arrived", [3, 40, None])
def test_a_request_not_whole_in_time_is_ended(memory, serve, arrived):
    """One that stops in its first line, in its head and in its body."""
    server = serve(memory, deadline=0.4, linger=0.1)
    head = (HEAD % server.port).encode()
    began = time.monotonic()
    line = _raw(server.port, head[:arrived])
    assert line == b"HTTP/1.1 408 Request Timeout"
    assert 0.3 < time.monotonic() - began < 2


def test_a_request_that_trickles_is_ended_at_the_same_deadline(memory,
                                                               serve):
    server = serve(memory, deadline=0.5, linger=0.1)
    began = time.monotonic()
    with socket.create_connection(("127.0.0.1", server.port)) as caller:
        caller.sendall((HEAD % server.port).encode())
        while not select.select([caller], [], [], 0.1)[0]:
            caller.sendall(b" ")
            assert time.monotonic() - began < 2
        assert caller.recv(65536).startswith(b"HTTP/1.1 408 ")
    assert 0.4 < time.monotonic() - began < 1


def test_a_connection_that_sends_nothing_is_closed_without_a_word(memory,
                                                                  serve):
    server = serve(memory, deadline=0.2)
    assert _raw(server.port) == b""


@pytest.mark.parametrize("line, status", [
    (b"POST /" + b"a" * 70_000 + b" HTTP/1.1", 414), (b"nothing", 400),
    (b"POST /mcp HTTP/9.0", 505)])
def test_a_first_line_that_cannot_be_read_is_refused_as_all_are(
        server, line, status):
    with socket.create_connection(("127.0.0.1", server.port),
                                  timeout=5) as caller:
        caller.sendall(line + b"\r\n\r\n")
        caller.shutdown(socket.SHUT_WR)
        answer = b"".join(iter(lambda: caller.recv(65536), b""))
    head, _, body = answer.partition(b"\r\n\r\n")
    assert int(head.split()[1]) == status
    assert json.loads(body)["error"]["code"] == -32600


def test_more_than_the_rate_in_a_second_is_refused_for_that_key(memory,
                                                                serve):
    server = serve(memory)
    agent, host = (Client(server.port, key) for key in (AGENT_KEY, HOST_KEY))
    began = time.monotonic()
    statuses = [agent.send(DISCOVER).status for _ in range(60)]
    if time.monotonic() - began > 0.9:
        pytest.skip("this machine did not send sixty requests in a second")
    assert statuses == [200] * 50 + [429] * 10
    assert host.send(DISCOVER).status == 200
    time.sleep(1.05)
    assert agent.send(DISCOVER).status == 200


# The message.

@pytest.mark.parametrize("body", [b"", b"{", b"caf\xe9", b'{"id": NaN}',
                                  b"[" * 200_000,
                                  b'{"id": ' + b"9" * 5000 + b"}"])
def test_a_body_that_is_not_json_is_a_parse_error(agent, body):
    answer = agent.send(DISCOVER, body=body)
    assert (answer.status, answer.code) == (400, -32700)
    assert "id" not in answer.json


@pytest.mark.parametrize("held", [
    [], "server/discover", None, 5, {}, [DISCOVER],
    {**DISCOVER, "jsonrpc": "1.0"}, {**DISCOVER, "method": 5},
    {**DISCOVER, "params": [1]}, {**DISCOVER, "id": None},
    {**DISCOVER, "id": 1.5}, {**DISCOVER, "id": True},
    {**DISCOVER, "id": "\ud800"},
    {"jsonrpc": "2.0", "id": 1, "result": {}}])
def test_json_that_is_not_one_message_is_an_invalid_request(agent, held):
    answer = agent.send(DISCOVER, body=json.dumps(held).encode())
    assert (answer.status, answer.code) == (400, -32600)


@pytest.mark.parametrize("sent, changed", [
    (DISCOVER, {"mcp_protocol_version": None}),
    (DISCOVER, {"mcp_protocol_version": "2025-11-25"}),
    (DISCOVER, {"mcp_method": None}),
    (DISCOVER, {"mcp_method": "tools/list"}),
    (DISCOVER, {"mcp_method": "Server/Discover"}),
    (SEARCH, {"mcp_name": None}),
    (SEARCH, {"mcp_name": "read_message"}),
    (SEARCH, {"mcp_name": "=?base64?!!!?="}),
    (SEARCH, {"mcp_name": "=?base64?" + base64.b64encode(
        b"read_message").decode() + "?="})])
def test_a_header_missing_or_unlike_the_body_is_a_mismatch(agent, sent,
                                                           changed):
    answer = agent.send(sent, **changed)
    assert (answer.status, answer.code) == (400, -32020)
    assert answer.json["id"] == 1


@pytest.mark.parametrize("name", [
    "=?base64?!!!?=", "=?base64?/w==?=", "=?base64?", None, ""])
@pytest.mark.parametrize("params", [{}, {"name": None}, {"name": 5}])
def test_a_call_that_names_no_tool_is_a_mismatch_whatever_its_header(
        agent, name, params):
    """A header that cannot be decoded is not the same as no name."""
    sent = message("tools/call", {"arguments": {}, **params})
    headers = {**agent.headers(DISCOVER), "Mcp-Method": "tools/call"}
    answer = agent.send(DISCOVER, body=json.dumps(sent).encode(),
                        mcp_method=headers["Mcp-Method"], mcp_name=name)
    assert (answer.status, answer.code) == (400, -32020)


def test_a_header_sent_twice_is_a_mismatch(server):
    connection = http.client.HTTPConnection("127.0.0.1", server.port)
    body = json.dumps(DISCOVER)
    connection.putrequest("POST", "/mcp")
    for name, value in (*Client(server.port, AGENT_KEY).headers(
            DISCOVER).items(), ("Mcp-Method", "tools/list"),
            ("Content-Length", str(len(body)))):
        if name != "Host":
            connection.putheader(name, value)
    connection.endheaders(body.encode())
    assert json.loads(connection.getresponse().read())["error"]["code"] == \
        -32020
    connection.close()


def test_a_name_in_base64_is_decoded_before_it_is_compared(agent):
    name = base64.b64encode(b"search_text").decode()
    answer = agent.send(SEARCH, mcp_name=f"=?base64?{name}?=")
    assert answer.status == 200


@pytest.mark.parametrize("headers, meta, status, code", [
    ({"mcp_protocol_version": None, "mcp_method": None}, None, 400, -32020),
    ({"mcp_protocol_version": "2025-11-25", "mcp_method": None}, None, 400,
     -32020),
    ({"mcp_protocol_version": "2025-11-25"}, META, 400, -32020),
    ({"mcp_protocol_version": REVISION}, None, 400, -32602),
    ({}, {**META, VERSION: "2025-11-25"}, 400, -32022),
    ({}, META, 404, -32601)])
def test_initialize_is_refused_as_any_request_and_told_the_revision(
        agent, headers, meta, status, code):
    """A mismatch only where its headers are missing or do not match, as an
    earlier client's are; where they match, the later checks answer."""
    sent = message("initialize", {"protocolVersion": "2025-11-25"},
                   meta=meta)
    answer = agent.send(sent, **headers)
    assert (answer.status, answer.code) == (status, code)
    assert f"revision {REVISION} alone" in answer.json["error"]["message"]


@pytest.mark.parametrize("meta", [
    None, {}, {VERSION: REVISION}, {CAPABILITIES: {}},
    {VERSION: REVISION, CAPABILITIES: None}])
def test_a_request_without_its_protocol_fields_is_refused(agent, meta):
    answer = agent.send(message("server/discover", meta=meta),
                        mcp_protocol_version=REVISION)
    assert (answer.status, answer.code) == (400, -32602)


def test_another_revision_is_told_which_is_spoken(agent):
    answer = agent.send(message("server/discover",
                                meta={**META, VERSION: "2025-11-25"}))
    assert (answer.status, answer.code) == (400, -32022)
    assert answer.json["error"]["data"] == {
        "supported": [REVISION], "requested": "2025-11-25"}


@pytest.mark.parametrize("method", [
    "ping", "subscriptions/listen", "resources/list", "tools/List", ""])
def test_an_unknown_method_is_not_found(agent, method):
    answer = agent.send(message(method))
    assert (answer.status, answer.code) == (404, -32601)


def test_a_notification_is_taken_with_no_body(agent):
    answer = agent.send(message("notifications/cancelled", id=None,
                                meta=None))
    assert (answer.status, answer.body) == (202, b"")


@pytest.mark.parametrize("method", [
    "tools/call", "tools/list", "server/discover", "initialize", "ping",
    "resources/read"])
def test_a_request_that_lacks_its_id_is_no_notification(host, agent, method):
    """Accepted as one, a message to record would be lost in silence."""
    sent = message(method, {"name": "record_message",
                            "arguments": said("k", "The harbour")}, id=None)
    answer = host.send(sent)
    assert (answer.status, answer.code) == (400, -32600)
    assert "without its id" in answer.json["error"]["message"]
    assert "no message" in agent.call("read_message", id="message:1").failure


# The tools, by key.

def test_an_unknown_tool_is_an_error_of_the_protocol(agent, host):
    for client in (agent, host):
        # One that is in no release, and one that this release has not built.
        for name in ("forget", "question", "brief", ""):
            answer = client.call(name)
            assert (answer.status, answer.code) == (200, -32602)


@pytest.mark.parametrize("key, name", [
    (AGENT_KEY, "record_message"), (HOST_KEY, "search_text"),
    (HOST_KEY, "read_message")])
def test_a_tool_of_the_other_key_is_forbidden_and_says_so(server, key, name):
    answer = Client(server.port, key).call(name)
    assert (answer.status, answer.code) == (403, -32602)
    assert "not for this key" in answer.json["error"]["message"]


# The answers that are results.

def test_discover_names_the_revision_and_the_tools_alone(agent, host):
    for client in (agent, host):
        result = client.send(DISCOVER).result
        assert result["supportedVersions"] == [REVISION]
        assert result["capabilities"] == {"tools": {}}


def test_only_the_agent_is_told_how_to_use_the_memory(agent, host):
    assert "search_text" in agent.send(DISCOVER).result["instructions"]
    assert "instructions" not in host.send(DISCOVER).result


@pytest.mark.parametrize("sent", [DISCOVER, LIST])
def test_what_varies_by_key_is_kept_for_an_hour_and_for_one_key(agent, sent):
    result = agent.send(sent).result
    assert (result["ttlMs"], result["cacheScope"]) == (3_600_000, "private")


@pytest.mark.parametrize("sent", [DISCOVER, LIST, SEARCH])
def test_every_result_is_complete_and_names_the_server(agent, sent):
    answer = agent.send(sent)
    assert answer.status == 200
    assert answer.headers["Content-Type"] == "application/json"
    assert answer.json["jsonrpc"] == "2.0" and answer.json["id"] == 1
    assert answer.result["resultType"] == "complete"
    assert answer.result["_meta"][SERVER] == {
        "name": "palace", "title": "Mind Palace", "version": "0.0.0"}


def test_an_id_comes_back_as_it_was_given(agent):
    for id in (0, "a-1", "caf\xe9", 2 ** 60):
        assert agent.send(message("tools/list", id=id)).json["id"] == id


def test_the_list_has_one_page(agent):
    answer = agent.ask("tools/list", {"cursor": "more"})
    assert (answer.status, answer.code) == (200, -32602)


# The order of the checks.

# Each check with a change to a good request that fails it, in order, and
# what then answers.
ORDER = [
    ("path", 404, None), ("host", 403, None), ("origin", 403, None),
    ("method", 405, None), ("key", 401, None), ("type", 415, None),
    ("length", 411, None), ("size", 413, None), ("json", 400, -32700),
    ("headers", 400, -32020), ("_meta", 400, -32602),
    ("version", 400, -32022), ("rpc method", 404, -32601),
    ("tool", 200, -32602)]


def _wrong(names):
    """What is sent by a request that fails every check of these names."""
    changed, meta, method, name = {}, dict(META), "tools/call", "search_text"
    if "path" in names:
        changed["path"] = "/other"
    if "host" in names:
        changed["host"] = "example.com"
    if "origin" in names:
        changed["origin"] = "http://example.com"
    if "method" in names:
        changed["method"] = "GET"
    if "key" in names:
        changed["authorization"] = "Bearer no"
    if "type" in names:
        changed["content_type"] = "text/plain"
    if "size" in names:
        changed["content_length"] = str(9 * 1024 * 1024)
    if "length" in names:
        changed["content_length"] = None
    if "rpc method" in names:
        method = "tools/none"
    if "tool" in names:
        name = "none"
    if "version" in names:
        changed["mcp_protocol_version"] = meta[VERSION] = "2025-11-25"
    if "_meta" in names:
        del meta[CAPABILITIES]
    if "headers" in names:
        changed["mcp_method"] = "tools/other"
    sent = message(method, {"name": name, "arguments": {"words": "a"}},
                   meta=meta)
    body = b"{" if "json" in names else None
    return sent, {**changed, "body": body}


@pytest.mark.parametrize("place", range(len(ORDER)))
def test_the_first_check_that_fails_answers(agent, place):
    """A request that fails a check and every check after it is answered by
    that one."""
    name, status, code = ORDER[place]
    sent, changed = _wrong([each[0] for each in ORDER[place:]])
    answer = agent.send(sent, **changed)
    assert answer.status == status, name
    if code is not None:
        assert answer.code == code, name


def test_the_rate_is_counted_after_the_key_and_before_the_body(memory,
                                                               serve):
    server = serve(memory, rate=1)
    agent = Client(server.port, AGENT_KEY)
    assert agent.send(DISCOVER, content_type="text/plain").status == 415
    assert agent.send(DISCOVER, content_type="text/plain").status == 429
    assert agent.send(DISCOVER, authorization=None).status == 401


def test_a_tool_is_known_before_its_arguments_are_looked_at(agent):
    assert agent.call("none", words=5).code == -32602
    assert "words" in agent.call("search_text", words=5).failure


def test_the_arguments_are_looked_at_before_the_memory_is(tmp_path, serve):
    """While the memory does not open, a call that is wrong is told so."""
    server = serve(Memory(SqliteDatabase(tmp_path / "m.db", lambda: ""),
                          lambda: 4))
    agent = Client(server.port, AGENT_KEY)
    assert "words" in agent.call("search_text").failure
    assert "unavailable" in agent.call("search_text", words="a").failure


# A refusal reaches a caller that is still sending.

def test_a_refusal_before_the_body_reaches_a_caller_still_sending(server):
    """The whole of what it sends is taken, and dropped: a connection closed
    on it would fail its sending, and it might never read why."""
    head = (HEAD.replace("100\r\n", "8000000\r\n") % server.port)
    for _ in range(5):
        with socket.create_connection(("127.0.0.1", server.port),
                                      timeout=5) as caller:
            caller.sendall(head.replace("Bearer", "Basic").encode())
            time.sleep(0.02)
            caller.sendall(b" " * 8_000_000)
            assert caller.recv(65536).startswith(b"HTTP/1.1 401 ")


def test_a_caller_that_waits_to_be_told_sends_no_body_that_is_refused(
        server):
    """curl asks before it sends a large body: Expect: 100-continue."""
    body = json.dumps(DISCOVER).encode()
    head = (HEAD.replace("100\r\n", f"{len(body)}\r\n") % server.port)
    names = (f"Expect: 100-continue\r\nMcp-Method: server/discover\r\n"
             f"MCP-Protocol-Version: {REVISION}\r\n\r\n")
    for wrong, first in ((False, b"HTTP/1.1 100 Continue"),
                         (True, b"HTTP/1.1 401 Unauthorized")):
        asked = head[:-2] + names
        if wrong:
            asked = asked.replace("Bearer", "Basic")
        with socket.create_connection(("127.0.0.1", server.port),
                                      timeout=5) as caller:
            caller.sendall(asked.encode())
            assert caller.recv(65536).partition(b"\r\n")[0] == first
            if not wrong:
                caller.sendall(body)
                assert caller.recv(65536).startswith(b"HTTP/1.1 200 OK")


# The connections.

def test_a_connection_over_the_most_at_once_waits_its_turn(memory, serve):
    """And is answered once there is a place, before its own deadline."""
    server = serve(memory, connections=2, deadline=3)
    slow = [socket.create_connection(("127.0.0.1", server.port))
            for _ in range(2)]
    time.sleep(0.1)
    ending = threading.Timer(0.5, lambda: [each.close() for each in slow])
    ending.start()
    began = time.monotonic()
    assert Client(server.port, AGENT_KEY).send(DISCOVER).status == 200
    assert 0.3 < time.monotonic() - began < 2
    ending.join()


def test_a_stop_waits_for_nobody_who_sends_nothing(memory):
    server = McpServer(memory, host_key=HOST_KEY, agent_key=AGENT_KEY,
                       address="127.0.0.1", port=0, release="0",
                       connections=2)
    server.start()
    callers = [socket.create_connection(("127.0.0.1", server.port))
               for _ in range(4)]
    time.sleep(0.2)
    began = time.monotonic()
    server.stop()
    assert time.monotonic() - began < 1
    for caller in callers:
        caller.settimeout(2)
        try:
            assert caller.recv(10) == b""
        except ConnectionResetError:
            pass
        caller.close()


def test_a_stop_waits_for_the_call_under_way():
    begun, end = threading.Event(), threading.Event()

    class Slow:
        def reading(self, seconds, gone):
            begun.set()
            end.wait(5)
            raise StorageUnavailable("failed", "it is slow")

    server = McpServer(Memory(Slow(), lambda: 4), host_key=HOST_KEY,
                       agent_key=AGENT_KEY, address="127.0.0.1", port=0,
                       release="0")
    server.start()
    answers = []
    asking = threading.Thread(target=lambda: answers.append(
        Client(server.port, AGENT_KEY).send(SEARCH)))
    asking.start()
    assert begun.wait(5)
    threading.Timer(0.3, end.set).start()
    server.stop()
    assert end.is_set()
    asking.join(5)
    assert "it is slow" in answers[0].failure


# A caller that goes.

@pytest.mark.parametrize("leaves", [False, True])
def test_a_read_is_told_whether_its_caller_has_gone(leaves):
    """And a caller that waits, or that sends more than its request, has
    not."""
    asked, told = threading.Event(), []

    class Watching:
        def reading(self, seconds, gone):
            told.append(gone())
            asked.set()
            until = time.monotonic() + 1
            while time.monotonic() < until and not gone():
                time.sleep(0.01)
            told.append(gone())
            raise OutOfTime

    server = McpServer(Memory(Watching(), lambda: 4), host_key=HOST_KEY,
                       agent_key=AGENT_KEY, address="127.0.0.1", port=0,
                       release="0")
    server.start()
    body = json.dumps(SEARCH).encode()
    head = HEAD.replace("100\r\n\r\n", f"{len(body)}\r\n") % server.port
    names = (f"Mcp-Method: tools/call\r\nMcp-Name: search_text\r\n"
             f"MCP-Protocol-Version: {REVISION}\r\n\r\n")
    caller = socket.create_connection(("127.0.0.1", server.port), timeout=5)
    caller.sendall(head.encode() + names.encode() + body)
    assert asked.wait(5)
    if leaves:
        caller.close()
    else:
        caller.sendall(b"more")
        assert b"took too long" in caller.recv(65536)
        caller.close()
    server.stop()
    assert told == [False, leaves]


# A fault of the server's own.

def test_a_fault_is_told_without_a_word_of_the_request(serve, capfd):
    class Broken:
        def reading(self, seconds, gone):
            raise KeyError("harbour")

    server = serve(Memory(Broken(), lambda: 4))
    answer = Client(server.port, AGENT_KEY).send(SEARCH)
    assert (answer.status, answer.code) == (500, -32603)
    told = capfd.readouterr().err
    assert "KeyError" in told and "memory.py" in told
    assert "harbour" not in told and b"harbour" not in answer.body
