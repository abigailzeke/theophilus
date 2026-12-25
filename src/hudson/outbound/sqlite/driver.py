"""The database driver, sqlcipher3, and the only module that imports it. It
carries SQLCipher 4 in its wheel."""

import errno
import os
import re
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlcipher3 import dbapi2 as _sqlcipher

from hudson.ports.store import (
    DISK_FULL,
    FAILED,
    FILE_MISSING,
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
# what the failure is.
_WHY = {5: IN_USE, 6: IN_USE, 10: FAILED, 11: KEY_OR_FILE, 13: DISK_FULL,
        15: FAILED, 26: KEY_OR_FILE}

# Its codes for a file that it was refused: a permission, a file that is only
# to be read or no longer has its name, one that it could not open or make,
# and an authorization. They leave out why, which the system is asked. A code
# in neither place is a statement that is wrong, which is a fault of the code
# and is raised as it is.
_REFUSED = {3, 8, 14, 23}

# What the system's own errors say of the file. Any other is FAILED.
_SAID = {errno.ENOENT: FILE_MISSING,
         errno.EACCES: NO_ACCESS, errno.EPERM: NO_ACCESS,
         errno.EROFS: NO_ACCESS,
         errno.ENOSPC: DISK_FULL, errno.EDQUOT: DISK_FULL}


def connect(path: Path, key: str, *, reading: bool = False,
            waiting: bool = True) -> Connection:
    """Open the database file at path with key, 64 hexadecimal digits, and
    prove the key by a read before anything is written. The file is never
    made. Raises the driver's own error, which translated turns into the
    port's.

    A connection that is reading takes the file as it lies: it plays no
    journal into it, and makes nothing beside it. One that is not waiting
    fails at once where another process holds the file, until wait has it do
    otherwise."""
    if not re.fullmatch("[0-9a-fA-F]{64}", key):
        raise ValueError("a key is 64 hexadecimal digits")
    connection = _sqlcipher.connect(
        f"{path.absolute().as_uri()}?mode="
        f"{'ro&immutable=1' if reading else 'rw'}", uri=True,
        timeout=BUSY_TIMEOUT if waiting else 0, isolation_level=None,
        check_same_thread=False)
    try:
        # SQLCipher writes a log of its own, on Linux to standard error, where
        # the service's log and a command's one line stand alone. What fails
        # is told by the driver's error.
        connection.execute("PRAGMA cipher_log_level = NONE")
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
        # What is deleted is overwritten, and not left on a page that nothing
        # uses.
        connection.execute("PRAGMA secure_delete = ON")
        connection.execute("SELECT count(*) FROM sqlite_master").fetchall()
    except BaseException:
        connection.close()
        raise
    return connection


def wait(connection: Connection) -> None:
    """Have each statement of the connection wait for another process's lock,
    BUSY_TIMEOUT at the most."""
    connection.execute(f"PRAGMA busy_timeout = {round(BUSY_TIMEOUT * 1000)}")


@contextmanager
def translated(path: Path) -> Iterator[None]:
    """Raise StoreUnavailable in place of the driver's error, or of the
    system's, when the database file at path itself fails."""
    try:
        yield
    except _sqlcipher.Error as error:
        code = getattr(error, "sqlite_errorcode", 0) & 0xFF
        if code not in _WHY and code not in _REFUSED:
            raise
        raise StoreUnavailable(_WHY.get(code) or _refused(path)) from error
    except OSError as error:
        raise StoreUnavailable(_SAID.get(error.errno, FAILED)) from error


def _refused(path: Path) -> str:
    """Why SQLite was refused the file at path, or its journal beside it, by
    what the system says of the two. The file is only looked at: to open it
    here would let go of the locks that this process holds on it."""
    try:
        path.stat()
        with tempfile.TemporaryFile(dir=path.parent):
            pass
    except OSError as error:
        return _SAID.get(error.errno, FAILED)
    # With nothing wrong now, what it was is over, or is another file that
    # has taken this one's name.
    return FAILED if os.access(path, os.R_OK | os.W_OK) else NO_ACCESS
