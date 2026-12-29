"""The API server: the HTTP server the App talks to, an inbound adapter.

Each request becomes a call of a use case or of a collaborator the
composition root passes in, and each answer is JSON or a stream of
server-sent events. The server reads and changes state only through
those collaborators. It is the standard library's threading HTTP
server, one thread per request. It listens on the loopback address by
default because it has no authentication of its own. HANDLERS maps
each route and method to its handler, and each handler's docstring
gives its request and response.

  GET    /api/names                         the confirmed names
  PUT    /api/names                         confirms the two names
  GET    /api/messages                      the open session's messages
  POST   /api/messages                      sends a message, streams a reply
  POST   /api/messages/<id>/stop            stops the reply to one
  GET    /api/usage                         the account's usage, if reported
  GET    /api/first-words                   streams the agent's first words
  POST   /api/new-session                   wraps up the open session
  GET    /api/permissions                   the waiting permission requests
  POST   /api/permissions/<id>              answers one
  GET    /api/grants                        the saved grants
  DELETE /api/grants/<id>                   removes one
  PUT    /api/every-shell-command           allows every shell command, or not
  PUT    /api/paced-bubbles                 pauses between messages, or not
  GET    /api/models                        each role's models
  PUT    /api/models                        chooses a role's model
  GET    /api/mcp-servers                   the latest run's MCP servers
  GET    /api/subagents                     the latest run's subagents
  GET    /api/connections                   the user's own MCP servers
  POST   /api/connections                   adds one
  DELETE /api/connections/<name>            removes one
  POST   /api/found-connections             copies one that is offered
  PUT    /api/account-connectors            turns the connectors on or off
  GET    /api/unsaved-sessions              sessions whose memory update failed
  POST   /api/unsaved-sessions/<id>/retry   retries one
  GET    /api/memory                        how the memory's update stands
  GET    /api/log                           the log, a page at a time
  GET    /api/log/messages/<id>             one message's entries
  GET    /api/agent-photo                   the agent's photo
  PUT    /api/agent-photo                   sets it
  DELETE /api/agent-photo                   removes it
  POST   /api/files                         receives a file for a message
  GET    /api/files/<id>                    a message's file
  GET    /api/outputs                       the files under outputs/
  GET    /api/outputs/<path>                one of them
  DELETE /api/outputs/<path>                deletes one
  GET    /api/dashboard                     the dashboard's panels
  PUT    /api/dashboard                     puts them in an order
  PUT    /api/dashboard/<id>                shows, hides or resizes one
  GET    /api/notices                       the stream of notices
  GET    /…                                 the App's own files"""

import contextlib
import itertools
import json
import os
import re
import socket
import socketserver
import stat
import sys
import threading
import time
from collections.abc import Callable, Iterable, Iterator
from datetime import datetime, timezone
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, NamedTuple
from urllib.parse import parse_qsl, quote, unquote, urlsplit

from theophilus import file_types
from theophilus.agent_photo import LIMIT as PHOTO_LIMIT
from theophilus.agent_photo import JPEG, PNG, WEBP, PhotoRefused
from theophilus.connections import ConnectionRefused, Connections
from theophilus.conversation import (
    CURSOR_SKIP,
    READ_LIMIT,
    UnknownCursor,
    earlier_page,
    ended_shown,
    file_shown,
    files_shown,
    first_page,
    memory_update,
    reply_to,
    unsaved,
    updates_by_messages,
)
from theophilus.dashboard import ChoiceRefused, Dashboard
from theophilus.file_board import FileBoard
from theophilus.file_types import Checking, FileRefused, is_name
from theophilus.first_words_runner import FirstWordsRunner, Writing
from theophilus.guardrails import (
    AlreadyAnswered,
    Guardrails,
    NotOffered,
    Settled,
    UnknownGrant,
    UnknownRequest,
    Waiting,
    Withdrawn,
)
from theophilus.http_guard import (
    CONNECTIONS_WAITING,
    LOOPBACK,
    PIECE,
    SIZED_REASONS,
    UNREAD_VERSION,
    BodyRefused,
    StreamedBody,
    allowed_hosts,
    caller_gone,
    host_allowed,
    json_body,
    sized_body,
    streamed_body,
)
from theophilus.notices import NoticeBoard
from theophilus.outputs import Outputs, UnknownPage
from theophilus.panel_definitions import SIZES
from theophilus.ports.log import (
    COMPONENTS,
    LEVELS,
    PATH_LENGTH,
    Entry,
    Kept,
    Log,
    LogUnavailable,
    bounded,
    trace_of,
)
from theophilus.ports.conversation import (
    ConversationUnavailable,
    SessionUpdate,
)
from theophilus.ports.files import (
    GONE,
    NOT_A_FILE,
    NOT_READ,
    OUTPUTS,
    REMOVED,
    Files,
    Opened,
    is_id,
    is_output,
    new_id,
)
from theophilus.ports.memory import (
    Attachment,
    AttachmentRefused,
    ConversationIdTaken,
    FailedConsolidation,
    MemoryUnavailable,
    Message,
    NameTaken,
    Parties,
)
from theophilus.ports import notices as noticed
from theophilus.ports.provider import (
    ROLES,
    USER_STOPPED,
    CallFailed,
    Ending,
    ModelChoice,
    ModelUnavailable,
    Reply,
    Stop,
    Subagent,
    Unavailable,
    Usage,
)
from theophilus.ports.secret_store import MemoryKeyUnavailable
from theophilus.quotes import WHAT_THEY_ARE, Quote, Quotes
from theophilus.turn import Turn
from theophilus.use_cases.chat_turn import (
    AlreadySent,
    FileNotKept,
    MessageRefused,
    NoNames,
)
from theophilus.use_cases.first_words import NothingSaid
from theophilus.use_cases.naming import (
    TAKEN,
    NameRefused,
    NamesConfirmed,
    TakenName,
    confirmable,
)
from theophilus.user_settings import Grant, SettingsUnreadable, is_model_name

# Largest request body accepted, in bytes (1 MiB).
BODY_LIMIT = 1024 * 1024

# Message for a ?before= cursor that is malformed or names no message.
TOLD_CURSOR = "This page of earlier messages is not one the server gave."


# Seconds: the socket's read and write timeout; the interval between
# keep-alive comments on a quiet event stream; and serve_forever's poll
# for shutdown.
SOCKET_TIMEOUT = 60
KEEP_ALIVE = 15
POLL_INTERVAL = 0.1

NAMES = "/api/names"
MESSAGES = "/api/messages"
STOP = "/api/messages/<id>/stop"
USAGE = "/api/usage"
NEW_SESSION = "/api/new-session"
PERMISSIONS = "/api/permissions"
PERMISSION = "/api/permissions/<id>"
GRANTS = "/api/grants"
GRANT = "/api/grants/<id>"
EVERY_SHELL_COMMAND = "/api/every-shell-command"
PACED_BUBBLES = "/api/paced-bubbles"
UNSAVED_SESSIONS = "/api/unsaved-sessions"
RETRY = "/api/unsaved-sessions/<id>/retry"
FIRST_WORDS_ROUTE = "/api/first-words"
MODELS = "/api/models"
MCP_SERVERS = "/api/mcp-servers"
SUBAGENTS = "/api/subagents"
CONNECTIONS = "/api/connections"
CONNECTION = "/api/connections/<name>"
FOUND_CONNECTIONS = "/api/found-connections"
ACCOUNT_CONNECTORS = "/api/account-connectors"
NOTICES = "/api/notices"
MEMORY = "/api/memory"
DASHBOARD = "/api/dashboard"
PANEL = "/api/dashboard/<id>"

# Message for a body that PUT /api/dashboard/<id> does not take.
TOLD_PANEL_SHAPE = "The body is a JSON object with exactly one of shown, " \
    "which is true or false, and size, which is " \
    f"{', '.join(SIZES[:-1])} or {SIZES[-1]}."

# Message for each reason of a ChoiceRefused, whose status is 409.
TOLD_CHOICE = {
    "newer_version": "These choices were saved by a newer version of "
                     "Theophilus, and this version cannot change them.",
}

# HTTP status for each ConnectionRefused kind; any other kind is 400.
CONNECTION_STATUS = {"name_taken": 409, "not_offered": 404}

# Header carrying the number of the last notice announced when a read
# began, or, on a message's stream, when its turn began.
NOTICE_HEADER = "Theophilus-Notice"
# Sec-Fetch-Site values accepted on the notice stream: the App's own
# page, or a URL the user typed. Any other value means another site.
OWN_SITE = frozenset({"same-origin", "none"})
# The GET routes whose 200 carries NOTICE_HEADER; and how often, in
# seconds, a notice stream checks whether its caller has gone.
NOTICED_READS = frozenset({NAMES, MESSAGES, USAGE, PERMISSIONS,
                           UNSAVED_SESSIONS, MEMORY, MODELS, MCP_SERVERS,
                           SUBAGENTS, DASHBOARD})
NOTICE_POLL = 1.0

# Seconds: the longest a message waits for first words being written,
# and how often a first-words watcher checks whether its caller has gone.
FIRST_WORDS_WAIT = 900
FIRST_WORDS_POLL = 1.0

# Prefix of every API route. Any other path names a file of the App.
API = "/api/"

# The agent's photo: its route, and the headers that keep a browser from
# running it or showing it on another origin. PHOTO_KEPT is the
# Cache-Control for a request that names the current version (?v=).
# PHOTO_REFUSED gives each PhotoRefused reason's status and error kind,
# and TOLD_PHOTO each kind's message.
AGENT_PHOTO = "/api/agent-photo"
PHOTO_POLICY = "default-src 'none'; sandbox; frame-ancestors 'none'"
PHOTO_HEADERS = {"X-Content-Type-Options": "nosniff",
                 "Content-Security-Policy": PHOTO_POLICY,
                 "Cross-Origin-Resource-Policy": "same-origin",
                 "Referrer-Policy": "no-referrer"}
PHOTO_KEPT = "private, max-age=31536000, immutable"
PHOTO_REFUSED = {"too_large": (413, "too_large"),
                 "not_a_photo": (415, "not_a_photo"),
                 "unreadable": (400, "photo_unreadable"),
                 "too_many_pixels": (400, "too_many_pixels")}
TOLD_PHOTO = {
    "too_large": "A photo holds at most a megabyte.",
    "not_a_photo": "A photo is a JPEG, a PNG or a WebP.",
    "photo_unreadable": "This picture cannot be read whole.",
    "too_many_pixels": "A photo is at most 4,096 pixels wide and 4,096 "
                       "high.",
    "no_photo": "The agent has no photo.",
}

# Error kind and message for each BodyRefused reason from json_body.
# PHOTO_BODY_REFUSED does the same for sized_body, with two messages
# that name the photo.
BODY_REFUSED = {
    "unsupported_media_type": ("unsupported_media_type",
                               "The body is sent as application/json."),
    "length_required": ("length_required",
                        "The body is sent with its length."),
    "length_not_a_number": ("bad_request",
                            "The body's length is not a number."),
    "too_large": ("too_large", f"A body holds at most {BODY_LIMIT:,} bytes."),
    "request_timeout": ("request_timeout",
                        "The body did not arrive in time."),
    "body_short": ("bad_request", "The body is shorter than its length."),
    "not_json": ("not_json", "The body is not JSON."),
}
PHOTO_BODY_REFUSED = {
    **{reason: BODY_REFUSED[reason] for reason in SIZED_REASONS},
    "length_required": ("length_required",
                        "The photo is sent with its length."),
    "too_large": ("too_large", TOLD_PHOTO["too_large"]),
}

# A message's files: the route that receives one, and the one that serves
# it. FILE_REFUSED gives each refusal of a file its status and its
# message, and FILE_BODY_REFUSED does for its body what
# PHOTO_BODY_REFUSED does for the photo's. FILE_NAME is the header that
# carries a file's name, percent-encoded as UTF-8.
FILES = "/api/files"
FILE = "/api/files/<id>"
FILE_NAME = "X-File-Name"
FILE_REFUSED = {
    file_types.BAD_NAME: (400, f"A file's name is 1 to "
                               f"{file_types.NAME_LENGTH} characters, with "
                               "no control character, / or \\, "
                               "percent-encoded as UTF-8."),
    file_types.TOO_LARGE: (413, f"A file holds at most "
                                f"{file_types.MOST_BYTES // file_types.MIB} "
                                f"MiB, and a picture at most "
                                f"{file_types.PICTURE_BYTES // file_types.MIB}"
                                f" MiB."),
    file_types.UNSUPPORTED_TYPE: (415, "A file is a JPEG, a PNG or a WebP "
                                       "picture, a PDF, or text."),
    file_types.UNREADABLE: (422, "This picture cannot be read whole as the "
                                 "type it begins as."),
    file_types.TOO_MANY_PIXELS: (422, f"A picture is at most "
                                      f"{file_types.PICTURE_SIDE:,} pixels "
                                      f"wide and {file_types.PICTURE_SIDE:,} "
                                      f"high."),
}
FILE_BODY_REFUSED = {
    **{reason: BODY_REFUSED[reason] for reason in SIZED_REASONS},
    "length_required": ("length_required",
                        "The file is sent with its length."),
    "too_large": ("too_large", FILE_REFUSED[file_types.TOO_LARGE][1]),
}
TOLD_FILE = {"not_found": "No file has that ID.",
             "gone": "This file is no longer kept."}

# The files under outputs/, as the App lists them, a page at a time, and
# the message for a cursor not of the form a page gives; and the route that
# serves and deletes one by its path there, with the status and the message
# of each refusal: a file's own, and those of the path and of what is there.
OUTPUTS_ROUTE = "/api/outputs"
TOLD_OUTPUTS_CURSOR = "This page of files is not one the server gave."
OUTPUT_ROUTE = "/api/outputs/<path>"
OUTPUT_REFUSED = {
    **FILE_REFUSED,
    "bad_request": (400, "This is not the path of a file under outputs/: one "
                         "segment, percent-encoded as UTF-8, its parts "
                         "joined by /, none of them empty or beginning with "
                         "a dot."),
    NOT_A_FILE: (400, "Only a file under outputs/ is served or deleted, "
                      "never a folder or a link."),
    GONE: (410, "This file is no longer there."),
    NOT_READ: (500, "The server cannot read this file."),
    "not_removed": (500, "The file could not be removed."),
}

# How a file is served, by its media type: the type it is served as, and
# its Content-Security-Policy. Every one but a PDF goes under the photo's
# sandbox; a PDF is framed by nothing, and its viewer is not sandboxed,
# since a sandbox can stop a browser's own viewer. Every text goes as
# plain text.
PDF_POLICY = "frame-ancestors 'none'"
SERVED_AS = {JPEG: (JPEG, PHOTO_POLICY), PNG: (PNG, PHOTO_POLICY),
             WEBP: (WEBP, PHOTO_POLICY),
             file_types.PDF: (file_types.PDF, PDF_POLICY)}
SERVED_TEXT = ("text/plain; charset=utf-8", PHOTO_POLICY)
SERVED_OTHER = ("application/octet-stream", PHOTO_POLICY)
# Cache-Control of a sent file, which never changes, and of a presented
# one, which the agent may change, revalidated by its ETag.
SENT_KEPT = "private, max-age=31536000, immutable"
PRESENTED_KEPT = "private, no-cache"

# The log's own routes and their prefix. They are never recorded.
LOG = "/api/log"
LOG_MESSAGE = "/api/log/messages/<id>"
LOG_PATHS = "/api/log/"

# Default and largest page of GET /api/log, and the most entries
# returned for one message.
LOG_PAGE = 100
LOG_LIMIT = 200
MESSAGE_ENTRIES = 1000

# Query parameters GET /api/log accepts, and the largest entry ID.
LOG_PARAMETERS = ("level", "component", "before", "after", "limit")
LARGEST_ID = 2 ** 63 - 1

# Longest message ID, as the App sends it.
ID_LENGTH = 200

# Routes with an ID in the path, each with the template it is logged as.
# The ID itself is never logged, but a message's once it is known to be one
# (_stop_message).
WITH_ID = ((re.compile(r"/api/messages/([^/]*)/stop"), STOP),
           (re.compile(r"/api/permissions/([^/]*)"), PERMISSION),
           (re.compile(r"/api/grants/([^/]*)"), GRANT),
           (re.compile(r"/api/unsaved-sessions/([^/]*)/retry"), RETRY),
           (re.compile(r"/api/connections/([^/]*)"), CONNECTION),
           (re.compile(r"/api/log/messages/([^/]*)"), LOG_MESSAGE),
           (re.compile(r"/api/files/([^/]*)"), FILE),
           (re.compile(r"/api/outputs/([^/]*)"), OUTPUT_ROUTE),
           (re.compile(r"/api/dashboard/([^/]*)"), PANEL))

# Longest session ID, as the memory takes it. A NUL is never allowed.
SESSION_ID_LENGTH = 200

# Content-Type for each App file extension. Files with any other
# extension are not served.
APP_FILE_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".webmanifest": "application/manifest+json; charset=utf-8",
    ".svg": "image/svg+xml; charset=utf-8",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".woff2": "font/woff2",
    ".txt": "text/plain; charset=utf-8",
}

# The App's page, the methods App files accept, and the folder of
# assets whose names change with their contents.
APP_PAGE = "index.html"
APP_FILE_METHODS = ("GET", "HEAD")
APP_ASSETS = "assets"

# Content-Security-Policy for the page. The App is built to it: no
# inline code, and nothing from another origin.
APP_PAGE_POLICY = (
    "default-src 'self'; script-src 'self'; style-src 'self'; "
    "img-src 'self' data:; connect-src 'self'; font-src 'self'; "
    "manifest-src 'self'; base-uri 'none'; form-action 'none'; "
    "frame-ancestors 'none'")

# Cache-Control: the page and files with stable names are revalidated;
# files under assets/ are cached for a year.
REVALIDATE = "no-cache"
IMMUTABLE = "public, max-age=31536000, immutable"

# Headers sent with every App file.
APP_FILE_HEADERS = {"X-Content-Type-Options": "nosniff",
                    "Referrer-Policy": "no-referrer"}

# Route logged for any App file request. The path itself is never logged.
APP_FILE = "/<app file>"

