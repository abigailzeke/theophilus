"""The database driver, and the only module that imports it.

The driver is sqlcipher3, which carries SQLCipher 4, with FTS5, built into
its wheel. Replacing it changes this module alone. The rest of the adapter
relies on connect() giving a connection whose execute() runs one statement
with its parameters and gives a cursor, with fetchone(), fetchall() and
rowcount; on in_transaction, set_authorizer() and close(); on Error; and
on translate(). The adapter issues every BEGIN, COMMIT and ROLLBACK itself,
so it needs nothing of the driver's own handling of transactions."""

from contextlib import contextmanager
from pathlib import Path

from sqlcipher3 import dbapi2 as _sqlcipher

from ...errors import StorageError, WriteRefusedError, WrongKeyError
from ...keys import check_key
from ..port import StatementError
from . import schema

Error = _sqlcipher.Error

# How long a statement waits for another process's lock before it fails.
BUSY_TIMEOUT = 5.0

# SQLite's primary result codes that the adapter reads.
_READONLY = 8
_CONSTRAINT = 19
_AUTH = 23
_NOTADB = 26

# The primary result codes of a statement that SQLite refused to prepare
# or run as written: SQLITE_ERROR, which covers a syntax error, a missing
# table or column and malformed JSON; SQLITE_TOOBIG; SQLITE_MISMATCH;
# SQLITE_MISUSE; and SQLITE_RANGE. Every other code but a constraint's is
# the database itself failing: busy or locked, full, unreadable or corrupt,
# read-only, out of memory, or an error of input or output.
_STATEMENT_CODES = frozenset({1, 18, 20, 21, 25})

# What an authorizer answers, and the actions of a statement that only
# reads.
ALLOW = _sqlcipher.SQLITE_OK
DENY = _sqlcipher.SQLITE_DENY
READING_ACTIONS = frozenset({
    _sqlcipher.SQLITE_SELECT, _sqlcipher.SQLITE_READ,
    _sqlcipher.SQLITE_FUNCTION, _sqlcipher.SQLITE_RECURSIVE})
PRAGMA = _sqlcipher.SQLITE_PRAGMA


def connect(path, key, read_only=False):
    """Opens the database file at path with key, 64 hexadecimal digits in
    either case, and proves the key by a read before anything is written.
    The key's form is checked first, before any statement is built or any
    file is made, whatever the caller has checked: InvalidKeyError. A key
    that does not open the file, or a file that is no database, raises
    WrongKeyError and leaves the file's data as it was. read_only opens a
    connection that cannot write the file or its log, and that does not
    copy the log into the file when it closes, as the last connection to
    close otherwise does. With no log beside it, the file holds every
    committed page and is read as it lies, so that nothing is made beside
    it; with one, SQLite reads the log through its shared-memory index."""
    key = check_key(key)
    database, uri = str(path), False
    if read_only:
        mode = "mode=ro" if Path(f"{path}-wal").exists() else \
            "mode=ro&immutable=1"
        database, uri = f"{Path(path).absolute().as_uri()}?{mode}", True
    return _opened(database, uri, key)


def copy(source, path, key):
    """Copies the database file at source into the empty file at path,
    encrypted with the same key, by SQLite's own backup, page by page,
    through a connection of its own that only reads, in one read: called
    while another connection holds the file's write lock, the copy is
    whole, and nothing changes during it. The copy is one file, with no log
    beside it once it is done."""
    key = check_key(key)
    reading = _opened(f"{Path(source).absolute().as_uri()}?mode=ro", True,
                      key)
    try:
        target = _opened(str(path), False, key)
        try:
            reading.backup(target)
        finally:
            target.close()
    finally:
        reading.close()


def _opened(database, uri, key):
    """A connection to database, keyed and proved, as connect gives it."""
    try:
        connection = _sqlcipher.connect(
            database, uri=uri, timeout=BUSY_TIMEOUT, isolation_level=None,
            check_same_thread=False)
    except Error as error:
        raise translate(error) from None
    try:
        # A raw key: SQLCipher takes the 32 bytes as they are, with no key
        # derivation. The key holds hexadecimal digits alone, checked
        # above, so it cannot end the statement; PRAGMA key takes no bound
        # parameter.
        connection.execute(f"PRAGMA key = \"x'{key}'\"")
        # The file format of SQLCipher 4, named rather than left to the
        # library's default, so that a later SQLCipher still opens it.
        connection.execute("PRAGMA cipher_compatibility = 4")
        connection.execute("SELECT count(*) FROM sqlite_master").fetchall()
    except Error as error:
        connection.close()
        if _primary(error) == _NOTADB:
            raise WrongKeyError(
                "the key does not open this database, or the file is not "
                "a database") from None
        raise translate(error) from None
    return connection


def translate(error, reading=False):
    """Mind Palace's own error for an error of the driver: WriteRefusedError
    for a write a rule of the record refuses, with that rule's reason, and
    for a write in a unit that reads; StatementError for a statement that
    cannot be run as written; and StorageError for the database failing."""
    primary = _primary(error)
    if isinstance(error, _sqlcipher.IntegrityError) or \
            primary == _CONSTRAINT:
        return WriteRefusedError(schema.reason(str(error)))
    if reading and primary == _READONLY:
        return WriteRefusedError(schema.reason("unit_reads_only"))
    if primary == _AUTH:
        return WriteRefusedError(schema.reason("inspection_reads_only"))
    if primary in _STATEMENT_CODES or primary is None and isinstance(
            error, (_sqlcipher.ProgrammingError,
                    _sqlcipher.InterfaceError)):
        return StatementError(str(error))
    return StorageError(str(error))


@contextmanager
def translated(reading=False):
    """Raises Mind Palace's own error in place of any error of the
    driver inside it."""
    try:
        yield
    except Error as error:
        raise translate(error, reading) from error


def _primary(error):
    """The primary result code of an error, or None when the driver raised
    it before SQLite ran anything, such as for a wrong number of
    parameters."""
    code = getattr(error, "sqlite_errorcode", None)
    return None if code is None else code & 0xFF
