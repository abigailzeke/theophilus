"""The Tool server: the MCP server in the Theophilus process that serves
the agent Theophilus's own tools, and Claude Code its permission tool.

It serves a table of tools, each with its handler:

- The search tool, one of the agent's own from the Tool server: the
  read-only memory search Mind Palace defines, run by retrieve through the
  Memory port. Its description and argument schema also come through the
  Memory port, from search_tool, read once when the server is made. Its
  name, SEARCH_TOOL, is the server's own, since the port gives none. Each
  argument is a string or null; another type is a tool error that names
  the argument, so the Model can correct its call.
- The present tool, PRESENT_TOOL, when the server is given the Files port,
  the file board, the turn and whose a call is: the agent's way to show
  the user a file it made, with the reply being written. It takes path
  alone, absolute or relative to the Workspace, resolved through the Files
  port to a regular file inside it. The file's type is decided from its
  bytes by theophilus.file_types, as a file the user sends is. It is
  recorded in the memory as a presented attachment of the turn in flight,
  which the reply carries once recorded, and published to the board, so the
  stream of that reply sends it as it comes. A path presented again in its
  turn is answered as presented, and is the attachment first recorded: it
  is not read, recorded or published again, since the App keeps one card
  for one ID. So a turn publishes MOST_FILES files at most. Refused, each
  with a sentence of its own: a call while no message is being answered; a
  subagent's call, and one whose caller cannot be told, by the call's ID,
  CALL_ID; a path that names no regular file inside the Workspace; a sent
  file, under UPLOADS, as the Files port decides it by the folder on disk;
  a name no file may have; a file over MOST_BYTES, by its size, before it
  is read; an eleventh file in one turn, by MOST_FILES, as a message's
  files are counted; and a file whose bytes file_types refuses. The count,
  the record and the publish are made under one lock, so that two calls
  never make an eleventh file between them, and files are published in the
  order their rows were made. The lock also covers the size check and the
  read and check of the bytes, which costs nothing with one turn at a
  time: only a second call of the same turn waits, for one file's read.
  Every result is a word of PRESENT_RESULTS, with the one fixed sentence
  the Model reads for it.
  Known limits, each needing a program other than the turn's own run:
  a file presented in the turn's window before the Chat turn forgets
  what a failed turn of the same message presented is forgotten with it;
  one presented after the reply is recorded is attached to nothing, and
  forgotten within a day. On a file system that ignores case, two
  spellings of one file's path are two attachments.
- The work queue's tools, QUEUE_TOOLS, when the server is given them:
  theophilus.queue_tools holds what each is and does, and the server knows
  of them their entries, and the word and the text a call comes to. It
  hands each call on with its ID, by which they tell the agent's own from
  a subagent's.
- The permission tool, when the server is given one, under the name the
  composition root gives. It is Claude Code's, not the agent's, and the
  Model is not given it. Claude Code sends it each permission request,
  with the call's tool_name, input and tool_use_id. The call waits on
  what permissions returns for it, which Guardrails decides, and answers
  with one block of text, {"behavior": "allow"} or {"behavior": "deny",
  "message": "<text>"}, and no structuredContent. While it waits it
  watches its connection: when Claude Code closes it, the request is
  withdrawn. A stop withdraws every waiting request, so each is denied.
  Each waiting call holds a thread of its own, and the server makes a
  thread per request, so waiting calls never keep a search from being
  answered.

Protocol: MCP over the Streamable HTTP transport, in the revisions that
open with an initialize handshake, 2025-11-25 and 2025-06-18
(modelcontextprotocol.io/specification/2025-11-25/basic/transports), as
served to Claude Code 2.1.341. It keeps no session: every request is
answered on its own, and every answer is one JSON object. Its one
endpoint is PATH, which takes POST only. A request whose
MCP-Protocol-Version is not in PROTOCOL_VERSIONS is refused with 400, as
that revision says, so a client of a later revision falls back to the
handshake. It answers initialize, ping, tools/list and tools/call; every
other method gets "method not found", and every notification 202.

A call returns the rows as one JSON array, each row an object with its
ID, kind, time if any, and text, so nothing a stored text holds can read
as another row. A search that finds nothing says so in plain words. A
search the memory refuses is a tool error with the memory's reason,
worded for the Model so it can correct it. An unavailable memory is a
tool error that says only that. Neither holds a path, a key or a
traceback.

It has no authentication: the agent's shell can reach it, which is why it
serves only tools that are safe to call unasked: the search reads; the
present tool shows the user, during a turn, a file already in the Workspace,
refusing a link, a folder and anything outside; and the work queue's change
nothing but the queue, during a turn. The present tool and those that change
the queue take only a call whose ID the turn's run gave as the agent's own,
which one from the shell has not. A browser cannot reach it. Before anything
else is done, a request whose Host is missing or not allowed is refused with
421. Allowed are the loopback names (127.0.0.1, localhost and [::1]) with
the server's port, and the given hosts, each a host or a host:port. Then a
request that carries an Origin, which a browser sends and Claude Code does
not, is refused with 403. The Host rule is the API server's, from
http_guard.

A body is JSON, sent as application/json with its length, of at most
BODY_LIMIT bytes. Each request is answered on its own thread, and a
connection carries one request. A request has one deadline for the whole
of it, from when its connection is taken, before its first byte, to the
end of its body: deadline seconds, REQUEST_DEADLINE by default. One that
has not arrived by then is dropped, however it trickles. Each refusal
carries a JSON-RPC error with no ID. Statuses:

  400  not one JSON-RPC message, or a protocol version refused
  403  an Origin
  404  a path other than the endpoint
  405  a method the endpoint does not take
  408  a body that did not arrive in time
  411  a body without a length
  413  a body too large
  415  a body not sent as JSON
  421  a Host refused
  and the standard library's own, such as 501 for an unknown HTTP method

On stop, it withdraws every waiting permission request, then waits at
most stop_wait seconds (STOP_WAIT by default) for the calls being
answered. A call still running then is let go, its connection ended both
ways, and the stop goes on.

Log entries, through the Log port it is given: one tool_server · request
per request answered. It holds the HTTP method, the JSON-RPC method when
the server knows it, the status and the duration. A call adds the tool,
when it is in the table, and its result from RESULTS; a permission
request adds the call's ID, when it is one. A file presented is
recorded, as it is published, by whoever wraps the board the server is
given; the server records nothing of it. The outcome is "ok",
"refused" for a 4xx, or "failed". The level is debug for initialize,
ping, tools/list, a notification and any other protocol answer; info for
a call; warning for a refusal; error for a failure. A refusal the
protocol expects is debug: the GET of the endpoint refused with 405, the
stream the provider's client asks for at the start of every run, which
the server does not offer. A call let go at a stop records call_let_go,
and a request that fails past every catch records request_failed, by the
error's class. No entry holds a query, a row, a name, a tool's input, an
error's message or the client's address. Given no log, it records
nothing."""

