"""The log port: what the core tells of its own work, and what it reads of
the log for a host."""

from collections.abc import Sequence
from datetime import datetime
from typing import Any, NamedTuple, Protocol


class Log(Protocol):
    """The service's log."""

    def add(self, kind: str, **facts: Any) -> None:
        """Add a line of this kind, with facts that hold nothing of what is
        stored: no text, no name and no key. Never raises."""
        ...


class Entry(NamedTuple):
    """A line of the log. Its number is one more than that of the line
    before, and its time an aware one."""

    number: int
    time: datetime
    kind: str
    facts: dict[str, Any]


class Entries(Protocol):
    """The lines that the service's log holds."""

    def entries(self, after: int | None, most: int
                ) -> tuple[Sequence[Entry], bool]:
        """At most `most` lines, the oldest first, and whether the log holds
        more after them: those that follow the number given, or for None the
        newest there are. Raises the db port's StorageUnavailable when the
        log cannot be read."""
        ...
