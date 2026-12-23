"""The service's log of its own work: log.jsonl, a plain file of lines that
is readable when the memory does not open.

Each line is one JSON object, {"number", "time", "kind", "facts"}. Its
number is one more than the last and never used again, and its time is in
UTC, to the millisecond. It holds no content: no text, no name and no key,
which its callers see to by the facts they give.

As the log opens, lines over KEPT_DAYS old are dropped, but for the newest,
whose number the next follows, and so is anything that is not a whole line,
as one that a stop cut off. From then on lines are only added. A line that
cannot be written is lost, and said on standard error: the log never stops
the work it tells of."""

import json
import sys
import threading
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, NamedTuple

from palace.whole_file import write_whole

KEPT_DAYS = 90


class _Line(NamedTuple):
    number: int
    time: datetime
    kind: str
    facts: Any
    written: bytes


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
        # The facts of the newest line of each kind.
        self._newest: dict[str, Any] = {}
        try:
            self._open()
        except OSError as error:
            self._lost(error)

    def add(self, kind: str, **facts: Any) -> None:
        """Add a line. Never raises."""
        self._add(kind, facts, again=True)

    def add_once(self, kind: str, **facts: Any) -> None:
        """Add a line, unless the newest of its kind says just that already:
        for what is met again at each of many starts. Never raises."""
        self._add(kind, facts, again=False)

    def _add(self, kind: str, facts: dict[str, Any], again: bool) -> None:
        with self._guard:
            if not again and self._newest.get(kind) == facts:
                return
            entry = {"number": self._number + 1,
                     "time": _written(self._clock()), "kind": kind,
                     "facts": facts}
            line = json.dumps(entry, ensure_ascii=False,
                              separators=(",", ":")).encode("utf-8")
            try:
                with open(self._path, "ab", buffering=0) as file:
                    data = (b"\n" if self._torn else b"") + line + b"\n"
                    self._torn = True
                    if file.write(data) == len(data):
                        self._torn = False
                        self._number += 1
                        self._newest[kind] = facts
            except OSError as error:
                self._lost(error)

    def _open(self) -> None:
        """Read the file, and write it again when anything is dropped."""
        try:
            held = self._path.read_bytes()
        except FileNotFoundError:
            write_whole(self._path, b"")
            return
        lines = [line for each in held.split(b"\n")
                 if (line := _line(each)) is not None]
        if lines:
            newest = max(lines, key=lambda line: line.number)
            self._number = newest.number
            oldest = self._clock() - timedelta(days=KEPT_DAYS)
            lines = [line for line in lines
                     if line.time >= oldest or line is newest]
            self._newest = {line.kind: line.facts for line in
                            sorted(lines, key=lambda line: line.number)}
        kept = b"".join(line.written + b"\n" for line in lines)
        self._torn = bool(held) and not held.endswith(b"\n")
        if kept != held:
            write_whole(self._path, kept)
            self._torn = False

    def _lost(self, error: OSError) -> None:
        print(f"{self._path}: the service's log cannot be written "
              f"({error.strerror}).", file=sys.stderr, flush=True)


def _line(written: bytes) -> _Line | None:
    """A line of the file, or None for one that is not whole."""
    try:
        entry = json.loads(written)
        number, time = entry["number"], datetime.fromisoformat(entry["time"])
        kind = entry["kind"]
        if type(number) is not int or time.tzinfo is None or \
                type(kind) is not str:
            return None
        return _Line(number, time, kind, entry["facts"], written)
    except (ValueError, KeyError, TypeError, RecursionError):
        return None


def _written(moment: datetime) -> str:
    """A time as a line gives it: UTC, to the millisecond."""
    return moment.astimezone(UTC).isoformat(
        timespec="milliseconds").replace("+00:00", "Z")
