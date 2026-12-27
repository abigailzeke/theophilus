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
  messages     one row a message, numbered in the order they were recorded
  attachments  one row a file, with its message and its order there, or
               neither while it waits
  endings      one row a run that was ended before it ended by itself, in
               the order they were recorded, with the user's message, the
               reply that was kept of it or none, and what the agent is still
               to be told; and one each time that a message was ended before a
               run of it had started
  filled       one row, once the record is filled, with how many messages
               it was filled with
  written      one row: the mark of the file's last write, and that of the
               write before it, each made at random

A time is kept as UTC to the millisecond, which sorts as text, with its
own offset in minutes beside it. No message is ordered by one, since a clock
may be set: the newest is the last one recorded, by its number. The fill
gives each message the number it comes with; each message added later has the
next number up, whatever it comes with. Every table is strict and every
reference a foreign key. The schema refuses to change a message but for its
delivery, to delete one, to change or delete an attachment a message carries,
and to change or delete an ending, or to replace any of these. An ending's
cause is held to be a word and no more, and each call that was cut is an
object, so that one more cause, or one more thing of a call, needs no other
table; and what an ending holds that this version does not know is passed
over as it is read (_calls), so that a user who goes back from a later one is
still answered.
The schema is made by STEPS, each of which takes a file from one version to
the next, so that a later one adds to what is there. They are taken in a
copy, which is given the file's name once it is whole. Each write is one
transaction, on disk when it returns. It is made over a rollback journal,
which is gone as the write ends, so that the file alone is the record, and a
copy lacks nothing.

The journal that a stop in the middle of a write leaves takes that write
back. SQLite knows it by its name alone, and would play it into whatever file
lies there next. So it is played only where the file is known to have been
last written by the write it takes back: a journal holds the mark of the
write before its own, and the file holds that mark or the one after it. Any
other is set aside, under SET_ASIDE.

Where a power cut left the file's first page, or that of its marks, half
written, nobody can tell whose the journal is, and the file is refused, with
the two left as they are. SQLite alone would play it, as it would an older
one, and say nothing of the later writes that such a one takes back: SQLite's
howtocorrupt.html, 1.4, on a file and a journal that are not each other's.

