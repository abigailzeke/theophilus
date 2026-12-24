"""The MCP server: one endpoint, POST /mcp, over Streamable HTTP in one
revision of the protocol, stateless.

Two keys open it, the host's and the agent's, and the key a request carries
decides which tools it is listed and which it may call. server/discover and
tools/list never touch the memory, so they are answered while it is still
being opened.

A request is held to these checks in this order, and the first that fails
answers it: its first line, as the standard library reads it, and its
headers, as HTTP has them; its path, Host, with the host that its first line
may name, Origin, HTTP method, key and rate; its body's type, length, size
and arrival; then the message, its headers, its _meta, its revision, its
method, its tool and the tool's arguments. A caller that waits to be told to
send its body is told so only where what its headers say of the message
passes these last checks too, but for a tool that there is not, whose error
is an answer of status 200 and is given to the whole message alone. Every
refusal is a JSON-RPC error, with the request's ID once that is known. One
that comes before the body was read never reads it: what the caller is still
sending is dropped for LINGER seconds, so that the refusal reaches it.

A connection carries one request, on a thread of its own, and is closed.
At most CONNECTIONS are served at once. When no place is free, one whose key
has not passed is closed for the next, so that whoever has no key keeps
nobody out: one that was refused already, or else the oldest, once it has
had GRACE seconds to show its key. Where the key of every one has passed,
the next waits its turn in the system's queue. The head of a request has
HEAD_DEADLINE seconds to arrive, HEAD bytes to take and HEADERS headers to
hold. Once its key has passed, the request has DEADLINE seconds in all, from
when its connection was taken. The rate is counted over the second before
each request, by key: one that would be more than RATE in it is refused, and
is not itself counted.

While a tool reads for a caller, the connection is looked at now and then,
and the read is ended once the caller has closed it. A tool that writes is
carried out whatever the caller does. A stop, which ends the reading side of
every connection, is not taken for a caller that has gone, and the read goes
on.

Nothing a request holds is ever written to standard error, where an
unexpected fault is told by its class and its place in the code."""

import hmac
import io
import re
import select
import socket
import socketserver
import sys
import threading
import time
import traceback
from collections import OrderedDict, deque
from collections.abc import Callable, Iterable
from http.server import BaseHTTPRequestHandler
from pathlib import PurePath
from typing import Any

from palace.core.json_text import written
from palace.core.memory import Memory
from palace.inbound import mcp_messages as mcp
from palace.inbound.mcp_messages import Message, Refusal
from palace.inbound.tools import AGENT, HOST, INSTRUCTIONS, TOOLS, Tool, call
from palace.names import CODE, PRODUCT

PATH = "/mcp"

# The largest body, in bytes: 8 MiB. It holds the longest message written as
# UTF-8 with nothing escaped that JSON does not require, whatever its
# characters are. A million emoji written as escapes take some 12 MB, and
# are too many.
BODY = 8 * 1024 * 1024

# The largest head, which is a request's first line and its headers, in bytes;
# and the most headers in one.
HEAD = 16 * 1024
HEADERS = 100

# Requests a second for one key.
RATE = 50

# Seconds: for the head of a request to arrive; for a request with a key to
# arrive whole, and for each write of its answer; for what a refused caller
# is still sending to be dropped; and for the calls under way to end at a
# stop.
HEAD_DEADLINE = 2.0
DEADLINE = 10.0
LINGER = 2.0
STOP_WAIT = 5.0

CONNECTIONS = 64

# How long a connection is never closed for another, in seconds. A caller on
# this machine sends its head within milliseconds, and without this those
# that wait for a place would each be closed for the next as they got one.
GRACE = 0.1

# How long a client may keep the answers of server/discover and tools/list,
# in milliseconds, and for whom: they vary by key.
_KEPT = {"ttlMs": 3_600_000, "cacheScope": "private"}

_LOOPBACK = ("127.0.0.1", "localhost", "[::1]")

_JSON = "application/json"

# An empty line of a head, whose lines may end without a carriage return.
_EMPTY = (b"\r\n", b"\n")

# What a request asks for: a path, with the host before it in a whole address,
# and with what may follow it, which is nothing to this server.
_TARGET = re.compile(r"(?:http://([^/?#]*))?([^?#]*)", re.IGNORECASE)

