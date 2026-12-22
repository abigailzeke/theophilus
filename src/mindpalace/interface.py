"""The values that cross Mind Palace's public interface.

Plain frozen dataclasses: they hold no connection and check nothing. A time
is an aware datetime. A conversation ID is a string of 1 to 200
characters."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Attachment:
    """A file that belongs to one message, or waits for it. Its id is the
    caller's, a string of 1 to 200 characters. Its direction is "sent", by
    the user, or "presented", by the agent; a presented one carries its
    turn, the conversation ID of the user's message being answered, and a
    sent one none. message is the id of the message it is attached to, and
    position its place there, from 1, each None while it is unattached.
    path is where its bytes lie, as the caller names it, and is never read;
    name is the original name of a sent file or the base name of a
    presented one; media_type, bytes, and width and height for a picture,
    or None, are as the caller found them; time is when it was
    recorded."""
    id: str
    direction: str
    turn: str | None
    message: int | None
    position: int | None
    path: str
    name: str
    media_type: str
    bytes: int
    width: int | None
    height: int | None
    time: datetime


@dataclass(frozen=True)
class Recorded:
    """What record_message did: the message's id; created, false when the
    memory already held its conversation ID and wrote nothing; the session
    and time the message is recorded under, those of the message already
    held when it was held; its text as kept, the empty text for a message
    with no words; and its attachments, in their order."""
    id: int
    created: bool
    session: str
    time: datetime
    text: str
    attachments: tuple[Attachment, ...]


@dataclass(frozen=True)
class Message:
    """One recorded message. Its sender is "user" or "agent", and only the
    agent's words carry the job whose delivery they are. Its attachments
    come in their order, and its text is empty only for a message with no
    words, which has at least one."""
    id: int
    conversation_id: str | None
    session: str
    time: datetime
    sender: str
    text: str
    job: str | None
    attachments: tuple[Attachment, ...] = ()


@dataclass(frozen=True)
class Task:
    """One piece of model work as next_task hands it over: the whole prompt
    to send, the JSON Schema of the output expected, and the attempt, from
    1."""
    id: int
    kind: str
    prompt: str
    schema: dict
    attempt: int


@dataclass(frozen=True)
class Part:
    """One part of a session's starting context. Its group is "stable" or
    "changing"."""
    name: str
    group: str
    text: str


@dataclass(frozen=True)
class Row:
    """One row a retrieval gives. Its id is "<kind>:<number>", such as
    "event:12", or a period's date, such as "day:20261207"; its time is an
    aware datetime for an event or an episode that is a moment, and None
    for one whose range is longer, whose text then begins with the range
    in words, and for every other row but a message. A message's row has
    the time it was sent, and its text begins with its sender's name and
    ends with a line for each of its attachments, <attachment name="…"
    type="…"/>."""
    id: str
    kind: str
    time: datetime | None
    text: str