# Methods whose Origin is checked.
WRITES = ("PUT", "POST", "DELETE")

# Guardrails errors from the permission and grant routes, each with its
# status, error kind and message.
REFUSALS = (
    (UnknownRequest, 404, "unknown_request",
     "No permission request was given that ID."),
    (AlreadyAnswered, 409, "already_answered",
     "This permission request was answered already."),
    (Withdrawn, 410, "withdrawn",
     "This permission request was withdrawn before it was answered."),
    (NotOffered, 409, "not_offered",
     "This permission request offers no Always allow."),
    (UnknownGrant, 404, "unknown_grant", "No saved grant has that ID."),
)

# Methods named in a request's log entry; any other is logged as "-".
METHODS = frozenset({"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE",
                     "OPTIONS"})

# The error kind of a conversation record that cannot be used. Alone among
# the kinds it carries a reason, why in a word of the Conversation port's.
CONVERSATION_UNAVAILABLE = "conversation_unavailable"

# Message for each error kind a sent message's stream can end with.
TOLD = {
    "no_names": "Confirm your name and the agent's before the first "
                "message.",
    "provider_unavailable": "The provider could not take the message, and "
                            "nothing reached the Model.",
    "call_failed": "The provider's call failed, and the message has no "
                   "reply.",
    "memory_unavailable": "The memory is unavailable.",
    CONVERSATION_UNAVAILABLE: "The conversation cannot be opened.",
    "file_not_kept": "The folder that holds the message's files cannot be "
                     "written to, so the message was not sent.",
    "already_sent": "This message was sent before, and is not sent again.",
    "id_taken": "Another message holds this message's ID.",
    "failed": "Something went wrong, and the message has no reply.",
    "busy": "A message is being answered: send this one once it has its "
            "reply.",
    "model_unavailable": "The model is not available.",
    "unknown_file": "A file this message names is not one the server holds "
                    "for it: it was never received, has expired, or belongs "
                    "to another message.",
}

# Message for each error kind the first words' stream can end with.
TOLD_FIRST = {
    "provider_unavailable": "The provider could not be reached, so the "
                            "agent's first words were not written.",
    "call_failed": "The provider's call failed, so the agent's first words "
                   "were not written.",
    "memory_unavailable": "The memory is unavailable, so the agent's first "
                          "words were not written.",
    "nothing_said": "The agent's first words were empty, and nothing was "
                    "recorded.",
    "names_changed": "A name changed while the agent's first words were "
                     "written, so they are written again.",
    "failed": "Something went wrong, and the agent's first words were not "
              "written.",
    "model_unavailable": "The model is not available, so the agent's first "
                         "words were not written.",
}

# Message for a route's message ID that no message can have.
TOLD_MESSAGE_ID = (f"A message's ID is 1 to {ID_LENGTH} characters, with no "
                   f"NUL.")

# Message for a PUT /api/models body of the wrong shape.
TOLD_MODEL_SHAPE = ("The body is a JSON object with exactly role and model: "
                    "role is conversation, memory or subagents, and model is "
                    "the name of one of the role's choices, or null for "
                    "Default.")

# Message for the body of a setting turned on or off, of the wrong shape.
TOLD_SWITCH_SHAPE = ("The body is a JSON object with exactly on, which is "
                     "true or false.")

# Message for a POST /api/connections body of the wrong shape.
TOLD_CONNECTION_SHAPE = ("The body is a JSON object with name and command, "
                         "and args and env if any, or with exactly name and "
                         "url.")

# Message for a message or "Update now" refused while a wrap-up holds
# the turn.
TOLD_WRAPPING = ("The open session is being wrapped up: send this again in "
                 "a moment, and a message then starts a new session.")

# Message for "Update now" refused while a message is being answered.
TOLD_UPDATE_BUSY = "A reply is in progress. Use Update now after it finishes."

# Message for PUT /api/names with other names once both are confirmed.
TOLD_NAMES_CONFIRMED = "The names are confirmed, and cannot be changed."

# Message for a names refusal that did not come from Naming, so that
# the memory's own wording never reaches the App.
NAMES_REFUSED = "The memory refused these names: try two others."

# Error kind for each exception type, in order: the first match wins.
KINDS = (
    (NoNames, "no_names"),
    (ModelUnavailable, "model_unavailable"),
    (Unavailable, "provider_unavailable"),
    (CallFailed, "call_failed"),
    (MemoryUnavailable, "memory_unavailable"),
    (MemoryKeyUnavailable, "memory_unavailable"),
    (ConversationUnavailable, CONVERSATION_UNAVAILABLE),
    (FileNotKept, "file_not_kept"),
    (AlreadySent, "already_sent"),
    (ConversationIdTaken, "id_taken"),
)

# Stands for a body of JSON null, so that None can mean "refused".
NULL = object()


class OpenSession(NamedTuple):
    """The open session, as read_open_session reads it: its ID, or None with
    no session open; its messages, newest first; context, how many tokens of
    the Model's context window it uses and that window's size, as its last
    reply gave them, or (None, None); and replied_at, the time of that
    reply, or None where messages do not hold it, as one that was not
    recorded."""
    session: str | None
    messages: list[Message]
    context: tuple[int | None, int | None]
    replied_at: datetime | None = None


