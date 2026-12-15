"""The log in its file: the vocabulary an entry is held to, and the writer,
with a store that hangs, a disk that is full, a file that is damaged and
one that cannot be opened, thirty days kept by a clock given to it, the
folding of repeats, and the stop. In each, recording never waits and never
raises, and the action it reports goes on (docs/theophilus.md, 8.2)."""

import os
import sqlite3
import threading
import time
from datetime import datetime, timedelta, timezone

import pytest

from fakes import FakeLog, FakeMemory
from log_support import eventually
from theophilus.adapters.outbound.sqlite_log import SqliteLog
from theophilus.ports.log import Entry, LogUnavailable, refused
from theophilus.recording import TABLES, Recorded, Recorder

ZONE = timezone(timedelta(hours=8))
NOW = datetime(2026, 12, 11, 14, 13, 5, 123000, tzinfo=ZONE)


class Clock:
    """A clock given to the log: the time, and seconds that only go
    forward, each moved by the test."""

    def __init__(self, now=NOW):
        self.now = now
        self.seconds = 1000.0

    def __call__(self):
        return self.now

    def monotonic(self):
        return self.seconds


def entry(name="tool_called", level="info", at=NOW, **fields):
    return Entry(at, "agent", name, level, fields=fields)


def opened(path, clock=None, **given):
    clock = clock or Clock()
    return SqliteLog(path, clock=clock, monotonic=clock.monotonic,
                     warn=lambda line: None, **given)


def rows(path):
    """Every row of the log's file, oldest first, read apart from it."""
    with sqlite3.connect(path) as db:
        return db.execute("SELECT component, name, repeated, fields "
                          "FROM entries ORDER BY id").fetchall()


def named(path, component, name):
    return [row for row in rows(path) if row[:2] == (component, name)]


def settled(log):
    """Waits until the writer has written or dropped every entry recorded
    so far: on the writer itself, never on the clock."""
    assert log.idle(5)


def proxied(log):
    """A call across the Memory port, recorded into log."""
    return Recorded(FakeMemory(), "chat_turn", Recorder(log),
                    TABLES["memory"])


# The vocabulary.


@pytest.mark.parametrize("bad, why", [
    (entry(secret="SENTINEL"), "a field outside the vocabulary"),
    (entry(rows="12"), "the field rows not of its kind, int"),
    (entry(rows=True), "the field rows not of its kind, int"),
    (entry(created=1), "the field created not of its kind, bool"),
    (entry(kind="two words"), "the field kind not of its kind, word"),
    (entry(path="/w/" + "a" * 500), "the field path not of its kind, "
                                    "text:500"),
    (entry(command="echo \ud800"), "the field command not of its kind, "
                                   "text:8000"),
    (entry(oldest="2026-12-11T14:13:05"), "the field oldest not of its kind, "
                                          "time"),
    (Entry(NOW.replace(tzinfo=None), "agent", "tool_called"),
     "a time with no UTC offset"),
    (Entry(NOW, "someone", "tool_called"),
     "a component that is not one of the parts"),
    (Entry(NOW, "agent", "tool called"), "a name that is not a word"),
    (Entry(NOW, "agent", "tool_called", "loud"),
     "a level that is not one of the levels"),
    (Entry(NOW, "agent", "tool_called", message_id="m" * 201),
     "a message ID that no message or session can have"),
], ids=["outside", "int as text", "int as flag", "flag as int", "word",
        "too long", "half a pair", "time with no offset", "naive time",
        "component", "name", "level", "message ID"])
def test_an_entry_that_breaks_the_rule_is_refused_counted_and_told(
        tmp_path, bad, why):
    assert refused(bad) == why
    fake = FakeLog()
    fake.record(bad)
    assert (fake.entries, fake.refused, fake.dropped()) == \
        ([], [(bad, why)], 1)
    log = opened(tmp_path / "log.db")
    log.record(bad)
    log.record(entry(rows=3))
    settled(log)
    log.close(2)
    assert log.dropped() == 1
    assert named(tmp_path / "log.db", "agent", "tool_called") == \
        [("agent", "tool_called", 1, '{"rows":3}')]
    [told] = named(tmp_path / "log.db", "log", "refused")
    assert "SENTINEL" not in repr(rows(tmp_path / "log.db"))
    assert told[3] == ('{"name":"tool_called"}' if bad.name == "tool_called"
                       else "{}")


