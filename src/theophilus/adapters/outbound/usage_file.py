"""The Usage store port's adapter: the account's latest usage in a small
file of its own, usage.json, in the directory it is given.

The file is JSON with a version number, readable by its owner only, and
written whole and atomically (theophilus.whole_file):

  {"version": 1, "window", "used", "resets_at"}

window is the window's length in seconds, used the share of it spent, from
0 to 1, and resets_at when it starts again, ISO 8601 in UTC. Each is held
to its bounds as the file is read, so that whatever is read can be served.
A missing file is no usage. Any other file that is not one raises
UsageUnavailable, with why under reason, and the next save replaces it:

  not_a_file     something other than a regular file is in its place
  unreadable     it cannot be read
  malformed      it does not hold a usage of version 1
  other_version  it is at another version, as a later release may write
  not_written    a usage could not be written"""

import contextlib
import json
import stat
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from theophilus.ports.provider import Usage
from theophilus.ports.usage_store import UsageUnavailable
from theophilus.whole_file import NotFlushed, write_whole

# The file's name, in the directory it is kept in.
FILE_NAME = "usage.json"

# The version of the file's shape this module reads and writes.
VERSION = 1

# The keys of the file, each always written.
KEYS = frozenset({"version", "window", "used", "resets_at"})


class UsageFile:
    """The Usage store port, with the usage in FILE_NAME in directory.
    Usages are written one at a time."""

    def __init__(self, directory: Path) -> None:
        self.path = Path(directory) / FILE_NAME
        self._lock = threading.Lock()

    def read(self) -> Usage | None:
        try:
            # A FIFO in its place would hold the read for good.
            if not stat.S_ISREG(self.path.stat().st_mode):
                raise self._unavailable("is not a regular file",
                                        "not_a_file")
            content = self.path.read_bytes()
        except FileNotFoundError:
            return None
        except OSError as error:
            raise self._unavailable(f"cannot be read ({error.strerror})",
                                    "unreadable") from error
        try:
            data = json.loads(content.decode("utf-8"))
        except (ValueError, RecursionError) as error:
            raise self._unavailable("is not JSON in UTF-8",
                                    "malformed") from error
        version = data.get("version") if isinstance(data, dict) else None
        if type(version) is int and version != VERSION:
            raise self._unavailable(f"is at version {version}, and version "
                                    f"{VERSION} is the one read here",
                                    "other_version")
        usage = _usage(data) if type(version) is int else None
        if usage is None:
            raise self._unavailable("does not hold a usage", "malformed")
        return usage

    def save(self, usage: Usage) -> None:
        data = {"version": VERSION, "window": usage.window,
                "used": usage.used,
                "resets_at": usage.resets_at.astimezone(
                    timezone.utc).isoformat()}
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


def _usage(data: dict[str, Any]) -> Usage | None:
    """Return the usage that data, a file of this version, holds, or None
    when a member of it is missing, unknown, of the wrong kind or out of
    its bounds."""
    if set(data) != KEYS:
        return None
    window, used, given = data["window"], data["used"], data["resets_at"]
    if type(window) is not int or window <= 0:
        return None
    if type(used) not in (int, float) or not 0 <= used <= 1:
        return None
    try:
        resets_at = datetime.fromisoformat(given)
        if resets_at.utcoffset() is None:
            return None
        return Usage(window, float(used), resets_at.astimezone(timezone.utc))
    except (TypeError, ValueError, OverflowError):
        return None