One connection serves every thread, one at a time. For a file that another
process holds, a read and a write alike wait BUSY_TIMEOUT at most, and no
caller waits while another does."""

import errno
import fcntl
import json
import os
import re
import secrets
import shutil
import stat
import tempfile
import threading
import time
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager, suppress
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal

from sqlcipher3 import dbapi2 as sqlcipher

from theophilus.ports.conversation import (
    ConversationUnavailable,
    RecordedEnding,
    RecordedMessage,
    SessionUpdate,
    Unreplied,
)
from theophilus.ports.memory import Attachment, Message
from theophilus.ports.provider import CutCall, Ending
from theophilus.ports.secret_store import (
    ConversationKeyUnavailable,
    SecretStore,
)

# The record's file, in the directory the deployment gives.
FILE_NAME = "conversation.db"

# Beside it: a journal that was not the file's own, the last one found.
SET_ASIDE = f"{FILE_NAME}-journal.set-aside"

# Beside it, for a moment: an empty file made to learn from the system why
# SQLite could not make its own, under a name with random digits.
_TRIAL = re.compile(re.escape(FILE_NAME) + r"\.[0-9a-f]{32}\.trial")

# The mark that the file is this record's: "TcoR" in ASCII.
APPLICATION_ID = 0x54636F52

# The longest a read or a write waits for a file that another process holds,
# and how long it leaves the file to other callers between two tries, in
# seconds.
BUSY_TIMEOUT = 2.0
BUSY_PAUSE = 0.05

# The byte of the file by whose lock SQLite says that a write is under way.
_RESERVED = 0x40000001

# The most messages one read returns, and the most characters of an ID.
READ_LIMIT = 1000
ID_LENGTH = 200

# Why the record cannot be used, by SQLite's result code; any other is
# "failed". A key that does not open the file reads as a file that is no
# database, as a damaged first page does, and a damaged page further on as
# a malformed one.
_REASONS = {3: "no_access", 5: "in_use", 6: "in_use", 8: "no_access",
            11: "key_or_file", 13: "disk_full", 23: "no_access",
            26: "key_or_file"}

# SQLite's code for a file that it cannot open or make, the record's or its
# journal, which leaves out why.
_CANNOT_OPEN = 14

# Why, by the system's error; any other is "no_access".
_SYSTEMS = {errno.ENOSPC: "disk_full", errno.EDQUOT: "disk_full",
            errno.EMFILE: "failed", errno.ENFILE: "failed",
            errno.EIO: "failed"}

_CLOSED = object()
_HELD = object()

_ATTACHMENT = ("id, direction, path, name, media_type, bytes, time, "
               "utc_offset, turn, width, height")

# Whether a message is the agent's, and one that a message asked for.
_IS_REPLY = "sender = 'agent' AND job IS NULL"

# How a message of the table messages was ended: a reply by the ending it was
# kept with; and a message of the user's by its latest, while the message
# after it is no reply, so that nothing was kept of it since.
_ENDED = f"""coalesce(
    (SELECT cause FROM endings WHERE reply = messages.id),
    (SELECT cause FROM endings WHERE message = messages.id AND NOT coalesce(
        (SELECT {_IS_REPLY} FROM messages AS later
         WHERE later.number > messages.number ORDER BY later.number
         LIMIT 1), 0)
     ORDER BY endings.number DESC LIMIT 1))"""

# Whether an ending is all there is to tell of its message: its run had
# started; or it had not, and no later one of the message says the same, as
# where two requests of one message wait for its turn and are ended there
# together, or where it was sent again and ended as early.
_TELLS = """(started OR NOT EXISTS (
    SELECT 1 FROM endings AS later WHERE later.message = endings.message
    AND NOT later.started AND later.number > endings.number))"""

# The newest message before a number that is of another session than one, and
# where the update of its own stands. So the sessions are gone through one by
# one, and what lies between is not given.
_SESSION_BEFORE = """SELECT number, session, state, begun, begun_offset,
        requested_by
    FROM (SELECT number, session FROM messages
          WHERE number < ? AND session IS NOT ?
          ORDER BY number DESC LIMIT 1)
    JOIN sessions USING (session)"""

# The number of the message with a conversation ID, how many are newer, and
# whether any of those is of another session.
_ASKED = """SELECT asked.number, count(later.number),
        coalesce(max(later.session <> asked.session), 0)
    FROM messages AS asked LEFT JOIN messages AS later
        ON later.number > asked.number
    WHERE asked.conversation_id = ? GROUP BY asked.number"""

# A number past every message's.
_AFTER_ALL = 2 ** 63 - 1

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
        number INTEGER PRIMARY KEY,
        id TEXT NOT NULL UNIQUE CHECK (length(id) BETWEEN 1 AND 200),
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
    """CREATE TABLE endings (
        number INTEGER PRIMARY KEY,
        message TEXT NOT NULL REFERENCES messages (id),
        reply TEXT UNIQUE REFERENCES messages (id),
        cause TEXT NOT NULL CHECK (cause <> ''),
        missing TEXT NOT NULL,
        cut TEXT NOT NULL CHECK (json_valid(cut)),
        started INTEGER NOT NULL CHECK (started IN (0, 1))
    ) STRICT""",
    "CREATE INDEX endings_of_a_message ON endings (message)",
    """CREATE TABLE filled (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        messages INTEGER NOT NULL
    ) STRICT""",
    """CREATE TABLE written (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        mark TEXT NOT NULL,
        mark_before TEXT NOT NULL
    ) STRICT""",
    "INSERT INTO written (id, mark, mark_before) "
    "VALUES (1, hex(randomblob(16)), '')",
    """CREATE TRIGGER messages_not_changed BEFORE UPDATE OF number, id,
        session, time, utc_offset, place, sender, name, text, job,
        conversation_id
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
    """CREATE TRIGGER endings_not_changed BEFORE UPDATE ON endings
    BEGIN SELECT RAISE(ABORT, 'an ending is never changed'); END""",
    """CREATE TRIGGER endings_not_deleted BEFORE DELETE ON endings
    BEGIN SELECT RAISE(ABORT, 'an ending is never deleted'); END""",
)

