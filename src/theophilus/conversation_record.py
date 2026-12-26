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
  Levelling   brings a record that is behind level by itself, on a thread
              of its own.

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

Whatever the App reads while the record is known to lack something says so
and why, by behind, and changed is told as that begins, as its cause becomes
another, and as it ends.

bring_level takes the record from the first and the third to the second.
It is called at the start, before the App is served, before each message
and each file of the user's is taken, and by Levelling, which tries it again
until the record is level. No read of the App's waits for it.

  the fill    A record not filled takes all that the memory holds, in one
              write: every message with its files, under the number the
              memory gave it as it was recorded, the files that wait for a
              message, and every session's update. The
              memory is only read. A fill that fails or is cut off keeps
              nothing, and the next start fills the record again. With
              messages in the memory and no names confirmed, it waits for
              the names.
  the repair  A record behind takes what the memory holds and it lacks: the
              messages, the files and the updates of the writes that were
              stopped or failed between the two, and whatever a version of
              before the record wrote meanwhile. Every message the memory
              holds is looked at, since one said under a clock set back has
              an earlier time than many that the record has. Those it
              lacked are added as the newest, in the order the memory
              recorded them, since a record that is behind takes no other
              until it is level.

How a run was ended is a fact of the conversation that the memory is told
nothing of, so nothing but this process can bring it to a record that did not
take it. record_ended, KeptMemory's own, gives the memory the reply as any
other, and the record both. Where the record fails then, or is behind, the
ending waits here, and goes in with its reply as the record is brought level.
With a record that is not filled there is nowhere to keep it, and a process
that ends first takes it along: the reply then reads as a whole one.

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

