"""The Log port: the interface that keeps Theophilus's log entries and
reads them back, with the log behind it.

Every part reports what it does as an Entry. An entry holds no text of a
message, a reply, the memory or a file, no name of the user's or the
agent's, and no key. Its fields are those FIELDS names, each of the kind
FIELDS gives and no longer than that kind allows. refused returns why an
entry breaks that rule; the log refuses such an entry whole, and counts
it as dropped.

record never waits and never raises. An entry the log cannot keep (a
full queue, a full disk, a log that cannot be opened) is counted, and the
count is kept as an entry of the log's own once it can keep one again.
read and read_message return the entries kept, raise LogUnavailable when
the log cannot be read, and are never recorded themselves. Thirty days
of entries are kept, and older ones are removed as they pass.

Field kinds:

  int       a whole number of at most 64 bits, never a boolean
  bool      true or false
  word      an identifier from a fixed vocabulary, or an ID's form,
            matched whole by WORD
  time      ISO 8601, with its UTC offset
  name      a tool's name, a route's form, a panel's ID or a key of the
            Settings file, at most NAME_LENGTH characters
  text:<n>  a bounded text (a masked command, a path, a host) of at most
            n characters, Theophilus's own marks included. A masked
            command keeps at most 2,000 of its own characters, and its
            marks, each U+E000, a token and U+E001, stand beside them.

No string in an entry holds a NUL or half of a surrogate pair, and no
message or session ID holds U+E000 or U+E001, between which Theophilus
writes its own marks."""

import os
import re
import traceback
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal, Protocol, runtime_checkable

Level = Literal["debug", "info", "warning", "error"]

# The levels, least first.
LEVELS: tuple[Level, ...] = ("debug", "info", "warning", "error")

# The parts that report entries.
COMPONENTS = frozenset({
    "theophilus", "api_server", "scheduler", "worker", "tool_server",
    "chat_turn", "first_words", "naming", "wrap_up", "memory_task",
    "guardrails", "user_settings", "agent_photo", "dashboard", "work_queue",
    "memory", "provider", "agent", "log"})

# A word: an identifier from a fixed vocabulary, or an ID's form.
WORD = re.compile(r"[A-Za-z0-9_.:/<>+-]{1,80}")

# The most characters of a name, of a message's or a session's ID, and of a
# path.
NAME_LENGTH = 200
ID_LENGTH = 200
PATH_LENGTH = 500

# The largest whole number an entry holds: 64 bits, signed.
LARGEST = 2 ** 63 - 1

_INT = ("status", "rows", "count", "limit", "parts", "characters", "queued",
        "hour", "recovered", "attempt", "task", "servers", "grants", "saved",
        "offered", "seconds_left", "tools", "turns", "denials", "exit_code",
        "timed_out_after", "silent_after", "api_error_status", "input_tokens",
        "output_tokens", "cache_read_tokens", "cache_write_tokens",
        "total_input_tokens", "total_output_tokens",
        "total_cache_read_tokens", "total_cache_write_tokens",
        "context_tokens", "context_window", "port", "tool_server_port",
        "deleted", "kept", "wait_seconds", "waited_ms", "bytes", "width",
        "height", "dropped", "item", "subagents", "subagents_failed", "cut")
_BOOL = ("created", "open", "next_page", "stored", "retried", "removed",
         "on", "ran", "wrapped", "resumed", "background", "connectors",
         "app_files", "names_saved", "every_shell_command", "in_time",
         "scheduler_stopped", "worker_stopped", "run_under_setting",
        "present", "unfinished", "started")
_WORD = ("method", "kind", "rpc", "result", "key", "period", "sender",
         "task_kind", "answer", "by", "reason", "cause", "why", "failure",
         "what",
         "subtype", "terminal_reason", "stop_reason", "decision", "error",
         "errno", "signal", "field", "model", "version", "address",
         "request", "grant", "call", "subagent", "name", "caller",
         "image_type", "media_type", "size")
