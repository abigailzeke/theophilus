"""The Conversation port's adapter: the host's record of the conversation in
one SQLite file, FILE_NAME, encrypted with SQLCipher under the
Conversation key. No other module of the package holds SQL for it or
imports its driver.

Opening. The file is opened at first use, with the key read through the
Secret store port, and is made when there is none, for its owner alone.
The key and the file's version are proved on a connection that only reads,
so a file that is refused is left as it was. What cannot be opened is
tried again at the next use.

The file:

  sessions     one row a session, with its update once it has one
  messages     one row a message, in the order of its instant and its place
  attachments  one row a file, with its message and its order there, or
               neither while it waits
  filled       one row, once the record is filled, with how many messages
               it was filled with

A time is kept as UTC to the millisecond, which sorts as text, with its
own offset in minutes beside it. Every table is strict and every reference
a foreign key. The schema refuses to change or delete a message, and an
attachment a message carries. Each write is one transaction, in write-ahead
mode, on disk when it returns.

One connection serves every thread, one at a time."""

import json
import os
import threading
from collections.abc import Iterable, Iterator, Mapping
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal

from sqlcipher3 import dbapi2 as sqlcipher

from theophilus.ports.conversation import (
    ConversationUnavailable,
    RecordedMessage,
    SessionUpdate,
)
from theophilus.ports.memory import Attachment, Message
from theophilus.ports.secret_store import (
    ConversationKeyUnavailable,
    SecretStore,
)

# The record's file, in the directory the deployment gives.
FILE_NAME = "conversation.db"

# The version of the file's schema, and the mark that the file is this
# record's: "TcoR" in ASCII.
VERSION = 1
APPLICATION_ID = 0x54636F52

# How long a statement waits for another process's lock, in seconds.
BUSY_TIMEOUT = 5.0

# The most messages one read returns.
READ_LIMIT = 1000

# SQLite's result code for a file the key does not open, or that is no
# database.
_NOT_A_DATABASE = 26

_CLOSED = object()

_ATTACHMENT = ("id, direction, path, name, media_type, bytes, time, "
               "utc_offset, turn, width, height")

SCHEMA = (
    """CREATE TABLE sessions (
        session TEXT NOT NULL PRIMARY KEY,
        state TEXT CHECK (state IN ('pending', 'done', 'failed')),
        begun TEXT,
        begun_offset INTEGER,
        requested_by TEXT CHECK (requested_by IN ('user', 'schedule')),
        CHECK (state IS NOT NULL OR
               (begun IS NULL AND requested_by IS NULL)),
        CHECK ((begun IS NULL) = (begun_offset IS NULL))
    ) STRICT""",
    "CREATE INDEX sessions_unfinished ON sessions (session) "
    "WHERE state IS NOT 'done'",
    """CREATE TABLE messages (
        id TEXT NOT NULL PRIMARY KEY CHECK (length(id) BETWEEN 1 AND 200),
        session TEXT NOT NULL REFERENCES sessions (session),
        time TEXT NOT NULL,
        utc_offset INTEGER NOT NULL,
        place INTEGER NOT NULL CHECK (place >= 1),
        sender TEXT NOT NULL CHECK (sender IN ('user', 'agent')),
        name TEXT NOT NULL CHECK (name <> ''),
        text TEXT NOT NULL,
        job TEXT,
        conversation_id TEXT UNIQUE
            CHECK (conversation_id IS NULL OR conversation_id = id),
        UNIQUE (time, place)
    ) STRICT""",
    """CREATE TABLE attachments (
        id TEXT NOT NULL PRIMARY KEY,
        direction TEXT NOT NULL CHECK (direction IN ('sent', 'presented')),
        turn TEXT,
        message TEXT REFERENCES messages (id),
        position INTEGER CHECK (position >= 1),
        path TEXT NOT NULL,
        name TEXT NOT NULL,
        media_type TEXT NOT NULL,
        bytes INTEGER NOT NULL,
        width INTEGER,
        height INTEGER,
        time TEXT NOT NULL,
        utc_offset INTEGER NOT NULL,
        CHECK ((message IS NULL) = (position IS NULL)),
        UNIQUE (message, position)
    ) STRICT""",
    "CREATE INDEX attachments_waiting ON attachments (time) "
    "WHERE message IS NULL",
    """CREATE TABLE filled (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        messages INTEGER NOT NULL
    ) STRICT""",
    """CREATE TRIGGER messages_not_changed BEFORE UPDATE ON messages
    BEGIN SELECT RAISE(ABORT, 'a message is never changed'); END""",
    """CREATE TRIGGER messages_not_deleted BEFORE DELETE ON messages
    BEGIN SELECT RAISE(ABORT, 'a message is never deleted'); END""",
    """CREATE TRIGGER attachments_not_changed BEFORE UPDATE ON attachments
    WHEN OLD.message IS NOT NULL
    BEGIN SELECT RAISE(ABORT, 'a message keeps its attachments'); END""",
    """CREATE TRIGGER attachments_not_deleted BEFORE DELETE ON attachments
    WHEN OLD.message IS NOT NULL
    BEGIN SELECT RAISE(ABORT, 'a message keeps its attachments'); END""",
)


