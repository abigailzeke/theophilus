"""The Conversation port: the interface that keeps the host's own record of
the conversation, which the App shows.

The memory remembers the conversation, and the record shows it, whether or
not the memory can be reached. The two share no file, no key and no code.
Whoever writes the record (theophilus.conversation_record) keeps it level
with the memory, which still decides everything: the open session, whether
a message was sent before, and what a message may carry.

What the record keeps:

  a message     A RecordedMessage: every field of a Message, with its
                attachments, and the record's own. Its ID never changes,
                and every message has one, the agent's replies included.
                Its name is its sender's, as it was when the message was
                recorded. Its number is its order among all that the
                record holds, and its place its order among the messages of
                the same instant. Its delivery alone may change: whether the
                memory's own service holds it. Every message is recorded
                undelivered.
  a file that   Each attachment that no message has named yet, sent or
  waits         presented, until a message carries it or it is forgotten.
  a session     Its update: where the session's consolidation stands, when
                it was wrapped up and who requested it, as the memory gave
                them last. A session with none is open.
  an ending     A RecordedEnding, one for each run of a message of
                the user's that was ended before it ended by itself, and one
                for each time that a message was ended before a run of it had
                started: how, with what of it the agent is still to be told,
                and the reply that was kept of it, if one was. It never
                changes. The record alone has
                it, and the memory is told nothing of it, so a record that is
                filled again has none of before.

A message's ID is the ID its sender gave it. A message that was given none,
as a reply is, takes one made of its instant and its place, by message_id:
the same message always has the same ID, however often the record is filled
again from the memory.

The record's order of its messages is its own: the order in which they were
recorded, by their numbers, and never that of their times, since a clock may
be set. The newest is the last one recorded, and a message dated ahead hides
none after it. What the record is filled with keeps the number the memory
gave each, so that a record has the memory's order whenever it is filled.

A record is filled once, whole: until then it holds nothing, and filled is
False, as it is where there is no record at all. A fill that is cut off
leaves it as it was.

Every operation raises ConversationUnavailable when the record cannot be
opened, read or written, and the next tries it again, so that a key or a
file put back is used from then on. A record is proved whole each time it is
opened, so that none is read or written in part. The reads have the names,
the arguments and the answers of the Memory port's reads, so that whatever
reads the conversation back reads either; but for open_session, which takes
no time, since the memory alone is asked whether a session is left open from
before one. Two more are the record's alone, latest_updates and
exchange: each asks for just what one panel of the dashboard says,
which is read at every notice, however long the conversation is."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal, Protocol, runtime_checkable

from theophilus.ports.memory import Attachment, Message
from theophilus.ports.provider import Ending


@dataclass(frozen=True)
class RecordedMessage(Message):
    """A message as the record keeps it.

    number: once the record holds it, the record's own, which no other
    message of it has; until then, that of the store it comes from.
    id: 1 to 200 characters, which no other message of the record has.
    name: its sender's name, not empty. place: its order among the
    messages of its instant, from 1. delivery: "undelivered", "held" by
    the memory's service, or "set_aside", which it refused for good.
    memory_id: that service's own ID of a message it holds, and None for
    any other. ended: how its run was ended, by the cause of the provider
    port's Ending, by the endings that the record holds: a reply's, on the
    reply that was kept of it, and, on a message of the user's, that of its
    latest run where nothing was kept of it and the message has no reply
    since. None otherwise, and nothing the record takes from a message it is
    given."""
    id: str = ""
    name: str = ""
    place: int = 1
    delivery: Literal["undelivered", "held", "set_aside"] = "undelivered"
    memory_id: str | None = None
    ended: str | None = None


@dataclass(frozen=True)
class RecordedEnding:
    """How a run of a message of the user's was ended, or the message before a
    run of it had started, as the record keeps it. message is its ID, and reply
    the ID of the reply that was kept of the run, or None where nothing was.
    The two may be in two sessions, where the first was closed meanwhile."""
    message: str
    ending: Ending
    reply: str | None = None


@dataclass(frozen=True)
class Unreplied:
    """What of the agent's runs has had no reply of the agent's since.

    endings are those after which none was recorded, that which was kept of
    the run itself aside, the oldest first; and of those of one message that
    came before a run of it had started, the newest alone, since it is one
    message however often it was sent. unfinished is whether the newest
    message of the user's has neither a reply nor an ending, as one has whose
    call failed, or whose server was killed as it was being answered: the
    record cannot tell the two apart. A reply is a message of the agent's
    that a message asked for."""
    endings: tuple[Ending, ...] = ()
    unfinished: bool = False


@dataclass(frozen=True)
class SessionUpdate:
    """Where the memory's update of a session stands.

    state: its consolidation's state, in the memory's words. begun: when it
    was wrapped up, an aware datetime, or None where the memory cannot
    tell. requested_by: who requested it, or None where the memory kept no
    one."""
    state: Literal["pending", "done", "failed"]
    begun: datetime | None = None
    requested_by: Literal["user", "schedule"] | None = None


class ConversationUnavailable(Exception):
    """The record cannot be opened, read or written.

    reason says why in a word, which the log and the App are given in place
    of the message:

      key_missing    there is no key's file
      key_refused    the key's file cannot be used
      key_or_file    the key does not open the file, or the file is damaged,
                     which cannot be told apart
      other_version  a newer version of Theophilus wrote the file
      other_program  the file is another program's
      in_use         another process holds the file
      no_access      the system does not let the file be opened or written
      disk_full      there is no room to write
      failed         anything else
      closed         the record was closed, as Theophilus stops

    The message never holds the key."""

    def __init__(self, message: str = "", *, reason: str = "failed") -> None:
        super().__init__(message)
        self.reason = reason


def message_id(message: Message, place: int) -> str:
    """Return the ID of a message at place among those of its instant: the
    ID its sender gave it, or, for one given none, its instant in UTC to
    the millisecond, and its place."""
    if message.conversation_id is not None:
        return message.conversation_id
    at = message.time.astimezone(timezone.utc)
    return f"{at:%Y-%m-%dT%H:%M:%S}.{at.microsecond // 1000:03d}Z/{place}"


@runtime_checkable
class ConversationReads(Protocol):
    """What the App reads of the conversation, each read as the Memory
    port's of the same name."""

    def read_messages(self, limit: int = 100,
                      before: str | None = None) -> tuple[Message, ...]:
        """Return at most limit messages, newest first; with before, a
        conversation ID, those older than the message that holds it, in the
        same order. Raises KeyError for one that no message holds."""
        ...

    def open_session(self) -> str | None:
        """Return the newest message's session while it has no update, or
        None."""
        ...

    def attachment(self, id: str) -> Attachment | None:
        """Return the attachment with this ID, a message's or one that
        waits, or None."""
        ...

    def consolidation_state(
            self, session: str) -> Literal["pending", "done", "failed"] | None:
        """Return the state of a session's update, or None for a session
        with none."""
        ...

    def consolidation_begun(self, session: str) -> datetime | None:
        """Return when a session was wrapped up, or None."""
        ...

    def consolidation_requested_by(
            self, session: str) -> Literal["user", "schedule"] | None:
        """Return who requested a session's wrap-up, or None."""
        ...


