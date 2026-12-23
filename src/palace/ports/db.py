"""The db port: what the core asks of the database, and what it is given.

Database gives a unit of work, a transaction that writes or one that only
reads, and every operation is a unit's. A write is on disk once its unit has
ended. The core counts and names records, and the adapter knows how they are
stored, searched and encrypted."""

from collections.abc import Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol


class StorageUnavailable(Exception):
    """The database could not be read or written. Its message says why, as
    the end of a sentence, with no path, no key and nothing that is
    stored."""


@dataclass(frozen=True)
class Attachment:
    """A file a message came with, by its name and its type alone."""

    name: str
    media_type: str


@dataclass(frozen=True)
class NewMessage:
    """A message to append. key is the host's own ID of it, and time an
    aware datetime, to the millisecond."""

    key: str
    time: datetime
    sender: str
    name: str
    text: str
    attachments: tuple[Attachment, ...]


@dataclass(frozen=True)
class Message(NewMessage):
    """A message of the log, with its number, by which the log is
    ordered."""

    number: int


@dataclass(frozen=True)
class Found:
    """A message that a search found, with the day it belongs to."""

    message: Message
    day: date


class Unit(Protocol):
    """One transaction."""

    def add_message(self, message: NewMessage) -> int:
        """Append a message to the log, and return its number, which is
        above every other's. No message holds its key."""
        ...

    def message_of_key(self, key: str) -> Message | None:
        """The message the host gave this key."""
        ...

    def message(self, number: int) -> Message | None:
        """The message of this number."""
        ...

    def newest_message(self) -> int:
        """The number of the newest message, or 0 for an empty log."""
        ...

    def search_messages(self, words: Sequence[str], *, newest: int,
                        skip: int, most: int, day_start_hour: int,
                        first: date | None = None,
                        last: date | None = None) -> list[Found]:
        """The messages that hold any of the words, the best match by BM25
        first and the newest first among equals, of those numbered up to
        newest and said on a day from first to last, both included. Skips
        the first skip of them, and gives at most `most`.

        A word may hold punctuation, and its parts are then found side by
        side. A day starts at day_start_hour, by each message's own local
        time."""
        ...

    def places(self, text: str, words: Sequence[str],
               most: int) -> list[tuple[int, int]]:
        """Where the words stand in the part of text, of at most `most`
        characters, that a search for them ranks first: the start and the
        end of each, in order. None is found when no part holds one."""
        ...


class Database(Protocol):
    """The memory's database."""

    def writing(self) -> AbstractContextManager[Unit]:
        """A unit that may write. It is committed as it ends, and rolled
        back when it raises. Raises StorageUnavailable."""
        ...

    def reading(self) -> AbstractContextManager[Unit]:
        """A unit that only reads, and sees one state of the database.
        Raises StorageUnavailable."""
        ...