class SqliteConversation:
    """The Conversation port, with the record in FILE_NAME in directory,
    which exists, opened at first use with the key from secret_store. Safe
    to call from several threads."""

    def __init__(self, directory: Path, secret_store: SecretStore) -> None:
        self.path = Path(directory) / FILE_NAME
        self._secret_store = secret_store
        self._lock = threading.RLock()
        self._connection: Any = None

    # The writes.

    def filled(self) -> bool:
        with self._reading() as db:
            return db.execute("SELECT 1 FROM filled").fetchone() is not None

    def fill(self, messages: Iterable[RecordedMessage],
             waiting: Iterable[Attachment],
             updates: Iterable[tuple[str, SessionUpdate]]) -> int:
        with self._writing() as db:
            if db.execute("SELECT 1 FROM filled").fetchone():
                raise ValueError("a record is filled once")
            count = 0
            for message in messages:
                _add_message(db, message)
                count += 1
            for attachment in waiting:
                _add_attachment(db, attachment)
            for session, update in updates:
                _save_update(db, session, update)
            db.execute("INSERT INTO filled (id, messages) VALUES (1, ?)",
                       (count,))
            return count

    def add_message(self, message: RecordedMessage) -> None:
        with self._writing() as db:
            _add_message(db, message)

    def holds(self, id: str) -> bool:
        with self._reading() as db:
            return db.execute("SELECT 1 FROM messages WHERE id = ?",
                              (id,)).fetchone() is not None

    def count_at(self, instant: datetime) -> int:
        with self._reading() as db:
            return db.execute("SELECT count(*) FROM messages WHERE time = ?",
                              (_kept(instant)[0],)).fetchone()[0]

    def waiting(self) -> tuple[Attachment, ...]:
        with self._reading() as db:
            return tuple(_attachment(row) for row in db.execute(
                f"SELECT {_ATTACHMENT} FROM attachments "
                f"WHERE message IS NULL ORDER BY time, rowid"))

    def add_waiting(self, attachment: Attachment) -> None:
        with self._writing() as db:
            _add_attachment(db, attachment)

    def forget_attachment(self, id: str) -> bool:
        with self._writing() as db:
            return db.execute("DELETE FROM attachments WHERE id = ? "
                              "AND message IS NULL", (id,)).rowcount > 0

    def unfinished(self) -> Mapping[str, SessionUpdate | None]:
        with self._reading() as db:
            return {session: None if state is None else
                    SessionUpdate(state, _time(begun, offset), by)
                    for session, state, begun, offset, by in db.execute(
                        "SELECT session, state, begun, begun_offset, "
                        "requested_by FROM sessions "
                        "WHERE state IS NOT 'done'")}

    def save_update(self, session: str, update: SessionUpdate) -> None:
        with self._writing() as db:
            _save_update(db, session, update)

    # The App's reads.

    def read_messages(self, limit: int = 100,
                      before: str | None = None) -> tuple[Message, ...]:
        if not 1 <= limit <= READ_LIMIT:
            raise ValueError(f"a limit is from 1 to {READ_LIMIT:,}")
        where, given = "", []
        with self._reading() as db:
            if before is not None:
                held = db.execute("SELECT time, place FROM messages WHERE "
                                  "conversation_id = ?", (before,)).fetchone()
                if held is None:
                    raise KeyError("no message holds that conversation ID")
                where, given = "WHERE (time, place) < (?, ?) ", [*held]
            rows = db.execute(
                f"SELECT id, session, time, utc_offset, sender, text, "
                f"conversation_id, job, name, place FROM messages {where}"
                f"ORDER BY time DESC, place DESC LIMIT ?",
                (*given, limit)).fetchall()
            carried: dict[str, list[Attachment]] = {}
            for message, *row in db.execute(
                    f"SELECT message, {_ATTACHMENT} FROM attachments WHERE "
                    f"message IN (SELECT value FROM json_each(?)) "
                    f"ORDER BY message, position",
                    (json.dumps([row[0] for row in rows]),)):
                carried.setdefault(message, []).append(_attachment(row))
        return tuple(RecordedMessage(
            session, _time(time, offset), sender, text, conversation_id, job,
            tuple(carried.get(id, ())), id=id, name=name, place=place)
            for (id, session, time, offset, sender, text, conversation_id,
                 job, name, place) in rows)

    def open_session(self) -> str | None:
        with self._reading() as db:
            newest = db.execute(
                "SELECT session, state FROM messages JOIN sessions "
                "USING (session) ORDER BY time DESC, place DESC "
                "LIMIT 1").fetchone()
        return newest[0] if newest and newest[1] is None else None

    def attachment(self, id: str) -> Attachment | None:
        with self._reading() as db:
            row = db.execute(f"SELECT {_ATTACHMENT} FROM attachments "
                             f"WHERE id = ?", (id,)).fetchone()
        return None if row is None else _attachment(row)

    def consolidation_state(
            self, session: str) -> Literal["pending", "done", "failed"] | None:
        return self._update(session)[0]

    def consolidation_begun(self, session: str) -> datetime | None:
        _, begun, offset, _ = self._update(session)
        return _time(begun, offset)

    def consolidation_requested_by(
            self, session: str) -> Literal["user", "schedule"] | None:
        return self._update(session)[3]

    def _update(self, session: str) -> tuple[Any, ...]:
        with self._reading() as db:
            return db.execute(
                "SELECT state, begun, begun_offset, requested_by "
                "FROM sessions WHERE session = ?",
                (session,)).fetchone() or (None,) * 4

    # The file.

    def close(self) -> None:
        with self._lock:
            connection, self._connection = self._connection, _CLOSED
            if connection is not None and connection is not _CLOSED:
                with _translated():
                    connection.close()

    @contextmanager
    def _reading(self) -> Iterator[Any]:
        """Give the open connection for one read of several statements."""
        with self._lock, _translated():
            db = self._opened()
            db.execute("BEGIN")
            try:
                yield db
            finally:
                if db.in_transaction:
                    db.execute("ROLLBACK")

    @contextmanager
    def _writing(self) -> Iterator[Any]:
        """Give the open connection for one write: all of it is kept, or,
        when anything is raised, none."""
        with self._lock, _translated():
            db = self._opened()
            db.execute("BEGIN IMMEDIATE")
            try:
                yield db
                db.execute("COMMIT")
            finally:
                if db.in_transaction:
                    db.execute("ROLLBACK")

    def _opened(self) -> Any:
        if self._connection is _CLOSED:
            raise ConversationUnavailable("the record is closed",
                                          reason="closed")
        if self._connection is None:
            try:
                key = self._secret_store.read_conversation_key().value
            except ConversationKeyUnavailable as error:
                raise ConversationUnavailable(
                    str(error), reason=error.reason) from error
            self._connection = _open(self.path, key)
        return self._connection