# The statements that take a file from each version to the next, the first
# from none, and so the version this module reads and writes.
STEPS = (_FIRST,)

# How a file is opened to be written.
_SETTINGS = (
    # A commit is on the disk itself when it returns, on macOS too, and so is
    # the end of its journal, without which it would be undone.
    "PRAGMA fullfsync = ON", "PRAGMA synchronous = EXTRA",
    "PRAGMA journal_mode = DELETE", "PRAGMA foreign_keys = ON",
    # REPLACE deletes the row that is in its way, and SQLite fires the
    # triggers of that deletion only with recursive triggers on: with them, a
    # row that is never changed is never replaced either.
    "PRAGMA recursive_triggers = ON",
    # Nothing is sorted in a plain file.
    "PRAGMA temp_store = MEMORY")

# What every write leaves of itself.
_MARKED = "UPDATE written SET mark_before = mark, mark = hex(randomblob(16))"


class SqliteConversation:
    """The Conversation port, with the record in FILE_NAME in directory,
    opened at first use with the key from secret_store. set_aside is told
    each time a journal was set aside. Safe to call from several threads."""

    def __init__(self, directory: Path, secret_store: SecretStore, *,
                 set_aside: Callable[[], None] = lambda: None) -> None:
        self.path = Path(directory) / FILE_NAME
        self._secret_store = secret_store
        self._set_aside = set_aside
        self._lock = threading.RLock()
        self._connection: Any = None
        # Which file the connection is to, by its place on the disk, and how
        # the last write of this connection left it.
        self._file: tuple[tuple[int, int], tuple[int, int, bool]] | None = \
            None
        self._openings = 0

    # The writes.

    @property
    def openings(self) -> int:
        return self._openings

    def filled(self) -> bool:
        with self._transaction() as db:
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
                _add_message(db, message, message.number)
                count += 1
            for attachment in waiting:
                _add_attachment(db, attachment)
            for session, update in updates:
                _save_update(db, session, update)
            db.execute("INSERT INTO filled (id, messages) VALUES (1, ?)",
                       (count,))
            return count

    def add_messages(self, messages: Iterable[RecordedMessage],
                     endings: Iterable[RecordedEnding] = ()) -> None:
        with self._writing() as db:
            for message in messages:
                _add_message(db, message)
            for ended in endings:
                _add_ending(db, ended)

    def unreplied(self) -> Unreplied:
        with self._transaction() as db:
            if db is None:
                return Unreplied()
            # The number of the agent's last reply, or 0 with none.
            [replied] = db.execute(
                f"SELECT coalesce((SELECT number FROM messages WHERE "
                f"{_IS_REPLY} ORDER BY number DESC LIMIT 1), 0)").fetchone()
            endings = tuple(
                Ending(cause, missing, _calls(cut), bool(started))
                for cause, missing, cut, started in db.execute(
                    "SELECT cause, missing, cut, started FROM endings "
                    "JOIN messages ON id = coalesce(reply, message) "
                    f"WHERE messages.number >= ? AND {_TELLS} "
                    "ORDER BY endings.number",
                    (replied,)))
            asked = db.execute(
                "SELECT number, EXISTS (SELECT 1 FROM endings "
                "WHERE message = id) FROM messages WHERE sender = 'user' "
                "ORDER BY number DESC LIMIT 1").fetchone()
            return Unreplied(endings, asked is not None and
                             asked[0] > replied and not asked[1])

    def holds(self, id: str) -> bool:
        with self._reading() as db:
            return db.execute("SELECT 1 FROM messages WHERE id = ?",
                              (id,)).fetchone() is not None

    def count(self) -> int:
        with self._reading() as db:
            return db.execute("SELECT count(*) FROM messages").fetchone()[0]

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
        _check_limit(limit)
        where, given = "", []
        if before is not None:
            _check_id(before)
        with self._reading() as db:
            if before is not None:
                held = db.execute("SELECT number FROM messages WHERE "
                                  "conversation_id = ?", (before,)).fetchone()
                if held is None:
                    raise KeyError("no message holds that conversation ID")
                where, given = "WHERE number < ? ", [*held]
            read = _messages_read(db, where, *given, limit)
        return _messages(*read)

    def exchange(self, id: str, limit: int) -> tuple[RecordedMessage, ...]:
        _check_limit(limit)
        _check_id(id)
        with self._reading() as db:
            asked = db.execute(_ASKED, (id,)).fetchone()
            if asked is None or asked[1] >= limit or asked[2]:
                return ()
            read = _messages_read(
                db, "WHERE number IN (?, ? + 1) ", asked[0], asked[0], limit)
        return _messages(*read)

    def latest_updates(self, limit: int
                       ) -> tuple[SessionUpdate | None, ...]:
        updates: list[SessionUpdate | None] = []
        seen: set[str] = set()
        number, session = _AFTER_ALL, None
        with self._reading() as db:
            while len(updates) < limit and (row := db.execute(
                    _SESSION_BEFORE, (number, session)).fetchone()):
                number, session, state, begun, offset, by = row
                is_open = not seen and state is None
                if session not in seen and not is_open:
                    updates.append(None if state is None else SessionUpdate(
                        state, _time(begun, offset), by))
                    if state == "done":
                        break
                seen.add(session)
        return tuple(updates)

    def open_session(self) -> str | None:
        with self._reading() as db:
            newest = db.execute(
                "SELECT session, state FROM messages JOIN sessions "
                "USING (session) ORDER BY number DESC LIMIT 1").fetchone()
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

    @contextmanager
    def _reading(self) -> Iterator[Any]:
        """Give the open connection for one read of several statements."""
        with self._transaction() as db:
            if db is None:
                raise ConversationUnavailable("there is no record")
            yield db

    @contextmanager
    def _writing(self, making: bool = False) -> Iterator[Any]:
        """Give the open connection for one write: all of it is kept, or,
        when anything is raised, none. With making, the file is made where
        there is none."""
        with self._transaction(writing=True, making=making) as db:
            if db is None:
                raise ConversationUnavailable("there is no record")
            db.execute(_MARKED)
            yield db

    @contextmanager
    def _transaction(self, writing: bool = False,
                     making: bool = False) -> Iterator[Any]:
        """Give the open connection, in a transaction of its own, or None
        where there is no record and none is to be made."""
        until = time.monotonic() + BUSY_TIMEOUT
        while (db := self._begun(writing, making, until)) is _HELD:
            time.sleep(BUSY_PAUSE)
        try:
            with self._told(), _undone_if_raised(db):
                yield db
                if db is not None:
                    db.execute("COMMIT")
            there = _place(self.path) if writing else None
            if there is not None:
                # Another file in its place is still told by where it lies.
                self._file = self._file[0], there[1]
        finally:
            self._lock.release()

    def _begun(self, writing: bool, making: bool, until: float) -> Any:
        """Take the lock, begin a transaction and return the connection it is
        on, or None where there is no record. While another process holds the
        file, let the lock go and return _HELD, until the time until, when
        that is raised."""
        self._lock.acquire()
        try:
            with self._told():
                db = self._opened(making)
                if db is not None:
                    # All that a write waits for, so that its end waits for
                    # nothing; and a read waits as it first reads.
                    db.execute("BEGIN EXCLUSIVE" if writing else "BEGIN")
                    with _undone_if_raised(db):
                        db.execute("SELECT 1 FROM sqlite_master").fetchone()
            return db
        except BaseException as error:
            self._lock.release()
            if getattr(error, "reason", None) != "in_use" or \
                    time.monotonic() >= until:
                raise
            return _HELD

    @contextmanager
    def _told(self) -> Iterator[None]:
        """Raise what the driver raises as ConversationUnavailable, and let
        the file go, unless another process only holds it."""
        try:
            yield
        except sqlcipher.Error as error:
            code = (getattr(error, "sqlite_errorcode", None) or 0) & 0xFF
            reason = _not_opened(self.path) if code == _CANNOT_OPEN else \
                _REASONS.get(code, "failed")
            if reason != "in_use":
                self._drop()
            raise ConversationUnavailable(
                f"{self.path}: the record cannot be used: {error}",
                reason=reason) from error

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
            self._connection = _open(self.path, key, making, self._set_aside)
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


