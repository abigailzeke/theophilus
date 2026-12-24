"""The Conversation port: the interface that keeps the host's own record of
the conversation, which the App shows.

The memory remembers the conversation, and the record shows it, whether or
not the memory can be reached. The two share no file, no key and no code.
Whoever writes the record (theophilus.conversation_record) keeps it level
with the memory, which still decides everything: the open session, whether
a message was sent before, and what a message may carry.

What the record keeps:

  a message     A RecordedMessage: every field of a Message, with its
                attachments, and three of the record's own. Its ID never
                changes, and every message has one, the agent's replies
                included. Its name is its sender's, as it was when the
                message was recorded. Its place is its order among the
                messages of the same instant.
  a file that   Each attachment that no message has named yet, sent or
  waits         presented, until a message carries it or it is forgotten.
  a session     Its update: where the session's consolidation stands, when
                it was wrapped up and who requested it, as the memory gave
                them last. A session with none is open.

A message's ID is the ID its sender gave it. A message that was given none,
as a reply is, takes one made of its instant and its place, by message_id:
the same message always has the same ID, however often the record is filled
again from the memory.

A record is filled once, whole: until then it shows nothing, and filled is
False. A fill that is cut off leaves it as it was.

Every operation raises ConversationUnavailable when the record cannot be
opened, read or written. The reads have the names, the arguments and the
answers of the Memory port's reads, so that whatever reads the conversation
back reads either."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal, Protocol, runtime_checkable

from theophilus.ports.memory import Attachment, Message


@dataclass(frozen=True)
class RecordedMessage(Message):
    """A message as the record keeps it.

    id: 1 to 200 characters, which no other message of the record has.
    name: its sender's name, not empty. place: its order among the
    messages of its instant, from 1."""
    id: str = ""
    name: str = ""
    place: int = 1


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
    of the message: "key_missing", "key_refused", "wrong_key" for a key
    that does not open the file, or a file that is no database,
    "newer_version", "failed" and "closed". The message never holds the
    key."""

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
        conversation ID, those older than the message that holds it.
        Raises KeyError for one that no message holds."""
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

    def filled(self) -> bool:
        """Return whether the record has been filled."""
        ...

    def fill(self, messages: Iterable[RecordedMessage],
             waiting: Iterable[Attachment],
             updates: Iterable[tuple[str, SessionUpdate]]) -> int:
        """Fill the record, in one write, and return how many messages it
        then holds.

        messages come in any order, waiting are the files that wait, and
        updates are the sessions' that have one. Each is taken to its end
        before the next is begun. What any of them raises is raised, and
        nothing is kept. Raises ValueError for a record filled already."""
        ...

    def add_message(self, message: RecordedMessage) -> None:
        """Add a message, with its attachments in their order, each of
        which no longer waits."""
        ...

    def holds(self, id: str) -> bool:
        """Return whether a message has this ID."""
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

    def save_update(self, session: str, update: SessionUpdate) -> None:
        """Keep update as a session's, in place of the one before it."""
        ...

    def close(self) -> None:
        """Close the record. It is final: every other operation then raises
        ConversationUnavailable, and closing twice does nothing."""
        ...