import dataclasses
import io
import json
import socket
import socketserver
import sys
import threading
import time
from collections.abc import Callable, Iterable
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import PurePosixPath
from typing import Any, Protocol
from urllib.parse import urlsplit

from theophilus import file_types
from theophilus.file_types import FileRefused, found_in, is_name
from theophilus.http_guard import (
    LOOPBACK,
    PIECE,
    BodyRefused,
    allowed_hosts,
    caller_gone,
    host_allowed,
    json_body,
)
from theophilus.ports.files import UPLOADS, Files, new_id
from theophilus.ports.log import WORD, Entry, Log
from theophilus.ports.memory import (
    Attachment,
    Memory,
    MemoryUnavailable,
    Row,
    Search,
    SearchRefused,
)
from theophilus.ports.secret_store import MemoryKeyUnavailable
from theophilus.queue_tools import (
    FROM_SUBAGENT,
    QUEUE_TOOLS,
    UNKNOWN_CALLER,
    QueueTools,
)
from theophilus.queue_tools import RESULTS as QUEUE_RESULTS

# The search tool's name on the server. The Model sees it in full as
# mcp__theophilus__search_memory.
SEARCH_TOOL = "search_memory"

# The present tool's name on the server, mcp__theophilus__present_file in
# full.
PRESENT_TOOL = "present_file"

# The Tool server's tools that the agent calls with no permission request,
# in this one place: Guardrails allows each, and a message's run allows
# each unasked, each by its full name.
UNASKED = (SEARCH_TOOL, PRESENT_TOOL, *QUEUE_TOOLS)

# The one endpoint.
PATH = "/mcp"

# The protocol revisions the server speaks, latest first: those that open
# with an initialize handshake, and send no batch.
PROTOCOL_VERSIONS = ("2025-11-25", "2025-06-18")

# How the server names itself at initialize: version 1 of Theophilus.
SERVER_INFO = {"name": "theophilus", "version": "1"}

# Largest request body accepted, in bytes (1 MiB).
BODY_LIMIT = 1024 * 1024

# Seconds: how long a request may take to arrive, from when its connection
# is taken to the end of its body, and how long a write of its answer may
# wait; how long a stop waits for the calls being answered; and how often
# the server checks whether to stop. On the loopback address a whole
# request arrives in milliseconds.
REQUEST_DEADLINE = 10
STOP_WAIT = 5
POLL_INTERVAL = 0.1

# JSON-RPC's error codes.
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603

# JSON-RPC code and message for each BodyRefused reason from json_body.
BODY_REFUSED = {
    "unsupported_media_type": (INVALID_REQUEST,
                               "The body is sent as application/json."),
    "length_required": (INVALID_REQUEST, "The body is sent with its length."),
    "length_not_a_number": (INVALID_REQUEST,
                            "The body's length is not a number."),
    "too_large": (INVALID_REQUEST,
                  f"A body holds at most {BODY_LIMIT:,} bytes."),
    "request_timeout": (INVALID_REQUEST, "The body did not arrive in time."),
    "body_short": (INVALID_REQUEST, "The body is shorter than its length."),
    "not_json": (PARSE_ERROR, "Parse error: the body is not JSON."),
}

# The arguments the search tool takes: a search's keys, and before.
ARGUMENTS = tuple(field.name for field in dataclasses.fields(Search))

# What a call says when the search finds nothing, when the memory refuses
# it, when the memory is unavailable, and when an argument is not a string.
EMPTY = "No rows: nothing in the memory is listed under that key."
REFUSED = "The memory refused this search: {reason}"
UNAVAILABLE = "The memory is unavailable, and nothing was searched."
NOT_TEXT = ("The search was not run: {name} is a string, and this call gave "
            "it {kind}.")

