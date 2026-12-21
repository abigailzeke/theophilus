"""The SQLite adapter: the store's port over one SQLCipher database,
palace.db, in the directory it is given.

    store = SqliteStore(directory, key)
    with store.write() as unit:
        ...
    store.close()

One connection serves the store, and its caller serialises every use of
it. Opening checks the key's form before anything is made, makes the
directory and the file for their owner alone, proves the key by a read
before any write, refuses a file that is not this schema's at its version,
configures the connection for durability, and builds an empty file. The
key opens the file, and is not kept.

The key, the version and the application_id are read on a connection
opened read-only, and the connection that writes opens only once the file
is accepted, so that a file refused is left byte for byte as it was, with
any log a crash left beside it. The limit is SQLite's: to read a log, a
read-only connection makes the log's shared-memory index, palace.db-shm,
when none is there, and leaves it. It holds no row, only where the log's
pages are, and is rebuilt from the log; SQLite reads no log without it
when the file is opened read-only. A file with no log beside it is read
as it lies, and nothing is made.

A write unit is one transaction that holds the write lock from its start,
and a read unit one snapshot in which every write is refused. Units do not
nest. After an operation raises, a unit is good only for rolling back:
every later use of it raises StatementError, until a savepoint that was
open when the operation raised is rolled back, which restores it. A unit
whose block ends with no error after an operation in it raised is rolled
back, and raises StatementError, so that an operation half written is
never committed.

Beyond the port, inspect() gives the rows of one statement that only
reads, for tests and the evaluation set alone."""

import functools
import os
from contextlib import contextmanager
from pathlib import Path

from ...errors import (
    ClosedError,
    MindPalaceError,
    SchemaVersionError,
    StorageError,
    WriteRefusedError,
)
from ...keys import check_key
from ..port import StatementError, Store, Unit
from . import driver, schema
from .queue import Queue
from .record import Record

DATABASE = "palace.db"


def copy_name(version):
    """The name of the copy of the file kept before it was upgraded from
    version: beside the file, saying the version it holds, and never
    opened by Mind Palace, which opens DATABASE alone."""
    return f"{DATABASE}.version-{version}-copy"

# The operations that write: in a unit that reads, each is refused before
# any statement runs.
WRITES = frozenset({
    "add_message", "add_consolidation", "add_attachment", "join_message",
    "remove_attachment", "change_settings", "add_entity",
    "rename_entities", "add_relationship", "write_profile", "add_episode",
    "join_event", "replace_episode", "add_event", "add_change",
    "add_pattern", "replace_patterns", "put_summary", "mark_stale",
    "remove_summary", "save_context", "add_task", "save_task",
    "recover_running"})

# The pragmas an inspection may run with an argument, each of which only
# reads.
_READING_PRAGMAS = frozenset({
    "table_info", "table_xinfo", "index_list", "index_info", "index_xinfo",
    "foreign_key_list", "foreign_key_check", "integrity_check",
    "quick_check"})

# The pragmas an inspection may run with none, each of which then gives a
# setting of the file or the connection; data_version is the one the
# full-text indexes read for themselves. Not every pragma given nothing
# only reads: a checkpoint copies the log's pages into the file.
_SETTINGS_READ = _READING_PRAGMAS | {
    "application_id", "user_version", "data_version", "foreign_keys",
    "recursive_triggers", "query_only", "journal_mode", "synchronous",
    "fullfsync", "checkpoint_fullfsync", "temp_store", "busy_timeout",
    "cipher_version"}


