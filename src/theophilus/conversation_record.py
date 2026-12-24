"""The conversation record, kept level with the memory.

The host keeps its own record of the conversation, behind the Conversation
port, so that the App shows the conversation whether or not the memory can
be reached. The memory still decides everything else: the open session,
whether a message was sent before, what a message may carry, and the
context.

  KeptMemory  stands in front of the Memory port, and is the Memory port to
              every caller. A write goes to the memory first. Once the
              memory has taken it, what the App reads of it is written to
              the record, before the caller goes on, so that whatever is
              announced next is in the record already. What the memory
              refuses never reaches the record.
  ShownConversation
              is what the App reads: the record once it is filled, and
              until then the memory, as before there was a record.

The record is in one of three states:

  not filled        There is no file, or it opens and says so. The App
                    reads the memory, and a message is written to the
                    memory alone.
  filled and level  The App reads the record, and a message is written to
                    the memory and then to the record.
  filled and        A write of the record failed after the memory's, the
  behind            memory could not be read at the start, or the file was
                    opened again since, as after any failure of it. The App
                    reads the record, without what it lacks.

A file that is there and cannot be read whole is taken as filled, since
nobody can tell. Every read of the conversation then says why, and tries it
again.

bring_level takes the record from the first and the third to the second.
It is called at the start, before the App is served, before each message
and each file of the user's is taken, and, for a record behind alone, before
the App reads the messages, which are then read without what the record
lacks only while it cannot take it:

  the fill    A record not filled takes all that the memory holds, in one
              write: every message in its order with its files, the files
              that wait for a message, and every session's update. The
              memory is only read. A fill that fails or is cut off keeps
              nothing, and the next start fills the record again. With
              messages in the memory and no names confirmed, it waits for
              the names.
  the repair  A record behind takes what the memory holds and it lacks: the
              messages, the files and the updates of the writes that were
              stopped or failed between the two, and whatever a version of
              before the record wrote meanwhile. Every message the memory
              holds is looked at, since one said under a clock set back has
              an earlier time than many that the record has.

A record that is filled and cannot be brought level raises, so that whoever
called takes no message. What is under way is not stopped by it: a write
that follows the memory's never raises, and leaves the record behind. An
error in this module's own work is one more way for the record to be
unavailable, and no other: it is told once, by its class, and raised as
ConversationUnavailable.

The record may hold more than the memory, where an older memory was put
back. waits_in_both tells of a file only while the two hold the same
messages, since either alone may be the older one.

A message is kept with its sender's name as it is when the message is
recorded, and one the record is filled or repaired with takes the name as
it is then."""

import contextlib
import itertools
import threading
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, fields
from datetime import datetime, timezone
from typing import Any, Literal

from theophilus.ports.conversation import (
    Conversation,
    ConversationReads,
    ConversationUnavailable,
    RecordedMessage,
    SessionUpdate,
    message_id,
)
from theophilus.ports.memory import (
    Attachment,
    Memory,
    MemoryUnavailable,
    Message,
    Parties,
    Recorded,
)
from theophilus.ports.secret_store import MemoryKeyUnavailable
from theophilus.user_settings import SettingsUnreadable

# The most messages one read of the memory returns.
PAGE = 1000

# Later than every attachment, so that each that waits is listed.
_LATER = datetime(9999, 12, 31, tzinfo=timezone.utc)

# What the memory raises when it cannot be opened or used.
UNREACHABLE = (MemoryUnavailable, MemoryKeyUnavailable)

# What whoever KeptMemory calls raises by its own rules, and logs itself.
# Any other error is one of KeptMemory's own work.
_KNOWN = (ConversationUnavailable, *UNREACHABLE, SettingsUnreadable)


@dataclass(frozen=True)
class Levelled:
    """What bring_level did: whether it filled the record, and how many
    messages it added."""
    filled: bool
    added: int


