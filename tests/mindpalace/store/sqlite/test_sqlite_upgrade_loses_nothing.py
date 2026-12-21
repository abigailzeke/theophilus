"""The upgrades of versions 3 and 4 to 5, attacked as the migration of
someone's only copy of her memory.

A process killed at every point of the upgrade leaves the file at its
version with everything it held, and the next opening upgrades it;
processes that open one earlier file at once each open it, and it is
upgraded once; a file another process holds locked past the busy timeout
is refused and left at its version, and opens once the lock is gone; a
read-only file is refused and left byte for byte as it was; a version it
does not know is refused byte for byte; and a file holding whole, failed
and pending consolidations, with their tasks, entities, episodes and
events, keeps every row through the upgrade."""

import hashlib
import os
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import pytest
from consolidation_runner import consolidate, record
from session_fixtures import S1, S2, S3
from test_sqlite_upgrade import at_version

import mindpalace
from mindpalace import MindPalace
from mindpalace.errors import MindPalaceError
from mindpalace.store.sqlite import SqliteStore, driver, schema

SOURCE = str(Path(mindpalace.__file__).resolve().parents[1])


def real_version(directory, key, version):
    """The version-3 or version-4 file of test_sqlite_upgrade, in the
    write-ahead log mode that every file Mind Palace has opened is in: the
    fixture's own is in SQLite's default rollback journal, which no real
    memory is."""
    at_version(directory, key, version)
    raw = driver.connect(directory / "palace.db", key)
    try:
        assert raw.execute("PRAGMA journal_mode = WAL").fetchall() == [
            ("wal",)]
    finally:
        raw.close()


def real_version_3(directory, key):
    real_version(directory, key, 3)


def real_version_4(directory, key):
    real_version(directory, key, 4)


def digest(directory):
    """Every file of the directory, by name, with its bytes' digest."""
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(Path(directory).iterdir())}


def raw_state(directory, key):
    raw = driver.connect(Path(directory) / "palace.db", key)
    try:
        version = raw.execute("PRAGMA user_version").fetchone()[0]
        columns = [row[1] for row in raw.execute(
            "PRAGMA table_xinfo(consolidations)")]
        rows = raw.execute("SELECT session, begun FROM consolidations "
                           "ORDER BY id").fetchall()
        messages = raw.execute("SELECT count(*) FROM messages").fetchone()[0]
        integrity = raw.execute("PRAGMA integrity_check").fetchall()
        # The attachments' table, index and triggers, as it holds them.
        attachments = raw.execute(
            "SELECT count(*) FROM sqlite_master WHERE tbl_name = "
            "'attachments' AND name NOT LIKE 'sqlite%'").fetchone()[0]
    finally:
        raw.close()
    return version, columns, rows, messages, integrity, attachments


# A process that opens the store and is killed with os._exit, as by a
# power cut or SIGKILL, just after the statement named has run, or just
# before, for COMMIT.
KILLER = textwrap.dedent("""
    import os, sys
    from mindpalace.store.sqlite import SqliteStore, driver
    directory, key, point = sys.argv[1], sys.argv[2], sys.argv[3]
    connect = driver.connect

    class Killing:
        def __init__(self, connection):
            self._connection = connection
        def __getattr__(self, name):
            return getattr(self._connection, name)
        def execute(self, sql, *args):
            if point == "before commit" and sql.strip() == "COMMIT":
                os._exit(9)
            done = self._connection.execute(sql, *args)
            if point != "before commit" and sql.startswith(point):
                os._exit(9)
            return done

    def killing(path, key, read_only=False):
        made = connect(path, key, read_only=read_only)
        return made if read_only else Killing(made)

    driver.connect = killing
    SqliteStore(directory, key)
    os._exit(0)
""")


def killed(directory, key, point):
    env = {**os.environ, "PYTHONPATH": SOURCE}
    done = subprocess.run([sys.executable, "-c", KILLER, str(directory), key,
                           point], env=env, capture_output=True, text=True,
                          timeout=60)
    return done.returncode, done.stderr


