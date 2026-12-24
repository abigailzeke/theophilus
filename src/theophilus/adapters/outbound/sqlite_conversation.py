"""The Conversation port's adapter: the host's record of the conversation in
one SQLite file, FILE_NAME, encrypted with SQLCipher under the
Conversation key. No other module of the package holds SQL for it or
imports its driver.

Opening. The file is opened at first use, with the key read through the
Secret store port. Only the fill makes one, for its owner alone: until then
there is no record, and a file that holds nothing yet is none either. The
key, the file's version and that the file can be read whole are proved on a
connection that only reads, so a file that is refused is left as it was, and
none is read in part. After any failure, and once another file lies at its
path, or none, or another program has written over it, the next use opens it
again.

The file:

  sessions     one row a session, with its update once it has one
  messages     one row a message, in the order of its instant and its place
  attachments  one row a file, with its message and its order there, or
               neither while it waits
  filled       one row, once the record is filled, with how many messages
               it was filled with

A time is kept as UTC to the millisecond, which sorts as text, with its
own offset in minutes beside it. Every table is strict and every reference
a foreign key. The schema refuses to change a message but for its delivery,
to delete one, and to change or delete an attachment a message carries. It
is made by STEPS, each of which takes a file from one version to the next,
so that a later one adds to what is there. Each write is one transaction, on
disk when it returns. It is made over a rollback journal, which is gone as
the write ends, so that the file alone is the record, and a copy lacks
nothing. The journal that a stop in the middle of a write leaves takes back
that write, and is never read into another file put in the place of its own.

One connection serves every thread, one at a time."""

import errno
import json
import os
import shutil
import tempfile
import threading
from collections.abc import Iterable, Iterator, Mapping
from contextlib import AbstractContextManager, contextmanager, suppress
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

# The mark that the file is this record's: "TcoR" in ASCII.
APPLICATION_ID = 0x54636F52

# How long a statement waits for another process's lock, in seconds.
BUSY_TIMEOUT = 5.0

# The most messages one read returns, and the most characters of an ID.
READ_LIMIT = 1000
ID_LENGTH = 200

# Why the record cannot be used, by SQLite's result code; any other is
# "failed". A key that does not open the file reads as a file that is no
# database, as a damaged first page does, and a damaged page further on as
# a malformed one.
_REASONS = {3: "no_access", 5: "in_use", 6: "in_use", 8: "no_access",
            11: "key_or_file", 13: "disk_full", 14: "no_access",
            23: "no_access", 26: "key_or_file"}
_FULL = (errno.ENOSPC, errno.EDQUOT)

_CLOSED = object()

_ATTACHMENT = ("id, direction, path, name, media_type, bytes, time, "
               "utc_offset, turn, width, height")

_FIRST = (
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
        delivery TEXT NOT NULL
            CHECK (delivery IN ('undelivered', 'held', 'set_aside')),
        memory_id TEXT CHECK (memory_id <> ''),
        CHECK ((delivery = 'held') = (memory_id IS NOT NULL)),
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
    """CREATE TRIGGER messages_not_changed BEFORE UPDATE OF id, session, time,
        utc_offset, place, sender, name, text, job, conversation_id
    ON messages
    BEGIN SELECT RAISE(ABORT, 'only the delivery of a message changes');
    END""",
    """CREATE TRIGGER messages_not_deleted BEFORE DELETE ON messages
    BEGIN SELECT RAISE(ABORT, 'a message is never deleted'); END""",
    """CREATE TRIGGER attachments_not_changed BEFORE UPDATE ON attachments
    WHEN OLD.message IS NOT NULL
    BEGIN SELECT RAISE(ABORT, 'a message keeps its attachments'); END""",
    """CREATE TRIGGER attachments_not_deleted BEFORE DELETE ON attachments
    WHEN OLD.message IS NOT NULL
    BEGIN SELECT RAISE(ABORT, 'a message keeps its attachments'); END""",
)

# The statements that take a file from each version to the next, the first
# from none, and so the version this module reads and writes.
STEPS = (_FIRST,)