@runtime_checkable
class Conversation(ConversationReads, Protocol):
    """The Conversation port: the reads, and the writes that keep the
    record level with the memory. Each write is whole, and on disk when it
    returns."""

    @property
    def openings(self) -> int:
        """How many times the record has been opened. It is opened again
        after any failure, and where another file was put in its place or
        written over it, so whoever knew what it held knows it only while
        this number stands."""
        ...

    def filled(self) -> bool:
        """Return whether the record has been filled: False too where there
        is none, and none is then made. Raises ConversationUnavailable for
        one that is there and cannot be read whole, since nobody can
        tell."""
        ...

    def fill(self, messages: Iterable[RecordedMessage],
             waiting: Iterable[Attachment],
             updates: Iterable[tuple[str, SessionUpdate]]) -> int:
        """Fill the record, in one write, making it where there is none,
        and return how many messages it then holds.

        messages come in any order, each with its number, which the record
        keeps; waiting are the files that wait, and updates are the
        sessions' that have one. Each is taken to its end before the next is
        begun. What any of them raises is raised, and nothing is kept.
        Raises ValueError for a record filled already."""
        ...

    def add_messages(self, messages: Iterable[RecordedMessage],
                     endings: Iterable[RecordedEnding] = ()) -> None:
        """Add messages, in the order they were recorded, as the newest the
        record holds, each with the next number, whatever it comes with; and
        with its attachments in their order, which no longer wait. And then
        endings, the oldest first, each of a message that the record holds by
        then, and so with its reply where it has one. All of it is one write.
        An ending whose reply has one already is left as it is."""
        ...

    def latest_updates(self, limit: int
                       ) -> tuple[SessionUpdate | None, ...]:
        """Return the update of each session but the open one, or None for
        one with none: the session whose message was recorded last first, as
        far back as the first whose update is done, and at most limit."""
        ...

    def exchange(self, id: str, limit: int) -> tuple[RecordedMessage, ...]:
        """Return the message whose conversation ID is id and the one
        recorded next after it, the newer first, or it alone as the newest:
        while it is among the limit newest (1 to 1,000), and every one of
        those that is newer is of its own session. Otherwise nothing, as
        where no message holds that ID."""
        ...

    def unreplied(self) -> Unreplied:
        """Return what has had no reply of the agent's since, by the record's
        own order and never by the times. Nothing, for a record that is not
        filled."""
        ...

    def holds(self, id: str) -> bool:
        """Return whether a message has this ID."""
        ...

    def count(self) -> int:
        """Return how many messages the record holds."""
        ...

    def count_at(self, instant: datetime) -> int:
        """Return how many messages of one instant the record holds."""
        ...

    def waiting(self) -> tuple[Attachment, ...]:
        """Return the attachments that wait for a message, oldest
        first."""
        ...

    def add_waiting(self, attachment: Attachment) -> None:
        """Add an attachment that waits for a message. One the record has
        already is left as it is."""
        ...

    def forget_attachment(self, id: str) -> bool:
        """Forget an attachment that waits, and return whether there was
        one."""
        ...

    def unfinished(self) -> Mapping[str, SessionUpdate | None]:
        """Return each session whose update is not done, with its update,
        or None for one with none."""
        ...

    def save_update(self, session: str,
                    update: SessionUpdate | None) -> None:
        """Keep update as a session's, in place of the one before it; None
        for a session that has none after all."""
        ...

    def close(self) -> None:
        """Close the record. It is final: every other operation then raises
        ConversationUnavailable, and closing twice does nothing."""
        ...
