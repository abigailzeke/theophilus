"""Records Theophilus's log entries where its parts are wired together.

It is neither a port nor an adapter, and only the composition root
imports it, so the functions that do the work record nothing themselves.

  Recorded  the generic proxy the composition root puts in front of an
            adapter or User settings. It forwards each call unchanged,
            times it, and records one entry, <part>.<member>, under the
            caller's name. A member with no describer is recorded with no
            fields, and a describer that raises gives no fields: recording
            never fails the call.
  TABLES    the describers: one table per port, one for User settings,
            one for the agent's photo, one for the dashboard's file and one
            for the work queue.
  Tries     leaves out what a try records that the one before it did too.
  Recorder  the log, the clock, and what ties an entry to its message: the
            use cases' wrappers, Guardrails' decisions and its watcher, the
            agent's activity in a run, each file the agent presents, each
            panel of the dashboard filled, how the panels that the modules
            offer are followed and what of them could not be used, and what
            hears a message's quotes where that failed, or could not be
            looked through.
  masked    the masking of a shell command.
  subject   what of a tool call is kept.

Tying an entry to its message. One message is answered at a time, so the
message being answered is held in one place. The Chat turn's wrapper sets
a Correlation for its call in a context variable, which every proxy on
its thread reads, and in the Recorder's own slot, current. A new thread
starts with an empty context, so each Tool server request ties its
thread to the message being answered as it arrives. A proxied call takes
its message as it begins, never as it ends. What the App does by itself
through Guardrails belongs to no message, but an answer to a permission
request belongs to its request's message. A waiting permission request
is mapped by its ID to its message when it is made, so its entries,
delivered later on the watcher's thread, carry it too. First words'
wrapper sets a Correlation tied to the conversation ID the first words
are recorded under, so its run's entries read as one message's. The
Memory task's wrapper sets a Correlation of its own, which next_task
fills with the task's ID. The Worker's entries are never stamped from
current.

What never reaches an entry: the text of a message, a reply, the memory
or a file; a name of the user's or the agent's; a key; an exception's
message. A field is made by a describer that reads only a count, a flag,
a word, a path, a host or a masked command. An error is kept by its class,
and by a word or the system's name for it where it has one."""

import contextlib
import contextvars
import errno
import re
import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from theophilus.agent_photo import AgentPhoto, PhotoRefused
from theophilus.claude_code_tools import (
    BASH,
    FILE_TOOLS,
    GLOB,
    GREP,
    WEB_FETCH,
)
from theophilus.dashboard import ChoiceRefused
from theophilus.dashboard_file import DashboardFile
from theophilus.file_types import FileRefused
from theophilus.guardrails import Decided, Settled, Waiting
from theophilus.http_guard import BodyRefused
from theophilus.panel_blocks import NotFilled
from theophilus.ports.conversation import Conversation
from theophilus.ports.files import Files
from theophilus.ports.log import (
    MARK_CLOSE,
    MARK_OPEN,
    NAME_LENGTH,
    PATH_LENGTH,
    WORD,
    Entry,
    Log,
    Value,
    bounded,
    fits,
    mark,
    trace_of,
    whole_text,
)
from theophilus.ports.memory import (
    Attachment,
    AttachmentRefused,
    ConversationIdTaken,
    Memory,
    NameTaken,
    REQUESTERS,
    SearchRefused,
    SessionClosed,
    TaskNotRunning,
)
from theophilus.ports.module_server import ModuleServer, ModuleUnavailable
from theophilus.ports.notices import Notices
from theophilus.ports.panel_server import PanelServer, PanelsUnavailable
from theophilus.ports.provider import (
    ASKED_FOR,
    CallFailed,
    Ending,
    Provider,
    Reply,
    Unavailable,
)
from theophilus.ports.secret_store import ClientKeyUnavailable, SecretStore
from theophilus.ports.usage_store import UsageStore, UsageUnavailable
from theophilus.tool_server import Board
from theophilus.use_cases.chat_turn import AlreadySent, MessageRefused, NoNames
from theophilus.use_cases.first_words import (
    FIRST_WORDS,
    NamesChanged,
    NothingSaid,
)
from theophilus.use_cases.naming import NameRefused
from theophilus.user_settings import UserSettings
from theophilus.work_queue import QueueRefused, QueueUnread, WorkQueue

# Longest message ID, as the App sends it.
ID_LENGTH = 200

# How many waiting permission requests are mapped to their message, and
# how many tool calls are remembered for their duration: as many as
# Guardrails remembers.
REMEMBERED = 1000

# Cuts: a masked command; a path, pattern, glob or subject; a host; the
# servers a run saw.
COMMAND_CUT = 2000
PATH_CUT = PATH_LENGTH
HOST_CUT = 255
SERVERS_CUT = 500

# Rollup kinds, message senders and consolidation states, as words.
PERIODS = frozenset({"day", "week", "month", "year"})
SENDERS = frozenset({"user", "agent"})
CONSOLIDATION_STATES = frozenset({"pending", "done", "failed"})

# The keys of a search of the memory.
SEARCH_KEYS = ("entity", "date", "words", "of")

# The components the Chat turn's and First words' entries go under: their
# wrappers' own, and their provider calls', through the callers the
# composition root names those proxies with.
CHAT_TURN_PART = "chat_turn"
FIRST_WORDS_PART = "first_words"

# How many of the open session's messages last_reply looks at.
RECALL_LOOKS = 20

# Immediate decisions logged as warnings: Guardrails' own refusals.
REFUSING = frozenset({"not_callable", "module_refused", "stopped",
                      "unreadable", "no_turn", "too_many", "timed_out",
                      "run_ending"})

# What a subagent's call is kept under when its ID is not a word an entry
# may hold: without it, the call would read as the agent's own.
UNKNOWN_SUBAGENT = "unknown"

_HALF_PAIR = re.compile("[\ud800-\udfff]")
_EXIT_CODE = re.compile(r"exit code (-?[0-9]+)")
_STOPPED = re.compile(r"stopped after ([0-9]+)(?:\.[0-9]+)? seconds")


# What ties an entry to its message.


@dataclass
class Correlation:
    """The message, the session and the memory task an entry belongs to,
    each None when unknown. kept is whether anything was kept of the reply to
    that message, once one that was ended is recorded, for the entry of its
    turn's end; and None otherwise."""
    message_id: str | None = None
    session: str | None = None
    task: int | None = None
    kept: bool | None = None


_CORRELATION: contextvars.ContextVar[Correlation | None] = \
    contextvars.ContextVar("theophilus_correlation", default=None)


def correlation() -> Correlation | None:
    """Return the Correlation of the call on this thread, or None."""
    return _CORRELATION.get()


class Tries:
    """The tries of one thing that is tried until it is done.

    What a try records on its thread that the one before it recorded too,
    by the same part, name, outcome and reason, is left out. So a failure
    that does not end is recorded when it begins and whenever it says
    something else, and not at every try."""

    def __init__(self) -> None:
        self._before: set[tuple[Value, ...]] = set()
        self._now: set[tuple[Value, ...]] = set()

    @contextlib.contextmanager
    def one(self) -> Iterator[None]:
        """Hold one try, on the caller's thread."""
        self._before, self._now = self._now, set()
        token = _TRIES.set(self)
        try:
            yield
        finally:
            _TRIES.reset(token)

    def ended(self) -> None:
        """Take the failure as over. One that comes after it, in the same try
        too, is another, and is recorded."""
        self._before, self._now = set(), set()

    def said_before(self, *entry: Value) -> bool:
        self._now.add(entry)
        return entry in self._before


_TRIES: contextvars.ContextVar[Tries | None] = \
    contextvars.ContextVar("theophilus_tries", default=None)


# The describers.


@dataclass(frozen=True)
class Call:
    """One call through a proxy: its arguments, and its result or what it
    raised."""
    args: tuple[Any, ...]
    kwargs: Mapping[str, Any]
    result: Any = None
    error: BaseException | None = None

    def arg(self, index: int, name: str, default: Any = None) -> Any:
        if len(self.args) > index:
            return self.args[index]
        return self.kwargs.get(name, default)


@dataclass(frozen=True)
class Member:
    """How a member's call is recorded.

    level is the level on success, or a function of the call. fields,
    session and task describe the call. correlate updates the Correlation.
    each, for a call that stands for several things, returns the fields of
    one entry per thing. recorded, for a call recorded only when it did
    something, says whether it did; with None, every call is recorded."""
    level: str | Callable[[Call], str] = "info"
    fields: Callable[[Call], Mapping[str, Value]] = lambda call: {}
    session: Callable[[Call], str | None] = lambda call: None
    task: Callable[[Call], int | None] = lambda call: None
    correlate: Callable[[Call, Correlation], None] | None = None
    each: Callable[[Call], list[Mapping[str, Value]]] | None = None
    recorded: Callable[[Call], bool] | None = None


@dataclass(frozen=True)
class Table:
    """The describers of one port, or of User settings.

    interface is the described type; part its name in an entry's name;
    refusals the errors its interface names, logged as warnings; members a
    Member per member. With own set, an entry goes under the part's own
    component and names its caller under "caller"; otherwise it goes under
    the caller's."""
    interface: type
    part: str
    refusals: tuple[type[BaseException], ...]
    members: Mapping[str, Member]
    own: bool = False

    def entry(self, member: str) -> str:
        """Return the name a call of member is recorded under."""
        return f"{self.part}.{member}"


def _ok(call: Call) -> bool:
    return call.error is None


def _tokens(usage: Any) -> dict[str, Value]:
    """Return the token counts of a provider's usage."""
    if not isinstance(usage, Mapping):
        return {}
    counts = {"input_tokens": usage.get("input_tokens"),
              "output_tokens": usage.get("output_tokens"),
              "cache_read_tokens": usage.get("cache_read_input_tokens"),
              "cache_write_tokens": usage.get("cache_creation_input_tokens")}
    return {name: count for name, count in counts.items() if _whole(count)}


def _failure(error: BaseException | None) -> dict[str, Value]:
    """Return what a provider's failure is kept by: its exit code, time
    limit and reason, from the error's attributes, or the two numbers
    from its words. Never its message."""
    if error is None:
        return {}
    found: dict[str, Value] = {}
    code = getattr(error, "exit_code", None)
    after = getattr(error, "timed_out_after", None)
    said = str(error) if isinstance(error, (Unavailable, CallFailed)) else ""
    if code is None:
        matched = _EXIT_CODE.search(said)
        code = int(matched.group(1)) if matched else None
    if after is None:
        matched = _STOPPED.search(said)
        after = int(matched.group(1)) if matched else None
    if _whole(code):
        found["exit_code"] = code
    if isinstance(after, (int, float)) and not isinstance(after, bool):
        found["timed_out_after"] = int(after)
    reason = getattr(error, "reason", None)
    if _is_word(reason):
        found["reason"] = reason
    return found


def _search_key(search: Any) -> dict[str, Value]:
    """Return which key a memory search is by, and whether it asks for a
    later page. Never what is searched for."""
    found: dict[str, Value] = {}
    keys = [key for key in SEARCH_KEYS
            if getattr(search, key, None) is not None]
    if len(keys) == 1:
        found["key"] = keys[0]
    found["next_page"] = getattr(search, "before", None) is not None
    return found


def _rows(rows: Any) -> int:
    return sum(1 for row in rows if getattr(row, "kind", None) != "more")


def _context_length(context: Any) -> int:
    parts = [part.text for part in context.parts]
    return sum(len(text) for text in parts) + 2 * max(0, len(parts) - 1)


def _set_session(session: Any, held: Correlation) -> None:
    if _identifier(session):
        held.session = _unmarked(session)


def _recorded_session(call: Call, held: Correlation) -> None:
    if call.error is None:
        _set_session(call.result.message.session, held)


def _recorded_ended(call: Call, held: Correlation) -> None:
    if call.error is None:
        held.kept = call.result is not None


def _next_task(call: Call, held: Correlation) -> None:
    if call.error is None and call.result is not None:
        held.task = call.result.id


