"""The store port's adapter: one SQLite file, encrypted with SQLCipher.

  driver   the database driver, which it alone imports
  schema   the tables, the file's mark and its version

A new file is made whole beside its place and then moved there, so that
hudson.db is a whole store or is not there at all. begin leaves the mark that
one is to be made, an empty file of that other name, begun says whether one
still is, and give_up takes the mark away. A store is made where one was begun
and nowhere else, so that one whose file is lost is told as that. Who begins
it, and gives it up, is the caller's to say.

One connection serves every thread, one at a time. The first use opens it,
with the key read then, and whatever a block raises closes it, which takes
back what the block wrote: the next use opens the file again, and so finds a
key or a file that was put right. To open it waits for no other process: a
file that one holds is told as held to each call that comes, and not only to
the first, with the others waiting for that one.

As the file is opened it is written too, by a write that is taken back before
it comes to the file, so that a store which can only be read, as on a full
disk, is known for that before a write is lost to it. It is read all the same,
and opened anew at each use until it can be written.

copied, cleared, proved, last_numbers, raised and put_in_place are what a
backup and a restore are made of."""

import errno
import hashlib
import json
import os
import threading
import time
from collections.abc import Callable, Iterator, Mapping
from contextlib import closing, contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from hudson.outbound.sqlite import schema
from hudson.outbound.sqlite.driver import (
    Connection,
    connect,
    translated,
    wait,
)
from hudson.ports.store import (
    FAILED,
    KEY_OR_FILE,
    OPENING,
    Answer,
    Record,
    StoreUnavailable,
)

# How long an opening may last, in seconds, before the calls that wait for it
# are told of it.
_PATIENCE = 1.0