class SqliteStore(Store):
    """palace.db in directory, opened with key. The directory's parent
    must exist, or opening raises FileNotFoundError: the directory is made
    for its owner alone when it is absent, and an existing one keeps its
    owner and mode. The file, and the two files of its log, are for their
    owner alone."""

    def __init__(self, directory, key):
        key = check_key(key)
        self.directory = Path(directory)
        self.path = self.directory / DATABASE
        _prepare(self.directory, self.path)
        reading = driver.connect(self.path, key, read_only=True)
        try:
            with driver.translated():
                empty = schema.check(reading)
                # Only a file at an older version takes the write lock to
                # be upgraded.
                upgrading = not empty and reading.execute(
                    "PRAGMA user_version").fetchone()[0] in schema.UPGRADES
        finally:
            reading.close()
        connection = driver.connect(self.path, key)
        try:
            with driver.translated():
                _configure(connection)
                if empty:
                    schema.build(connection)
                elif upgrading:
                    schema.upgrade(connection, lambda version: _keep_copy(
                        self.path, key, version))
        except BaseException:
            connection.close()
            raise
        self._connection = connection
        self._unit = None

    def __repr__(self):
        state = "closed" if self._connection is None else "open"
        return f"<SqliteStore {str(self.path)!r} {state}>"

    @contextmanager
    def write(self):
        with self._unit_of(reading=False) as unit:
            yield unit

    @contextmanager
    def read(self):
        with self._unit_of(reading=True) as unit:
            yield unit

    @property
    def schema_version(self):
        """The user_version the file holds."""
        if self._connection is None:
            raise ClosedError("the store is closed")
        with driver.translated():
            return self._connection.execute(
                "PRAGMA user_version").fetchone()[0]

    def close(self):
        if self._connection is None:
            return
        if self._unit is not None:
            raise StatementError("a store is not closed while a unit is open")
        connection, self._connection = self._connection, None
        with driver.translated():
            connection.close()

    def inspect(self, sql: str, parameters=()) -> list[tuple]:
        """The rows of one statement that only reads, run in a read unit of
        its own: for tests and the evaluation set alone, and never on the
        port. A statement that would write, attach a database, change a
        setting of the connection or end the transaction is refused with
        WriteRefusedError before it runs."""
        with self.read() as unit:
            return unit._inspect(sql, parameters)

    @contextmanager
    def _unit_of(self, reading):
        if self._connection is None:
            raise ClosedError("the store is closed")
        if self._unit is not None:
            raise StatementError("units do not nest: a unit is already open")
        connection = self._connection
        unit = SqliteUnit(connection, reading)
        self._unit = unit
        try:
            with driver.translated():
                if reading:
                    connection.execute("PRAGMA query_only = ON")
                    connection.execute("BEGIN DEFERRED")
                else:
                    connection.execute("BEGIN IMMEDIATE")
            try:
                yield unit
            except BaseException:
                _end(connection, quietly=True)
                raise
            if unit._broken is not None:
                _end(connection, quietly=True)
                raise StatementError(
                    "a unit ended with no error after one of its operations "
                    "raised, and was rolled back")
            if not connection.in_transaction:
                raise _ended_by_the_database()
            if reading:
                _end(connection)
            else:
                try:
                    with driver.translated():
                        connection.execute("COMMIT")
                except BaseException:
                    _end(connection, quietly=True)
                    raise
        finally:
            unit._ended = True
            self._unit = None
            if reading:
                with driver.translated():
                    connection.execute("PRAGMA query_only = OFF")


class SqliteUnit(Record, Queue, Unit):
    """One transaction on the store's connection. Every operation of the
    port is guarded: it refuses a write in a unit that reads, translates
    the driver's errors into Mind Palace's own, and marks the unit good
    only for rolling back when it raises."""

    def __init__(self, connection, reading):
        self._connection = connection
        self._reading = reading
        # The savepoints open, and the number that were open when an
        # operation raised, or None.
        self._depth = 0
        self._broken = None
        self._ended = False

    @contextmanager
    def savepoint(self):
        self._usable()
        level = self._depth + 1
        name = f"unit_{level}"
        with driver.translated(self._reading):
            self._connection.execute(f"SAVEPOINT {name}")
        self._depth = level
        try:
            yield
        except BaseException as error:
            self._depth = level - 1
            if not self._connection.in_transaction:
                raise _ended_by_the_database() from error
            try:
                with driver.translated(self._reading):
                    self._connection.execute(f"ROLLBACK TO {name}")
                    self._connection.execute(f"RELEASE {name}")
            except BaseException:
                self._fail()
                raise
            if self._broken is not None and self._broken >= level:
                self._broken = None
            raise
        self._depth = level - 1
        if self._broken is not None:
            raise StatementError(
                "a savepoint ended with no error after an operation inside "
                "it raised")
        if not self._connection.in_transaction:
            raise _ended_by_the_database()
        with driver.translated(self._reading):
            self._connection.execute(f"RELEASE {name}")

    # The statements the operations run.

    def _rows(self, sql, parameters=()):
        return self._connection.execute(sql, parameters).fetchall()

    def _row(self, sql, parameters=()):
        rows = self._rows(sql, parameters)
        return rows[0] if rows else None

    def _inserted(self, sql, parameters=()):
        """The id an INSERT … RETURNING id gives."""
        return self._rows(sql, parameters)[0][0]

    def _changed(self, sql, parameters=()):
        """How many rows an UPDATE changed."""
        return self._connection.execute(sql, parameters).rowcount

    def _usable(self):
        if self._ended:
            raise StatementError("the unit has ended")
        if self._broken is not None:
            raise StatementError(
                "an operation of this unit raised, and the unit is good only "
                "for rolling back")

    def _fail(self):
        if self._broken is None:
            self._broken = self._depth

    def _inspect(self, sql, parameters):
        self._usable()
        self._connection.set_authorizer(_only_reading)
        try:
            with driver.translated(reading=True):
                return self._connection.execute(sql, parameters).fetchall()
        except BaseException:
            self._fail()
            raise
        finally:
            self._connection.set_authorizer(None)