MEMORY = Table(Memory, "memory", (
    SessionClosed, ConversationIdTaken, AttachmentRefused, NameTaken,
    SearchRefused, TaskNotRunning), {
    "set_parties": Member(),
    "build_context": Member(
        "debug",
        lambda call: {"parts": len(call.result.parts),
                      "characters": _context_length(call.result)}
        if _ok(call) else {},
        session=lambda call: call.arg(0, "session"),
        correlate=lambda call, held: _set_session(
            call.arg(0, "session"), held)),
    "record_message": Member(
        "info",
        lambda call: {"sender": _word_in(call.arg(0, "message").sender,
                                         SENDERS),
                      **({"created": call.result.created}
                         if _ok(call) else {})},
        session=lambda call: call.result.message.session if _ok(call)
        else call.arg(0, "message").session,
        correlate=_recorded_session),
    # KeptMemory's own, beside the port's: how a run was ended, by its cause
    # and whether a reply was kept of it, and nothing of what the agent is
    # still to be told.
    "record_ended": Member(
        "info",
        lambda call: {"cause": _word(call.arg(1, "ending").cause),
                      **({"created": call.result is not None}
                         if _ok(call) else {})},
        session=lambda call: call.result.message.session
        if _ok(call) and call.result is not None else None,
        correlate=_recorded_ended),
    "read_messages": Member(
        "debug",
        lambda call: {"limit": call.arg(0, "limit", 100),
                      "next_page": call.arg(1, "before") is not None,
                      **({"count": len(call.result)} if _ok(call) else {})}),
    # An attachment by its counts and its presence alone: never its name,
    # its path or its ID.
    "record_attachment": Member(
        "debug",
        lambda call: {"created": call.result.id == call.arg(
            0, "attachment").id} if _ok(call) else {}),
    "attachment": Member(
        "debug",
        lambda call: {"present": call.result is not None} if _ok(call)
        else {}),
    "turn_attachments": Member(
        "debug", lambda call: {"count": len(call.result)} if _ok(call)
        else {}),
    "unattached_attachments": Member(
        "debug", lambda call: {"count": len(call.result)} if _ok(call)
        else {}),
    "forget_attachment": Member(
        "info", lambda call: {"removed": call.result} if _ok(call) else {}),
    # None older than a time given says nothing of whether one is open: it
    # may be, with a message since.
    "open_session": Member(
        "debug",
        lambda call: {"open": call.result is not None}
        if _ok(call) and (call.result is not None or
                          call.arg(0, "older_than") is None) else {},
        session=lambda call: call.result if _ok(call) else None),
    "search_tool": Member("debug"),
    "retrieve": Member(
        "info",
        lambda call: {**_search_key(call.arg(0, "search")),
                      **({"rows": _rows(call.result)} if _ok(call) else {})}),
    "begin_consolidation": Member(
        "info",
        lambda call: {"by": by} if (by := _word_in(
            call.arg(1, "requested_by"), set(REQUESTERS))) else {},
        session=lambda call: call.arg(0, "session")),
    "request_rollup": Member(
        "info",
        lambda call: {"period": _word_in(call.arg(0, "kind"), PERIODS),
                      **({"queued": call.result} if _ok(call) else {})}),
    "day_start_hour": Member(
        "debug", lambda call: {"hour": call.result} if _ok(call) else {}),
    "recover_tasks": Member(
        "info", lambda call: {"recovered": call.result} if _ok(call) else {}),
    "next_task": Member(
        lambda call: "info" if call.result is not None else "debug",
        lambda call: {"task_kind": _word(call.result.kind),
                      "attempt": call.result.attempt}
        if _ok(call) and call.result is not None else {},
        task=lambda call: call.result.id
        if _ok(call) and call.result is not None else None,
        correlate=_next_task),
    "complete_task": Member(
        "info",
        lambda call: {**({"stored": call.result} if _ok(call) else {}),
                      **_tokens(call.arg(2, "usage"))},
        task=lambda call: call.arg(0, "task")),
    "fail_task": Member(
        "warning", lambda call: _tokens(call.arg(2, "usage")),
        task=lambda call: call.arg(0, "task")),
    "release_task": Member("warning", task=lambda call: call.arg(0, "task")),
    "failed_consolidations": Member(
        "debug", lambda call: {"count": len(call.result)} if _ok(call)
        else {}),
    "consolidation_state": Member(
        "debug",
        lambda call: {"wrapped": call.result is not None,
                      **({"result": _word_in(call.result,
                                             CONSOLIDATION_STATES)}
                         if call.result is not None else {})}
        if _ok(call) else {},
        session=lambda call: call.arg(0, "session")),
    "consolidation_begun": Member(
        "debug",
        lambda call: {"present": call.result is not None} if _ok(call)
        else {},
        session=lambda call: call.arg(0, "session")),
    "consolidation_requested_by": Member(
        "debug",
        lambda call: {"by": by} if _ok(call) and (by := _word_in(
            call.result, set(REQUESTERS))) else {},
        session=lambda call: call.arg(0, "session")),
    "retry_consolidation": Member(
        "info",
        lambda call: {"retried": call.result} if _ok(call) else {},
        session=lambda call: call.arg(0, "session")
        if _ok(call) and call.result is True else None),
    "close": Member(),
})


def _failed_alone(call: Call) -> bool:
    """For a call of no interest once it succeeds."""
    return not _ok(call)


# The conversation record, and what keeps it level with the memory. The
# App's reads of it are described as the memory's of the same names. Any
# other call of it goes with a call of the memory's, with a read, or with a
# panel filled, that has an entry of its own, so it is recorded only when it
# fails, but for the fill. Bringing it level is recorded when it did
# something: created for a record filled, and how many messages it added.
CONVERSATION = Table(Conversation, "conversation", (), {
    **{name: MEMORY.members[name] for name in (
        "read_messages", "open_session", "attachment", "consolidation_state",
        "consolidation_begun", "consolidation_requested_by")},
    "fill": Member(
        "debug", lambda call: {"count": call.result} if _ok(call) else {}),
    **{name: Member(recorded=_failed_alone) for name in (
        "filled", "add_messages", "holds", "count", "count_at", "waiting",
        "add_waiting", "forget_attachment", "unfinished", "save_update",
        "unreplied", "latest_updates", "exchange", "close", "behind",
        "waits_in_both")},
    "bring_level": Member(
        "info", lambda call: {"created": call.result.filled,
                              "count": call.result.added}
        if _ok(call) else {},
        recorded=lambda call: not _ok(call) or call.result is not None and
        (call.result.filled or call.result.added > 0)),
})


def _ended(ending: Ending) -> dict[str, Value]:
    """How the reply to a message was ended: by which cause, and that the
    agent had not started, where the message was called off before it had."""
    return {"cause": ending.cause,
            **({"started": False} if ending.called_off else {})}


PROVIDER = Table(Provider, "provider", (Unavailable,), {
    "submit": Member(
        "info",
        lambda call: {"context_tokens": call.result.context_tokens,
                      "context_window": call.result.context_window,
                      **({} if call.result.ended is None
                         else _ended(call.result.ended))}
        if _ok(call) else _failure(call.error),
        session=lambda call: call.arg(0, "submission").session),
    "background": Member(
        "info",
        lambda call: _tokens(call.result.usage) if _ok(call) else
        {**_tokens(getattr(call.error, "usage", None)),
         **_failure(call.error)}),
    "models": Member(
        "debug", lambda call: {"count": len(call.result)} if _ok(call)
        else {}),
})

SECRET_STORE = Table(SecretStore, "secret_store", (), {
    "read_memory_key": Member(),
    "read_conversation_key": Member(),
    # Read each time a module is looked for, the agent's, or a panel of one
    # is read, Theophilus's own. One that cannot be read is a module that was
    # missed, or a panel that was not filled, which has an entry of its own.
    **{name: Member("debug", recorded=lambda call: not isinstance(
        call.error, ClientKeyUnavailable))
       for name in ("read_client_key", "read_host_key")},
})

# A module as a message's run looks for it: one that was reached by how many
# operations it has, and one that was missed by its ID, which is its server's
# name in a run, and the reason. Never its key, its address or a word of its
# answer.
MODULE_SERVER = Table(ModuleServer, "module_server", (ModuleUnavailable,), {
    "reached": Member(
        "debug",
        lambda call: {"count": len(call.result.operations)} if _ok(call)
        else _server_named({"name": getattr(call.error, "module", None)})),
    # The adapter's own, beside the port's.
    "close": Member("debug"),
})

# A module's panels, as the dashboard has them. A read is only begun by its
# call, and what came of it is the panel's own entry, filled or not, with why;
# and what was last listed is no call to the module. So either is recorded only
# where it fails for no reason of the port's.
PANEL_SERVER = Table(PanelServer, "panel_server", (PanelsUnavailable,), {
    **{name: Member(recorded=lambda call: not _ok(call) and
                    not isinstance(call.error, PanelsUnavailable))
       for name in ("panels", "read")},
    # The adapter's own, beside the port's.
    "begin": Member("debug"),
    "close": Member("debug"),
})