# The name of a header, a token of RFC 9110, and the blanks that may stand
# round what it holds and between its parts. Python knows more of them.
_NAME = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
_BLANKS = " \t"

# How often a wait for a free place looks for a stop, in seconds.
_LOOK = 0.1


class McpServer:
    """The server over memory. It is bound to address and port as it is
    made, start serves it on a thread of its own, and stop ends it.

    host_key and agent_key are the two keys. hosts are the values of Host it
    answers to beside the loopback names at its port. release is the version
    it names itself with."""

    def __init__(self, memory: Memory, *, host_key: str, agent_key: str,
                 address: str, port: int, release: str,
                 hosts: Iterable[str] = (),
                 head_deadline: float = HEAD_DEADLINE,
                 deadline: float = DEADLINE, linger: float = LINGER,
                 rate: int = RATE, connections: int = CONNECTIONS,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.memory = memory
        self.keys = {HOST: host_key.encode("ascii"),
                     AGENT: agent_key.encode("ascii")}
        self.rates = {key: _Rate(rate, clock) for key in self.keys}
        self.itself = {"name": CODE, "title": PRODUCT, "version": release}
        self.head_deadline = head_deadline
        self.deadline = deadline
        self.linger = linger
        self._server = _Server(address, port, connections, self)
        at = self._server.server_address[1]
        self.port: int = at
        self.hosts = frozenset(
            {f"{name}:{at}" for name in _LOOPBACK} |
            # A client leaves out the port that HTTP has by default.
            (set(_LOOPBACK) if at == 80 else set()) |
            {host.lower() for host in hosts})
        self._thread = threading.Thread(target=self._server.serve_forever,
                                        args=(_LOOK,), name="palace-server",
                                        daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        """Take no more requests, drop those still arriving, and wait at
        most STOP_WAIT seconds for the calls under way."""
        self._server.stopping.set()
        self._server.shutdown()
        self._thread.join()
        self._server.server_close()
        self._server.end(STOP_WAIT)

    def whose(self, given: bytes) -> str | None:
        """Whose key was given. Each key is compared, and in constant time,
        so that the time tells nothing of either."""
        same = [name for name, key in self.keys.items()
                if hmac.compare_digest(key, given)]
        return same[0] if same else None

    def answer(self, message: Message, key: str,
               gone: Callable[[], bool]) -> dict[str, Any]:
        """The result of a request that passed every check before its
        method. gone says whether its caller has gone."""
        permit(message, key)
        return _METHODS[message.method](self.memory, message, key, gone)


def permit(message: Message, key: str) -> None:
    """Raises Refusal for a method there is not, and for a tool that is not
    for this key. That there is no such tool is not told here: HTTP has it
    for a success, an answer to the message, whose ID is in its body."""
    if message.method not in _METHODS:
        raise mcp.no_method()
    if message.method == mcp.CALL_TOOL:
        tool = _tool(message)
        if tool is not None and tool.key != key:
            raise Refusal(403, mcp.INVALID_PARAMS,
                          f"The tool {tool.name} is not for this key.")


def _tool(message: Message) -> Tool | None:
    """The tool that a call names, or None where there is none."""
    return next((tool for tool in TOOLS
                 if tool.name == message.params["name"]), None)


def _discover(memory: Memory, message: Message, key: str,
              gone: Callable[[], bool]) -> dict[str, Any]:
    told = {"instructions": INSTRUCTIONS} if key == AGENT else {}
    return {"supportedVersions": [mcp.REVISION],
            "capabilities": {"tools": {}}, **told, **_KEPT}


def _list_tools(memory: Memory, message: Message, key: str,
                gone: Callable[[], bool]) -> dict[str, Any]:
    if message.params.get("cursor") is not None:
        raise Refusal(200, mcp.INVALID_PARAMS,
                      "The list of tools is one page, and has no cursor.")
    return {"tools": [tool.listed() for tool in TOOLS if tool.key == key],
            **_KEPT}


def _call_tool(memory: Memory, message: Message, key: str,
               gone: Callable[[], bool]) -> dict[str, Any]:
    tool = _tool(message)
    if tool is None:
        raise Refusal(200, mcp.INVALID_PARAMS, "There is no such tool.")
    return call(tool, memory, message.params.get("arguments"), gone)


# The methods that there are, each with what gives its result.
_METHODS = {mcp.DISCOVER: _discover, mcp.LIST_TOOLS: _list_tools,
            mcp.CALL_TOOL: _call_tool}


class _Rate:
    """The requests of one key in the last second."""

    def __init__(self, most: int, clock: Callable[[], float]) -> None:
        self._most = most
        self._clock = clock
        self._taken: deque[float] = deque()
        self._guard = threading.Lock()

    def takes(self) -> bool:
        """Count a request, and return whether it is within the rate."""
        with self._guard:
            now = self._clock()
            while self._taken and now - self._taken[0] >= 1:
                self._taken.popleft()
            if len(self._taken) >= self._most:
                return False
            self._taken.append(now)
            return True


class _Server(socketserver.TCPServer):
    allow_reuse_address = True
    request_queue_size = 128

    def __init__(self, address: str, port: int, connections: int,
                 mcp_server: McpServer) -> None:
        self.mcp_server = mcp_server
        self.stopping = threading.Event()
        self._places = threading.BoundedSemaphore(connections)
        self._guard = threading.Lock()
        self._under_way: dict[socket.socket, threading.Thread] = {}
        # Those of them whose key has not passed, in the order in which they
        # are closed when a place is wanted, each with the time from which
        # it may be.
        self._keyless: OrderedDict[socket.socket, float] = OrderedDict()
        if ":" in address:
            self.address_family = socket.AF_INET6
        super().__init__((address, port), _Handler)

    def process_request(self, request: Any, client_address: Any) -> None:
        """Serve a connection on a thread of its own, once there is a place
        for it."""
        wait = 0.0
        while not self._places.acquire(timeout=wait):
            if self.stopping.is_set():
                self.shutdown_request(request)
                return
            wait = self._close_one()
        thread = threading.Thread(target=self._serve,
                                  args=(request, client_address),
                                  name="palace-request", daemon=True)
        with self._guard:
            self._under_way[request] = thread
            self._keyless[request] = time.monotonic() + GRACE
        try:
            thread.start()
        except RuntimeError:
            # The system gives no more threads. The caller's connection is
            # closed, and the server goes on.
            self._over(request)
            self._places.release()
            raise

    def _close_one(self) -> float:
        """Close the first of the connections whose key has not passed, if
        there is one and it may be. Its thread then ends by itself, and
        frees its place. Returns how long to wait for a place before looking
        again."""
        with self._guard:
            if self._keyless:
                request, since = next(iter(self._keyless.items()))
                left = since - time.monotonic()
                if left > 0:
                    return min(left, _LOOK)
                del self._keyless[request]
                try:
                    request.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass  # The caller has gone.
        return _LOOK

    def passed(self, request: Any) -> bool:
        """The key of a connection has passed, and it is closed for no
        other. Returns whether it had not been already."""
        with self._guard:
            return self._keyless.pop(request, None) is not None

    def refused(self, request: Any) -> None:
        """A caller has been told that it is refused. Unless its key had
        passed, its connection is the first to be closed for another."""
        with self._guard:
            if request in self._keyless:
                self._keyless[request] = 0.0
                self._keyless.move_to_end(request, last=False)

    def _over(self, request: Any) -> None:
        with self._guard:
            self._under_way.pop(request, None)
            self._keyless.pop(request, None)

    def handle_error(self, request: Any, client_address: Any) -> None:
        """What the standard library would tell with the caller's address
        and a message."""
        error = sys.exception()
        if isinstance(error, Exception):
            tell(error)

    def _serve(self, request: Any, client_address: Any) -> None:
        try:
            self.finish_request(request, client_address)
        except OSError:
            pass  # The caller has gone.
        except Exception as error:
            tell(error)
        finally:
            self._over(request)
            self.shutdown_request(request)
            self._places.release()

    def end(self, most: float) -> None:
        """Drop what is still arriving, and wait at most `most` seconds for
        the answers under way."""
        with self._guard:
            under_way = dict(self._under_way)
        for connection in under_way:
            try:
                connection.shutdown(socket.SHUT_RD)
            except OSError:
                pass
        until = time.monotonic() + most
        for thread in under_way.values():
            thread.join(max(0.0, until - time.monotonic()))


class _Unread(Exception):
    """There is no request to answer: the caller sent none, or its connection
    was closed for another."""


class _Handler(BaseHTTPRequestHandler):
    """One connection, and the one request it carries."""

    protocol_version = "HTTP/1.1"
    # The head and the body of an answer are two writes, and neither waits.
    disable_nagle_algorithm = True
    server: _Server

    def setup(self) -> None:
        self.mcp_server = self.server.mcp_server
        self.timeout = self.mcp_server.deadline
        # The request's ID, and whether its body was read to its end.
        self.id: str | int | None = None
        self.whole = False
        # What an answer looks at, until the first line has been read.
        self.command, self.requestline = "", ""
        super().setup()
        self.taken = time.monotonic()
        self.arriving = _Arriving(
            self.connection, self.taken + self.mcp_server.head_deadline)
        self.incoming = _Request(io.BufferedReader(self.arriving))
        # The standard library is given a first line to read, and nothing
        # after it: it would take a request's headers for an email's, and
        # look in them for the email's parts.
        self.rfile.close()
        self.rfile = io.BytesIO()

    def handle(self) -> None:
        try:
            try:
                message, key = self._request()
            except TimeoutError:
                if self.arriving.begun:
                    # It is closed at once: a caller that is this late is
                    # waited for no longer.
                    self._answer(Refusal(408, mcp.INVALID_REQUEST,
                                         "The request did not arrive whole "
                                         "in time."))
                return
            if message.id is None:
                self._send(202, None)
            else:
                self._send(200, mcp.result(
                    message.id, self._result(message, key),
                    self.mcp_server.itself))
        except Refusal as refusal:
            self._refuse(refusal)
        except _Unread:
            pass

    def _request(self) -> tuple[Message, str]:
        """The request, once it has passed every check before its method,
        and whose key it carries."""
        self.raw_requestline = self.incoming.first_line()
        if not self.raw_requestline:
            raise _Unread
        if not self.parse_request():
            raise Refusal(400, mcp.INVALID_REQUEST,
                          "The request's first line is empty.")
        self.headers = self.incoming.headers()
        key = self._sender()
        self.arriving.deadline = self.taken + self.mcp_server.deadline
        message = mcp.read(self._body(key))
        self.id = message.id
        mcp.check(message, self._repeated())
        return message, key

    def _result(self, message: Message, key: str) -> dict[str, Any]:
        try:
            return self.mcp_server.answer(message, key, self._gone)
        except Refusal:
            raise
        except Exception as error:
            tell(error)
            raise Refusal(500, mcp.INTERNAL_ERROR,
                          "The server met a fault of its own.") from None

    def _gone(self) -> bool:
        """Whether the caller has closed its side of the connection, looked
        at without waiting and without taking what it may have sent."""
        try:
            watched = select.poll()
            watched.register(self.connection, select.POLLIN)
            closed = bool(watched.poll(0)) and \
                not self.connection.recv(1, socket.MSG_PEEK)
        except (OSError, ValueError):
            closed = True
        # A stop closes that side too. It is set before it does, so it is
        # looked for after the connection was.
        return closed and not self.server.stopping.is_set()

    def _given(self, name: str) -> list[str]:
        """What a header was sent with, each time that it was."""
        return self.headers.get(name.lower(), [])

    def _repeated(self) -> dict[str, list[str]]:
        """What each header that repeats a field of the message was sent
        with."""
        return {name: self._given(name) for name in mcp.HEADERS}

    def _sender(self) -> str:
        """Hold the request to every check before its body, and return whose
        key it carries."""
        path, named = _target(self.path)
        if path != PATH:
            raise Refusal(404, mcp.INVALID_REQUEST,
                          f"The endpoint is {PATH}.")
        # By RFC 9112, 3.2.2, the host of a target counts in place of Host.
        # Here each that is named is one of this server's.
        hosts = self._given("Host")
        if len(hosts) != 1 or not self.mcp_server.hosts.issuperset(
                host.lower() for host in hosts + named):
            raise Refusal(403, mcp.INVALID_REQUEST,
                          "This server does not answer to that Host.")
        if self._given("Origin"):
            raise Refusal(403, mcp.INVALID_REQUEST,
                          "A request with an Origin is refused, since no "
                          "client of this server is a browser.")
        if self.command != "POST":
            raise Refusal(405, mcp.INVALID_REQUEST,
                          "The endpoint takes POST alone.",
                          headers={"Allow": "POST"})
        key = self.mcp_server.whose(self._bearer())
        if key is None:
            raise Refusal(401, mcp.INVALID_REQUEST,
                          "The request does not carry a key of this server.",
                          headers={"WWW-Authenticate": "Bearer"})
        if not self.server.passed(self.request):
            raise _Unread
        if not self.mcp_server.rates[key].takes():
            raise Refusal(429, mcp.INVALID_REQUEST,
                          "There are too many requests with this key. Try "
                          "again in a second.",
                          headers={"Retry-After": "1"})
        return key

    def _bearer(self) -> bytes:
        """The key the request carries, or nothing."""
        given = self._given("Authorization")
        scheme, _, key = given[0].partition(" ") \
            if len(given) == 1 else ("", "", "")
        return key.strip(_BLANKS).encode("latin-1", "replace") \
            if scheme.lower() == "bearer" else b""

    def _body(self, key: str) -> bytes:
        """Hold the body to its type, its length and its size, and read it,
        once its caller, whose key is given, has been told to send it where
        it waits for that."""
        types = self._given("Content-Type")
        if len(types) != 1 or \
                types[0].partition(";")[0].strip(_BLANKS).lower() != _JSON:
            raise Refusal(415, mcp.INVALID_REQUEST,
                          f"The body is sent as {_JSON}.")
        lengths = self._given("Content-Length")
        if len(lengths) != 1 or self._given("Transfer-Encoding"):
            raise Refusal(411, mcp.INVALID_REQUEST,
                          "The body is sent with its length.")
        length = lengths[0]
        if not (length.isascii() and length.isdigit()):
            raise Refusal(400, mcp.INVALID_REQUEST,
                          "The body's length is not a number.")
        # Python reads a number of so many digits only, zeros among them.
        length = length.lstrip("0") or "0"
        if len(length) > len(str(BODY)) or int(length) > BODY:
            raise Refusal(413, mcp.INVALID_REQUEST,
                          f"A body has at most {BODY:,} bytes.")
        # HTTP/1.0 has no such answer: what asks for one there is ignored, as
        # RFC 9110, 10.1.1, has it. The versions sort as text. And nothing is
        # waited for where there is no body to come.
        if int(length) and self.request_version >= "HTTP/1.1" and \
                "100-continue" in map(str.lower, self._given("Expect")):
            self._go_ahead(key)
        body = self.incoming.read(int(length))
        self.whole = True
        if len(body) < int(length):
            raise Refusal(400, mcp.INVALID_REQUEST,
                          "The body is shorter than its length.")
        return body

    def _go_ahead(self, key: str) -> None:
        """Tell the caller to send its body, or refuse it at once where its
        headers alone tell that the message will be."""
        promised = mcp.promised(self._repeated())
        if promised.id is not None:
            permit(promised, key)
        self.send_response_only(100)
        self.end_headers()

    def send_error(self, code: int, message: str | None = None,
                   explain: str | None = None) -> None:
        """The standard library's own refusals, as of a first line it cannot
        read, in the form of every other. What it gives up without one is
        refused by whoever asked it to parse."""
        said = self.responses.get(code, ("The request cannot be read",))[0]
        raise Refusal(int(code), mcp.INVALID_REQUEST, f"{said}.")

    def send_response_only(self, code: int,
                           message: str | None = None) -> None:
        """Begin each answer with a status, and go on with headers, whatever
        version a first line names or leaves out: to HTTP/0.9, for which it
        takes one that it could not read too, the standard library gives
        neither."""
        self.request_version = self.protocol_version
        super().send_response_only(code, message)

    def _refuse(self, refusal: Refusal) -> None:
        self._answer(refusal)
        if not self.whole:
            self.server.refused(self.request)
            self._drop()

    def _answer(self, refusal: Refusal) -> None:
        self._send(refusal.status, mcp.error(refusal, self.id),
                   refusal.headers)

    def _send(self, status: int, answer: dict[str, Any] | None,
              headers: dict[str, str] | None = None) -> None:
        body = b"" if answer is None else written(answer).encode("utf-8")
        self.connection.settimeout(self.mcp_server.deadline)
        self.send_response(status)
        if body:
            self.send_header("Content-Type", _JSON)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _drop(self) -> None:
        """Drop what the caller is still sending, so that it reads the
        answer. A connection closed with bytes unread is reset, which can
        take the answer with it."""
        self.connection.shutdown(socket.SHUT_WR)
        until = time.monotonic() + self.mcp_server.linger
        while (left := until - time.monotonic()) > 0:
            self.connection.settimeout(left)
            if not self.connection.recv(65536):
                return

    def version_string(self) -> str:
        return CODE

    def log_message(self, format: str, *args: Any) -> None:
        """Nothing: a line of the standard library's would hold what the
        caller sent."""


class _Arriving(io.RawIOBase):
    """What a connection receives, under one deadline for all of it, so that
    a request that trickles in is ended as one that stopped is."""

    def __init__(self, connection: socket.socket, deadline: float) -> None:
        self._connection = connection
        self.deadline = deadline
        # Whether anything has arrived.
        self.begun = False

    def readable(self) -> bool:
        return True

    def readinto(self, buffer: Any) -> int:
        left = self.deadline - time.monotonic()
        if left <= 0:
            raise TimeoutError
        self._connection.settimeout(left)
        count = self._connection.recv_into(buffer)
        self.begun = self.begun or count > 0
        return count


class _Request:
    """What a request is read from: its first line, its headers, which with
    it are HEAD bytes in all, and then its body."""

    def __init__(self, arriving: io.BufferedReader) -> None:
        self._arriving = arriving
        self._lines = 0
        self._left = HEAD

    def first_line(self) -> bytes:
        """The first line of the head. One empty line before it is passed
        over, as RFC 9112, 2.2, advises a server to do, and is no part of
        the head's size. A second is not, nor a line of blanks, nor one that
        nothing comes after: it is then the first line itself."""
        line = self._line()
        if line in _EMPTY:
            self._lines, self._left = 0, HEAD
            line = self._line() or line
        return line

    def headers(self) -> dict[str, list[str]]:
        """The headers, up to the empty line that ends them, by the names in
        small letters: what each was sent with, each time that it was. Raises
        Refusal when there are more than HEADERS, and for a line that is no
        name, colon and value, as RFC 9112 has them: so one with a blank
        before its colon, one that goes on with the line before it, one whose
        value holds a carriage return or a NUL, which RFC 9110, 5.5, lets a
        server refuse, and the end of what a caller sent of a head that is
        not whole."""
        headers: dict[str, list[str]] = {}
        for _ in range(HEADERS + 1):
            line = self._line()
            if line in _EMPTY:
                return headers
            # With no colon the end of the line is in what is taken for a name.
            name, _, value = line.decode("latin-1").partition(":")
            value = value.removesuffix("\n").removesuffix("\r")
            if not _NAME.fullmatch(name) or "\r" in value or "\0" in value:
                raise Refusal(400, mcp.INVALID_REQUEST,
                              "The request's headers cannot be read.")
            headers.setdefault(name.lower(), []).append(value.strip(_BLANKS))
        raise Refusal(431, mcp.INVALID_REQUEST,
                      f"A request has at most {HEADERS} headers.")

    def _line(self) -> bytes:
        """The next line of the head. Raises Refusal when the head is over
        its size with it."""
        line = self._arriving.readline(self._left + 1)
        self._lines += 1
        self._left -= len(line)
        if self._left < 0:
            raise Refusal(414 if self._lines == 1 else 431,
                          mcp.INVALID_REQUEST,
                          f"The request's first line and headers take at "
                          f"most {HEAD:,} bytes.")
        return line

    def read(self, count: int) -> bytes:
        return self._arriving.read(count)


def _target(target: str) -> tuple[str, list[str]]:
    """The path of a request's target, and the hosts it names: one where it
    is a whole address, be it an empty one, and none where it is a path
    alone, as whatever is no address of HTTP's is taken to be."""
    host, path = _TARGET.match(target).groups()
    return path, [] if host is None else [host]


def tell(error: Exception) -> None:
    """Tell of a fault of the code on standard error, by its class and by
    where it happened, and with nothing of its message, which may quote what
    a request holds."""
    where = " > ".join(f"{PurePath(each.filename).name}:{each.lineno}"
                       for each in traceback.extract_tb(error.__traceback__))
    print(f"{PRODUCT} met a fault: {type(error).__name__}, {where}",
          file=sys.stderr, flush=True)
