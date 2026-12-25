"""The store's port: numbered records, which every tool has a part of its own
of, so that a new tool changes no schema. The store knows no tool's shape,
and what a record holds is JSON.

A part is read and written in a with block, which is one transaction: what is
read in it is of one moment, and what is written in it is kept whole as the
block ends, or taken back when the block raises. The store has one writer at
a time, and the others wait their turn."""

from collections.abc import Mapping
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

OPENING = "opening"
KEY_MISSING = "key_missing"
KEY_REFUSED = "key_refused"
KEY_OR_FILE = "key_or_file"
NEWER_VERSION = "newer_version"
IN_USE = "in_use"
NO_ACCESS = "no_access"
DISK_FULL = "disk_full"
FAILED = "failed"

# Why the store cannot be used, each with what it is and what ends it.
REASONS = {
    OPENING: "it is still being opened. Try again in a moment",
    KEY_MISSING: "its key file is missing. Put it back",
    KEY_REFUSED: "its key file cannot be used. It must hold the key alone, "
                 "and only its owner may have permissions on it",
    KEY_OR_FILE: "its key does not open its file, or the file is damaged. "
                 "Put the right key back, or restore a copy of the file",
    NEWER_VERSION: "its file was written by a newer release. Install that "
                   "release or a later one",
    IN_USE: "another process holds its file. Try again once that has let go "
            "of it",
    NO_ACCESS: "its file is missing, or the system refuses access to it. "
               "Put the file back, or restore a copy of it",
    DISK_FULL: "the disk is full. Make room on it",
    FAILED: "its file could not be read or written",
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


class Reading(Protocol):
    """A part of the store as it is at one moment."""

    def record(self, number: int) -> Record | None: ...


class Writing(Reading, Protocol):
    """A part of the store while it is written, by nobody else."""

    def put(self, number: int, held: Mapping[str, Any]) -> Record:
        """Keep a record under a number, in place of the one there: its
        revision is one more than that one's, or 1."""

    def answered(self, call: str) -> Mapping[str, Any] | None:
        """What answer was last given for a call, while it is kept."""

    def answer(self, call: str, given: Mapping[str, Any]) -> None:
        """Keep what a call was answered, for a day at the least. How long
        it counts is the tool's to say."""


class Part(Protocol):
    """The records of one tool, and of no other."""

    def reading(self) -> AbstractContextManager[Reading]: ...

    def writing(self) -> AbstractContextManager[Writing]: ...


class Store(Protocol):
    def part(self, tool: str) -> Part: ...