# The points of each upgrade after its transaction's start: its steps,
# the version each sets, and its commit. Version 3's takes version 4's
# steps after its own.
FROM_4 = ("CREATE TABLE attachments", "CREATE INDEX attachments_unattached",
          "CREATE TRIGGER attachments_attached_once",
          "CREATE TRIGGER attachments_not_deleted", "PRAGMA user_version = 5",
          "before commit")
FROM_3 = ("ALTER TABLE", "PRAGMA user_version = 4", *FROM_4)


@pytest.mark.parametrize("version, point", [
    *((3, point) for point in ("BEGIN IMMEDIATE", *FROM_3)),
    *((4, point) for point in ("BEGIN IMMEDIATE", *FROM_4))])
def test_an_upgrade_killed_at_any_point_leaves_its_version(
        directory, key, version, point):
    real_version(directory, key, version)
    before = raw_state(directory, key)
    assert before[0] == version and before[-1] == 0
    code, err = killed(directory, key, point)
    assert code == 9, err
    assert raw_state(directory, key) == before
    store = SqliteStore(directory, key)
    try:
        assert store.schema_version == 5
        assert store.inspect("PRAGMA integrity_check") == [("ok",)]
    finally:
        store.close()


@pytest.mark.parametrize("version", [3, 4])
def test_an_upgrade_killed_after_commit_is_at_version_5(directory, key,
                                                        version):
    real_version(directory, key, version)
    code, err = killed(directory, key, "COMMIT")
    assert code == 9, err
    version, columns, rows, messages, integrity, attachments = raw_state(
        directory, key)
    assert (version, columns[-1], messages, integrity, attachments) == (
        5, "requested_by", 2, [("ok",)], len(schema.UPGRADES[4]))


OPENER = textwrap.dedent("""
    import sys, time
    from mindpalace.store.sqlite import SqliteStore
    directory, key, at = sys.argv[1], sys.argv[2], float(sys.argv[3])
    while time.time() < at:
        pass
    store = SqliteStore(directory, key)
    print(store.schema_version)
    store.close()
""")


@pytest.mark.parametrize("version", [3, 4])
def test_processes_that_open_an_earlier_file_at_once_all_open_it(
        directory, key, version):
    real_version(directory, key, version)
    env = {**os.environ, "PYTHONPATH": SOURCE}
    at = time.time() + 3
    openers = [subprocess.Popen([sys.executable, "-c", OPENER,
                                 str(directory), key, str(at)], env=env,
                                stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True)
               for _ in range(4)]
    results = [opener.communicate(timeout=60) for opener in openers]
    assert [opener.returncode for opener in openers] == [0] * 4, results
    assert [out.strip() for out, _ in results] == ["5"] * 4
    version, columns, *_, attachments = raw_state(directory, key)
    assert version == 5
    assert columns.count("requested_by") == 1
    assert attachments == len(schema.UPGRADES[4])


@pytest.mark.parametrize("version", [3, 4])
def test_a_file_locked_past_the_busy_timeout_is_refused_and_kept(
        directory, key, version):
    real_version(directory, key, version)
    before = raw_state(directory, key)
    holder = driver.connect(directory / "palace.db", key)
    try:
        holder.execute("BEGIN IMMEDIATE")
        with pytest.raises(MindPalaceError):
            SqliteStore(directory, key)
        holder.execute("ROLLBACK")
    finally:
        holder.close()
    assert raw_state(directory, key) == before
    store = SqliteStore(directory, key)
    try:
        assert store.schema_version == 5
    finally:
        store.close()


@pytest.mark.parametrize("version", [3, 4])
def test_a_read_only_earlier_file_is_refused_unchanged(directory, key,
                                                       version):
    real_version(directory, key, version)
    # Checkpointed and closed, so that the file is all there is.
    raw = driver.connect(directory / "palace.db", key)
    raw.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    raw.close()
    for name in os.listdir(directory):
        if name != "palace.db":
            os.remove(directory / name)
    os.chmod(directory / "palace.db", 0o400)
    try:
        held = (directory / "palace.db").read_bytes()
        with pytest.raises(MindPalaceError):
            SqliteStore(directory, key)
        assert (directory / "palace.db").read_bytes() == held
    finally:
        os.chmod(directory / "palace.db", 0o600)
    # The read-only attempt leaves palace.db-shm made with the file's own
    # read-only mode, which stays after the file is made writable again,
    # and refuses every later write; that is as on main, where the first
    # write fails in place of the opening.
    assert raw_state(directory, key)[0] == version