class SqliteConversation:
    """The Conversation port, with the record in FILE_NAME in directory,
    opened at first use with the key from secret_store. Safe to call from
    several threads."""

    def __init__(self, directory: Path, secret_store: SecretStore) -> None:
        self.path = Path(directory) / FILE_NAME
        self._secret_store = secret_store
        self._lock = threading.RLock()
        self._connection: Any = None
        # Which file the connection is to, by its place on the disk, and how
        # the last write of this connection left it.
        self._file: tuple[tuple[int, int], tuple[int, int]] | None = None
        self._openings = 0

    # The writes.

    @property
    def openings(self) -> int:
        return self._openings

    def filled(self) -> bool:
        with self._using():
            db = self._opened()
            return db is not None and db.execute(
                "SELECT 1 FROM filled").fetchone() is not None

    def fill(self, messages: Iterable[RecordedMessage],
             waiting: Iterable[Attachment],
             updates: Iterable[tuple[str, SessionUpdate]]) -> int:
        with self._writing(making=True) as db:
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

    def add_messages(self, messages: Iterable[RecordedMessage]) -> None:
        with self._writing() as db:
            for message in messages:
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

    def save_update(self, session: str,
                    update: SessionUpdate | None) -> None:
        with self._writing() as db:
            _save_update(db, session, update)

    # The App's reads.

    def read_messages(self, limit: int = 100,
                      before: str | None = None) -> tuple[Message, ...]:
        if not 1 <= limit <= READ_LIMIT:
            raise ValueError(f"a limit is from 1 to {READ_LIMIT:,}")
        where, given = "", []
        if before is not None:
            _check_id(before)
        with self._reading() as db:
            if before is not None:
                held = db.execute("SELECT time, place FROM messages WHERE "
                                  "conversation_id = ?", (before,)).fetchone()
                if held is None:
                    raise KeyError("no message holds that conversation ID")
                where, given = "WHERE (time, place) < (?, ?) ", [*held]
            rows = db.execute(
                f"SELECT id, session, time, utc_offset, sender, text, "
                f"conversation_id, job, name, place, delivery, memory_id "
                f"FROM messages {where}"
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
            tuple(carried.get(id, ())), id=id, name=name, place=place,
            delivery=delivery, memory_id=memory_id)
            for (id, session, time, offset, sender, text, conversation_id,
                 job, name, place, delivery, memory_id) in rows)

    def open_session(self) -> str | None:
        with self._reading() as db:
            newest = db.execute(
                "SELECT session, state FROM messages JOIN sessions "
                "USING (session) ORDER BY time DESC, place DESC "
                "LIMIT 1").fetchone()
        return newest[0] if newest and newest[1] is None else None

    def attachment(self, id: str) -> Attachment | None:
        _check_id(id)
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
        _check_id(session)
        with self._reading() as db:
            return db.execute(
                "SELECT state, begun, begun_offset, requested_by "
                "FROM sessions WHERE session = ?",
                (session,)).fetchone() or (None,) * 4

    # The file.

    def close(self) -> None:
        with self._lock:
            self._drop()
            self._connection = _CLOSED

    def _reading(self) -> AbstractContextManager[Any]:
        """Give the open connection for one read of several statements."""
        return self._transaction("BEGIN")

    @contextmanager
    def _writing(self, making: bool = False) -> Iterator[Any]:
        """Give the open connection for one write: all of it is kept, or,
        when anything is raised, none. With making, the file is made where
        there is none."""
        with self._using():
            with self._transaction("BEGIN IMMEDIATE", making) as db:
                yield db
            there = _place(self.path)
            if there is not None:
                # Another file in its place is still told by where it lies.
                self._file = self._file[0], there[1]

    @contextmanager
    def _transaction(self, begin: str, making: bool = False) -> Iterator[Any]:
        with self._using():
            db = self._opened(making)
            if db is None:
                raise ConversationUnavailable("there is no record")
            db.execute(begin)
            try:
                yield db
                db.execute("COMMIT")
            finally:
                if db.in_transaction:
                    db.execute("ROLLBACK")

    @contextmanager
    def _using(self) -> Iterator[None]:
        """Hold the file for one use. What the driver raises is raised as
        ConversationUnavailable, and the file let go."""
        with self._lock:
            try:
                yield
            except sqlcipher.Error as error:
                self._drop()
                code = getattr(error, "sqlite_errorcode", None) or 0
                raise ConversationUnavailable(
                    f"{self.path}: the record cannot be used: {error}",
                    reason=_REASONS.get(code & 0xFF, "failed")) from error

    def _opened(self, making: bool = False) -> Any:
        """Return the connection, opened anew where the file it is to is not
        the one at the path, or is not as its last write left it; or None
        where there is no record and none is to be made."""
        if self._connection is _CLOSED:
            raise ConversationUnavailable("the record is closed",
                                          reason="closed")
        there = _place(self.path)
        if there is None or there != self._file:
            self._drop()
        if self._connection is None and (there is not None or making):
            try:
                key = self._secret_store.read_conversation_key().value
            except ConversationKeyUnavailable as error:
                raise ConversationUnavailable(
                    str(error), reason=error.reason) from error
            self._connection = _open(self.path, key, making)
            self._file = _place(self.path)
            self._openings += self._connection is not None
        return self._connection

    def _drop(self) -> None:
        """Let the file go. What the driver says of it is passed over: each
        write was on disk as it returned."""
        connection, self._connection = self._connection, None
        if connection is not None and connection is not _CLOSED:
            with suppress(sqlcipher.Error):
                connection.close()


