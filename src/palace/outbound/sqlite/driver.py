"""The database driver, sqlcipher3, and the only module that imports it. It
carries SQLCipher 4, with FTS5, built into its wheel."""

import os
import re
import time
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Any, TypeVar

from sqlcipher3 import dbapi2 as _sqlcipher

from palace.ports.db import (
    DISK_FULL,
    FAILED,
    IN_USE,
    KEY_OR_FILE,
    NO_ACCESS,
    OTHER_VERSION,
    Gone,
    OutOfTime,
    StorageUnavailable,
)

Connection = _sqlcipher.Connection
Error = _sqlcipher.Error

_Found = TypeVar("_Found")

# The first version of SQLite that has every statement of the schema's steps.
# ALTER TABLE has ALTER COLUMN with it, by SQLite's own release notes.
NEEDS = (3, 53, 0)

# How long a statement waits for another process's lock before it fails, in
# seconds.
BUSY_TIMEOUT = 5.0

_KEY_OR_FILE = (KEY_OR_FILE, "its key does not open its file, or the file is "
                             "damaged")
_IN_USE = (IN_USE, "another process holds its file")

# SQLite's primary result codes for the database itself failing, each with
# what the failure is. Any other is a statement that is wrong, which is a
# fault of the code and is raised as it is.
_WHY = {
    3: (NO_ACCESS, "the system refuses access to its file"),
    5: _IN_USE,
    6: _IN_USE,
    7: (FAILED, "the system is out of memory"),
    8: (NO_ACCESS, "its file cannot be written"),
    10: (FAILED, "its file could not be read or written"),
    11: _KEY_OR_FILE,
    13: (DISK_FULL, "the disk is full"),
    14: (NO_ACCESS, "its file cannot be opened"),
    15: (FAILED, "its file is locked in a way this system does not support"),
    26: _KEY_OR_FILE,
}

# The code of a statement that was interrupted.
_INTERRUPTED = 9

# How many of SQLite's own steps a read takes between two looks at whether
# it is to end, and how often, in seconds, it asks whether its caller has
# gone. A look costs about as much as a step.
_STEPS = 100
_ASKED_EVERY = 0.1


def ready() -> None:
    """Raises StorageUnavailable where the driver has an older SQLite built in
    than a memory needs. It is asked before anything is opened or made, so
    that nothing is changed by what could not then go on."""
    if _sqlcipher.sqlite_version_info < NEEDS:
        raise StorageUnavailable(
            OTHER_VERSION,
            f"its driver, sqlcipher3, has SQLite {_sqlcipher.sqlite_version} "
            f"built in, and this release needs {'.'.join(map(str, NEEDS))} or "
            f"a later one")


def connect(path: Path, key: str, *, reading: bool = False) -> Connection:
    """Open the database file at path with key, 64 hexadecimal digits, and
    prove the key by a read before anything is written. Raises
    StorageUnavailable, with the file left as it was.

    A connection that is reading cannot write the file or its log, and does
    not copy the log into the file as it closes. With no log beside it the
    file is read as it lies, with no lock, and nothing is made beside it:
    looked_at sees to it that nobody changes it meanwhile."""
    if not re.fullmatch("[0-9a-fA-F]{64}", key):
        raise ValueError("a key is 64 hexadecimal digits")
    database, uri = str(path), False
    if reading:
        log = _log(path).exists()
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


def looked_at(path: Path, key: str,
              look: Callable[[Connection], _Found]) -> _Found:
    """What look finds in the file at path, by a connection that is reading,
    so that the file is left as it was whatever is found.

    Another process may open the file meanwhile, or close it, and the look
    may then have met half of a change, or the file without the log it had.
    What it found, or whatever it raised, is therefore taken only when the
    file was still the same after it, and else it is looked at again."""
    until = time.monotonic() + BUSY_TIMEOUT
    while True:
        before = _state(path)
        try:
            with translated(), closing(connect(path, key,
                                               reading=True)) as connection:
                found = look(connection)
        except Exception:
            if _state(path) == before or time.monotonic() >= until:
                raise
        else:
            if _state(path) == before or time.monotonic() >= until:
                return found


def copied(path: Path, key: str, copy: Path) -> None:
    """Copy the file at path into the empty file at copy, as it is at one
    moment, encrypted with the same key.

    SQLite writes the copy anew, with the file's version and its mark, and a
    failure says what it is. Of the other ways that SQLCipher has, its own
    export leaves both out, and the errors of the backup interface have no
    code in this driver, so that a full disk is not told from the rest. The
    bytes alone are never copied: to open the file by any other means lets
    go of the locks that this process holds on it."""
    try:
        with translated(), closing(connect(path, key,
                                           reading=True)) as connection:
            connection.execute("VACUUM INTO ?", (str(copy),))
    finally:
        # A disk with no room leaves it beside what was written.
        copy.with_name(f"{copy.name}-journal").unlink(missing_ok=True)


def scratch() -> Connection:
    """A database in this process's memory alone, never in a file."""
    connection = _sqlcipher.connect(":memory:", isolation_level=None,
                                    check_same_thread=False)
    connection.execute("PRAGMA temp_store = MEMORY")
    return connection


@contextmanager
def translated(*, any_error: bool = False) -> Iterator[None]:
    """Raise StorageUnavailable in place of the driver's error when the
    database itself fails, or in place of any error of the driver, and
    OutOfTime in place of one that ending an ended_after read gives."""
    try:
        yield
    except Error as error:
        code = _primary(error)
        if code == _INTERRUPTED:
            raise OutOfTime from error
        why = _WHY.get(code)
        if why is None:
            if not any_error:
                raise
            why = (FAILED, "the database met an error it has no other word "
                           f"for, {getattr(error, 'sqlite_errorname', None)}")
        raise StorageUnavailable(*why) from error


@contextmanager
def ended_after(connection: Connection, seconds: float,
                gone: Gone) -> Iterator[None]:
    """Interrupt what the connection runs meanwhile, once so many seconds
    have passed or gone says that nobody waits for it. A step that SQLite
    does not divide, as finding one word in one long text, ends first."""
    now = time.monotonic()
    until, asked = now + seconds, now

    def over() -> bool:
        nonlocal asked
        now = time.monotonic()
        if now >= until:
            return True
        if now - asked < _ASKED_EVERY:
            return False
        asked = now
        return gone()

    connection.set_progress_handler(over, _STEPS)
    try:
        yield
    finally:
        connection.set_progress_handler(None, 0)


def _log(path: Path) -> Path:
    return path.with_name(f"{path.name}-wal")


def _state(path: Path) -> Any:
    """What tells whether the file at path is still as it was: its log,
    through which connections see each other's changes, or where it has none
    what every change of the file moves."""
    for each, told in ((_log(path), ("st_ino",)),
                       (path, ("st_ino", "st_size", "st_mtime_ns"))):
        try:
            found = os.stat(each)
        except FileNotFoundError:
            continue
        return each, [getattr(found, name) for name in told]
    return None


def _primary(error: Any) -> int | None:
    """The primary result code of an error, or None when the driver raised
    it before SQLite ran anything."""
    code = getattr(error, "sqlite_errorcode", None)
    return None if code is None else code & 0xFF
