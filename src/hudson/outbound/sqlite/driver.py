"""The database driver, sqlcipher3, and the only module that imports it. It
carries SQLCipher 4 in its wheel."""

import errno
import re
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlcipher3 import dbapi2 as _sqlcipher

from hudson.ports.store import (
    DISK_FULL,
    FAILED,
    IN_USE,
    KEY_OR_FILE,
    NO_ACCESS,
    StoreUnavailable,
)

Connection = _sqlcipher.Connection

# How long a statement waits for another process's lock before it fails, in
# seconds.
BUSY_TIMEOUT = 5.0

# SQLite's primary result codes for the database itself failing, each with
# what the failure is. Any other is a statement that is wrong, which is a
# fault of the code and is raised as it is.
_WHY = {3: NO_ACCESS, 5: IN_USE, 6: IN_USE, 8: NO_ACCESS, 10: FAILED,
        11: KEY_OR_FILE, 13: DISK_FULL, 14: NO_ACCESS, 15: FAILED,
        23: NO_ACCESS, 26: KEY_OR_FILE}

# The code of a file that SQLite could not open or make, which leaves out
# why.
_CANNOT_OPEN = 14


def connect(path: Path, key: str, *, reading: bool = False) -> Connection:
    """Open the database file at path with key, 64 hexadecimal digits, and
    prove the key by a read before anything is written. The file is never
    made. Raises the driver's own error, which translated turns into the
    port's.

    A connection that is reading takes the file as it lies: it plays no
    journal into it, and makes nothing beside it."""
    if not re.fullmatch("[0-9a-fA-F]{64}", key):
        raise ValueError("a key is 64 hexadecimal digits")
    connection = _sqlcipher.connect(
        f"{path.absolute().as_uri()}?mode="
        f"{'ro&immutable=1' if reading else 'rw'}", uri=True,
        timeout=BUSY_TIMEOUT, isolation_level=None, check_same_thread=False)
    try:
        # A raw key, taken as it is with no derivation. It holds hexadecimal
        # digits alone, so it cannot end the statement, and PRAGMA key takes
        # no parameter.
        connection.execute(f"PRAGMA key = \"x'{key}'\"")
        # SQLCipher 4's file format, named so that a later SQLCipher still
        # opens the file.
        connection.execute("PRAGMA cipher_compatibility = 4")
        # A write is one transaction over a rollback journal, which is gone
        # as the write ends, so that the file at rest is the whole store. It
        # is on disk when it returns, on a Mac past the disk's own cache.
        connection.execute("PRAGMA synchronous = EXTRA")
        connection.execute("PRAGMA fullfsync = ON")
        connection.execute("SELECT count(*) FROM sqlite_master").fetchall()
    except BaseException:
        connection.close()
        raise
    return connection


@contextmanager
def translated(path: Path) -> Iterator[None]:
    """Raise StoreUnavailable in place of the driver's error, or of the
    system's, when the database file at path itself fails."""
    try:
        yield
    except _sqlcipher.Error as error:
        code = getattr(error, "sqlite_errorcode", 0) & 0xFF
        if code not in _WHY:
            raise
        raise StoreUnavailable(DISK_FULL if code == _CANNOT_OPEN and
                               _full(path) else _WHY[code]) from error
    except OSError as error:
        raise StoreUnavailable(DISK_FULL if _of_room(error) else NO_ACCESS
                               ) from error


def _full(path: Path) -> bool:
    """Whether the system has no room for a file beside the one at path."""
    try:
        with tempfile.TemporaryFile(dir=path.parent):
            return False
    except OSError as error:
        return _of_room(error)


def _of_room(error: OSError) -> bool:
    return error.errno in (errno.ENOSPC, errno.EDQUOT)