def _open(path: Path, key: str) -> Any:
    """Open the record at path with key, making it when there is none, and
    return its connection. A file refused is left as it was."""
    try:
        os.close(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
    except FileExistsError:
        pass
    except OSError as error:
        raise ConversationUnavailable(
            f"{path}: the record cannot be made "
            f"({error.strerror})") from error
    # With no log beside it the file holds everything, and is read as it
    # lies, so that nothing is made beside it.
    logged = Path(f"{path}-wal").exists()
    proof = _connect(f"{path.absolute().as_uri()}?mode=ro"
                     f"{'' if logged else '&immutable=1'}", key)
    try:
        empty = _checked(proof)
    finally:
        proof.close()
    db = _connect(path.absolute().as_uri(), key)
    try:
        db.execute("PRAGMA journal_mode = WAL")
        # A commit is on the disk itself when it returns, on macOS too.
        db.execute("PRAGMA synchronous = FULL")
        db.execute("PRAGMA fullfsync = ON")
        db.execute("PRAGMA checkpoint_fullfsync = ON")
        db.execute("PRAGMA foreign_keys = ON")
        # Nothing is sorted in a plain file.
        db.execute("PRAGMA temp_store = MEMORY")
        if empty:
            _build(db)
    except BaseException:
        db.close()
        raise
    return db


def _connect(uri: str, key: str) -> Any:
    """Open the database at uri with key, and prove the key by a read."""
    db = sqlcipher.connect(uri, uri=True, timeout=BUSY_TIMEOUT,
                           isolation_level=None, check_same_thread=False)
    try:
        # A raw key: SQLCipher takes its 32 bytes as they are. It is 64
        # hexadecimal digits, as the Secret store gives one, so it cannot
        # end the statement, which takes no parameter.
        db.execute(f"PRAGMA key = \"x'{key}'\"")
        db.execute("PRAGMA cipher_compatibility = 4")
        db.execute("SELECT count(*) FROM sqlite_master").fetchall()
    except BaseException:
        db.close()
        raise
    return db


def _checked(db: Any) -> bool:
    """Return whether the file is empty and is to be built. Raises
    ConversationUnavailable for a file of a newer version, or of another
    program."""
    if not db.execute("SELECT count(*) FROM sqlite_master").fetchone()[0]:
        return True
    of = db.execute("PRAGMA application_id").fetchone()[0]
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if of != APPLICATION_ID or version < 1:
        raise ConversationUnavailable("the file is not a conversation record")
    if version > VERSION:
        raise ConversationUnavailable(
            f"the record is of version {version}, and this version of "
            f"Theophilus reads version {VERSION}", reason="newer_version")
    return False


def _build(db: Any) -> None:
    """Make the tables, in one transaction with the file's marks."""
    db.execute("BEGIN IMMEDIATE")
    try:
        for statement in SCHEMA:
            db.execute(statement)
        db.execute(f"PRAGMA application_id = {APPLICATION_ID}")
        db.execute(f"PRAGMA user_version = {VERSION}")
        db.execute("COMMIT")
    finally:
        if db.in_transaction:
            db.execute("ROLLBACK")


@contextmanager
def _translated() -> Iterator[None]:
    """Raise ConversationUnavailable in place of the driver's own errors."""
    try:
        yield
    except sqlcipher.Error as error:
        code = getattr(error, "sqlite_errorcode", None)
        wrong = code is not None and code & 0xFF == _NOT_A_DATABASE
        raise ConversationUnavailable(
            "the Conversation key does not open the record, or its file is "
            "damaged" if wrong else
            f"the record's database failed: {error}",
            reason="wrong_key" if wrong else "failed") from error


def _add_message(db: Any, message: RecordedMessage) -> None:
    db.execute("INSERT INTO sessions (session) VALUES (?) "
               "ON CONFLICT DO NOTHING", (message.session,))
    db.execute(
        "INSERT INTO messages (id, session, time, utc_offset, place, sender, "
        "name, text, job, conversation_id) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (message.id, message.session, *_kept(message.time), message.place,
         message.sender, message.name, message.text, message.job,
         message.conversation_id))
    for position, attachment in enumerate(message.attachments, start=1):
        _add_attachment(db, attachment)
        db.execute("UPDATE attachments SET message = ?, position = ? "
                   "WHERE id = ?", (message.id, position, attachment.id))


