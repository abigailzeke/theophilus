"""The db port: what the core asks of the database, and what it is given.

Database gives a unit of work, a transaction that writes or one that only
reads, and every operation on what is stored is a unit's. A write is on disk
once its unit has ended. The core counts and names records and knows what a
day is, and the adapter knows how records are stored, searched and
encrypted."""

from collections.abc import Callable, Iterator, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

# Why the database could not be read or written, each in one word that a
# host can act on.
OPENING = "opening"
STOPPING = "stopping"
KEY_MISSING = "key_missing"
KEY_REFUSED = "key_refused"
# The key does not open the file, or the file is damaged: which of the two
# cannot be told.
KEY_OR_FILE = "key_or_file"
OTHER_VERSION = "other_version"
OTHER_PROGRAM = "other_program"
IN_USE = "in_use"
NO_ACCESS = "no_access"
DISK_FULL = "disk_full"
FAILED = "failed"

REASONS = (OPENING, STOPPING, KEY_MISSING, KEY_REFUSED, KEY_OR_FILE,
           OTHER_VERSION, OTHER_PROGRAM, IN_USE, NO_ACCESS, DISK_FULL,
           FAILED)


class StorageUnavailable(Exception):
    """The database could not be read or written. reason is one of REASONS,
    and the message says it as the end of a sentence, with no path, no key
    and nothing that is stored."""

    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message)
        self.reason = reason


class OutOfTime(Exception):
    """A read was ended before it was done: the time it was given had
    passed, or its caller had gone. waited is true when the wait for its
    turn is what took the time: it had not begun, or had waited for longer
    than it read."""

    def __init__(self, waited: bool = False) -> None:
        super().__init__()
        self.waited = waited


# Whether the caller of a read has gone, so that nobody waits for it.
Gone = Callable[[], bool]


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
class Making:
    """How a version of a record was made: when, an aware datetime, to the
    millisecond; by which tool or command, in one word; and from which
    version of the same record, None for the first."""

    time: datetime
    by: str
    source: int | None


@dataclass(frozen=True)
class NewMoment:
    """What a version of a moment holds: the agent's words, when they were
    kept, as Making has its time, and the number of the newest message then,
    None in an empty log."""

    what: str
    note: str
    kept: datetime
    last_message: int | None


@dataclass(frozen=True)
class Moment(NewMoment):
    """A version of the moment of this number."""

    number: int
    version: int


@dataclass(frozen=True)
class Edit:
    """An edit of a text: replace in the place of find."""

    find: str
    replace: str


@dataclass(frozen=True)
class Instructions:
    """A version of the instructions: their whole text, and the edits that
    made it of the version source, or none for one that no edit made."""

    version: int
    text: str
    edits: tuple[Edit, ...]
    source: int | None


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
                        skip: int, most: int,
                        since: datetime | None = None,
                        before: datetime | None = None) -> list[Message]:
        """The messages that hold any of the words, the best match by BM25
        first and the newest first among equals, of those numbered up to
        newest. Skips the first skip of them, and gives at most `most`. What
        a word is, ports.words says, and in a script written without spaces
        one is found inside another.

        since and before bound each message's own local time, and are given
        without an offset: a message is at or after the one, and before the
        other. A word may hold punctuation, and its parts are then found
        side by side."""
        ...

    def newest_moment(self) -> int:
        """The number of the newest moment, or 0 when there is none."""
        ...

    def search_moments(self, words: Sequence[str], *, newest: int,
                       skip: int, most: int,
                       since: datetime | None = None,
                       before: datetime | None = None) -> list[Moment]:
        """The moments whose current version holds any of the words, as
        search_messages has it, each by the time it was kept."""
        ...

    def add_moment(self, number: int, version: int, moment: NewMoment,
                   making: Making) -> None:
        """Write a version of a moment, which is its current one from then
        on. Its number is one more than that of the version before it, and
        1 for a moment there was not."""
        ...

    def ready_for_moments(self) -> None:
        """Raises StorageUnavailable when a moment written now would not be
        found as the others are, because what a search finds them by was made
        by other rules than those it would be written by."""
        ...

    def moments(self) -> list[Moment]:
        """The current version of every moment, in the order of their
        numbers. The core lets there be only so many."""
        ...

    def moment(self, number: int,
               version: int | None = None) -> Moment | None:
        """That version of a moment, or its current one. None when there is
        none."""
        ...

    def moment_versions(self, number: int, *, newest: int, skip: int,
                        most: int) -> list[Moment]:
        """The versions of a moment, the newest first, of those numbered up
        to newest. Skips the first skip of them, and gives at most
        `most`."""
        ...

    def add_instructions(self, version: int, text: str,
                         edits: Sequence[Edit], making: Making) -> None:
        """Write a version of the instructions, which is the current one
        from then on. Its number is one more than the last, and 1 for the
        first."""
        ...

    def instructions(self, version: int | None = None
                     ) -> Instructions | None:
        """That version of the instructions, or the current one. None when
        there is none."""
        ...


class Database(Protocol):
    """The memory's database."""

    def writing(self) -> AbstractContextManager[Unit]:
        """A unit that may write. It waits for the unit under way, and goes
        before the reads that wait. It is committed as it ends, and rolled
        back when it raises. Raises StorageUnavailable."""
        ...

    def reading(self, seconds: float,
                gone: Gone) -> AbstractContextManager[Unit]:
        """A unit that only reads, and sees one state of the database. It is
        given so many seconds from when it is asked for, in which its wait
        for its turn is counted, and ends with OutOfTime once they have
        passed or, when it has begun, soon after gone says that nobody waits.
        Raises StorageUnavailable."""
        ...

    def places(self, texts: Sequence[str], words: Sequence[str], most: int,
               seconds: float, gone: Gone) -> Iterator[list[tuple[int, int]]]:
        """For each text, where the words stand in the part of it, of at
        most `most` characters, that a search for them ranks first: the
        start and the end of each, in order, or none when no part holds one.
        It needs no unit and holds nothing up, and has so many seconds for
        all the texts, as reading has: each text's places are given as they
        are found, and OutOfTime ends those that are left."""
        ...
