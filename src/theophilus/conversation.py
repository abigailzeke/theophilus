"""The conversation read back: a read model over the Conversation port's
reads, which the Memory port has too.

It builds a page of earlier messages, where each session on it stands in
the memory, and how the memory's latest update stands; and an attachment as
the App reads a file, file_shown. Each read is given
an object with those reads, and returns plain data in the
shape the App reads. Whatever of one request needs the newest messages is
handed one Newest, so that they are read once for it. The API server's
handlers document the wire
shapes. The conversation's own record alone keeps how a reply was ended,
which ended_shown gives. And this module says, for the server itself, which
messages have a reply, with_reply, and which that is among messages already
read, reply_to."""

import contextlib
import functools
from collections.abc import Callable, Collection, Iterable, Iterator
from datetime import datetime
from typing import Any, Protocol

from theophilus.file_types import file_object
from theophilus.ports.conversation import RecordedMessage
from theophilus.ports.memory import (
    Attachment,
    FailedConsolidation,
    MemoryUnavailable,
    Message,
)
from theophilus.ports.secret_store import MemoryKeyUnavailable

# How many of the newest messages are read for the open session's: the
# most the memory returns at once.
READ_LIMIT = 1000

# Messages per page of earlier messages, and a session's consolidation
# states, in the memory's words.
EARLIER_PAGE = 30
CONSOLIDATION_STATES = ("pending", "done", "failed")

# The most shown messages a cursor may skip after its anchor: few enough
# that the next page, and the message read to know whether one is older,
# still fit in one read.
CURSOR_SKIP = READ_LIMIT - EARLIER_PAGE - 1

# The most wrapped-up sessions GET /api/memory examines, newest first, for
# the latest whose update is done.
UPDATES_READ = 50


class Reads(Protocol):
    """What the read model reads: the Conversation port's reads; the Memory
    port's failed_consolidations and day_start_hour; and next_day_start,
    which returns the next start of a day after now for the hour a day
    starts."""

    open_session: Callable[[], str | None]
    read_messages: Callable[..., tuple[Message, ...]]
    consolidation_state: Callable[[str], str | None]
    consolidation_begun: Callable[[str], datetime | None]
    consolidation_requested_by: Callable[[str], str | None]
    failed_consolidations: Callable[[], tuple[FailedConsolidation, ...]]
    day_start_hour: Callable[[], int]
    next_day_start: Callable[[int], datetime]


class Newest:
    """The newest messages, as one request reads them: each of the two below
    is read when it is first asked for, and once. It is made for a request
    and goes with it, so that nothing of it is there for the next.

    session is the open session's ID, or None, and messages the READ_LIMIT
    newest of every session, newest first. Each raises what its read
    raises, and is then read again by whoever asks next."""

    def __init__(self, reads: Reads) -> None:
        self._reads = reads

    @functools.cached_property
    def session(self) -> str | None:
        return self._reads.open_session()

    @functools.cached_property
    def messages(self) -> tuple[Message, ...]:
        return self._reads.read_messages(READ_LIMIT)


def unsaved(failed: FailedConsolidation) -> dict[str, str]:
    """Return a session whose consolidation failed, as it is listed."""
    return {"id": failed.session,
            "wrapped_up_at": failed.begun.isoformat(timespec="seconds")}


class _NoCursor(Exception):
    """No cursor can name the next page: the shown messages hold no
    conversation ID, or the messages to skip are more than the memory
    returns at once."""


class UnknownCursor(Exception):
    """A cursor names a conversation ID that no message holds."""


def first_page(reads: Reads,
               open_messages: list[Message]) -> dict[str, Any] | None:
    """Return the page of earlier messages for the open session's.

    That is the EARLIER_PAGE messages before the oldest of them, across
    every earlier session, or the newest EARLIER_PAGE when there are none.
    Returns None when no cursor could name the next page."""
    try:
        if not open_messages:
            return earlier_page(reads, None, 0)
        named = [at for at, message in enumerate(open_messages)
                 if message.conversation_id is not None]
        if not named:
            return None
        anchor = named[-1]
        return earlier_page(reads, open_messages[anchor].conversation_id,
                            len(open_messages) - 1 - anchor)
    except _NoCursor:
        return None