class ApiServer:
    """The HTTP server, bound to address and port on construction.

    start serves it on a thread of its own, and stop ends it.

    chat: the Chat turn. Called with the text, the conversation ID,
        on_text, recorded, which it tells each message of the turn once it
        is recorded, and stop, the word to end the message's run; files, the
        IDs of a message's files, only when it names any; and quotes, those
        read_quotes returned, only when it quotes any; returns the Reply.
    naming: Naming, which confirms the two names.
    names: returns the confirmed names, or None.
    default_agent_name: the agent's label until the names are confirmed.
    open_session: returns the open session's ID, or None.
    read_messages: returns at most n of the newest messages. With before,
        only those older than the message with that conversation ID; raises
        KeyError if no message has it.
    exchange: given a conversation ID and n, returns what the Conversation
        port's exchange does, or the n newest messages, among which that
        stands. With None, these.
    latest_updates: the Conversation port's. With None, they are found by the
        messages.
    new_session: wraps up the open session ("Update now") and returns its
        ID, or None if none was open. Called with the turn held.
    permissions: Guardrails, whose requests and grants the routes carry.
    turn: the turn, which a message's answer holds.
    wrapping_up: returns whether another caller holds the turn to wrap a
        session up, as the Scheduler does at the start of a day.
    failed_consolidations: returns the sessions whose consolidation
        failed, oldest first.
    retry_consolidation: retries a failed session, wakes the task runner
        and returns True; returns False for a session not in that list.
    consolidation_state, consolidation_begun, consolidation_requested_by:
        for a session, its consolidation state, when it began (an aware
        datetime), and who requested the wrap-up ("user" or "schedule").
        Each returns None before the wrap-up has begun, and the last two
        also where the memory cannot tell.
    day_start_hour: returns the memory's hour at which a day starts.
    next_day_start: returns the next start of a day after now for an
        hour, as an aware datetime.
    first_words: has the agent write the conversation's first message,
        given on_text. Returns its Reply once recorded, or None if nothing
        was recorded and nothing failed. Run on its own thread, holding
        the turn.
    agent_photo: reads, checks and saves, and removes the agent's photo.
    model_choices: for each role, a function returning the provider's
        choices.
    paced_bubbles: returns whether the App pauses between a reply's
        messages, which it is told with the names.
    pace_bubbles: turns that on or off, as the user's choice.
    chosen_models: returns the user's chosen model, by role.
    choose_model: sets a role's choice, a name or None for "Default".
    model_defaults: the deployment's model for "Default", by role; a role
        not named has none.
    models_used: returns the model each role last ran on, by role.
    usage: returns the account's Usage, as a run of the provider last
        reported it, or None: before any run has, once its window has
        started again, and always with a provider whose runs report none.
    reports_usage: whether the provider's runs report the account's Usage.
    mcp_servers: returns (seen_at, servers, connectors) for the latest
        message's run, or None before any. seen_at is an aware datetime,
        servers a tuple of {"name", "status", "source", "from", "tools"},
        and connectors whether the run had the account's connectors on,
        or None if unknown.
    subagents: returns (session, subagents) for the latest message's run
        that started any, or (None, ()) before any.
    connections: Connections, whose reads and changes the connection
        routes carry.
    dashboard: the Dashboard, whose panels the dashboard's routes give, show
        or hide, and put in an order.
    seconds: a monotonic clock, for the pause after First words fails, and
        for how long a message waits for them.
    log: the Log port. Every request except the log routes' own is
        recorded in it, and the log routes read it.
    last_reply: Recorder.last_reply. Given the open session and its
        messages, newest first, returns (conversation_id, context_tokens,
        context_window) of its last reply as the log keeps it, or None.
        Raises LogUnavailable. Called once after a start.
    notices: the notice board. It numbers the notices, feeds the notice
        streams, and is closed when the server stops.
    app_files: the folder of the App's built files, or None, as in a
        checkout that has not built the App. With None, every path
        outside /api/ is 404.
    hosts: the names a request's Host may carry besides the loopback
        names, each a host or a host:port, compared case-insensitively.
    socket_timeout: seconds a request's socket may wait.
    keep_alive: seconds between keep-alive comments on a quiet stream.
    files: the Files port, which keeps a message's files in the
        Workspace and lists, opens and removes those under outputs/, or
        None, as for a server that keeps none. With None, the routes of
        both are 404, as an unknown route is.
    outputs: the files under outputs/ as the App lists and opens them, one
        with whatever else reads them, so that what a file is, is found once
        for all. With None, one of its own over files, if it has any.
    record_attachment, attachment: record a file received before its
        message names it, as the memory does, and read one by its ID, as the
        App reads the conversation.
    remembered: returns at most n of the newest messages, as the memory
        holds them, which alone decides whether the first words are due.
        With None, they are read as the App reads them.
    behind: returns why the conversation as the App reads it lacks something
        that was recorded, in a word, or None while it is known to lack
        nothing.
    clock: the time, an aware datetime, at which a file is received.
    board: the file board, which the reply's stream of each message
        watches for the files presented in its turn. With None, a board of
        its own, to which nothing is published.
    read_quotes: Quotes.read. Given the quotes of a message's body, returns
        them as chat takes them, or None for what is not of their form. By
        default that of a table with no row, which only holds them to it.
    """

    def __init__(self, *,
                 chat: Callable[..., Reply],
                 naming: Callable[[Parties], None],
                 names: Callable[[], Parties | None],
                 default_agent_name: str,
                 open_session: Callable[[], str | None],
                 read_messages: Callable[[int], tuple[Message, ...]],
                 new_session: Callable[[], str | None],
                 permissions: Guardrails,
                 turn: Turn,
                 wrapping_up: Callable[[], bool],
                 failed_consolidations:
                 Callable[[], tuple[FailedConsolidation, ...]],
                 retry_consolidation: Callable[[str], bool],
                 consolidation_state: Callable[[str], str | None],
                 consolidation_begun: Callable[[str], datetime | None],
                 consolidation_requested_by: Callable[[str], str | None],
                 day_start_hour: Callable[[], int],
                 next_day_start: Callable[[int], datetime],
                 first_words: Callable[..., Reply | None],
                 agent_photo: Any,
                 model_choices: dict[str, Callable[[],
                                                   tuple[ModelChoice, ...]]],
                 paced_bubbles: Callable[[], bool],
                 pace_bubbles: Callable[[bool], None],
                 chosen_models: Callable[[], dict[str, str]],
                 choose_model: Callable[[str, str | None], None],
                 model_defaults: dict[str, str | None],
                 models_used: Callable[[], dict[str, str]],
                 usage: Callable[[], Usage | None],
                 reports_usage: bool,
                 mcp_servers: Callable[[], tuple[datetime, tuple[
                     dict[str, Any], ...], bool | None] | None],
                 subagents: Callable[[], tuple[
                     str | None, tuple[Subagent, ...]]],
                 connections: Connections,
                 dashboard: Dashboard,
                 seconds: Callable[[], float],
                 log: Log,
                 last_reply: Callable[[str, list[Message]], tuple[
                     str, int | None, int | None] | None],
                 notices: NoticeBoard,
                 port: int, address: str = LOOPBACK,
                 app_files: Path | None = None,
                 hosts: Iterable[str] = (),
                 socket_timeout: float = SOCKET_TIMEOUT,
                 keep_alive: float = KEEP_ALIVE,
                 files: Files | None = None,
                 outputs: Outputs | None = None,
                 record_attachment:
                 Callable[[Attachment], Attachment] | None = None,
                 attachment:
                 Callable[[str], Attachment | None] | None = None,
                 remembered:
                 Callable[[int], tuple[Message, ...]] | None = None,
                 exchange:
                 Callable[[str, int], tuple[Message, ...]] | None = None,
                 latest_updates: Callable[
                     [int], tuple[SessionUpdate | None, ...]] | None = None,
                 behind: Callable[[], str | None] = lambda: None,
                 clock: Callable[[], datetime] =
                 lambda: datetime.now().astimezone(),
                 board: FileBoard | None = None,
                 read_quotes: Callable[[Any], tuple[Quote, ...] | None] =
                 Quotes({}, {}).read) -> None:
        self.chat = chat
        self.read_quotes = read_quotes
        self.board = board if board is not None else FileBoard()
        self.files = files
        self.outputs = outputs if outputs is not None or files is None \
            else Outputs(files)
        self.record_attachment = record_attachment
        self.attachment = attachment
        self.clock = clock
        self.naming = naming
        self.names = names
        self.default_agent_name = default_agent_name
        self.open_session = open_session
        self.read_messages = read_messages
        self.remembered = remembered if remembered is not None else \
            lambda limit: self.read_messages(limit)
        self.exchange = exchange if exchange is not None else \
            lambda id, limit: self.read_messages(limit)
        self.latest_updates = latest_updates if latest_updates is not None \
            else partial(updates_by_messages, self)
        self.behind = behind
        self.new_session = new_session
        self.permissions = permissions
        self.failed_consolidations = failed_consolidations
        self.retry_consolidation = retry_consolidation
        self.consolidation_state = consolidation_state
        self.consolidation_begun = consolidation_begun
        self.consolidation_requested_by = consolidation_requested_by
        self.day_start_hour = day_start_hour
        self.next_day_start = next_day_start
        self.first_words = first_words
        self.agent_photo = agent_photo
        self.model_choices = model_choices
        self.paced_bubbles = paced_bubbles
        self.pace_bubbles = pace_bubbles
        self.chosen_models = chosen_models
        self.choose_model = choose_model
        self.model_defaults = dict(model_defaults)
        self.models_used = models_used
        self.usage = usage
        self.reports_usage = reports_usage
        self.mcp_servers = mcp_servers
        self.subagents = subagents
        self.connections = connections
        self.dashboard = dashboard
        self.seconds = seconds
        self.app_files = None if app_files is None else Path(app_files)
        self.log = log
        self.last_reply = last_reply
        self.last_context = _LastContext()
        self.socket_timeout = socket_timeout
        self.keep_alive = keep_alive
        self.notices = notices
        # Conversation ID of the message whose turn holds the lock, or None.
        self.answering: str | None = None
        self.stops = _Stops()
        self.turn = turn
        self.first = FirstWordsRunner(
            self, hold=self.last_context.hold, announce=self.announce,
            told=_first_words_told,
            failure=partial(_first_words_failure, self))
        self.wrapping_up = wrapping_up
        # Set while this server's "Update now" holds the turn.
        self.renewing = threading.Event()
        # Taken by each confirmation of the names, one at a time.
        self.naming_lock = threading.Lock()
        self._server = _Server(address, port, self)
        self._thread: threading.Thread | None = None
        self.hosts = allowed_hosts(self.address[1], hosts)

    @property
    def address(self) -> tuple[str, int]:
        """The address and the port the server listens on."""
        host, port = self._server.server_address[:2]
        return host, port

    def start(self) -> None:
        """Serves requests, on a thread of its own."""
        self._thread = threading.Thread(
            target=self._server.serve_forever, args=(POLL_INTERVAL,),
            name="api-server", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Stop serving: shut down, close the socket, end every notice stream.

        A request already being answered runs to its end."""
        if self._thread is not None:
            self._server.shutdown()
            self._thread.join()
        self.notices.close()
        self._server.server_close()

    def announce(self, kind: str) -> None:
        """Announces a change of the server's own making."""
        self.notices.announce(kind)

    def read_open_session(self) -> OpenSession:
        """Read the open session: its ID, its messages, newest first, and
        the context numbers of its last reply, with that reply's time, as
        read_context gives them. Raises what the conversation's reads
        raise."""
        session = self.open_session()
        messages = [] if session is None else \
            _in_a_row(session, self.read_messages(READ_LIMIT))
        return OpenSession(session, messages,
                           *self._context(session, lambda answered: messages))

    def read_context(self) -> tuple[tuple[int | None, int | None],
                                    datetime | None]:
        """Read the context numbers of the open session's last reply, or
        (None, None), and that reply's time, or None, with none of its
        messages but that reply and what it answered: all that the
        dashboard's own data asks of the session. Raises what the
        conversation's reads raise."""
        session = self.open_session()
        return self._context(session, lambda answered: _in_a_row(
            session, self.read_messages(READ_LIMIT) if answered is None else
            self.exchange(answered, READ_LIMIT)))

    def _context(self, session: str | None,
                 messages_of: Callable[[str | None], list[Message]]
                 ) -> tuple[tuple[int | None, int | None], datetime | None]:
        """Return the context numbers of the last reply of session, the open
        one, and that reply's time.

        GET /api/messages and the dashboard's own data both have the
        numbers from here, so that the App is never given two readings of
        one session that differ. GET /api/messages documents them. The
        reply is not always the agent's latest message, since one that was
        ended leaves the numbers of the one before: it is the reply to the
        message that the numbers are held with, and so has the time that the
        App shows it with. messages_of returns, of the session's newest in a
        row, the message of a conversation ID and its reply at least, or all
        of them with None, which are asked for only until the numbers have
        been read back from the log."""
        if session is None:
            return (None, None), None
        held = self.last_context.read(
            None if self.last_context.known else
            partial(self.last_reply, session, messages_of(None)))
        if held is None:
            return (None, None), None
        answered, *numbers = held
        messages = messages_of(answered)
        if all(message.conversation_id != answered for message in messages):
            return (None, None), None
        reply = reply_to(messages, answered)
        return tuple(numbers), None if reply is None else reply.time

    def end_replies(self, cause: str) -> None:
        """Have the run of every message that is being answered ended, or
        never begun, by cause, one of the provider port's CAUSES."""
        self.stops.set(cause)

    def wait_for_turn(self, timeout: float) -> bool:
        """Acquire the turn once every message that is being answered, or
        waits for the first words, has its end, waiting at most timeout
        seconds in all. How each was ended is recorded by then, since the
        turn is let go of only once that is done.

        Returns whether it was acquired. It is not released here, so from
        then on every message sent is refused as busy."""
        ends = time.monotonic() + timeout
        self.stops.wait(timeout)
        return self.turn.acquire(timeout=max(0.0, ends - time.monotonic()))


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = CONNECTIONS_WAITING

    def __init__(self, address: str, port: int, api: ApiServer) -> None:
        self.api = api
        if ":" in address:
            self.address_family = socket.AF_INET6
        super().__init__((address, port), _Handler)

    def server_bind(self) -> None:
        # Skip HTTPServer's lookup of the host's name, which can block on
        # the network.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def handle_error(self, request: Any, client_address: Any) -> None:
        # Replaces the standard library's handler, which prints the
        # client's address and a full traceback. Logs only the error's class.
        _record(self.api, "request_failed", "error",
                {"error": _class(sys.exc_info()[1])})


class _Handler(BaseHTTPRequestHandler):
    server_version = "Theophilus"
    sys_version = ""
    protocol_version = "HTTP/1.0"
    default_request_version = UNREAD_VERSION
    server: _Server

    def setup(self) -> None:
        self.timeout = self.server.api.socket_timeout
        self._fresh()
        super().setup()

    def _fresh(self) -> None:
        """Reset the fields the request's log entry is built from."""
        self._began = time.monotonic()
        self._status: int | None = None
        self._kind: str | None = None
        self._message_id: str | None = None
        self._reading: dict[str, str] = {}

    def handle_one_request(self) -> None:
        """Answer one request, then record it.

        Not recorded: the log routes, and a request with no response sent."""
        self._fresh()
        try:
            super().handle_one_request()
        finally:
            self._record()

    def send_response(self, code: int, message: str | None = None) -> None:
        self._status = int(code)
        self._sniffing = False
        super().send_response(code, message)

    def send_header(self, keyword: str, value: str) -> None:
        if keyword.lower() == "x-content-type-options":
            self._sniffing = True
        super().send_header(keyword, value)

    def end_headers(self) -> None:
        # Every response carries X-Content-Type-Options: nosniff, once.
        if not getattr(self, "_sniffing", False):
            self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def _record(self) -> None:
        """Record the answered request as one api_server "request" entry.

        Skipped for the log routes and when no response was sent. The
        entry holds the method, the route, the status, the outcome ("ok",
        "refused" for a 4xx, "failed" for a 5xx), the duration and, for a
        refusal, its kind. An ID route is logged by its template, an App
        file as APP_FILE, and an unknown path as "-". A sent message adds
        the kind its stream ended with, "reply" or an error kind. It also
        adds the message ID, once the body is valid and the ID is one a
        message can have. A press that stops a message's reply adds that
        message's ID, so that the message's own log shows the press. A
        first-words watcher adds "reply", "none" or an error kind.

        Level: debug for a GET or HEAD below 400, info for a write below
        400, warning for a 4xx, error for a 5xx.

        No entry holds a user's text, a name, the key, the client's
        address, a Host, an Origin, an unknown path, an ID from a route that
        nothing is known to have, or anything the provider's program wrote.
        An unexpected exception in a route or in the first words is recorded
        as "failed" by _failed, and one that escapes every handler as
        "request_failed" by handle_error.
        """
        api = self.server.api
        if self._status is None:
            return
        path = urlsplit(getattr(self, "path", "") or "").path
        if path == LOG or path.startswith(LOG_PATHS):
            return
        method = getattr(self, "command", None)
        method = method if method in METHODS else "-"
        routed, _ = _routed(path)
        route = routed if routed in ROUTES else \
            APP_FILE if api.app_files is not None and \
            path and not path.startswith(API) else "-"
        status = self._status
        level = "debug" if method in ("GET", "HEAD") and status < 400 else \
            "info" if status < 400 else "warning" if status < 500 else \
            "error"
        _record(api, "request", level,
                {"method": method, "route": route, "status": status,
                 "kind": self._kind},
                duration_ms=_milliseconds(self._began),
                message_id=self._message_id, outcome=_outcome(status))

    def parse_request(self) -> bool:
        """Parse the request line and headers, then check who sent it.

        Before anything else is done, refuses with 421 a request whose Host
        is missing or not allowed. Allowed are the loopback names
        (127.0.0.1, localhost and [::1]) with the server's port, and the
        configured hosts, such as a published port or a private network's
        name. This keeps out a page whose own host name was made to point
        at this machine (DNS rebinding). Refuses with 403 a PUT, POST or
        DELETE whose Origin is not on the same list."""
        self._began = time.monotonic()
        if not super().parse_request():
            return False
        hosts = self.server.api.hosts
        if not host_allowed(self.headers, hosts):
            self._refuse(421, "host_refused",
                         "This server does not answer to that host name.")
            return False
        origin = self.headers.get("Origin")
        if self.command in WRITES and origin is not None and \
                not _origin_on(origin, hosts):
            self._refuse(403, "origin_refused",
                         "A request from that origin is refused.")
            return False
        return True

    def do_GET(self) -> None:
        self._route("GET")

    def do_HEAD(self) -> None:
        self._route("HEAD")

    def do_POST(self) -> None:
        self._route("POST")

    def do_PUT(self) -> None:
        self._route("PUT")

    def do_PATCH(self) -> None:
        self._route("PATCH")

    def do_DELETE(self) -> None:
        self._route("DELETE")

    def do_OPTIONS(self) -> None:
        self._route("OPTIONS")

    def _route(self, method: str) -> None:
        """Dispatch the request through HANDLERS, or refuse it.

        A body is JSON, sent as application/json with its length, of at
        most BODY_LIMIT bytes; but a file's, and the photo's, which are
        their bytes (see _receive_file and _set_photo). Every refusal, and
        every stream's "error" event, is {"error": <kind>, "message": <text
        for the user>}. The message holds no path, no key and no traceback.
        Statuses:

          400  body not JSON, or not of the expected shape; a file's name
               refused, or a file a message cannot name
          403  Origin refused
          404  no such route; "unknown_session" for a refused retry; no
               such file; no such panel
          405  method not taken by the route
          408  body did not arrive in time
          409  a message is being answered; an answer refused
          410  permission request withdrawn before it was answered; a
               file whose bytes are gone
          411  body without a length
          413  body too large
          415  body not sent as application/json; a file of another type
          421  Host refused
          422  a picture that cannot be read whole, or of too many pixels
          500  "settings_unreadable", or anything unexpected ("failed")
          503  memory unavailable; or the conversation unavailable, with
               "reason" beside its kind and message, why in a word of the
               Conversation port's

        A 200 of a route in NOTICED_READS carries NOTICE_HEADER: the number
        of the last notice announced as the read began, so the read holds
        every change up to that number. A sent message's stream carries it
        too, numbered before its turn took the lock, unless the stream began
        earlier, as while it waits for the first words. Every notice of the
        turn, its permission requests' among them, is numbered above it, and
        reply_ended is announced before the stream's last event.

        GET /api/messages carries "answering": the conversation ID of the
        message whose turn holds the lock, from before its session is chosen
        until just before the lock is released, and otherwise null. A device
        that did not send the message uses it to show a reply on its way."""
        path, ident = _routed(urlsplit(self.path).path)
        allowed = ROUTES.get(path)
        api = self.server.api
        if not path.startswith(API) and api.app_files is not None:
            return self._app_file(api.app_files, method)
        if allowed is None:
            return self._refuse(404, "not_found", "There is no such route.")
        if method not in allowed:
            return self._refuse(
                405, "method_not_allowed",
                f"This route takes {_listed(allowed)} alone.",
                {"Allow": ", ".join(allowed)})
        if method == "GET" and path in NOTICED_READS:
            # Read the number before the handler reads any state.
            self._reading = {NOTICE_HEADER: str(api.notices.number())}
        try:
            HANDLERS[path, method](self, api, ident)
        except tuple(refusal[0] for refusal in REFUSALS) as error:
            _, status, kind, told = next(refusal for refusal in REFUSALS
                                         if isinstance(error, refusal[0]))
            self._refuse(status, kind, told)
        except SettingsUnreadable:
            self._refuse(500, "settings_unreadable",
                         "The settings file cannot be read.")
        except (MemoryUnavailable, MemoryKeyUnavailable):
            self._refuse(503, "memory_unavailable",
                         TOLD["memory_unavailable"])
        except ConversationUnavailable as error:
            self._kind = CONVERSATION_UNAVAILABLE
            self._json(503, _error_told(self._kind, error))
        except Exception as error:
            _failed(api, error)
            self._refuse(500, "failed", "Something went wrong.")

    def _read_log(self, read: Callable[[], None]) -> None:
        """Answer a log route by calling read, which reads the Log port.

        The log routes are never recorded, refused or not, so neither is a
        failure of read. LogUnavailable is 503 "log_unavailable", and any
        other exception 500.

          GET /api/log
              level      the least level shown: debug, info (default),
                         warning or error
              component  repeatable, each one of COMPONENTS; all by
                         default
              before     an entry ID: the page older than it
              after      an entry ID: the entries newer than it
              limit      1 to LOG_LIMIT; LOG_PAGE by default
            Returns {"entries": [...], "before": <id> or null,
            "dropped": <n>, "oldest_time": <ISO 8601> or null}, newest
            first. "before" is the ID to pass as before for the next older
            page with the same filters, and null when nothing older that
            matches is kept.

          GET /api/log/messages/<id>
            Returns {"id", "entries": [...], "complete"}: the message's
            newest MESSAGE_ENTRIES entries, oldest first. "complete" is
            false when older ones were left out.

        Each entry is {"id", "time", "level", "component", "name",
        "message_id", "session", "task", "duration_ms", "outcome",
        "repeated", "last_time", "fields"}. Every member is present, null
        when empty. Times are in the process's time zone, with the offset,
        to the millisecond.

        A refused parameter is 400 "bad_request", whose message names it.
        So is a message ID that is not 1 to ID_LENGTH characters once
        percent-decoded as UTF-8, or that holds a NUL. A method but GET
        and HEAD is 405, and any other path under /api/log/ is 404. HEAD
        is answered as GET, without a body."""
        try:
            read()
        except LogUnavailable:
            self._refuse(503, "log_unavailable", "The log cannot be read now.")
        except Exception:
            self._refuse(500, "failed", "Something went wrong.")

    def _log_page(self, api: ApiServer) -> None:
        """GET /api/log: one page of the log (see _read_log)."""
        asked = _log_query(urlsplit(self.path).query)
        if isinstance(asked, str):
            return self._refuse(400, "bad_request", asked)
        page = api.log.read(**asked)
        self._json(200, {
            "entries": [_entry(kept) for kept in page.entries],
            "before": page.before, "dropped": api.log.dropped(),
            "oldest_time": _time(page.oldest)})

    def _log_message(self, api: ApiServer, ident: str) -> None:
        """GET /api/log/messages/<id>: one message's entries (see
        _read_log)."""
        message = _message_of(ident)
        if message is None:
            return self._refuse(400, "bad_request", TOLD_MESSAGE_ID)
        kept = api.log.read_message(_unmarked(message), MESSAGE_ENTRIES + 1)
        self._json(200, {
            "id": _unmarked(message),
            "entries": [_entry(each) for each in kept[-MESSAGE_ENTRIES:]],
            "complete": len(kept) <= MESSAGE_ENTRIES})

    def _answer(self, api: ApiServer, ident: str) -> None:
        """POST /api/permissions/<id>: answer a waiting permission request.

        Takes {"answer": "allow", "always" or "deny"}, and returns {"id",
        "answer", "saved": [<grant>, ...]}. Each refusal in REFUSALS saves
        nothing: 404 for an unknown ID, 409 "already_answered", 410 for a
        withdrawn request, and 409 "not_offered" for "always" where Always
        allow is not offered."""
        body = self._body()
        if body is None:
            return
        if not _shaped(body, {"answer"}) or body["answer"] not in \
                ("allow", "always", "deny"):
            return self._refuse(400, "bad_request", "The body is a JSON "
                                "object with exactly answer, which is "
                                "allow, always or deny.")
        answered = api.permissions.answer(ident, body["answer"])
        if answered.saved:
            api.announce(noticed.SETTINGS)
        self._json(200, {"id": answered.id, "answer": answered.answer,
                         "saved": [_grant(grant)
                                   for grant in answered.saved]})

    def _remove_grant(self, api: ApiServer, ident: str) -> None:
        api.permissions.remove_grant(ident)
        api.announce(noticed.SETTINGS)
        self._json(200, {"removed": ident})

    def _every_shell_command(self, api: ApiServer) -> None:
        body = self._body()
        if body is None:
            return
        if not _switched(body):
            return self._refuse(400, "bad_request", TOLD_SWITCH_SHAPE)
        api.permissions.set_every_shell_command(body["on"])
        api.announce(noticed.SETTINGS)
        self._json(200, {"every_shell_command":
                         api.permissions.every_shell_command()})

    def _pace_bubbles(self, api: ApiServer) -> None:
        """PUT /api/paced-bubbles: pause between a reply's messages, or not.

        Takes {"on": true or false}, the user's choice, which every device
        shows. Announces "settings", at which an open App reads the names
        again, and returns {"paced_bubbles": <the same>}."""
        body = self._body()
        if body is None:
            return
        if not _switched(body):
            return self._refuse(400, "bad_request", TOLD_SWITCH_SHAPE)
        api.pace_bubbles(body["on"])
        api.announce(noticed.SETTINGS)
        self._json(200, {"paced_bubbles": api.paced_bubbles()})

    def _change_connections(self, api: ApiServer, path: str,
                            ident: str | None) -> None:
        """Add, copy or remove a server, or turn the connectors on or off.

          POST /api/connections           {"name", "command", "args",
                                          "env"} for a local program,
                                          args a list of strings and env
                                          an object of strings, each
                                          optional; or {"name", "url"}.
                                          Appended to the list.
          POST /api/found-connections     {"name"}: copies an offered
                                          server's whole entry, its
                                          environment variables included
          DELETE /api/connections/<name>  404 "unknown_connection" if no
                                          server has the name
          PUT /api/account-connectors     {"on": true or false}, the
                                          user's choice

        Each write announces "settings" and returns what GET
        /api/connections returns. It holds from the agent's next message,
        whose run reads the list and the choice as it starts. A
        ConnectionRefused answers with its kind, the "field" it is about,
        if any, and one sentence that holds nothing of the input: 409
        "name_taken", 404 "not_offered", otherwise 400. A body of another
        shape is 400 "bad_request"."""
        connections = api.connections
        if path == CONNECTION:
            name = _decoded(ident or "")
            if name is None or not connections.remove(name):
                return self._refuse(404, "unknown_connection",
                                    "No connection has that name now.")
        else:
            body = self._body()
            if body is None:
                return
            try:
                if path == ACCOUNT_CONNECTORS:
                    if not _switched(body):
                        return self._refuse(400, "bad_request",
                                            TOLD_SWITCH_SHAPE)
                    connections.set_connectors(body["on"])
                elif path == FOUND_CONNECTIONS:
                    if not _shaped(body, {"name"}):
                        return self._refuse(
                            400, "bad_request", "The body is a JSON object "
                            "with exactly name, a string.")
                    connections.copy(body["name"])
                elif isinstance(body, dict) and set(body) == {"name", "url"}:
                    connections.add_url(body["name"], body["url"])
                elif isinstance(body, dict) and \
                        {"name", "command"} <= set(body) <= \
                        {"name", "command", "args", "env"}:
                    connections.add_program(body["name"], body["command"],
                                            body.get("args", []),
                                            body.get("env", {}))
                else:
                    return self._refuse(400, "bad_request",
                                        TOLD_CONNECTION_SHAPE)
            except ConnectionRefused as refused:
                self._kind = refused.kind
                return self._json(
                    CONNECTION_STATUS.get(refused.kind, 400),
                    {"error": refused.kind, "message": str(refused),
                     **({"field": refused.field}
                        if refused.field is not None else {})})
        api.announce(noticed.SETTINGS)
        self._json(200, _connections(api))

    def _change_panel(self, api: ApiServer, ident: str) -> None:
        """PUT /api/dashboard/<id>: show, hide or resize one panel of the
        dashboard, its ID one segment, percent-encoded as UTF-8.

        Takes exactly one of {"shown": true or false} and {"size": <one of
        theophilus.panel_definitions's SIZES>}, the user's choice, which is
        kept until the user makes another. Two choices are two requests, so
        that neither is half kept. Announces "panels" and returns what
        GET /api/dashboard returns. Refusals keep nothing: 400
        "bad_request" for a body of another shape; 404 "unknown_panel" for
        an ID that no panel of the dashboard has at that moment; and 409
        "newer_version" while the choices kept are a newer version's. So
        does 500 "failed", for choices that cannot be read or written."""
        body = self._body()
        if body is None:
            return
        if isinstance(body, dict) and set(body) == {"shown"} and \
                isinstance(body["shown"], bool):
            change = api.dashboard.show
        elif isinstance(body, dict) and set(body) == {"size"} and \
                body["size"] in SIZES:
            change = api.dashboard.resize
        else:
            return self._refuse(400, "bad_request", TOLD_PANEL_SHAPE)
        panel, [chosen] = _decoded(ident), body.values()
        try:
            found = panel is not None and change(panel, chosen)
        except ChoiceRefused as refused:
            return self._refuse(409, refused.reason,
                                TOLD_CHOICE[refused.reason])
        if not found:
            return self._refuse(404, "unknown_panel",
                                "No panel has that ID now.")
        api.announce(noticed.PANELS)
        self._json(200, _dashboard(api))

    def _arrange_panels(self, api: ApiServer) -> None:
        """PUT /api/dashboard: put the dashboard's panels in the user's
        order.

        Takes {"order": [<panel ID>, ...]}, each ID once, which is kept
        until the user makes another. The panels it names come first, in its
        order, and every other follows in the default order. None named is
        the default order whole, whatever was kept before. Announces "panels" and returns
        what GET /api/dashboard returns. Refusals keep nothing, and are
        those of PUT /api/dashboard/<id>: 400 "bad_request" for a body of
        another shape or an ID twice; 404 "unknown_panel" for an ID that no
        panel of the dashboard has at that moment; 409 "newer_version"; and
        500 "failed"."""
        body = self._body()
        if body is None:
            return
        order = body.get("order") if isinstance(body, dict) else None
        if not isinstance(order, list) or set(body) != {"order"} or \
                not all(isinstance(panel, str) for panel in order) or \
                len(set(order)) != len(order):
            return self._refuse(400, "bad_request", "The body is a JSON "
                                "object with exactly order, a list of "
                                "panels' IDs, each once.")
        try:
            found = api.dashboard.arrange(order)
        except ChoiceRefused as refused:
            return self._refuse(409, refused.reason,
                                TOLD_CHOICE[refused.reason])
        if not found:
            return self._refuse(404, "unknown_panel",
                                "No panel has one of those IDs now.")
        api.announce(noticed.PANELS)
        self._json(200, _dashboard(api))

    def _choose_model(self, api: ApiServer) -> None:
        """PUT /api/models: set a role's model.

        Takes {"role": <one of ROLES>, "model": <a choice's name> or null},
        null meaning "Default". Saves it through User settings and returns
        what GET /api/models returns. A run already begun keeps its model,
        and the role's next run reads the new one as it starts. Refusals
        save nothing: 400 "bad_request" for another shape or role, and 400
        "unknown_model" for a model not among the role's choices.

        If the provider then refuses the model, a sent message or the first
        words end with a "model_unavailable" error that names it, and the
        user's choice is kept."""
        body = self._body()
        if body is None:
            return
        if not isinstance(body, dict) or set(body) != {"role", "model"} or \
                body["role"] not in ROLES or \
                not (body["model"] is None or isinstance(body["model"], str)):
            return self._refuse(400, "bad_request", TOLD_MODEL_SHAPE)
        role, model = body["role"], body["model"]
        if model not in {choice.name for choice in
                         api.model_choices[role]()}:
            return self._refuse(400, "unknown_model",
                                "That model is not one of the choices for "
                                "this role.")
        api.choose_model(role, model)
        api.announce(noticed.SETTINGS)
        self._json(200, _models(api))

    def _retry(self, api: ApiServer, ident: str) -> None:
        """POST /api/unsaved-sessions/<id>/retry: retry a failed session.

        Takes {}. Makes every failed task of the session pending again,
        wakes the task runner and returns {"id": <session id>}. The session
        leaves the list, and returns to it if its work fails again. Only
        the user's press retries a session. A session not on the list at
        that moment is 404 "unknown_session", and nothing changes, so the
        second of two presses at once is refused unless the work failed
        again in between."""
        body = self._body()
        if body is None:
            return
        if body != {}:
            return self._refuse(400, "bad_request",
                                "The body is an empty JSON object, {}.")
        session = _session_id(ident)
        if session is None or not api.retry_consolidation(session):
            return self._refuse(404, "unknown_session",
                                "No failed memory update has that ID now.")
        api.announce(noticed.MEMORY)
        self._json(200, {"id": session})

    def _app_file(self, folder: Path, method: str) -> None:
        """Send the App file a path names, for GET or HEAD; else 405.

        app_file resolves the path; a path it rejects is 404, and a folder
        is never listed. Content-Type comes from APP_FILE_TYPES, and every
        file carries APP_FILE_HEADERS. index.html also carries
        APP_PAGE_POLICY and Cache-Control: no-cache. A file under assets/,
        whose name changes with its contents, is IMMUTABLE. Any other
        file, such as the manifest and the icons, is no-cache."""
        if method not in APP_FILE_METHODS:
            return self._refuse(
                405, "method_not_allowed",
                f"A file of the App takes {' and '.join(APP_FILE_METHODS)} "
                f"alone.", {"Allow": ", ".join(APP_FILE_METHODS)})
        found = app_file(folder, self.path)
        data = None if found is None else _read_file(found)
        if data is None:
            return self._refuse(404, "not_found", "There is no such file.")
        headers = {"Content-Type": APP_FILE_TYPES[found.suffix],
                   **APP_FILE_HEADERS}
        if found.suffix == ".html":
            headers["Cache-Control"] = REVALIDATE
            headers["Content-Security-Policy"] = APP_PAGE_POLICY
        elif _under_assets(folder, found):
            headers["Cache-Control"] = IMMUTABLE
        else:
            headers["Cache-Control"] = REVALIDATE
        try:
            self.send_response(200)
            for name, value in headers.items():
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if method != "HEAD":
                self.wfile.write(data)
        except OSError:
            # The caller has gone.
            pass

    def _confirm_names(self, api: ApiServer) -> None:
        """PUT /api/names: confirm the two names through Naming.

        Takes {"agent", "user"}, each a string. The names are permanent:
        once both are confirmed, other names that Naming would take, after
        Naming's trimming, are 409 "names_confirmed" and change nothing.
        The same names again answer as before, and names Naming refuses
        are refused as usual. One confirmation is taken at a time, so of
        two at once, as from two devices at the first start, the first
        wins; the App then reads the names that stand.

        A refusal is 400 "names_refused" or 409 "name_taken". One about a
        single name carries "field", "agent" or "user"; one about neither,
        such as two names the memory holds for one entity, has none. The
        message is always Naming's, never the memory's, which names an
        entity by its ID. A refusal that did not come from Naming gets
        NAMES_REFUSED."""
        body = self._body()
        if body is None:
            return
        if not _shaped(body, {"agent", "user"}):
            return self._refuse(400, "bad_request", "The body is a JSON "
                                "object with exactly agent and user, each "
                                "a string.")
        with api.naming_lock:
            try:
                # Raises NamesConfirmed for valid names other than those
                # confirmed.
                confirmable(Parties(agent=body["agent"], user=body["user"]),
                            api.names)
                api.naming(Parties(agent=body["agent"], user=body["user"]))
            except NamesConfirmed:
                return self._refuse(409, "names_confirmed",
                                    TOLD_NAMES_CONFIRMED)
            except NameTaken as taken:
                # Never the memory's own words, which name an entity by
                # its ID.
                told = str(taken) if isinstance(taken, TakenName) \
                    else TAKEN[None]
                return self._refuse_name(409, "name_taken", told, taken)
            except (TypeError, ValueError) as refused:
                told = str(refused) if isinstance(refused, NameRefused) \
                    else NAMES_REFUSED
                return self._refuse_name(400, "names_refused", told, refused)
        # Start the agent's first words if they are due.
        api.first.start()
        self._json(200, _names(api))

    def _refuse_name(self, status: int, kind: str, message: str,
                     error: Exception) -> None:
        """Send a refusal of the names, with "field" when it is about one
        of them alone."""
        field = getattr(error, "field", None)
        self._json(status, {"error": kind, "message": message,
                            **({"field": field}
                               if field in ("agent", "user") else {})})

    def _messages(self, api: ApiServer) -> None:
        """GET /api/messages: the open session's messages.

        Returns {"session", "messages", "context_tokens", "context_window",
        "answering", "earlier", "first_words", "behind"}. Each message is
        {"id", "sender", "text", "time", "files", "ended"}: "files" its files
        in their order, each as POST /api/files gives one (see
        _receive_file), and empty when it has none; and "ended" how the run
        it belongs to was ended before it ended by itself, "stopped",
        "silent", "timed_out" or "server_stopped": on a reply, of the run it
        was kept of; on a message of the user's, of its latest run, where
        nothing was kept of that and the message has no reply since; and null
        on any other, and on each while the record is not filled.
        "earlier" is the first page of earlier
        messages (see _earlier_page), "answering" is described in _route,
        and "first_words" in _watch_first_words. With ?before=, returns an
        earlier page instead.

        The conversation is read from its own record, so it is given while
        the memory cannot be used, and refused with 503
        "conversation_unavailable" while the record cannot be. "behind" is
        null, or why the record lacks something that was recorded, a message
        or how a session's update stands, so that what is given lacks it
        too: "pending" while it is only yet to be added, and otherwise what
        refused it, in the word of a ConversationUnavailable's reason, as
        "disk_full". It is asked first: what the record takes meanwhile is
        announced, and read again. "message" and "session" are announced as
        it changes.

        context_tokens and context_window are the two numbers of the open
        session's last reply, or null when it has had none or its reply
        gave none. A reply that was ended before the agent gave them leaves
        those of the reply before it.
        They are held with the reply's conversation ID as soon
        as the Chat turn returns, before the permission events are drained.
        They are returned while that message is in the open session. So a
        reply is listed with the previous reply's numbers only between
        being recorded and the Chat turn returning. They are null after
        "Update now", which clears them, and once the open session is
        another.

        After a restart they are read back once from the log, by
        last_reply, at the first read that finds nothing held. The result,
        or that there was none, is then held as a reply's numbers are; a
        reply held or an "Update now" made during the read wins. They are
        null with no log, and for an entry the log did not keep. They are
        null for a log that cannot be read too, which is tried again at the
        next read. The read is answered as usual in each case. The two are
        held and read as one pair, so a reader never mixes the numbers of
        two replies. The dashboard's panel of them has them from the same
        place, by read_context."""
        cursors = [value for name, value in parse_qsl(
            urlsplit(self.path).query, keep_blank_values=True)
            if name == "before"]
        if cursors:
            return self._earlier_page(api, cursors)
        behind = api.behind()
        session, messages, (tokens, window), _ = api.read_open_session()
        self._json(200, {
            "session": session,
            "messages": [_shown(message) for message in messages],
            "context_tokens": tokens, "context_window": window,
            "answering": api.answering,
            "earlier": first_page(api, messages),
            # With no message: start the first words if due, and say
            # whether they are being written.
            "first_words": not messages and api.first.start(),
            "behind": behind})

    def _earlier_page(self, api: ApiServer, cursors: list[str]) -> None:
        """GET /api/messages?before=<cursor>: the page before a cursor.

        Returns a page in the shape of "earlier" in GET /api/messages:

          messages  up to EARLIER_PAGE messages before the oldest of the
                    open session's, or the newest with no session open,
                    newest first, each {"session", "sender", "text",
                    "time", "id", "files", "ended"}. "id" is the conversation
                    ID of a user's message, for matching only, and null for
                    the agent's; "files" and "ended" are as GET /api/messages
                    gives them.
          sessions  for each session on the page, {"consolidation",
                    "wrapped_up_at", "wrapped_up_by"}, described below
          before    the cursor of the next older page, or null when no
                    message is older

        "consolidation" is the memory's state at the time of the read,
        never the server's own: "pending" while a task is pending or
        running, "done" once every task is done, "failed", or null before
        the wrap-up has begun. "wrapped_up_at" is when the consolidation
        began, in ISO 8601 with its offset, as the memory has it. It is
        null before the wrap-up and where the memory cannot tell, except
        that a failed session has the time GET /api/unsaved-sessions lists.
        "wrapped_up_by" is "user" or "schedule", as the memory keeps it
        with the session; null before the wrap-up or where the memory kept
        no one. It is never inferred from the time.

        A cursor is "<count>:<conversation id>": the oldest message shown
        that has a conversation ID, and how many shown messages are older
        than it, since a message without one cannot be named. Pages never
        skip or repeat a message, because whatever is recorded meanwhile
        is newer than every page. A cursor is not signed: one made by hand
        may skip messages or begin inside the open session, but reads only
        this conversation. A malformed cursor (a count outside 0 to
        CURSOR_SKIP), one whose conversation ID no message holds, or more
        than one before= is 400 "bad_request". Each page reads one message
        more than it returns, so "before" is null exactly when none is
        older. An earlier message is one of the open session's only where
        another session's lies between, as after an older memory was put
        back.
        "earlier" is null only after a run of more than CURSOR_SKIP
        messages without a conversation ID, which no conversation of
        version 1 holds."""
        parsed = _cursor(cursors[0]) if len(cursors) == 1 else None
        if parsed is None:
            return self._refuse(400, "bad_request", TOLD_CURSOR)
        try:
            page = earlier_page(api, *parsed)
        except UnknownCursor:
            return self._refuse(400, "bad_request", TOLD_CURSOR)
        self._json(200, page)

    def _new_session(self, api: ApiServer) -> None:
        """POST /api/new-session: wrap up the open session ("Update now").

        Takes {}. Returns {"wrapped_up": <session id>}, or {"wrapped_up":
        null} if no session is open; a session that holds no message is not
        open. Responds once the session is closed; consolidation continues
        in the background.

        Holds the turn lock while wrapping up, so a reply is never recorded
        in the next session. Responds 409 "busy" while a message or the
        first words are being answered. Responds 409 "wrapping_up" while
        another wrap-up holds the lock: another "Update now", or the
        Scheduler at the start of a day."""
        body = self._body()
        if body is None:
            return
        if body != {}:
            return self._refuse(400, "bad_request",
                                "The body is an empty JSON object, {}.")
        if not api.turn.acquire(blocking=False):
            if _wrapping(api):
                return self._refuse(409, "wrapping_up", TOLD_WRAPPING)
            return self._refuse(409, "busy", TOLD_UPDATE_BUSY)
        api.renewing.set()
        try:
            session = api.new_session()
            api.last_context.clear()
        finally:
            api.renewing.clear()
            api.turn.release()
        self._json(200, {"wrapped_up": session})

    def _send_message(self, api: ApiServer) -> None:
        """POST /api/messages: send a message, and stream its reply.

        Takes {"id", "text"}, each a string, and with them, where the
        message has any, "files", a list of one to MOST_FILES distinct
        strings, the IDs POST /api/files gave, and "quotes"; any other body
        is 400 "bad_request". With files, text may be empty or white space
        alone, and is kept as the empty text.

        "quotes" are the things of the dashboard's panels that the message
        answers or speaks of, a list of one to MOST_QUOTES objects of
        theophilus.quotes, no two of one panel and number: {"panel": <the
        panel's ID>, "number": <the thing's number there>, "revision": <the
        thing's own, as the user was shown it>}, each number a whole number
        from 1. A question of the work queue's needs its revision, as any
        thing that can be answered does; a thing that has none, or of a panel
        that hears no quotes, needs none, and one given is not read. Quotes
        of any other shape are the same 400. Those of the form never cost
        the user the message: it is recorded and sent as it came, a question
        quoted at the revision it still has is marked as answered, and the
        agent is told what is quoted, and which of it has changed since;
        one of a thing that is gone is passed over. A question so answered
        waits again where the message ends with no reply. The text holds the
        words of what is quoted, each line after "> " and its marks escaped
        as Markdown escapes them, for whoever reads the message: the server
        reads none of them, and GET /api/messages gives no quotes, so a
        message sent again brings its quotes again, and one that an App
        sends again after a reload, having kept none, has none.

        Responds with server-sent events: "recorded", {"sender", "time"},
        once the message is recorded, before the reply begins, so that the
        App knows that the server has it; "text" for each piece as it comes;
        "recorded" again, once the reply is recorded; then one
        "reply", {"text", "context_tokens", "context_window", "ended"}, or one
        "error", {"error", "message"}, with "reason" too for one refused as
        "conversation_unavailable", as a route is (see _route), since the
        conversation's record cannot take it and nothing is then written.
        Each "recorded" says who sent the message, "user" or "agent", and
        its time, as GET /api/messages gives them, so that a message has one
        time on every device. A message refused, or sent before and
        answered, has no "recorded", and neither has a reply with no words
        and no files, which is not recorded, nor a message stopped while it
        waits, which is recorded after its stream unless its recording is
        refused. In between:

          permission          a permission request starts to wait; the
                              request as GET /api/permissions lists it
          permission_settled  {"id", "answer", "by", "withdrawn"}: "by" is
                              "user" or "grant", and "withdrawn" is
                              "connection_closed", "run_ending",
                              "turn_ended", "stopping" or "timed_out", or
                              null
          file                a file the agent presented in this turn,
                              each time it presents one: the file object,
                              {"id", "name", "media_type", "bytes", "width",
                              "height", "direction"}, its direction
                              "presented", as the reply's files list it
                              once it is recorded; a path presented again
                              in the turn is not sent again

        A request that a grant saved by another answer covers is settled
        "allow", by "grant". Turning every-shell-command on or off settles
        nothing: it applies from the next message's run. The events come
        from Guardrails' thread, and every one queued is written before the
        reply. A stream that has gone withdraws nothing, since another
        device may answer. The files come from the file board, on a thread
        of the stream's own, as the permission events do, from the first
        presented to the last before the reply is written; one presented
        later reaches the reply through its record alone, and none comes
        after the reply. The "reply" event carries no files: the
        conversation's messages do.
        Only this stream is sent the words and the files: an App that
        joins the turn on another device, or after a reload, is told by
        GET /api/messages that the message is being answered, and reads
        the reply with its files once it is recorded, at the "message"
        notice. The permission events alone are also announced to every
        open App, since another device may answer. A quiet stream carries
        a comment every keep_alive seconds, so that a proxy does not close
        it; one may come before the message is recorded, and tells nothing
        of it.

        One message is answered at a time: another is refused at once with
        409 "busy", or "wrapping_up" while a wrap-up holds the turn. A
        message sent while the first words are being written waits for
        them (see _watch_first_words). The caller's going away stops nothing:
        the turn runs to its end and its reply is recorded. A reply that is
        ended before it is whole, by the user (see _stop_message), by a limit
        of its run or by the server's own stop, is a reply all the same: its
        "text" is all of it that was streamed, and its "ended" why it ended,
        "stopped", "silent", "timed_out" or "server_stopped", where a whole
        reply's is null. It is recorded where it has words or files, and else
        the message has no reply and can be sent again. Each of the context's
        two numbers is null where the agent was ended before it gave it, and
        those of the reply before then stand, unless both are there.
        A message refused for its form is refused with the
        refusal's kind, "invalid_character" for a text or ID that holds half
        of a surrogate pair and "message_refused" for any other rule. A
        message that names a file it cannot, by the memory's rule, is refused
        "unknown_file": one never received, forgotten, of the agent's,
        attached to another message, or, for a message sent again, not the one
        it was sent with at that place. Each is refused with 400, and nothing
        is submitted; after its stream has begun, as while it waits for the
        first words, it ends with an "error" of that kind. So a malformed body
        is refused first, then "busy" and "wrapping_up", and only then, inside
        the turn, these. One whose file cannot be kept, since the folder it
        lies in cannot be written to, ends with an "error" of the kind
        "file_not_kept", with nothing recorded or submitted."""
        body = self._body()
        if body is None:
            return
        if not _message_shaped(body):
            return self._refuse(400, "bad_request", "The body is a JSON "
                                "object with exactly id and text, each a "
                                "string, and files if it has any, a list "
                                f"of 1 to {file_types.MOST_FILES} distinct "
                                "file IDs, and quotes if it has any.")
        quotes = api.read_quotes(body["quotes"]) if "quotes" in body else ()
        if quotes is None:
            return self._refuse(400, "bad_request", WHAT_THEY_ARE)
        if _message_id(body["id"]):
            self._message_id = _unmarked(body["id"])
        events = _Events(self, api.keep_alive)
        stop = api.stops.hold(body["id"])
        try:
            self._answer_in_turn(api, body, quotes, events, stop)
        finally:
            api.stops.let_go(stop)

    def _answer_in_turn(self, api: ApiServer, body: dict[str, Any],
                        quotes: tuple[Quote, ...], events: "_Events",
                        stop: Stop) -> None:
        """Take the turn for a message, waiting for the first words where
        they are being written, and answer it; or refuse it; or, once it is
        stopped, end its stream and wait no longer."""
        answer = partial(self._answer_message, api, body, quotes, events,
                         stop)
        if not api.turn.acquire(blocking=False):
            writing = api.first.writing()
            if writing is None:
                if _wrapping(api):
                    return self._refuse(409, "wrapping_up", TOLD_WRAPPING)
                return self._refuse(409, "busy", TOLD["busy"])
            # The first words are being written: open the stream, wait for
            # them, then answer in the session they began.
            events.begin()
            if not _waited(api, writing, stop):
                events.end()
                if stop.cause is not None:
                    # Its run will not start, so its end is told now. What
                    # is left is to have it recorded, with how it was ended,
                    # as the Chat turn does: in the turn, whoever has it.
                    self._replied(events, Reply("", ended=Ending(
                        stop.cause, started=False)))
                    events.close()
                    return api.turn.leave(answer)
                self._kind = "busy"
                events.send("error", {"error": "busy",
                                      "message": TOLD["busy"]})
                return
        try:
            answer()
        finally:
            api.turn.release()

    def _answer_message(self, api: ApiServer, body: dict[str, Any],
                        quotes: tuple[Quote, ...], events: "_Events",
                        stop: Stop) -> None:
        """Answer a message, whose quotes are quotes and whose run stop
        ends, through the Chat turn; the caller holds the turn.

        Meanwhile GET /api/messages names the message in "answering", and
        each permission event of the turn is announced as it comes. Once the
        Chat turn returns, reply_ended is announced before the stream's last
        event."""
        if not events.started:
            events.headers[NOTICE_HEADER] = str(api.notices.number())
        api.answering = body["id"]
        # Each stops a watch begun, and nothing before it is.
        unwatch = unwatch_files = _not_watching
        try:
            try:
                unwatch = api.permissions.watch(
                    _announcing(api, events.permission))
                unwatch_files = api.board.watch(
                    body["id"], _recorded_failure(api, events.file))
                if not events.begun:
                    events.begin()
                # files and quotes are each passed only when the message
                # has any, so a Chat turn of before them is called as it
                # always was.
                reply = api.chat(body["text"], body["id"],
                                 on_text=events.text,
                                 recorded=events.recorded, stop=stop,
                                 **({"files": tuple(body["files"])}
                                    if "files" in body else {}),
                                 **({"quotes": quotes} if quotes else {}))
                # Hold the numbers before the permission events are drained,
                # so the reply, already recorded, is never listed with the
                # previous reply's numbers, unless it leaves those.
                if reply.context is not None:
                    api.last_context.hold(body["id"], *reply.context)
            finally:
                # Write the queued permission events and files before the
                # reply; each write may wait as long as any write of this
                # stream. Once unwatched, nothing is written after it.
                unwatch(drain=api.socket_timeout)
                unwatch_files(drain=api.socket_timeout)
                events.end()
                api.answering = None
                api.stops.let_go(stop)
                api.announce(noticed.REPLY_ENDED)
        except Exception as error:
            if isinstance(error, (MessageRefused, AttachmentRefused)):
                # Raised before anything is submitted. Once the stream has
                # begun, it is sent as an event. The memory's own words are
                # never sent.
                kind, told = (error.kind, str(error)) \
                    if isinstance(error, MessageRefused) else \
                    ("unknown_file", TOLD["unknown_file"])
                if not events.started:
                    return self._refuse(400, kind, told)
                self._kind = kind
                return events.send("error", {"error": kind,
                                             "message": told})
            kind = _kind_of(error)
            if kind == "failed":
                _failed(api, error)
            self._kind = kind
            events.send("error", _error_told(kind, error))
        else:
            self._replied(events, reply)

    def _replied(self, events: "_Events", reply: Reply) -> None:
        """End a message's stream with its reply, whole or ended."""
        self._kind = "reply"
        events.send("reply", {
            "text": reply.text, "context_tokens": reply.context_tokens,
            "context_window": reply.context_window,
            "ended": None if reply.ended is None else reply.ended.cause})

    def _stop_message(self, api: ApiServer, ident: str) -> None:
        """POST /api/messages/<id>/stop: stop the reply to a message, its ID
        one segment, percent-encoded as UTF-8, as GET /api/messages gives it
        in "answering". It names the message, so that a late press never
        stops the reply to the next one.

        Takes {}, and returns {"id", "stopping"} at once: 202 with true while
        the message is being answered, or waits for the first words to end,
        the same for every later request until its reply has ended; and 200
        with false for any other, one that has its reply and one the server
        never heard of alike, since what was asked for is so already. It
        stops once, however often it is asked.

        The end is told as every reply's is, by the stream, whose last event
        is then a "reply" that "ended" as "stopped", and by the notice
        "reply_ended"; and the turn is held until then. A reply that was
        whole by the time it was stopped is whole. A message that waits is
        ended at once, and is not answered. Unless its recording is refused,
        which its stream has ended too soon to say and the log alone says, it
        is recorded, with how it was ended, as the first words end and before
        any other message has the turn: from then on GET /api/messages gives
        it, and the notices are announced. The first words themselves are
        nobody's to stop: no message asked for them. A body of another shape,
        or an ID that no message can have, is 400 "bad_request"."""
        body = self._body()
        if body is None:
            return
        if body != {}:
            return self._refuse(400, "bad_request",
                                "The body is an empty JSON object, {}.")
        message = _message_of(ident)
        if message is None:
            return self._refuse(400, "bad_request", TOLD_MESSAGE_ID)
        stopping = api.stops.set(USER_STOPPED, message)
        if stopping:
            self._message_id = _unmarked(message)
        self._json(202 if stopping else 200,
                   {"id": message, "stopping": stopping})

    def _watch_first_words(self, api: ApiServer) -> None:
        """GET /api/first-words: stream the first words being written.

        Responds with server-sent events, to any number of watchers at once:

          text   what was written before the watcher came, as one piece,
                 then each piece as it comes
          reply  {"text", "context_tokens", "context_window"}, once the
                 words are recorded
          error  {"error", "message"}, when nothing was recorded and the
                 pieces are void. Kinds: "provider_unavailable",
                 "call_failed", "memory_unavailable", "nothing_said" for
                 an empty reply, "names_changed", "model_unavailable" and
                 "failed".
          none   {}, when no first words are being written as the watcher
                 comes, or the run recorded nothing and nothing failed

        The caller's going away stops nothing, and a quiet stream carries
        keep-alive comments, as a reply's does.

        First words are due when both names are confirmed and the memory
        holds no message. While they are due, the server starts them when
        the names are confirmed and when GET /api/messages finds no
        message. They run on a thread of their own, holding the turn, one
        run at a time, and never within FIRST_WORDS_PAUSE seconds of a
        failed run.
        Only the memory tells whether they were said; the server holds only
        the run in flight and the time of the last failure. They are
        recorded as the agent's message with the conversation ID
        "first_words", and their context numbers are held under that ID.

        "names_changed" ends a run when a name changed under it. Confirming
        the names again during a run answers as usual, and the words are
        then written again at once, with no pause, the turn still held and
        the names as they stand. The App, reading the messages again,
        watches the new run.

        A message sent meanwhile waits for each run, its stream open, and
        is then answered in the session they began. It ends with an "error"
        of kind "busy" if another message takes the turn in between, or if
        the first words take more than FIRST_WORDS_WAIT seconds in all. One
        that is stopped meanwhile, by the user or by the server's own stop,
        waits no longer, and ends at once with a "reply" of no words,
        "ended" as "stopped" (see _stop_message) or as "server_stopped".
        "Update now" during a run is 409 "busy"."""
        writing = api.first.writing()
        events = _Events(self, api.keep_alive)
        ended: tuple[str, dict[str, Any]] = ("none", {})
        events.begin()
        try:
            sent = 0
            while writing is not None and not events.gone:
                pieces, end = writing.after(sent, FIRST_WORDS_POLL)
                if pieces:
                    sent += len(pieces)
                    events.text("".join(pieces))
                if end is not None:
                    ended = end
                    break
        finally:
            events.end()
        event, data = ended
        self._kind = data["error"] if event == "error" else event
        events.send(event, data)

    def _watch_notices(self, api: ApiServer) -> None:
        """GET /api/notices: hold the stream of notices open.

        An open App holds this stream of server-sent events. A notice says
        only that something of a kind changed, never what: the App reads
        again what that kind touches. The stream begins with "open",
        {"notice": <the last notice's number>}, also sent in NOTICE_HEADER.
        Then, as each is announced, one "notice", {"notice": <number>,
        "kind": <kind>}, in order, each number one more than the last:

          message      a message recorded, the user's or the agent's, the
                       first words among them
          reply_begun  a reply begun, to a message or as the first words
          reply_ended  a reply ended, recorded or not. The turn is
                       released, so "answering" is null and
                       "first_words" false.
          permission   a permission request raised, answered or withdrawn
          session      a session wrapped up, by "Update now" or at the
                       start of a day
          names        the names confirmed, or the agent's photo set or
                       removed
          settings     a grant saved by "Always allow" or removed,
                       every-shell-command or the pause between a reply's
                       messages turned on or off, or a role's model chosen
          memory       a memory task's answer or failure recorded, or a
                       session retried
          servers      the MCP servers a message's run named as it
                       started kept, as GET /api/mcp-servers returns them
          subagents    a subagent of a message's run started, on another
                       step, or ended, as GET /api/subagents returns them
          outputs      a file under outputs/ deleted
          panels       a panel of the dashboard shown, hidden or given
                       another size, or the panels put in another order; or
                       what a service installed with Theophilus offers, or
                       what a panel of it holds, may have changed, or whether
                       it can be read
          queue        an item of the work queue added, changed or settled
                       by the agent, or answered by the user; or waiting
                       again, as the message that answered it had no reply

        A change is announced where it is made, once it is made, by the use
        case or by this server, so a read begun once its notice is heard
        holds it. A process's first board numbers from its creation time,
        in milliseconds since 1970, so a later process's numbers are higher.

        These are refused before anything is opened, so that no open stream
        is closed for a refused request. A Host not allowed is 421, and an
        Origin not allowed is 403, as for a write. A Sec-Fetch-Site that is
        present and is neither "same-origin" nor "none" is 403 too: a
        browser sends it for a page of another site, an <img> among them.

        At most notices.STREAMS streams are open at once; one opened past
        them closes the oldest. A stream more than notices.HELD notices
        behind is closed. A stream holds no lock that a turn or a wrap-up
        takes, and writes only on its own request's thread, so announcing
        never waits on it. It checks every NOTICE_POLL seconds whether its
        caller has gone. Every stream ends when the server stops, without
        delaying it. The request is recorded at the end, with kind "gone",
        "replaced" (past the limit), "behind" or "stopping"."""
        origin = self.headers.get("Origin")
        if origin is not None and not _origin_on(origin, api.hosts):
            return self._refuse(403, "origin_refused",
                                "A request from that origin is refused.")
        site = self.headers.get("Sec-Fetch-Site")
        if site is not None and site.strip().lower() not in OWN_SITE:
            return self._refuse(403, "origin_refused",
                                "A request from another site is refused.")
        listener = api.notices.listen()
        why = "gone"
        poll = min(NOTICE_POLL, api.keep_alive)
        try:
            self.send_response(200)
            self.send_header("Content-Type",
                             "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            # Ask a buffering proxy (nginx's header) to pass each notice on
            # at once.
            self.send_header("X-Accel-Buffering", "no")
            self.send_header(NOTICE_HEADER, str(listener.since))
            self.end_headers()
            self._event("open", {"notice": listener.since})
            quiet = time.monotonic()
            while True:
                got = listener.next(poll)
                if isinstance(got, tuple):
                    self._event("notice", {"notice": got[0], "kind": got[1]})
                    quiet = time.monotonic()
                elif isinstance(got, str):
                    why = got
                    break
                elif caller_gone(self.connection):
                    break
                elif time.monotonic() - quiet >= api.keep_alive:
                    self.wfile.write(b": keep-alive\n\n")
                    self.wfile.flush()
                    quiet = time.monotonic()
        except OSError:
            # The caller has gone.
            why = "gone"
        finally:
            api.notices.leave(listener)
        self._kind = why

    def _event(self, event: str, data: dict[str, Any]) -> None:
        """Writes one server-sent event."""
        self.wfile.write(
            f"event: {event}\ndata: {json.dumps(data)}\n\n".encode())
        self.wfile.flush()

    def _body(self) -> Any:
        """Read the body as JSON.

        Returns NULL for a JSON null, so that it fails every shape check,
        or None once a refusal has been sent."""
        try:
            body = json_body(self.headers, self.rfile, BODY_LIMIT)
        except BodyRefused as refused:
            kind, told = BODY_REFUSED[refused.reason]
            return self._refuse(refused.status, kind, told)
        return NULL if body is None else body

    def _refuse(self, status: int, kind: str, message: str,
                headers: dict[str, str] | None = None) -> None:
        self._kind = kind
        self._json(status, {"error": kind, "message": message}, headers)

    def _json(self, status: int, data: Any,
              headers: dict[str, str] | None = None) -> None:
        body = json.dumps(data).encode("utf-8")
        if status == 200 and self._reading:
            headers = {**self._reading, **(headers or {})}
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for name, value in (headers or {}).items():
                self.send_header(name, value)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)
        except OSError:
            # The caller has gone.
            pass

    # The agent's photo.

    def _send_photo(self, api: ApiServer) -> None:
        """GET or HEAD /api/agent-photo: the photo's bytes as kept.

        Content-Type is the type the bytes show, never one from the
        request. PHOTO_HEADERS keep a browser from running it as a page or
        a script, and other origins from showing it. Returns 304 when
        If-None-Match holds its ETag. Cache-Control is PHOTO_KEPT when ?v=
        is the current version, else REVALIDATE, so a changed photo shows
        at once and an unchanged one is not fetched again. With no photo
        kept, or one its check no longer takes, returns 404 "no_photo"."""
        photo = api.agent_photo.read().photo
        if photo is None:
            return self._refuse(404, "no_photo", TOLD_PHOTO["no_photo"])
        tag = f'"{photo.version}"'
        asked = [value for name, value in
                 parse_qsl(urlsplit(self.path).query) if name == "v"]
        headers = {"Content-Type": photo.type, **PHOTO_HEADERS, "ETag": tag,
                   "Cache-Control": PHOTO_KEPT if asked == [photo.version]
                   else REVALIDATE}
        held = self.headers.get("If-None-Match")
        fresh = held is not None and _tag_held(held, tag)
        try:
            self.send_response(304 if fresh else 200)
            for name, value in headers.items():
                self.send_header(name, value)
            if not fresh:
                self.send_header("Content-Length", str(len(photo.data)))
            self.end_headers()
            if not fresh and self.command != "HEAD":
                self.wfile.write(photo.data)
        except OSError:
            # The caller has gone.
            pass

    def _set_photo(self, api: ApiServer) -> None:
        """PUT /api/agent-photo: save the body's bytes as the photo.

        Returns {"photo": <version>}. Reads nothing of the request but its
        length: no name and no stated type. Before reading, refuses a body
        with no length with 411, and one of more than PHOTO_LIMIT bytes
        with 413 "too_large". Then refuses what the photo's check refuses,
        writing nothing:

          415 "not_a_photo"      not a JPEG, a PNG or a WebP by its first
                                 bytes, SVG and HTML among them
          400 "photo_unreadable" cannot be read whole as its type: cut
                                 short, or with data after its end
          400 "too_many_pixels"  wider or higher than 4,096 pixels"""
        try:
            raw = sized_body(self.headers, self.rfile, PHOTO_LIMIT)
        except BodyRefused as refused:
            kind, told = PHOTO_BODY_REFUSED[refused.reason]
            return self._refuse(refused.status, kind, told)
        try:
            photo = api.agent_photo.save(raw)
        except PhotoRefused as refused:
            status, kind = PHOTO_REFUSED.get(refused.reason,
                                             (400, "photo_unreadable"))
            return self._refuse(status, kind, TOLD_PHOTO[kind])
        api.announce(noticed.NAMES)
        self._json(200, {"photo": photo.version})

    def _remove_photo(self, api: ApiServer) -> None:
        """DELETE /api/agent-photo: remove the photo.

        Returns {"photo": null, "removed": <whether there was one>}."""
        removed = api.agent_photo.remove()
        if removed:
            api.announce(noticed.NAMES)
        self._json(200, {"photo": None, "removed": removed})

    # A message's files.

    def _receive_file(self, api: ApiServer) -> None:
        """POST /api/files: receive a file that a message will name.

        The body is the file's bytes, sent with its length, and its name is
        percent-encoded as UTF-8 in FILE_NAME. Nothing else of the request
        is read, no stated type among it. The file's type is decided from
        its bytes as they arrive (see theophilus.file_types), and it is
        stored through the Files port as they come, never held whole but
        for a picture's check. It is then recorded in the memory as a sent
        attachment no message names yet. Returns 201 with the file object,
        {"id", "name", "media_type", "bytes", "width", "height",
        "direction"}: id, 16 hexadecimal digits, by which a message names
        it; name as given; media_type as its bytes were found; bytes its
        size; width and height a picture's, and null for any other file;
        and direction "sent".

        Before anything is read, a body with no length is 411
        "length_required", a length that is not a number 400
        "bad_request", and one over MOST_BYTES 413 "too_large". Then,
        storing nothing, and once the rest of the body is read and dropped:

          400 "bad_name"          a name missing, sent twice, not
                                  percent-encoded UTF-8, empty, over 255
                                  characters, or holding a control
                                  character (C0, DEL or C1), / or \\
          413 "too_large"         a picture over PICTURE_BYTES
          415 "unsupported_type"  neither a picture, a PDF nor text
          422 "unreadable"        a picture that cannot be read whole
          422 "too_many_pixels"   a picture with a side over PICTURE_SIDE

        A body that stops arriving is 408, and one shorter than its length
        400, as for every body. A file that cannot be recorded is not kept,
        and is refused with 503, as the memory or the conversation is
        unavailable. The Origin rule of every write applies. The
        log keeps the request by its route, and the file received, by its
        media type, its size and its pixels, never by its name."""
        if api.files is None:
            return self._refuse(404, "not_found", "There is no such route.")
        try:
            body = streamed_body(self.headers, self.rfile,
                                 file_types.MOST_BYTES)
        except BodyRefused as refused:
            kind, told = FILE_BODY_REFUSED[refused.reason]
            return self._refuse(refused.status, kind, told)
        try:
            try:
                held = self._kept_file(api, body)
            finally:
                body.drain()
        except FileRefused as refused:
            status, told = FILE_REFUSED[refused.kind]
            return self._refuse(status, refused.kind, told)
        except BodyRefused as refused:
            kind, told = FILE_BODY_REFUSED[refused.reason]
            return self._refuse(refused.status, kind, told)
        _record(api, "file_received", "info",
                {"media_type": held.media_type, "bytes": held.bytes,
                 "width": held.width, "height": held.height})
        self._json(201, file_shown(held))

    def _kept_file(self, api: ApiServer, body: StreamedBody) -> Attachment:
        """Store a file's body as it arrives, checking it, and record it.

        Raises FileRefused or BodyRefused, storing nothing. A file that is
        not recorded is removed, and what refused it is raised, whatever
        the removal does."""
        name = _file_name(self.headers)
        if name is None:
            raise FileRefused(file_types.BAD_NAME)
        pieces = iter(body)
        first = next(pieces, b"")
        checking = Checking(name, first)

        def checked() -> Iterator[bytes]:
            # Each piece is checked before it is written, and the file
            # whole before it is moved to its name.
            for piece in itertools.chain((first,), pieces):
                checking.feed(piece)
                yield piece
            checking.end()

        when = api.clock()
        id = new_id()
        path = api.files.store(checked(), id, checking.extension, when.date())
        found = checking.found
        try:
            return api.record_attachment(Attachment(
                id, "sent", path, name, found.media_type, found.bytes, when,
                width=found.width, height=found.height))
        except BaseException:
            # The proxy logs a removal that fails; the refusal is what the
            # caller is told.
            with contextlib.suppress(Exception):
                api.files.remove(path)
            raise

    def _send_file(self, api: ApiServer, ident: str) -> None:
        """GET /api/files/<id>: a message's file, its bytes as they lie.

        Content-Type is the media type recorded, never one from the
        request: a picture's own, under PHOTO_POLICY; a PDF as
        application/pdf under PDF_POLICY alone, framed by nothing and not
        sandboxed, since a sandbox can stop a browser's own viewer; and
        every text as text/plain; charset=utf-8, under PHOTO_POLICY. Every answer carries X-Content-Type-Options
        nosniff, Cross-Origin-Resource-Policy same-origin and
        Referrer-Policy no-referrer, as the photo does, and
        Content-Disposition inline, with the file's name as
        filename*=UTF-8'' in RFC 5987's percent-encoding; a 200, its
        Content-Length. A sent file is SENT_KEPT. A presented one, which
        the agent may change, is PRESENTED_KEPT, with an ETag of its size
        and its modification time in nanoseconds, quoted, and 304 when
        If-None-Match holds it.

        404 "not_found" for an ID no attachment has; 410 "gone" when its
        file is missing, or no longer a regular file inside the Workspace.
        GET alone: any other method is 405, HEAD among them. The log keeps
        the route by its template, never the ID."""
        if api.files is None:
            return self._refuse(404, "not_found", "There is no such route.")
        held = api.attachment(ident) if is_id(ident) else None
        if held is None:
            return self._refuse(404, "not_found", TOLD_FILE["not_found"])
        opened = api.files.open(held.path)
        if opened is None:
            return self._refuse(410, "gone", TOLD_FILE["gone"])
        self._serve_file(opened, held.name, held.media_type,
                         sent=held.direction == "sent")

    def _serve_file(self, opened: Opened, name: str, media_type: str, *,
                    sent: bool) -> None:
        """Serve an opened file's bytes, from its stream's start, as
        _send_file says of a sent file, or, when it is not sent, of a
        presented one; and close it."""
        with opened.stream as stream:
            served, policy = _served_as(media_type)
            headers = {"Content-Type": served, **PHOTO_HEADERS,
                       "Content-Security-Policy": policy,
                       "Content-Disposition": "inline; filename*=UTF-8''" +
                       quote(name, safe="!")}
            fresh = False
            if sent:
                headers["Cache-Control"] = SENT_KEPT
            else:
                tag = f'"{opened.bytes}-{opened.changed}"'
                headers.update({"Cache-Control": PRESENTED_KEPT,
                                "ETag": tag})
                asked = self.headers.get("If-None-Match")
                fresh = asked is not None and _tag_held(asked, tag)
            try:
                self.send_response(304 if fresh else 200)
                for header, value in headers.items():
                    self.send_header(header, value)
                if not fresh:
                    self.send_header("Content-Length", str(opened.bytes))
                self.end_headers()
                left = 0 if fresh else opened.bytes
                while left > 0:
                    piece = stream.read(min(PIECE, left))
                    if not piece:
                        break
                    self.wfile.write(piece)
                    left -= len(piece)
            except OSError:
                # The caller has gone.
                pass

    def _outputs(self, api: ApiServer) -> None:
        """GET /api/outputs: the files under outputs/ in the Workspace, a
        page at a time, read through the Files port alone: no model, no
        provider and no memory, and nothing recorded.

        Returns {"files", "before"}: at most OUTPUTS_PAGE files, newest
        first by when each was last changed, then by ID, each {"id",
        "name", "media_type", "bytes", "width", "height", "direction",
        "folder", "changed", "cursor", "refused"} (theophilus.outputs,
        Outputs), its bytes at GET /api/outputs/<path>, by its folder
        and its name; and "before", the cursor of the page's last file, or
        null when none is left after it. With ?before=<cursor>, the page
        after that cursor. A folder outputs/ that does not exist yet, or is
        a link, lists none; no link under it is followed; and a file or a
        folder whose name begins with a dot is left out.

        400 "bad_request" for a cursor not of the form a page gives, or
        given twice; 404, as an unknown route is, for a server that keeps
        no files. GET alone."""
        if api.outputs is None:
            return self._refuse(404, "not_found", "There is no such route.")
        cursors = [value for key, value in parse_qsl(
            urlsplit(self.path).query, keep_blank_values=True)
            if key == "before"]
        if len(cursors) > 1:
            return self._refuse(400, "bad_request", TOLD_OUTPUTS_CURSOR)
        try:
            page = api.outputs.page(cursors[0] if cursors else None)
        except UnknownPage:
            return self._refuse(400, "bad_request", TOLD_OUTPUTS_CURSOR)
        self._json(200, page)

    def _send_output(self, api: ApiServer, ident: str) -> None:
        """GET /api/outputs/<path>: the bytes of the file at path under
        outputs/, the path one segment, percent-encoded as UTF-8, its parts
        joined by "/", none empty or beginning with a dot. It is opened through the Files port alone, by the
        rule the list, a deletion and the allowance of a write there keep,
        and served as GET /api/files/<id> serves a presented file, its type
        found from its bytes (theophilus.outputs). A query is accepted and
        ignored: the App writes the file's version there, so that a browser
        keeps no version for another's.

        A file its bytes refuse is refused as POST /api/files refuses one:
        400 "bad_name", 413 "too_large", 415 "unsupported_type" or 422
        "unreadable" or "too_many_pixels".

          400 "bad_request"  a path not of that form
          400 "not_a_file"   a folder, a link, anything but a regular file,
                             or a file whose real path lies elsewhere
          410 "gone"         nothing there
          500 "not_read"     a file that cannot be read

        404, as an unknown route is, for a server that keeps no files."""
        if api.outputs is None:
            return self._refuse(404, "not_found", "There is no such route.")
        path = _output_path(ident)
        if path is None:
            return self._refuse_output("bad_request")
        found = api.outputs.open(path)
        if isinstance(found, str):
            return self._refuse_output(found)
        opened, kind, name = found
        self._serve_file(opened, name, kind.media_type, sent=False)

    def _delete_output(self, api: ApiServer, ident: str) -> None:
        """DELETE /api/outputs/<path>: delete the file at path under
        outputs/, the path as GET takes it. It is removed through the Files
        port alone, for good, with no Trash, by the rule the list and the
        allowance of a write there keep: a regular file whose real path
        lies under outputs/ in the Workspace, and nothing else. A folder it
        leaves empty is left. The agent is told nothing, and the memory
        records nothing.

        Returns {"deleted": <its path under outputs/>}, announces
        "outputs", and logs api_server · output_deleted with the file's
        path in the Workspace, outputs/ and its path there, and nothing of
        its content. The Origin rule of every write applies.

          400 "bad_request"  a path not of that form
          400 "not_a_file"   a folder, a link, anything but a regular file,
                             or a file whose real path lies elsewhere
          410 "gone"         nothing there, as for a file already deleted
          500 "not_removed"  a file that could not be removed

        404, as an unknown route is, for a server that keeps no files."""
        if api.files is None:
            return self._refuse(404, "not_found", "There is no such route.")
        path = _output_path(ident)
        if path is None:
            return self._refuse_output("bad_request")
        try:
            outcome = api.files.remove_output(path)
        except OSError:
            return self._refuse_output("not_removed")
        if outcome != REMOVED:
            return self._refuse_output(outcome)
        _record(api, "output_deleted", "info",
                {"path": bounded(path, PATH_LENGTH)})
        api.announce(noticed.OUTPUTS)
        self._json(200, {"deleted": path.removeprefix(f"{OUTPUTS}/")})

    def _refuse_output(self, kind: str) -> None:
        """Refuse a request for one file under outputs/, by its kind."""
        status, told = OUTPUT_REFUSED[kind]
        self._refuse(status, kind, told)

    def log_request(self, code: Any = "-", size: Any = "-") -> None:
        # Requests are recorded by _record instead.
        pass

    def log_message(self, format: str, *args: Any) -> None:
        # Silenced: the standard library's lines would write what the
        # caller sent to standard error.
        pass


# The handler of each route and method, called with the request's
# handler, the server and the path's ID, or None. The order sets the order
# of each route's methods in a 405 and its Allow header.
Route = Callable[[_Handler, ApiServer, Any], None]
HANDLERS: dict[tuple[str, str], Route] = {
    (NAMES, "GET"): lambda handler, api, ident:
        handler._json(200, _names(api)),
    (NAMES, "PUT"): lambda handler, api, ident:
        handler._confirm_names(api),
    (MESSAGES, "GET"): lambda handler, api, ident: handler._messages(api),
    (MESSAGES, "POST"): lambda handler, api, ident:
        handler._send_message(api),
    (STOP, "POST"): lambda handler, api, ident:
        handler._stop_message(api, ident),
    (USAGE, "GET"): lambda handler, api, ident:
        handler._json(200, _usage(api)),
    (NEW_SESSION, "POST"): lambda handler, api, ident:
        handler._new_session(api),
    (PERMISSIONS, "GET"): lambda handler, api, ident:
        handler._json(200, _permissions(api)),
    (PERMISSION, "POST"): lambda handler, api, ident:
        handler._answer(api, ident),
    (GRANTS, "GET"): lambda handler, api, ident:
        handler._json(200, _grants(api)),
    (GRANT, "DELETE"): lambda handler, api, ident:
        handler._remove_grant(api, ident),
    (EVERY_SHELL_COMMAND, "PUT"): lambda handler, api, ident:
        handler._every_shell_command(api),
    (PACED_BUBBLES, "PUT"): lambda handler, api, ident:
        handler._pace_bubbles(api),
    (UNSAVED_SESSIONS, "GET"): lambda handler, api, ident:
        handler._json(200, _unsaved_sessions(api)),
    (RETRY, "POST"): lambda handler, api, ident: handler._retry(api, ident),
    (FIRST_WORDS_ROUTE, "GET"): lambda handler, api, ident:
        handler._watch_first_words(api),
    (MODELS, "GET"): lambda handler, api, ident:
        handler._json(200, _models(api)),
    (MODELS, "PUT"): lambda handler, api, ident: handler._choose_model(api),
    (NOTICES, "GET"): lambda handler, api, ident:
        handler._watch_notices(api),
    (MEMORY, "GET"): lambda handler, api, ident:
        handler._json(200, _memory(api)),
    (MCP_SERVERS, "GET"): lambda handler, api, ident:
        handler._json(200, _mcp_servers(api)),
    (SUBAGENTS, "GET"): lambda handler, api, ident:
        handler._json(200, _subagents(api)),
    (CONNECTIONS, "GET"): lambda handler, api, ident:
        handler._json(200, _connections(api)),
    (CONNECTIONS, "POST"): lambda handler, api, ident:
        handler._change_connections(api, CONNECTIONS, ident),
    (CONNECTION, "DELETE"): lambda handler, api, ident:
        handler._change_connections(api, CONNECTION, ident),
    (FOUND_CONNECTIONS, "POST"): lambda handler, api, ident:
        handler._change_connections(api, FOUND_CONNECTIONS, ident),
    (ACCOUNT_CONNECTORS, "PUT"): lambda handler, api, ident:
        handler._change_connections(api, ACCOUNT_CONNECTORS, ident),
    (DASHBOARD, "GET"): lambda handler, api, ident:
        handler._json(200, _dashboard(api)),
    (DASHBOARD, "PUT"): lambda handler, api, ident:
        handler._arrange_panels(api),
    (PANEL, "PUT"): lambda handler, api, ident:
        handler._change_panel(api, ident),
    (LOG, "GET"): lambda handler, api, ident:
        handler._read_log(partial(handler._log_page, api)),
    (LOG, "HEAD"): lambda handler, api, ident:
        handler._read_log(partial(handler._log_page, api)),
    (LOG_MESSAGE, "GET"): lambda handler, api, ident:
        handler._read_log(partial(handler._log_message, api, ident)),
    (LOG_MESSAGE, "HEAD"): lambda handler, api, ident:
        handler._read_log(partial(handler._log_message, api, ident)),
    # The agent's photo. agent_photo's check of the bytes is the only one.
    # Its version, 32 hexadecimal digits that change with the bytes, is its
    # ETag and the "photo" member of GET /api/names and GET
    # /api/permissions. No JSON answer and no log entry holds the bytes.
    (AGENT_PHOTO, "GET"): lambda handler, api, ident:
        handler._send_photo(api),
    (AGENT_PHOTO, "HEAD"): lambda handler, api, ident:
        handler._send_photo(api),
    (AGENT_PHOTO, "PUT"): lambda handler, api, ident:
        handler._set_photo(api),
    (AGENT_PHOTO, "DELETE"): lambda handler, api, ident:
        handler._remove_photo(api),
    # A message's files. Their type is decided from their bytes alone, and
    # their bytes reach no JSON answer and no log entry.
    (FILES, "POST"): lambda handler, api, ident: handler._receive_file(api),
    (FILE, "GET"): lambda handler, api, ident:
        handler._send_file(api, ident),
    # The files under outputs/, listed, served and deleted from the
    # Workspace alone.
    (OUTPUTS_ROUTE, "GET"): lambda handler, api, ident: handler._outputs(api),
    (OUTPUT_ROUTE, "GET"): lambda handler, api, ident:
        handler._send_output(api, ident),
    (OUTPUT_ROUTE, "DELETE"): lambda handler, api, ident:
        handler._delete_output(api, ident),
}

# The methods each route takes, in order, read from HANDLERS.
ROUTES = {path: tuple(method for each, method in HANDLERS if each == path)
          for path, _ in HANDLERS}


class _LastContext:
    """The context numbers of the last reply, held in the process.

    Holds (conversation_id, tokens, window) as one tuple, set and read
    under a lock, so a reader always has both numbers of one reply, and the
    ID of the message it replied to, or its own for the first words. Until
    a reply is held or clear is called, read may call recall once to read
    them back from the log. A hold or a clear made while recall runs wins.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._held: tuple[str, int | None, int | None] | None = None
        # True once a reply is held, clear is called, or the log has been
        # read back.
        self._known = False

    @property
    def known(self) -> bool:
        """Whether read has no more use for a recall."""
        return self._known

    def hold(self, conversation_id: str, tokens: int | None,
             window: int | None) -> None:
        with self._lock:
            self._held = (conversation_id, tokens, window)
            self._known = True

    def clear(self) -> None:
        with self._lock:
            self._held = None
            self._known = True

    def read(self, recall: Callable[[], tuple[str, int | None, int | None]
                                    | None] | None = None
             ) -> tuple[str, int | None, int | None] | None:
        """Return the tuple held, or None. Whether its message is in the open
        session is for whoever asks to see.

        If nothing is known yet and recall is given, it is called: it
        returns the tuple as the log keeps it, or None. LogUnavailable from
        it leaves recall to be tried at the next read; any other exception
        counts as None."""
        with self._lock:
            held, known = self._held, self._known
        if not known and recall is not None:
            held = self._recalled(recall)
        return held

    def _recalled(self, recall: Callable[[], tuple[str, int | None,
                                                   int | None] | None]
                  ) -> tuple[str, int | None, int | None] | None:
        """Call recall and hold its result, unless a hold or clear came first.

        The log is read outside the lock, so it never delays a reply being
        held."""
        try:
            found = recall()
        except LogUnavailable:
            with self._lock:
                return self._held
        except Exception:
            found = None
        with self._lock:
            if not self._known:
                self._held, self._known = found, True
            return self._held


class _Stops:
    """The Stop of each message that is being answered or waits for the
    first words, by its conversation ID.

    One is there from the moment the message's request is read until its
    reply has ended. A message sent twice may have two of them for a while,
    as where it waits for the first words, and they are set together."""

    def __init__(self) -> None:
        self._changed = threading.Condition()
        self._held: dict[Stop, str] = {}

    def hold(self, message: str) -> Stop:
        """Make the Stop of a message whose request was just read."""
        stop = Stop()
        with self._changed:
            self._held[stop] = message
        return stop

    def let_go(self, stop: Stop) -> None:
        """Forget stop, whose message has its end. A second time does
        nothing."""
        with self._changed:
            self._held.pop(stop, None)
            self._changed.notify_all()

    def wait(self, timeout: float) -> None:
        """Wait at most timeout seconds until there is none."""
        with self._changed:
            self._changed.wait_for(lambda: not self._held, timeout)

    def set(self, cause: str, message: str | None = None) -> bool:
        """Set every Stop of message to cause, or every one there is where
        message is None. Returns whether there was any."""
        with self._changed:
            found = [stop for stop, held in self._held.items()
                     if message is None or held == message]
        for stop in found:
            stop.set(cause)
        return bool(found)


class _Events:
    """The server-sent events of one message's reply.

    The response's headers go out with the first event or keep-alive
    comment, and ask a proxy in between to hold nothing back. Between begin
    and end, a keep-alive comment is sent whenever keep_alive seconds pass
    without a write. Once the caller has gone, events are dropped and
    nothing is raised, so the turn runs to its end. An event that is not
    serialisable as JSON raises."""

    def __init__(self, handler: _Handler, keep_alive: float) -> None:
        self.handler = handler
        self.keep_alive = keep_alive
        self.started = False
        self.gone = False
        self._lock = threading.Lock()
        self._last = time.monotonic()
        self._done = threading.Event()
        self._thread: threading.Thread | None = None
        # Extra response headers, besides those of every event stream.
        self.headers: dict[str, str] = {}

    @property
    def begun(self) -> bool:
        """Whether begin has been called."""
        return self._thread is not None

    def begin(self) -> None:
        self._thread = threading.Thread(target=self._keep_alive,
                                        name="keep-alive", daemon=True)
        self._thread.start()

    def end(self) -> None:
        self._done.set()
        if self._thread is not None:
            self._thread.join()

    def close(self) -> None:
        """Drop every event from now on: the stream has said its last."""
        with self._lock:
            self.gone = True

    def recorded(self, message: Message) -> None:
        """Send "recorded" for a message of the turn that is recorded: who
        sent it, and its time, as GET /api/messages gives them."""
        shown = _shown(message)
        self.send("recorded", {"sender": shown["sender"],
                               "time": shown["time"]})

    def text(self, piece: str) -> None:
        self.send("text", {"text": piece})

    def permission(self, event: Waiting | Settled) -> None:
        """Send "permission" for a waiting request, or "permission_settled"
        for one settled or withdrawn."""
        if isinstance(event, Waiting):
            self.send("permission", _waiting(event))
        else:
            self.send("permission_settled", {"id": event.id,
                                             "answer": event.answer,
                                             "by": event.by,
                                             "withdrawn": event.withdrawn})

    def file(self, attachment: Attachment) -> None:
        """Send "file" for a file presented in the turn: its file object."""
        self.send("file", file_shown(attachment))

    def send(self, event: str, data: dict[str, Any]) -> None:
        line = f"event: {event}\ndata: {json.dumps(data)}\n\n".encode()
        with self._lock:
            self._write(line)

    def _keep_alive(self) -> None:
        while True:
            with self._lock:
                due = self._last + self.keep_alive
            if self._done.wait(max(0.0, due - time.monotonic())):
                return
            with self._lock:
                if time.monotonic() >= self._last + self.keep_alive:
                    self._write(b": keep-alive\n\n")

    def _write(self, chunk: bytes) -> None:
        """Write chunk, sending the response's headers first if they are
        not sent yet. Called with the lock held."""
        self._last = time.monotonic()
        if self.gone:
            return
        handler = self.handler
        try:
            if not self.started:
                self.started = True
                handler.send_response(200)
                handler.send_header("Content-Type",
                                    "text/event-stream; charset=utf-8")
                handler.send_header("Cache-Control", "no-store")
                handler.send_header("X-Accel-Buffering", "no")
                for name, value in self.headers.items():
                    handler.send_header(name, value)
                handler.end_headers()
            handler.wfile.write(chunk)
            handler.wfile.flush()
        except OSError:
            self.gone = True


def _announcing(api: ApiServer, watcher: Callable[[Any], None]
                ) -> Callable[[Any], None]:
    """Wrap a permission watcher so each event is announced before it is
    written to the stream, so every open App hears of it whatever the
    stream's caller does."""
    def watching(event: Any) -> None:
        api.announce(noticed.PERMISSION)
        watcher(event)
    return watching


def _not_watching(drain: float | None = None) -> bool:
    """Stop a watch that was never begun: nothing to stop."""
    return True


def _recorded_failure(api: ApiServer, watcher: Callable[[Any], None]
                      ) -> Callable[[Any], None]:
    """Wrap a stream's watcher so that what it raises, which nothing it
    writes should, is recorded as an unexpected failure is, and dropped."""
    def watching(event: Any) -> None:
        try:
            watcher(event)
        except Exception as error:
            _failed(api, error)
    return watching


def _listed(methods: tuple[str, ...]) -> str:
    """Returns methods as a 405 names them: "GET, HEAD, PUT and DELETE"."""
    *rest, last = methods
    return f"{', '.join(rest)} and {last}" if rest else last


def _routed(path: str) -> tuple[str, str | None]:
    """Return the route a path names and its ID: an ID route's template,
    or the path itself and None."""
    for pattern, route in WITH_ID:
        found = pattern.fullmatch(path)
        if found:
            return route, found.group(1)
    return path, None


def app_file(folder: Path, target: str) -> Path | None:
    """Return the App file in folder that a request's target names, or None.

    "/" is index.html, and any other path the file of that name, with
    every symbolic link resolved. A query is no part of the path. Returns
    None when:

      - the path, percent-decoded as UTF-8, holds an empty name, a ".", a
        "..", a NUL or a backslash;
      - the resolved file is outside the folder, not a regular file, or
        missing;
      - its extension is not in APP_FILE_TYPES."""
    path = target if target.startswith("/") else urlsplit(target).path
    path = path.split("?", 1)[0].split("#", 1)[0]
    if not path.startswith("/"):
        return None
    try:
        path = unquote(path, errors="strict")
    except UnicodeDecodeError:
        return None
    if "\x00" in path or "\\" in path:
        return None
    names = [APP_PAGE] if path == "/" else path[1:].split("/")
    if any(name in ("", ".", "..") for name in names):
        return None
    try:
        root = folder.resolve(strict=True)
        found = root.joinpath(*names).resolve(strict=True)
    except (OSError, RuntimeError, ValueError):
        return None
    if not found.is_relative_to(root) or not found.is_file() or \
            found.suffix not in APP_FILE_TYPES:
        return None
    return found


def _read_file(path: Path) -> bytes | None:
    """Read a regular file whole, without following a link put in its
    place since it was resolved. Returns None if it cannot be read."""
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW |
                             os.O_CLOEXEC)
    except OSError:
        return None
    with os.fdopen(descriptor, "rb") as file:
        try:
            if not stat.S_ISREG(os.fstat(file.fileno()).st_mode):
                return None
            return file.read()
        except OSError:
            return None