def _add_attachment(db: Any, attachment: Attachment) -> None:
    """Add an attachment with no message, unless the record has it."""
    db.execute(
        f"INSERT INTO attachments ({_ATTACHMENT}) "
        f"VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT DO NOTHING",
        (attachment.id, attachment.direction, attachment.path,
         attachment.name, attachment.media_type, attachment.bytes,
         *_kept(attachment.time), attachment.turn, attachment.width,
         attachment.height))


def _save_update(db: Any, session: str, update: SessionUpdate) -> None:
    db.execute(
        "INSERT INTO sessions (session, state, begun, begun_offset, "
        "requested_by) VALUES (?, ?, ?, ?, ?) ON CONFLICT DO UPDATE SET "
        "state = excluded.state, begun = excluded.begun, "
        "begun_offset = excluded.begun_offset, "
        "requested_by = excluded.requested_by",
        (session, update.state,
         *((None, None) if update.begun is None else _kept(update.begun)),
         update.requested_by))


def _attachment(row: Any) -> Attachment:
    (id, direction, path, name, media_type, size, time, offset, turn, width,
     height) = row
    return Attachment(id, direction, path, name, media_type, size,
                      _time(time, offset), turn, width, height)


def _kept(time: datetime) -> tuple[str, int]:
    """Return a time as it is kept: UTC to the millisecond, and its own
    offset in minutes."""
    at = time.astimezone(timezone.utc)
    return (f"{at:%Y-%m-%dT%H:%M:%S}.{at.microsecond // 1000:03d}Z",
            time.utcoffset() // timedelta(minutes=1))


def _time(time: str | None, offset: int | None) -> datetime | None:
    """Return a time kept, at its own offset."""
    return None if time is None else datetime.fromisoformat(time).astimezone(
        timezone(timedelta(minutes=offset)))