# What JSON calls each type of value, for NOT_TEXT.
JSON_KINDS = ((bool, "true or false"), (int, "a number"),
              (float, "a number"), (list, "an array"), (dict, "an object"))

# Why the permission tool withdraws a request it waits on.
CONNECTION_CLOSED = "connection_closed"
STOPPING = "stopping"

# The JSON Schema of the permission tool's arguments, as Claude Code sends
# them.
PERMISSION_SCHEMA = {
    "type": "object",
    "properties": {"tool_name": {"type": "string"},
                   "input": {"type": "object"},
                   "tool_use_id": {"type": "string"}},
    "required": ["tool_name", "input"],
}
PERMISSION_DESCRIPTION = ("Answers Claude Code's permission requests for "
                          "Theophilus.")

# The member of a call's _meta in which Claude Code gives the call's ID, the
# same as in its stream. Verified with Claude Code 2.1.357, for a call of the
# agent's and for a subagent's.
CALL_ID = "claudecode/toolUseId"

# HTTP and JSON-RPC methods named in the log; any other is logged as "-".
HTTP_METHODS = frozenset({"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE",
                          "OPTIONS"})
LOGGED = frozenset({"initialize", "ping", "tools/list", "tools/call",
                    "notifications/initialized", "notifications/cancelled",
                    "server/discover"})

# The present tool's description and the JSON Schema of its arguments.
PRESENT_DESCRIPTION = (
    "Shows the user a file you made, alongside the reply you are writing; "
    "it appears in the conversation, where the user can open it. path: the "
    "file's path, absolute or relative to the Workspace. Accepted: JPEG, PNG "
    "or WebP pictures (at most "
    f"{file_types.PICTURE_BYTES // file_types.MIB} MiB and "
    f"{file_types.PICTURE_SIDE:,} pixels a side), PDFs, and UTF-8 text such "
    f"as Markdown or CSV, up to {file_types.MOST_BYTES // file_types.MIB} "
    f"MiB, inside the Workspace and not under {UPLOADS}/. A reply carries at "
    f"most {file_types.MOST_FILES} files.")
PRESENT_SCHEMA = {
    "type": "object",
    "properties": {"path": {
        "type": "string",
        "description": "The file's path, absolute or relative to the "
                       "Workspace."}},
    "required": ["path"],
    "additionalProperties": False,
}

# What a call of the present tool comes to, each a word its log entry
# keeps: the file presented, or why it was not. Those of the file's own
# kinds are file_types'.
PRESENTED = "presented"
BAD_ARGUMENTS = "bad_arguments"
NO_TURN = "no_turn"
NOT_FOUND = "not_found"
SENT = "uploads"
TOO_MANY = "too_many"
MEMORY_UNAVAILABLE = "memory_unavailable"

# Each word, with the one sentence the Model reads for it.
PRESENT_RESULTS = {
    PRESENTED: "The file is presented: the user sees it with your reply, "
               "and can open it.",
    BAD_ARGUMENTS: f"Nothing was presented: {PRESENT_TOOL} takes one "
                   "argument, path, a string: the file's path, absolute or "
                   "relative to the Workspace.",
    NO_TURN: "Nothing was presented: no message is being answered. A file "
             "can be presented only while you reply to one.",
    FROM_SUBAGENT: "Nothing was presented: only the agent presents a file to "
                   "the user, and a subagent made this call. Give the file's "
                   "path to the agent in your answer.",
    UNKNOWN_CALLER: "Nothing was presented: only the agent presents a file "
                    "to the user, and who made this call could not be told. "
                    "Give the file's path in your answer: to the agent if "
                    "you are a subagent, or else to the user.",
    NOT_FOUND: "Nothing was presented: the path is not a regular file "
               "inside the Workspace. Symbolic links, folders and files "
               "outside the Workspace cannot be presented.",
    SENT: f"Nothing was presented: files under {UPLOADS}/ were sent by the "
          "user and cannot be presented back.",
    file_types.BAD_NAME: "Nothing was presented: the file's name is over "
                         f"{file_types.NAME_LENGTH} characters or contains a "
                         "control character or a backslash.",
    file_types.TOO_LARGE: "Nothing was presented: the file is over "
                          f"{file_types.MOST_BYTES // file_types.MIB} MiB, "
                          "or a picture over "
                          f"{file_types.PICTURE_BYTES // file_types.MIB} "
                          "MiB.",
    TOO_MANY: "Nothing was presented: this reply already carries "
              f"{file_types.MOST_FILES} files, the most a reply can carry.",
    file_types.UNSUPPORTED_TYPE: "Nothing was presented: only JPEG, PNG and "
                                 "WebP pictures, PDFs, and UTF-8 text "
                                 "without NUL bytes can be presented.",
    file_types.UNREADABLE: "Nothing was presented: the picture could not be "
                           "decoded; it may be truncated or corrupt.",
    file_types.TOO_MANY_PIXELS: "Nothing was presented: the picture has a "
                                "side over "
                                f"{file_types.PICTURE_SIDE:,} pixels.",
    MEMORY_UNAVAILABLE: "Nothing was presented: the memory is unavailable.",
}

# What a call may come to, as its log entry says.
RESULTS = frozenset({"rows", "empty", "refused", "allow", "deny", "failed",
                     *PRESENT_RESULTS, *QUEUE_RESULTS})