def _under_assets(folder: Path, found: Path) -> bool:
    """Whether a file resolved inside folder is under its assets/; False if
    the folder has moved since."""
    try:
        parts = found.relative_to(folder.resolve()).parts
    except (OSError, RuntimeError, ValueError):
        return False
    return len(parts) > 1 and parts[0] == APP_ASSETS


def _session_id(ident: str) -> str | None:
    """Percent-decode a route's session ID as UTF-8.

    Returns None when no session can have it: not 1 to SESSION_ID_LENGTH
    characters, or holding a NUL."""
    try:
        session = unquote(ident, errors="strict")
    except UnicodeDecodeError:
        return None
    if not 1 <= len(session) <= SESSION_ID_LENGTH or "\x00" in session:
        return None
    return session


def _memory(api: ApiServer) -> dict[str, Any]:
    """GET /api/memory: how the latest update of the memory stands.

    The memory is updated when a session is wrapped up, at the start of a
    day or by "Update now", and an update is done once its consolidation
    is. Returns:

      latest          the consolidation state of the latest session
                      wrapped up, "pending", "done" or "failed", in the
                      memory's own words; null before any
      updated_at      when the latest session whose consolidation is done
                      was wrapped up, as a page of earlier messages gives
                      it (ISO 8601 with offset); null before any is done
                      or where the memory cannot tell. An update still
                      working, or failed, is never given here.
      day_start_hour  the memory's hour at which a day starts, 0 to 23, in
                      the process's time zone
      next_update_at  the next start of a day, when the open session is
                      wrapped up by itself (ISO 8601 with offset)

    The sessions wrapped up are those of the messages outside the open
    session, read newest first, a thousand at a time. At most UPDATES_READ
    are examined for the latest done. An open App reads this again on the
    "session" and "memory" notices."""
    return memory_update(api)


