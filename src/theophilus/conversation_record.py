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
  ConversationReads
              is what the App reads: the record while it is shown, and the
              memory, as before there was a record, while it is not.

The start calls catch_up, once:

  the first      The record is filled with all that the memory holds, in
                 one write: every message in its order with its files, the
                 files that wait for a message, and every session's update.
                 The memory is only read. A fill that is cut off keeps
                 nothing, the App reads the memory until the next start, and
                 that start fills the record again.
  every later    What the memory took and the record did not is added: the
  one            message, the file or the update of a write that was
                 stopped between the two, and whatever a version of before
                 the record wrote meanwhile. The memory's messages are read
                 back until LOOK_BACK in a row are in the record.

A record that cannot be opened, read or written is not shown any more: the
App reads the memory until the next start, problem says why, and failed is
told of it once. It never fails a write that the memory took. When the
memory itself cannot be read at a start, a record that is filled is shown
as it is.

The names. A message is kept with its sender's name as it is when the
message is recorded, and one that fills the record with the name as it is
at the fill. With messages in the memory and no names confirmed, the record
waits for the names."""

import itertools
import threading
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, fields
from datetime import datetime, timezone
from typing import Any, Literal

from theophilus.ports.conversation import (
    Conversation,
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

# The most messages one read of the memory returns.
PAGE = 1000

# How many messages in a row the record has before the memory's older ones
# are taken to be there too.
LOOK_BACK = 500

# Later than every attachment, so that each that waits is listed.
_LATER = datetime(9999, 12, 31, tzinfo=timezone.utc)

# What the memory raises when it cannot be opened or used.
UNREACHABLE = (MemoryUnavailable, MemoryKeyUnavailable)


@dataclass(frozen=True)
class CaughtUp:
    """What catch_up did: whether it filled the record, and how many
    messages it added."""
    filled: bool
    added: int


class KeptMemory:
    """The Memory port, with the record kept level with it.

    memory is the Memory port the calls go to, and record the Conversation
    port. names returns the confirmed names, or None. failed is told what
    made the record be shown no more. An operation of the port that is not
    written here is passed on to the memory as it is."""

    def __init__(self, memory: Memory, record: Conversation, *,
                 names: Callable[[], Parties | None],
                 failed: Callable[[Exception], None] =
                 lambda error: None) -> None:
        self._inner = memory
        self._record = record
        self._names = names
        self._failed = failed
        # Held through a write of the memory and of the record after it, so
        # that the record takes the writes in the memory's order.
        self._level = threading.RLock()
        self._shown = False
        self._problem: str | None = None

    @property
    def shown(self) -> bool:
        """Whether the App reads the record."""
        return self._shown

    @property
    def problem(self) -> str | None:
        """Why the record cannot be shown, as ConversationUnavailable words
        it, or None."""
        return self._problem

    def shows_a_conversation(self) -> bool:
        """Return whether the record is filled and holds a message, so that
        there is a conversation to show with no memory. Raises nothing."""
        try:
            return self._record.filled() and \
                bool(self._record.read_messages(1))
        except ConversationUnavailable:
            return False

    # The writes the record follows.

    def record_message(self, message: Message) -> Recorded:
        with self._level:
            recorded = self._inner.record_message(message)
            if recorded.created:
                self._follow(self._add, recorded.message)
            return recorded

    def record_attachment(self, attachment: Attachment) -> Attachment:
        with self._level:
            held = self._inner.record_attachment(attachment)
            self._follow(self._record.add_waiting, held)
            return held

    def forget_attachment(self, id: str) -> bool:
        with self._level:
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
        with self._level:
            result = operation(*args, **kwargs)
            self._follow(self._save_updates)
            return result

    def _follow(self, step: Callable[..., Any], *args: Any) -> None:
        """Take what the memory has just taken into the record, by step.
        Never raises: the memory holds it, and the next start finds what
        the record misses."""
        if not self._shown:
            if self._problem is None:
                # Its fill waited for the names.
                try:
                    self.catch_up()
                except UNREACHABLE:
                    pass
            return
        try:
            step(*args)
        except UNREACHABLE:
            pass
        except Exception as error:
            self.lost(error)

    def lost(self, error: Exception) -> None:
        """Show the record no more, until the next start, for error."""
        reason = getattr(error, "reason", None) or "failed"
        if reason == "closed":
            return
        self._shown, self._problem = False, reason
        self._failed(error)

    def close_record(self) -> None:
        """Close the record, for good."""
        self._record.close()

    # Catching up.

    def catch_up(self) -> CaughtUp | None:
        """Bring the record level with the memory, filling it if it never
        was, and return what was done; None when nothing was.

        Raises what the memory raises when it cannot be reached, with the
        record shown if it was filled before. Raises nothing else."""
        with self._level:
            try:
                if self._record.filled():
                    self._shown = True
                    return self._repair()
                return self._fill()
            except UNREACHABLE:
                raise
            except Exception as error:
                self.lost(error)
                return None

    def _fill(self) -> CaughtUp | None:
        names = self._names()
        if names is None and self._inner.read_messages(1):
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

        added = self._record.fill(messages(), self._waiting(), updates())
        self._shown = True
        return CaughtUp(True, added)

    def _repair(self) -> CaughtUp:
        names = self._names()
        missing: list[RecordedMessage] = []
        had = 0
        for instant in () if names is None else self._instants(names):
            for message in instant:
                if self._record.holds(message.id):
                    had += 1
                else:
                    had = 0
                    missing.append(message)
            if had >= LOOK_BACK:
                break
        for message in missing:
            self._record.add_message(message)
        waited = {attachment.id for attachment in self._record.waiting()}
        for attachment in self._waiting():
            self._record.add_waiting(attachment)
            waited.discard(attachment.id)
        for id in waited:
            self._record.forget_attachment(id)
        self._save_updates()
        return CaughtUp(False, len(missing))

    # What the App reads.

    def read(self, name: str, *args: Any) -> Any:
        """Return one of the Conversation port's reads: the record's while
        it is shown, and otherwise the memory's of the same name."""
        if self._shown:
            try:
                return getattr(self._record, name)(*args)
            except ConversationUnavailable as error:
                self.lost(error)
        return getattr(self._inner, name)(*args)

    # What the memory holds, as the record keeps it.

    def _add(self, message: Message) -> None:
        names = self._names()
        if names is None:
            raise ConversationUnavailable("the names are not confirmed")
        self._record.add_message(_recorded(
            message, self._record.count_at(message.time) + 1, names))

    def _instants(self, names: Parties | None
                  ) -> Iterator[list[RecordedMessage]]:
        """Yield every message the memory holds, the newest instant first,
        and within one in the order they were recorded. names are None only
        for a memory that holds none."""
        for _, same in itertools.groupby(_newest_first(self._inner),
                                         key=lambda message: message.time):
            yield [_recorded(message, place, names) for place, message
                   in enumerate(reversed(list(same)), start=1)]

    def _waiting(self) -> Iterable[Attachment]:
        return self._inner.unattached_attachments(_LATER)

    def _save_updates(self) -> None:
        """Keep where the update of each session that is not done stands,
        when it has moved."""
        for session, kept in self._record.unfinished().items():
            update = self._update_of(session, kept)
            if update is not None and update != kept:
                self._record.save_update(session, update)

    def _update_of(self, session: str, kept: SessionUpdate | None = None
                   ) -> SessionUpdate | None:
        """Return a session's update as the memory has it, or None before
        its wrap-up. When it was wrapped up, and by whom, never change, so
        they are taken from kept, the update kept of it, when that has the
        time."""
        state = self._inner.consolidation_state(session)
        if state is None:
            return None
        if kept is not None and kept.begun is not None:
            return SessionUpdate(state, kept.begun, kept.requested_by)
        begun = self._inner.consolidation_begun(session)
        if begun is None and state == "failed":
            begun = next((failed.begun for failed
                          in self._inner.failed_consolidations()
                          if failed.session == session), None)
        return SessionUpdate(state, begun,
                             self._inner.consolidation_requested_by(session))


