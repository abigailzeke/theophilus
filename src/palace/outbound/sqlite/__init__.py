"""The db port's adapter: one SQLite file, encrypted with SQLCipher.

SqliteDatabase is made unopened, and answers every unit with
StorageUnavailable until open has done its work, so that the service can
answer before its memory does. It is opened once. One connection serves it,
and one unit at a time uses it."""

import json
import os
import threading
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager, suppress
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from palace.outbound.sqlite import driver, schema
from palace.outbound.sqlite.search import Places, expression
from palace.ports.db import (
    Attachment,
    Database,
    Found,
    Message,
    NewMessage,
    StorageUnavailable,
    Unit,
)

_OPENING = "it is still being opened"
_CLOSED = "the service is stopping"

_COLUMNS = ("messages.id, messages.key, messages.time, messages.utc_offset, "
            "messages.sender, messages.name, messages.text, "
            "messages.attachments")

# The day a message belongs to: the date its own clock showed, taken back by
# the hour a day starts.
_DAY = ("date(messages.time, printf('%+d minutes', "
        "messages.utc_offset - 60 * :day_start_hour))")


class SqliteDatabase(Database):
    """The database in the file at path. key gives its key, and is asked
    once, as it opens."""

    def __init__(self, path: Path, key: Callable[[], str]) -> None:
        self._path = Path(path)
        self._key = key
        self._guard = threading.Lock()
        self._connection: driver.Connection | None = None
        self._why = _OPENING
        self._places = Places()

    def open(self) -> None:
        """Open the file, made and built when it is absent. Raises
        StorageUnavailable when it cannot, which every unit then does too,
        with the file left as it was."""
        try:
            self._connection = self._opened()
        except StorageUnavailable as error:
            self._why = str(error)
            raise

    def close(self) -> None:
        """Close the file, once the unit under way has ended."""
        with self._guard:
            connection, self._connection = self._connection, None
            self._why = _CLOSED
            if connection is not None:
                with suppress(driver.Error):
                    connection.close()
        self._places.close()

    @contextmanager
    def writing(self) -> Iterator[Unit]:
        with self._unit("BEGIN IMMEDIATE") as unit:
            yield unit

    @contextmanager
    def reading(self) -> Iterator[Unit]:
        with self._unit("BEGIN DEFERRED") as unit:
            yield unit

    @contextmanager
    def _unit(self, begin: str) -> Iterator[Unit]:
        if self._connection is None:
            raise StorageUnavailable(self._why)
        with self._guard, driver.translated():
            connection = self._connection
            if connection is None:
                raise StorageUnavailable(self._why)
            connection.execute(begin)
            try:
                yield SqliteUnit(connection, self._places)
                connection.execute("COMMIT")
            except BaseException:
                with suppress(driver.Error):
                    if connection.in_transaction:
                        connection.execute("ROLLBACK")
                raise

    def _opened(self) -> driver.Connection:
        """The connection to the file, once it is known to be this
        release's. It is first read on a connection that cannot write, so
        that a file which is refused stays as it was."""
        key = self._key()
        with driver.translated():
            _made(self._path)
            reading = driver.connect(self._path, key, reading=True)
            try:
                empty = schema.is_empty(reading)
            finally:
                reading.close()
            connection = driver.connect(self._path, key)
            try:
                _configure(connection)
                if empty:
                    schema.build(connection)
            except BaseException:
                connection.close()
                raise
        return connection


class SqliteUnit(Unit):
    """One transaction on the connection."""

    def __init__(self, connection: driver.Connection,
                 places: Places) -> None:
        self._execute = connection.execute
        self._places = places

    def add_message(self, message: NewMessage) -> int:
        offset = message.time.utcoffset() or timedelta()
        return self._execute(
            "INSERT INTO messages (key, time, utc_offset, sender, name, "
            "text, attachments) VALUES (?, ?, ?, ?, ?, ?, ?) RETURNING id",
            (message.key,
             message.time.astimezone(timezone.utc).isoformat(
                 timespec="milliseconds").replace("+00:00", "Z"),
             offset // timedelta(minutes=1), message.sender, message.name,
             message.text, json.dumps(
                 [{"name": each.name, "media_type": each.media_type}
                  for each in message.attachments],
                 ensure_ascii=False, separators=(",", ":")))).fetchall()[0][0]

    def message_of_key(self, key: str) -> Message | None:
        return self._message("messages.key = ?", key)

    def message(self, number: int) -> Message | None:
        return self._message("messages.id = ?", number)

    def newest_message(self) -> int:
        return self._execute(
            "SELECT coalesce(max(id), 0) FROM messages").fetchone()[0]

    def search_messages(self, words: Sequence[str], *, newest: int,
                        skip: int, most: int, day_start_hour: int,
                        first: date | None = None,
                        last: date | None = None) -> list[Found]:
        # The rows are ranked by their numbers alone, and only those given
        # are read whole.
        rows = self._execute(
            f"""SELECT {_COLUMNS}, {_DAY} FROM (
                SELECT messages.id AS found, bm25(messages_text) AS score
                FROM messages_text
                JOIN messages ON messages.id = messages_text.rowid
                WHERE messages_text MATCH :words AND messages.id <= :newest
                    AND (:first IS NULL OR {_DAY} >= :first)
                    AND (:last IS NULL OR {_DAY} <= :last)
                ORDER BY score, found DESC LIMIT :most OFFSET :skip)
            JOIN messages ON messages.id = found
            ORDER BY score, found DESC""",
            {"words": expression(words), "newest": newest, "skip": skip,
             "most": most, "day_start_hour": day_start_hour,
             "first": first and first.isoformat(),
             "last": last and last.isoformat()}).fetchall()
        return [Found(_read(row[:-1]), date.fromisoformat(row[-1]))
                for row in rows]

    def places(self, text: str, words: Sequence[str],
               most: int) -> list[tuple[int, int]]:
        return self._places.places(text, words, most)

    def _message(self, where: str, value: str | int) -> Message | None:
        row = self._execute(f"SELECT {_COLUMNS} FROM messages WHERE {where}",
                            (value,)).fetchone()
        return None if row is None else _read(row)


def _read(row: tuple) -> Message:
    """A message from its row."""
    number, key, time, offset, sender, name, text, attachments = row
    return Message(
        key, datetime.fromisoformat(time).astimezone(
            timezone(timedelta(minutes=offset))),
        sender, name, text,
        tuple(Attachment(each["name"], each["media_type"])
              for each in json.loads(attachments)), number)


def _made(path: Path) -> None:
    """Make an empty file for its owner alone, when it is absent. SQLite
    gives the two files of its log the same permissions."""
    try:
        os.close(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
    except FileExistsError:
        pass
    except OSError as error:
        raise StorageUnavailable(
            f"its file cannot be made ({error.strerror})") from error


def _configure(connection: driver.Connection) -> None:
    # A commit is on disk when it returns: appended to the log, and synced
    # with F_FULLFSYNC on a Mac, where a plain sync can leave it in the
    # drive's own cache.
    if connection.execute(
            "PRAGMA journal_mode = WAL").fetchall() != [("wal",)]:
        raise StorageUnavailable("its file cannot keep a write-ahead log")
    connection.execute("PRAGMA synchronous = FULL")
    connection.execute("PRAGMA fullfsync = ON")
    connection.execute("PRAGMA checkpoint_fullfsync = ON")
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA recursive_triggers = ON")
    # Nothing is sorted in a plain file on disk.
    connection.execute("PRAGMA temp_store = MEMORY")