# Returned by _message once it has refused the request.
_REFUSED = object()


class Asked(Protocol):
    """A permission request, as the permission tool waits on it."""

    def wait(self, seconds: float) -> dict[str, str] | None:
        """Wait at most seconds. Returns the answer, {"behavior": "allow"}
        or {"behavior": "deny", "message": "<text>"}, or None while the
        request still waits."""
        ...

    def withdraw(self, reason: str) -> None:
        """Withdraw the request if it still waits, so that it is denied: its
        connection closed, or the server is stopping."""
        ...


class Board(Protocol):
    """The file board, as the present tool publishes to it."""

    def publish(self, turn: str, attachment: Attachment) -> None:
        """Publish a file presented in turn."""
        ...


class ToolServer:
    """The MCP server of the search tool, over memory, of the permission
    tool when given one, of the present tool when given what it needs, and
    of the work queue's tools when given them.

    Bound to address and port on construction; start serves it on its own
    thread, and stop ends it.

    permission_tool: the permission tool's name. permissions: decides each
        request it is sent; given its tool_name, input and tool_use_id as
        received, returns what the call waits on. Both or neither.
    files: the Files port, over the Workspace. board: the file board each
        file presented is published to. turn: returns the conversation ID
        of the user's message being answered, or None while none is.
        agents_own: returns whether the call of an ID is the agent's own:
        False for a subagent's, and None where it cannot be told, as for no
        ID. The present tool is served with all four, and with none of them
        not.
    queue: the work queue's tools; with None, they are not served.
    clock: the time, an aware datetime, at which a file is presented.
    port: 0 lets the system pick one.
    hosts: names a request's Host may carry besides the loopback names,
        each a host or a host:port, compared case-insensitively.
    deadline: seconds a request may take to arrive, from when its
        connection is taken to the end of its body, and that a write of its
        answer may wait.
    stop_wait: seconds a stop waits for the calls being answered.
    log: the Log port for its entries; with None, they are not recorded.
    begin: if given, called on each request's thread as it arrives; what
        it returns is called once the request has ended. The composition
        root uses it to tie the request's log entries, and its memory
        calls, to the message being answered when it arrived, however long
        it takes."""

    def __init__(self, memory: Memory, *, permission_tool: str | None = None,
                 permissions: Callable[[Any, Any, Any], Asked] | None = None,
                 port: int = 0, address: str = LOOPBACK,
                 hosts: Iterable[str] = (),
                 deadline: float = REQUEST_DEADLINE,
                 stop_wait: float = STOP_WAIT,
                 log: Log | None = None,
                 begin: Callable[[], Callable[[], None]] | None = None,
                 files: Files | None = None,
                 board: Board | None = None,
                 turn: Callable[[], str | None] | None = None,
                 agents_own: Callable[[str | None], bool | None] |
                 None = None,
                 queue: QueueTools | None = None,
                 clock: Callable[[], datetime] =
                 lambda: datetime.now().astimezone()) -> None:
        if (permission_tool is None) != (permissions is None):
            raise ValueError("the permission tool is served with what "
                             "decides its requests, or not at all")
        if len({files is None, board is None, turn is None,
                agents_own is None}) > 1:
            raise ValueError("the present tool is served with the files, "
                             "the board, the turn and whose a call is, or "
                             "not at all")
        if permission_tool is not None and (
                not isinstance(permission_tool, str) or
                not permission_tool or permission_tool == SEARCH_TOOL):
            raise ValueError("the permission tool needs a name of its own")
        given = memory.search_tool()
        self.memory = memory
        self.permissions = permissions
        self.tool = {"name": SEARCH_TOOL, "description": given.description,
                     "inputSchema": given.schema}
        # The table of tools: each tool's tool-list entry and its handler, in
        # list order.
        self.table: dict[str, tuple[dict[str, Any], str]] = {
            SEARCH_TOOL: (self.tool, "_search")}
        if files is not None:
            self.table[PRESENT_TOOL] = (
                {"name": PRESENT_TOOL, "description": PRESENT_DESCRIPTION,
                 "inputSchema": PRESENT_SCHEMA}, "_present")
        if queue is not None:
            self.table.update({entry["name"]: (entry, "_queue")
                               for entry in queue.entries})
        if permission_tool is not None:
            self.table[permission_tool] = (
                {"name": permission_tool,
                 "description": PERMISSION_DESCRIPTION,
                 "inputSchema": PERMISSION_SCHEMA}, "_permission")
        self.files = files
        self.board = board
        self.turn = turn
        self.agents_own = agents_own
        self.queue = queue
        self.clock = clock
        # Held round a turn's count, its record and its publish, and the
        # read and check of the bytes between them.
        self.presenting = threading.Lock()
        self.deadline = deadline
        self.stop_wait = stop_wait
        self.log = log
        self.begin = begin
        self._server = _Server(address, port, self)
        self.hosts = allowed_hosts(self.address[1], hosts)
        self._thread: threading.Thread | None = None
        self._state = threading.Lock()
        self._stopped = False
        # The permission requests the calls in flight wait on, and whether
        # the server is withdrawing them to stop.
        self._asked: set[Asked] = set()
        self._withdrawing = False

    @property
    def address(self) -> tuple[str, int]:
        """The address and the port the server listens on."""
        host, port = self._server.server_address[:2]
        return host, port

    @property
    def url(self) -> str:
        """The endpoint's URL, which the provider's adapter is given."""
        host, port = self.address
        if ":" in host:
            host = f"[{host}]"
        return f"http://{host}:{port}{PATH}"

    def start(self) -> None:
        """Serve requests on a thread of its own."""
        with self._state:
            if self._stopped or self._thread is not None:
                raise RuntimeError("the Tool server is served once, and "
                                   "not after it has stopped")
            self._thread = threading.Thread(
                target=self._server.serve_forever, args=(POLL_INTERVAL,),
                name="tool-server", daemon=True)
            self._thread.start()

    def held(self, asked: Asked) -> None:
        """Keep a permission request a call waits on, so a stop withdraws
        it. One kept after the stop has begun is withdrawn at once."""
        with self._state:
            self._asked.add(asked)
            withdrawing = self._withdrawing
        if withdrawing:
            asked.withdraw(STOPPING)

    def let_go_of(self, asked: Asked) -> None:
        with self._state:
            self._asked.discard(asked)

    def stop(self) -> None:
        """Stop serving; stopping twice does nothing more.

        Takes no more requests and closes the listening socket. Withdraws
        every waiting permission request, so each is denied. A request
        still being read is dropped at once; one being answered runs to its
        end, waited for at most stop_wait seconds. A call still running
        then is let go: its connection is ended both ways, so its caller
        sees it end, and the log says so. Its thread, which cannot be
        stopped from outside, ends when the call does, and never keeps the
        process from ending. Otherwise no thread and no socket is left."""
        with self._state:
            if self._stopped:
                return
            self._stopped = True
            thread = self._thread
        if thread is not None:
            self._server.shutdown()
            thread.join()
        self._server.server_close()
        with self._state:
            self._withdrawing = True
            asked = list(self._asked)
        for each in asked:
            each.withdraw(STOPPING)
        self._server.let_go(socket.SHUT_RD)
        if not self._server.wait(self.stop_wait):
            # The reading side is shut already, so shutting the writing side
            # ends the connection both ways. (On macOS, a second shutdown
            # with SHUT_RDWR is refused after SHUT_RD.)
            self._server.let_go(socket.SHUT_WR)
            self.record("call_let_go", "warning", {})

    def record(self, name: str, level: str, fields: dict[str, Any], *,
               duration_ms: int | None = None,
               outcome: str | None = None) -> None:
        """Record one of the server's entries. Never raises: logging must
        not fail the request it reports."""
        if self.log is None:
            return
        try:
            self.log.record(Entry(
                time=datetime.now().astimezone(), component="tool_server",
                name=name, level=level,  # type: ignore[arg-type]
                duration_ms=duration_ms, outcome=outcome,
                fields={key: value for key, value in fields.items()
                        if value is not None}))
        except Exception:
            pass