@pytest.mark.parametrize("version", [1, 2, 6, 99])
def test_a_version_it_does_not_know_is_refused_byte_for_byte(
        directory, key, version):
    real_version_3(directory, key)
    raw = driver.connect(directory / "palace.db", key)
    raw.execute(f"PRAGMA user_version = {version}")
    raw.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    raw.close()
    held = digest(directory)
    with pytest.raises(mindpalace.SchemaVersionError):
        SqliteStore(directory, key)
    assert digest(directory) == held


def snapshot(palace):
    names = [name for (name,) in palace._query(
        "SELECT name FROM sqlite_master WHERE type = 'table' "
        "AND name NOT LIKE '%\\_fts%' ESCAPE '\\' ORDER BY name")]
    return {name: sorted(palace._query(f"SELECT * FROM {name}"), key=repr)
            for name in names}


@pytest.mark.parametrize("version", [3, 4])
def test_every_row_of_a_real_memory_is_kept_through_the_upgrade(
        directory, key, version):
    """Two sessions consolidated whole, one whose task failed for good,
    one pending, one open; made at version 5, taken back to version 4 by
    dropping the attachments, and to version 3 by dropping the column
    too, as each version held it, then opened."""
    with MindPalace(directory, key) as palace:
        consolidate(palace, S1)
        consolidate(palace, S2)
        record(palace, S3)
        palace.begin_consolidation(S3.id)
        for _ in range(10):
            task = palace.next_task()
            if task is None:
                break
            palace.fail_task(task.id, "the model failed")
        palace.record_message("s-pending", S3.messages[-1][0], "user",
                              "Plan Saturday.", conversation_id="p-1")
        palace.begin_consolidation("s-pending")
        palace.record_message("s-open", S3.messages[-1][0], "user",
                              "And Sunday.", conversation_id="o-1")
        states = [palace.consolidation(each) for (each,) in palace._query(
            "SELECT id FROM consolidations ORDER BY id")]
        before = snapshot(palace)
    assert [state["state"] for state in states] == [
        "done", "done", "failed", "pending"]
    raw = driver.connect(directory / "palace.db", key)
    try:
        raw.execute("DROP TABLE attachments")
        if version == 3:
            raw.execute("ALTER TABLE consolidations DROP COLUMN "
                        "requested_by")
        raw.execute(f"PRAGMA user_version = {version}")
    finally:
        raw.close()
    assert raw_state(directory, key)[:2] == (version, [
        "id", "session", "begun", *(["requested_by"] * (version == 4))])
    assert raw_state(directory, key)[-1] == 0
    with MindPalace(directory, key) as palace:
        assert palace._query("PRAGMA user_version") == [(5,)]
        assert snapshot(palace) == before
        assert [palace.consolidation(each) for (each,) in palace._query(
            "SELECT id FROM consolidations ORDER BY id")] == states
        assert [palace.consolidation_requested_by(session) for (session,)
                in palace._query("SELECT session FROM consolidations")] == \
            [None] * 4
        assert palace._query("PRAGMA integrity_check") == [("ok",)]
        # The open session is still wrapped up after the upgrade, by who.
        palace.begin_consolidation("s-open", requested_by="user")
        assert palace.consolidation_requested_by("s-open") == "user"


def test_upgrades_holds_only_statements_that_add():
    for statements in schema.UPGRADES.values():
        for statement in statements:
            assert statement.upper().startswith(("ALTER TABLE",
                                                 "CREATE INDEX",
                                                 "CREATE UNIQUE INDEX",
                                                 "CREATE TABLE",
                                                 "CREATE TRIGGER"))
            assert " DROP " not in statement.upper()