class KeptMemory:
    """The Memory port, with the record kept level with it.

    memory is the Memory port the calls go to, record the Conversation
    port, which logs what fails, and names returns the confirmed names, or
    None. reads is the same memory as the record is filled and brought level
    from it, which logs what fails too, since whoever called made no such
    read; memory when None. fell_behind is told an error of this class's own
    work, which nobody has logged, once until the record is level again.
    added is told each time the record took messages that it had lacked,
    since whoever recorded them announced them before they could be read. An
    operation of the Memory port that is not written here changes nothing
    the App reads of the conversation, and goes to the memory as it is."""

    def __init__(self, memory: Memory, record: Conversation, *,
                 names: Callable[[], Parties | None],
                 reads: Memory | None = None,
                 fell_behind: Callable[[Exception], None] =
                 lambda error: None,
                 added: Callable[[], None] = lambda: None) -> None:
        self._inner = memory
        self._reads = memory if reads is None else reads
        self._record = record
        self._names = names
        self._tell = fell_behind
        self._added = added
        # Held through a write of the memory and of the record after it, so
        # that the record takes the writes in the memory's order.
        self._lock = threading.RLock()
        # Which opening of the record is level with the memory, by its
        # number: any later one is behind until it is brought level.
        self._level: int | None = None
        # Whether the memory held every message of the record as it was.
        self._same = False
        self._fill_failed = False
        # The class of the error last told, until the record is level.
        self._told: type[Exception] | None = None

    # The writes the record follows.

    def record_message(self, message: Message) -> Recorded:
        with self._lock:
            recorded = self._inner.record_message(message)
            if recorded.created:
                self._follow(self._add, recorded.message)
            return recorded

    def record_attachment(self, attachment: Attachment) -> Attachment:
        with self._lock:
            held = self._inner.record_attachment(attachment)
            self._follow(self._record.add_waiting, held)
            return held

    def forget_attachment(self, id: str) -> bool:
        with self._lock:
            forgotten = self._inner.forget_attachment(id)
            if forgotten:
                self._follow(self._record.forget_attachment, id)
            return forgotten

    def begin_consolidation(self, *args: Any, **kwargs: Any) -> None:
        self._updating(self._inner.begin_consolidation, *args, **kwargs)

    def next_task(self) -> Any:
        # A task whose prompt cannot be built fails as it is taken.
        return self._updating(self._inner.next_task)

    def complete_task(self, *args: Any, **kwargs: Any) -> bool:
        return self._updating(self._inner.complete_task, *args, **kwargs)

    def fail_task(self, *args: Any, **kwargs: Any) -> None:
        self._updating(self._inner.fail_task, *args, **kwargs)

    def retry_consolidation(self, session: str) -> bool:
        return self._updating(self._inner.retry_consolidation, session)

    def _updating(self, operation: Callable[..., Any], *args: Any,
                  **kwargs: Any) -> Any:
        """Call one of the memory's operations that may change where a
        session's update stands, then keep where each stands."""
        with self._lock:
            result = operation(*args, **kwargs)
            self._follow(self._save_updates)
            return result

    def _follow(self, step: Callable[..., Any], *args: Any) -> None:
        """Take what the memory has just taken into a record that is filled,
        by step, or by a repair where the record is behind. Never raises:
        the memory holds it, and a record it fails is left behind."""
        try:
            if self._record.filled():
                if self._is_level():
                    step(*args)
                else:
                    self._repair()
        except Exception as error:
            self._behind(error)

    # Bringing it level.

    def bring_level(self, fill: bool = True) -> Levelled | None:
        """Bring the record level with the memory, and return what was done,
        or None when nothing was. With fill False, as before a read of the
        App's, a record not filled is left so, and one that is level waits
        for no write under way.

        A fill that fails raises nothing, since all is then as before there
        was a record. Raises ConversationUnavailable where a record that is
        filled, or cannot be opened, is not brought level, and what the
        memory or the names raise when they cannot be read."""
        try:
            if not fill and (not self._record.filled() or self._is_level()):
                return None
            with self._lock:
                if not self._record.filled():
                    return self._fill()
                return None if self._is_level() else self._repair()
        except _KNOWN:
            raise
        except Exception as error:
            self._behind(error)
            raise ConversationUnavailable(
                f"the record was not brought level: "
                f"{type(error).__name__}") from error

    def waits_in_both(self, id: str) -> bool:
        """Return whether a file is known to wait for its message still: the
        record says so as well, and holds the messages that the memory
        holds. False where that cannot be told."""
        with self._lock, contextlib.suppress(ConversationUnavailable):
            return self._record.filled() and self._is_level() and \
                self._same and any(held.id == id
                                   for held in self._record.waiting())
        return False

    def _is_level(self) -> bool:
        return self._level == self._record.openings

    def _levelled(self, opening: int, same: bool, done: Levelled) -> Levelled:
        """Take the record as level with the memory in this opening of it,
        and return what was done. same is whether the memory holds every
        message of the record too."""
        self._level = opening
        self._same = same
        self._told = None
        if done.added:
            self._added()
        return done

    def _behind(self, error: Exception) -> None:
        """Leave the record behind for an error, and tell one that nobody
        has logged, once."""
        self._level = None
        if not isinstance(error, _KNOWN) and type(error) is not self._told:
            self._told = type(error)
            self._tell(error)

    def _fill(self) -> Levelled | None:
        names = self._names()
        if self._fill_failed or \
                names is None and self._reads.read_messages(1):
            return None
        sessions: dict[str, None] = {}

        def messages() -> Iterator[RecordedMessage]:
            for instant in self._instants(names):
                for message in instant:
                    sessions[message.session] = None
                    yield message

        def updates() -> Iterator[tuple[str, SessionUpdate]]:
            for session in sessions:
                update = self._update_of(session)
                if update is not None:
                    yield session, update

        try:
            added = self._record.fill(messages(), self._waiting(), updates())
        except UNREACHABLE:
            raise
        except Exception:
            # Tried again at the next start, and not before every message.
            self._fill_failed = True
            return None
        return self._levelled(self._record.openings, True,
                              Levelled(True, added))

    def _repair(self) -> Levelled | None:
        names = self._names()
        if names is None:
            return None
        opening = self._record.openings
        held = 0
        missing: list[RecordedMessage] = []
        for instant in self._instants(names):
            held += len(instant)
            missing += (message for message in instant
                        if not self._record.holds(message.id))
        if missing:
            self._record.add_messages(missing)
        waited = {attachment.id for attachment in self._record.waiting()}
        for attachment in self._waiting():
            if attachment.id not in waited:
                self._record.add_waiting(attachment)
            waited.discard(attachment.id)
        for id in waited:
            self._record.forget_attachment(id)
        self._save_updates()
        opened = self._reads.open_session()
        if opened is not None and \
                self._record.consolidation_state(opened) is not None:
            # An older memory was put back, in which it was not wrapped up.
            self._record.save_update(opened, None)
        return self._levelled(opening, self._record.count() == held,
                              Levelled(False, len(missing)))

    # What the memory holds, as the record keeps it.

    def _add(self, message: Message) -> None:
        names = self._names()
        if names is None:
            raise ConversationUnavailable("the names are not confirmed")
        self._record.add_messages((_recorded(
            message, self._record.count_at(message.time) + 1, names),))

    def _instants(self, names: Parties | None
                  ) -> Iterator[list[RecordedMessage]]:
        """Yield every message the memory holds, the newest instant first,
        and within one in the order they were recorded. names are None only
        for a memory that holds none."""
        for _, same in itertools.groupby(_newest_first(self._reads),
                                         key=lambda message: message.time):
            yield [_recorded(message, place, names) for place, message
                   in enumerate(reversed(list(same)), start=1)]

    def _waiting(self) -> Iterable[Attachment]:
        return self._reads.unattached_attachments(_LATER)

    def _save_updates(self) -> None:
        """Keep where the update of each session that is not done stands,
        when it has moved, or that the memory has none, as an older one put
        back may not."""
        for session, kept in self._record.unfinished().items():
            update = self._update_of(session, kept)
            if update != kept:
                self._record.save_update(session, update)

    def _update_of(self, session: str, kept: SessionUpdate | None = None
                   ) -> SessionUpdate | None:
        """Return a session's update as the memory has it, or None before
        its wrap-up. When it was wrapped up, and by whom, never change, so
        they are taken from kept, the update kept of it, when that has the
        time."""
        state = self._reads.consolidation_state(session)
        if state is None:
            return None
        if kept is not None and kept.begun is not None:
            return SessionUpdate(state, kept.begun, kept.requested_by)
        return SessionUpdate(state, self._reads.consolidation_begun(session),
                             self._reads.consolidation_requested_by(session))