class SqliteStore:
    """The store in the file at path. key gives its key each time the file is
    opened, or raises StoreUnavailable, or the system's own error. The file
    is made where it was begun, by the time that key has given it. clock
    gives the time now, and nothing else is asked for it."""

    def __init__(self, path: Path, key: Callable[[], str],
                 clock: Callable[[], datetime]) -> None:
        self._path = Path(path)
        self._key = key
        self._clock = clock
        self._guard = threading.Lock()
        self._connection: Connection | None = None
        # Why the open file cannot be written, where it can only be read.
        self._unwritable: str | None = None
        # When the opening under way began, by the monotonic clock.
        self._opening: float | None = None
        self._unusable: str | None = OPENING
        self._closed = False

    def open(self) -> None:
        """Open the file now, where it is not open. Raises
        StoreUnavailable, with the file left as it was."""
        with self._turn(), translated(self._path):
            self._opened()

    def unusable(self) -> str | None:
        """What the last use of the store came to: why it could not be used,
        by one of the port's reasons, or why it can be read alone and not
        written, or None where it can be both, whatever became of what it was
        used for. It is OPENING until the first. Given at once, though the
        store is being opened or used."""
        return self._unusable

    def close(self) -> None:
        """Close the file for good, once the write under way has ended."""
        with self._guard:
            self._closed = True
            self._let_go()

    def part(self, tool: str) -> "_Part":
        return _Part(self, tool, self._clock)

    @contextmanager
    def transaction(self, begin: str) -> Iterator[Connection]:
        """One transaction of the file, for a part of it."""
        with self._turn():
            try:
                with translated(self._path):
                    connection = self._opened()
                    before = connection.total_changes
                    connection.execute(begin)
                    yield connection
                    connection.execute("COMMIT")
                    if connection.total_changes > before:
                        self._unwritable = None
            except BaseException:
                self._let_go()
                raise

    @contextmanager
    def _turn(self) -> Iterator[None]:
        """Wait for the connection, however long the calls before this one
        take, but not for an opening that takes long."""
        while not self._guard.acquire(timeout=_PATIENCE):
            # The time first, so that an opening which ends between the two is
            # not taken for one that lasts.
            now, began = time.monotonic(), self._opening
            if began is not None and now - began >= _PATIENCE:
                raise StoreUnavailable(OPENING)
        came_to = None
        try:
            yield
        except StoreUnavailable as error:
            came_to = error.reason
            raise
        finally:
            self._unusable = came_to or self._unwritable
            self._guard.release()

    def _opened(self) -> Connection:
        if self._closed:
            raise StoreUnavailable(FAILED)
        if self._unwritable is not None:
            self._let_go()
        if self._connection is None:
            self._opening = time.monotonic()
            try:
                self._connection = self._anew()
            finally:
                self._opening = None
        return self._connection

    def _anew(self) -> Connection:
        key = self._key()
        if begun(self._path):
            _make(self._path, key)
        connection = connect(self._path, key, waiting=False)
        try:
            schema.look(connection)
            self._unwritable = self._not_written(connection)
            wait(connection)
        except BaseException:
            connection.close()
            raise
        return connection

    def _not_written(self, connection: Connection) -> str | None:
        """Why a file that is being opened cannot be written, or None. What
        is to be cleared there is, or at the next opening that finds it can
        be."""
        try:
            with translated(self._path):
                _clear(connection, self._clock())
                schema.write_nothing(connection)
        except StoreUnavailable as error:
            return error.reason
        return None

    def _let_go(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None


class _Part:
    """The records of one tool."""

    def __init__(self, store: SqliteStore, tool: str,
                 clock: Callable[[], datetime]) -> None:
        self._store = store
        self._tool = tool
        self._clock = clock

    @contextmanager
    def reading(self) -> Iterator["_Records"]:
        with self._store.transaction("BEGIN") as connection:
            yield _Records(connection, self._tool, self._clock)

    @contextmanager
    def writing(self) -> Iterator["_Records"]:
        with self._store.transaction("BEGIN IMMEDIATE") as connection:
            _clear(connection, self._clock())
            yield _Records(connection, self._tool, self._clock)


class _Records:
    """One tool's records, in the transaction of a connection."""

    def __init__(self, connection: Connection, tool: str,
                 clock: Callable[[], datetime]) -> None:
        self._connection = connection
        self._tool = tool
        self._clock = clock

    def record(self, number: int) -> Record | None:
        return self._one("SELECT number, revision, held, made, changed "
                         "FROM records WHERE tool = ? AND number = ?",
                         self._tool, number)

    def records(self) -> Iterator[Record]:
        for row in self._connection.execute(
                "SELECT number, revision, held, made, changed FROM records "
                "WHERE tool = ? ORDER BY number", (self._tool,)):
            yield _record(row)

    def add(self, held: Mapping[str, Any]) -> Record:
        last = self._connection.execute(
            "SELECT last FROM numbers WHERE tool = ?", (self._tool,)
        ).fetchone()
        return self.put(last[0] + 1 if last else 1, held)

    def remove(self, number: int) -> None:
        self._connection.execute(
            "DELETE FROM records WHERE tool = ? AND number = ?",
            (self._tool, number))

    def put(self, number: int, held: Mapping[str, Any]) -> Record:
        _raise(self._connection, {self._tool: number})
        now = _told(self._clock())
        return self._one(
            "INSERT INTO records (tool, number, revision, held, made, "
            "changed) VALUES (?, ?, 1, ?, ?, ?) "
            "ON CONFLICT (tool, number) DO UPDATE SET "
            "revision = revision + 1, held = excluded.held, "
            "changed = excluded.changed "
            "RETURNING number, revision, held, made, changed",
            self._tool, number, _written(held), now, now)

    def answered(self, call: str, operation: str, asked: Mapping[str, Any]
                 ) -> Answer | None:
        found = self._connection.execute(
            "SELECT asked, came_to FROM answers "
            "WHERE tool = ? AND call = ?", (self._tool, call)).fetchall()
        if not found:
            return None
        [(before, came_to)] = found
        with _as_written():
            return Answer(before == _hash(operation, asked),
                          json.loads(came_to))

    def answer(self, call: str, operation: str, asked: Mapping[str, Any],
               came_to: Mapping[str, int], counts_for: timedelta) -> None:
        if any(type(number) is not int for number in came_to.values()):
            raise TypeError("what a write came to is kept in whole numbers")
        self._connection.execute(
            "REPLACE INTO answers (tool, call, asked, came_to, until) "
            "VALUES (?, ?, ?, ?, ?)",
            (self._tool, call, _hash(operation, asked), _written(came_to),
             _told(self._clock() + counts_for)))

    def _one(self, statement: str, *given: Any) -> Record | None:
        found = self._connection.execute(statement, given).fetchall()
        return _record(found[0]) if found else None


def copied(path: Path, key: str, to: Path) -> None:
    """Copy the file at path into a new file at to, as it is at one moment,
    whole and encrypted under the same key, whether a service has it open or
    not. The answers alone are left out, which nothing would clear there once
    they count no longer. Raises StoreUnavailable, and FileExistsError where
    something is at to already, which is left as it is."""
    descriptor = _claimed(to)
    try:
        try:
            with translated(path), closing(connect(path, key)) as connection:
                schema.look(connection)
                # SQLite writes the copy anew, with the file's version and
                # its mark. The bytes alone are never copied: to open the
                # file by any other means lets go of the locks that this
                # process holds on it.
                connection.execute("VACUUM INTO ?", (str(to),))
            cleared(to, key)
            with translated(to):
                os.fsync(descriptor)
        finally:
            os.close(descriptor)
            # A disk with no room leaves it beside what was written.
            _journal(to).unlink(missing_ok=True)
    except BaseException:
        to.unlink(missing_ok=True)
        raise


def cleared(path: Path, key: str) -> None:
    """Clear every answer from the store at path, however long it would still
    count, where nothing would clear it once that time is over. A write that
    was cut off there is taken back first, as at any opening, and a store that
    has no answer is left as it lies. Raises StoreUnavailable."""
    with translated(path), closing(connect(path, key)) as connection:
        schema.look(connection)
        _clear(connection, datetime.max.replace(tzinfo=UTC))


def proved(path: Path, key: str) -> None:
    """See that the file at path is a whole store, of a version that is not
    newer than this release's, and that key opens it. Only reads it, as it
    lies. Raises StoreUnavailable."""
    with translated(path), closing(connect(path, key, reading=True)
                                   ) as connection:
        schema.look(connection)
        if connection.execute("PRAGMA cipher_integrity_check").fetchall() or \
                connection.execute("PRAGMA integrity_check(1)"
                                   ).fetchall() != [("ok",)]:
            raise StoreUnavailable(KEY_OR_FILE)


def last_numbers(path: Path, key: str) -> Mapping[str, int]:
    """The last number that each tool gave in the store at path, by the
    tool. Raises StoreUnavailable."""
    with translated(path), closing(connect(path, key)) as connection:
        schema.look(connection)
        return dict(connection.execute(
            "SELECT tool, last FROM numbers").fetchall())


def raised(path: Path, key: str, numbers: Mapping[str, int]) -> None:
    """Have each tool of the store at path go on from no lower a number than
    the one it has here. Raises StoreUnavailable, with none of them raised."""
    with translated(path), closing(connect(path, key)) as connection:
        schema.look(connection)
        connection.execute("BEGIN IMMEDIATE")
        _raise(connection, numbers)
        connection.execute("COMMIT")


def begin(path: Path) -> None:
    """Leave the mark that a store is to be made at path, where nothing is.
    Raises OSError, with no mark left."""
    try:
        os.close(os.open(_unmade(path), os.O_WRONLY | os.O_CREAT, 0o600))
        _flush_folder(path.parent)
    except OSError:
        give_up(path)
        raise


def begun(path: Path) -> bool:
    """Whether a store was begun at path and is not made yet."""
    return os.path.lexists(_unmade(path)) and not os.path.lexists(path)


def give_up(path: Path) -> None:
    """Take away the mark that a store was begun at path, where there is one.
    Raises OSError."""
    _unmade(path).unlink(missing_ok=True)


def put_in_place(new: Path, path: Path, aside: Path) -> bool:
    """Give the store's place, path, to the file at new, which no process may
    have open, and return whether anything was set aside for it.

    What is there goes to aside, and a journal beside it goes with it, so
    that the two still belong together and no journal is left that SQLite
    would play into the new file. The file goes first, since one that stayed
    in its place without its journal would be opened half written. Raises
    OSError, and FileExistsError where something is at aside already."""
    pairs = (path, aside), (_journal(path), _journal(aside))
    for _, to in pairs:
        if os.path.lexists(to):
            raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST),
                                  str(to))
    # Before anything is moved, so that a store which this is cut off from
    # putting in its place is missing, and not one that is to be made.
    give_up(path)
    moved = False
    for old, to in pairs:
        if os.path.lexists(old):
            os.rename(old, to)
            moved = True
    os.rename(new, path)
    _flush_folder(path.parent)
    return moved


