"""What each request is answered, by the table of the design, on a running
server: each case by itself, and then the order in which a request that is
wrong in several ways is refused."""

import base64
import http.client
import json
import random
import resource
import select
import socket
import threading
import time
import unicodedata
from email.feedparser import FeedParser

import pytest

from conftest import alone
from palace.core import limits
from palace.core.memory import Memory
from palace.inbound import mcp_server
from palace.inbound.mcp_server import McpServer
from palace.inbound.tools import TOOLS
from palace.outbound.sqlite import SqliteDatabase, driver
from palace.ports.db import OutOfTime, StorageUnavailable
from support import (
    AGENT_KEY,
    CAPABILITIES,
    HOST_KEY,
    LONG_TEXT,
    META,
    REVISION,
    SERVER,
    SLOW_WORDS,
    VERSION,
    Client,
    message,
    record,
    said,
)

DISCOVER = message("server/discover")
LIST = message("tools/list")
SEARCH = message("tools/call", {"name": "search_text",
                                "arguments": {"words": "harbour"}})


# HTTP, before a body is read.

@pytest.mark.parametrize("path", ["/", "/mcp/", "/mcps", "/MCP", "//mcp",
                                  "///mcp", "//mcp?a", "/./mcp", "/%6dcp",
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


@pytest.mark.parametrize("target, told", [
    (b"http://localhost:%d/mcp", (200, None)),
    (b"HTTP://LOCALHOST:%d/mcp", (200, None)),
    (b"http://example.com/mcp", (403, -32600)),
    (b"http://localhost:1/mcp", (403, -32600)),
    (b"http://me@localhost:%d/mcp", (403, -32600)),
    (b"http:///mcp", (403, -32600)),
    (b"http://localhost:%d//mcp", (404, -32600)),
    # What is no address of HTTP's is a path alone, and another one: with
    # another protocol, and with no host.
    (b"https://localhost:%d/mcp", (404, -32600)),
    (b"http:/mcp", (404, -32600)), (b"//example.com/mcp", (404, -32600)),
    # And after a character that Python passes over in an address, it is no
    # word of a first line.
    (b"\1/mcp", (400, -32600))])
def test_a_target_that_is_a_whole_address_is_held_to_its_host(server, target,
                                                              told):
    """As Host is, which is held to it still: a request names this server
    wherever it names one."""
    whole = _discover(server).replace(
        b" /mcp ", b" %s " % target.replace(b"%d", b"%d" % server.port))
    assert _told(server, whole) == told
    other = whole.replace(b"Host: localhost", b"Host: example.com")
    assert _told(server, other) == ((403, -32600) if told[0] == 200 else told)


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


@pytest.mark.parametrize("types", [
    ("application/json", "text/plain"), ("text/plain", "application/json"),
    ("application/json", "application/json")])
def test_a_body_whose_type_is_sent_twice_is_refused(server, types):
    """Whichever is first: it has no one type then, as a header that may be
    sent once has no one value."""
    sent = _discover(server).replace(
        b"Content-Type: application/json",
        "\r\n".join(f"Content-Type: {each}" for each in types).encode())
    assert _told(server, sent) == (415, -32600)


def test_a_body_with_no_length_is_refused(agent):
    assert agent.send(DISCOVER, content_length=None).status == 411
    assert agent.send(DISCOVER, content_length=None,
                      transfer_encoding="chunked").status == 411


@pytest.mark.parametrize("name, beside, status", [
    ("Host", None, 403), ("Host", "Host: example.com", 403),
    ("Authorization", None, 401),
    ("Authorization", "Authorization: Bearer no", 401),
    ("Content-Length", None, 411),
    ("Content-Length", "Content-Length: 5", 411),
    ("Content-Length", "Transfer-Encoding: chunked", 411)])
def test_a_request_that_may_be_read_in_two_ways_is_refused(server, name,
                                                           beside, status):
    """A header sent twice, with the same or with another, and a length beside
    a coding, by which the body would end elsewhere. Whoever passed the
    request on may have gone by the one, and this server by the other."""
    whole = _discover(server)
    [line] = [each for each in whole.split(b"\r\n")
              if each.startswith(name.encode())]
    other = beside.encode() if beside else line
    for both in ((line, other), (other, line)):
        sent = whole.replace(line, b"\r\n".join(both))
        assert _told(server, sent) == (status, -32600), both


def test_a_length_that_is_no_number_is_refused(agent):
    for length in ("-5", "+5", "0x10", "1.5", "5\xb2", ""):
        answer = agent.send(DISCOVER, content_length=length)
        assert (answer.status, answer.code) == (400, -32600)


def test_a_length_is_read_whatever_zeros_are_before_it(agent, capsys):
    length = len(json.dumps(DISCOVER).encode())
    for zeros, given, status in (("0" * 5_000, length, 200),
                                 ("0" * 5_000, "", 400),
                                 ("", "9" * 5_000, 413)):
        assert agent.send(DISCOVER, content_length=f"{zeros}{given}"
                          ).status == status
    assert capsys.readouterr().err == ""


def test_a_body_over_eight_mebibytes_is_refused(agent):
    largest = 8 * 1024 * 1024
    padded = json.dumps(DISCOVER).encode()
    assert agent.send(DISCOVER, body=padded.ljust(largest)).status == 200
    answer = agent.send(DISCOVER, body=padded.ljust(largest + 1))
    assert answer.status == 413


def test_a_body_shorter_than_its_length_is_refused(server):
    """Though what there is of it is a whole message: its caller ended it
    before it was done."""
    length = len(json.dumps(DISCOVER))
    sent = _discover(server).replace(b"Content-Length: %d" % length,
                                     b"Content-Length: %d" % (length + 1))
    assert _told(server, sent) == (400, -32600)


HEAD = (f"POST /mcp HTTP/1.1\r\nHost: localhost:%d\r\nAuthorization: Bearer "
        f"{AGENT_KEY}\r\nContent-Type: application/json\r\n"
        f"Content-Length: 100\r\n\r\n")


def _ended(server, *sent, piece=b" "):
    """Send what is given, and then a piece every tenth of a second until
    the server says something or ends the connection. Returns what it said,
    and how many seconds it took to end it.

    A piece that is sent just as the connection is closed resets it, which
    can take what was said with it. It is then all done once more."""
    for _ in range(5):
        began = time.monotonic()
        with socket.create_connection(("127.0.0.1", server.port)) as caller:
            try:
                for each in sent:
                    caller.sendall(each)
                while not select.select([caller], [], [], 0.1)[0]:
                    assert time.monotonic() - began < 20
                    if piece:
                        caller.sendall(piece)
                said = b"".join(iter(lambda: caller.recv(65536), b""))
            except (BrokenPipeError, ConnectionResetError):
                continue
            return said, time.monotonic() - began
    raise AssertionError("each connection was reset")


# In these, what is not ended in its own time would take the half minute that
# everything else is given, so that a busy machine has time enough.

@pytest.mark.parametrize("piece", [b"", b"a"])
@pytest.mark.parametrize("empty, arrived", [(b"", 3), (b"", 40), (b"\r\n", 0),
                                            (b"\n", 3)])
def test_a_head_not_whole_in_its_time_is_ended(memory, serve, empty, arrived,
                                               piece):
    """One that stops in its first line or among its headers, or after the
    empty line that may be before them, and one that trickles on: each is
    closed as soon as it has been told."""
    server = serve(memory, head_deadline=0.5, deadline=30, linger=30)
    head = empty + (HEAD % server.port).encode()[:arrived]
    said, seconds = _ended(server, head, piece=piece)
    assert said.startswith(b"HTTP/1.1 408 Request Timeout\r\n")
    assert 0.5 <= seconds < 10


@pytest.mark.parametrize("piece", [b"", b" "])
def test_a_body_is_given_longer_once_the_key_has_passed(memory, serve,
                                                        piece):
    server = serve(memory, head_deadline=0.5, deadline=1.2, linger=30)
    head = (HEAD % server.port).encode()
    said, seconds = _ended(server, head, piece=piece)
    assert said.startswith(b"HTTP/1.1 408 ")
    assert 1.2 <= seconds < 10
    # With no key it is not waited for at all.
    with socket.create_connection(("127.0.0.1", server.port),
                                  timeout=10) as caller:
        caller.sendall(head.replace(b"Bearer", b"Basic"))
        assert caller.recv(65536).startswith(b"HTTP/1.1 401 ")


def _shown(server, length=100):
    """A connection whose key has passed, and whose body is still to come:
    the server has said so."""
    caller = socket.create_connection(("127.0.0.1", server.port), timeout=20)
    head = HEAD.replace("100\r\n\r\n", f"{length}\r\n") % server.port
    caller.sendall((f"{head}Expect: 100-continue\r\n"
                    f"Mcp-Method: server/discover\r\n"
                    f"MCP-Protocol-Version: {REVISION}\r\n\r\n").encode())
    assert caller.recv(65536).startswith(b"HTTP/1.1 100 ")
    return caller


def test_the_place_of_a_late_caller_is_free_as_soon_as_it_is_told(memory,
                                                                  serve):
    """Though it keeps its own side of the connection open, and its key has
    passed, so that it is closed for no other."""
    server = serve(memory, connections=1, deadline=1, linger=30)
    with _shown(server) as late:
        began = time.monotonic()
        assert Client(server.port, AGENT_KEY).send(DISCOVER).status == 200
        assert time.monotonic() - began < 10
        assert late.recv(65536).startswith(b"HTTP/1.1 408 ")


def test_a_connection_that_sends_nothing_is_closed_without_a_word(memory,
                                                                  serve):
    server = serve(memory, head_deadline=0.2, deadline=30, linger=30)
    said, seconds = _ended(server, piece=b"")
    assert said == b"" and seconds < 10


def test_the_times_a_request_is_given():
    """Two seconds for its head, of which it is closed for no other in the
    first tenth, and ten in all with a key."""
    assert (mcp_server.HEAD_DEADLINE, mcp_server.GRACE,
            mcp_server.DEADLINE) == (2, 0.1, 10)


@pytest.mark.parametrize("sent, status", [
    ({"path": "/" + "a" * 16_384}, 414), ({"x_more": "a" * 16_384}, 431),
    ({f"x_{place}": "a" * 1_000 for place in range(17)}, 431),
    ({"x_more": "a" * 15_000}, 200)])
def test_a_head_over_sixteen_kibibytes_in_all_is_refused(agent, sent,
                                                         status):
    answer = agent.send(DISCOVER, **sent)
    assert answer.status == status
    assert answer.code == (None if status == 200 else -32600)


def _answered(server, sent):
    """The status and the body of the answer to these bytes."""
    with socket.create_connection(("127.0.0.1", server.port),
                                  timeout=5) as caller:
        caller.sendall(sent)
        caller.shutdown(socket.SHUT_WR)
        answer = b"".join(iter(lambda: caller.recv(65536), b""))
    head, _, body = answer.partition(b"\r\n\r\n")
    assert head.startswith(b"HTTP/1.1 ") and b"\r\nContent-Length: " in head
    return int(head.split()[1]), body


def _told(server, sent):
    """The status and the error of the answer to these bytes."""
    status, body = _answered(server, sent)
    return status, json.loads(body).get("error", {}).get("code")


@pytest.mark.parametrize("line, status", [
    (b"POST /" + b"a" * 20_000 + b" HTTP/1.1", 414), (b"nothing", 400),
    (b"POST /mcp HTTP/9.0", 505),
    # With no version at all, which HTTP/0.9 answers with no status, and for
    # which some Pythons read no headers.
    (b"POST /mcp", 400), (b"GET /", 404), (b"GET /mcp", 403),
    (b"GET //mcp?a", 404), (b"\x1c GET\xa0/mcp", 400),
    # And with that very version.
    (b"GET /mcp HTTP/0.9", 403),
    # Of blanks alone, by the standard library's own reckoning, and empty
    # behind the one empty line that is passed over.
    (b" \t", 400), (b"\xa0\x1c", 400), (b"", 400),
    # Behind that line it is refused as it is without it.
    (b"\r\nPOST /" + b"a" * 20_000 + b" HTTP/1.1", 414),
    (b"\r\nnothing", 400), (b"\nGET /", 404)])
def test_a_first_line_that_cannot_be_read_is_refused_as_all_are(
        server, capsys, line, status):
    assert _told(server, line + b"\r\n\r\n") == (status, -32600)
    assert capsys.readouterr().err == ""


@pytest.mark.parametrize("line", [
    # Python parts words at each of these, and HTTP at one space alone.
    b"POST\xa0/mcp\x85HTTP/1.1", b"POST\t/mcp HTTP/1.1",
    b"POST /mcp\x1cHTTP/1.1", b"POST  /mcp HTTP/1.1", b"POST /mcp  HTTP/1.1",
    b" POST /mcp HTTP/1.1", b"POST /mcp HTTP/1.1 ", b"POST /mcp HTTP/1.1\r",
    # Characters that show nothing, and one that is not ASCII.
    b"POST /mcp?\0 HTTP/1.1", b"POST /mcp?\x7f HTTP/1.1",
    b"POST /mcp?\xe9 HTTP/1.1",
    b"POST /mcp a HTTP/1.1", b"POST",
    # A version is a digit, a dot and a digit.
    b"POST /mcp HTTP/01.1", b"POST /mcp HTTP/1.10", b"POST /mcp HTTP/1.\xb2",
    b"POST /mcp http/1.1", b"POST /mcp HTTP/1"])
def test_a_first_line_is_two_or_three_words_with_one_space_between_them(
        server, capsys, line):
    """And words are of visible ASCII: whatever else it is, a whole request
    behind it is refused, where another reader may take it for another."""
    sent = _discover(server).replace(b"POST /mcp HTTP/1.1", line)
    assert _told(server, sent) == (400, -32600)
    assert capsys.readouterr().err == ""


@pytest.mark.parametrize("header, status", [
    # What an email says of its parts is nothing to HTTP: a boundary in two
    # forms, and one of more digits than Python reads. Python 3.11 met a fault
    # in the first, and each Python in the other.
    ("Content-Type: multipart/x;boundary*=a;boundary*0=b", 401),
    ("Content-Type: multipart/x; boundary*" + "5" * 5_000 + "=a", 401),
    ("Content-Type: multipart/x", 401), ("Content-Type: message/rfc822", 401),
    # No value holds a NUL, or a carriage return, which alone ends no line:
    # before what the value is, in it, and after it.
    ("Content-Type: multipart/x; boundary*=\0'x'a", 400),
    ("X-More:\0a", 400), ("X-More: a\0", 400), ("X-More:\ra", 400),
    ("X-More: a\r", 400), ("X-More: a\rOrigin: http://example.com", 400),
    ("a:\r" * 5_000, 400),
    # A line that is no header of HTTP's, whatever comes after it.
    ("no colon", 400), (": no name", 400), ("\xff\0: \xfe\0", 400),
    ("\xff: a", 400), ("X\0: a", 400),
    ("X-More : a blank before the colon", 400), ("X-More\t: and a tab", 400),
    ("X-More: a\r\n b", 400),
    (" X-More: a", 400), ("From here: to there", 400),
    ("no colon\r\nOrigin: http://example.com", 400),
    # A hundred with the Host, and one more.
    ("\r\n".join(["a: b"] * 99), 401), ("\r\n".join(["a: b"] * 100), 431)])
def test_headers_are_read_as_those_of_http(server, capsys, header, status):
    """One that is read goes on to the check of the key, which there is none
    of, and one that cannot be is refused as every other request is."""
    head = f"POST /mcp HTTP/1.1\r\nHost: localhost:{server.port}\r\n{header}"
    assert _told(server, f"{head}\r\n\r\n".encode("latin-1")) == (
        status, -32600)
    assert capsys.readouterr().err == ""


def _discover(server):
    """A whole request, as bytes."""
    body = json.dumps(DISCOVER).encode()
    head = HEAD.replace("100\r\n\r\n", f"{len(body)}\r\n") % server.port
    return (f"{head}Mcp-Method: server/discover\r\n"
            f"MCP-Protocol-Version: {REVISION}\r\n\r\n").encode() + body


def test_what_a_header_holds_is_read_without_what_is_round_it(server):
    """Blanks before it and after it, small letters and capitals in its name,
    a line that ends in a line feed alone, and bytes that are not ASCII."""
    whole = _discover(server)
    for old, new in ((b"Host: localhost", b"hOsT:localhost"),
                     (b"Bearer", b"\t  Bearer "),
                     (b"application/json", b"application/json \t "),
                     (b"\r\nMcp", b" \nMcp"),
                     (b"\r\nMcp", b"\r\nX-More: caf\xe9\x80\r\nMcp")):
        assert old in whole
        assert _told(server, whole.replace(old, new)) == (200, None), new


@pytest.mark.parametrize("name, told", [
    ("Host", (403, -32600)), ("Authorization", (401, -32600)),
    ("Content-Type", (415, -32600)), ("Content-Length", (400, -32600)),
    ("Mcp-Method", (400, -32020)), ("MCP-Protocol-Version", (400, -32020))])
def test_no_other_blank_is_left_out_of_what_a_header_holds(server, name,
                                                           told):
    """Python has more of them than HTTP, to which each is a character like
    any other, and what holds one is not what was asked for."""
    whole = _discover(server)
    [line] = [each for each in whole.split(b"\r\n")
              if each.startswith(name.encode())]
    held = line.partition(b": ")[2]
    for blank in (b"\v", b"\f", b"\x1c", b"\x85", b"\xa0"):
        for other in (blank + held, held + blank):
            sent = whole.replace(line, line.replace(held, other))
            assert _told(server, sent) == told, other


@pytest.mark.parametrize("before", ["Host", "calhost", "Content-Type",
                                    "\r\n\r\n", "\n"])
def test_a_head_that_its_caller_ends_is_not_taken_for_a_whole_one(server,
                                                                  before):
    """After its first line, in a header, after one, and before the end of
    the last and of the empty line. Taken for whole, one that carries no key
    would be told so, or be refused for the Host it lacks."""
    head = (HEAD % server.port).replace("Bearer", "Basic")
    assert _told(server, head[:head.rindex(before)].encode()) == (
        400, -32600)


def test_a_target_beyond_ascii_is_given_to_no_parser_of_addresses(
        server, monkeypatch):
    """It is refused as the line is read. Python's own parser looks for the
    plain form of a host's characters, which in the largest head costs more
    than all the rest of reading it."""
    plain = []
    monkeypatch.setattr(unicodedata, "normalize",
                        lambda form, text: plain.append(text) or text)
    assert _told(server, b"POST http://\xa8/mcp HTTP/1.1\r\n\r\n") == (
        400, -32600)
    assert plain == []


def test_a_head_is_never_given_to_a_parser_of_emails(server, monkeypatch):
    """The standard library has one, which looks in it for the email's parts:
    so that the largest head, whose parts are the slowest to look for, costs
    its reading alone."""
    parsed = []
    monkeypatch.setattr(FeedParser, "feed",
                        lambda self, data: parsed.append(data))
    head = (HEAD % server.port).replace("Bearer", "Basic")
    type_, slow = "application/json", 'multipart/x;"'
    head = head.replace(type_, slow.ljust(
        mcp_server.HEAD - len(head) + len(type_), ";")).encode()
    assert len(head) == mcp_server.HEAD
    assert _told(server, head) == (401, -32600)
    assert _told(server, _discover(server)) == (200, None)
    assert parsed == []


# What a request made at random is put together from: what HTTP has a meaning
# for, and what an email has, the parameters of its parts above all.
_LINES = [b"POST /mcp HTTP/1.1"] * 12 + [
    b"GET /mcp", b"POST /mcp", b"GET /mcp HTTP/0.9", b"POST /mcp HTTP/1.0",
    b"POST  /mcp\tHTTP/1.1", b"POST //mcp?a#b HTTP/1.1", b"HEAD /mcp HTTP/1.1",
    b"POST http://[/mcp HTTP/1.1", b"POST /mcp HTTP/\xb2.0", b"PRI * HTTP/2.0",
    b"\x16\x03\x01", b"\0", b" ", b""]
_NAMES = [b"Content-Type"] * 24 + [
    b"Content-Transfer-Encoding", b"Content-Length", b"Expect", b"Connection",
    b"Transfer-Encoding", b"Origin", b"X-More", b"X ", b" X", b"\xe9", b""]
_KINDS = [b"multipart/x"] * 4 + [
    b"multipart/digest", b"message/rfc822", b"message/delivery-status",
    b"application/json", b"100-continue", b"chunked", b"-1", b"/", b""]
_KEYS = [b"boundary", b"boundary", b"charset", b"a", b""]
_PLACES = [b"", b"*", b"*", b"*0", b"*0*", b"*1", b"*" + b"5" * 4_301, b"*-"]
_VALUES = [b"a", b"--a", b"", b"\0'x'a", b"utf-8''%ff", b'"a', b'";"', b"\\",
           b"\xff", b"a\rb: c", b"a\r\n b", b"a\r\nb: c", b"5" * 4_301]


def _at_random(chance, port):
    """A request that chance made of these."""
    given = [b"Host: localhost:%d" % port] * chance.choice([0, 1, 1, 1, 1, 2])
    given += [b"Authorization: Bearer " + AGENT_KEY.encode()] * \
        chance.choice([0, 1])
    for _ in range(chance.randrange(4)):
        given.append(b"%s: %s" % (chance.choice(_NAMES), b";".join(
            [chance.choice(_KINDS)] + [b"%s%s=%s" % tuple(
                map(chance.choice, (_KEYS, _PLACES, _VALUES)))
                for _ in range(chance.randrange(5))])))
    chance.shuffle(given)
    end = chance.choice([b"\r\n"] * 4 + [b"\n"])
    return end.join([chance.choice(_LINES), *given]) + end * \
        chance.choice([1] + [2] * 9) + chance.choice([b"", b"{}", b"--a\n"])


def test_whatever_is_sent_is_answered_with_a_status(server, capsys):
    """The same three hundred requests each time, and never a fault."""
    chance = random.Random(9112)
    for _ in range(300):
        sent = _at_random(chance, server.port)
        status, _ = _answered(server, sent)
        assert status != 500, sent
        assert capsys.readouterr().err == "", sent


@pytest.mark.parametrize("empty", [b"\r\n", b"\n"])
def test_one_empty_line_before_a_request_is_passed_over(server, capsys,
                                                        empty):
    """As RFC 9112 advises: the request is answered as it is without it. A
    second is not, nor a line of blanks, nor one that nothing comes after."""
    whole = _discover(server)
    keyless = whole.replace(AGENT_KEY.encode(), b"0" * 64)
    for sent, told in ((whole, (200, None)), (keyless, (401, -32600))):
        assert _told(server, sent) == _told(server, empty + sent) == told
    for sent in (empty * 2 + whole, b" " + empty + whole, empty,
                 empty + b" " + empty + whole):
        assert _told(server, sent) == (400, -32600), sent[:4]
    assert capsys.readouterr().err == ""


@pytest.mark.parametrize("empty", [b"\r\n", b"\n"])
def test_a_request_may_come_a_while_after_its_empty_line(memory, serve,
                                                         empty):
    """As long as its head has time, which is more here, for a machine that
    is busy."""
    server = serve(memory, head_deadline=30)
    with socket.create_connection(("127.0.0.1", server.port),
                                  timeout=5) as caller:
        caller.sendall(empty)
        assert _open(caller)
        caller.sendall(_discover(server))
        assert caller.recv(65536).startswith(b"HTTP/1.1 200 ")


def test_an_empty_line_before_a_head_is_no_part_of_its_size(server):
    """The largest head there may be, and one that is a byte over it."""
    whole = _discover(server)
    left = mcp_server.HEAD - whole.index(b"\r\n\r\n") - 4
    for over, told in ((0, (200, None)), (1, (431, -32600))):
        more = b"X-More: ".ljust(left + over - 2, b"a") + b"\r\n"
        sent = whole.replace(b"Mcp-Method", more + b"Mcp-Method")
        for empty in (b"", b"\r\n", b"\n"):
            assert _told(server, empty + sent) == told, (over, empty)


@pytest.mark.parametrize("version", ["0.9", "1.0", "1.1", "1.9"])
def test_an_answer_has_a_status_whatever_version_is_named(server, version):
    assert _told(server, _discover(server).replace(
        b"HTTP/1.1", f"HTTP/{version}".encode())) == (200, None)


@pytest.mark.parametrize("version, told", [
    ("0.9", [b"200"]), ("1.0", [b"200"]), ("1.1", [b"100", b"200"]),
    ("1.9", [b"100", b"200"])])
def test_a_go_ahead_is_given_in_the_versions_that_have_it_alone(
        server, version, told):
    """What asks for it in an older one is ignored, as RFC 9110 has it."""
    sent = _discover(server).replace(
        b"HTTP/1.1", f"HTTP/{version}".encode()).replace(
            b"Mcp-Method", b"Expect: 100-continue\r\nMcp-Method")
    with socket.create_connection(("127.0.0.1", server.port),
                                  timeout=5) as caller:
        caller.sendall(sent)
        answer = b"".join(iter(lambda: caller.recv(65536), b""))
    assert [line.split()[1] for line in answer.splitlines()
            if line.startswith(b"HTTP/1.1 ")] == told


def test_more_than_the_rate_in_a_second_is_refused_for_that_key(memory,
                                                                serve):
    """By a clock of the test's own, so that no machine is too slow."""
    now = [100.0]
    server = serve(memory, clock=lambda: now[0])
    agent, host = (Client(server.port, key) for key in (AGENT_KEY, HOST_KEY))

    def statuses(count):
        return [agent.send(DISCOVER).status for _ in range(count)]

    assert statuses(20) == [200] * 20
    now[0] += 0.5
    assert statuses(35) == [200] * 30 + [429] * 5
    assert host.send(DISCOVER).status == 200
    # The first twenty are over a second old, and the thirty are not.
    now[0] += 0.5
    assert statuses(21) == [200] * 20 + [429]
    assert agent.send(DISCOVER).headers["Retry-After"] == "1"


# The message.

@pytest.mark.parametrize("body", [b"", b"{", b"caf\xe9", b'{"id": NaN}',
                                  b"[" * 200_000,
                                  b'{"id": ' + b"9" * 5000 + b"}"])
def test_a_body_that_is_not_json_is_a_parse_error(agent, body):
    answer = agent.send(DISCOVER, body=body)
    assert (answer.status, answer.code) == (400, -32700)
    assert answer.json["id"] is None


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


def test_a_method_is_known_by_what_answers_it_alone(server, agent,
                                                    monkeypatch):
    """One more is told to a caller that waits, and is given its own result,
    by being added there and nowhere else."""
    monkeypatch.setitem(mcp_server._METHODS, "ping",
                        lambda memory, message, key, gone: {"by": key})
    assert agent.ask("ping").result["by"] == "agent"
    with socket.create_connection(("127.0.0.1", server.port),
                                  timeout=5) as caller:
        caller.sendall(_asking(server, Mcp_Method=["ping"]))
        assert caller.recv(65536) == b"HTTP/1.1 100 Continue\r\n\r\n"


def test_a_notification_is_taken_with_no_body(agent):
    answer = agent.send(message("notifications/cancelled", id=None,
                                meta=None))
    assert (answer.status, answer.body) == (202, b"")


def test_a_notification_that_is_refused_is_told_so_with_no_id(agent):
    """It has none to give back, and JSON-RPC has an answer hold one, which
    is then null."""
    answer = agent.send(message("notifications/cancelled", id=None,
                                meta=None), mcp_method="tools/list")
    assert (answer.status, answer.code) == (400, -32020)
    assert answer.json["id"] is None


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


@pytest.mark.parametrize("tool", TOOLS, ids=[tool.name for tool in TOOLS])
def test_a_tool_of_the_other_key_is_forbidden_and_says_so(host, agent, tool):
    answer = {"host": agent, "agent": host}[tool.key].call(tool.name)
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

# Each check, in order, with what answers a request that fails it: the
# status, the JSON-RPC code, and words of the message, by which two checks of
# one status are told apart.
ORDER = [
    ("path", 404, -32600, "endpoint is /mcp"), ("host", 403, -32600, "Host"),
    ("origin", 403, -32600, "Origin"), ("method", 405, -32600, "POST"),
    ("key", 401, -32600, "key"), ("rate", 429, -32600, "too many"),
    ("type", 415, -32600, "application/json"),
    ("length", 411, -32600, "with its length"),
    ("size", 413, -32600, "at most"), ("arrival", 408, -32600, "in time"),
    ("json", 400, -32700, "not JSON"), ("message", 400, -32600, "not one"),
    ("headers", 400, -32020, "Mcp-Method"),
    ("_meta", 400, -32602, "in its _meta"),
    ("version", 400, -32022, "alone."),
    ("rpc method", 404, -32601, "no such method"),
    ("tool", 200, -32602, "no such tool"),
    ("arguments", 200, None, "words is a string")]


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
    if "arrival" in names:
        changed["content_length"] = "5000"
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
    sent = message(method, {"name": name, "arguments": {
        "words": 5 if "arguments" in names else "a"}}, meta=meta)
    body = b"{" if "json" in names else b"[]" if "message" in names else None
    return sent, {**changed, "body": body}


@pytest.mark.parametrize("place", range(len(ORDER)))
def test_the_first_check_that_fails_answers(memory, serve, place):
    """A request that fails a check and every check after it is answered by
    that one."""
    name, status, code, words = ORDER[place]
    names = [each[0] for each in ORDER[place:]]
    server = serve(memory, rate=0 if "rate" in names else 50,
                   deadline=0.3 if name == "arrival" else 20, linger=0.3)
    sent, changed = _wrong(names)
    answer = Client(server.port, AGENT_KEY).send(sent, **changed)
    assert (answer.status, answer.code) == (status, code), name
    # The ID, once the body has been read as a message, and null before that.
    read = [each[0] for each in ORDER].index("message")
    assert answer.json["id"] == (1 if place > read else None)
    told = answer.failure if code is None else \
        answer.json["error"]["message"]
    assert words in told, name


def test_the_arguments_are_looked_at_before_the_memory_is(tmp_path, serve):
    """While the memory does not open, a call that is wrong is told so."""
    server = serve(Memory(SqliteDatabase(tmp_path / "m.db", lambda: ""),
                          lambda: 4))
    agent = Client(server.port, AGENT_KEY)
    assert "words" in agent.call("search_text").failure
    assert "unavailable" in agent.call("search_text", words="a").failure


# A refusal reaches a caller that is still sending.

def test_a_refusal_before_the_body_reaches_a_caller_still_sending(memory,
                                                                  serve):
    """The whole of what it sends is taken, and dropped: a connection closed
    on it would fail its sending, and it might never read why."""
    server = serve(memory, linger=20)
    head = (HEAD.replace("100\r\n", "8000000\r\n") % server.port)
    for _ in range(5):
        with socket.create_connection(("127.0.0.1", server.port),
                                      timeout=5) as caller:
            caller.sendall(head.replace("Bearer", "Basic").encode())
            time.sleep(0.02)
            caller.sendall(b" " * 8_000_000)
            assert caller.recv(65536).startswith(b"HTTP/1.1 401 ")


@pytest.mark.parametrize("asking", ["100-continue", "100-Continue"])
def test_a_caller_that_waits_to_be_told_sends_no_body_that_is_refused(
        server, asking):
    """curl asks before it sends a large body: Expect: 100-continue, which is
    one in small letters and in capitals."""
    body = json.dumps(DISCOVER).encode()
    head = (HEAD.replace("100\r\n", f"{len(body)}\r\n") % server.port)
    names = (f"Expect: {asking}\r\nMcp-Method: server/discover\r\n"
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


def _asking(server, **names):
    """The head of a request whose caller waits to be told to send its body,
    with these headers in place of its own, each with every value that it is
    sent with."""
    given = {"Host": [f"localhost:{server.port}"],
             "Authorization": [f"Bearer {AGENT_KEY}"],
             "Content-Type": ["application/json"], "Content-Length": ["100"],
             "Expect": ["100-continue"], "Mcp-Method": ["server/discover"],
             "MCP-Protocol-Version": [REVISION],
             **{name.replace("_", "-"): each for name, each in names.items()}}
    return "\r\n".join(["POST /mcp HTTP/1.1", *(
        f"{name}: {value}" for name, values in given.items()
        for value in values), "\r\n"]).encode()


@pytest.mark.parametrize("names, told", [
    ({"MCP_Protocol_Version": []}, (400, -32020)),
    ({"MCP_Protocol_Version": [REVISION] * 2}, (400, -32020)),
    ({"MCP_Protocol_Version": ["2025-11-25"]}, (400, -32022)),
    ({"Mcp_Method": []}, (400, -32020)),
    ({"Mcp_Method": ["tools/list"] * 2}, (400, -32020)),
    ({"Mcp_Method": ["tools/none"]}, (404, -32601)),
    ({"Mcp_Method": ["tools/call"]}, (400, -32020)),
    ({"Mcp_Method": ["tools/call"], "Mcp_Name": ["search_text"] * 2},
     (400, -32020)),
    ({"Mcp_Method": ["tools/call"], "Mcp_Name": ["=?base64?!?="]},
     (400, -32020)),
    ({"Mcp_Method": ["tools/call"], "Mcp_Name": ["record_message"]},
     (403, -32602)),
    ({"Authorization": [f"Bearer {HOST_KEY}"], "Mcp_Method": ["tools/call"],
      "Mcp_Name": ["search_text"]}, (403, -32602)),
    ({"Content_Length": ["0"]}, (400, -32700))])
def test_no_go_ahead_is_given_to_what_the_headers_already_refuse(
        server, names, told):
    """Whatever the body is, so that the caller is told why at once and sends
    none, as RFC 9110, 10.1.1, has it. Its ID, which the body would tell, is
    null."""
    status, body = _answered(server, _asking(server, **names))
    answer = json.loads(body)
    assert (status, answer["error"]["code"]) == told
    assert answer["id"] is None


@pytest.mark.parametrize("names", [
    {}, {"Mcp_Method": ["tools/list"]},
    {"Mcp_Method": ["tools/call"], "Mcp_Name": ["search_text"]},
    {"Mcp_Method": ["tools/call"], "Mcp_Name": [
        f"=?base64?{base64.b64encode(b'search_text').decode()}?="]},
    {"Authorization": [f"Bearer {HOST_KEY}"], "Mcp_Method": ["tools/call"],
     "Mcp_Name": ["record_message"]},
    {"Mcp_Method": ["notifications/cancelled"]}])
def test_a_go_ahead_is_given_to_what_may_yet_be_right(server, names):
    """By the key that it carries, the host's or the agent's."""
    with socket.create_connection(("127.0.0.1", server.port),
                                  timeout=5) as caller:
        caller.sendall(_asking(server, **names))
        assert caller.recv(65536) == b"HTTP/1.1 100 Continue\r\n\r\n"


@pytest.mark.parametrize("key", [AGENT_KEY, HOST_KEY])
@pytest.mark.parametrize("name", ["none", ""])
def test_a_tool_there_is_not_is_told_to_a_caller_that_waits_as_to_any(
        server, key, name):
    """Once it has sent its body, which has the ID that the answer carries:
    HTTP has such an answer for a success, and a client may give up at one
    with no ID."""
    sent = message("tools/call", {"name": name, "arguments": {}}, id="a-1")
    body = json.dumps(sent).encode()
    with socket.create_connection(("127.0.0.1", server.port),
                                  timeout=5) as caller:
        caller.sendall(_asking(
            server, Authorization=[f"Bearer {key}"], Mcp_Name=[name],
            Mcp_Method=["tools/call"], Content_Length=[str(len(body))]))
        assert caller.recv(65536) == b"HTTP/1.1 100 Continue\r\n\r\n"
        caller.sendall(body)
        answer = b"".join(iter(lambda: caller.recv(65536), b""))
    assert answer.startswith(b"HTTP/1.1 200 ")
    told = json.loads(answer.partition(b"\r\n\r\n")[2])
    assert (told["id"], told["error"]["code"]) == ("a-1", -32602)
    assert told == Client(server.port, key).send(sent).json


# The connections.

def test_a_caller_waits_where_the_key_of_every_connection_has_passed(
        memory, serve):
    """And is answered once there is a place."""
    server = serve(memory, connections=2, deadline=30)
    shown = [_shown(server) for _ in range(2)]
    ending = threading.Event()

    def end():
        ending.set()
        for each in shown:
            each.close()

    timer = threading.Timer(0.5, end)
    timer.start()
    assert Client(server.port, AGENT_KEY).send(DISCOVER).status == 200
    assert ending.is_set()
    timer.join()


def _silent(server, count=1):
    """Connections that send nothing, each under way at the server."""
    under_way = server._server._under_way
    most = len(under_way) + count
    made = [socket.create_connection(("127.0.0.1", server.port), timeout=20)
            for _ in range(count)]
    until = time.monotonic() + 20
    while len(under_way) < most:
        assert time.monotonic() < until
        time.sleep(0.001)
    return made


def _open(caller):
    """Whether the server has left a connection open, and said nothing."""
    return not select.select([caller], [], [], 0.2)[0]


def test_the_oldest_whose_key_has_not_passed_is_closed_when_no_place_is_free(
        memory, serve):
    """And neither an older one whose key has, nor a newer one."""
    server = serve(memory, connections=3, head_deadline=30, deadline=30)
    body = json.dumps(DISCOVER).encode()
    shown = _shown(server, len(body))
    [oldest], [newer] = _silent(server), _silent(server)
    agent = Client(server.port, AGENT_KEY)
    began = time.monotonic()
    assert agent.send(DISCOVER).status == 200
    assert time.monotonic() - began < 10
    assert oldest.recv(10) == b""
    assert _open(newer)
    shown.sendall(body)
    assert shown.recv(65536).startswith(b"HTTP/1.1 200 ")
    for each in (shown, oldest, newer):
        each.close()
    # Nothing is kept of a connection that is over.
    until = time.monotonic() + 20
    while server._server._under_way:
        assert time.monotonic() < until
        time.sleep(0.001)
    assert not server._server._keyless


@pytest.mark.parametrize("change, status", [
    (("Bearer", "Basic"), 401), (("/mcp", "/other"), 404),
    (("Content-Type", "X-More: " + "a" * 17_000 + "\r\nContent-Type"), 431)])
def test_a_caller_refused_before_its_key_passed_gives_up_its_place(
        memory, serve, monkeypatch, change, status):
    """It is closed first, at once and before one that is older, though what
    it is still sending would be dropped for much longer."""
    monkeypatch.setattr(mcp_server, "GRACE", 20)
    server = serve(memory, connections=2, head_deadline=30, linger=30)
    [older] = _silent(server)
    with socket.create_connection(("127.0.0.1", server.port),
                                  timeout=20) as refused:
        refused.sendall((HEAD % server.port).replace(*change).encode())
        assert refused.recv(65536).startswith(f"HTTP/1.1 {status} ".encode())
        began = time.monotonic()
        assert Client(server.port, AGENT_KEY).send(DISCOVER).status == 200
        assert time.monotonic() - began < 10
        assert _open(older)
    older.close()


def test_a_caller_whose_key_had_passed_is_not_closed_for_being_refused(
        memory, serve):
    server = serve(memory, connections=1, linger=0.5)
    with socket.create_connection(("127.0.0.1", server.port),
                                  timeout=20) as refused:
        began = time.monotonic()
        refused.sendall((HEAD % server.port).replace(
            "application/json", "text/plain").encode())
        assert refused.recv(65536).startswith(b"HTTP/1.1 415 ")
        assert Client(server.port, AGENT_KEY).send(DISCOVER).status == 200
        assert time.monotonic() - began >= 0.5


def test_a_request_whose_connection_was_closed_for_another_is_not_carried_out(
        memory, serve):
    """Its key passes just as it is closed, and all of it has been read by
    then: its caller, who is told nothing, sends it again."""
    server = serve(memory, connections=1, head_deadline=30)
    looked, go_on, whose = threading.Event(), threading.Event(), server.whose

    def slow(given):
        if not looked.is_set():
            looked.set()
            assert go_on.wait(20)
        return whose(given)

    server.whose = slow
    host, given = Client(server.port, HOST_KEY), said("k", "The harbour")
    sent = message("tools/call", {"name": "record_message",
                                  "arguments": given})
    body = json.dumps(sent).encode()
    headers = {**host.headers(sent), "Content-Length": len(body)}
    answers = []
    with socket.create_connection(("127.0.0.1", server.port),
                                  timeout=20) as caller:
        caller.sendall(b"POST /mcp HTTP/1.1\r\n" + "".join(
            f"{name}: {value}\r\n" for name, value in
            headers.items()).encode() + b"\r\n" + body)
        assert looked.wait(20)
        other = threading.Thread(target=lambda: answers.append(Client(
            server.port, AGENT_KEY).call("read_message", id="message:1")))
        other.start()
        assert caller.recv(65536) == b""
        go_on.set()
        other.join(20)
    assert "no message" in answers[0].failure
    assert host.call("record_message", **given).held["created"]


def test_callers_that_wait_for_a_place_are_not_closed_for_each_other(
        memory, serve, monkeypatch):
    """Each that gets a place has a moment to show its key, a longer one
    here for a machine that is busy, though the next waits behind it and
    every other place is taken for long."""
    monkeypatch.setattr(mcp_server, "GRACE", 20)
    server = serve(memory, connections=2, rate=1000, deadline=30)
    shown = [_shown(server) for _ in range(2)]
    answers = []
    waiting = [threading.Thread(target=lambda: answers.append(
        Client(server.port, AGENT_KEY).send(DISCOVER).status))
        for _ in range(60)]
    for each in waiting:
        each.start()
    shown[0].close()
    for each in waiting:
        each.join(20)
    assert answers == [200] * 60
    shown[1].close()


@pytest.fixture
def many_files():
    """Leave for both ends of some three hundred connections in this one
    process: a Mac's terminal often allows 256 open files."""
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    wanted = 1024
    if hard != resource.RLIM_INFINITY and hard < wanted:
        pytest.skip(f"this machine allows no more than {hard} open files")
    if soft != resource.RLIM_INFINITY and soft < wanted:
        resource.setrlimit(resource.RLIMIT_NOFILE, (wanted, hard))
    yield
    resource.setrlimit(resource.RLIMIT_NOFILE, (soft, hard))


def test_silent_connections_shut_nobody_out(memory, serve, many_files):
    """As many at once as fill every place and the system's queue: a caller
    with a key is answered well within the five seconds that Claude Code
    gives its first call. Here they would keep their places for half a
    minute."""
    server = serve(memory, head_deadline=30)
    silent = [socket.create_connection(("127.0.0.1", server.port), timeout=20)
              for _ in range(3 * mcp_server.CONNECTIONS)]
    began = time.monotonic()
    assert Client(server.port, AGENT_KEY).send(DISCOVER).status == 200
    assert time.monotonic() - began < 5
    for each in silent:
        each.close()


def test_a_stop_waits_for_nobody_who_sends_nothing(memory):
    server = McpServer(alone(memory), host_key=HOST_KEY,
                       agent_key=AGENT_KEY, address="127.0.0.1", port=0,
                       release="0", connections=2)
    server.start()
    callers = [socket.create_connection(("127.0.0.1", server.port))
               for _ in range(4)]
    time.sleep(0.2)
    began = time.monotonic()
    server.stop()
    # The calls under way would be given five seconds.
    assert time.monotonic() - began < 4
    for caller in callers:
        caller.settimeout(2)
        try:
            assert caller.recv(10) == b""
        except ConnectionResetError:
            pass
        caller.close()


class _Stopped:
    """A server that is told to stop during a call. The call's read says by
    during that it is under way, and is held there until the stop has ended
    the reading side of its connection, as a caller that goes does."""

    def __init__(self, memory):
        self.server = McpServer(alone(memory), host_key=HOST_KEY,
                                agent_key=AGENT_KEY, address="127.0.0.1",
                                port=0, release="0")
        self.under_way = threading.Event()

    def during(self):
        [connection] = self.server._server._under_way
        self.under_way.set()
        assert select.select([connection], [], [], 20)[0]

    def answer(self, sent):
        """What the call is answered."""
        self.server.start()
        answers = []
        asking = threading.Thread(target=lambda: answers.append(
            Client(self.server.port, AGENT_KEY).send(sent, timeout=60)))
        asking.start()
        assert self.under_way.wait(20)
        self.server.stop()
        asking.join(20)
        return answers[0]


def test_a_stop_waits_for_the_call_under_way_and_is_no_caller_gone():
    told = []

    class Slow:
        def reading(self, seconds, gone):
            stopped.during()
            told.append(gone())
            raise StorageUnavailable("failed", "it is slow")

    stopped = _Stopped(Memory(Slow(), lambda: 4))
    assert "it is slow" in stopped.answer(SEARCH).failure
    assert told == [False]


def test_a_search_under_way_at_a_stop_is_answered_with_what_it_found(
        memory, database, monkeypatch):
    """However long the search takes: it is asked of its caller at every
    look, and the first is held until the stop has done its part."""
    record(memory, LONG_TEXT)
    monkeypatch.setattr(limits, "READING", 60)
    monkeypatch.setattr(mcp_server, "STOP_WAIT", 60)
    monkeypatch.setattr(driver, "_ASKED_EVERY", 0)
    stopped = _Stopped(memory)
    asked, reading = [], database.reading

    def watched(seconds, gone):
        """The search's own read, and what it is told of its caller."""
        def told():
            if not asked:
                stopped.during()
            asked.append(gone())
            return asked[-1]
        return reading(seconds, told)

    monkeypatch.setattr(database, "reading", watched)
    answer = stopped.answer(message("tools/call", {
        "name": "search_text",
        "arguments": {"words": " ".join(SLOW_WORDS.split()[:3])}}))
    # It was asked, and went on to its end.
    assert asked and not any(asked)
    [row] = answer.held["rows"]
    assert row["id"] == "message:1"


# A caller that goes.

@pytest.mark.parametrize("leaves", [False, True])
def test_a_read_is_told_whether_its_caller_has_gone(leaves):
    """And a caller that waits, or that sends more than its request, has
    not. The server is stopped only once the read has its answer, since a
    stop is not taken for a caller that has gone."""
    asked, ended, told = threading.Event(), threading.Event(), []

    class Watching:
        def reading(self, seconds, gone):
            told.append(gone())
            asked.set()
            until = time.monotonic() + (10 if leaves else 0.5)
            while time.monotonic() < until and not gone():
                time.sleep(0.01)
            told.append(gone())
            ended.set()
            raise OutOfTime

    server = McpServer(alone(Memory(Watching(), lambda: 4)),
                       host_key=HOST_KEY, agent_key=AGENT_KEY,
                       address="127.0.0.1", port=0, release="0")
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
        # The head of an answer and its body arrive one after the other, and
        # the connection is then reset, since more was sent than was read.
        said = b""
        while b"took too long" not in said:
            more = caller.recv(65536)
            assert more
            said += more
        caller.close()
    assert ended.wait(20)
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