def _place(path: Path) -> tuple[tuple[int, int], tuple[int, int]] | None:
    """Return which file lies at path, by its place on the disk, and its
    size and the time it was last written, or None where none does. Raises
    for a folder that cannot be looked into, since nobody can tell whether
    one does."""
    try:
        found = os.stat(path)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as error:
        raise _refused(path, error) from error
    return (found.st_dev, found.st_ino), (found.st_size, found.st_mtime_ns)


def _refused(path: Path, error: OSError) -> ConversationUnavailable:
    """Return what the system's refusal of the file at path is raised as."""
    return ConversationUnavailable(
        f"{path}: the record cannot be opened ({error.strerror})",
        reason="disk_full" if error.errno in _FULL else "no_access")


def _open(path: Path, key: str, making: bool) -> Any:
    """Open the record at path with key, and return its connection; or None
    for a file that holds nothing, unless making, which makes the file where
    there is none, and its tables. A file refused is left as it was."""
    if making:
        try:
            os.close(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                             0o600))
        except FileExistsError:
            pass
        except OSError as error:
            raise _refused(path, error) from error
    try:
        version = _settled(path, key)
    except OSError as error:
        raise _refused(path, error) from error
    if version == 0 and not making:
        return None
    db = _connect(path.absolute().as_uri(), key)
    try:
        db.execute("PRAGMA journal_mode = DELETE")
        # A commit is on the disk itself when it returns, on macOS too, and
        # so is the end of its journal, without which it would be undone.
        db.execute("PRAGMA synchronous = EXTRA")
        db.execute("PRAGMA fullfsync = ON")
        db.execute("PRAGMA foreign_keys = ON")
        # Nothing is sorted in a plain file.
        db.execute("PRAGMA temp_store = MEMORY")
        _build(db, version)
    except BaseException:
        db.close()
        raise
    return db


def _settled(path: Path, key: str) -> int:
    """Return the version of the file at path, proved whole, once it is
    settled whose the journal beside it is, where one is.

    By the journal that a stop in the middle of a write left, SQLite takes
    that write back as it next opens the file. It knows the journal by its
    name alone, and would play it into a copy put in the file's place since.
    So it is played into a copy of the two first. It is the file's own where
    that leaves the file whole with no message more, since a write taken
    back adds none, and is otherwise removed. A file that is whole neither
    way is refused, and both are left as they were."""
    journal = Path(f"{path}-journal")
    if not journal.exists():
        return _proved(path, key)[0]
    taken_back = None
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(shutil.copy(path, folder))
        shutil.copy(journal, folder)
        with suppress(sqlcipher.Error, ConversationUnavailable):
            _connect(copy.as_uri(), key).close()
            taken_back = _proved(copy, key)
    try:
        version, messages = _proved(path, key)
    except (sqlcipher.Error, ConversationUnavailable):
        if taken_back is None:
            raise
        return taken_back[0]
    if taken_back is not None and taken_back[1] <= messages:
        return taken_back[0]
    journal.unlink()
    return version