def _place(path: Path
           ) -> tuple[tuple[int, int], tuple[int, int, bool]] | None:
    """Return which file lies at path, by its place on the disk, and its
    size, the time it was last written and whether a journal lies beside it,
    or None where none does. Raises for a folder that cannot be looked into,
    since nobody can tell whether one does."""
    try:
        found = os.stat(path)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as error:
        raise _refused(path, error) from error
    return (found.st_dev, found.st_ino), (found.st_size, found.st_mtime_ns,
                                          _journal(path).exists())


def _journal(path: Path) -> Path:
    """Where SQLite keeps the journal of the file at path."""
    return path.with_name(f"{path.name}-journal")


def _refused(path: Path, error: OSError) -> ConversationUnavailable:
    """Return what the system's refusal of the file at path is raised as."""
    return ConversationUnavailable(
        f"{path}: the record cannot be opened ({error.strerror})",
        reason=_SYSTEMS.get(error.errno, "no_access"))


def _not_opened(path: Path) -> str:
    """Return why SQLite could not open the file at path, or make its
    journal: what the system says as an empty file is made beside it, as a
    journal is. Where that is made, it is the file itself that the system
    does not let be opened.

    It is made only where nothing lies, under a name nobody can have given,
    so that what is then removed is the one just made. One that a stop just
    then leaves goes by _clear_trials."""
    trial = path.with_name(f"{path.name}.{secrets.token_hex(16)}.trial")
    try:
        _made(trial)
        trial.unlink()
    except OSError as error:
        return _refused(path, error).reason
    return "no_access"