def rendered(rows: tuple[Row, ...]) -> str:
    """Return the rows a search found as the Model reads them, or EMPTY.

    One JSON array, in their order, each row an object with its id, kind,
    time if any (to the minute, with its UTC offset), and text."""
    if not rows:
        return EMPTY
    shown = []
    for row in rows:
        one: dict[str, str] = {"id": row.id, "kind": row.kind}
        if row.time is not None:
            one["time"] = row.time.isoformat(timespec="minutes")
        one["text"] = row.text
        shown.append(one)
    return json.dumps(shown, ensure_ascii=False)


class _Server(ThreadingHTTPServer):
    # Each request's thread is kept with its connection, and stop waits
    # for it a while (wait). A thread that outlives the wait never keeps
    # the process from ending.
    daemon_threads = True
    # The connections that wait to be taken: the standard library's 5 are
    # fewer than come at once, and Linux resets the rest.
    request_queue_size = 128

    def __init__(self, address: str, port: int, tools: ToolServer) -> None:
        self.tools = tools
        self._connections: dict[socket.socket, threading.Thread] = {}
        self._guard = threading.Lock()
        if ":" in address:
            self.address_family = socket.AF_INET6
        super().__init__((address, port), _Handler)

    def server_bind(self) -> None:
        # Skip HTTPServer's lookup of the host's name, which can block on
        # the network.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def process_request(self, request: Any, client_address: Any) -> None:
        # Replaces ThreadingMixIn's, so each thread is kept with its
        # connection.
        thread = threading.Thread(target=self._serve,
                                  args=(request, client_address),
                                  name="tool-server-request", daemon=True)
        with self._guard:
            self._connections[request] = thread
        thread.start()

    def _serve(self, request: Any, client_address: Any) -> None:
        """Handle a request on its own thread, calling the Tool server's
        begin first and its result last."""
        end = None
        if self.tools.begin is not None:
            try:
                end = self.tools.begin()
            except Exception:
                end = None
        try:
            self.process_request_thread(request, client_address)
        finally:
            if end is not None:
                try:
                    end()
                except Exception:
                    pass

    def shutdown_request(self, request: Any) -> None:
        with self._guard:
            self._connections.pop(request, None)
        super().shutdown_request(request)

    def let_go(self, how: int) -> None:
        """Shut down every connection in flight. SHUT_RD drops a request
        still being read at once and leaves its answer writable; SHUT_WR,
        after it, ends the connection for its caller too."""
        with self._guard:
            connections = list(self._connections)
        for connection in connections:
            try:
                connection.shutdown(how)
            except OSError:
                pass

    def wait(self, limit: float) -> bool:
        """Wait at most limit seconds for every connection's thread. Returns
        whether all have ended."""
        ends = time.monotonic() + limit
        with self._guard:
            threads = list(self._connections.values())
        for thread in threads:
            thread.join(max(0.0, ends - time.monotonic()))
        return not any(thread.is_alive() for thread in threads)

    def handle_error(self, request: Any, client_address: Any) -> None:
        # Replaces the standard library's handler, which prints the
        # client's address and a full traceback. Logs only the error's class.
        self.tools.record("request_failed", "error",
                          {"error": type(sys.exc_info()[1]).__name__})