def _passed_on(name: str) -> Callable[..., Any]:
    """Return the member of KeptMemory that passes the memory's operation of
    this name on."""
    def call(self: KeptMemory, *args: Any, **kwargs: Any) -> Any:
        return getattr(self._inner, name)(*args, **kwargs)
    call.__name__ = name
    return call


# Members of the class, as the recording proxies need an operation to be.
for _name, _member in vars(Memory).items():
    if callable(_member) and not _name.startswith("_") and \
            _name not in vars(KeptMemory):
        setattr(KeptMemory, _name, _passed_on(_name))
del _name, _member


class ShownConversation:
    """What the App reads of the conversation, by the Conversation port's
    reads: from record once it is filled, and until then from memory."""

    def __init__(self, record: Conversation, memory: Memory) -> None:
        self._record = record
        self._memory = memory

    def shows_a_conversation(self) -> bool:
        """Return whether the record alone has a message to show, with no
        memory. Raises nothing."""
        return self._has_a_message(unread=False)

    def may_hold_a_conversation(self) -> bool:
        """Return whether the record has a message, or cannot be read, since
        nobody can tell then. Raises nothing."""
        return self._has_a_message(unread=True)

    def _has_a_message(self, unread: bool) -> bool:
        try:
            return self._record.filled() and \
                bool(self._record.read_messages(1))
        except ConversationUnavailable:
            return unread

    def _source(self) -> ConversationReads:
        return self._record if self._record.filled() else self._memory

    def read_messages(self, limit: int = 100,
                      before: str | None = None) -> tuple[Message, ...]:
        return self._source().read_messages(limit, before)

    def open_session(self) -> str | None:
        return self._source().open_session()

    def attachment(self, id: str) -> Attachment | None:
        return self._source().attachment(id)

    def consolidation_state(
            self, session: str) -> Literal["pending", "done", "failed"] | None:
        return self._source().consolidation_state(session)

    def consolidation_begun(self, session: str) -> datetime | None:
        return self._source().consolidation_begun(session)

    def consolidation_requested_by(
            self, session: str) -> Literal["user", "schedule"] | None:
        return self._source().consolidation_requested_by(session)


def _recorded(message: Message, place: int,
              names: Parties) -> RecordedMessage:
    """Return a message as the record keeps it, at place among those of its
    instant."""
    return RecordedMessage(
        **{field.name: getattr(message, field.name)
           for field in fields(Message)},
        id=message_id(message, place), place=place,
        name=names.user if message.sender == "user" else names.agent)


def _newest_first(memory: Memory) -> Iterator[Message]:
    """Yield every message the memory holds, newest first, a page at a
    time. Each later page is older than the last message of the page before
    that has a conversation ID, since a page can be asked for by no other,
    and the messages after that one are read again with it."""
    before = None
    while True:
        page = memory.read_messages(PAGE, before)
        if len(page) < PAGE:
            yield from page
            return
        last = next((at for at in range(PAGE - 1, -1, -1)
                     if page[at].conversation_id is not None), None)
        if last is None:
            raise ConversationUnavailable(
                f"the memory gives no way to read past {PAGE:,} messages "
                f"with no ID")
        yield from page[:last + 1]
        before = page[last].conversation_id