def test_an_entry_of_the_vocabulary_is_kept_whole(tmp_path):
    log = opened(tmp_path / "log.db")
    log.record(Entry(NOW, "agent", "tool_called", "info", message_id="m-1",
                     session="s-1", task=None, duration_ms=12, outcome="ok",
                     fields={"tool": "Bash", "command": "git status",
                             "background": False, "call": "toolu_1"}))
    settled(log)
    [kept] = log.read_message("m-1")
    log.close(2)
    assert kept.entry == Entry(NOW, "agent", "tool_called", "info", "m-1",
                               "s-1", None, 12, "ok",
                               {"tool": "Bash", "command": "git status",
                                "background": False, "call": "toolu_1"})


# The file.


def test_the_file_and_its_directory_are_readable_by_their_owner_alone(
        tmp_path):
    log = opened(tmp_path / "made" / "log.db")
    log.record(entry())
    settled(log)
    assert os.stat(tmp_path / "made").st_mode & 0o777 == 0o700
    assert os.stat(tmp_path / "made" / "log.db").st_mode & 0o777 == 0o600
    assert os.path.exists(tmp_path / "made" / "log.db-wal")
    assert os.stat(tmp_path / "made" / "log.db-wal").st_mode & 0o777 == 0o600
    with sqlite3.connect(tmp_path / "made" / "log.db") as db:
        assert db.execute("PRAGMA journal_mode").fetchone() == ("wal",)
    log.close(2)
    assert named(tmp_path / "made" / "log.db", "log", "opened")


# A store that hangs.


def test_a_store_that_hangs_never_holds_the_action_and_the_drops_are_told(
        tmp_path):
    log = opened(tmp_path / "log.db", queue_size=4)
    settled(log)
    holder = sqlite3.connect(tmp_path / "log.db", isolation_level=None,
                             timeout=5)
    holder.execute("BEGIN IMMEDIATE")
    memory = proxied(log)
    try:
        began = time.monotonic()
        for _ in range(200):
            assert memory.open_session() is None
        assert time.monotonic() - began < 1
        assert log.dropped() >= 190
    finally:
        holder.execute("ROLLBACK")
        holder.close()
    dropped = log.dropped()
    told = eventually(lambda: named(tmp_path / "log.db", "log", "dropped"))
    log.close(2)
    assert f'"count":{dropped}' in told[0][3]
    # The calls kept are counted whole: identical reads fold into one row.
    assert sum(row[2] for row in named(tmp_path / "log.db", "chat_turn",
                                       "memory.open_session")) == \
        200 - dropped


# A disk that is full.


class Hooked(SqliteLog):
    """The log, with hook, when it is set, run once on the writer's own
    thread at its next turn, so that a test reaches the writer's file as
    the writer does."""

    hook = None

    def _turn(self, batch):
        hook, self.hook = self.hook, None
        if hook is not None:
            hook()
        super()._turn(batch)

    def on_writer(self, hook):
        self.hook = hook
        assert eventually(lambda: self.hook is None)


def hooked(path, clock=None, **given):
    clock = clock or Clock()
    return Hooked(path, clock=clock, monotonic=clock.monotonic,
                  warn=lambda line: None, **given)


def fill(log):
    """A full disk, stood in for by a file that may not grow."""
    (pages,) = log._db.execute("PRAGMA page_count").fetchone()
    log._db.execute(f"PRAGMA max_page_count = {pages}")


