"""The service's log of its own work: log.jsonl, a plain file of lines that
is readable when the memory does not open.

Each line is one JSON object, {"number", "time", "kind", "facts"}. Its
number is one more than the last and never used again, and its time is in
UTC, to the millisecond. It holds no content: no text, no name and no key,
which its callers see to by the facts they give.

As the log opens, lines over KEPT_DAYS old are dropped, but for the newest,
whose number the next follows, and so is anything that is not a whole line,
as one that a stop cut off. From then on lines are only added. What no text
can hold, half of a surrogate pair, is a question mark in a line. A line that
cannot be written is lost, and said on standard error: the log never stops
the work it tells of.

It is read while lines are added, and gives those that are whole by then."""

import json
import sys
import threading
from collections.abc import Callable
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, NamedTuple

from palace.ports.files import file_used
from palace.ports.log import Entry
from palace.whole_file import write_whole

KEPT_DAYS = 90


class _Line(NamedTuple):
    entry: Entry
    written: bytes


class _Said(NamedTuple):
    """What the newest line of a kind says."""

    number: int
    facts: Any


class ServiceLog:
    """The log in the file at path, which is made when it is absent."""

    def __init__(self, path: Path, clock: Callable[[], datetime] =
                 lambda: datetime.now(UTC)) -> None:
        self._path = Path(path)
        self._clock = clock
        self._guard = threading.Lock()
        # Whether the file ends in the middle of a line, which the next line
        # then ends first.
        self._torn = False
        self._number = 0
        # By kind, what its newest line says.
        self._newest: dict[str, _Said] = {}
        try:
            self._open()
        except OSError as error:
            self._lost(error)

    def add(self, kind: str, **facts: Any) -> None:
        """Add a line. Never raises."""
        self._add(kind, facts, None)

    def add_once(self, kind: str, over: str, /, **facts: Any) -> None:
        """Add a line, unless the newest of its kind stands and says just
        that already: for what is met again at each of many starts. A line
        of the kind over tells that what this one tells of is over. Never
        raises."""
        self._add(kind, facts, over)

    def stands(self, kind: str, over: str) -> bool:
        """Whether there is a line of a kind, and none of the kind over has
        come since."""
        with self._guard:
            return self._standing(kind, over) is not None

    def entries(self, after: int | None, most: int
                ) -> tuple[list[Entry], bool]:
        """At most `most` lines, the oldest first, and whether there are more
        after them: those that follow the number given, or for None the
        newest."""
        with file_used("its file cannot be read"):
            held = self._path.read_bytes()
        found = [line.entry for line in _lines(held)]
        if after is None:
            return found[-most:], False
        newer = [entry for entry in found if entry.number > after]
        return newer[:most], len(newer) > most

    def _standing(self, kind: str, over: str) -> _Said | None:
        said, ended = self._newest.get(kind), self._newest.get(over)
        return said if said and (ended is None or
                                 ended.number < said.number) else None

    def _add(self, kind: str, facts: dict[str, Any],
             over: str | None) -> None:
        with self._guard:
            standing = self._standing(kind, over) if over else None
            if standing and standing.facts == facts:
                return
            try:
                line = json.dumps(
                    {"number": self._number + 1,
                     "time": _written(self._clock()), "kind": kind,
                     "facts": facts}, ensure_ascii=False, allow_nan=False,
                    separators=(",", ":")).encode("utf-8", "replace")
                with open(self._path, "ab", buffering=0) as file:
                    data = (b"\n" if self._torn else b"") + line + b"\n"
                    self._torn = True
                    if file.write(data) == len(data):
                        self._torn = False
                        self._number += 1
                        self._newest[kind] = _Said(self._number, facts)
            except Exception as error:
                self._lost(error)

    def _open(self) -> None:
        """Read the file, and write it again when anything is dropped."""
        try:
            held = self._path.read_bytes()
        except FileNotFoundError:
            write_whole(self._path, b"")
            return
        lines = _lines(held)
        if lines:
            newest = lines[-1]
            self._number = newest.entry.number
            oldest = self._clock() - timedelta(days=KEPT_DAYS)
            lines = [line for line in lines
                     if line.entry.time >= oldest or line is newest]
            self._newest = {entry.kind: _Said(entry.number, entry.facts)
                            for entry, _ in lines}
        kept = b"".join(line.written + b"\n" for line in lines)
        self._torn = bool(held) and not held.endswith(b"\n")
        if kept != held:
            write_whole(self._path, kept)
            self._torn = False

    def _lost(self, error: Exception) -> None:
        why = getattr(error, "strerror", None) or type(error).__name__
        # Where nobody can be told, the work goes on all the same.
        with suppress(OSError, ValueError):
            print(f"{self._path}: the service's log cannot be written "
                  f"({why}).", file=sys.stderr, flush=True)


def _lines(held: bytes) -> list[_Line]:
    """The whole lines of the file, by their numbers."""
    return sorted((line for each in held.split(b"\n")
                   if (line := _line(each)) is not None),
                  key=lambda line: line.entry.number)


def _line(written: bytes) -> _Line | None:
    """A line of the file, or None for one that is not whole."""
    try:
        entry = json.loads(written)
        number, time = entry["number"], datetime.fromisoformat(entry["time"])
        kind, facts = entry["kind"], entry["facts"]
        if type(number) is not int or time.tzinfo is None or \
                type(kind) is not str or type(facts) is not dict:
            return None
        return _Line(Entry(number, time, kind, facts), written)
    except (ValueError, KeyError, TypeError, RecursionError):
        return None


def _written(moment: datetime) -> str:
    """A time as a line gives it: UTC, to the millisecond."""
    return moment.astimezone(UTC).isoformat(
        timespec="milliseconds").replace("+00:00", "Z")
