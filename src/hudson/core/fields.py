"""The types that a field of a collection may have.

  line    one line of text, as a name
  prose   text of as many lines as it has, as the user's own words of a thing
  time    a date alone, or a time of day on a date, with its offset

Each says what it takes, and gives what is kept of what it is given: the text
as it was written, a time among them, so that it is given back so. An empty
text is none, and so is a line with nothing to read in it; and a field that has
nothing is not kept. What a time says of its day and its moment is asked here,
of the text that is kept."""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Any, Protocol

from hudson.core.text import is_read, seen
from hudson.core.tool import NOTHING_CHANGED, Refused

LINE = "line"
PROSE = "prose"
TIME = "time"

_DATE = "[0-9]{4}-[0-9]{2}-[0-9]{2}"
_TIME = re.compile(
    f"{_DATE}(T([01][0-9]|2[0-3]):[0-9]{{2}}(:[0-9]{{2}}([.][0-9]{{1,6}})?)?"
    f"(Z|[+-]([01][0-9]|2[0-3]):[0-5][0-9]))?")


class Type(Protocol):
    """What a field takes, in the words of a sentence, and what is kept of
    it."""

    @property
    def says(self) -> str: ...

    def held(self, given: Any, where: str) -> str:
        """What is kept of what a field is given. where names the field in a
        sentence. Raises Refused, with nothing of what was given."""


@dataclass(frozen=True)
class _Text:
    what: str
    most: int
    lines: bool

    @property
    def says(self) -> str:
        return f"{self.what}, {self._long}"

    @property
    def _long(self) -> str:
        return f"of 1 to {self.most:,} characters"

    def held(self, given: Any, where: str) -> str:
        if not isinstance(given, str):
            raise _refused(self.says, where)
        if not self.lines and not is_read(given):
            raise _refused(f"{self.what} with something to read in it, "
                           f"{self._long}", where)
        if not given.strip() or \
                not self.lines and given.splitlines() != [given]:
            raise _refused(self.says, where)
        seen(given, self.most, where)
        return given


@dataclass(frozen=True)
class _Time:
    says: str

    def held(self, given: Any, where: str) -> str:
        if not isinstance(given, str) or not _is_time(given):
            raise _refused(self.says, where)
        return given


FIELDS: Mapping[str, Type] = {
    LINE: _Text("one line of text", 200, lines=False),
    PROSE: _Text("text on as many lines as it has", 8_000, lines=True),
    TIME: _Time("a date alone, as 2026-12-31, or a date and a time of day "
                "with its offset, as 2026-12-31T18:30+08:00"),
}


def is_date(given: str) -> bool:
    """Whether a text is a date alone, as a time takes one."""
    return _is_time(given) and moment_of(given) is None


def day_of(kept: str) -> date:
    """The day that a time is written in, at its own offset."""
    return date.fromisoformat(kept[:10])


def moment_of(kept: str) -> datetime | None:
    """The moment of a time, or None for a date alone."""
    return datetime.fromisoformat(kept) if "T" in kept else None


def begins_its_day(kept: str) -> bool:
    """Whether a time is the first moment of the day that it is written in,
    at its own offset. A date alone is no moment of its day."""
    moment = moment_of(kept)
    return moment is not None and moment.time() == time.min


def _is_time(given: str) -> bool:
    if not _TIME.fullmatch(given):
        return False
    try:
        day_of(given)
        moment_of(given)
    except ValueError:
        return False
    return True


def _refused(says: str, where: str) -> Refused:
    return Refused(f"{where[0].upper()}{where[1:]} takes {says}. "
                   f"{NOTHING_CHANGED} Write it so.")