def _grants_saved(call: Call) -> list[Mapping[str, Value]]:
    saved = tuple(call.result)
    return [{"saved": len(saved), "grant_tool": _bounded(grant.tool,
                                                         PATH_CUT // 2),
             **({"subject": _bounded(grant.subject, PATH_CUT)}
                if isinstance(grant.subject, str) else {})}
            for grant in saved]


USER_SETTINGS = Table(UserSettings, "user_settings", (), {
    "read": Member(
        "debug",
        lambda call: {"names_saved": call.result.names is not None,
                      "servers": len(call.result.mcp_servers),
                      "grants": len(call.result.saved_grants),
                      "every_shell_command":
                          call.result.every_shell_command}
        if _ok(call) else {}),
    "save_names": Member(),
    "save_mcp_servers": Member(
        "info", lambda call: {"servers": len(call.arg(0, "servers"))}),
    "save_grants": Member(
        "info", lambda call: {"grants": len(call.arg(0, "grants"))}),
    "add_grants": Member(
        "info",
        lambda call: {"saved": len(tuple(call.result))} if _ok(call) else {},
        each=lambda call: _grants_saved(call) if _ok(call) else []),
    "remove_grant": Member(
        "info",
        lambda call: {"removed": call.result,
                      **({"grant": _word(call.arg(0, "ident"))}
                         if call.result is True else {})}
        if _ok(call) else {}),
    "set_every_shell_command": Member(
        "info", lambda call: {"on": call.arg(0, "on")}
        if isinstance(call.arg(0, "on"), bool) else {}),
    # The role under "field", and the model's name when it is a word; a
    # model of None ("Default") is kept as no model.
    "set_model": Member(
        "info", lambda call: {"field": _word(call.arg(0, "role")),
                              "model": _word(call.arg(1, "model"))}),
    # A server of the MCP server list by its name alone, never anything
    # else of its entry, which may hold a secret. And only once it is in
    # the list, as a grant is named only once removed, so that no name
    # taken from a route's ID is kept.
    "add_mcp_server": Member(
        "info", lambda call: {**(_server_named(call.arg(0, "entry"))
                                 if call.result is True else {}),
                              **({"created": call.result}
                                 if _ok(call) else {})}),
    "remove_mcp_server": Member(
        "info", lambda call: {**(_server_named({"name": call.arg(0, "name")})
                                 if call.result is True else {}),
                              **({"removed": call.result}
                                 if _ok(call) else {})}),
    "set_connectors": Member(
        "info", lambda call: {"on": call.arg(0, "on")}
        if isinstance(call.arg(0, "on"), bool) else {}),
    "set_paced_bubbles": Member(
        "info", lambda call: {"on": call.arg(0, "on")}
        if isinstance(call.arg(0, "on"), bool) else {}),
}, own=True)


def _server_named(entry: Any) -> dict[str, Value]:
    """Return a server's name, cut to the field's length, when it is a
    string; nothing else of its entry."""
    name = entry.get("name") if isinstance(entry, Mapping) else None
    return {"server": _bounded(name, HOST_CUT)} \
        if isinstance(name, str) and name else {}


def _panel(ident: Any) -> str | None:
    """Return a panel's ID as an entry keeps it, cut to a name's length."""
    return _bounded(ident, NAME_LENGTH)


def _photo(photo: Any) -> dict[str, Value]:
    """Return what an entry keeps of the agent's photo: size, type, width
    and height, never its bytes."""
    picture = photo.picture
    return {"bytes": len(photo.data), "image_type": _word(picture.type),
            "width": picture.width, "height": picture.height}


def _given(data: Any) -> dict[str, Value]:
    """Return the size of what was given as a photo, when it is bytes."""
    return {"bytes": len(data)} \
        if isinstance(data, (bytes, bytearray, memoryview)) else {}


def _reading(reading: Any) -> dict[str, Value]:
    """Return what a reading of the agent's photo found: whether there is
    one, with its size and type, or why a thing in its place is none."""
    photo = reading.photo
    return {"present": photo is not None,
            **(_photo(photo) if photo is not None else {}),
            **({"reason": _word(reading.reason)}
               if reading.reason is not None else {})}


# The agent's photo records its own entries, as User settings does, with
# caller naming who made the call. Recorded: a photo set or removed, and a
# reading that read and checked its file, which happens only when the file
# has changed; a warning when a thing in its place is no photo.
AGENT_PHOTO = Table(AgentPhoto, "agent_photo", (PhotoRefused,), {
    "read": Member(
        lambda call: "warning" if call.result.reason is not None
        else "debug",
        lambda call: _reading(call.result) if _ok(call) else {},
        recorded=lambda call: not _ok(call) or call.result.checked),
    "save": Member(
        "info", lambda call: _photo(call.result) if _ok(call)
        else _given(call.arg(0, "data"))),
    "remove": Member(
        "info", lambda call: {"removed": call.result} if _ok(call) else {}),
}, own=True)

# The dashboard's file records its own entries too. Recorded: a panel shown
# or hidden, by its ID, which the dashboard has found to be one before it
# is given here, so that no word taken from a route's ID is kept; one given a
# size, by its ID and the size; the panels put in an order, by how many it
# names and none of their IDs; and a reading of a file that counts as no
# choice made, with the word for why.
DASHBOARD = Table(DashboardFile, "dashboard", (ChoiceRefused,), {
    "read": Member(
        "warning", lambda call: {"reason": _word(call.result.reason)}
        if _ok(call) else {},
        recorded=lambda call: not _ok(call) or
        call.result.reason is not None),
    "show": Member(
        "info", lambda call: {"panel": _panel(call.arg(0, "panel")),
                              "on": call.arg(1, "shown")}),
    "arrange": Member(
        "info", lambda call: {"count": len(call.arg(0, "order"))}),
    "resize": Member(
        "info", lambda call: {"panel": _panel(call.arg(0, "panel")),
                              "size": _word(call.arg(1, "size"))}),
}, own=True)


def _unwritten(call: Call) -> dict[str, Value]:
    """Return why a change of the work queue could not be written: a word,
    and the system's name for the error, never its message. {} for a call
    that ended otherwise."""
    if not isinstance(call.error, OSError):
        return {}
    return {"reason": "cannot_write",
            "errno": errno.errorcode.get(call.error.errno)}


def _of_item(call: Call) -> dict[str, Value]:
    """Return the number of the item a change was made to, or was refused
    for."""
    return {"item": call.arg(0, "id"), **_unwritten(call)}


# The work queue records its own entries too. Recorded: each change, by the
# item's number and never a word of it, at warning when the file before it
# was broken and is set aside, and with the reason when it could not be
# written; each item newly answered, and each that waits again since the
# message that answered it has no reply, as an entry of its own, and either
# that could not be done, as one; and a read that failed, with the word for
# why.
WORK_QUEUE = Table(WorkQueue, "work_queue", (QueueRefused, QueueUnread), {
    "unsettled": Member(recorded=lambda call: not _ok(call)),
    "settled": Member(recorded=lambda call: not _ok(call)),
    "add": Member(
        lambda call: "info" if call.result.set_aside is None else "warning",
        lambda call: {"item": call.result.item.id,
                      "reason": _word(call.result.set_aside)}
        if _ok(call) else _unwritten(call)),
    "change": Member("info", _of_item),
    "settle": Member("info", _of_item),
    "answer": Member(
        "info", _unwritten,
        each=lambda call: [{"item": id} for id in call.result.newly]
        if _ok(call) else [],
        recorded=lambda call: not _ok(call) or bool(call.result.newly)),
    "wait_again": Member(
        "warning", _unwritten,
        each=lambda call: [{"item": id} for id in call.result]
        if _ok(call) else [],
        recorded=lambda call: not _ok(call) or bool(call.result)),
}, own=True)

# A notice is logged by its kind alone, at debug: what changed is in the
# entries of the call that changed it.
NOTICES = Table(Notices, "notices", (), {
    "announce": Member(
        "debug", lambda call: {"kind": call.arg(0, "kind")}
        if _is_word(call.arg(0, "kind")) else {}),
})

# A message's files, and the files under outputs/, by their presence,
# their counts and what came of opening or removing one alone: never a
# name, a path, an ID or a byte. Storing and removing change the
# Workspace, at info; the reads are debug, and so is a file kept, with its
# message's own entry beside it. A store whose pieces raise, as a file
# refused for its bytes or a body that stopped coming does, is a warning.
FILES = Table(Files, "files", (FileRefused, BodyRefused), {
    "store": Member("info"),
    "resolve": Member(
        "debug", lambda call: {"present": call.result is not None}
        if _ok(call) else {}),
    "open": Member(
        "debug", lambda call: {"present": call.result is not None}
        if _ok(call) else {}),
    "sent": Member("debug"),
    "keep": Member("debug"),
    "remove": Member(
        "info", lambda call: {"removed": call.result} if _ok(call) else {}),
    "outputs": Member(
        "debug", lambda call: {"count": len(call.result)} if _ok(call)
        else {}),
    "open_output": Member(
        "debug", lambda call: {"result": _word(call.result) or "opened"}
        if _ok(call) else {}),
    "remove_output": Member(
        "info", lambda call: {"result": _word(call.result)} if _ok(call)
        else {}),
    "clear_unfinished": Member(
        "info", lambda call: {"deleted": call.result} if _ok(call) else {}),
})

# The account's latest usage, by whether one is kept alone, never what it
# says; a usage that could not be read or kept is a warning, with why under
# reason.
USAGE_STORE = Table(UsageStore, "usage_store", (UsageUnavailable,), {
    "read": Member(
        "debug", lambda call: {"present": call.result is not None}
        if _ok(call) else {}),
    "save": Member("debug"),
})

# Every table, by the part's name.
TABLES: Mapping[str, Table] = {table.part: table for table in (
    MEMORY, CONVERSATION, PROVIDER, SECRET_STORE, USER_SETTINGS, AGENT_PHOTO,
    DASHBOARD, WORK_QUEUE, NOTICES, FILES, USAGE_STORE, MODULE_SERVER,
    PANEL_SERVER)}

# What last_reply reads: the entry a reply's provider call leaves, under the
# part that made the reply, with the context bar's two numbers in its
# fields.
REPLY_ENTRY = PROVIDER.entry(Provider.submit.__name__)
REPLY_PARTS = frozenset({CHAT_TURN_PART, FIRST_WORDS_PART})


# The generic proxy.


class Recorded:
    """inner, with every call of a callable member recorded.

    Each call is recorded as one entry, <part>.<member>, under caller, by
    table's describers, and forwarded unchanged: its result is returned,
    and what it raised is raised again, the same object. Other attributes
    are read from inner, and every attribute set is set on inner, so what
    the composition root sets on an adapter after wiring reaches it. stamp
    is how an entry learns its message: "context", from the call's own
    thread, or "current", from the message being answered when the
    thread has none. With failures_alone, a call that succeeds leaves no
    entry, for a caller whose calls each go with one that has its own."""

    __slots__ = ("inner", "_part", "_caller", "_recorder", "_table",
                 "_stamp", "_failures_alone")

    def __init__(self, inner: Any, caller: str, recorder: "Recorder",
                 table: Table, *, stamp: str = "context",
                 failures_alone: bool = False) -> None:
        object.__setattr__(self, "inner", inner)
        object.__setattr__(self, "_part", table.part)
        object.__setattr__(self, "_caller", caller)
        object.__setattr__(self, "_recorder", recorder)
        object.__setattr__(self, "_table", table)
        object.__setattr__(self, "_stamp", stamp)
        object.__setattr__(self, "_failures_alone", failures_alone)

    def __getattr__(self, name: str) -> Any:
        value = getattr(self.inner, name)
        if name.startswith("_") or not callable(value):
            return value
        return _recording(self, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.inner, name, value)

    def __repr__(self) -> str:
        return f"Recorded({self._part}, caller={self._caller})"


# The members being called through a proxy on this thread, by their inner
# object and name.
_CALLING = threading.local()


def _recording(proxy: Recorded, name: str) -> Callable[..., Any]:
    """Return member name of the proxy's inner, looked up at call time and
    recorded. A call of the same member of the same inner from within it,
    as when a replacement calls the member it replaced, goes to the member
    of inner's class."""
    recorder = proxy._recorder

    def call(*args: Any, **kwargs: Any) -> Any:
        inner = proxy.inner
        key = (id(inner), name)
        calling = getattr(_CALLING, "keys", None)
        if calling is None:
            calling = _CALLING.keys = set()
        nested = key in calling
        own = getattr(type(inner), name, None) if nested else None
        method = own.__get__(inner, type(inner)) \
            if own is not None and hasattr(own, "__get__") \
            else getattr(inner, name)
        if not nested:
            calling.add(key)
        # The message the call's work belongs to: the one being answered
        # as it begins, however late it ends.
        held = recorder._held(proxy._stamp)
        began = time.monotonic()
        try:
            result = method(*args, **kwargs)
        except BaseException as error:
            recorder._called(proxy, name, Call(args, kwargs, error=error),
                             began, held)
            raise
        finally:
            if not nested:
                calling.discard(key)
        recorder._called(proxy, name, Call(args, kwargs, result), began, held)
        return result

    call.__name__ = name
    call.__recorded__ = True  # type: ignore[attr-defined]
    return call


def recorded(function: Callable[..., Any]) -> bool:
    """Whether function is one of the Recorder's wrappers, or a member of a
    proxy."""
    return getattr(function, "__recorded__", False) is True


def _mark(function: Callable[..., Any]) -> Callable[..., Any]:
    function.__recorded__ = True  # type: ignore[attr-defined]
    return function


# The Recorder.


class Recorder:
    """Records Theophilus's entries into log, at the times clock gives.

    It records the proxies' entries, the use cases' wrappers, Guardrails'
    decisions and its watcher, the agent's activity in a run, and the files
    the agent presents. search_tool and present_tool are the search tool's
    and the present tool's full names, as the Model calls them."""

    def __init__(self, log: Log, *,
                 clock: Callable[[], datetime] =
                 lambda: datetime.now().astimezone(),
                 search_tool: str | None = None,
                 present_tool: str | None = None) -> None:
        self.log = log
        self.clock = clock
        self.search_tool = search_tool
        self.present_tool = present_tool
        self._lock = threading.Lock()
        self._current: Correlation | None = None
        # Each waiting permission request's ID, with its message's
        # Correlation and its call's ID, newest last.
        self._requests: OrderedDict[str, tuple[Correlation, str | None]] = \
            OrderedDict()
        # Each tool call, by its ID, with when it was made.
        self._calls: OrderedDict[str, float] = OrderedDict()

    # Recording.

    def record(self, component: str, name: str, level: str = "info", *,
               message_id: str | None = None, session: str | None = None,
               task: int | None = None, duration_ms: int | None = None,
               outcome: str | None = None,
               fields: Mapping[str, Value] | None = None,
               stamp: str | None = None,
               held: Correlation | None = None) -> None:
        """Record one entry, stamped with its message, session and task from
        held, or by stamp when held is None. Never raises."""
        try:
            tries = _TRIES.get()
            if tries is not None and tries.said_before(
                    component, name, outcome, (fields or {}).get("reason")):
                return
            if held is None and stamp is not None:
                held = self._held(stamp)
            if held is not None:
                message_id = message_id or held.message_id
                session = session or held.session
                task = task if task is not None else held.task
            self.log.record(Entry(
                time=self.clock(), component=component, name=name,
                level=level,  # type: ignore[arg-type]
                message_id=_unmarked(message_id)
                if _identifier(message_id) else None,
                session=_unmarked(session) if _identifier(session) else None,
                task=task if _whole(task) else None,
                duration_ms=duration_ms, outcome=outcome,
                fields={key: value for key, value in (fields or {}).items()
                        if value is not None and fits(key, value)}))
        except Exception:
            pass

    def proxy(self, inner: Any, caller: str, part: str, *,
              stamp: str = "context",
              failures_alone: bool = False) -> Recorded:
        """Put inner behind a proxy of its own for caller, recorded by
        part's table."""
        return Recorded(inner, caller, self, TABLES[part], stamp=stamp,
                        failures_alone=failures_alone)

    def bound(self) -> Callable[[], None]:
        """Tie what this thread records from now on to the message being
        answered now, or to none.

        The Tool server calls it as each request arrives, so a call that
        outlives its turn stays with its own message. Returns the function
        that releases it."""
        held = self._held("current")
        token = _CORRELATION.set(
            Correlation(held.message_id, held.session) if held is not None
            else Correlation())
        return lambda: _CORRELATION.reset(token)

    def answering(self, guardrails: Any) -> "Answering":
        """Return Guardrails for the API server: a user's answer to a
        permission request, and what it saves, belong to that request's
        message."""
        return Answering(guardrails, self)

    def _request_held(self, ident: Any) -> Correlation | None:
        with self._lock:
            found = self._requests.get(ident) if isinstance(ident, str) \
                else None
        return None if found is None else found[0]

    def presenting(self, board: Board) -> "Presenting":
        """Return the file board for the Tool server: each file presented is
        recorded as it is published."""
        return Presenting(board, self)

    def stamped(self) -> "Stamped":
        """Return the log for a part whose entries come from its own threads
        during a turn: each entry that names no message is stamped with the
        message being answered."""
        return Stamped(self)

    def _held(self, stamp: str) -> Correlation | None:
        held = _CORRELATION.get()
        if held is None and stamp == "current":
            with self._lock:
                held = self._current
        return held

    def _called(self, proxy: Recorded, name: str, call: Call,
                began: float, held: Correlation | None) -> None:
        """Record a call through a proxy. Never raises."""
        try:
            duration = _milliseconds(began)
            table = proxy._table
            member = table.members.get(name, Member())
            if proxy._failures_alone and _ok(call) or \
                    not _safely(member.recorded, call, True):
                return
            if member.correlate is not None and held is not None:
                try:
                    member.correlate(call, held)
                except Exception:
                    pass
            if call.error is None:
                level = member.level(call) if callable(member.level) \
                    else member.level
                outcome = "ok"
            else:
                level = "warning" if isinstance(call.error, table.refusals) \
                    else "error"
                outcome = _class(call.error)
            fields = dict(_safely(member.fields, call, {}))
            reason = getattr(call.error, "reason", None)
            if _is_word(reason) and "reason" not in fields:
                # The word an error carries in place of its message.
                fields["reason"] = reason
            session = _safely(member.session, call, None)
            task = _safely(member.task, call, None)
            several = _safely(member.each, call, []) \
                if member.each is not None else []
            component, caller = (table.part, {"caller": proxy._caller}) \
                if table.own else (proxy._caller, {})
            for each in several or [{}]:
                self.record(component, table.entry(name), level,
                            session=session, task=task, duration_ms=duration,
                            outcome=outcome,
                            fields={**caller, **fields, **each}, held=held)
        except Exception:
            pass

    # Reading back.

    def last_reply(self, session: str, messages: Sequence[Any]
                   ) -> tuple[str, int | None, int | None] | None:
        """Return the conversation ID and context numbers of session's last
        reply, as the log keeps them, or None.

        messages are the session's, as the conversation is read back. The log
        is read for the turns of the RECALL_LOOKS recorded last, by their
        numbers and never by their times, that hold a conversation ID. The
        first with a REPLY_ENTRY of REPLY_PARTS that succeeded, in this
        session, gives the numbers; a failed turn is passed over, and so is a
        reply that leaves those of the one before it. A number that is not
        whole reads as None. Raises LogUnavailable when the log cannot be
        read."""
        looked = 0
        for message in sorted(messages, key=lambda message: message.number,
                              reverse=True):
            conversation_id = message.conversation_id
            if not _identifier(conversation_id):
                continue
            looked += 1
            if looked > RECALL_LOOKS:
                break
            for kept in reversed(self.log.read_message(
                    _unmarked(conversation_id))):
                entry = kept.entry
                if entry.name == REPLY_ENTRY and entry.outcome == "ok" and \
                        entry.component in REPLY_PARTS and \
                        entry.session == _unmarked(session):
                    numbers = _reply_of(entry).context
                    if numbers is not None:
                        return (conversation_id, *numbers)
        return None

    # The message being answered.

    def _set_current(self, held: Correlation) -> None:
        with self._lock:
            self._current = held

    def _clear_current(self, held: Correlation) -> None:
        with self._lock:
            if self._current is held:
                self._current = None

    # The use cases' wrappers.

    def chat(self, chat: Callable[..., Any]) -> Callable[..., Any]:
        """Wrap the Chat turn: set its message's Correlation for the call, on
        its thread and as the message being answered, and record its began
        and ended, with the cause of a reply that was ended before it was
        whole, and whether anything was kept of it."""
        def recorded_chat(*args: Any, **kwargs: Any) -> Any:
            given = args[1] if len(args) > 1 else \
                kwargs.get("conversation_id")
            held = Correlation(message_id=_unmarked(given)
                               if _identifier(given) else None)
            token = _CORRELATION.set(held)
            self._set_current(held)
            began = time.monotonic()
            try:
                self.record(CHAT_TURN_PART, "began", "debug", held=held)
                try:
                    reply = chat(*args, **kwargs)
                except BaseException as error:
                    if isinstance(error, AlreadySent):
                        _set_session(error.session, held)
                    refused = isinstance(error, (
                        NoNames, MessageRefused, AlreadySent,
                        ConversationIdTaken, AttachmentRefused))
                    self.record(CHAT_TURN_PART, "ended",
                                "warning" if refused else "error",
                                duration_ms=_milliseconds(began),
                                outcome=_class(error), held=held)
                    raise
                ended = reply.ended
                self.record(CHAT_TURN_PART, "ended", "info",
                            duration_ms=_milliseconds(began), outcome="ok",
                            fields={"cause": ended and ended.cause,
                                    "created": held.kept},
                            held=held)
                return reply
            finally:
                self._clear_current(held)
                _CORRELATION.reset(token)
        return _mark(recorded_chat)

    def first_words(self, first_words: Callable[..., Any]
                    ) -> Callable[..., Any]:
        """Wrap First words: set a Correlation of its own, tied to the first
        words' conversation ID, FIRST_WORDS, on its thread and as the
        message being answered, and record its began and ended.

        ended says whether the words were recorded (created) or what went
        wrong (its class). The instruction and the words are never in an
        entry."""
        def recorded_first_words(*args: Any, **kwargs: Any) -> Any:
            held = Correlation(message_id=FIRST_WORDS)
            token = _CORRELATION.set(held)
            self._set_current(held)
            began = time.monotonic()
            try:
                self.record(FIRST_WORDS_PART, "began", "debug", held=held)
                try:
                    reply = first_words(*args, **kwargs)
                except BaseException as error:
                    # A name changed during the run is no failure: the
                    # words are written again.
                    level = "info" if isinstance(error, NamesChanged) else \
                        "warning" if isinstance(
                            error, (Unavailable, NothingSaid)) else "error"
                    self.record(FIRST_WORDS_PART, "ended", level,
                                duration_ms=_milliseconds(began),
                                outcome=_class(error), held=held)
                    raise
                self.record(FIRST_WORDS_PART, "ended",
                            "info" if reply is not None else "debug",
                            duration_ms=_milliseconds(began), outcome="ok",
                            fields={"created": reply is not None}, held=held)
                return reply
            finally:
                self._clear_current(held)
                _CORRELATION.reset(token)
        return _mark(recorded_first_words)

    def naming(self, naming: Callable[..., Any]) -> Callable[..., Any]:
        """Wrap Naming: record its run, and which name was refused."""
        def recorded_naming(*args: Any, **kwargs: Any) -> Any:
            began = time.monotonic()
            try:
                result = naming(*args, **kwargs)
            except BaseException as error:
                refused = isinstance(error, (NameRefused, NameTaken,
                                             TypeError, ValueError))
                said = getattr(error, "field", None)
                self.record("naming", "ran", "warning" if refused else "error",
                            duration_ms=_milliseconds(began),
                            outcome=_class(error),
                            fields={"field": said if said in ("agent", "user")
                                    else None})
                raise
            self.record("naming", "ran", duration_ms=_milliseconds(began),
                        outcome="ok")
            return result
        recorded_naming.__wrapped__ = naming  # type: ignore[attr-defined]
        return _mark(recorded_naming)

    def wrap_up(self, wrap_up: Callable[[str], None],
                caller: str) -> Callable[[str], None]:
        """Wrap Wrap-up, as caller calls it: record its run under the
        session it closes."""
        def recorded_wrap_up(session: str, *args: Any, **kwargs: Any) -> None:
            began = time.monotonic()
            try:
                wrap_up(session, *args, **kwargs)
            except BaseException as error:
                self.record("wrap_up", "ran", "error", session=session,
                            duration_ms=_milliseconds(began),
                            outcome=_class(error), fields={"caller": caller},
                            stamp="context")
                raise
            self.record("wrap_up", "ran", session=session,
                        duration_ms=_milliseconds(began), outcome="ok",
                        fields={"caller": caller}, stamp="context")
        return _mark(recorded_wrap_up)

    def wake(self, wake: Callable[[], None], by: str) -> Callable[[], None]:
        """Wrap the Worker's wake, as by calls it, and record it."""
        def recorded_wake() -> None:
            wake()
            self.record("worker", "woken", "debug", fields={"by": by})
        return _mark(recorded_wake)

    def memory_task(self, memory_task: Callable[..., bool]
                    ) -> Callable[..., bool]:
        """Wrap the Memory task: set a Correlation of its own, which
        next_task fills with the task's ID, and record its run."""
        def recorded_memory_task(*args: Any, **kwargs: Any) -> bool:
            held = Correlation()
            token = _CORRELATION.set(held)
            began = time.monotonic()
            try:
                ran = memory_task(*args, **kwargs)
            except BaseException as error:
                self.record("memory_task", "ran",
                            "warning" if isinstance(error, Unavailable)
                            else "error", duration_ms=_milliseconds(began),
                            outcome=_class(error), held=held)
                raise
            finally:
                _CORRELATION.reset(token)
            self.record("memory_task", "ran", "info" if ran else "debug",
                        duration_ms=_milliseconds(began), outcome="ok",
                        fields={"ran": bool(ran)}, held=held)
            return ran
        return _mark(recorded_memory_task)

    def passing(self, function: Callable[..., Any]) -> Callable[..., Any]:
        """Mark function as recorded: it records nothing of its own and
        calls only recorded parts."""
        def passed(*args: Any, **kwargs: Any) -> Any:
            return function(*args, **kwargs)
        return _mark(passed)

    # The modules.

    def module_left_out(self, id: Any, reason: str) -> None:
        """Record that a module of the install's list is left out, as
        theophilus · module_left_out, a warning, by its ID, where it has one,
        and why that is refused as a server's name."""
        self.record("theophilus", "module_left_out", "warning",
                    fields={**_server_named({"name": id}),
                            "reason": _word(reason)})

    def operations_left_out(self, id: str, tool: str, reason: str) -> None:
        """Record that operations of a module are left out of what a look
        found, as provider · module_operations_left_out, a warning, by the
        module's ID, the one full name that they have in a run, and why."""
        self.record("provider", "module_operations_left_out", "warning",
                    stamp="context",
                    fields={**_server_named({"name": id}),
                            "tool": _bounded(tool, NAME_LENGTH),
                            "reason": _word(reason)})

    def modules_unused(self, reason: str) -> None:
        """Record that the install's list gives no module, as theophilus ·
        modules_unused, a warning, with why in a word."""
        self.record("theophilus", "modules_unused", "warning",
                    fields={"reason": _word(reason)})

    # The panels that the modules offer.

    def panels_listed(self, id: str, count: int) -> None:
        """Record that a module's panels were listed, as the stream of their
        changes was opened, as dashboard · panels_listed, by the module's ID
        and how many of those that it offers stand."""
        self.record("dashboard", "panels_listed",
                    fields={**_server_named({"name": id}), "count": count})

    def panels_cut(self, id: str, most: int) -> None:
        """Record that a module lists more panels than are taken, as dashboard
        · panels_cut, a warning, by the module's ID and how many are, which
        are the first of them. It is said once for each listing."""
        self.record("dashboard", "panels_cut", "warning",
                    fields={**_server_named({"name": id}), "count": most})

    def panels_lost(self, id: str, reason: str) -> None:
        """Record that a stream of the changes of a module's panels, which was
        open, is no more, as dashboard · panels_lost, a warning, by the
        module's ID and why. That it cannot be opened again is not recorded:
        panels_listed says once it is."""
        self.record("dashboard", "panels_lost", "warning",
                    fields={**_server_named({"name": id}),
                            "reason": _word(reason)})

    def panel_left_out(self, panel: str) -> None:
        """Record that a panel which a module offers is left out, since what
        the module says of it is no definition, as dashboard · panel_left_out,
        a warning, by the ID that it would have on the dashboard."""
        self.record("dashboard", "panel_left_out", "warning",
                    fields={"panel": _panel(panel)})

    def panel_icon_refused(self, panel: str) -> None:
        """Record that a panel stands without the icon that its module gave,
        which is refused, as dashboard · panel_icon_refused, a warning, by the
        panel's ID."""
        self.record("dashboard", "panel_icon_refused", "warning",
                    fields={"panel": _panel(panel)})

    def saved_panels_unread(self, reason: str) -> None:
        """Record that the file of the panels which the modules last offered
        could not be read and counts as none, as dashboard ·
        saved_panels_unread, a warning, with why in a word."""
        self.record("dashboard", "saved_panels_unread", "warning",
                    fields={"reason": _word(reason)})

    def saved_panels_unkept(self, reason: str, error: OSError | None) -> None:
        """Record that that file could not be written, as dashboard ·
        saved_panels_unkept, a warning, with why in a word, and the system's
        name for it where the system did not do it."""
        self.record("dashboard", "saved_panels_unkept", "warning",
                    fields={"reason": _word(reason),
                            "errno": None if error is None else
                            errno.errorcode.get(error.errno)})

    # The dashboard.

    def order_ignored(self) -> None:
        """Record that the order in the dashboard's file is of another
        shape and counts as none, as dashboard · order_ignored, a warning:
        no failed read, since what is shown is read all the same. Never what
        the order holds."""
        self.record("dashboard", "order_ignored", "warning", stamp="context")

    def size_ignored(self) -> None:
        """Record the same of the sizes there, as dashboard · size_ignored.
        Never what they hold."""
        self.record("dashboard", "size_ignored", "warning", stamp="context")

    def filling(self, fill: Callable[..., Any]) -> Callable[..., Any]:
        """Wrap the filling of a panel: record each as dashboard ·
        panel_filled, by the panel's ID, how long it took, and how many
        blocks, groups, things, items and pairs of it did not fit and were
        dropped, the count of what waits for the user and the time it is of
        among them where either was, at warning when any was. One that could
        not be filled is recorded by the error's class, with the reason of a
        NotFilled and that one's cause, each a word, and where any other
        happened. Never a word of a panel, nor the sentence that whoever was
        read gave for why.

        A panel whose source is asked as it is filled took as long as that. A
        source of this one read of the dashboard was asked before any panel
        was filled, so how long a panel of it took is what it says, and none
        where it says nothing of it."""
        def recorded_filling(definition: Any, tool: Any,
                             of_this_read: Mapping[str, Any]) -> Any:
            began = time.monotonic()
            panel = _panel(definition.id)

            def took(came_to: Any) -> int | None:
                if definition.source not in of_this_read:
                    return _milliseconds(began)
                said = getattr(came_to, "took", None)
                return None if said is None else _of_seconds(said)
            try:
                filled = fill(definition, tool, of_this_read)
            except BaseException as error:
                expected = isinstance(error, NotFilled)
                self.record("dashboard", "panel_filled",
                            "warning" if expected else "error",
                            duration_ms=took(error),
                            outcome=_class(error), stamp="context",
                            fields={"panel": panel,
                                    **({"reason": _word(error.reason),
                                        "cause": _word(error.cause)}
                                       if expected else
                                       {"trace": trace_of(error)})})
                raise
            self.record("dashboard", "panel_filled",
                        "warning" if filled.dropped else "debug",
                        duration_ms=took(filled), outcome="ok",
                        stamp="context",
                        fields={"panel": panel, "dropped": filled.dropped})
            return filled
        return _mark(recorded_filling)

    # What a message quotes.

    def quotes_failed(self, panel: str, error: BaseException) -> None:
        """Record that what hears the quotes of a panel failed, as chat_turn
        · quotes_failed, an error, by the panel's ID, the error's class and
        where it happened. Never its message, nor a word of what is quoted.
        """
        self.record(CHAT_TURN_PART, "quotes_failed", "error",
                    outcome=_class(error), stamp="context",
                    fields={"panel": _panel(panel),
                            "trace": trace_of(error)})

    def answers_unchecked(self, panel: str, error: BaseException) -> None:
        """Record that a panel could not be looked through for what a message
        with no reply had answered, as dashboard · answers_unchecked, an
        error, kept as quotes_failed keeps one. It is no part of a Chat turn's
        own, since the server looks as it starts too."""
        self.record("dashboard", "answers_unchecked", "error",
                    outcome=_class(error), stamp="context",
                    fields={"panel": _panel(panel),
                            "trace": trace_of(error)})

    # Guardrails.

    def permissions(self, request: Callable[..., Any]) -> Callable[..., Any]:
        """Wrap Guardrails' request as the permission tool calls it.

        An immediate decision is recorded as decided, with why. A request
        put to the user is mapped by its ID to its message, for the entries
        that follow."""
        def recorded_request(tool_name: Any, input: Any,
                             tool_use_id: Any = None) -> Any:
            held = self._held("current")
            snapshot = Correlation(held.message_id, held.session) \
                if held is not None else Correlation()
            call = tool_use_id if _is_word(tool_use_id) else None
            began = time.monotonic()
            try:
                asked = request(tool_name, input, tool_use_id)
            except BaseException as error:
                self.record("guardrails", "decided", "error",
                            duration_ms=_milliseconds(began),
                            outcome=_class(error), held=snapshot,
                            fields={"call": call, **_tool(tool_name)})
                raise
            if isinstance(asked, Decided):
                by = getattr(asked, "by", None)
                answer = (asked.result or {}).get("behavior")
                self.record("guardrails", "decided",
                            "warning" if by in REFUSING else "info",
                            duration_ms=_milliseconds(began),
                            outcome="ok", held=snapshot,
                            fields={"by": _word(by),
                                    "answer": _word_in(answer,
                                                       {"allow", "deny"}),
                                    "call": call, **_tool(tool_name),
                                    **self.subject(tool_name, input)})
            else:
                ident = getattr(asked, "id", None)
                if isinstance(ident, str):
                    with self._lock:
                        self._requests[ident] = (snapshot, call)
                        while len(self._requests) > REMEMBERED:
                            self._requests.popitem(last=False)
            return asked
        return _mark(recorded_request)

    def watcher(self, event: Waiting | Settled) -> None:
        """Guardrails' watcher: record a request that starts to wait, is
        settled or is withdrawn, each stamped with its message by its ID."""
        try:
            with self._lock:
                snapshot, call = self._requests.get(event.id, (None, None))
            request = _word(event.id)
            if isinstance(event, Waiting):
                self.record("guardrails", "waiting", held=snapshot,
                            fields={"request": request, "call": call,
                                    **_tool(event.tool),
                                    **self.subject(event.tool, event.input),
                                    "offered": len(event.offered),
                                    "seconds_left": int(event.seconds_left),
                                    "run_under_setting":
                                        event.run_under_setting is True})
            elif event.withdrawn is not None:
                self.record("guardrails", "withdrawn", "warning",
                            held=snapshot,
                            fields={"request": request, "call": call,
                                    "reason": _word(event.withdrawn)})
            else:
                self.record("guardrails", "settled", held=snapshot,
                            fields={"request": request, "call": call,
                                    "answer": _word(event.answer),
                                    "by": _word(event.by)})
        except Exception:
            pass

    # The agent's activity in a run.

    def activity(self, activity: Any) -> None:
        """Record what a message's run did, as the provider's adapter reads
        it from the stream, on the caller's thread, stamped with its message.

        Nothing of an input is kept but what subject keeps. A call of a
        subagent's, and its result, are kept as the agent's own are, with
        the subagent's ID, or UNKNOWN_SUBAGENT. No text, thinking or tool
        result ever reaches here, and no word of a subagent's."""
        try:
            kind = activity.kind
            facts = dict(activity.facts or {})
            if kind == "run_started":
                self.record("provider", "run_started", "debug",
                            stamp="context", fields={
                                "model": _word(facts.get("model")),
                                "resumed": _flag(facts.get("resumed")),
                                "tools": _count(facts.get("tools")),
                                "servers_seen": _bounded(
                                    facts.get("servers"), SERVERS_CUT),
                                "version": _word(facts.get("version"))})
            elif kind == "slow_to_start":
                # A message's run whose servers held up its start past the
                # adapter's SLOW_START_S: how long, and each server's name
                # and state, so the slow one can be seen.
                took = _count(facts.get("waited_ms"))
                self.record("provider", "slow_to_start", "warning",
                            stamp="context", duration_ms=took, fields={
                                "waited_ms": took,
                                "servers_seen": _bounded(
                                    facts.get("servers"), SERVERS_CUT)})
            elif kind == "server_skipped":
                # A server of the MCP server list left out of a run, by its
                # name, with why in a word.
                self.record("provider", "server_skipped", "warning",
                            stamp="context", fields={
                                "server": _bounded(facts.get("server"),
                                                   HOST_CUT),
                                "reason": _word(facts.get("reason"))})
            elif kind == "conversation_started":
                self.record("provider", "conversation_started",
                            stamp="context")
            elif kind == "model_call":
                self.record("agent", "model_call", "debug", stamp="context",
                            fields={**_counted(facts, (
                                "input_tokens", "output_tokens",
                                "cache_read_tokens", "cache_write_tokens")),
                                "stop_reason": _word(
                                    facts.get("stop_reason"))})
            elif kind == "tool_called":
                call = activity.call if _is_word(activity.call) else None
                if call is not None:
                    with self._lock:
                        self._calls[call] = time.monotonic()
                        while len(self._calls) > REMEMBERED:
                            self._calls.popitem(last=False)
                self.record("agent", "tool_called", stamp="context",
                            fields={**_tool(activity.tool), "call": call,
                                    "subagent": _subagent(activity.subagent),
                                    **self.subject(activity.tool,
                                                   activity.input)})
            elif kind == "tool_returned":
                call = activity.call if _is_word(activity.call) else None
                with self._lock:
                    made = self._calls.pop(call, None) \
                        if call is not None else None
                error = activity.error is True
                self.record("agent", "tool_returned",
                            "warning" if error else "debug", stamp="context",
                            duration_ms=None if made is None
                            else _milliseconds(made),
                            fields={**_tool(activity.tool), "call": call,
                                    "subagent": _subagent(activity.subagent),
                                    "result": "error" if error else "ok",
                                    "decision": _word(activity.source)})
            elif kind == "run_ended":
                outcome, cause = facts.get("outcome"), facts.get("cause")
                # A run that ended well with work it had begun not done, or
                # with a subagent that failed, is a warning, since its reply
                # may show no sign of it. One that somebody asked to end is
                # no fault, so its end is kept as information.
                unfinished = facts.get("unfinished") is True
                lost = unfinished or _count(facts.get("subagents_failed"))
                level = "info" if cause in ASKED_FOR else \
                    ("warning" if lost else "info") \
                    if outcome in (None, "ok") else \
                    "warning" if outcome == "Unavailable" else "error"
                self.record("provider", "run_ended", level, stamp="context",
                            duration_ms=_count(facts.get("duration_ms")),
                            outcome=_word(outcome) or "ok",
                            fields={"subtype": _word(facts.get("subtype")),
                                    "terminal_reason": _word(
                                        facts.get("terminal_reason")),
                                    "reason": _word(facts.get("reason")),
                                    "cause": _word(cause),
                                    **_counted(facts, (
                                        "turns", "api_error_status",
                                        "denials", "exit_code",
                                        "timed_out_after", "silent_after",
                                        "subagents", "subagents_failed",
                                        "cut", "total_input_tokens",
                                        "total_output_tokens",
                                        "total_cache_read_tokens",
                                        "total_cache_write_tokens",
                                        "input_tokens", "output_tokens",
                                        "cache_read_tokens",
                                        "cache_write_tokens")),
                                    **({"unfinished": True} if unfinished
                                       else {})})
        except Exception:
            pass

    def subject(self, tool: Any, input: Any) -> dict[str, Value]:
        """Return what is kept of a tool call, by the tool.

        A shell command: the command, masked, and whether it runs in the
        background. A file: its path. A search of files: its path and the
        files it takes, Glob's pattern or Grep's glob, but never Grep's
        regular expression, which may hold the text searched for. A fetch:
        the host. The search tool: the key, and whether it asks for a later
        page. The present tool: the path, as a file's. Any other tool:
        nothing."""
        if not isinstance(tool, str) or not isinstance(input, Mapping):
            return {}
        if tool == BASH:
            command = input.get("command")
            return {"command": masked(command)
                    if isinstance(command, str) and command else None,
                    "background": input.get("run_in_background")
                    if isinstance(input.get("run_in_background"), bool)
                    else None}
        if tool in FILE_TOOLS:
            return {"path": _bounded(input.get("file_path"), PATH_CUT)}
        if tool == GLOB:
            return {"pattern": _bounded(input.get("pattern"), PATH_CUT),
                    "path": _bounded(input.get("path"), PATH_CUT)}
        if tool == GREP:
            return {"glob": _bounded(input.get("glob"), PATH_CUT),
                    "path": _bounded(input.get("path"), PATH_CUT)}
        if tool == WEB_FETCH:
            return {"host": host(input.get("url"))}
        if self.present_tool is not None and tool == self.present_tool:
            return {"path": _bounded(input.get("path"), PATH_CUT)}
        if self.search_tool is not None and tool == self.search_tool:
            found: dict[str, Value] = {}
            keys = [key for key in SEARCH_KEYS
                    if isinstance(input.get(key), str)]
            if len(keys) == 1:
                found["key"] = keys[0]
            found["next_page"] = isinstance(input.get("before"), str)
            return found
        return {}


class Answering:
    """Guardrails as the API server gets it.

    Every member is Guardrails' own except answer, which runs tied to the
    message of the request it answers, so the grants it saves are
    recorded under that message. Every other call the App makes (a grant
    removed, the setting changed, the settings read) belongs to no
    message."""

    def __init__(self, guardrails: Any, recorder: Recorder) -> None:
        self._guardrails = guardrails
        self._recorder = recorder

    def __getattr__(self, name: str) -> Any:
        return getattr(self._guardrails, name)

    def answer(self, ident: Any, answer: Any) -> Any:
        held = self._recorder._request_held(ident)
        token = _CORRELATION.set(held if held is not None else Correlation())
        try:
            return self._guardrails.answer(ident, answer)
        finally:
            _CORRELATION.reset(token)


class Presenting:
    """The file board, for the Tool server, whose present tool publishes
    each file it presents: each is recorded first, as tool_server ·
    file_presented, by its path relative to the Workspace, cut as a file
    tool's path is, and never its name, its ID or its bytes. The entry is
    stamped with the message the Tool server's request belongs to."""

    def __init__(self, board: Board, recorder: Recorder) -> None:
        self._board = board
        self._recorder = recorder

    def publish(self, turn: str, attachment: Attachment) -> None:
        self._recorder.record(
            "tool_server", "file_presented", stamp="context",
            fields={"path": _bounded(attachment.path, PATH_CUT)})
        self._board.publish(turn, attachment)


class Stamped:
    """The log for the Tool server and Guardrails.

    An entry that names no message is stamped with the message its
    thread's work belongs to, and its session: for a Tool server request,
    the message being answered when it arrived. Reads go to the log."""

    def __init__(self, recorder: Recorder) -> None:
        self._recorder = recorder

    def record(self, entry: Entry) -> None:
        try:
            held = self._recorder._held("context")
            if held is not None and entry.message_id is None and \
                    entry.task is None:
                entry = Entry(entry.time, entry.component, entry.name,
                              entry.level, held.message_id,
                              entry.session or held.session, entry.task,
                              entry.duration_ms, entry.outcome, entry.fields)
            self._recorder.log.record(entry)
        except Exception:
            pass

    def read(self, **given: Any) -> Any:
        return self._recorder.log.read(**given)

    def read_message(self, message_id: str, limit: int = 1000) -> Any:
        return self._recorder.log.read_message(message_id, limit)

    def dropped(self) -> int:
        return self._recorder.log.dropped()

    def close(self, timeout: float) -> None:
        self._recorder.log.close(timeout)


# The masking of a shell command.
#
# Each rule is a scan that looks at each character a bounded number of
# times, so masking takes time in proportion to the command's length, and
# at most COMMAND_READ characters are read. Each scan counts its work in a
# Work, one step per character it looks at, which a test reads; masked()
# discards the count.

# Most characters of a command the masking reads. The rest is cut before
# any rule runs, and counted in the mark more:<n>.
COMMAND_READ = 8000

HIDDEN = mark("hidden")

# Programs whose input is commands: a shell, an interpreter, or a program
# that hands its input to a remote shell. A here-document read by one of
# them, as the input of its command or of a later one in its pipeline, is
# kept and masked as commands. Any other is data, and becomes a count of
# its lines. A versioned name, such as python3.11 or perl5.30, counts as
# its program's.
READERS = frozenset({
    "sh", "bash", "zsh", "dash", "ksh", "mksh", "ash", "yash", "fish",
    "csh", "tcsh", "busybox", "python", "python2", "python3", "pypy",
    "pypy3", "node", "nodejs", "deno", "bun", "ruby", "perl", "php", "lua",
    "luajit", "tclsh", "wish", "Rscript", "osascript", "pwsh", "powershell",
    "ssh"})
_VERSIONED = re.compile(r"(python|pypy|node|ruby|perl|php|lua)[0-9.]+")

# Programs that run the command that follows them, skipped to find the
# program a here-document is the input of; each with its options that take
# a value.
PREFIXES = {"sudo": {"-u", "-g", "-C", "-D", "-h", "-p", "-r", "-t", "-U"},
            "doas": {"-u", "-C"}, "env": {"-u", "-C", "-S"},
            "command": set(), "exec": {"-a"}, "nohup": set(), "time": set(),
            "nice": {"-n"}, "ionice": {"-c", "-n", "-p"},
            "timeout": {"-s", "-k"}, "caffeinate": {"-t", "-w"},
            "stdbuf": {"-i", "-o", "-e"}}

# How deep a here-document read as commands is searched for here-documents
# of its own.
NESTED = 3

# Headers that carry a credential, in lower case, longest first.
CREDENTIAL_HEADERS = ("proxy-authorization", "authorization", "x-auth-token",
                      "x-api-key", "cookie")

# The words a secret's name holds, and the most characters a search for
# them reads from one place.
_SECRET_WORD = re.compile(
    r"token|secret|passw(?:or)?d|api[_-]?key|access[_-]?key|"
    r"private[_-]?key|credential|cookie|auth", re.IGNORECASE)
_SECRET_SPAN = len("private_key")

# Flags whose value is a user, with a password after its colon.
USER_FLAGS = frozenset({"-u", "--user"})

# A name's characters; a key's, including a JWT's dots and base64's +/=;
# and a long run's, including the slash that divides it.
_NAME_RUN = re.compile(r"[A-Za-z0-9_.-]+")
_KEY_RUN = re.compile(r"[A-Za-z0-9_.+/=-]+")
_LONG_RUN = re.compile(r"[A-Za-z0-9+/=_-]+")
_ASSIGNED = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=.*", re.DOTALL)

# Fewest characters of a run with no slash that is hidden, and of a path
# part between slashes.
RUN_HIDDEN = 32
PART_HIDDEN = 20

_ALNUM = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
                   "0123456789")
