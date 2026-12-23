"""Writes a small text file of the server's own whole and atomically.

A new file beside it, readable by its owner only and synced, is moved over
it, and the move is synced too. So a reader finds the file as it was or as
it is given, never half of it, and a write cut off or refused leaves it as
it was."""

import contextlib
import os
import tempfile
from pathlib import Path


def write_whole(path: Path, text: str) -> None:
    """Write text to the file at path, over the one before.

    Raises OSError, leaving the file as it was and nothing beside it, when
    it cannot be written."""
    descriptor, temporary = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".new", dir=path.parent)
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as file:
            file.write(text)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, path)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(temporary)
        raise
    _sync_directory(path.parent)


def _sync_directory(directory: Path) -> None:
    """Flush the directory's entry for a file just moved into it to disk."""
    descriptor = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
