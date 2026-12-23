"""The dashboard's own file: which panels the user has chosen to show or
to hide, by panel ID.

It is FILE_NAME in the directory it is given, the Settings file's, and
apart from the settings: an earlier version, which does not know it,
passes it over. It is JSON, {"version": 1, "shown": {"<panel ID>": true or
false}}, readable by its owner only, and written whole and atomically
(theophilus.whole_file), so a reader never finds half of one. Only what
the user chose is in it: an ID it does not hold takes its panel's default,
and one whose panel is gone stays, and shows nothing. Any other member of
the object is kept as it is by a write.

A file that cannot be read counts as no choice made, with the reason, and
reading never raises. What the next choice does with it depends on what
it is. A broken one is replaced: a link or anything else that is no
regular file, one over LIMIT bytes, and one that does not hold what this
module writes, as one cut short, empty or of another shape. One that may
hold choices that are only out of reach is kept, and the choice is not
made: one the system cannot read now, and one of a newer version, whose
choices this module cannot tell."""

import contextlib
import errno
import json
import os
import stat
import threading
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from theophilus.dashboard import ChoiceRefused
from theophilus.whole_file import NotFlushed, write_whole

# The file's name, in the directory it is kept in, and the version of its
# shape that this module reads and writes.
FILE_NAME = "dashboard.json"
VERSION = 1

# The most bytes read of it: room for thousands of panels.
LIMIT = 1024 * 1024

# Why a file counts as no choice made, each a word the log keeps.
NOT_A_FILE = "not_a_file"
TOO_LARGE = "too_large"
CANNOT_READ = "cannot_read"
NOT_CHOICES = "not_choices"
NEWER_VERSION = "newer_version"


class _Unread(Exception):
    """The file holds nothing this module reads as choices. reason is a
    word above."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class Chosen:
    """What the user has chosen: whether each panel is shown, by its ID,
    for those chosen; and why the file counts as no choice made, a word
    above, or None for one that was read or is missing."""
    shown: Mapping[str, bool] = field(default_factory=dict)
    reason: str | None = None


class DashboardFile:
    """The dashboard's file, FILE_NAME in directory. Choices are written
    one at a time, so that none given at once is lost."""

    def __init__(self, directory: Path) -> None:
        self.path = Path(directory) / FILE_NAME
        self._lock = threading.Lock()

    def read(self) -> Chosen:
        """Return the choices as the file holds them now."""
        try:
            return Chosen(self._data().get("shown", {}))
        except _Unread as unread:
            return Chosen(reason=unread.reason)
        except OSError:
            return Chosen(reason=CANNOT_READ)

    def show(self, panel: str, shown: bool) -> None:
        """Keep whether the panel whose ID is panel is shown, as the user's
        choice. Raises OSError when the file cannot be read or written, and
        ChoiceRefused when it is of a newer version, each with what was
        there left as it was."""
        with self._lock:
            try:
                data = self._data()
            except _Unread as unread:
                if unread.reason == NEWER_VERSION:
                    raise ChoiceRefused(NEWER_VERSION) from None
                data = {}
            self._write({**data, "version": VERSION, "shown": {
                **data.get("shown", {}), panel: shown}})

    def _data(self) -> dict[str, Any]:
        """Return the object the file holds, or an empty one when it is
        missing. Raises OSError when the system cannot read it."""
        try:
            data = json.loads(self._bytes().decode("utf-8"))
        except FileNotFoundError:
            return {}
        except OSError as error:
            if error.errno == errno.ELOOP:
                raise _Unread(NOT_A_FILE) from None
            raise
        except (ValueError, RecursionError):
            raise _Unread(NOT_CHOICES) from None
        version = data.get("version") if isinstance(data, dict) else None
        if type(version) is not int:
            raise _Unread(NOT_CHOICES)
        if version > VERSION:
            raise _Unread(NEWER_VERSION)
        if version != VERSION or not isinstance(data.get("shown"), dict) or \
                not all(isinstance(shown, bool)
                        for shown in data["shown"].values()):
            raise _Unread(NOT_CHOICES)
        return data

    def _bytes(self) -> bytes:
        """Return the bytes of the regular file at the path. A link there is
        not followed, and raises OSError with ELOOP; a FIFO is not waited
        for."""
        descriptor = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW |
                             os.O_CLOEXEC | os.O_NONBLOCK)
        try:
            if not stat.S_ISREG(os.fstat(descriptor).st_mode):
                raise _Unread(NOT_A_FILE)
            data = b""
            while piece := os.read(descriptor, LIMIT + 1 - len(data)):
                data += piece
        finally:
            os.close(descriptor)
        if len(data) > LIMIT:
            raise _Unread(TOO_LARGE)
        return data

    def _write(self, data: dict[str, Any]) -> None:
        """Write the file whole. A choice that is in its place is made, and
        is no failure where only its folder could not be flushed after it."""
        text = json.dumps(data, indent=2) + "\n"
        with contextlib.suppress(NotFlushed):
            write_whole(self.path, text.encode("utf-8"))
