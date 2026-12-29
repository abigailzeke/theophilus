"""A small file of Theophilus's own, written whole: the one writer of the
settings, the agent's photo, the dashboard's choices, the panels that the
modules last offered, the work queue and the account's latest usage.

write_whole puts a new file in place of the one at a path, so that whoever
reads it finds the old bytes or the new ones, and never half of either: the
bytes are written to a new file beside it, flushed to disk, and moved over
it, and then the folder's own entries are flushed. The new file is made
under a random name that no file has, and is readable by its owner only
from its first byte, since the settings hold keys. Until it is moved, the
file there is as it was, and a write that fails leaves nothing beside it.

A write cut off, by a crash among other causes, can leave its new file
half written; the next write of that path removes it. So a path has one
writer at a time, which each class that writes here sees to by a lock.

read_whole reads one back: the regular file at a path, and nothing put in
its place, up to a limit."""

import contextlib
import errno
import os
import stat
import tempfile
from pathlib import Path

# How a new file is named until it is moved: a dot and the file's own name,
# what mkstemp adds, and this.
_NEW = ".new"

# Why what is at a path is not read, each a word the log keeps.
NOT_A_FILE = "not_a_file"
TOO_LARGE = "too_large"


class NotFlushed(OSError):
    """The new file is whole and in its place, and the folder's entries
    could not be flushed after it, so a crash of the machine may still
    undo it."""


class NotRead(Exception):
    """What is at the path is not a file that is read: a link, a folder or
    anything else that is no regular file, or one over the limit. reason is
    a word above."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def read_whole(path: Path, limit: int) -> bytes:
    """Return the bytes of the regular file at path, at most limit of them.

    A link there is not followed, and a FIFO is not waited for. Raises
    NotRead for either, or for a file over limit; FileNotFoundError when
    nothing is there; and any other OSError when the system cannot read
    it."""
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW |
                             os.O_CLOEXEC | os.O_NONBLOCK)
    except OSError as error:
        if error.errno == errno.ELOOP:
            raise NotRead(NOT_A_FILE) from None
        raise
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise NotRead(NOT_A_FILE)
        data = b""
        while piece := os.read(descriptor, limit + 1 - len(data)):
            data += piece
    finally:
        os.close(descriptor)
    if len(data) > limit:
        raise NotRead(TOO_LARGE)
    return data


def write_whole(path: Path, data: bytes) -> None:
    """Put data in the file at path, in place of what was there.

    First removes what a write of path that was cut off left. Raises
    NotFlushed once the file is in its place, and any other OSError with
    what was at path left as it was."""
    folder = path.parent
    _remove_left(path)
    descriptor, new = tempfile.mkstemp(prefix=f".{path.name}.", suffix=_NEW,
                                       dir=folder)
    try:
        with os.fdopen(descriptor, "wb") as file:
            os.fchmod(file.fileno(), 0o600)
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        os.replace(new, path)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(new)
        raise
    try:
        sync_folder(folder)
    except OSError as error:
        raise NotFlushed(*error.args) from error


def sync_folder(folder: Path) -> None:
    """Flush a folder's entries, as just changed, to disk."""
    descriptor = os.open(folder, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _remove_left(path: Path) -> None:
    """Remove each new file that a write of path left beside it, a file or
    a link named as write_whole names its own, or by that name with nothing
    added. A folder so named is left, and so is one that cannot be
    removed."""
    start = f".{path.name}"
    for name in os.listdir(path.parent):
        if name == start + _NEW or \
                (name.startswith(f"{start}.") and name.endswith(_NEW)):
            with contextlib.suppress(OSError):
                left = path.with_name(name)
                if left.is_symlink() or not left.is_dir():
                    os.unlink(left)