_ALNUM_US = _ALNUM | {"_"}
_ALNUM_US_DASH = _ALNUM | {"_", "-"}
_ALNUM_DASH = _ALNUM | {"-"}
_UPPER_DIGIT = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")

# Known key shapes: prefixes, body characters, the fewest of them, and the
# exact count when it is fixed. A shape begins where no letter, digit or _
# precedes it; the first that fits wins.
SHAPES = (
    (("sk-ant-",), _ALNUM_US_DASH, 1, None),
    (("sk-",), _ALNUM_US_DASH, 10, None),
    (("ghp_", "gho_", "ghu_", "ghs_", "ghr_"), _ALNUM, 10, None),
    (("github_pat_",), _ALNUM_US, 10, None),
    (("glpat-",), _ALNUM_US_DASH, 10, None),
    (("xoxa-", "xoxb-", "xoxp-", "xoxr-", "xoxs-"), _ALNUM_DASH, 10, None),
    (("AKIA", "ASIA"), _UPPER_DIGIT, 16, 16),
    (("AIza",), _ALNUM_US_DASH, 20, None),
    (("ya29.",), _ALNUM_US_DASH, 1, None),
    (("npm_",), _ALNUM, 10, None),
    (("hf_",), _ALNUM, 10, None),
    (("tskey-",), _ALNUM_DASH, 10, None),
    (("sk_live_", "sk_test_", "rk_live_", "rk_test_"), _ALNUM, 10, None),
)
_JWT = "eyJ"


