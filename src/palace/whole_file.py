"""A small file written whole: a reader finds the old bytes or the new ones,
and never half of either.

The bytes go to a new file beside it, readable by its owner alone from its
first byte, which is flushed to disk and moved over the old one. The new
file has one name for each path, so what a write that was cut off left
behind is written over by the next. A path therefore has one writer at a
time, which its callers see to."""

import contextlib
import os
from pathlib import Path


def write_whole(path: Path, data: bytes) -> None:
    """Put data in the file at path, in place of what was there. Raises
    OSError, with what was there left as it was, when it cannot."""
    new = path.with_name(f".{path.name}.new")
    descriptor = os.open(new, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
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
    _flush_folder(path.parent)


def _flush_folder(folder: Path) -> None:
    """Flush a folder's entries, as just changed, to disk."""
    descriptor = os.open(folder, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