class _Handler(BaseHTTPRequestHandler):
    server_version = "Theophilus"
    sys_version = ""
    protocol_version = "HTTP/1.0"
    # What a request is taken for until its first line has been read, so that
    # one that cannot be read is answered with a status line too.
    default_request_version = "HTTP/1.0"
    server: _Server

    def setup(self) -> None:
        deadline = self.server.tools.deadline
        self.timeout = deadline
        self.began = time.monotonic()
        self.rpc_method: str | None = None
        self.outcome: str | None = None
        self.tool_name: str | None = None
        # The ID the call came with, and the one its log entry keeps, a
        # permission request's.
        self.made: str | None = None
        self.call_id: str | None = None
        self.failure: str | None = None
        super().setup()
        # Every read of the request (line, headers and body) shares one
        # deadline.
        self.rfile.close()
        self.rfile = io.BufferedReader(_Deadlined(
            self.connection, time.monotonic() + deadline))

    def send_error(self, code: int, message: str | None = None,
                   explain: str | None = None) -> None:
        """Send the standard library's own refusals, such as 501 for an
        unknown HTTP method or 400 for an unreadable request line, as a
        JSON-RPC error with no ID, like every other refusal, holding nothing
        the caller sent."""
        self.close_connection = True
        reason = self.responses.get(code, ("Error",))[0]
        self._refuse(int(code), f"{reason}.")

    def parse_request(self) -> bool:
        """Parse the request line and headers, then refuse the request,
        before anything else is done, if its Host is not allowed or it
        carries an Origin."""
        if not super().parse_request():
            return False
        if not host_allowed(self.headers, self.server.tools.hosts):
            self._refuse(421, "This server does not answer to that host "
                              "name.")
            return False
        if self.headers.get("Origin") is not None:
            self._refuse(403, "A request that carries an Origin is "
                              "refused.")
            return False
        return True

    def do_POST(self) -> None:
        if urlsplit(self.path).path != PATH:
            return self._refuse(404, f"The endpoint is {PATH}.")
        message = self._message()
        if message is _REFUSED:
            return
        if isinstance(message, dict) and \
                isinstance(message.get("method"), str):
            self.rpc_method = message["method"]
        version = self.headers.get("MCP-Protocol-Version")
        if version is not None and version.strip() not in PROTOCOL_VERSIONS:
            # Keep this refusal as it is: 400, with INVALID_REQUEST and no
            # ID. Claude Code first asks in the stateless revision
            # 2026-07-28, which this server does not speak, and falls back to
            # the initialize handshake only because this answer is not one
            # of that revision's own errors (its Streamable HTTP page,
            # "Backward Compatibility"). A 400 with -32022, its
            # UnsupportedProtocolVersionError, or a 404 with -32601 would end
            # the fallback, and the agent would have no Tool server.
            return self._refuse(400, f"Unsupported protocol version: this "
                                     f"server speaks "
                                     f"{' and '.join(PROTOCOL_VERSIONS)}.")
        if not isinstance(message, dict) or \
                message.get("jsonrpc") != "2.0":
            return self._refuse(400, "The body is one JSON-RPC 2.0 message.")
        if "method" not in message:
            return self._refuse(400, "This server sends no request, so it "
                                     "takes no response.")
        method = message["method"]
        if not isinstance(method, str):
            return self._refuse(400, "A method is a string.")
        if "id" not in message:
            # A notification: taken, and answered by nothing.
            return self._send(202, None)
        ident = message["id"]
        if isinstance(ident, bool) or not isinstance(ident, (str, int)):
            return self._refuse(400, "An ID is a string or an integer.")
        params = message.get("params", {})
        if not isinstance(params, dict):
            return self._answer(ident, error=(INVALID_PARAMS,
                                              "params is an object."))
        try:
            result, error = self._dispatch(method, params)
        except Exception as failure:
            self.outcome = "failed"
            self.failure = type(failure).__name__
            result, error = None, (INTERNAL_ERROR, "Internal error.")
        self._answer(ident, result, error)

    def do_GET(self) -> None:
        self._not_post()

    def do_HEAD(self) -> None:
        self._not_post()

    def do_PUT(self) -> None:
        self._not_post()

    def do_PATCH(self) -> None:
        self._not_post()

    def do_DELETE(self) -> None:
        self._not_post()

    def do_OPTIONS(self) -> None:
        self._not_post()

    def _not_post(self) -> None:
        if urlsplit(self.path).path != PATH:
            return self._refuse(404, f"The endpoint is {PATH}.")
        self._refuse(405, "The endpoint takes POST alone, and offers no "
                          "stream.", {"Allow": "POST"})

    def _dispatch(self, method: str, params: dict) -> tuple[Any, Any]:
        """Return a request's result, or its error as a code and a message."""
        tools = self.server.tools
        if method == "initialize":
            asked = params.get("protocolVersion")
            if not isinstance(asked, str):
                return None, (INVALID_PARAMS, "protocolVersion is a string.")
            return {"protocolVersion": asked if asked in PROTOCOL_VERSIONS
                    else PROTOCOL_VERSIONS[0],
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": SERVER_INFO}, None
        if method == "ping":
            return {}, None
        if method == "tools/list":
            if params.get("cursor") is not None:
                return None, (INVALID_PARAMS, "The tool list has one page, "
                                              "and no cursor.")
            return {"tools": [entry for entry, _ in tools.table.values()]}, \
                None
        if method == "tools/call":
            return self._call(params)
        return None, (METHOD_NOT_FOUND, "Method not found.")

    def _call(self, params: dict) -> tuple[Any, Any]:
        """Call a tool of the table, by its handler."""
        tools = self.server.tools
        name = params.get("name")
        if not isinstance(name, str) or name not in tools.table:
            names = list(tools.table)
            served = names[0] if len(names) == 1 else \
                f"{', '.join(names[:-1])} and {names[-1]}"
            alone = " alone" if len(names) == 1 else ""
            return None, (INVALID_PARAMS, f"Unknown tool: this server "
                                          f"serves {served}{alone}.")
        self.tool_name = name
        meta = params.get("_meta")
        made = meta.get(CALL_ID) if isinstance(meta, dict) else None
        self.made = made if isinstance(made, str) else None
        arguments = params.get("arguments")
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            return None, (INVALID_PARAMS, "arguments is an object.")
        return getattr(self, tools.table[name][1])(arguments)

    def _search(self, arguments: dict) -> tuple[Any, Any]:
        """Call the search tool. Returns the rows, or a tool error the Model
        can read."""
        memory = self.server.tools.memory
        if not set(arguments) <= set(ARGUMENTS):
            self.outcome = "refused"
            return _text(f"{SEARCH_TOOL} takes {', '.join(ARGUMENTS[:-1])} "
                         f"and {ARGUMENTS[-1]}, and no other argument.",
                         error=True), None
        for name in ARGUMENTS:
            value = arguments.get(name)
            if value is not None and not isinstance(value, str):
                self.outcome = "refused"
                kind = next(said for type_, said in JSON_KINDS
                            if isinstance(value, type_))
                return _text(NOT_TEXT.format(name=name, kind=kind),
                             error=True), None
        try:
            rows = memory.retrieve(Search(**arguments))
        except SearchRefused as refused:
            self.outcome = "refused"
            return _text(REFUSED.format(reason=refused), error=True), None
        except (MemoryUnavailable, MemoryKeyUnavailable):
            self.outcome = MEMORY_UNAVAILABLE
            return _text(UNAVAILABLE, error=True), None
        self.outcome = "rows" if rows else "empty"
        return _text(rendered(rows)), None

    def _present(self, arguments: dict) -> tuple[Any, Any]:
        """Call the present tool. Returns its sentence, a tool error for
        each refusal."""
        self.outcome = self._presented(arguments)
        return _text(PRESENT_RESULTS[self.outcome],
                     error=self.outcome != PRESENTED), None

    def _presented(self, arguments: dict) -> str:
        """Present the file arguments name, in the order of the refusals,
        and return the word for what came of it."""
        tools = self.server.tools
        path = arguments.get("path")
        if set(arguments) != {"path"} or not isinstance(path, str) or \
                not path:
            return BAD_ARGUMENTS
        turn = tools.turn()
        if turn is None:
            return NO_TURN
        own = tools.agents_own(self.made)
        if own is not True:
            return UNKNOWN_CALLER if own is None else FROM_SUBAGENT
        found = tools.files.resolve(path)
        if found is None:
            return NOT_FOUND
        if tools.files.sent(found):
            return SENT
        name = PurePosixPath(found).name
        if not is_name(name):
            return file_types.BAD_NAME
        opened = tools.files.open(found)
        if opened is None:
            return NOT_FOUND
        try:
            with opened.stream, tools.presenting:
                if opened.bytes > file_types.MOST_BYTES:
                    return file_types.TOO_LARGE
                held = tools.memory.turn_attachments(turn)
                if any(each.path == found for each in held):
                    return PRESENTED
                if len(held) >= file_types.MOST_FILES:
                    return TOO_MANY
                try:
                    kind = found_in(name, opened.stream, opened.bytes,
                                    PIECE)
                except FileRefused as refused:
                    return refused.kind
                attachment = tools.memory.record_attachment(Attachment(
                    new_id(), "presented", found, name, kind.media_type,
                    kind.bytes, tools.clock(), turn=turn, width=kind.width,
                    height=kind.height))
                tools.board.publish(turn, attachment)
        except (MemoryUnavailable, MemoryKeyUnavailable):
            return MEMORY_UNAVAILABLE
        return PRESENTED

    def _queue(self, arguments: dict) -> tuple[Any, Any]:
        """Call the work queue's tool of the call's name. Returns what it
        says, a tool error for each refusal."""
        said = self.server.tools.queue.call(self.tool_name, arguments,
                                            self.made)
        self.outcome = said.word
        return _text(said.text, error=said.refused), None

    def _permission(self, arguments: dict) -> tuple[Any, Any]:
        """Call the permission tool: wait on the request's answer, watching
        the connection, and return it as one block of text."""
        tools = self.server.tools
        given = arguments.get("tool_use_id")
        if isinstance(given, str) and WORD.fullmatch(given):
            self.call_id = given
        asked = tools.permissions(arguments.get("tool_name"),
                                  arguments.get("input"),
                                  arguments.get("tool_use_id"))
        tools.held(asked)
        try:
            while (answer := asked.wait(POLL_INTERVAL)) is None:
                if caller_gone(self.connection):
                    asked.withdraw(CONNECTION_CLOSED)
        finally:
            tools.let_go_of(asked)
        self.outcome = "allow" if answer.get("behavior") == "allow" \
            else "deny"
        return _text(json.dumps(answer)), None

    def _message(self) -> Any:
        """Read the body as JSON. Returns _REFUSED once a refusal has been
        sent."""
        try:
            return json_body(self.headers, self.rfile, BODY_LIMIT)
        except BodyRefused as refused:
            code, told = BODY_REFUSED[refused.reason]
            return self._refuse(refused.status, told, code=code,
                                result=_REFUSED)

    def _answer(self, ident: str | int, result: Any = None,
                error: tuple[int, str] | None = None) -> None:
        if error is not None:
            self._send(200, {"jsonrpc": "2.0", "id": ident,
                             "error": {"code": error[0],
                                       "message": error[1]}})
        else:
            self._send(200, {"jsonrpc": "2.0", "id": ident,
                             "result": result})

    def _refuse(self, status: int, message: str,
                headers: dict[str, str] | None = None, *,
                code: int = INVALID_REQUEST, result: Any = None) -> Any:
        """Send a refusal, a JSON-RPC error with no ID, and return result."""
        self._send(status, {"jsonrpc": "2.0",
                            "error": {"code": code, "message": message}},
                   headers)
        return result

    def _send(self, status: int, body: dict | None,
              headers: dict[str, str] | None = None) -> None:
        data = b"" if body is None else json.dumps(body).encode("utf-8")
        try:
            # The answer is no longer under the request's deadline: a write
            # may wait as long as the whole request might.
            self.connection.settimeout(self.server.tools.deadline)
            self.send_response(status)
            if body is not None:
                self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Connection", "close")
            for name, value in (headers or {}).items():
                self.send_header(name, value)
            self.end_headers()
            if data and self.command != "HEAD":
                self.wfile.write(data)
        except OSError:
            # The caller has gone.
            pass

    def log_request(self, code: Any = "-", size: Any = "-") -> None:
        """Write one log entry per request, as its answer is sent: the HTTP
        method, the JSON-RPC method when the server knows it, the status,
        and, for a call, the tool, its result and the call's ID."""
        method = getattr(self, "command", None)
        method = method if method in HTTP_METHODS else "-"
        rpc = self.rpc_method if self.rpc_method in LOGGED else "-"
        status = int(code)
        result = self.outcome if self.outcome in RESULTS else None
        if result == "failed" or status >= 500:
            level = "error"
        elif rpc == "tools/call" and status < 400:
            level = "info"
        elif status >= 400 and rpc != "server/discover" and \
                not self._stream_refused(method, status):
            level = "warning"
        else:
            level = "debug"
        self.server.tools.record(
            "request", level,
            {"method": method, "rpc": rpc, "status": status,
             "tool": self.tool_name, "result": result, "call": self.call_id,
             "error": self.failure},
            duration_ms=max(0, round((time.monotonic() - self.began) *
                                     1000)),
            outcome="failed" if level == "error" else
            "refused" if status >= 400 else "ok")

    def _stream_refused(self, method: str, status: int) -> bool:
        """Whether the request is a GET of the endpoint refused with 405.

        That is the stream a Streamable HTTP client may ask for, which a
        server that offers none refuses this way, as the transport says;
        the provider's client asks for it at the start of every run. The
        protocol expects the refusal, and nothing is wrong."""
        return method == "GET" and status == 405 and \
            urlsplit(getattr(self, "path", "") or "").path == PATH

    def log_message(self, format: str, *args: Any) -> None:
        # Silenced: the standard library's lines would write what the
        # caller sent to standard error.
        pass


class _Deadlined(io.RawIOBase):
    """The reading side of a connection, under one deadline on the
    monotonic clock, for everything it reads.

    Each read waits at most until then, and one made after it raises
    TimeoutError, as a socket's timeout does. So a request that trickles
    is dropped at its deadline, however often a byte comes."""

    def __init__(self, connection: socket.socket, deadline: float) -> None:
        self._connection = connection
        self._deadline = deadline

    def readable(self) -> bool:
        return True

    def readinto(self, buffer: Any) -> int:
        left = self._deadline - time.monotonic()
        if left <= 0:
            raise TimeoutError("the request's deadline has passed")
        self._connection.settimeout(left)
        return self._connection.recv_into(buffer)


def _text(text: str, error: bool = False) -> dict[str, Any]:
    """A tool's result: one block of text, an error or not."""
    return {"content": [{"type": "text", "text": text}], "isError": error}
