"""A folder for what is being made, inside the one that it is made for: a copy
of the store, until it is whole and has its name, or has gone out, or until it
is proved and takes the store's place.

It goes as the block ends. A process that is killed leaves its own behind, and
clear removes what was left there. Whoever is at work holds a lock on the
folder round it, shared with others who are, and the system lets go of that
however the process ends: so nothing is cleared that is still at work."""

import contextlib
import fcntl
import os
import shutil
import tempfile
from collections.abc import Iterator
from pathlib import Path

_NAME = ".hudson-copy-"


@contextlib.contextmanager
def passing(folder: Path) -> Iterator[Path]:
    """A new folder inside folder, for its owner alone, for as long as the
    block runs. What was left there before is cleared first. What the system
    refuses in the new one is told as refused in folder, which is the one
    that the user knows."""
    clear(folder)
    with _reached(folder) as descriptor:
        # Where the system has no such lock, nobody clears anything either.
        with contextlib.suppress(OSError):
            fcntl.flock(descriptor, fcntl.LOCK_SH)
        try:
            with tempfile.TemporaryDirectory(prefix=_NAME, dir=folder
                                             ) as inside:
                yield Path(inside)
        except OSError as error:
            if _NAME in str(error.filename):
                error.filename = str(folder)
            raise


def clear(folder: Path) -> None:
    """Remove what those that were killed left inside folder. Where one is
    still at work there, or the system cannot say, all of it is let be until
    the next time."""
    with _reached(folder) as descriptor:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return
        for left in folder.glob(f"{_NAME}*"):
            shutil.rmtree(left, ignore_errors=True)


def settle(made: Path, to: Path) -> None:
    """Give the file made its own name, to, on the same disk, where nothing
    is. Raises FileExistsError where something is."""
    os.close(os.open(to, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
    try:
        os.replace(made, to)
    except BaseException:
        to.unlink()
        raise


@contextlib.contextmanager
def _reached(folder: Path) -> Iterator[int]:
    descriptor = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
    try:
        yield descriptor
    finally:
        os.close(descriptor)