def _clear_trials(folder: Path) -> None:
    """Remove from folder each trial file that a stop left there. It is
    known by all that _not_opened makes it: its name, a file and no link,
    empty, for its owner alone and under no other name. Anything else is
    left, and so is one the system does not let go."""
    with suppress(OSError):
        for name in filter(_TRIAL.fullmatch, os.listdir(folder)):
            held = os.lstat(folder / name)
            if held.st_mode == stat.S_IFREG | 0o600 and \
                    held.st_size == 0 and held.st_nlink == 1:
                os.unlink(folder / name)


def _open(path: Path, key: str, making: bool,
          set_aside: Callable[[], None]) -> Any:
    """Open the record at path with key, and return its connection; or None
    for a file that holds nothing, unless making, which makes the file where
    there is none, and its tables. A file refused is left as it was, with
    the journal beside it. set_aside is told of a journal set aside."""
    _clear_trials(path.parent)
    try:
        if making:
            with suppress(FileExistsError):
                _made(path)
        version = _settled(path, key, set_aside)
        if version == 0 and not making:
            return None
        if version < len(STEPS):
            _brought_up(path, key, version)
    except OSError as error:
        raise _refused(path, error) from error
    return _connect(path.absolute().as_uri(), key, *_SETTINGS)


def _made(path: Path) -> None:
    """Make an empty file at path, for its owner alone. Raises
    FileExistsError where anything lies there, a link among it."""
    os.close(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))


def _settled(path: Path, key: str, set_aside: Callable[[], None]) -> int:
    """Return the version of the file at path, proved whole, once the
    journal beside it, where one is, is played back or set aside.

    A journal that is the file's own takes its last write back, as SQLite
    does by itself. Any other is moved to SET_ASIDE, in place of the one
    there, and only once the file is whole without it: where it is not, the
    two are left as they were."""
    journal = _journal(path)
    if not journal.exists():
        return _proved(path, key)
    if _being_written(path) or _its_own(path, key):
        _connect(path.absolute().as_uri(), key, *_SETTINGS).close()
        return _proved(path, key)
    version = _proved(path, key)
    os.replace(journal, path.with_name(SET_ASIDE))
    set_aside()
    return version