from theophilus.conversation import updates_by_messages
from theophilus.ports.conversation import (
    Conversation,
    ConversationReads,
    ConversationUnavailable,
    RecordedEnding,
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
from theophilus.ports.provider import Ending
from theophilus.ports.secret_store import MemoryKeyUnavailable
from theophilus.user_settings import SettingsUnreadable

# The most messages one read of the memory returns.
PAGE = 1000

# Why the record lacks something, where nothing of its own has failed since:
# it is only yet to be brought level. Any other cause is the reason of a
# ConversationUnavailable.
PENDING = "pending"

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


@dataclass(frozen=True)
class _Waiting:
    """An ending that the record has yet to take: of the message whose ID is
    message, and with the reply that has this number of the memory's, or None
    where nothing was kept."""
    message: str
    ending: Ending
    reply: int | None


class KeptMemory:
    """The Memory port, with the record kept level with it.

    memory is the Memory port the calls go to, record the Conversation
    port, which logs what fails, and names returns the confirmed names, or
    None. reads is the same memory as the record is filled and brought level
    from it, which logs what fails too, since whoever called made no such
    read; memory when None. fell_behind is told an error of this class's own
    work, which nobody has logged, once until the record is level again.
    changed is told each time the App is to read the conversation again with
    nobody to announce it: as the record begins to lack something, or lacks
    it for another cause, and once it has taken what it had lacked. wanted
    is told each time the record is to be brought level, and whether at
    once. An operation of the Memory port that is not written here changes
    nothing the App reads of the conversation, and goes to the memory as it
    is."""

    def __init__(self, memory: Memory, record: Conversation, *,
                 names: Callable[[], Parties | None],
                 reads: Memory | None = None,
                 fell_behind: Callable[[Exception], None] =
                 lambda error: None,
                 changed: Callable[[], None] = lambda: None,
                 wanted: Callable[[bool], None] =
                 lambda at_once: None) -> None:
        self._inner = memory
        self._reads = memory if reads is None else reads
        self._record = record
        self._names = names
        self._tell = fell_behind
        self._changed = changed
        self._wanted = wanted
        # Held through a write of the memory and of the record after it, so
        # that the record takes the writes in the memory's order.
        self._lock = threading.RLock()
        # Which opening of the record is level with the memory, by its
        # number: any later one is behind until it is brought level.
        self._level: int | None = None
        # Whether the memory held every message of the record as it was.
        self._same = False
        # Whether the record is known to lack something the memory took; and
        # whether an App has read less than the record, once level, holds.
        self._lacks = False
        self._read_less = False
        # Why it lacks something, as changed was last told of it.
        self._cause: str | None = None
        self._fill_failed = False
        # What the last try to bring it level raised, until one is done.
        self._failure: Exception | None = None
        # The class of the error last told, until the record is level.
        self._told: type[Exception] | None = None
        # The endings the record has yet to take, the oldest first.
        self._endings: list[_Waiting] = []

    # The writes the record follows.

    def record_message(self, message: Message) -> Recorded:
        with self._lock:
            recorded = self._inner.record_message(message)
            if recorded.created:
                self._follow(self._add, recorded.message)
            return recorded

    def record_ended(self, message: str, ending: Ending,
                     reply: Message | None = None) -> Recorded | None:
        """Record how a run of the message whose ID is message was ended,
        with the reply that was kept of it; or alone, with None, where
        nothing was. Return the reply as the memory recorded it, or None.

        The memory takes the reply as any other, and is told nothing of how it
        ended. What it raises is raised, and nothing is then recorded. Once
        it has taken it, nothing is raised: an ending that the record does
        not take waits until it is brought level."""
        with self._lock:
            recorded = None if reply is None else \
                self._inner.record_message(reply)
            held = None if recorded is None else recorded.message
            if not self._follow(self._add_ended, message, ending, held):
                self._endings.append(_Waiting(
                    message, ending, None if held is None else held.number))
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
            # Whether any has moved, only a record that can be read says.
            self._follow(self._save_updates, took=False)
            return result

    def _follow(self, step: Callable[..., Any], *args: Any,
                took: bool = True) -> bool:
        """Take what the memory has just taken into a record that is filled,
        by step; took is whether it is known to have taken anything. Return
        whether the record is owed nothing of it, since it has it, or is not
        filled. Never raises: the memory holds it, and a record it fails, or
        that is behind already, is left behind."""
        try:
            if not self._record.filled():
                return True
            if self._is_level():
                step(*args)
                return True
            error = None
        except Exception as raised:
            error = raised
        if took:
            self._now_lacks()
        self._behind(error)
        return False

    # Bringing it level.

    def bring_level(self) -> Levelled | None:
        """Bring the record level with the memory, and return what was done,
        or None when nothing was. One try is made for all who ask at once.

        A fill that fails raises nothing, since all is then as before there
        was a record. Raises ConversationUnavailable where a record that is
        filled, or cannot be opened, is not brought level, and what the
        memory or the names raise when they cannot be read."""
        failure = self._failure
        with self._lock:
            if self._failure is not None and self._failure is not failure:
                raise self._failure
            try:
                done = self._fill() if not self._record.filled() else \
                    None if self._is_level() else self._repair()
            except Exception as error:
                failure = self._behind(error)
                if failure is error:
                    raise
                raise failure from error
            if self._read_less and self._is_level():
                self._read_less = False
                self._changed()
            return done

    def behind(self) -> str | None:
        """Return why the record lacks something it is known to lack, that
        the memory took, so that the App shows the conversation without it,
        or None while it is known to lack nothing. Waits for no levelling,
        and asks for one at once wherever it may lack something.

        Why is what the last write or try of the record was refused for, by
        the reason of a ConversationUnavailable, or else PENDING."""
        try:
            if not self._record.filled() or self._is_level():
                return None
        except ConversationUnavailable:
            self._read_less = True
            self._wanted(False)
            raise
        self._wanted(True)
        return self._lacking()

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

    def _lacking(self) -> str | None:
        """Why the record lacks something, or None where it is not known
        to."""
        if not self._lacks:
            return None
        return self._failure.reason if isinstance(
            self._failure, ConversationUnavailable) else PENDING

    def _levelled(self, opening: int, same: bool, done: Levelled) -> Levelled:
        """Take the record as level with the memory in this opening of it,
        and return what was done. same is whether the memory holds every
        message of the record too. No ending waits any longer: the record has
        taken each, or was filled again, and has none of before."""
        self._endings.clear()
        self._level = opening
        self._same = same
        self._lacks = False
        self._told = self._failure = self._cause = None
        if done.added:
            self._read_less = True
        if not self._is_level():
            # Another file was put in its place meanwhile.
            self._wanted(False)
        return done

    def _now_lacks(self) -> None:
        """Take the record as lacking something the memory took. Whoever
        calls leaves it behind next, by _behind, which tells of it."""
        self._level = None
        self._lacks = self._read_less = True

    def _behind(self, error: Exception | None) -> Exception | None:
        """Leave the record behind, for an error where there was one, and
        return that as it is raised: one that nobody has logged is told,
        once. What it is known to lack is told of as that begins, and as its
        cause becomes another."""
        self._level = None
        if error is not None and not isinstance(error, _KNOWN):
            if type(error) is not self._told:
                self._told = type(error)
                self._tell(error)
            error = ConversationUnavailable(
                f"the record was not brought level: {type(error).__name__}")
        if error is not None:
            self._failure = error
        cause = self._lacking()
        if cause != self._cause:
            self._cause = cause
            self._changed()
        self._wanted(False)
        return error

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
            # The memory asks the record as it opens, whether it may: what
            # waits is read, and so it is open, before the write begins.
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
        replies = dict.fromkeys(ended.reply for ended in self._endings)
        for instant in self._instants(names):
            held += len(instant)
            missing += (message for message in instant
                        if not self._record.holds(message.id))
            replies.update((message.number, message.id)
                           for message in instant
                           if message.number in replies)
        if missing or self._endings:
            missing.sort(key=lambda message: message.number)
            self._write(self._record.add_messages, missing, [
                RecordedEnding(ended.message, ended.ending,
                               replies[ended.reply])
                for ended in self._endings])
        waited = {attachment.id for attachment in self._record.waiting()}
        for attachment in self._waiting():
            if attachment.id not in waited:
                self._write(self._record.add_waiting, attachment)
            waited.discard(attachment.id)
        for id in waited:
            self._record.forget_attachment(id)
        moved = self._save_updates()
        opened = self._reads.open_session()
        if opened is not None and \
                self._record.consolidation_state(opened) is not None:
            # An older memory was put back, in which it was not wrapped up.
            self._write(self._record.save_update, opened, None)
            moved = True
        self._read_less = self._read_less or moved
        return self._levelled(opening, self._record.count() == held,
                              Levelled(False, len(missing)))

    def _write(self, write: Callable[..., Any], *args: Any) -> None:
        """Write to the record something it was found to lack, which it is
        known to lack still where that fails."""
        try:
            write(*args)
        except Exception:
            self._now_lacks()
            raise

    # What the memory holds, as the record keeps it.

    def _add(self, message: Message) -> None:
        self._record.add_messages((self._as_kept(message),))

    def _add_ended(self, message: str, ending: Ending,
                   reply: Message | None) -> None:
        kept = () if reply is None else (self._as_kept(reply),)
        self._record.add_messages(kept, (RecordedEnding(
            message, ending, kept[0].id if kept else None),))

    def _as_kept(self, message: Message) -> RecordedMessage:
        """Return a message the memory has just recorded as the record is to
        keep it, as the newest of its instant."""
        names = self._names()
        if names is None:
            raise ConversationUnavailable("the names are not confirmed")
        return _recorded(message, self._record.count_at(message.time) + 1,
                         names)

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

    def _save_updates(self) -> bool:
        """Keep where the update of each session that is not done stands,
        when it has moved, or that the memory has none, as an older one put
        back may not. Return whether any was kept."""
        moved = False
        for session, kept in self._record.unfinished().items():
            update = self._update_of(session, kept)
            if update != kept:
                self._write(self._record.save_update, session, update)
                moved = True
        return moved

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


class Levelling:
    """Brings the record level by itself, on a thread of its own: it calls
    bring_level as it starts and each time it is woken, and again after each
    wait while that raises. The first wait is of first_wait seconds, and each
    after it is twice the last, up to longest_wait."""

    def __init__(self, bring_level: Callable[[], object], *,
                 first_wait: float, longest_wait: float) -> None:
        self._bring_level = bring_level
        self._first_wait = first_wait
        self._longest_wait = longest_wait
        self._stopping = threading.Event()
        self._woken = threading.Event()
        self._at_once = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="levelling",
                                        daemon=True)
        self._thread.start()

    def wake(self, at_once: bool = False) -> None:
        """Have the record brought level, and wait for nothing. A wait
        between two tries runs to its end, unless at_once."""
        self._woken.set()
        if at_once:
            self._at_once.set()

    def stop(self, timeout: float | None = None) -> None:
        """Make no further try, and wait at most timeout seconds for one that
        is under way."""
        self._stopping.set()
        self.wake(at_once=True)
        if self._thread is not None:
            self._thread.join(timeout)

    def _run(self) -> None:
        waited = 0.0
        while True:
            # Cleared before the try, so a wake from then on is kept.
            self._woken.clear()
            self._at_once.clear()
            if self._stopping.is_set():
                return
            try:
                self._bring_level()
            except Exception:
                waited = min(waited * 2, self._longest_wait) if waited \
                    else self._first_wait
                self._at_once.wait(waited)
            else:
                waited = 0.0
                self._woken.wait()


class ShownConversation:
    """What the App reads of the conversation, by the Conversation port's
    reads: from record once it is filled, and until then from memory, which
    has neither of the last two and is asked for its messages in their
    place."""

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

    def latest_updates(self, limit: int
                       ) -> tuple[SessionUpdate | None, ...]:
        return self._record.latest_updates(limit) if self._record.filled() \
            else updates_by_messages(self._memory, limit)

    def exchange(self, id: str, limit: int) -> tuple[Message, ...]:
        """Return the record's exchange; or the limit newest of the memory's
        messages, among which the two stand where they are to be given."""
        return self._record.exchange(id, limit) if self._record.filled() \
            else self._memory.read_messages(limit)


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