def _usage(api: ApiServer) -> dict[str, Any]:
    """GET /api/usage: how much of the account's usage window is spent.

    Returns {"reports_usage", "usage": {"window", "used", "resets_at"}}:

      reports_usage  whether the provider's runs report the usage at all
      usage          it, as a run last reported it: null before any run
                     has, once the window has started again, and with a
                     provider whose runs do not
        window       the window's length, in seconds
        used         the share of it spent, from 0 to 1
        resets_at    when the window starts again, in UTC (ISO 8601 with
                     its offset, +00:00), whatever the process's own zone
    """
    usage = api.usage()
    return {"reports_usage": api.reports_usage,
            "usage": None if usage is None else {
                "window": usage.window, "used": usage.used,
                "resets_at": usage.resets_at.astimezone(
                    timezone.utc).isoformat(timespec="seconds")}}


def _models(api: ApiServer) -> dict[str, Any]:
    """GET /api/models: every role's models, in the order of ROLES.

    The roles are "conversation", the agent's replies and first words;
    "memory", every model call the memory makes; and "subagents", the
    agents the provider starts inside a run. Returns {"models": [{"role",
    "choices", "chosen", "default", "last_used"}, ...]}:

      choices    the provider's own, [{"name", "label"}, ...], "Default"
                 first with name null. A choice is set by its name, and
                 the App shows its label.
      chosen     the user's choice as the Settings file holds it, or null
                 for "Default"
      default    the model the deployment gives the role for "Default", or
                 null when it gives none and the provider's default stands
      last_used  the model the role's last run ran on, as that run's first
                 event named it. Held in the process only, so null until
                 the role has run since the server started."""
    chosen = api.chosen_models()
    used = api.models_used()
    return {"models": [
        {"role": role,
         "choices": [{"name": choice.name, "label": choice.label}
                     for choice in api.model_choices[role]()],
         "chosen": chosen.get(role),
         "default": api.model_defaults.get(role),
         "last_used": used.get(role)}
        for role in ROLES]}