_TIME = ("due", "since", "older_than", "oldest")
_NAME = ("tool", "grant_tool", "route", "panel", "setting")
_TEXT = {"command": 8000, "path": PATH_LENGTH, "pattern": 500, "glob": 500,
         "host": 255, "subject": 500, "servers_seen": 500, "trace": 4000,
         "server": 255}

# Each field an entry may hold, with its kind.
FIELDS: Mapping[str, str] = {
    **{name: "int" for name in _INT},
    **{name: "bool" for name in _BOOL},
    **{name: "word" for name in _WORD},
    **{name: "time" for name in _TIME},
    **{name: "name" for name in _NAME},
    **{name: f"text:{most}" for name, most in _TEXT.items()},
}

# What a field's value may be.
Value = str | int | bool | None

_HALF_PAIR = re.compile("[\ud800-\udfff]")

# Theophilus's own marks: U+E000, a token, U+E001. The two characters are
# removed from every text kept before a mark is made, so no text of anybody
# else's can make one, and no message or session ID holds them. A mark holds
# no English word: the App words it.
MARK_OPEN = "\ue000"
MARK_CLOSE = "\ue001"


def mark(token: str) -> str:
    """Return one of Theophilus's own marks: "hidden", "chars:<n>",
    "lines:<n>" or "more:<n>"."""
    return f"{MARK_OPEN}{token}{MARK_CLOSE}"


def whole_text(text: str) -> str:
    """Return text as an entry may hold it: every NUL, half of a surrogate
    pair, U+E000 and U+E001 in it made U+FFFD."""
    for taken in ("\x00", MARK_OPEN, MARK_CLOSE):
        text = text.replace(taken, "\ufffd")
    return _HALF_PAIR.sub("\ufffd", text)


def bounded(text: str, most: int) -> str:
    """Return text, as whole_text gives it, in at most most characters, marks
    included: cut, where it is longer, with more:<n> for the n characters
    cut."""
    text = whole_text(text)
    if len(text) <= most:
        return text
    kept = most - len(mark(f"more:{len(text)}"))
    return text[:kept] + mark(f"more:{len(text) - kept}")


def trace_of(error: BaseException) -> str | None:
    """Return where an unexpected failure happened, as an entry keeps it
    under "trace": its frames, the outermost first, each as file:line in
    function, with no source line, no locals and no message, cut from its
    start to the field's length; or None when it has none."""
    frames = "\n".join(
        f"{os.path.basename(frame.filename)}:{frame.lineno} in {frame.name}"
        for frame in traceback.extract_tb(error.__traceback__))
    return frames[-_TEXT["trace"]:] or None


@dataclass(frozen=True)
class Entry:
    """One log entry.

    time: when it happened, an aware datetime. component: the part that
    reports it, one of COMPONENTS. name: what the entry records, such as
    "memory.record_message". level. message_id, session, task: the ID the
    App gave the message whose turn it belongs to, the session's ID and
    the memory task's ID, each None when it belongs to none. duration_ms:
    how long its call took, or None. outcome: "ok", or the kind of what
    went wrong. fields: by name."""
    time: datetime
    component: str
    name: str
    level: Level = "info"
    message_id: str | None = None
    session: str | None = None
    task: int | None = None
    duration_ms: int | None = None
    outcome: str | None = None
    fields: Mapping[str, Value] = field(default_factory=dict)


@dataclass(frozen=True)
class Kept:
    """An entry as the log keeps it.

    id grows with each entry kept and is never reused. When the log folded
    repeats of the entry into one, repeated is how many times it happened
    and last the time of the last."""
    id: int
    entry: Entry
    repeated: int = 1
    last: datetime | None = None


@dataclass(frozen=True)
class Page:
    """A page of entries, newest first.

    before is the ID to pass as before for the next older page, or None
    when no older entry the read asked for is kept. oldest is the time of
    the oldest entry kept, of any level or part, or None when none is."""
    entries: tuple[Kept, ...]
    before: int | None
    oldest: datetime | None = None


class LogUnavailable(Exception):
    """The log cannot be read: it cannot be opened, or has failed. The
    message says which, and holds no entry."""


