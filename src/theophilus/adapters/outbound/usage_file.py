"""The Usage store port's adapter: the account's latest usage in a small
file of its own, usage.json, in the directory it is given.

The file is JSON with a version number, readable by its owner only, and
written whole and atomically (theophilus.whole_file):

  {"version": 2, "window", "used", "resets_at", "read_at"}

window is the window's length in seconds, used the share of it spent, from
0 to 1, resets_at when it starts again, and read_at the time the usage is
of, or null for one whose time is not known; each time is ISO 8601 in UTC.
Each is held to its bounds as the file is read, so that whatever is read can
be served. A file of version 1, of before a usage had a time, holds no
read_at: it is read as a usage whose time is not known, since the file's own
date is not that time, and the next save writes version 2 in its place. A
release that knows version 1 alone takes a file of version 2 for one at
another version, so it has no usage until its own next save.

A missing file is no usage. Any other file that is not one raises
UsageUnavailable, with why under reason, and the next save replaces it. A
link in its place is not followed, and no more than LIMIT bytes are read:

  not_a_file     a link, or anything else that is no regular file, is in
                 its place
  too_large      it is over LIMIT bytes
  unreadable     it cannot be read
  malformed      it does not hold a usage of a version read here
  other_version  it is at another version, as a later release may write
  not_written    a usage could not be written

The first two are the words of theophilus.whole_file, which reads it."""

import contextlib
import json
import threading
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from theophilus.ports.provider import Usage
from theophilus.ports.usage_store import UsageUnavailable
from theophilus.whole_file import (
    NotFlushed,
    NotRead,
    read_whole,
    write_whole,
)

# The file's name, in the directory it is kept in.
FILE_NAME = "usage.json"

# The version of the file's shape this module writes; and each that it
# reads, with what a file of that version does not hold, as it is read.
VERSION = 2
_NOT_HELD: Mapping[int, Mapping[str, Any]] = {
    1: {"read_at": None}, VERSION: {}}

# The keys of the file, each always written.
KEYS = frozenset({"version", "window", "used", "resets_at", "read_at"})

# The most bytes read of it: thousands of times what a usage takes.
LIMIT = 1024 * 1024


class UsageFile:
    """The Usage store port, with the usage in FILE_NAME in directory.
    Usages are written one at a time."""

    def __init__(self, directory: Path) -> None:
        self.path = Path(directory) / FILE_NAME
        self._lock = threading.Lock()

    def read(self) -> Usage | None:
        try:
            content = read_whole(self.path, LIMIT)
        except FileNotFoundError:
            return None
        except NotRead as unread:
            raise self._unavailable("is not a file that is read",
                                    unread.reason) from unread
        except OSError as error:
            raise self._unavailable(f"cannot be read ({error.strerror})",
                                    "unreadable") from error
        try:
            data = json.loads(content.decode("utf-8"))
        except (ValueError, RecursionError) as error:
            raise self._unavailable("is not JSON in UTF-8",
                                    "malformed") from error
        version = data.get("version") if isinstance(data, dict) else None
        if type(version) is int and version not in _NOT_HELD:
            raise self._unavailable(f"is at version {version}, and version "
                                    f"{VERSION} is the latest read here",
                                    "other_version")
        usage = _usage(data, _NOT_HELD[version]) \
            if type(version) is int else None
        if usage is None:
            raise self._unavailable("does not hold a usage", "malformed")
        return usage

    def save(self, usage: Usage) -> None:
        data = {"version": VERSION, "window": usage.window,
                "used": usage.used,
                "resets_at": _written(usage.resets_at),
                "read_at": None if usage.read_at is None
                else _written(usage.read_at)}
        text = json.dumps(data, indent=2, allow_nan=False) + "\n"
        try:
            # A usage in its place is kept, and is no failure where only its
            # folder could not be flushed after it.
            with self._lock, contextlib.suppress(NotFlushed):
                write_whole(self.path, text.encode("utf-8"))
        except OSError as error:
            raise self._unavailable(f"cannot be written ({error.strerror})",
                                    "not_written") from error

    def _unavailable(self, why: str, reason: str) -> UsageUnavailable:
        return UsageUnavailable(f"{self.path}: {why}", reason=reason)


def _usage(data: dict[str, Any],
           not_held: Mapping[str, Any]) -> Usage | None:
    """Return the usage that data, a file of a version read here, holds,
    with not_held, what a file of that version does not hold; or None when a
    member of it is missing, unknown, of the wrong kind or out of its
    bounds."""
    if set(data) != KEYS - set(not_held):
        return None
    data = {**data, **not_held}
    window, used, read_at = data["window"], data["used"], data["read_at"]
    if type(window) is not int or window <= 0:
        return None
    if type(used) not in (int, float) or not 0 <= used <= 1:
        return None
    try:
        return Usage(window, float(used), _time(data["resets_at"]),
                     None if read_at is None else _time(read_at))
    except (TypeError, ValueError, OverflowError):
        return None


def _time(given: Any) -> datetime:
    """Return the time a file holds as given, in UTC. Raises TypeError,
    ValueError or OverflowError for what is no time with its offset, or is
    one that UTC does not have."""
    time = datetime.fromisoformat(given)
    if time.utcoffset() is None:
        raise ValueError("a time with no offset")
    return time.astimezone(timezone.utc)


def _written(time: datetime) -> str:
    """Return time as the file holds it."""
    return time.astimezone(timezone.utc).isoformat()
