"""The store's port: numbered records, which every tool has a part of its own
of, so that a new tool changes no schema. The store knows no tool's shape,
and what a record holds is JSON. A number is given once within a part, and
never again.

A part is read and written in a with block, which is one transaction: what is
read in it is of one moment, and what is written in it is kept whole as the
block ends, or taken back when the block raises. The store has one writer at
a time, and the others wait their turn."""

from collections.abc import Iterator, Mapping
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Protocol

# The highest number that a record may have.
HIGHEST = 2 ** 63 - 1

OPENING = "opening"
KEY_MISSING = "key_missing"
KEY_REFUSED = "key_refused"
KEY_OR_FILE = "key_or_file"
FILE_MISSING = "file_missing"
NEWER_VERSION = "newer_version"
IN_USE = "in_use"
NO_ACCESS = "no_access"
DISK_FULL = "disk_full"
FAILED = "failed"

# Why the store cannot be used, each with what it is and what ends it.
REASONS = {
    OPENING: "it is still being opened. Try again in a moment",
    KEY_MISSING: "its key file is missing. Put it back",
    KEY_REFUSED: "its key file cannot be used. It must hold nothing but the "
                 "key, and only its owner must be able to read it",
    KEY_OR_FILE: "its key does not open its file, or the file is damaged. "
                 "Put the right key back, or restore a copy of the file",
    FILE_MISSING: "its file is missing. Put it back, or restore a copy of it",
    NEWER_VERSION: "its file was written by a newer release. Install that "
                   "release or a later one",
    IN_USE: "another process holds its file. Try again once that has let go "
            "of it",
    NO_ACCESS: "the system refuses access to its file. Mend the permissions "
               "on the file and on its folder, so that the account the "
               "service runs as can read and write both",
    DISK_FULL: "the disk is full. Make room on it",
    # What is none of the others, and may be over by itself.
    FAILED: "its files could not be read or written. Try again in a moment, "
            "and if they still cannot be, start the service again",
}


class StoreUnavailable(Exception):
    """The store cannot be used, and nothing of what was asked was done.
    reason is one of REASONS, and the message says it in words."""

    def __init__(self, reason: str) -> None:
        super().__init__(REASONS[reason])
        self.reason = reason


@dataclass(frozen=True)
class Record:
    """One record of a tool's: its number, how often it was put, what it
    holds, and when it was made and last changed."""

    number: int
    revision: int
    held: Mapping[str, Any]
    made: datetime
    changed: datetime


@dataclass(frozen=True)
class Answer:
    """What is kept of a write that was carried out under a caller's own ID,
    so that the same call is known when it is sent again: whether it asked for
    the same operation with the same arguments, and what the write came to, as
    whole numbers by their names, such as a revision."""

    same: bool
    came_to: Mapping[str, int]


class Reading(Protocol):
    """A part of the store as it is at one moment."""

    def record(self, number: int) -> Record | None: ...

    def records(self) -> Iterator[Record]:
        """Every record of the part, by their numbers, for as long as its
        block lasts."""


class Writing(Reading, Protocol):
    """A part of the store while it is written, by nobody else."""

    def put(self, number: int, held: Mapping[str, Any]) -> Record:
        """Keep a record under a number, in place of the one there: its
        revision is one more than that one's, or 1."""

    def add(self, held: Mapping[str, Any]) -> Record:
        """Keep a new record, under the number after the last that the part
        ever gave, whatever has been removed since."""

    def remove(self, number: int) -> None:
        """Take a record away, where there is one, with all that it held."""

    def answered(self, call: str, operation: str, asked: Mapping[str, Any]
                 ) -> Answer | None:
        """What is kept of the write that a call last carried out, held to
        the operation and the arguments that the call asks for now. None
        where there is none that still counts."""

    def answer(self, call: str, operation: str, asked: Mapping[str, Any],
               came_to: Mapping[str, int], counts_for: timedelta) -> None:
        """Keep what the write that a call carries out came to, for as long
        as the tool has it count. No word of the user's is kept with it,
        since what is taken away from a record is not to stay beside it: of
        what was asked only a hash is kept, and TypeError is raised where
        came_to holds anything but whole numbers. Once its time is over it is
        never given again, and it is cleared at the next write of any tool,
        or as the store is next opened."""


class Part(Protocol):
    """The records of one tool, and of no other."""

    def reading(self) -> AbstractContextManager[Reading]: ...

    def writing(self) -> AbstractContextManager[Writing]: ...


class Store(Protocol):
    def part(self, tool: str) -> Part: ...