def _mcp_servers(api: ApiServer) -> dict[str, Any]:
    """GET /api/mcp-servers: the MCP servers the latest run named.

    Returns {"servers": [...], "seen_at", "connectors"}. The servers are in
    the order the provider named them as the latest message's run started,
    each {"name", "status", "source", "from", "tools"}:

      status  as the provider gives it; with Claude Code "connected",
              "pending", "failed", "needs-auth" or "disabled"
      source  as the provider gives it, or null
      from    "tool_server" for the Tool server, "module" for a service
              installed with Theophilus, "server_list" for the user's MCP
              server list, "account" for the account's connectors, and
              "other" for any other
      tools   the tools' names as the server names them, from the run's
              tool list, or null when the run reported none

    "seen_at" is when they were seen, in ISO 8601 with its offset, and
    "connectors" whether that run had the account's connectors on, or null
    if unknown. Before any message's run since the server started, they
    are [], null and null. They are held in the process only, so a restart
    loses them."""
    seen = api.mcp_servers()
    if seen is None:
        return {"servers": [], "seen_at": None, "connectors": None}
    when, servers, connectors = seen
    return {"servers": [{"name": server.get("name"),
                         "status": server.get("status"),
                         "source": server.get("source"),
                         "from": server.get("from"),
                         "tools": _tool_names(server.get("tools"))}
                        for server in servers],
            "seen_at": when.isoformat(timespec="seconds"),
            "connectors": connectors}


