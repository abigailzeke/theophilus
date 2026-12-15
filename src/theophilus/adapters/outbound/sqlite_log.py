"""The Log port's adapter: the log in a small SQLite database of
Theophilus's own, through the standard library's sqlite3
(docs/theophilus.md, 8.2).

The file and its directory are readable by their owner only, made when
missing; SQLite gives the -wal and -shm files the file's mode. The file
is not encrypted, since a log entry holds no text of the user's. It runs
in WAL mode, so the App can read while the writer writes, with
synchronous NORMAL: a committed batch survives a crash of the process,
and one in flight is lost to a power cut.

  record      Puts the entry on a bounded queue without waiting. On a
              full queue, or once the log is closed, counts it as
              dropped and returns.
  the writer  One thread. It takes an entry, waiting, then everything
              queued up to batch. It refuses an entry that breaks the
              vocabulary (counted, and logged as log · refused); folds a
              debug entry into the row of an identical one begun at most
              fold_span seconds before, counting it there; inserts the
              rest; and commits the batch in one transaction. When the
              count of dropped entries has grown since it last reported,
              it writes log · dropped with how many and since when.
  pruning     At its start and every prune_every seconds: every entry
              older than keep_days by the clock, and the oldest beyond
              most, in chunks of PRUNE_CHUNK rows per transaction, logged
              as log · pruned.
  full disk   The batch is dropped and counted, a rollback SQLite already
              made is tolerated, and the log is pruned at once, the
              oldest rows going when nothing is old enough, so the next
              batch has room. One line goes to standard error when
              writing first fails, and one when it succeeds again.
  damage      Found at open by quick_check, or by a write. The file, its
              -wal and its -shm are set aside as log.db.damaged (and -wal,
              -shm), replacing an earlier damaged copy, and a new file is
              begun. log · reset is written, with one line to standard
              error.
  IDs         An ID is never given twice, nor below one given before. A
              new file's first ID, whether the old one was damaged,
              removed or replaced, is above both the newest ID this
              process gave and the clock's milliseconds times ID_STEP. So
              even after a file that cannot be read, the App's "after"
              finds the new entries.
  no file     A file that cannot be opened makes the log unavailable. It
              is tried again every retry seconds, entries are counted as
              dropped meanwhile, and a read raises LogUnavailable.
  close       Takes no more entries, writes every entry queued, writes
              log · dropped if any were dropped since it last reported,
              checkpoints the WAL and closes the file.
  writer      The writer ends only at close. A first open that fails past
  death       its own catch leaves the log unavailable, and is tried
              again. Should anything end the writer anyway, standard
              error says so, and what was queued and every entry after
              is counted as dropped, so dropped() and main's last line
              report it.

Recording never waits for the writer and never raises. Each read opens a
connection of its own, and raises LogUnavailable when the log cannot be
read. Neither the reads nor the writer's own entries are recorded except
through the writer.

Design: docs/theophilus.md 8.2."""

import json
import os
import queue
import sqlite3
import sys
import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from theophilus.ports.log import (
    LEVELS,
    WORD,
    Entry,
    Kept,
    Level,
    LogUnavailable,
    Page,
    refused,
)

# The log's file, in the directory the deployment gives.
FILE_NAME = "log.db"

# The version of the file's shape.
VERSION = "1"

# Each level as it is stored, least first.
LEVEL_NUMBERS = {"debug": 10, "info": 20, "warning": 30, "error": 40}
NUMBER_LEVELS = {number: level for level, number in LEVEL_NUMBERS.items()}

# Defaults: the queue, the batch, the fold span, the days kept and the
# most entries; the seconds between prunes and between tries to open a log
# that cannot be opened; and the rows one prune transaction deletes.
QUEUE_SIZE = 4096
BATCH = 500
FOLD_SPAN = 600
KEEP_DAYS = 30
MOST = 1_000_000
PRUNE_EVERY = 3600.0
RETRY = 60.0
PRUNE_CHUNK = 5000

# Multiplies the clock's milliseconds for a new file's first ID: more
# entries than the writer can keep in a millisecond. So the first ID is
# above every ID of an earlier log, whose own first was below the clock's
# milliseconds times ID_STEP when it began. Every ID stays below 2 ** 53,
# which JSON readers hold exactly, until the year 2255.
ID_STEP = 1000