def test_a_full_disk_drops_the_batch_keeps_the_file_and_makes_room(
        tmp_path):
    log = hooked(tmp_path / "log.db")
    old = NOW - timedelta(days=40)
    for _ in range(400):
        log.record(entry(at=old, path="/x" * 200))
    settled(log)
    log.on_writer(lambda: fill(log))
    memory = proxied(log)
    for _ in range(500):
        log.record(entry(path="/y" * 240))
    assert memory.open_session() is None
    settled(log)
    dropped = log.dropped()
    assert 0 < dropped <= 501
    log.record(entry("model_call"))
    assert eventually(lambda: named(tmp_path / "log.db", "agent",
                                    "model_call"))
    [told] = eventually(lambda: named(tmp_path / "log.db", "log", "dropped"))
    assert f'"count":{dropped}' in told[3]
    with sqlite3.connect(tmp_path / "log.db") as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
    log.close(2)


def test_a_rollback_that_sqlite_has_made_already_is_tolerated(tmp_path):
    log = hooked(tmp_path / "log.db")
    settled(log)
    log.on_writer(lambda: log._failed_write(
        sqlite3.OperationalError("database or disk is full"), 3))
    assert log.dropped() == 3
    log.record(entry())
    assert eventually(lambda: named(tmp_path / "log.db", "agent",
                                    "tool_called"))
    log.close(2)


# A file that is damaged.