class Work:
    """The masking's work: one step for each character a rule looks at."""

    def __init__(self) -> None:
        self.steps = 0


def masked(command: str) -> str:
    """Return a shell command as the log keeps it, every line of it.

    Marks, each U+E000, a token and U+E001, replace what may be a secret or
    a file's text. First a NUL, half of a surrogate pair, U+E000 and U+E001
    each become U+FFFD, so a mark is Theophilus's alone, and the command is
    cut to COMMAND_READ characters. Then, in order:

      1. A here-document, found as the shell finds one, outside quotes,
         comments and arithmetic: its body is kept as commands when a
         shell or an interpreter (READERS) reads it, and otherwise becomes
         lines:<n>.
      2. A quoted string, single, double or $'...', whose text is longer
         than 40 characters becomes its quotes round chars:<n>.
      3. The value of a header that carries a credential, on its line or
         the next, becomes hidden.
      4. A URL's user information becomes hidden and @, and its query and
         fragment ? and hidden.
      5. The value of an assignment or a flag whose name holds token,
         secret, password, passwd, api key, access key, private key,
         credential, cookie or auth becomes hidden, after a line
         continuation or a here-string's <<< too; so does the password
         after a colon in the value of -u or --user.
      6. A token in a known key's shape (SHAPES, and a JWT) becomes hidden.
      7. A run of letters, digits and +=_- with no slash, of RUN_HIDDEN or
         more, holding a letter and a digit, becomes hidden. In a run with
         a slash, a path holding a letter and a digit, each part between
         slashes of PART_HIDDEN or more becomes hidden. A URL's host is
         never cut.
      8. It is cut once COMMAND_CUT of its own characters are kept, marks
         apart, with more:<n> for the n of its own characters cut, those
         cut before masking included."""
    return _masked(command, Work())


