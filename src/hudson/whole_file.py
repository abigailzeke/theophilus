"""A small file replaced whole: a reader finds the old bytes or the new ones,
and never half of either.

The bytes go to a new file beside it, readable by its owner alone from its
first byte, which is flushed to disk and moved over the old one. The new file
has one name for each path, so what a write that was cut off left behind is
written over by the next. A path therefore has one writer at a time, which
its callers see to."""

import contextlib
import os
from pathlib import Path


def write_whole(path: Path, data: bytes) -> None:
    """Put data in the file at path, in place of what was there, on disk
    before this returns. Raises OSError, with what was there left as it was,
    when it cannot."""
    new = path.with_name(f".{path.name}.new")
    try:
        with open(new, "wb",
                  opener=lambda name, flags: os.open(name, flags, 0o600)
                  ) as file:
            os.fchmod(file.fileno(), 0o600)
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        os.replace(new, path)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(new)
        raise
    folder = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(folder)
    finally:
        os.close(folder)