def earlier_page(reads: Reads, anchor: str | None,
                 skip: int) -> dict[str, Any]:
    """Return the EARLIER_PAGE messages older than those already shown.

    They are the messages older than the one whose conversation ID is
    anchor, or the newest with no anchor, after the first skip, which were
    shown already. One message more is read than returned, to know whether
    any is older. The next page's cursor names the oldest shown message
    that holds a conversation ID, with how many shown messages are older
    than it."""
    limit = skip + EARLIER_PAGE + 1
    if limit > READ_LIMIT:
        raise _NoCursor()
    try:
        read = reads.read_messages(limit) if anchor is None else \
            reads.read_messages(limit, before=anchor)
    except KeyError as unknown:
        raise UnknownCursor() from unknown
    page = read[skip:skip + EARLIER_PAGE]
    cursor = None
    if len(read) > skip + EARLIER_PAGE:
        shown = skip + len(page)
        named = next((at for at in range(shown - 1, -1, -1)
                      if read[at].conversation_id is not None), None)
        if named is not None:
            anchor, skip = read[named].conversation_id, shown - 1 - named
        elif anchor is not None:
            skip = shown
        else:
            raise _NoCursor()
        if skip > CURSOR_SKIP:
            # The server never returns a cursor it could not read.
            raise _NoCursor()
        cursor = _cursor_of(anchor, skip)
    return {"messages": [_earlier(message) for message in page],
            "sessions": _sessions(reads, page), "before": cursor}


def _cursor_of(anchor: str, skip: int) -> str:
    """Return a cursor: how many shown messages are older than the anchor,
    and the anchor's conversation ID."""
    return f"{skip}:{anchor}"


def _sessions(reads: Reads,
              page: tuple[Message, ...]) -> dict[str, dict[str, Any]]:
    """Return where each session on a page stands.

    That is its consolidation state, as the memory gives it, or None
    before its wrap-up has begun. Once the wrap-up has begun, also when it
    was wrapped up, as the memory gives it; a failed session with no time
    from the memory gets the time the unsaved sessions list, and none while
    the memory cannot be used. And who
    requested it, as the memory keeps it."""
    states: dict[str, str | None] = {}
    for message in page:
        if message.session not in states:
            state = reads.consolidation_state(message.session)
            states[message.session] = state \
                if state in CONSOLIDATION_STATES else None
    when: dict[str, str] = {}
    for session, state in states.items():
        if state is not None:
            begun = _when(reads.consolidation_begun(session))
            if begun is not None:
                when[session] = begun
    failed = {session for session, state in states.items()
              if state == "failed" and session not in when}
    if failed:
        with contextlib.suppress(MemoryUnavailable, MemoryKeyUnavailable):
            when.update({each.session: unsaved(each)["wrapped_up_at"]
                         for each in reads.failed_consolidations()
                         if each.session in failed})
    by = {session: _requester(reads.consolidation_requested_by(session))
          for session, state in states.items() if state is not None}
    return {session: {"consolidation": state,
                      "wrapped_up_at": when.get(session),
                      "wrapped_up_by": by.get(session)}
            for session, state in states.items()}


def _requester(given: Any) -> str | None:
    """Return who requested a wrap-up: "user" or "schedule"; anything else
    is no one."""
    return given if given in ("user", "schedule") else None


def _when(begun: Any) -> str | None:
    """Return when a session was wrapped up: an aware datetime in ISO 8601
    with its offset, to the second, as unsaved sessions are listed;
    anything else is no time."""
    if not isinstance(begun, datetime) or begun.utcoffset() is None:
        return None
    return begun.isoformat(timespec="seconds")


def memory_update(reads: Reads, newest: Newest) -> dict[str, Any]:
    """Return how the memory's latest update stands (see GET /api/memory),
    where newest are the newest messages; older ones are read only where
    those do not tell.

    It holds the latest update's state; when the memory was last updated,
    which is when the latest session whose consolidation is done was
    wrapped up; the hour a day starts; and the next start of a day, when
    the open session is wrapped up automatically."""
    latest = None
    updated_at = None
    for at, message in enumerate(_wrapped(reads, newest)):
        standing = _sessions(reads, (message,))[message.session]
        if at == 0:
            latest = standing["consolidation"]
        if standing["consolidation"] == "done":
            updated_at = standing["wrapped_up_at"]
            break
        if at + 1 >= UPDATES_READ:
            break
    hour = int(reads.day_start_hour())
    return {"latest": latest, "updated_at": updated_at,
            "day_start_hour": hour,
            "next_update_at": _when(reads.next_day_start(hour))}