def _tool_names(tools: Any) -> list[str] | None:
    """Return a server's tool names, or None when the run reported no tool
    list."""
    if not isinstance(tools, (list, tuple)):
        return None
    return [tool for tool in tools if isinstance(tool, str)]


def _subagents(api: ApiServer) -> dict[str, Any]:
    """GET /api/subagents: the subagents of the latest run that started any.

    Returns {"session", "subagents": [{"id", "title", "step", "state",
    "started_at", "ended_at", "parent"}, ...]}, in the order they started:

      session     the ID of the session whose run started them, or null
                  before any run since the server started has
      id          opaque, and the same for the subagent's whole life
      title       what the agent called its task, one line; "" for none
      step        its latest step, one line, or null before it told one
      state       "working", "done", "failed", or "stopped" for one ended
                  before its work was done
      started_at  when it started, and
      ended_at    when it ended, or null while it works: each in UTC, to
                  the millisecond (ISO 8601 with its offset, +00:00)
      parent      the id of the subagent that started it, or null for one
                  the agent itself did

    The title and the step are the Model's own words, to be shown as plain
    text. The "subagents" notice tells of each change. The App of this
    version reads them on the dashboard's panel of them (GET
    /api/dashboard), and not here. Held in the process only, so a restart
    loses them. The list of a run that has ended is given until a later run
    starts a subagent."""
    session, subagents = api.subagents()

    def shown(at: datetime | None) -> str | None:
        return None if at is None else \
            at.astimezone(timezone.utc).isoformat(timespec="milliseconds")

    return {"session": session, "subagents": [
        {"id": each.id, "title": each.title, "step": each.step,
         "state": each.state, "started_at": shown(each.started_at),
         "ended_at": shown(each.ended_at), "parent": each.parent}
        for each in subagents]}


def _connections(api: ApiServer) -> dict[str, Any]:
    """GET /api/connections: the user's servers, the connectors, and offers.

    Returns {"servers": [...], "connectors": {"on", "chosen",
    "deployment"}, "found": [...] or null}, read through Connections.

    Each server of the user's MCP server list, in its order, is {"name",
    "kind", "command", "arguments", "scheme", "host", "env", "left_out"}.
    "kind" is "program" for a local program, "url" for a server at a URL, and
    null for an entry that is neither. A program shows its command's last path
    component, its argument count and its environment variables' names; a
    URL shows its scheme and host. Members that do not apply are null or
    empty. Any of the rest can hold a key, so no read, refusal or log entry
    holds an argument, a variable's value, a header or a headers helper. Of
    a URL, it holds only the scheme and the host. "left_out" is why every run
    leaves the server out, in a word of claude_code_tools.name_problem, such as
    "named_like_a_module" for one whose name is that of a service installed
    with Theophilus since, and null for one that a run has.

    "connectors" holds whether the account's connectors are on, the user's
    own choice (null until there is one) and the deployment's. "found"
    lists the servers of the Claude Code configuration file the deployment
    names, shaped as above without "env" and "left_out". Only those whose
    names the list would accept now are offered. It is null when the deployment
    names no file or the file cannot be read."""
    connections = api.connections
    return {"servers": connections.servers(),
            "connectors": connections.connectors(),
            "found": connections.found()}