# How many distinct debug entries the writer remembers for folding.
FOLDS = 1024

# The most entries a read returns, and a message's read.
READ_LIMIT = 200
MESSAGE_LIMIT = 1001

SCHEMA = """
CREATE TABLE IF NOT EXISTS entries (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  at           INTEGER NOT NULL,
  time         TEXT    NOT NULL,
  level        INTEGER NOT NULL,
  component    TEXT    NOT NULL,
  name         TEXT    NOT NULL,
  message_id   TEXT,
  session      TEXT,
  task         INTEGER,
  duration_ms  INTEGER,
  outcome      TEXT,
  repeated     INTEGER NOT NULL DEFAULT 1,
  last_at      INTEGER,
  fields       TEXT    NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS entries_by_component ON entries(component, id);
CREATE INDEX IF NOT EXISTS entries_by_level ON entries(level, id);
CREATE INDEX IF NOT EXISTS entries_by_message ON entries(message_id, id)
  WHERE message_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS entries_by_at ON entries(at);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""

COLUMNS = ("id, time, level, component, name, message_id, session, task, "
           "duration_ms, outcome, repeated, last_at, fields")

# Ends the writer.
_CLOSE = object()


def _warn(line: str) -> None:
    try:
        print(f"theophilus: log: {line}", file=sys.stderr, flush=True)
    except Exception:
        pass


class SqliteLog:
    """The Log port, with the log in the file at path.

    clock gives the time, an aware datetime, by which entries are pruned
    and the log's own entries stamped. monotonic, a monotonic clock in
    seconds, times the writer's prunes and its tries at the file. warn
    writes one line to standard error, for what the log cannot hold
    itself."""

    def __init__(self, path: Path, *,
                 clock: Callable[[], datetime] =
                 lambda: datetime.now().astimezone(),
                 monotonic: Callable[[], float] = time.monotonic,
                 queue_size: int = QUEUE_SIZE, batch: int = BATCH,
                 fold_span: float = FOLD_SPAN, keep_days: float = KEEP_DAYS,
                 most: int = MOST, prune_every: float = PRUNE_EVERY,
                 retry: float = RETRY,
                 warn: Callable[[str], None] = _warn) -> None:
        self.path = Path(path)
        self.clock = clock
        self.monotonic = monotonic
        self.batch = batch
        self.fold_span = fold_span
        self.keep_days = keep_days
        self.most = most
        self.prune_every = prune_every
        self.retry = retry
        self.warn = warn
        self._queue: queue.Queue = queue.Queue(maxsize=queue_size)
        self._counting = threading.Lock()
        self._dropped = 0
        self._told = 0
        self._since: datetime | None = None
        self._closing = False
        self._dead = False
        self._closed = threading.Event()
        self._files = threading.Lock()
        self._db: sqlite3.Connection | None = None
        self._available = False
        self._failing = False
        self._folds: OrderedDict[tuple, tuple[int, int]] = OrderedDict()
        self._next_prune = 0.0
        self._next_try = 0.0
        # The newest ID this process gave, whichever file it was in.
        self._last_id = 0
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._run, name="log-writer",
                                        daemon=True)
        self._thread.start()
        # Wait briefly for the first open, so a read made at once finds the
        # file. Recording never waits for it.
        self._ready.wait(5)

    # The port.

    def record(self, entry: Entry) -> None:
        if self._closing or self._dead:
            self._count(1)
            return
        try:
            self._queue.put_nowait(entry)
        except queue.Full:
            self._count(1)
        except Exception:
            self._count(1)
        if self._dead:
            # Queued as the writer died: counted with whatever is left.
            self._drain()

    def dropped(self) -> int:
        if self._dead:
            self._drain()
        with self._counting:
            return self._dropped

    def close(self, timeout: float) -> None:
        if self._closing:
            return
        self._closing = True
        if self._dead:
            self._drain()
            return
        try:
            self._queue.put(_CLOSE, timeout=max(0.0, timeout))
        except queue.Full:
            # The writer is stuck: what is queued is lost with the process,
            # and counted.
            self._drain()
            return
        self._thread.join(timeout)
        if not self._thread.is_alive():
            self._drain()

    def idle(self, timeout: float) -> bool:
        """Wait at most timeout seconds until every entry recorded so far is
        written or dropped. Returns whether it is.

        Not part of the port: for tests, which wait on the writer and never
        on the clock."""
        done = self._queue.all_tasks_done
        with done:
            return done.wait_for(lambda: not self._queue.unfinished_tasks,
                                 timeout)

    def read(self, *, before: int | None = None, after: int | None = None,
             level: Level = "info",
             components: frozenset[str] = frozenset(),
             limit: int = 100) -> Page:
        if not isinstance(limit, int) or not 1 <= limit <= READ_LIMIT:
            raise ValueError(f"a limit is from 1 to {READ_LIMIT}")
        if level not in LEVEL_NUMBERS:
            raise ValueError("a level is debug, info, warning or error")
        where, given = ["level >= ?"], [LEVEL_NUMBERS[level]]
        if components:
            where.append(f"component IN ({', '.join('?' * len(components))})")
            given += sorted(components)
        if before is not None:
            where.append("id < ?")
            given.append(before)
        if after is not None:
            where.append("id > ?")
            given.append(after)
        with self._reading() as db:
            rows = db.execute(
                f"SELECT {COLUMNS} FROM entries WHERE {' AND '.join(where)} "
                f"ORDER BY id DESC LIMIT ?", (*given, limit + 1)).fetchall()
            first = db.execute(
                "SELECT time FROM entries ORDER BY at LIMIT 1").fetchone()
        kept = tuple(_kept(row) for row in rows[:limit])
        return Page(kept, kept[-1].id if len(rows) > limit else None,
                    datetime.fromisoformat(first[0]) if first else None)

    def read_message(self, message_id: str,
                     limit: int = 1000) -> tuple[Kept, ...]:
        if not isinstance(limit, int) or not 1 <= limit <= MESSAGE_LIMIT:
            raise ValueError(f"a limit is from 1 to {MESSAGE_LIMIT:,}")
        with self._reading() as db:
            rows = db.execute(
                f"SELECT {COLUMNS} FROM entries WHERE message_id = ? "
                f"ORDER BY id DESC LIMIT ?", (message_id, limit)).fetchall()
        return tuple(_kept(row) for row in reversed(rows))

    # The reads.

    def _reading(self) -> "_Reading":
        return _Reading(self)

    # The count of entries dropped.

    def _count(self, many: int) -> None:
        if many <= 0:
            return
        with self._counting:
            if self._dropped == self._told:
                self._since = self._now()
            self._dropped += many

    # The writer.

    def _run(self) -> None:
        """The writer thread. It ends only at close; if anything ends it
        anyway, what was queued and every entry after is counted as
        dropped, and standard error says so."""
        try:
            try:
                self._open()
            except Exception as error:
                self._unopened(error)
            finally:
                self._ready.set()
            ending = False
            while not ending:
                ending = self._take()
            self._finish()
        except BaseException as error:
            self._dead = True
            self.warn(f"the log's writer stopped: {type(error).__name__}; "
                      f"every entry from now on is counted, and none is "
                      f"kept")
            self._drain()
            self._ready.set()

    def _take(self) -> bool:
        """Take a batch, waiting for its first entry, write it and do what is
        due. Returns whether the log is closing."""
        try:
            first = self._queue.get(timeout=self._tick())
        except queue.Empty:
            first = None
        taken = 0 if first is None else 1
        batch: list[Entry] = []
        ending = first is _CLOSE
        if first is not None and not ending:
            batch.append(first)
        while len(batch) < self.batch or ending:
            try:
                more = self._queue.get_nowait()
            except queue.Empty:
                break
            taken += 1
            if more is _CLOSE:
                ending = True
                continue
            batch.append(more)
        try:
            self._turn(batch)
        except Exception:
            self._count(len(batch))
        finally:
            for _ in range(taken):
                self._queue.task_done()
        return ending

    def _drain(self) -> None:
        """Count every entry still queued as dropped, once the writer has
        stopped."""
        many = 0
        while True:
            try:
                taken = self._queue.get_nowait()
            except queue.Empty:
                break
            self._queue.task_done()
            if taken is not _CLOSE:
                many += 1
        self._count(many)

    def _unopened(self, error: BaseException) -> None:
        """Handle a first open that failed past its own catch: the log is
        unavailable until the next try."""
        if not self._failing:
            self.warn(f"the log cannot be opened: {type(error).__name__}; "
                      f"its entries are counted, and it is tried again "
                      f"every {self.retry:g} seconds")
        self._available = False
        self._failing = True

    def _tick(self) -> float:
        """Return how long the writer may wait for an entry before a prune
        or a try at the file is due."""
        due = self._next_prune if self._available else self._next_try
        return min(1.0, max(0.01, due - self.monotonic()))

    def _turn(self, batch: list[Entry]) -> None:
        """Write a batch, then do what is due: a try at the file, a prune,
        and reporting the dropped count."""
        now = self.monotonic()
        if not self._available and now >= self._next_try:
            self._open()
        if not self._available:
            self._count(len(batch))
            return
        if batch:
            self._write(batch)
        if self._available and self.monotonic() >= self._next_prune:
            self._prune()
        if self._available:
            self._tell()

    def _open(self, damaged: bool = False) -> None:
        """Open the file, making it and its directory when missing.

        Sets aside a damaged file and begins a new one, then prunes. When
        the file cannot be opened, the log is unavailable until the next
        try. damaged means a write already found the file damaged and set
        it aside."""
        self._next_try = self.monotonic() + self.retry
        set_aside = damaged
        try:
            db = self._connect()
            try:
                found = db.execute("PRAGMA quick_check").fetchone()
                damaged = damaged or found is None or found[0] != "ok"
            except sqlite3.OperationalError:
                db.close()
                raise
            except sqlite3.DatabaseError:
                damaged = True
            if damaged and not set_aside:
                db.close()
                self._set_aside()
                db = self._connect()
            self._prepare(db)
            (seeded,) = db.execute(
                "SELECT count(*) FROM sqlite_sequence "
                "WHERE name = 'entries'").fetchone()
            if damaged or not seeded:
                self._seed(db)
        except (OSError, sqlite3.Error) as error:
            if self._available or not self._failing:
                self.warn(f"the log cannot be opened: {type(error).__name__}"
                          f"; its entries are counted, and it is tried again "
                          f"every {self.retry:g} seconds")
            self._available = False
            self._failing = True
            return
        with self._files:
            self._db = db
            self._available = True
        self._failing = False
        if damaged:
            self.warn("the log was damaged, and was set aside as "
                      f"{FILE_NAME}.damaged; a new log is begun")
            self._own("reset", "error", {"reason": "damaged"})
        try:
            (given,) = db.execute(
                "SELECT coalesce(max(seq), 0) FROM sqlite_sequence "
                "WHERE name = 'entries'").fetchone()
            self._last_id = max(self._last_id, given)
            kept, oldest = db.execute(
                "SELECT count(*), (SELECT time FROM entries ORDER BY at "
                "LIMIT 1) FROM entries").fetchone()
        except sqlite3.Error:
            kept = oldest = None
        self._own("opened", "info", {"kept": kept, "oldest": oldest})
        self._prune()

    def _connect(self) -> sqlite3.Connection:
        directory = self.path.parent
        if not directory.exists():
            directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not self.path.exists():
            descriptor = os.open(self.path, os.O_RDWR | os.O_CREAT |
                                 os.O_CLOEXEC, 0o600)
            os.close(descriptor)
        return sqlite3.connect(self.path, timeout=5, isolation_level=None,
                               check_same_thread=False)

    def _prepare(self, db: sqlite3.Connection) -> None:
        db.execute("PRAGMA journal_mode = WAL")
        db.execute("PRAGMA synchronous = NORMAL")
        db.executescript(SCHEMA)
        db.execute("INSERT OR IGNORE INTO meta (key, value) VALUES "
                   "('version', ?)", (VERSION,))

    def _seed(self, db: sqlite3.Connection) -> None:
        """Make a restarted log's first ID one above every ID given before:
        above the newest this process gave, and above the clock's
        milliseconds times ID_STEP."""
        floor = round(self._now().timestamp() * 1000) * ID_STEP
        seed = max(self._last_id, floor)
        db.execute("DELETE FROM sqlite_sequence WHERE name = 'entries'")
        db.execute("INSERT INTO sqlite_sequence (name, seq) "
                   "VALUES ('entries', ?)", (seed,))

    def _set_aside(self) -> None:
        """Move the damaged file, its -wal and its -shm aside, replacing an
        earlier damaged copy."""
        with self._files:
            for suffix in ("", "-wal", "-shm"):
                source = Path(f"{self.path}{suffix}")
                if source.exists():
                    os.replace(source,
                               Path(f"{self.path}.damaged{suffix}"))
            self._folds.clear()

    def _write(self, batch: list[Entry]) -> None:
        """Write a batch in one transaction: refused entries counted and
        logged, debug repeats folded, the rest inserted."""
        db = self._db
        refusals: list[str | None] = []
        try:
            db.execute("BEGIN")
            for entry in batch:
                if refused(entry) is not None:
                    refusals.append(entry.name if isinstance(entry, Entry)
                                    else None)
                    continue
                self._put(db, entry)
            db.execute("COMMIT")
        except sqlite3.Error as error:
            self._failed_write(error, len(batch) - len(refusals))
            self._count(len(refusals))
            return
        if self._failing:
            self._failing = False
            self.warn("the log is written again")
        if refusals:
            self._count(len(refusals))
            for name in refusals:
                self._own("refused", "warning",
                          {"name": name if isinstance(name, str) and
                           WORD.fullmatch(name) else None})

    def _put(self, db: sqlite3.Connection, entry: Entry) -> None:
        at = round(entry.time.timestamp() * 1000)
        fields = json.dumps({name: value for name, value in
                             entry.fields.items() if value is not None},
                            sort_keys=True, separators=(",", ":"))
        level = LEVEL_NUMBERS[entry.level]
        if entry.level == "debug":
            key = (entry.component, entry.name, level, entry.outcome,
                   entry.message_id, entry.session, entry.task, fields)
            held = self._folds.get(key)
            if held is not None and at - held[1] <= self.fold_span * 1000 \
                    and at >= held[1]:
                done = db.execute(
                    "UPDATE entries SET repeated = repeated + 1, "
                    "last_at = ? WHERE id = ?", (at, held[0]))
                if done.rowcount == 1:
                    self._folds.move_to_end(key)
                    return
        done = db.execute(
            "INSERT INTO entries (at, time, level, component, name, "
            "message_id, session, task, duration_ms, outcome, fields) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (at, entry.time.isoformat(timespec="milliseconds"), level,
             entry.component, entry.name, entry.message_id, entry.session,
             entry.task, entry.duration_ms, entry.outcome, fields))
        self._last_id = max(self._last_id, done.lastrowid or 0)
        if entry.level == "debug":
            self._folds[key] = (done.lastrowid, at)
            self._folds.move_to_end(key)
            while len(self._folds) > FOLDS:
                self._folds.popitem(last=False)

    def _failed_write(self, error: sqlite3.Error, many: int) -> None:
        """Handle a batch that could not be written: drop and count it; on a
        full disk, prune for room; on damage, set the file aside and begin
        again."""
        try:
            if self._db is not None and self._db.in_transaction:
                self._db.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        self._count(many)
        if not self._failing:
            self._failing = True
            self.warn(f"the log cannot be written: {type(error).__name__}; "
                      f"its entries are counted")
        if _full(error):
            if not self._prune():
                self._make_room()
        elif isinstance(error, sqlite3.DatabaseError) and \
                not isinstance(error, sqlite3.OperationalError):
            self._reset()

    def _reset(self) -> None:
        """Set the damaged file aside and begin a new one."""
        with self._files:
            db, self._db, self._available = self._db, None, False
        try:
            if db is not None:
                db.close()
        except sqlite3.Error:
            pass
        try:
            self._set_aside()
        except OSError:
            pass
        self._next_try = 0.0
        self._open(damaged=True)

    def _prune(self) -> int:
        """Delete every entry older than keep_days by the clock, and the
        oldest beyond most, in chunks. Returns how many were deleted."""
        self._next_prune = self.monotonic() + self.prune_every
        db = self._db
        older = self._now() - timedelta(days=self.keep_days)
        deleted = 0
        try:
            limit = round(older.timestamp() * 1000)
            while True:
                done = db.execute(
                    "DELETE FROM entries WHERE id IN (SELECT id FROM entries "
                    "WHERE at < ? ORDER BY id LIMIT ?)", (limit, PRUNE_CHUNK))
                deleted += done.rowcount
                if done.rowcount < PRUNE_CHUNK:
                    break
            (count,) = db.execute("SELECT count(*) FROM entries").fetchone()
            while count > self.most:
                done = db.execute(
                    "DELETE FROM entries WHERE id IN (SELECT id FROM entries "
                    "ORDER BY id LIMIT ?)",
                    (min(PRUNE_CHUNK, count - self.most),))
                if done.rowcount <= 0:
                    break
                deleted += done.rowcount
                count -= done.rowcount
        except sqlite3.Error:
            return deleted
        if deleted:
            self._own("pruned", "debug",
                      {"deleted": deleted,
                       "older_than": older.isoformat(timespec="milliseconds")})
        return deleted

    def _make_room(self) -> None:
        """On a full disk with nothing old enough to prune, delete a batch's
        worth of the oldest rows, so the next batch has room."""
        try:
            self._db.execute(
                "DELETE FROM entries WHERE id IN (SELECT id FROM entries "
                "ORDER BY id LIMIT ?)", (self.batch,))
        except sqlite3.Error:
            pass

    def _tell(self) -> None:
        """Write log · dropped when entries were dropped since it last
        reported."""
        with self._counting:
            many = self._dropped - self._told
            since = self._since
        if many <= 0:
            return
        if self._own("dropped", "warning", {
                "count": many,
                "since": since.isoformat(timespec="milliseconds")
                if since is not None else None}):
            with self._counting:
                self._told += many

    def _own(self, name: str, level: str, fields: dict[str, Any]) -> bool:
        """Write one of the log's own entries at once. Returns whether it was
        kept."""
        db = self._db
        if db is None:
            return False
        entry = Entry(self._now(), "log", name, level,  # type: ignore[arg-type]
                      fields={key: value for key, value in fields.items()
                              if value is not None})
        try:
            db.execute("BEGIN")
            self._put(db, entry)
            db.execute("COMMIT")
        except sqlite3.Error:
            try:
                if db.in_transaction:
                    db.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            return False
        return True

    def _finish(self) -> None:
        """At close: report the count, checkpoint the WAL, close the file."""
        if self._available:
            self._tell()
        with self._files:
            db, self._db, self._available = self._db, None, False
        if db is not None:
            try:
                db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            except sqlite3.Error:
                pass
            try:
                db.close()
            except sqlite3.Error:
                pass
        self._closed.set()

    def _now(self) -> datetime:
        try:
            now = self.clock()
            return now if now.utcoffset() is not None else now.astimezone()
        except Exception:
            return datetime.now().astimezone()


class _Reading:
    """A connection of one read's own. Raises LogUnavailable when the log
    cannot be read."""

    def __init__(self, log: SqliteLog) -> None:
        self.log = log
        self.db: sqlite3.Connection | None = None

    def __enter__(self) -> sqlite3.Connection:
        with self.log._files:
            if not self.log._available:
                raise LogUnavailable("the log cannot be opened")
            try:
                self.db = sqlite3.connect(self.log.path, timeout=5,
                                          check_same_thread=False)
                self.db.execute("PRAGMA query_only = 1")
            except sqlite3.Error as error:
                raise LogUnavailable("the log cannot be read") from error
        return self.db

    def __exit__(self, kind: Any, error: Any, trace: Any) -> bool:
        if self.db is not None:
            try:
                self.db.close()
            except sqlite3.Error:
                pass
        if isinstance(error, sqlite3.Error):
            raise LogUnavailable("the log cannot be read") from error
        return False


def _kept(row: tuple) -> Kept:
    (ident, written, level, component, name, message_id, session, task,
     duration, outcome, repeated, last_at, fields) = row
    return Kept(ident, Entry(
        time=datetime.fromisoformat(written), component=component, name=name,
        level=NUMBER_LEVELS.get(level, LEVELS[0]), message_id=message_id,
        session=session, task=task, duration_ms=duration, outcome=outcome,
        fields=json.loads(fields)), repeated,
        None if last_at is None else
        datetime.fromtimestamp(last_at / 1000).astimezone())


def _full(error: sqlite3.Error) -> bool:
    """Whether SQLite said the disk or the database is full."""
    code = getattr(error, "sqlite_errorcode", None)
    if code is not None:
        return code & 0xFF == sqlite3.SQLITE_FULL
    return "full" in str(error)