def next_update_at(reads: Reads) -> str | None:
    """Return the next start of a day alone, as memory_update gives it, with
    no message read for it; or None where there is none."""
    return _when(reads.next_day_start(int(reads.day_start_hour())))


def with_reply(reads: Reads, ids: Collection[str]) -> frozenset[str]:
    """Return those of ids, each the conversation ID of a message of the
    user's, whose message has a reply: the message recorded next after it is
    the agent's, and one that a message asked for, so it carries no job.

    The memory alone says so, however the message's turn ended. One message
    is answered at a time, and its reply is recorded before any other
    message is; so after one that failed, that was stopped or that was cut
    off with the server there is another message of the user's, or none.

    Next is by the number the memory gave each as it recorded it, and never by
    its time, since the clock may be set back or forward between the two.
    The messages are read newest first by their times all the same, the one
    order there is to read them in, until each of ids and the message next
    after it are found: soon, but where nothing was recorded after one, which
    takes the whole conversation to know."""
    numbers: dict[str, int] = {}
    replies: dict[int, bool] = {}
    for message in _newest_first(reads, reads.read_messages(READ_LIMIT)):
        if len(numbers) == len(ids) and \
                all(number + 1 in replies for number in numbers.values()):
            break
        replies[message.number] = _is_reply(message)
        if message.conversation_id in ids:
            numbers[message.conversation_id] = message.number
    return frozenset(id for id, number in numbers.items()
                     if replies.get(number + 1, False))


def reply_to(messages: Iterable[Message], id: str) -> Message | None:
    """Return the reply to the message whose conversation ID is id, where
    messages, all of one store, hold the two, or None: the one with_reply
    goes by, recorded next after it. A message of the agent's that has the
    ID itself, as its first words do, is what was said, and is returned."""
    numbered = {message.number: message for message in messages}
    named = next((message for message in numbered.values()
                  if message.conversation_id == id), None)
    if named is None or named.sender == "agent":
        return named
    after = numbered.get(named.number + 1)
    return after if after is not None and _is_reply(after) else None


def _is_reply(message: Message) -> bool:
    """Whether a message is the agent's, and one that a message asked
    for."""
    return message.sender == "agent" and message.job is None


def _wrapped(reads: Reads, newest: Newest) -> Iterator[Message]:
    """Yield the newest message of each wrapped-up session, newest first:
    of each session but the open one."""
    seen = {newest.session}
    for message in _newest_first(reads, newest.messages):
        if message.session not in seen:
            seen.add(message.session)
            yield message


def _newest_first(reads: Reads,
                  read: tuple[Message, ...]) -> Iterator[Message]:
    """Yield the messages of every session, newest first, as they are asked
    for: those of read, the READ_LIMIT newest, and then the older ones.

    These are read READ_LIMIT at a time, each read older than the previous
    read's oldest message that holds a conversation ID, so those after that
    one, which hold none, are yielded again."""
    while True:
        yield from read
        if len(read) < READ_LIMIT:
            return
        named = next((message for message in reversed(read)
                      if message.conversation_id is not None), None)
        if named is None:
            return
        try:
            read = reads.read_messages(READ_LIMIT,
                                       before=named.conversation_id)
        except KeyError:
            return


def _earlier(message: Message) -> dict[str, Any]:
    """Return an earlier message: its session, sender, text and time, its
    files, how its run was ended, and, for a user's message, its conversation
    ID, which the App uses only to match a message."""
    return {"session": message.session, "sender": message.sender,
            "text": message.text,
            "time": message.time.isoformat(timespec="milliseconds"),
            "id": message.conversation_id if message.sender == "user"
            else None,
            "files": files_shown(message), "ended": ended_shown(message)}


def ended_shown(message: Message) -> str | None:
    """Return how the run of a message was ended, as its record gives it
    (RecordedMessage's ended), or None for a message that the memory gives,
    which is told nothing of it."""
    return message.ended if isinstance(message, RecordedMessage) else None


def files_shown(message: Message) -> list[dict[str, Any]]:
    """Return a message's files, in order, each as file_shown gives it."""
    return [file_shown(attachment) for attachment in message.attachments]


def file_shown(attachment: Attachment) -> dict[str, Any]:
    """Return an attachment as the App reads a file everywhere, as
    file_object makes it."""
    return file_object(
        id=attachment.id, name=attachment.name,
        media_type=attachment.media_type, bytes=attachment.bytes,
        width=attachment.width, height=attachment.height,
        direction=attachment.direction)