def _dashboard(api: ApiServer) -> dict[str, Any]:
    """GET /api/dashboard: the dashboard's panels, in the order they are
    shown, the user's and then the default, those that are hidden among
    them.

    Returns {"panels": [{"id", "title", "mark", "lead", "size", "rows",
    "tool", "kind", "state", "shown", "failure", "count", "as_of",
    "blocks"}, ...]}, as theophilus.dashboard joins them. "reason" and "why"
    are beside them where they are said here to be, and so are "service",
    "icon" and "empty", which only a panel that a service installed with
    Theophilus offers has; each of the five is absent otherwise, and never
    null:

      id       the panel's own, by which PUT /api/dashboard/<id> takes it; a
               panel that shows a tool and has no definition of its own has
               the tool's
      title    what a user reads as its name, one line
      mark     what it is about, one of theophilus.panel_definitions's MARKS,
               for the App's icon of it: "tool" for every tool with no
               definition of its own, and for what a service offers
      lead     what of the first item of its list is drawn large, one of the
               same module's LEADS; null for a panel that never holds one
      size     how large its tile is, by the user's choice or by default:
               "small", "wide" or "tall"
      rows     how many rows of its first block a wide tile shows, before it
               only counts the rest, a whole number from 1; or, where that
               block is a schedule, how many the tile asks for, whose room is
               the App's to fill; null for a panel that does not say
      tool     the ID of the tool it shows, or null
      kind     where that tool comes from, known whether or not anything
               names it now: "built-in", "own", "module", for a service
               installed with Theophilus, "connection" or "account"; null for
               a panel that shows no tool
      state    that tool's: "connected", "needs sign-in", "failed",
               "pending", "disabled" or "not seen"; null for a panel that
               shows no tool, and for one that a service offers, which says
               by its failure how that stands
      service  the title of the service that offers it
      icon     a picture of its own, for the mark's place: an SVG that is
               whole in a data: URL, of shapes alone, in lines of one width
               and no colour that means anything; absent too for one of a
               service that gave none that can be used
      empty    what it says while it holds nothing, and what the user can do
               then: two lines, with the agent's name in them already; absent
               too for one of a service that says nothing of that
      shown    whether it is shown, by the user's choice or by default
      failure  null, or why it could not be filled: "memory_unavailable",
               "conversation_unavailable", "queue_unread",
               "service_unavailable" or "failed", for a fault of whatever was
               to fill it
      reason   why, in a word, beside two of them: beside
               "conversation_unavailable", the word a route that reads the
               conversation is refused with; and beside
               "service_unavailable", "no_answer", for a service that did not
               answer in time or at all, "key_missing" or "key_refused", for
               Theophilus's key to it, "not_understood", for an answer that is
               none, or "store_unavailable", for a service that answers and
               cannot use what it keeps
      why      beside "store_unavailable": the service's own sentence for it,
               one line, where it gave one
      count    how many things in it wait for the user, a whole number from
               1, which may be more than its blocks hold; null for a panel
               that does not count them, that is hidden, that could not be
               filled, or in which nothing waits, and for one whose source
               was asked and gave no number that can be read. Nothing tells
               that last from nothing waiting, so a source outside the
               server may not count until it has a word of its own
      as_of    the time that what it holds is of, in ISO 8601 with its
               offset, for a reading made before it was asked for: of the
               usage, when the run that reported it did, and of the context,
               that of the reply that gave its numbers; null for a panel of
               which nothing is of another time than now, or whose source
               does not know the time, that is hidden, or that could not be
               filled. It may be ahead of now, where a clock ran fast
      blocks   what it holds, each of a kind of theophilus.panel_blocks and
               of plain text alone, read now, the first the one a glance at
               the panel shows; [] for a panel that is hidden, that has
               nothing to say, or that could not be filled. A question is
               answered by a message that quotes it, by its number and its
               revision (POST /api/messages), and is given as answered from
               when that is sent; where it ends with no reply, the question
               waits again, and the "queue" notice says so before the
               message's stream ends

    The services hold this answer up by two seconds at the most, however many
    there are and however many panels each offers: every panel of theirs that
    is shown is asked for side by side, with two seconds of its own. However
    many Apps ask for this at once, each such panel is read once for all of
    them: whoever asks while one is being read has the answer of that read,
    and waits for no more than is left of it. What a "panels" notice tells is
    in every answer that is asked for after it. One that cannot be read,
    whichever of them it is, is asked for again by itself, the first time a
    second after that was found. A "panels" notice tells that it cannot be
    read, once, as that first try ends, which has two seconds as every read
    has and takes them where the service hangs; that it can be, at once, the
    first time; and whatever it turns to until that holds, at growing
    intervals. A service has twenty panels at the most; and one of which none
    is known has one, under the ID of its tool, which says why.

    No model is called for it, and nothing of a panel is logged but its ID.
    An open App reads it again on the "panels" notice, and on those of what
    the panels show: "queue", "settings", "servers", "session", "memory",
    "reply_ended" and "outputs". For "subagents", of which there is one at
    each step of each of them, it reads it once a second at the most."""
    return api.dashboard.read()


def _decoded(ident: str) -> str | None:
    """Percent-decode a route's ID as UTF-8: a server's name, or a panel's
    ID. Returns None when neither can have it."""
    try:
        name = unquote(ident, errors="strict")
    except UnicodeDecodeError:
        return None
    return name if name and "\x00" not in name else None


def _kind_of(error: BaseException) -> str:
    """The error kind of what answering a message raised, "failed" for what
    KINDS does not name."""
    return next((kind for type_, kind in KINDS if isinstance(error, type_)),
                "failed")


def _told(told: dict[str, str], kind: str, error: BaseException) -> str:
    """Return what the user is told of an error of kind.

    For "model_unavailable", the sentence names the model when its name has
    a model's shape."""
    model = getattr(error, "model", None)
    if kind == "model_unavailable" and is_model_name(model):
        return f"The model {model} is not available." if told is TOLD else \
            f"The model {model} is not available, so the agent's first " \
            f"words were not written."
    return told[kind]


def _error_told(kind: str, error: BaseException) -> dict[str, str]:
    """Return what an error of kind is answered with: its kind, what the
    user is told, and a ConversationUnavailable's reason."""
    return {"error": kind, "message": _told(TOLD, kind, error),
            **({"reason": error.reason}
               if isinstance(error, ConversationUnavailable) else {})}


def _first_words_told(kind: str) -> dict[str, str]:
    """The first words' "error" event data for kind."""
    return {"error": kind, "message": TOLD_FIRST[kind]}


def _first_words_failure(api: ApiServer,
                         error: BaseException) -> dict[str, str]:
    """The first words' "error" event data for an exception of First words.

    An unexpected failure is recorded."""
    kind = "nothing_said" if isinstance(error, NothingSaid) else \
        next((kind for type_, kind in KINDS
              if isinstance(error, type_) and kind in TOLD_FIRST),
             "failed")
    if kind == "failed":
        _failed(api, error)
    return {"error": kind, "message": _told(TOLD_FIRST, kind, error)}


def _waiting(waiting: Waiting) -> dict[str, Any]:
    """A waiting request as GET /api/permissions lists it and its event
    carries it."""
    return {"id": waiting.id, "tool": waiting.tool, "input": waiting.input,
            "grants": [_grant(grant) for grant in waiting.offered],
            "withdrawn_at": waiting.withdrawn_at.isoformat(
                timespec="seconds"),
            "seconds_left": int(waiting.seconds_left),
            "run_under_setting": waiting.run_under_setting is True}


def _grant(grant: Grant) -> dict[str, str]:
    """A grant as the Settings file holds it: with its ID when it is
    saved."""
    return grant.shape()


def _permissions(api: ApiServer) -> dict[str, Any]:
    """GET /api/permissions: the waiting permission requests, and the photo.

    Returns {"permissions": [...], "photo": <version> or null}. Each request
    is {"id", "tool", "input", "grants", "withdrawn_at", "seconds_left",
    "run_under_setting"}. "tool" and "input" are as received. "grants" are
    the grants on offer, each as the Settings file holds a grant but
    without an ID, and empty when "Always allow" is not offered.
    "withdrawn_at" is when the request is withdrawn, and "seconds_left"
    the seconds until then. "run_under_setting" is true for a shell
    request of a run started with every-shell-command on, which offers no
    grant."""
    return {"permissions": [_waiting(waiting)
                            for waiting in api.permissions.waiting()],
            **_photo_member(api)}


def _unsaved_sessions(api: ApiServer) -> dict[str, Any]:
    """GET /api/unsaved-sessions: the sessions whose consolidation failed.

    Returns {"sessions": [{"id", "wrapped_up_at"}, ...]}, oldest first. A
    session is listed once no task of it is pending or running and at
    least one has failed. "wrapped_up_at" is when its consolidation began,
    in ISO 8601 with its offset."""
    return {"sessions": [unsaved(failed)
                         for failed in api.failed_consolidations()]}


def _grants(api: ApiServer) -> dict[str, Any]:
    """GET /api/grants: the saved grants, and whether every shell command is
    allowed.

    Each grant is {"id", "tool"}, with its subject under "family", "path"
    or "host", by its kind."""
    return {"grants": [_grant(grant) for grant in api.permissions.grants()],
            "every_shell_command": api.permissions.every_shell_command()}


def _wrapping(api: ApiServer) -> bool:
    """Whether a wrap-up holds the turn: this server's "Update now", or
    another caller, such as the Scheduler."""
    return api.renewing.is_set() or bool(api.wrapping_up())


def _waited(api: ApiServer, writing: Writing | None, stop: Stop) -> bool:
    """Wait for the first words, then try to take the turn.

    Also waits for each run begun again because a name changed, at most
    FIRST_WORDS_WAIT seconds in all. Returns whether the turn is now held:
    False when the wait ran out, when another caller took the turn once the
    words were done, or as soon as the message is stopped, by stop."""
    ends = api.seconds() + FIRST_WORDS_WAIT
    while writing is not None:
        if not writing.wait(max(0.0, ends - api.seconds()), stop):
            return False
        if api.turn.acquire(blocking=False):
            return True
        writing = api.first.writing()
    return False


def _in_a_row(session: str, newest: Iterable[Message]) -> list[Message]:
    """Return the messages of session, the open one, of the newest: the first
    in a row. Other sessions lie between them and any more of its messages
    where an older memory was put back, or, while the memory is what is read,
    the clock was set: those are among the earlier messages with the rest."""
    return list(itertools.takewhile(
        lambda message: message.session == session, newest))


def _names(api: ApiServer) -> dict[str, Any]:
    """GET /api/names: {"confirmed", "agent", "user", "photo",
    "paced_bubbles"}.

    Before the names are confirmed, "agent" is the default label and
    "user" null. "photo" is the photo's version, or null. "paced_bubbles"
    is whether the App pauses between a reply's messages, a setting that is
    here because the App reads this answer first of all as it starts."""
    names = api.names()
    if names is None:
        read = {"confirmed": False, "agent": api.default_agent_name,
                "user": None}
    else:
        read = {"confirmed": True, "agent": names.agent, "user": names.user}
    return {**read, **_photo_member(api),
            "paced_bubbles": api.paced_bubbles()}


def _photo_member(api: ApiServer) -> dict[str, str | None]:
    """The photo's version as a member of an answer."""
    return {"photo": _photo_version(api)}


def _photo_version(api: ApiServer) -> str | None:
    """The photo's version, or None if there is none or it cannot be read.

    A photo that cannot be read never fails the answer it is part of."""
    try:
        photo = api.agent_photo.read().photo
    except Exception:
        return None
    return None if photo is None else photo.version


def _tag_held(held: str, tag: str) -> bool:
    """Whether an If-None-Match holds tag, weak or strong, or is "*"."""
    given = [part.strip() for part in held.split(",")]
    return "*" in given or any(
        (part[2:] if part.startswith("W/") else part) == tag
        for part in given)


def _shown(message: Message) -> dict[str, Any]:
    return {"id": message.conversation_id, "sender": message.sender,
            "text": message.text,
            "time": message.time.isoformat(timespec="milliseconds"),
            "files": files_shown(message), "ended": ended_shown(message)}


# A header's value as percent-encoding writes it: printable ASCII, each
# "%" the start of two hexadecimal digits.
_PERCENT_ENCODED = re.compile(r"(?:[\x20-\x24\x26-\x7e]|%[0-9A-Fa-f]{2})*")


def _file_name(headers: Any) -> str | None:
    """The file's name FILE_NAME carries, percent-decoded as UTF-8, or None
    when there is none: the header missing or sent twice, not valid
    percent-encoded UTF-8, or a name file_types.is_name refuses."""
    given = headers.get_all(FILE_NAME) or []
    if len(given) != 1 or not _PERCENT_ENCODED.fullmatch(given[0].strip()):
        return None
    try:
        name = unquote(given[0].strip(), errors="strict")
    except UnicodeDecodeError:
        return None
    return name if is_name(name) else None


def _served_as(media_type: str) -> tuple[str, str]:
    """The type a file of media_type is served as, and its
    Content-Security-Policy."""
    if media_type in SERVED_AS:
        return SERVED_AS[media_type]
    return SERVED_TEXT if media_type.startswith("text/") else SERVED_OTHER


def _message_shaped(body: Any) -> bool:
    """Whether body is a message's, whatever its quotes hold: {"id",
    "text"}, each a string, and with them, or not, "files", a list of 1 to
    MOST_FILES distinct strings, and "quotes"."""
    if not isinstance(body, dict) or \
            not _shaped({key: body[key] for key in body
                         if key not in ("files", "quotes")}, {"id", "text"}):
        return False
    if "files" not in body:
        return True
    files = body["files"]
    return isinstance(files, list) and \
        1 <= len(files) <= file_types.MOST_FILES and \
        all(isinstance(file, str) for file in files) and \
        len(set(files)) == len(files)


def _output_path(ident: str) -> str | None:
    """The path in the Workspace of the file under outputs/ a route's
    segment names, percent-decoded as UTF-8, or None when it is not one the
    port takes."""
    try:
        path = f"{OUTPUTS}/{unquote(ident, errors='strict')}"
    except UnicodeDecodeError:
        return None
    return path if is_output(path) else None


def _cursor(given: str) -> tuple[str, int] | None:
    """Parse a cursor into its anchor and count, or return None for a
    string that is no cursor."""
    skip, colon, anchor = given.partition(":")
    if not colon or not skip.isascii() or not skip.isdigit() or \
            len(skip) > 4 or int(skip) > CURSOR_SKIP or \
            not 1 <= len(anchor) <= ID_LENGTH or "\x00" in anchor:
        return None
    return anchor, int(skip)


def _switched(body: Any) -> bool:
    """Whether body is a JSON object with exactly on, true or false, as a
    setting turned on or off is sent."""
    return isinstance(body, dict) and set(body) == {"on"} and \
        isinstance(body["on"], bool)


def _shaped(body: Any, keys: set[str]) -> bool:
    """Whether body is a JSON object with exactly keys, each a string."""
    return isinstance(body, dict) and set(body) == keys and \
        all(isinstance(body[key], str) for key in keys)


def _origin_on(origin: str, hosts: frozenset[str]) -> bool:
    """Whether an Origin is an http or https origin whose host and port,
    as a Host would give them, are on the list."""
    parts = urlsplit(origin.strip())
    return parts.scheme in ("http", "https") and \
        parts.netloc.lower() in hosts and not parts.path.strip("/")


# The log.


def _outcome(status: int) -> str:
    """What a request came to, by its status: "ok", "refused" for a 4xx,
    and "failed" for a 5xx."""
    return "ok" if status < 400 else "refused" if status < 500 else "failed"


def _record(api: ApiServer, name: str, level: str,
            fields: dict[str, Any], *, duration_ms: int | None = None,
            message_id: str | None = None,
            outcome: str | None = None) -> None:
    """Record one of the server's own log entries.

    Never raises: the log must never fail the request it reports."""
    try:
        api.log.record(Entry(
            time=datetime.now().astimezone(), component="api_server",
            name=name, level=level,  # type: ignore[arg-type]
            message_id=message_id, duration_ms=duration_ms,
            outcome=outcome,
            fields={key: value for key, value in fields.items()
                    if value is not None}))
    except Exception:
        pass


def _failed(api: ApiServer, error: BaseException) -> None:
    """Record an unexpected failure: its class, and where it happened, as
    trace_of gives it."""
    _record(api, "failed", "error",
            {"error": _class(error), "trace": trace_of(error)})


def _class(error: BaseException | None) -> str:
    name = type(error).__name__
    return name if re.fullmatch(r"[A-Za-z0-9_]{1,80}", name) else "error"


def _milliseconds(began: float) -> int:
    return max(0, round((time.monotonic() - began) * 1000))


def _message_id(value: Any) -> bool:
    """Whether value is an ID a message can have: 1 to ID_LENGTH
    characters, with no NUL and no half of a surrogate pair."""
    return isinstance(value, str) and 1 <= len(value) <= ID_LENGTH and \
        "\x00" not in value and \
        not any("\ud800" <= character <= "\udfff" for character in value)


def _message_of(ident: str) -> str | None:
    """Percent-decode a route's message ID as UTF-8. Returns None when no
    message can have it."""
    try:
        message = unquote(ident, errors="strict")
    except UnicodeDecodeError:
        return None
    return message if _message_id(message) else None


def _unmarked(value: str) -> str:
    """An ID as the log keeps it: U+E000 and U+E001, which the log uses as
    its own marks, made U+FFFD."""
    return value.replace("\ue000", "\ufffd").replace("\ue001", "\ufffd")


def _log_query(query: str) -> dict[str, Any] | str:
    """Parse a GET /api/log query into the Log port's read arguments.

    Returns the arguments, or the refusal's message, which names the
    parameter."""
    try:
        pairs = parse_qsl(query, keep_blank_values=True, errors="strict")
    except (UnicodeDecodeError, ValueError):
        return "The query cannot be read."
    asked: dict[str, Any] = {"level": "info", "components": frozenset(),
                             "limit": LOG_PAGE}
    seen: set[str] = set()
    components = set()
    for name, value in pairs:
        if name not in LOG_PARAMETERS:
            shown = name if len(name) <= 40 else f"{name[:40]}…"
            return (f"{shown!r} is no parameter of the log's: the query "
                    f"takes {', '.join(LOG_PARAMETERS[:-1])} and "
                    f"{LOG_PARAMETERS[-1]} alone.")
        if name != "component" and name in seen:
            return f"{name} is given once."
        seen.add(name)
        if name == "level":
            if value not in LEVELS:
                return "level is debug, info, warning or error."
            asked["level"] = value
        elif name == "component":
            if value not in COMPONENTS:
                return (f"component is one of "
                        f"{', '.join(sorted(COMPONENTS))}.")
            components.add(value)
        else:
            if not re.fullmatch(r"[0-9]{1,19}", value) or \
                    not 1 <= int(value) <= LARGEST_ID:
                return f"{name} is a whole number from 1."
            number = int(value)
            if name == "limit" and number > LOG_LIMIT:
                return f"limit is a whole number from 1 to {LOG_LIMIT}."
            asked[name] = number
    asked["components"] = frozenset(components)
    return asked


def _time(at: datetime | None) -> str | None:
    """A time in the process's own time zone, with its offset, to the
    millisecond."""
    return None if at is None else \
        at.astimezone().isoformat(timespec="milliseconds")


def _entry(kept: Kept) -> dict[str, Any]:
    """A log entry, as both of the log's routes give it."""
    entry = kept.entry
    return {"id": kept.id, "time": _time(entry.time), "level": entry.level,
            "component": entry.component, "name": entry.name,
            "message_id": entry.message_id, "session": entry.session,
            "task": entry.task, "duration_ms": entry.duration_ms,
            "outcome": entry.outcome, "repeated": kept.repeated,
            "last_time": _time(kept.last),
            "fields": {name: value for name, value in entry.fields.items()
                       if value is not None}}