def _make(path: Path, key: str) -> None:
    """Make an empty store at path, where nothing is, from the mark that it
    was begun or from what a start that was cut off made of it."""
    new = _unmade(path)
    _journal(new).unlink(missing_ok=True)
    os.close(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600))
    with closing(connect(new, key)) as connection:
        schema.make(connection)
    os.rename(new, path)
    _flush_folder(path.parent)


def _unmade(path: Path) -> Path:
    """Where the store of path lies until it is whole."""
    return path.with_name(f".{path.name}.new")


def _claimed(path: Path) -> int:
    """Make an empty file at path, for its owner alone, where nothing is, and
    give its descriptor."""
    return os.open(path, os.O_RDWR | os.O_CREAT | os.O_EXCL, 0o600)


def _journal(path: Path) -> Path:
    return path.with_name(f"{path.name}-journal")


def _flush_folder(folder: Path) -> None:
    """Flush a folder's entries, as just changed, to disk."""
    descriptor = os.open(folder, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _clear(connection: Connection, now: datetime) -> None:
    """Clear the answers, of every tool, that count no longer."""
    connection.execute("DELETE FROM answers WHERE until <= ?", (_told(now),))


def _raise(connection: Connection, numbers: Mapping[str, int]) -> None:
    """Take each tool's number for one that it gave, so that the next is
    higher."""
    connection.executemany(
        "INSERT INTO numbers (tool, last) VALUES (?, ?) "
        "ON CONFLICT (tool) DO UPDATE SET last = excluded.last "
        "WHERE excluded.last > last",
        list(numbers.items()))


def _record(row: tuple[Any, ...]) -> Record:
    number, revision, held, made, changed = row
    with _as_written():
        return Record(number, revision, json.loads(held),
                      datetime.fromisoformat(made),
                      datetime.fromisoformat(changed))


def _hash(operation: str, asked: Mapping[str, Any]) -> bytes:
    """What tells whether two calls ask for the same, whatever the order of
    their arguments."""
    return hashlib.sha256(json.dumps([operation, asked], sort_keys=True
                                     ).encode("ascii")).digest()


def _told(at: datetime) -> str:
    """A time as the file has it."""
    return at.astimezone(UTC).isoformat(timespec="milliseconds"
                                        ).replace("+00:00", "Z")


def _written(held: Mapping[str, Any]) -> str:
    return json.dumps(held, ensure_ascii=False, allow_nan=False)


@contextmanager
def _as_written() -> Iterator[None]:
    """Read back what this adapter wrote. SQLCipher gives a damaged page as
    zeros, and says so at the next statement alone, so that what cannot be
    read back is such a page's."""
    try:
        yield
    except ValueError as error:
        raise StoreUnavailable(KEY_OR_FILE) from error