def _being_written(path: Path) -> bool:
    """Whether another process is in the middle of a write of the file at
    path, so that the journal beside it is that write's."""
    with open(path, "rb") as held:
        try:
            fcntl.lockf(held, fcntl.LOCK_SH | fcntl.LOCK_NB, 1, _RESERVED)
        except (BlockingIOError, PermissionError):
            return True
    return False


def _its_own(path: Path, key: str) -> bool:
    """Whether the journal beside the file at path takes back the file's
    last write: played into a copy of the two, it leaves it whole, at a mark
    that the file as it lies holds as that of its last write, or of the one
    before. Where either cannot be read, nobody can tell, and it is not."""
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(shutil.copy(path, folder))
        shutil.copy(_journal(path), folder)
        with suppress(sqlcipher.Error, ConversationUnavailable):
            _connect(copy.as_uri(), key).close()
            _proved(copy, key)
            taken_back = _marks(copy, key)
            return bool(taken_back) and taken_back[0] in _marks(path, key)
    return False


def _marks(path: Path, key: str) -> tuple[str, ...]:
    """Return the marks of the last write of the file at path and of the one
    before, as it lies, whole or half written; or none where it has none, or
    they cannot be read."""
    with suppress(sqlcipher.Error):
        # Without this, a file cut off as it grew is refused for its size.
        db = _connect(_as_it_lies(path), key, "PRAGMA writable_schema = ON")
        try:
            return db.execute("SELECT mark, mark_before FROM written"
                              ).fetchone() or ()
        finally:
            db.close()
    return ()


def _proved(path: Path, key: str) -> int:
    """Return the version of the file at path, once it is proved that key
    opens it and that it can be read whole: every page, every index as its
    table is, and every reference to what is there."""
    db = _connect(_as_it_lies(path), key)
    try:
        version = _version(db)
        if db.execute("PRAGMA integrity_check(1)").fetchall() != [("ok",)] \
                or db.execute("PRAGMA foreign_key_check").fetchone():
            raise ConversationUnavailable("the record's file is damaged",
                                          reason="key_or_file")
        return version
    finally:
        db.close()


def _as_it_lies(path: Path) -> str:
    """Return the address by which the file at path is read as it lies, with
    no journal played and nothing made beside it."""
    return f"{path.absolute().as_uri()}?mode=ro&immutable=1"


def _connect(uri: str, key: str, *settings: str) -> Any:
    """Open the database at uri with key, and settings made before anything
    of it is read, and prove the key by a read."""
    db = sqlcipher.connect(uri, uri=True, timeout=0, isolation_level=None,
                           check_same_thread=False)
    try:
        # A raw key: SQLCipher takes its 32 bytes as they are. It is 64
        # hexadecimal digits, as the Secret store gives one, so it cannot
        # end the statement, which takes no parameter.
        db.execute(f"PRAGMA key = \"x'{key}'\"")
        db.execute("PRAGMA cipher_compatibility = 4")
        for setting in settings:
            db.execute(setting)
        db.execute("SELECT count(*) FROM sqlite_master").fetchall()
    except BaseException:
        db.close()
        raise
    return db


@contextmanager
def _undone_if_raised(db: Any) -> Iterator[None]:
    """Undo the transaction under way on db, if any, when anything is
    raised."""
    try:
        yield
    except BaseException:
        if db is not None and db.in_transaction:
            db.execute("ROLLBACK")
        raise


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


def _brought_up(path: Path, key: str, version: int) -> None:
    """Take the file at path from version through each step after it, in a
    copy that takes its place once it is whole, so that a stop on the way
    leaves it as it was."""
    copy = path.with_name(f"{path.name}.partial")
    for left in (copy, _journal(copy)):
        left.unlink(missing_ok=True)
    _made(copy)
    shutil.copyfile(path, copy)
    db = _connect(copy.absolute().as_uri(), key, *_SETTINGS)
    try:
        db.execute("BEGIN IMMEDIATE")
        for step in STEPS[version:]:
            for statement in step:
                db.execute(statement)
        db.execute(_MARKED)
        db.execute(f"PRAGMA application_id = {APPLICATION_ID}")
        db.execute(f"PRAGMA user_version = {len(STEPS)}")
        db.execute("COMMIT")
        db.close()
        os.replace(copy, path)
    finally:
        db.close()
        copy.unlink(missing_ok=True)


