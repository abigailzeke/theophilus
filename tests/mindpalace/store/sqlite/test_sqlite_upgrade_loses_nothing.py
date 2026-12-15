"""The upgrade of version 3 to 4, attacked as the migration of someone's
only copy of her memory.

A process killed at every point of the upgrade leaves the file at version
3 with everything it held, and the next opening upgrades it; processes
that open one version-3 file at once each open it, and it is upgraded
once; a file another process holds locked past the busy timeout is
refused and left at version 3, and opens once the lock is gone; a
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
from test_sqlite_upgrade import at_version_3

import mindpalace
from mindpalace import MindPalace
from mindpalace.errors import MindPalaceError
from mindpalace.store.sqlite import SqliteStore, driver, schema

SOURCE = str(Path(mindpalace.__file__).resolve().parents[1])


def real_version_3(directory, key):
    """The version-3 file of test_sqlite_upgrade, in the write-ahead log
    mode that every file Mind Palace has opened is in: the fixture's own is
    in SQLite's default rollback journal, which no real memory is."""
    at_version_3(directory, key)
    raw = driver.connect(directory / "palace.db", key)
    try:
        assert raw.execute("PRAGMA journal_mode = WAL").fetchall() == [
            ("wal",)]
    finally:
        raw.close()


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
    finally:
        raw.close()
    return version, columns, rows, messages, integrity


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


@pytest.mark.parametrize("point", ["BEGIN IMMEDIATE", "ALTER TABLE",
                                   "PRAGMA user_version = 4",
                                   "before commit"])
def test_an_upgrade_killed_at_any_point_leaves_version_3(
        directory, key, point):
    real_version_3(directory, key)
    before = raw_state(directory, key)
    code, err = killed(directory, key, point)
    assert code == 9, err
    assert raw_state(directory, key) == before
    store = SqliteStore(directory, key)
    try:
        assert store.schema_version == 4
        assert store.inspect("PRAGMA integrity_check") == [("ok",)]
    finally:
        store.close()


def test_an_upgrade_killed_after_commit_is_at_version_4(directory,
                                                               key):
    real_version_3(directory, key)
    code, err = killed(directory, key, "COMMIT")
    assert code == 9, err
    version, columns, rows, messages, integrity = raw_state(directory, key)
    assert (version, columns[-1], messages, integrity) == (
        4, "requested_by", 2, [("ok",)])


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


def test_processes_that_open_a_version_3_file_at_once_all_open_it(
        directory, key):
    real_version_3(directory, key)
    env = {**os.environ, "PYTHONPATH": SOURCE}
    at = time.time() + 3
    openers = [subprocess.Popen([sys.executable, "-c", OPENER,
                                 str(directory), key, str(at)], env=env,
                                stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True)
               for _ in range(4)]
    results = [opener.communicate(timeout=60) for opener in openers]
    assert [opener.returncode for opener in openers] == [0] * 4, results
    assert [out.strip() for out, _ in results] == ["4"] * 4
    version, columns, *_ = raw_state(directory, key)
    assert version == 4
    assert columns.count("requested_by") == 1


def test_a_file_locked_past_the_busy_timeout_is_refused_and_kept(
        directory, key):
    real_version_3(directory, key)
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
        assert store.schema_version == 4
    finally:
        store.close()


def test_a_read_only_version_3_file_is_refused_unchanged(directory,
                                                                key):
    real_version_3(directory, key)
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
    assert raw_state(directory, key)[0] == 3


@pytest.mark.parametrize("version", [1, 2, 5, 99])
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


def test_every_row_of_a_real_memory_is_kept_through_the_upgrade(
        directory, key):
    """Two sessions consolidated whole, one whose task failed for good,
    one pending, one open; made at version 4, taken back to version 3 by
    dropping the column, as version 3 held it, then opened."""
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
        raw.execute("ALTER TABLE consolidations DROP COLUMN requested_by")
        raw.execute("PRAGMA user_version = 3")
    finally:
        raw.close()
    assert raw_state(directory, key)[:2] == (3, ["id", "session", "begun"])
    with MindPalace(directory, key) as palace:
        assert palace._query("PRAGMA user_version") == [(4,)]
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
                                                 "CREATE TABLE"))
            assert " DROP " not in statement.upper()