@pytest.mark.parametrize("where", ["header", "middle"])
def test_a_damaged_file_is_set_aside_and_begun_again(tmp_path, where):
    path = tmp_path / "log.db"
    log = opened(path)
    for number in range(3000):
        log.record(entry(path=f"/w/{number}" * 20))
    settled(log)
    log.close(2)
    size = os.path.getsize(path)
    with open(path, "r+b") as file:
        file.seek(0 if where == "header" else size // 2)
        file.write(b"\xa5" * 8192)
    log = opened(path)
    memory = proxied(log)
    assert memory.open_session() is None
    settled(log)
    log.close(2)
    assert os.path.exists(f"{path}.damaged")
    assert [row[:2] for row in rows(path)][:3] == [
        ("log", "reset"), ("log", "opened"), ("chat_turn",
                                              "memory.open_session")]
    assert rows(path)[0][3] == '{"reason":"damaged"}'


# A file that cannot be opened.


def test_a_file_that_cannot_be_opened_counts_every_entry_and_reads_refuse(
        tmp_path):
    (tmp_path / "a file").write_text("not a folder")
    log = opened(tmp_path / "a file" / "log.db")
    memory = proxied(log)
    assert memory.open_session() is None
    log.record(entry())
    settled(log)
    assert log.dropped() == 2
    with pytest.raises(LogUnavailable):
        log.read()
    with pytest.raises(LogUnavailable):
        log.read_message("m-1")
    log.close(2)


def test_a_file_that_comes_back_is_opened_at_the_next_try(tmp_path):
    clock = Clock()
    (tmp_path / "later").write_text("not yet a folder")
    log = opened(tmp_path / "later" / "log.db", clock, retry=60)
    log.record(entry())
    settled(log)
    (tmp_path / "later").unlink()
    clock.seconds += 61
    log.record(entry("model_call"))
    assert eventually(lambda: (tmp_path / "later" / "log.db").exists())
    settled(log)
    names = [kept.entry.name for kept in log.read(level="debug").entries]
    log.close(2)
    assert names == ["dropped", "model_call", "opened"]
    assert '"count":1' in named(tmp_path / "later" / "log.db", "log",
                                "dropped")[0][3]


# Thirty days, by the clock given.


def test_what_is_older_than_thirty_days_is_pruned_at_the_hour(tmp_path):
    clock = Clock()
    log = opened(tmp_path / "log.db", clock)
    log.record(entry("model_call", at=NOW - timedelta(days=31)))
    log.record(entry("model_call", at=NOW - timedelta(days=29)))
    settled(log)
    assert len(named(tmp_path / "log.db", "agent", "model_call")) == 2
    clock.seconds += 3601
    assert eventually(lambda: len(named(tmp_path / "log.db", "agent",
                                        "model_call")) == 1)
    [pruned] = eventually(lambda: named(tmp_path / "log.db", "log",
                                        "pruned"))
    log.close(2)
    assert '"deleted":1' in pruned[3]


def test_the_oldest_beyond_the_cap_are_pruned(tmp_path):
    clock = Clock()
    log = opened(tmp_path / "log.db", clock, most=10)
    for number in range(30):
        log.record(entry("model_call", turns=number))
    settled(log)
    clock.seconds += 3601
    log.record(entry("model_call", turns=99))
    # The cap, and the prune's own entry, written after it.
    assert eventually(lambda: len(rows(tmp_path / "log.db")) <= 11 and
                      named(tmp_path / "log.db", "log", "pruned"))
    log.close(2)
    kept = [row[3] for row in named(tmp_path / "log.db", "agent",
                                    "model_call")]
    assert kept[-1] == '{"turns":99}' and '{"turns":0}' not in kept


def test_a_debug_repeat_within_ten_minutes_is_folded_and_one_after_is_not(
        tmp_path):
    log = opened(tmp_path / "log.db")
    poll = dict(method="GET", route="/api/permissions", status=200)
    for minute in (0, 1, 9):
        log.record(Entry(NOW + timedelta(minutes=minute), "api_server",
                         "request", "debug", fields=poll))
    log.record(Entry(NOW + timedelta(minutes=11), "api_server", "request",
                     "debug", fields=poll))
    log.record(Entry(NOW, "api_server", "request", "info",
                     fields={**poll, "method": "PUT"}))
    log.record(Entry(NOW, "api_server", "request", "info",
                     fields={**poll, "method": "PUT"}))
    settled(log)
    page = log.read(level="debug", components=frozenset({"api_server"}))
    log.close(2)
    assert [(kept.repeated, kept.entry.level) for kept in page.entries] == \
        [(1, "info"), (1, "info"), (1, "debug"), (3, "debug")]
    assert page.entries[-1].last == NOW + timedelta(minutes=9)


# The stop.


def test_a_close_keeps_every_entry_queued_and_counts_those_after(tmp_path):
    log = opened(tmp_path / "log.db")
    for number in range(2000):
        log.record(entry("model_call", turns=number))
    log.close(5)
    assert len(named(tmp_path / "log.db", "agent", "model_call")) == 2000
    assert log.dropped() == 0
    log.record(entry())
    log.record(entry())
    assert log.dropped() == 2
    assert not os.path.exists(f"{tmp_path / 'log.db'}-wal") or \
        os.path.getsize(f"{tmp_path / 'log.db'}-wal") == 0
    log.close(1)


def test_record_never_raises_whatever_it_is_given(tmp_path):
    log = opened(tmp_path / "log.db")
    log.record("not an entry")
    log.record(None)
    settled(log)
    log.close(2)
    assert log.dropped() == 2


def test_two_threads_record_at_once_and_every_entry_is_kept(tmp_path):
    log = opened(tmp_path / "log.db")

    def recording():
        for number in range(500):
            log.record(entry("model_call", turns=number))

    threads = [threading.Thread(target=recording) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    log.close(5)
    assert len(named(tmp_path / "log.db", "agent", "model_call")) == 2000


# An ID is never given twice, nor one below an ID given before.


def test_a_log_begun_again_after_a_damaged_header_gives_higher_ids(tmp_path):
    path = tmp_path / "log.db"
    log = opened(path)
    for number in range(50):
        log.record(entry("model_call", turns=number))
    settled(log)
    newest = log.read(level="debug").entries[0].id
    log.close(2)
    with open(path, "r+b") as file:
        file.write(b"\x00" * 4096)
    # A minute later, by the clock: the new file's IDs begin above it.
    log = opened(path, Clock(NOW + timedelta(minutes=1)))
    log.record(entry("model_call", turns=99))
    settled(log)
    page = log.read(level="debug", after=newest)
    log.close(2)
    assert [kept.entry.name for kept in page.entries] == \
        ["model_call", "opened", "reset"]
    assert min(kept.id for kept in page.entries) > newest
    assert max(kept.id for kept in page.entries) < 2 ** 53


def test_a_log_begun_again_by_a_write_gives_higher_ids_whatever_the_clock(
        tmp_path):
    # A clock long before any ID was given: the newest ID given wins.
    clock = Clock(datetime(1970, 1, 1, 0, 0, 1, tzinfo=timezone.utc))
    log = hooked(tmp_path / "log.db", clock)
    for number in range(20):
        log.record(entry("model_call", turns=number))
    settled(log)
    newest = log.read(level="debug").entries[0].id
    log.on_writer(lambda: log._failed_write(
        sqlite3.DatabaseError("database disk image is malformed"), 1))
    log.record(entry("model_call", turns=99))
    settled(log)
    page = log.read(level="debug", after=newest)
    log.close(2)
    assert os.path.exists(f"{tmp_path / 'log.db'}.damaged")
    assert [kept.entry.name for kept in page.entries][-2:] == \
        ["opened", "reset"]
    assert {"turns": 99} in [kept.entry.fields for kept in page.entries]
    assert min(kept.id for kept in page.entries) > newest


def test_the_oldest_time_is_the_logs_whatever_the_filters(tmp_path):
    log = opened(tmp_path / "log.db")
    log.record(entry("model_call", at=NOW + timedelta(days=1)))
    log.record(entry("model_call", at=NOW - timedelta(days=2)))
    log.record(Entry(NOW, "api_server", "request", "warning",
                     fields={"status": 404}))
    settled(log)
    page = log.read(level="error", components=frozenset({"api_server"}))
    log.close(2)
    assert page.entries == () and page.oldest == NOW - timedelta(days=2)


def test_every_new_file_begins_its_ids_from_the_clock(tmp_path):
    path = tmp_path / "log.db"
    log = opened(path)
    log.record(entry("model_call"))
    settled(log)
    first = log.read(level="debug").entries
    log.close(2)
    floor = round(NOW.timestamp() * 1000) * 1000
    assert min(kept.id for kept in first) > floor
    # The file removed, as by hand, and a new one begun a minute later.
    for suffix in ("", "-wal", "-shm"):
        if os.path.exists(f"{path}{suffix}"):
            os.unlink(f"{path}{suffix}")
    log = opened(path, Clock(NOW + timedelta(minutes=1)))
    log.record(entry("model_call"))
    settled(log)
    second = log.read(level="debug").entries
    log.close(2)
    assert min(kept.id for kept in second) > max(kept.id for kept in first)
    assert max(kept.id for kept in second) < 2 ** 53


def test_a_writer_whose_first_open_fails_lives_on_and_counts(tmp_path):
    said = []

    class Failing(SqliteLog):
        def _open(self, damaged=False):
            raise RuntimeError("SENTINEL the first open fails")

    log = Failing(tmp_path / "log.db", warn=said.append)
    memory = proxied(log)
    assert memory.open_session() is None
    for _ in range(9):
        log.record(entry())
    assert log.idle(5)
    assert log._thread.is_alive()
    assert log.dropped() == 10
    log.close(1)
    assert said and "RuntimeError" in said[0] and "SENTINEL" not in said[0]


def test_a_writer_that_dies_is_said_and_what_it_leaves_is_counted(tmp_path):
    said = []
    gate = threading.Event()

    class Dying(SqliteLog):
        def _take(self):
            gate.wait(5)
            raise SystemExit("SENTINEL")

    log = Dying(tmp_path / "log.db", warn=said.append)
    for _ in range(5):
        log.record(entry())
    gate.set()
    log._thread.join(5)
    assert not log._thread.is_alive()
    assert log.dropped() == 5
    for _ in range(3):
        log.record(entry())
    assert log.dropped() == 8
    log.close(1)
    assert log.dropped() == 8
    assert any("writer stopped: SystemExit" in line for line in said)
    assert not any("SENTINEL" in line for line in said)