def _guarded(name, operation):
    """An operation of the port as a unit runs it."""
    writes = name in WRITES

    @functools.wraps(operation)
    def run(self, *args, **kwargs):
        self._usable()
        try:
            if writes and self._reading:
                raise WriteRefusedError(schema.reason("unit_reads_only"))
            return operation(self, *args, **kwargs)
        except driver.Error as error:
            self._fail()
            raise driver.translate(error, self._reading) from error
        except (MindPalaceError, StatementError):
            self._fail()
            raise
        except Exception as error:
            # A value the statement cannot take: its message may quote the
            # value, so only its type is given.
            self._fail()
            raise StatementError(
                f"{name} could not run: {type(error).__name__}") from error
        except BaseException:
            self._fail()
            raise

    return run


for _name in sorted(Unit.__abstractmethods__ - {"savepoint"}):
    setattr(SqliteUnit, _name, _guarded(_name, getattr(SqliteUnit, _name)))
del _name


def _only_reading(action, first, second, database, source):
    """The authorizer of an inspection: a statement may read and call
    functions, and run a pragma that only reads, and nothing else."""
    if action in driver.READING_ACTIONS:
        return driver.ALLOW
    if action == driver.PRAGMA and (first or "").lower() in (
            _SETTINGS_READ if second is None else _READING_PRAGMAS):
        return driver.ALLOW
    return driver.DENY


def _end(connection, quietly=False):
    """Rolls back the unit's transaction, unless the database has already
    ended it. Quietly, when another error is on its way out, a failure to
    roll back gives way to that error."""
    if not connection.in_transaction:
        return
    try:
        with driver.translated():
            connection.execute("ROLLBACK")
    except MindPalaceError:
        if not quietly:
            raise


def _ended_by_the_database():
    return StorageError(
        "the database ended the transaction by itself after a failure")


def _keep_copy(path, key, version):
    """Keeps one copy of the file as it stands at version, before it is
    upgraded, beside it, for its owner alone: made under a name of its own
    and moved into place once it is whole, so that the copy found is always
    a whole one. A copy already there, from an upgrade that was stopped
    before it was done, is kept as it is and never written again. A copy
    that cannot be made refuses the file, which is left as it is."""
    kept = path.parent / copy_name(version)
    if kept.exists():
        return
    making = path.parent / f"{kept.name}.partial"
    try:
        for leftover in (making, Path(f"{making}-journal")):
            leftover.unlink(missing_ok=True)
        os.close(os.open(making, os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                         0o600))
        driver.copy(path, making, key)
        os.rename(making, kept)
    except Exception as error:
        try:
            making.unlink(missing_ok=True)
        except OSError:
            pass
        why = error.strerror if isinstance(error, OSError) and \
            error.strerror else str(error) or type(error).__name__
        raise SchemaVersionError(
            f"this database is at schema version {version}, and was not "
            f"upgraded to version {schema.VERSION}, since its copy could "
            f"not be kept beside it: {why}") from None


def _prepare(directory, path):
    """Makes the directory, for its owner alone, when it is absent, and an
    empty database file with the same restriction, which SQLite gives its
    log's two files too."""
    try:
        os.mkdir(directory, 0o700)
    except FileExistsError:
        pass
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                             0o600)
    except FileExistsError:
        return
    os.close(descriptor)


def _configure(connection):
    # Readers never wait for the writer, and a commit appends its pages to
    # the log rather than writing them twice.
    mode = connection.execute("PRAGMA journal_mode = WAL").fetchall()
    if mode != [("wal",)]:
        raise StorageError("the database could not keep a write-ahead log")
    # A commit is on disk when it returns: synced at every commit, with
    # F_FULLFSYNC on macOS, where a plain fsync can leave the data in the
    # drive's cache. Other systems ignore fullfsync.
    connection.execute("PRAGMA synchronous = FULL")
    connection.execute("PRAGMA fullfsync = ON")
    connection.execute("PRAGMA checkpoint_fullfsync = ON")
    connection.execute("PRAGMA foreign_keys = ON")
    # REPLACE deletes the row it conflicts with, and SQLite fires the
    # triggers of that deletion only with recursive triggers on: with them,
    # the rules of the record refuse it, and the full-text indexes see it.
    # No trigger of the schema fires itself.
    connection.execute("PRAGMA recursive_triggers = ON")
    # Sorting and temporary tables stay in memory, never in a plain file.
    connection.execute("PRAGMA temp_store = MEMORY")
    connection.execute(
        f"PRAGMA busy_timeout = {int(driver.BUSY_TIMEOUT * 1000)}")
