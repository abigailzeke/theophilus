"""The Model Context Protocol's messages, in its revision 2026-07-28 alone,
with nothing of HTTP but the headers that repeat a message's fields.

A request stands by itself: it carries its revision and its client's
capabilities in its _meta, and three headers repeat its revision, its method
and the tool it calls. read parses a body into a Message, and check holds a
message to its headers, its _meta and the revision, in that order. promised
does so before there is a body, for the message that the headers tell of.
Each raises Refusal for the first thing that is wrong, with the status and
the JSON-RPC error that answer it.

A client of an earlier revision opens with initialize, which has none of
this and is refused by whichever check it fails first. So that it can tell
its user why, every refusal it can meet names the revision."""

import base64
import binascii
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

REVISION = "2026-07-28"

# JSON-RPC's error codes, and the protocol's own.
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603
HEADER_MISMATCH = -32020
UNSUPPORTED_VERSION = -32022

DISCOVER = "server/discover"
LIST_TOOLS = "tools/list"
CALL_TOOL = "tools/call"

# How the method of every notification begins, and of no request.
_NOTIFICATION = "notifications/"

# What a client of an earlier revision is told, whatever refuses it.
_ALONE = f"This server speaks revision {REVISION} alone"

VERSION_HEADER = "MCP-Protocol-Version"
METHOD_HEADER = "Mcp-Method"
NAME_HEADER = "Mcp-Name"
HEADERS = (VERSION_HEADER, METHOD_HEADER, NAME_HEADER)

_META = "io.modelcontextprotocol/"
META_VERSION = f"{_META}protocolVersion"
META_CAPABILITIES = f"{_META}clientCapabilities"
META_SERVER = f"{_META}serverInfo"

# How a header holds a value that a header cannot hold as it is.
_BASE64 = ("=?base64?", "?=")


class Refusal(Exception):
    """A request is answered with this status and this JSON-RPC error."""

    def __init__(self, status: int, code: int, message: str,
                 data: Any = None, *,
                 headers: Mapping[str, str] | None = None) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.data = data
        self.headers = dict(headers or {})


@dataclass(frozen=True)
class Message:
    """A request, or a notification, whose id is None."""

    method: str
    id: str | int | None = None
    params: dict[str, Any] = field(default_factory=dict)


def read(body: bytes) -> Message:
    """The message a body holds."""
    try:
        held = json.loads(body.decode("utf-8"), parse_constant=_no_constant)
    except (ValueError, RecursionError):
        raise Refusal(400, PARSE_ERROR, "The body is not JSON.") from None
    if not isinstance(held, dict) or held.get("jsonrpc") != "2.0" or \
            not isinstance(held.get("method"), str) or \
            not isinstance(held.get("params", {}), dict) or \
            ("id" in held and not _is_id(held["id"])):
        raise Refusal(400, INVALID_REQUEST,
                      "The body is not one JSON-RPC 2.0 request or "
                      "notification.")
    if "id" not in held and not held["method"].startswith(_NOTIFICATION):
        # Taken for a notification, it would be answered as accepted and
        # never carried out.
        raise Refusal(400, INVALID_REQUEST,
                      "This is a request without its id, since the method of "
                      f"a notification begins with {_NOTIFICATION}.")
    return Message(held["method"], held.get("id"), held.get("params", {}))


def check(message: Message, headers: Mapping[str, Sequence[str]]) -> None:
    """Hold a message to its headers, its _meta and the revision. headers
    gives every value each of the three was sent with."""
    meta = message.params.get("_meta")
    meta = meta if isinstance(meta, dict) else {}
    version = _header(headers, VERSION_HEADER)
    if version is None or meta.get(META_VERSION, version) != version:
        raise _mismatch(VERSION_HEADER, f"_meta's {META_VERSION}")
    if _header(headers, METHOD_HEADER) != message.method:
        raise _mismatch(METHOD_HEADER, "method")
    if message.method == CALL_TOOL:
        name = _decoded(_header(headers, NAME_HEADER))
        if name is None or name != message.params.get("name"):
            raise _mismatch(NAME_HEADER, "params.name")
    if message.id is not None:
        if not isinstance(meta.get(META_VERSION), str) or \
                not isinstance(meta.get(META_CAPABILITIES), dict):
            raise Refusal(400, INVALID_PARAMS,
                          f"{_ALONE}, in which a request carries "
                          f"{META_VERSION} and {META_CAPABILITIES} in its "
                          f"_meta.")
    if version != REVISION:
        raise Refusal(400, UNSUPPORTED_VERSION,
                      f"{_ALONE}.",
                      {"supported": [REVISION], "requested": version})


def promised(headers: Mapping[str, Sequence[str]]) -> Message:
    """The message that the headers alone tell of, held to them as check has
    it. In all that they do not repeat it is as it should be, so that what
    refuses it would refuse any message sent with these headers."""
    method = _header(headers, METHOD_HEADER) or ""
    message = Message(method, None if method.startswith(_NOTIFICATION) else 0,
                      {"name": _decoded(_header(headers, NAME_HEADER)),
                       "_meta": {META_VERSION: _header(headers,
                                                       VERSION_HEADER),
                                 META_CAPABILITIES: {}}})
    check(message, headers)
    return message


def no_method() -> Refusal:
    return Refusal(404, METHOD_NOT_FOUND,
                   f"{_ALONE}, and has no such method.")


def result(id: str | int, held: Mapping[str, Any],
           server: Mapping[str, str]) -> dict[str, Any]:
    """The answer to a request that was carried out. server is the server's
    name and version."""
    return {"jsonrpc": "2.0", "id": id, "result": {
        **held, "resultType": "complete", "_meta": {META_SERVER: server}}}


def error(refusal: Refusal, id: str | int | None = None) -> dict[str, Any]:
    """The answer to a request that was refused, with its ID where the
    request was read far enough to know it."""
    told: dict[str, Any] = {"code": refusal.code, "message": refusal.message}
    if refusal.data is not None:
        told["data"] = refusal.data
    return {"jsonrpc": "2.0", **({} if id is None else {"id": id}),
            "error": told}


def _mismatch(header: str, field: str) -> Refusal:
    return Refusal(400, HEADER_MISMATCH,
                   f"{_ALONE}, in which the header {header} repeats the "
                   f"body's {field}. It is missing here, or differs.")


def _header(headers: Mapping[str, Sequence[str]], name: str) -> str | None:
    """The one value a header was sent with, or None when there is none.
    Sent twice, it is as if missing, since it has no one value."""
    values = headers.get(name) or ()
    return values[0].strip() if len(values) == 1 else None


def _decoded(value: str | None) -> str | None:
    """A header's value out of its Base64 form, when it is in it, or None
    when there is no value or it cannot be decoded."""
    opening, closing = _BASE64
    if value is None or not (value.startswith(opening) and
                             value.endswith(closing)):
        return value
    try:
        return base64.b64decode(value[len(opening):-len(closing)],
                                validate=True).decode("utf-8")
    except (binascii.Error, ValueError):
        return None


def _is_id(value: Any) -> bool:
    if isinstance(value, str):
        try:
            return value.encode("utf-8") is not None
        except UnicodeEncodeError:
            return False
    return isinstance(value, int) and not isinstance(value, bool)


def _no_constant(name: str) -> None:
    raise ValueError(f"{name} is not JSON")