def _proved(path: Path, key: str) -> tuple[int, int]:
    """Return the version of the file at path and how many messages it
    holds, once it is proved that key opens it and that it can be read
    whole: every page, every index as its table is, and every reference to
    what is there. It is read as it lies, and nothing is made beside it."""
    db = _connect(f"{path.absolute().as_uri()}?mode=ro&immutable=1", key)
    try:
        version = _version(db)
        if db.execute("PRAGMA integrity_check(1)").fetchall() != [("ok",)] \
                or db.execute("PRAGMA foreign_key_check").fetchone():
            raise ConversationUnavailable("the record's file is damaged",
                                          reason="key_or_file")
        return version, 0 if version == 0 else db.execute(
            "SELECT count(*) FROM messages").fetchone()[0]
    finally:
        db.close()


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


def _version(db: Any) -> int:
    """Return the version of the file's schema, 0 for a file that holds
    nothing. Raises ConversationUnavailable for a file of a newer version,
    or of another program."""
    if not db.execute("SELECT count(*) FROM sqlite_master").fetchone()[0]:
        return 0
    of = db.execute("PRAGMA application_id").fetchone()[0]
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if of != APPLICATION_ID or version < 1:
        raise ConversationUnavailable("the file is not a conversation record",
                                      reason="other_program")
    if version > len(STEPS):
        raise ConversationUnavailable(
            f"the record is of version {version}, and this version of "
            f"Theophilus reads version {len(STEPS)}", reason="other_version")
    return version


def _build(db: Any, version: int) -> None:
    """Take the file from version through each step after it, with its
    marks, in one transaction."""
    if version == len(STEPS):
        return
    db.execute("BEGIN IMMEDIATE")
    try:
        for step in STEPS[version:]:
            for statement in step:
                db.execute(statement)
        db.execute(f"PRAGMA application_id = {APPLICATION_ID}")
        db.execute(f"PRAGMA user_version = {len(STEPS)}")
        db.execute("COMMIT")
    finally:
        if db.in_transaction:
            db.execute("ROLLBACK")


def _check_id(id: str) -> None:
    """Raise ValueError for what is not an ID as the memory takes one."""
    if not isinstance(id, str) or not 1 <= len(id) <= ID_LENGTH or \
            "\0" in id:
        raise ValueError(f"an ID is 1 to {ID_LENGTH} characters with no NUL")


def _add_message(db: Any, message: RecordedMessage) -> None:
    db.execute("INSERT INTO sessions (session) VALUES (?) "
               "ON CONFLICT DO NOTHING", (message.session,))
    db.execute(
        "INSERT INTO messages (id, session, time, utc_offset, place, sender, "
        "name, text, job, conversation_id, delivery, memory_id) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (message.id, message.session, *_kept(message.time), message.place,
         message.sender, message.name, message.text, message.job,
         message.conversation_id, message.delivery, message.memory_id))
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


def _save_update(db: Any, session: str, update: SessionUpdate | None) -> None:
    state, begun, by = (None,) * 3 if update is None else \
        (update.state, update.begun, update.requested_by)
    db.execute(
        "INSERT INTO sessions (session, state, begun, begun_offset, "
        "requested_by) VALUES (?, ?, ?, ?, ?) ON CONFLICT DO UPDATE SET "
        "state = excluded.state, begun = excluded.begun, "
        "begun_offset = excluded.begun_offset, "
        "requested_by = excluded.requested_by",
        (session, state, *((None, None) if begun is None else _kept(begun)),
         by))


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
