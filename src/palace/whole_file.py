"""A small file written whole: a reader finds the old bytes or the new ones,
and never half of either.

The bytes go to a new file beside it, readable by its owner alone from its
first byte, which is flushed to disk and moved over the old one. The new
file has one name for each path, so what a write that was cut off left
behind is written over by the next. A path therefore has one writer at a
time, which its callers see to. Whoever else may change the file, as a person
who edits it, is seen to by what a caller looks at just before the move.

replaced_whole gives the new file to a caller that fills it by other means,
as a database fills its copy."""

import contextlib
import os
from collections.abc import Callable, Iterator
from pathlib import Path


def _nothing() -> None:
    pass


def write_whole(path: Path, data: bytes,
                just_before: Callable[[], None] = _nothing) -> None:
    """Put data in the file at path, in place of what was there. Raises
    OSError, with what was there left as it was, when it cannot, and
    whatever just_before raises, as replaced_whole has it."""
    with replaced_whole(path, just_before) as new, open(new, "wb") as file:
        file.write(data)


@contextlib.contextmanager
def replaced_whole(path: Path, just_before: Callable[[], None] = _nothing
                   ) -> Iterator[Path]:
    """The path of a new file, empty, which takes the place of what is at
    path once the block has filled it. just_before is called when all is on
    disk and only the move is left. Raises OSError when it cannot. What was
    there is left as it was then, and when the block or just_before
    raises."""
    new = path.with_name(f".{path.name}.new")
    descriptor = os.open(new, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        try:
            os.fchmod(descriptor, 0o600)
            yield new
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        just_before()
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