def refused(entry: Entry) -> str | None:
    """Return why the log refuses entry, or None.

    Refused: a component not in COMPONENTS, a level not in LEVELS, a name
    that is not a word, a time without a UTC offset, an ID no message or
    session can have, a field not in FIELDS, or a value not of its field's
    kind or longer than it allows."""
    if not isinstance(entry, Entry):
        return "not an entry"
    if entry.component not in COMPONENTS:
        return "a component that is not one of the parts"
    if entry.level not in LEVELS:
        return "a level that is not one of the levels"
    if not _word(entry.name):
        return "a name that is not a word"
    if not isinstance(entry.time, datetime) or entry.time.utcoffset() is None:
        return "a time with no UTC offset"
    for value, what in ((entry.message_id, "message ID"),
                        (entry.session, "session")):
        if value is not None and not _identifier(value):
            return f"a {what} that no message or session can have"
    for value, what in ((entry.task, "task"),
                        (entry.duration_ms, "duration")):
        if value is not None and not _whole(value):
            return f"a {what} that is not a whole number"
    if entry.outcome is not None and not _word(entry.outcome):
        return "an outcome that is not a word"
    if not isinstance(entry.fields, Mapping):
        return "fields that are not a mapping"
    for name, value in entry.fields.items():
        kind = FIELDS.get(name) if isinstance(name, str) else None
        if kind is None:
            return "a field outside the vocabulary"
        if value is not None and not _of_kind(value, kind):
            return f"the field {name} not of its kind, {kind}"
    return None


def fits(name: str, value: object) -> bool:
    """Whether value may be field name's: a field of FIELDS, with a value
    of its kind, within its bounds."""
    kind = FIELDS.get(name) if isinstance(name, str) else None
    return kind is not None and _of_kind(value, kind)


def _of_kind(value: object, kind: str) -> bool:
    if kind == "int":
        return _whole(value)
    if kind == "bool":
        return isinstance(value, bool)
    if kind == "word":
        return _word(value)
    if kind == "time":
        if not isinstance(value, str) or not _text(value, 40):
            return False
        try:
            return datetime.fromisoformat(value).utcoffset() is not None
        except ValueError:
            return False
    if kind == "name":
        return _text(value, NAME_LENGTH)
    if kind.startswith("text:"):
        return _text(value, int(kind[5:]))
    return False


def _whole(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and \
        -LARGEST - 1 <= value <= LARGEST


def _word(value: object) -> bool:
    return isinstance(value, str) and WORD.fullmatch(value) is not None


def _text(value: object, most: int) -> bool:
    return isinstance(value, str) and 0 < len(value) <= most and \
        "\x00" not in value and not _HALF_PAIR.search(value)


def _identifier(value: object) -> bool:
    return _text(value, ID_LENGTH) and MARK_OPEN not in value and \
        MARK_CLOSE not in value  # type: ignore[operator]


@runtime_checkable
class Log(Protocol):
    """The Log port."""

    def record(self, entry: Entry) -> None:
        """Take an entry to keep. Never waits and never raises: one the log
        cannot keep, or refuses, is counted as dropped."""
        ...

    def read(self, *, before: int | None = None, after: int | None = None,
             level: Level = "info",
             components: frozenset[str] = frozenset(),
             limit: int = 100) -> Page:
        """Return at most limit entries kept (1 to 200), newest first.

        Only entries of level or above, of the components given (all when
        none are), with an ID below before and above after, when given.
        Raises LogUnavailable."""
        ...

    def read_message(self, message_id: str,
                     limit: int = 1000) -> tuple[Kept, ...]:
        """Return the newest entries of one message's turn, at most limit
        (1 to 1,001), oldest first. Raises LogUnavailable."""
        ...

    def dropped(self) -> int:
        """Return how many entries were dropped since the log was opened."""
        ...

    def close(self, timeout: float) -> None:
        """Keep every entry still queued, waiting at most timeout seconds,
        and close the log. Every later entry is dropped. Closing twice does
        nothing more."""
        ...
