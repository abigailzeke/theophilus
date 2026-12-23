"""The database driver, sqlcipher3, and the only module that imports it. It
carries SQLCipher 4, with FTS5, built into its wheel."""

import re
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from sqlcipher3 import dbapi2 as _sqlcipher

from palace.ports.db import StorageUnavailable

Connection = _sqlcipher.Connection
Error = _sqlcipher.Error

# How long a statement waits for another process's lock before it fails, in
# seconds.
BUSY_TIMEOUT = 5.0

# SQLite's primary result codes for the database itself failing, each with
# what the failure is. Any other is a statement that is wrong, which is a
# fault of the code and is raised as it is.
_WHY = {
    3: "the system refuses access to its file",
    5: "another process holds its file",
    6: "another process holds its file",
    7: "the system is out of memory",
    8: "its file cannot be written",
    10: "its file could not be read or written",
    11: "its file is damaged",
    13: "the disk is full",
    14: "its file cannot be opened",
    15: "its file is locked by a way this system does not support",
    26: "its key does not open its file, or the file is damaged",
}


def connect(path: Path, key: str, *, reading: bool = False) -> Connection:
    """Open the database file at path with key, 64 hexadecimal digits, and
    prove the key by a read before anything is written. Raises
    StorageUnavailable, with the file left as it was.

    A connection that is reading cannot write the file or its log, and does
    not copy the log into the file as it closes. With no log beside it the
    file is read as it lies, and nothing is made beside it."""
    if not re.fullmatch("[0-9a-fA-F]{64}", key):
        raise ValueError("a key is 64 hexadecimal digits")
    database, uri = str(path), False
    if reading:
        log = path.with_name(f"{path.name}-wal").exists()
        database = (f"{path.absolute().as_uri()}?mode=ro"
                    f"{'' if log else '&immutable=1'}")
        uri = True
    with translated():
        connection = _sqlcipher.connect(
            database, uri=uri, timeout=BUSY_TIMEOUT, isolation_level=None,
            check_same_thread=False)
        try:
            # A raw key, taken as it is with no derivation. It holds
            # hexadecimal digits alone, so it cannot end the statement, and
            # PRAGMA key takes no parameter.
            connection.execute(f"PRAGMA key = \"x'{key}'\"")
            # SQLCipher 4's file format, named so that a later SQLCipher
            # still opens the file.
            connection.execute("PRAGMA cipher_compatibility = 4")
            connection.execute("SELECT count(*) FROM sqlite_master"
                               ).fetchall()
        except BaseException:
            connection.close()
            raise
    return connection


def scratch() -> Connection:
    """A database in this process's memory alone, never in a file."""
    connection = _sqlcipher.connect(":memory:", isolation_level=None,
                                    check_same_thread=False)
    connection.execute("PRAGMA temp_store = MEMORY")
    return connection


@contextmanager
def translated() -> Iterator[None]:
    """Raise StorageUnavailable in place of the driver's error when the
    database itself fails."""
    try:
        yield
    except Error as error:
        why = _WHY.get(_primary(error))
        if why is None:
            raise
        raise StorageUnavailable(why) from error


def _primary(error: Any) -> int | None:
    """The primary result code of an error, or None when the driver raised
    it before SQLite ran anything."""
    code = getattr(error, "sqlite_errorcode", None)
    return None if code is None else code & 0xFF