def _masked(command: str, work: Work) -> str:
    text = whole_text(command)
    work.steps += len(command)
    left = max(0, len(text) - COMMAND_READ)
    text = text[:COMMAND_READ]
    text = _here_documents(text, work)
    for rule in (_long_quotes, _headers, _urls, _named_values, _key_shapes,
                 _long_runs):
        text = rule(text, work)
    return _cut_marked(text, COMMAND_CUT, left, work)


# 1. Here-documents.


def _here_documents(text: str, work: Work, depth: int = 0) -> str:
    """Replace each here-document's body, found as the shell finds the
    operator, between its operator's line and its delimiter's. A body read
    by one of READERS is kept, its own here-documents found in turn; any
    other becomes lines:<n>."""
    scan = _Shell(text, work)
    out: list[str] = []
    size = len(text)
    while scan.at < size:
        found = scan.next_line(out)
        for delimiter, tabs, pipeline in found:
            scan.at = _body(text, scan.at, delimiter, tabs,
                            any(_reads_commands(_program(words))
                                for words in pipeline),
                            out, work, depth)
    return "".join(out)


class _Shell:
    """A scan of a command as the shell reads it, one line at a time: its
    quotes, comments, arithmetic, words, each pipeline's commands, and each
    line's here-document operators."""

    def __init__(self, text: str, work: Work) -> None:
        self.text = text
        self.work = work
        self.at = 0

    def next_line(self, out: list[str]) -> list[tuple[str, bool, list]]:
        """Copy one line of the command to out, through its line feed
        outside quotes. Returns each here-document opened on it: its
        delimiter, whether tabs are stripped, and its pipeline's commands,
        each as its words."""
        text, size, work = self.text, len(self.text), self.work
        word: list[str] = []
        state = {"in_word": False, "redirect": False}
        command: list[str] = []
        pipeline: list[list[str]] = []
        pipelines = [pipeline]
        opened: list[tuple[str, bool, list]] = []

        def end_word() -> None:
            if state["in_word"]:
                if state["redirect"]:
                    state["redirect"] = False
                else:
                    command.append("".join(word))
            word.clear()
            state["in_word"] = False

        def end_command() -> None:
            end_word()
            if command:
                pipelines[-1].append(list(command))
            command.clear()

        def end_pipeline() -> None:
            end_command()
            pipelines.append([])

        at = self.at
        while at < size:
            work.steps += 1
            c = text[at]
            if c == "\\":
                if text[at + 1:at + 2] == "\n":
                    out.append("\\\n")
                    at += 2
                    continue
                word.append(text[at + 1:at + 2])
                state["in_word"] = True
                out.append(text[at:at + 2])
                at += 2
                continue
            if c in "'\"" or (c == "$" and text[at + 1:at + 2] == "'"):
                end = _quote_end(text, at, work)
                word.append(text[at:end].replace("'", "").replace('"', ""))
                state["in_word"] = True
                out.append(text[at:end])
                at = end
                continue
            if c in " \t":
                end_word()
                out.append(c)
                at += 1
                continue
            if c == "#" and not state["in_word"]:
                end = text.find("\n", at)
                end = size if end < 0 else end
                work.steps += end - at
                out.append(text[at:end])
                at = end
                continue
            if (c == "$" and text[at + 1:at + 3] == "((") or \
                    (c == "(" and text[at + 1:at + 2] == "(" and
                     not state["in_word"]):
                end = text.find("))", at)
                end = size if end < 0 else end + 2
                work.steps += end - at
                word.append(text[at:end])
                state["in_word"] = True
                out.append(text[at:end])
                at = end
                continue
            if c == "|":
                if text[at + 1:at + 2] == "|":
                    end_pipeline()
                    out.append("||")
                    at += 2
                    continue
                end_command()
                taken = 2 if text[at + 1:at + 2] == "&" else 1
                out.append(text[at:at + taken])
                at += taken
                continue
            if c == "&" and text[at + 1:at + 2] == ">":
                end_word()
                state["redirect"] = True
                taken = 3 if text[at + 2:at + 3] == ">" else 2
                out.append(text[at:at + taken])
                at += taken
                continue
            if c == "&" or c in ";(){}":
                if c in "{}" and state["in_word"]:
                    word.append(c)
                    out.append(c)
                    at += 1
                    continue
                end_pipeline()
                taken = 2 if text[at:at + 2] in ("&&", ";;") else 1
                out.append(text[at:at + taken])
                at += taken
                continue
            if text.startswith("<<<", at):
                end_word()
                state["redirect"] = True
                out.append("<<<")
                at += 3
                continue
            if text.startswith("<<", at):
                end_word()
                start, at = at, at + 2
                tabs = text[at:at + 1] == "-"
                at += 1 if tabs else 0
                while at < size and text[at] in " \t":
                    work.steps += 1
                    at += 1
                delimiter, at = _delimiter(text, at, work)
                out.append(text[start:at])
                if delimiter:
                    opened.append((delimiter, tabs, pipelines[-1]))
                continue
            if c in "<>":
                end_word()
                state["redirect"] = True
                taken = 1
                while text[at + taken:at + taken + 1] in (">", "&", "|") \
                        and taken < 3:
                    taken += 1
                out.append(text[at:at + taken])
                at += taken
                continue
            if c == "\n":
                end_pipeline()
                out.append(c)
                self.at = at + 1
                return opened
            word.append(c)
            state["in_word"] = True
            out.append(c)
            at += 1
        end_pipeline()
        self.at = size
        return opened


