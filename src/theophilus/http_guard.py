"""Request checks shared by the API server and the Tool server.

Both servers refuse a request whose Host is not on their list, read a body
only when it is sent with its length, and ask whether a caller that waits
on a stream or a permission request has gone. Each server words its own
refusals, and each keeps its own rule for an Origin. A body is read whole,
by sized_body, or as it arrives, by streamed_body, which never holds more
than a piece of it at once. What both set on the standard library's server
stands here too."""

import contextlib
import json
import re
import select
import socket
from collections.abc import Iterable, Iterator
from email.message import Message
from typing import Any, BinaryIO

# The address a server listens on unless it is given another.
LOOPBACK = "127.0.0.1"

# The Host names allowed besides those a server is given, each with the
# server's port.
LOOPBACK_NAMES = ("127.0.0.1", "localhost", "[::1]")

# The connections that wait at a server's socket to be taken. The standard
# library's 5 are fewer than come at once, and Linux resets the rest. 128 is
# the most that macOS keeps at any socket (kern.ipc.somaxconn): more would
# wait on Linux alone.
CONNECTIONS_WAITING = 128

# What a request is taken for until its first line has been read, so that
# one that cannot be read is answered with a status line too.
UNREAD_VERSION = "HTTP/1.0"

# Why sized_body refuses a body, with the status for each; and json_body's
# reasons, which add two of their own.
SIZED_REASONS = {
    "length_required": 411,
    "length_not_a_number": 400,
    "too_large": 413,
    "request_timeout": 408,
    "body_short": 400,
}
JSON_REASONS = {
    "unsupported_media_type": 415,
    **SIZED_REASONS,
    "not_json": 400,
}

JSON_TYPE = "application/json"


class BodyRefused(Exception):
    """A request's body was refused. reason is a key of JSON_REASONS, and
    status its HTTP status."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason
        self.status = JSON_REASONS[reason]


def allowed_hosts(port: int, hosts: Iterable[str]) -> frozenset[str]:
    """Returns the Host values a server on port accepts.

    These are the loopback names with the port, the loopback names alone
    when the port is 80 (a browser omits it), and hosts, lower-cased."""
    return frozenset({f"{name}:{port}" for name in LOOPBACK_NAMES} |
                     (set(LOOPBACK_NAMES) if port == 80 else set()) |
                     {host.lower() for host in hosts})


def host_allowed(headers: Message, hosts: frozenset[str]) -> bool:
    """Returns whether headers hold exactly one Host, and it is in
    hosts."""
    given = headers.get_all("Host") or []
    return len(given) == 1 and given[0].strip().lower() in hosts


def sized_body(headers: Message, rfile: BinaryIO, limit: int) -> bytes:
    """Reads a body of at most limit bytes by its Content-Length.

    Raises BodyRefused, for one of SIZED_REASONS, when the length is
    missing, is not a number or is over limit, when a Transfer-Encoding is
    sent, when the read times out, and when fewer bytes arrive than the
    length says. The length is checked before anything is read."""
    size = _length(headers, limit)
    try:
        raw = rfile.read(size)
    except OSError:
        raise BodyRefused("request_timeout") from None
    if len(raw) < size:
        raise BodyRefused("body_short")
    return raw


# The most bytes of a streamed body read at once.
PIECE = 64 * 1024


class StreamedBody:
    """A body read as it arrives, in pieces, by its Content-Length.

    size is its length. Iterating it gives its pieces, in order: each of
    PIECE bytes but the last, so that the first holds the body's first
    PIECE bytes, or all of it. It raises BodyRefused "request_timeout"
    when a read times out, and "body_short" when fewer bytes arrive than
    the length says. drain reads and drops what is left."""

    def __init__(self, rfile: BinaryIO, size: int) -> None:
        self.size = size
        self._rfile = rfile
        self._left = size
        self._broken = False

    def __iter__(self) -> Iterator[bytes]:
        while self._left and not self._broken:
            yield self._read()

    def drain(self) -> None:
        """Read what is left of the body and drop it, so that a refusal
        sent before the body was read whole reaches a caller still sending.
        Stops at a read that times out or finds the body short, and never
        raises."""
        with contextlib.suppress(BodyRefused):
            for _ in self:
                pass

    def _read(self) -> bytes:
        try:
            piece = self._rfile.read(min(PIECE, self._left))
        except OSError:
            self._broken = True
            raise BodyRefused("request_timeout") from None
        if not piece:
            self._broken = True
            raise BodyRefused("body_short")
        self._left -= len(piece)
        return piece


def streamed_body(headers: Message, rfile: BinaryIO,
                  limit: int) -> StreamedBody:
    """A body of at most limit bytes by its Content-Length, to be read as
    it arrives (see StreamedBody).

    Raises BodyRefused as sized_body does for its length, which is checked
    before anything is read."""
    return StreamedBody(rfile, _length(headers, limit))


def _length(headers: Message, limit: int) -> int:
    """The length a body is sent with, checked before it is read: raises
    BodyRefused "length_required" for none or for a Transfer-Encoding,
    "length_not_a_number", and "too_large" for one over limit."""
    length = headers.get("Content-Length")
    if length is None or "Transfer-Encoding" in headers:
        raise BodyRefused("length_required")
    if not re.fullmatch(r"[0-9]+", length.strip()):
        raise BodyRefused("length_not_a_number")
    size = int(length)
    if size > limit:
        raise BodyRefused("too_large")
    return size


def json_body(headers: Message, rfile: BinaryIO, limit: int) -> Any:
    """Reads a JSON body sent as application/json, by sized_body.

    Returns the parsed value. Raises BodyRefused, for one of JSON_REASONS,
    for another Content-Type, for any refusal of sized_body, and for bytes
    that are not UTF-8 JSON.
    NaN, Infinity and -Infinity are refused, since they are not JSON."""
    kind = headers.get("Content-Type", "")
    if kind.partition(";")[0].strip().lower() != JSON_TYPE:
        raise BodyRefused("unsupported_media_type")
    raw = sized_body(headers, rfile, limit)
    try:
        return json.loads(raw.decode("utf-8"), parse_constant=_no_constant)
    except (UnicodeDecodeError, ValueError):
        raise BodyRefused("not_json") from None


def caller_gone(connection: socket.socket) -> bool:
    """Returns whether the caller has closed its side of connection.

    Asked by poll, which takes a descriptor of any number; select() takes
    none of FD_SETSIZE, 1024, or more. Never waits. What the caller sent
    meanwhile is read and dropped, so that a close behind it is seen. A
    connection that fails reads as gone. Its timeout is left as it was."""
    try:
        watched = select.poll()
        watched.register(connection, select.POLLIN | select.POLLHUP |
                         select.POLLERR)
        if not watched.poll(0):
            return False
        timeout = connection.gettimeout()
        connection.settimeout(0)
        try:
            return connection.recv(65536) == b""
        finally:
            connection.settimeout(timeout)
    except (BlockingIOError, InterruptedError):
        return False
    except (OSError, ValueError):
        return True


def _no_constant(name: str) -> None:
    raise ValueError(f"{name} is not JSON")