def _check_id(id: str) -> None:
    """Raise ValueError for what is not an ID as the memory takes one."""
    if not isinstance(id, str) or not 1 <= len(id) <= ID_LENGTH or \
            "\0" in id:
        raise ValueError(f"an ID is 1 to {ID_LENGTH} characters with no NUL")


def _check_limit(limit: int) -> None:
    if not 1 <= limit <= READ_LIMIT:
        raise ValueError(f"a limit is from 1 to {READ_LIMIT:,}")


def _add_message(db: Any, message: RecordedMessage,
                 number: int | None = None) -> None:
    """Add a message, with its files, as number, or, with None, as the
    newest."""
    db.execute("INSERT INTO sessions (session) VALUES (?) "
               "ON CONFLICT DO NOTHING", (message.session,))
    db.execute(
        "INSERT INTO messages (number, id, session, time, utc_offset, place, "
        "sender, name, text, job, conversation_id, delivery, memory_id) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (number, message.id, message.session, *_kept(message.time),
         message.place, message.sender, message.name, message.text,
         message.job, message.conversation_id, message.delivery,
         message.memory_id))
    for position, attachment in enumerate(message.attachments, start=1):
        _add_attachment(db, attachment)
        db.execute("UPDATE attachments SET message = ?, position = ? "
                   "WHERE id = ?", (message.id, position, attachment.id))


def _messages_read(db: Any, where: str, *given: Any
                   ) -> tuple[list[Any], dict[str, list[Attachment]]]:
    """Return the rows of the messages of where, newest first, and the
    attachments of each by its ID. given is what where is given, and then the
    most messages there may be."""
    rows = db.execute(
        f"SELECT number, id, session, time, utc_offset, sender, "
        f"text, conversation_id, job, name, place, delivery, "
        f"memory_id, {_ENDED} "
        f"FROM messages {where}"
        f"ORDER BY number DESC LIMIT ?", given).fetchall()
    carried: dict[str, list[Attachment]] = {}
    for message, *row in db.execute(
            f"SELECT message, {_ATTACHMENT} FROM attachments WHERE "
            f"message IN (SELECT value FROM json_each(?)) "
            f"ORDER BY message, position",
            (json.dumps([row[1] for row in rows]),)):
        carried.setdefault(message, []).append(_attachment(row))
    return rows, carried


def _messages(rows: Iterable[Any], carried: Mapping[str, list[Attachment]]
              ) -> tuple[RecordedMessage, ...]:
    """Return the messages that _messages_read read."""
    return tuple(RecordedMessage(
        session, _time(time, offset), sender, text, conversation_id, job,
        tuple(carried.get(id, ())), number, id=id, name=name,
        place=place, delivery=delivery, memory_id=memory_id, ended=ended)
        for (number, id, session, time, offset, sender, text,
             conversation_id, job, name, place, delivery, memory_id,
             ended) in rows)


def _add_ending(db: Any, ended: RecordedEnding) -> None:
    """Add how a run was ended, unless its reply has its ending."""
    ending = ended.ending
    db.execute(
        "INSERT INTO endings (message, reply, cause, missing, cut, started) "
        "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT DO NOTHING",
        (ended.message, ended.reply, ending.cause, ending.missing,
         json.dumps([{"tool": call.tool, "what": call.what}
                     for call in ending.cut]),
         ending.started))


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


def _calls(cut: str) -> tuple[CutCall, ...]:
    """Return the calls that were cut, as an ending keeps them: a list of
    objects, each read by the names of what is known of a call here. Whatever
    else is there, as a later version may have put it, is passed over, since
    an ending that could not be read would leave every message refused."""
    calls = json.loads(cut)
    return tuple(
        CutCall(call["tool"],
                call["what"] if isinstance(call.get("what"), str) else None)
        for call in (calls if isinstance(calls, list) else ())
        if isinstance(call, dict) and isinstance(call.get("tool"), str))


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
