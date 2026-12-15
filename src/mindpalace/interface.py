"""The values that cross Mind Palace's public interface.

Plain frozen dataclasses: they hold no connection and check nothing. A time
is an aware datetime. A conversation ID is a string of 1 to 200
characters."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Recorded:
    """What record_message did: the message's id; created, false when the
    memory already held its conversation ID and wrote nothing; and the
    session and time the message is recorded under, those of the message
    already held when it was held."""
    id: int
    created: bool
    session: str
    time: datetime


@dataclass(frozen=True)
class Message:
    """One recorded message. Its sender is "user" or "agent", and only the
    agent's words carry the job whose delivery they are."""
    id: int
    conversation_id: str | None
    session: str
    time: datetime
    sender: str
    text: str
    job: str | None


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
    the time it was sent, and its text begins with its sender's name."""
    id: str
    kind: str
    time: datetime | None
    text: str
