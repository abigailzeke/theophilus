"""The dashboard's own file: which panels the user has chosen to show or
to hide, the order the user has put them in, and the size the user has given
each, all by panel ID.

It is FILE_NAME in the directory it is given, the Settings file's, and
apart from the settings: an earlier version, which does not know it,
passes it over. It is JSON, {"version": 1, "shown": {"<panel ID>": true or
false}, "order": ["<panel ID>", ...], "size": {"<panel ID>": "<size>"}},
readable by its owner only, and written whole and atomically
(theophilus.whole_file), so a reader never finds half of one. Only what the
user chose is in it: an ID that shown or size does not hold takes its
panel's default, and one whose panel is gone stays, and shows nothing. A
size is any string: which words are sizes is not known here, so that one of
a later version stays as it is.

order and size came after shown, and the version is the same: a file without
one is of none chosen, and so is one whose order is not a list of distinct
strings, or whose size is not an object of strings. The rest of such a file
holds all the same, and the first read that meets either tells of it, once
in a process. Any member of the object that a choice is not about is kept as
it is by its write, so that an earlier version, which knows no order or no
size, keeps it.

A file that cannot be read counts as no choice made, with the reason, and
reading never raises. What the next choice does with it depends on what
it is. A broken one is replaced: a link or anything else that is no
regular file, one over LIMIT bytes, and one that does not hold what this
module writes, as one cut short, empty or of another shape. One that may
hold choices that are only out of reach is kept, and the choice is not
made: one the system cannot read now, and one of a newer version, whose
choices this module cannot tell."""

import contextlib
import json
import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from theophilus.dashboard import ChoiceRefused
from theophilus.whole_file import (
    NotFlushed,
    NotRead,
    read_whole,
    write_whole,
)

# The file's name, in the directory it is kept in, and the version of its
# shape that this module reads and writes.
FILE_NAME = "dashboard.json"
VERSION = 1

# The most bytes read of it: room for thousands of panels.
LIMIT = 1024 * 1024

# Why a file counts as no choice made, each a word the log keeps, beside
# those a file is not read by.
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
    for those chosen; why the file counts as no choice made, a word above,
    or None for one that was read or is missing; the IDs of the panels in
    the order chosen, none for no order; and each panel's size, by its ID,
    for those chosen."""
    shown: Mapping[str, bool] = field(default_factory=dict)
    reason: str | None = None
    order: tuple[str, ...] = ()
    size: Mapping[str, str] = field(default_factory=dict)


class DashboardFile:
    """The dashboard's file, FILE_NAME in directory. Choices are written
    one at a time, so that none given at once is lost.

    order_ignored: called once, the first time a read finds an order that
        is not a list of distinct strings, which counts as none.
    size_ignored: the same, of a size that is not an object of strings."""

    def __init__(self, directory: Path,
                 order_ignored: Callable[[], None] = lambda: None,
                 size_ignored: Callable[[], None] = lambda: None) -> None:
        self.path = Path(directory) / FILE_NAME
        self._lock = threading.Lock()
        # What tells of a member that counts as none, until it has.
        self._ignored = {"order": order_ignored, "size": size_ignored}

    def read(self) -> Chosen:
        """Return the choices as the file holds them now."""
        try:
            data = self._data()
        except _Unread as unread:
            return Chosen(reason=unread.reason)
        except OSError:
            return Chosen(reason=CANNOT_READ)
        order, size = _order(data), _size(data)
        for member, found in (("order", order), ("size", size)):
            if found is None:
                self._tell_ignored(member)
        return Chosen(data.get("shown", {}), order=order or (),
                      size=size or {})

    def show(self, panel: str, shown: bool) -> None:
        """Keep whether the panel whose ID is panel is shown, as the user's
        choice. Raises OSError when the file cannot be read or written, and
        ChoiceRefused when it is of a newer version, each with what was
        there left as it was."""
        with self._lock:
            data = self._to_change()
            self._write({**data, "shown": {**data["shown"], panel: shown}})

    def arrange(self, order: Sequence[str]) -> None:
        """Keep order, the IDs of panels, each once, as the user's order, in
        place of the one before. Raises what show does."""
        with self._lock:
            self._write({**self._to_change(), "order": list(order)})

    def resize(self, panel: str, size: str) -> None:
        """Keep size as that of the panel whose ID is panel, as the user's
        choice. Raises what show does."""
        with self._lock:
            data = self._to_change()
            self._write({**data, "size": {**(_size(data) or {}),
                                          panel: size}})

    def _tell_ignored(self, member: str) -> None:
        """Tell that member of the file counts as none, the first time."""
        with self._lock:
            tell = self._ignored.pop(member, None)
        if tell is not None:
            tell()

    def _to_change(self) -> dict[str, Any]:
        """Return the object the next choice is written into: the file's,
        or, where it is missing or broken, one of no choice made. It always
        has its version and its shown, without which no version reads it.
        Raises OSError, and ChoiceRefused for one of a newer version."""
        try:
            data = self._data()
        except _Unread as unread:
            if unread.reason == NEWER_VERSION:
                raise ChoiceRefused(NEWER_VERSION) from None
            data = {}
        return {"version": VERSION, "shown": {}, **data}

    def _data(self) -> dict[str, Any]:
        """Return the object the file holds, or an empty one when it is
        missing. Raises OSError when the system cannot read it."""
        try:
            data = json.loads(read_whole(self.path, LIMIT).decode("utf-8"))
        except FileNotFoundError:
            return {}
        except NotRead as unread:
            raise _Unread(unread.reason) from None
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

    def _write(self, data: dict[str, Any]) -> None:
        """Write the file whole. A choice that is in its place is made, and
        is no failure where only its folder could not be flushed after it."""
        text = json.dumps(data, indent=2) + "\n"
        with contextlib.suppress(NotFlushed):
            write_whole(self.path, text.encode("utf-8"))


def _order(data: Mapping[str, Any]) -> tuple[str, ...] | None:
    """Return the order an object of choices holds, empty where it holds
    none, or None for one that is not a list of distinct strings. Any string
    is taken, as any is of shown: a tool's panel has the tool's own ID, to
    the letter, which may be longer than a line or hold what no line
    does."""
    order = data.get("order", [])
    if not isinstance(order, list) or \
            not all(isinstance(id, str) for id in order) or \
            len(set(order)) != len(order):
        return None
    return tuple(order)


def _size(data: Mapping[str, Any]) -> dict[str, str] | None:
    """Return the sizes an object of choices holds, by panel ID, empty where
    it holds none, or None for a size that is not an object of strings. Any
    string is taken: which are sizes is for whoever draws a panel to say."""
    size = data.get("size", {})
    if not isinstance(size, dict) or \
            not all(isinstance(each, str) for each in size.values()):
        return None
    return size