def _quote_close(text: str, at: int, work: Work) -> int | None:
    """Return where the quoted string at at ends, past its closing quote,
    or None if it is left open. Single quotes take no escape; double
    quotes and $'...' take a backslash's."""
    ansi = text[at] == "$"
    quote = "'" if ansi else text[at]
    end = at + (2 if ansi else 1)
    size = len(text)
    while end < size:
        work.steps += 1
        if text[end] == "\\" and (ansi or quote == '"'):
            end += 2
            continue
        if text[end] == quote:
            return end + 1
        end += 1
    return None


def _quote_end(text: str, at: int, work: Work) -> int:
    """Return where the quoted string at at ends, or len(text) when it is
    left open."""
    end = _quote_close(text, at, work)
    return len(text) if end is None else end


def _delimiter(text: str, at: int, work: Work) -> tuple[str, int]:
    """Return a here-document's delimiter from at, its quotes taken off as
    the shell takes them, and where it ends."""
    word: list[str] = []
    size = len(text)
    while at < size and text[at] not in " \t\n;&|<>()":
        work.steps += 1
        if text[at] == "\\":
            word.append(text[at + 1:at + 2])
            at += 2
        elif text[at] in "'\"":
            end = _quote_end(text, at, work)
            word.append(text[at + 1:end - 1])
            at = end
        else:
            word.append(text[at])
            at += 1
    return "".join(word), at


def _body(text: str, at: int, delimiter: str, tabs: bool, commands: bool,
          out: list[str], work: Work, depth: int) -> int:
    """Copy a here-document's body to out, from at to its delimiter's line,
    kept as commands or as lines:<n>, then the delimiter's line with its
    line feed. Returns where the scan resumes. With no delimiter, the body
    runs to the end."""
    size, start, line = len(text), at, at
    while line < size:
        end = text.find("\n", line)
        end = size if end < 0 else end
        work.steps += end - line + 1
        shown = text[line:end]
        if (shown.lstrip("\t") if tabs else shown) == delimiter:
            _emit(text[start:line], commands, True, out, work, depth)
            out.append(text[line:end + 1])
            return end + 1
        line = end + 1
    _emit(text[start:], commands, False, out, work, depth)
    return size


def _emit(body: str, commands: bool, closed: bool, out: list[str],
          work: Work, depth: int) -> None:
    if commands:
        out.append(_here_documents(body, work, depth + 1)
                   if depth < NESTED else body)
        return
    lines = body.count("\n") + (1 if body and not body.endswith("\n")
                                else 0)
    out.append(mark(f"lines:{lines}"))
    if closed:
        out.append("\n")


def _program(words: list[str]) -> str | None:
    """Return the program a command runs, by name, past assignments and the
    programs that run what follows them."""
    at = 0
    while at < len(words):
        word = words[at]
        if _ASSIGNED.fullmatch(word):
            at += 1
            continue
        name = word.rsplit("/", 1)[-1]
        if name not in PREFIXES:
            return name
        taking = PREFIXES[name]
        at += 1
        while at < len(words) and (words[at].startswith("-") or
                                   _ASSIGNED.fullmatch(words[at]) or
                                   (name == "timeout" and
                                    words[at][:1].isdigit())):
            at += 2 if words[at] in taking else 1
    return None


def _reads_commands(program: str | None) -> bool:
    return program is not None and (program in READERS or
                                    _VERSIONED.fullmatch(program) is not None)


# 2. Long quotations.


def _long_quotes(text: str, work: Work) -> str:
    """Replace each quoted string, single, double or $'...', longer than 40
    characters, outside comments, with its quotes round chars:<n>. A quote
    left open is left as it is."""
    out: list[str] = []
    at, size, in_word = 0, len(text), False
    while at < size:
        work.steps += 1
        c = text[at]
        if c == MARK_OPEN:
            end = text.find(MARK_CLOSE, at)
            end = size if end < 0 else end + 1
            work.steps += end - at
            out.append(text[at:end])
            at, in_word = end, True
            continue
        if c == "\\":
            out.append(text[at:at + 2])
            at, in_word = at + 2, True
            continue
        if c == "#" and not in_word:
            end = text.find("\n", at)
            end = size if end < 0 else end
            work.steps += end - at
            out.append(text[at:end])
            at = end
            continue
        if c in " \t\n;|&()<>":
            out.append(c)
            at, in_word = at + 1, False
            continue
        if c in "'\"" or (c == "$" and text[at + 1:at + 2] == "'"):
            end = _quote_close(text, at, work)
            if end is None:
                out.append(text[at:])
                break
            opener = "$'" if c == "$" else c
            closer = "'" if c == "$" else c
            inside = text[at + len(opener):end - 1]
            out.append(f"{opener}{mark(f'chars:{len(inside)}')}{closer}"
                       if len(inside) > 40 else text[at:end])
            at, in_word = end, True
            continue
        out.append(c)
        at, in_word = at + 1, True
    return "".join(out)


# 3. Headers.


def _headers(text: str, work: Work) -> str:
    """Hide the value of each header that carries a credential, on its line
    or, after a line feed, the next, up to a quote or the end of the line."""
    lower = text.lower()
    work.steps += len(text)
    out: list[str] = []
    size, last, at = len(text), 0, 0
    while True:
        colon = text.find(":", at)
        if colon < 0:
            break
        work.steps += colon - at + 1
        before = colon
        while before > last and text[before - 1] in " \t":
            work.steps += 1
            before -= 1
        named = next((header for header in CREDENTIAL_HEADERS
                      if lower.startswith(header, before - len(header)) and
                      before - len(header) >= last and
                      (before - len(header) == 0 or
                       lower[before - len(header) - 1] not in _ALNUM_US)),
                     None)
        at = colon + 1
        if named is None:
            continue
        value = colon + 1
        while value < size and text[value] in " \t":
            work.steps += 1
            value += 1
        if text[value:value + 1] == "\n":
            value += 1
            while value < size and text[value] in " \t":
                work.steps += 1
                value += 1
        end = value
        while end < size and text[end] not in "'\"\n":
            work.steps += 1
            end += 1
        if end > value:
            out.append(text[last:value])
            out.append(HIDDEN)
            last = at = end
    out.append(text[last:])
    return "".join(out)


# 4. URLs.


def _urls(text: str, work: Work) -> str:
    """Hide each URL's user information (hidden and @), query and fragment
    (? and hidden). A URL is a scheme of a letter and at most 31 letters,
    digits, +, . or -, then ://."""
    out: list[str] = []
    size, last, at = len(text), 0, 0
    while True:
        found = text.find("://", at)
        if found < 0:
            break
        work.steps += found - at + 3
        at = found + 3
        if _scheme_start(text, found, last, work) is None:
            continue
        authority = found + 3
        end = authority
        while end < size and text[end] not in "/?#'\" \t\n":
            work.steps += 1
            end += 1
        user = text.rfind("@", authority, end)
        if user >= 0:
            out.append(text[last:authority])
            out.append(HIDDEN + "@")
            last = user + 1
        path = end
        while path < size and text[path] not in "?#'\" \t\n":
            work.steps += 1
            path += 1
        at = path
        if path < size and text[path] in "?#":
            query = path
            while query < size and text[query] not in "'\" \t\n":
                work.steps += 1
                query += 1
            out.append(text[last:path])
            out.append("?" + HIDDEN)
            last = at = query
    out.append(text[last:])
    return "".join(out)