def _passed_on(name: str) -> Callable[..., Any]:
    """Return the member of KeptMemory that passes the memory's operation of
    this name on."""
    def call(self: KeptMemory, *args: Any, **kwargs: Any) -> Any:
        return getattr(self._inner, name)(*args, **kwargs)
    call.__name__ = name
    return call


for _name, _member in vars(Memory).items():
    if callable(_member) and not _name.startswith("_") and \
            _name not in vars(KeptMemory):
        setattr(KeptMemory, _name, _passed_on(_name))
del _name, _member


class ConversationReads:
    """What the App reads of the conversation, by the Conversation port's
    reads, from where kept reads them."""

    def __init__(self, kept: KeptMemory) -> None:
        self._kept = kept

    def read_messages(self, limit: int = 100,
                      before: str | None = None) -> tuple[Message, ...]:
        return self._kept.read("read_messages", limit, before)

    def open_session(self) -> str | None:
        return self._kept.read("open_session")

    def attachment(self, id: str) -> Attachment | None:
        return self._kept.read("attachment", id)

    def consolidation_state(
            self, session: str) -> Literal["pending", "done", "failed"] | None:
        return self._kept.read("consolidation_state", session)

    def consolidation_begun(self, session: str) -> datetime | None:
        return self._kept.read("consolidation_begun", session)

    def consolidation_requested_by(
            self, session: str) -> Literal["user", "schedule"] | None:
        return self._kept.read("consolidation_requested_by", session)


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
        page = memory.read_messages(PAGE) if before is None else \
            memory.read_messages(PAGE, before=before)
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
