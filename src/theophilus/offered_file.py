"""The file of the panels that the modules last offered, each module's under
its ID, so that a module which cannot be reached at a start has its panels in
their places all the same.

It is FILE_NAME in the directory it is given, the dashboard's file's. It is
JSON, {"version": 1, "modules": {"<module's ID>": [<a panel>, ...]}}, readable
by its owner only, and written whole and atomically (theophilus.whole_file),
where what is to be kept is other than what it holds. A panel is an object of
what the module said of it, as it said it: its address, uri, and its name, each
a text; its title and its icon, each a text or null; and says, an object of
the rest. No word of what a panel holds is in it.

A file that cannot be read counts as none, whatever the reason, which unread
is told; and the next that is to be kept replaces it, since all that is in it
is told again by whoever offers it. One that cannot be written stays as it
was, which unkept is told, and so it does where what is to be kept would take
more than LIMIT bytes, which no start would read: that is known in the process
alone, and stops nothing."""

import contextlib
import json
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from theophilus.whole_file import (
    TOO_LARGE,
    NotFlushed,
    NotRead,
    read_whole,
    write_whole,
)

# The file's name, in the directory it is kept in, and the version of its
# shape that this module reads and writes.
FILE_NAME = "module_panels.json"
VERSION = 1

# The most bytes of it, as it is read and as it is written: room for four
# modules, each with as many panels as one may have and an icon to each.
LIMIT = 1024 * 1024

# Why a file counts as none, or is not written, each a word the log keeps,
# beside those a file is not read by.
CANNOT_READ = "cannot_read"
CANNOT_WRITE = "cannot_write"
NOT_PANELS = "not_panels"
NEWER_VERSION = "newer_version"

# What a panel is made of, each with the types that it may have.
_TEXT, _TEXT_OR_NONE = (str,), (str, type(None))
_PANEL = {"uri": _TEXT, "name": _TEXT, "title": _TEXT_OR_NONE,
          "icon": _TEXT_OR_NONE, "says": (dict,)}

# The panels that each module offered, by its ID.
Offered = Mapping[str, Sequence[Mapping[str, Any]]]


class OfferedFile:
    """The file, FILE_NAME in directory. One caller at a time uses it.

    unread: told why the file could not be read, in a word.
    unkept: told why it could not be written, in a word, and the system's
        error, or None where that is no fault of the system's."""

    def __init__(self, directory: Path, unread: Callable[[str], None],
                 unkept: Callable[[str, OSError | None], None]) -> None:
        self.path = Path(directory) / FILE_NAME
        self._unread = unread
        self._unkept = unkept
        # What the file holds, as it was last read or written; or None where
        # that is not known, or is nothing that is read.
        self._held: Offered | None = {}

    def read(self) -> Offered:
        """Return what each module offered, as the file holds it, or nothing
        for one that is missing or could not be read."""
        self._held = None
        try:
            self._held = _panels(read_whole(self.path, LIMIT))
        except FileNotFoundError:
            self._held = {}
        except NotRead as error:
            self._unread(error.reason)
        except OSError:
            self._unread(CANNOT_READ)
        return self._held or {}

    def keep(self, offered: Offered) -> None:
        """Have the file hold what each module offered, and no other's, where
        it holds anything else."""
        if offered == self._held:
            return
        data = (json.dumps({"version": VERSION, "modules": offered},
                           indent=2) + "\n").encode("utf-8")
        if len(data) > LIMIT:
            self._unkept(TOO_LARGE, None)
            return
        try:
            # It is in its place, where only the folder could not be flushed.
            with contextlib.suppress(NotFlushed):
                write_whole(self.path, data)
        except OSError as error:
            self._unkept(CANNOT_WRITE, error)
        else:
            self._held = offered


def _panels(data: bytes) -> Offered:
    """Return what the file's bytes hold. Raises NotRead for any that are not
    what this module writes."""
    try:
        held = json.loads(data.decode("utf-8"))
    except (ValueError, RecursionError):
        raise NotRead(NOT_PANELS) from None
    version = held.get("version") if isinstance(held, dict) else None
    if type(version) is int and version > VERSION:
        raise NotRead(NEWER_VERSION)
    modules = held.get("modules") if type(version) is int and \
        version == VERSION else None
    if not isinstance(modules, dict) or \
            not all(isinstance(panels, list) and all(map(_is_panel, panels))
                    for panels in modules.values()):
        raise NotRead(NOT_PANELS)
    return modules


def _is_panel(held: Any) -> bool:
    return isinstance(held, dict) and held.keys() == _PANEL.keys() and \
        all(isinstance(held[name], types) for name, types in _PANEL.items())