def _scheme_start(text: str, colon: int, last: int, work: Work) -> int | None:
    """Return where the scheme before the :// at colon begins, or None: the
    earliest letter at most 32 back, with no letter, digit or _ before it,
    from which every character is a scheme's."""
    start = colon
    while start > max(last, colon - 32) and \
            (text[start - 1] in _ALNUM or text[start - 1] in "+.-"):
        work.steps += 1
        start -= 1
    for at in range(start, colon):
        work.steps += 1
        if text[at].isascii() and text[at].isalpha() and \
                (at == 0 or text[at - 1] not in _ALNUM_US):
            return at
    return None


# 5. Named values.


def _named_values(text: str, work: Work) -> str:
    """Hide the value of each assignment or flag whose name holds a
    secret's word, and the password in the value of -u or --user."""
    out: list[str] = []
    size, last = len(text), 0
    work.steps += size
    for found in _NAME_RUN.finditer(text):
        start, end = found.span()
        if start < last:
            continue
        name = found.group(0)
        hidden: tuple[int, int] | None = None
        if name in USER_FLAGS:
            value = end + 1 if text[end:end + 1] == "=" else \
                _blank(text, end, work)
            if value is not None:
                stop = _value_end(text, value, work)
                colon = text.find(":", value, stop)
                if colon >= 0:
                    closing = stop - 1 if text[value] in "'\"" else stop
                    if closing > colon + 1:
                        hidden = (colon + 1, closing)
        else:
            work.steps += len(name) * _SECRET_SPAN
            if _SECRET_WORD.search(name):
                hidden = _secret_value(text, end, name.startswith("-"), work)
        if hidden is not None:
            out.append(text[last:hidden[0]])
            out.append(HIDDEN)
            last = hidden[1]
    out.append(text[last:])
    return "".join(out)


def _secret_value(text: str, end: int, flag: bool,
                  work: Work) -> tuple[int, int] | None:
    """Return where the value of the name ending at end lies, or None:
    after =; after : and a blank or a quote, the name perhaps quoted; or,
    for a flag, after a blank and a here-string's <<<."""
    at = end + 1 if text[end:end + 1] in ("'", '"') else end
    value = None
    if text[at:at + 1] == "=":
        value = at + 1
        while text.startswith("\\\n", value):
            work.steps += 2
            value += 2
    elif text[at:at + 1] == ":" and text[at + 1:at + 2] in \
            (" ", "\t", "'", '"', "\\"):
        value = _blank(text, at + 1, work) or at + 1
    elif flag and at == end:
        value = _blank(text, end, work)
        if value is not None and text.startswith("<<<", value):
            value = _blank(text, value + 3, work) or value + 3
        if value is not None and text[value:value + 1] in ("-", "<"):
            value = None
    if value is None:
        return None
    stop = _value_end(text, value, work)
    return (value, stop) if stop > value else None


def _blank(text: str, at: int, work: Work) -> int | None:
    """Return the position past the spaces, tabs and line continuations at
    at, or None when there are none."""
    start, size = at, len(text)
    while at < size:
        if text[at] in " \t":
            at += 1
        elif text.startswith("\\\n", at):
            at += 2
        else:
            break
        work.steps += 1
    return at if at > start else None


def _value_end(text: str, at: int, work: Work) -> int:
    """Return where a value beginning at at ends: a whole quoted string,
    single, double or $'...'; or a word, up to a blank, a quote, ;, & or |."""
    if text[at:at + 1] in ("'", '"') or text.startswith("$'", at):
        return _quote_end(text, at, work)
    size = len(text)
    while at < size and text[at] not in " \t\n'\";&|" and \
            text[at] != MARK_OPEN:
        work.steps += 1
        at += 2 if text[at] == "\\" else 1
    return min(at, size)


# 6. The known shapes of a key.


def _key_shapes(text: str, work: Work) -> str:
    """Hide each token of a known key's shape."""
    out: list[str] = []
    last = 0
    work.steps += len(text)
    for found in _KEY_RUN.finditer(text):
        start, end = found.span()
        for begun, ended in _shapes_in(found.group(0), work):
            out.append(text[last:start + begun])
            out.append(HIDDEN)
            last = start + ended
    out.append(text[last:])
    return "".join(out)


def _shapes_in(run: str, work: Work) -> list[tuple[int, int]]:
    """Return where each known shape lies in a run of a key's characters:
    the first that fits at each place one may begin. Each class's run
    lengths come from an array made once, so no place is read again."""
    size = len(run)
    reach = {id(chars): _reaches(run, chars, work)
             for chars in (_ALNUM, _ALNUM_US, _ALNUM_US_DASH, _ALNUM_DASH,
                           _UPPER_DIGIT)}
    found: list[tuple[int, int]] = []
    at = 0
    while at < size:
        work.steps += len(SHAPES) + 1
        if at and run[at - 1] not in ".+/=-":
            at += 1
            continue
        ended = _shape_at(run, at, reach)
        if ended is None:
            at += 1
            continue
        found.append((at, ended))
        at = ended
    return found


def _reaches(run: str, chars: frozenset[str], work: Work) -> list[int]:
    """Return, for each place in run, where the run of chars from there
    ends."""
    reach = [len(run)] * (len(run) + 1)
    for at in range(len(run) - 1, -1, -1):
        work.steps += 1
        reach[at] = reach[at + 1] if run[at] in chars else at
    return reach


def _shape_at(run: str, at: int, reach: dict) -> int | None:
    for prefixes, chars, least, exactly in SHAPES:
        prefix = next((prefix for prefix in prefixes
                       if run.startswith(prefix, at)), None)
        if prefix is None:
            continue
        body = at + len(prefix)
        if body > len(run):
            continue
        length = reach[id(chars)][body] - body
        if length >= least:
            return body + (exactly if exactly is not None else length)
    if run.startswith(_JWT, at):
        dashed = reach[id(_ALNUM_US_DASH)]
        first = dashed[at + 3] if at + 3 <= len(run) else at + 3
        if first > at + 3 and run[first:first + 1] == ".":
            second = dashed[first + 1]
            if second > first + 1 and run[second:second + 1] == ".":
                third = dashed[second + 1]
                if third > second + 1:
                    return third
    return None


# 7. Long runs, by the part.


def _long_runs(text: str, work: Work) -> str:
    """Hide each long run of letters, digits and +=_- that holds a letter
    and a digit: with no slash, RUN_HIDDEN or more; with a slash, each part
    between slashes of PART_HIDDEN or more; never a URL's host."""
    hosts = _hosts(text, work)
    out: list[str] = []
    last, next_host = 0, 0
    work.steps += len(text)
    for found in _LONG_RUN.finditer(text):
        start, end = found.span()
        run = found.group(0)
        work.steps += len(run)
        while next_host < len(hosts) and hosts[next_host][1] <= start:
            next_host += 1
        guarded = hosts[next_host] if next_host < len(hosts) and \
            hosts[next_host][0] < end else None
        if not _key_like(run):
            continue
        if "/" not in run:
            if len(run) >= RUN_HIDDEN and not _overlaps(guarded, start, end):
                out.append(text[last:start])
                out.append(HIDDEN)
                last = end
            continue
        at = start
        for part in run.split("/"):
            ends = at + len(part)
            if len(part) >= PART_HIDDEN and not _overlaps(guarded, at, ends):
                out.append(text[last:at])
                out.append(HIDDEN)
                last = ends
            at = ends + 1
    out.append(text[last:])
    return "".join(out)


def _hosts(text: str, work: Work) -> list[tuple[int, int]]:
    """Return where each URL's host lies, after its user information, in
    order."""
    hosts: list[tuple[int, int]] = []
    at, size = 0, len(text)
    while True:
        found = text.find("://", at)
        if found < 0:
            return hosts
        work.steps += found - at + 3
        end = found + 3
        while end < size and text[end] not in "/?#'\" \t\n":
            work.steps += 1
            end += 1
        user = text.rfind("@", found + 3, end)
        hosts.append((user + 1 if user >= 0 else found + 3, end))
        at = end


def _overlaps(span: tuple[int, int] | None, start: int, end: int) -> bool:
    return span is not None and span[0] < end and start < span[1]


def _key_like(run: str) -> bool:
    return any(character.isalpha() for character in run) and \
        any(character.isdigit() for character in run)


def host(url: Any) -> str | None:
    """Return the host of an http or https URL, lower case, at most HOST_CUT
    characters; None for any other."""
    if not isinstance(url, str):
        return None
    found = re.match(r"(?i)https?://([^/?#\\]*)", url.strip())
    if found is None:
        return None
    authority = found.group(1).rpartition("@")[2]
    if authority.startswith("["):
        name = authority[1:].partition("]")[0]
    else:
        name = authority.partition(":")[0]
    name = name.lower()
    return _bounded(name, HOST_CUT) if name else None


# Small helpers.


def _milliseconds(began: float) -> int:
    return _of_seconds(time.monotonic() - began)


def _of_seconds(seconds: float) -> int:
    return max(0, round(seconds * 1000))


def _class(error: BaseException) -> str:
    name = type(error).__name__
    return name if _is_word(name) else "error"


def _safely(function: Callable[[Call], Any] | None, call: Call,
            default: Any) -> Any:
    """Return what a describer returns, or default when it raises."""
    if function is None:
        return default
    try:
        return function(call)
    except Exception:
        return default


def _tool(name: Any) -> dict[str, Value]:
    return {"tool": _bounded(name, 200)}


def _is_word(value: Any) -> bool:
    return isinstance(value, str) and WORD.fullmatch(value) is not None


def _word(value: Any) -> str | None:
    return value if _is_word(value) else None


def _subagent(ident: str | None) -> str | None:
    """Return a subagent's ID as an entry keeps it: None for the agent's own
    call, which has none, and UNKNOWN_SUBAGENT for one that is no word."""
    return None if ident is None else _word(ident) or UNKNOWN_SUBAGENT


def _word_in(value: Any, words: frozenset[str] | set[str]) -> str | None:
    return value if value in words else None


def _whole(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _count(value: Any) -> int | None:
    return value if _whole(value) else None


def _reply_of(entry: Entry) -> Reply:
    """The reply that an entry of REPLY_ENTRY is of, as the log keeps one:
    with no words."""
    cause = entry.fields.get("cause")
    return Reply("", _count(entry.fields.get("context_tokens")),
                 _count(entry.fields.get("context_window")),
                 None if cause is None else Ending(cause))


def _flag(value: Any) -> bool | None:
    return value if isinstance(value, bool) else None


def _counted(facts: Mapping[str, Any],
             names: tuple[str, ...]) -> dict[str, Value]:
    return {name: facts.get(name) for name in names
            if _whole(facts.get(name))}


def _unmarked(value: str) -> str:
    """Replace U+E000 and U+E001, which make Theophilus's own marks, with
    U+FFFD."""
    return value.replace(MARK_OPEN, "\ufffd").replace(MARK_CLOSE, "\ufffd")


def _identifier(value: Any) -> bool:
    return isinstance(value, str) and 1 <= len(value) <= ID_LENGTH and \
        "\x00" not in value and not _HALF_PAIR.search(value)


def _cut_marked(text: str, most: int, left: int = 0,
                work: Work | None = None) -> str:
    """Cut text once most of its own characters are kept, marks apart.

    Keeps those characters and the marks among them, and adds more:<n> for
    the n of its own characters cut, plus left cut before."""
    out: list[str] = []
    own = cut = 0
    at = 0
    while at < len(text):
        if work is not None:
            work.steps += 1
        if text[at] == MARK_OPEN:
            close = text.find(MARK_CLOSE, at)
            close = len(text) - 1 if close < 0 else close
            if not cut:
                out.append(text[at:close + 1])
            at = close + 1
            continue
        if own < most:
            out.append(text[at])
            own += 1
        else:
            cut += 1
        at += 1
    if cut + left:
        out.append(mark(f"more:{cut + left}"))
    return "".join(out)


def _bounded(text: Any, most: int) -> str | None:
    """Return text as bounded gives it, in at most most characters; None for
    a value that is not text, or is empty."""
    return bounded(text, most) if isinstance(text, str) and text else None
