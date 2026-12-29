"""The db port's adapter: encrypted, on disk before it is answered, never
written over when it does not open, and holding its own rules."""

import os
import shutil
import sqlite3
import stat
import subprocess
import sys
from contextlib import suppress
from datetime import datetime, timezone
from pathlib import Path

import pytest

from palace.core.failures import Failure
from palace.core.memory import Memory
from palace.outbound.sqlite import SqliteDatabase, driver, schema
from palace.ports.db import REASONS, NewMessage, StorageUnavailable
from support import MEMORY_KEY, record, said

OTHER_KEY = "d4" * 32


def _database(folder, key=MEMORY_KEY):
    return SqliteDatabase(folder / "memory.db", lambda: key)


def _made(folder, *texts):
    """A memory in folder that holds these messages, closed."""
    database = _database(folder)
    database.open()
    record(Memory(database, lambda: 4), *texts)
    database.close()


def _bytes(folder):
    return {path.name: path.read_bytes() for path in folder.iterdir()}


@pytest.fixture
def connection(tmp_path):
    """A connection of the adapter's own to a memory of one message."""
    database = _database(tmp_path)
    database.open()
    record(Memory(database, lambda: 4), "The harbour")
    yield database._connection
    database.close()


def test_nothing_of_a_message_lies_in_the_file_or_its_log(tmp_path):
    database = _database(tmp_path)
    database.open()
    record(Memory(database, lambda: 4), "harbour " * 200, name="Zelda")
    files = _bytes(tmp_path)
    assert "memory.db-wal" in files
    for held in files.values():
        assert b"harbour" not in held and b"harbor" not in held
        assert b"Zelda" not in held and b"SQLite format" not in held
    database.close()
    with pytest.raises(sqlite3.DatabaseError):
        sqlite3.connect(tmp_path / "memory.db").execute(
            "SELECT * FROM sqlite_master")


def test_the_file_and_its_log_are_their_owners_alone(tmp_path):
    old = os.umask(0)
    try:
        database = _database(tmp_path)
        database.open()
        record(Memory(database, lambda: 4), "a")
    finally:
        os.umask(old)
    for path in tmp_path.iterdir():
        assert stat.S_IMODE(path.stat().st_mode) == 0o600, path.name
    database.close()


def test_a_write_is_synced_as_it_is_committed(connection):
    def held(name):
        return connection.execute(f"PRAGMA {name}").fetchone()[0]

    assert held("journal_mode") == "wal"
    assert held("synchronous") == 2
    assert held("fullfsync") == 1
    assert held("checkpoint_fullfsync") == 1
    assert held("foreign_keys") == 1
    assert held("temp_store") == 2


def test_what_was_recorded_is_there_when_the_file_is_opened_again(tmp_path):
    _made(tmp_path, "The harbour")
    database = _database(tmp_path, MEMORY_KEY.upper())
    database.open()
    memory = Memory(database, lambda: 4)
    assert memory.search_text("harbour")["rows"][0]["text"] == "The harbour"
    assert memory.record_message(**said("k", "Next")) == {
        "message_id": "message:2", "created": True,
        "name_refused": False}
    database.close()


def _cut_off(folder, statement):
    """A memory of one message, on which a statement was run, and whose log
    a stop left beside it."""
    script = f"""if True:
        import os, sys
        from pathlib import Path
        sys.path[:0] = {[str(Path(__file__).parent),
                         str(Path(driver.__file__).parents[3])]!r}
        from test_database import _database, Memory, record
        database = _database(Path({str(folder)!r}))
        database.open()
        record(Memory(database, lambda: 4), "The harbour")
        database._connection.execute({statement!r})
        os._exit(0)"""
    subprocess.run([sys.executable, "-c", script], check=True, timeout=60)
    assert (folder / "memory.db-wal").stat().st_size > 0


def _with_sqlite(monkeypatch, *version):
    """The driver as one that has this version of SQLite built in."""
    monkeypatch.setattr(driver._sqlcipher, "sqlite_version_info", version)
    monkeypatch.setattr(driver._sqlcipher, "sqlite_version",
                        ".".join(map(str, version)))


@pytest.mark.parametrize("there", [False, True])
def test_a_driver_that_is_too_old_opens_nothing_and_makes_nothing(
        tmp_path, monkeypatch, there):
    """Neither a memory that is there nor a new one, for which not even the
    key is asked, and every call says which version it has and which is
    needed."""
    if there:
        _made(tmp_path, "The harbour")
    before, asked = _bytes(tmp_path), []
    _with_sqlite(monkeypatch, 3, 52, 9)
    database = SqliteDatabase(tmp_path / "memory.db", lambda: asked.append(1))
    for opening in (database.open,
                    lambda: database.open_as_it_is(asked.append)):
        with pytest.raises(StorageUnavailable) as told:
            opening()
        assert told.value.reason == "other_version"
        assert str(told.value) == (
            "its driver, sqlcipher3, has SQLite 3.52.9 built in, and this "
            "release needs 3.53.0 or a later one")
    with pytest.raises(Failure) as failure:
        Memory(database, lambda: 4).record_message(**said("k", "a"))
    assert str(told.value) in failure.value.message
    assert _bytes(tmp_path) == before and asked == []


def test_the_first_driver_that_is_new_enough_opens_a_memory(tmp_path,
                                                            monkeypatch):
    """3.53.0, with which SQLite's release notes have the statement come."""
    assert driver.NEEDS == (3, 53, 0)
    _with_sqlite(monkeypatch, 3, 53, 0)
    _made(tmp_path, "The harbour")


@pytest.mark.parametrize("log", [False, True])
@pytest.mark.parametrize("wrong", ["key", "random", "text", "cut", "newer",
                                   "older", "another"])
def test_a_file_that_does_not_open_is_left_as_it_was(tmp_path, wrong, log):
    """One that was closed, and one with a log that a stop left beside
    it."""
    statement = {
        "newer": f"PRAGMA user_version = {schema.VERSION + 1}",
        "older": "PRAGMA user_version = 0",
        "another": "PRAGMA application_id = 7"}.get(wrong, "SELECT 1")
    path, key = tmp_path / "memory.db", MEMORY_KEY
    if log:
        _cut_off(tmp_path, statement)
    else:
        _made(tmp_path, "The harbour")
        connection = driver.connect(path, MEMORY_KEY)
        connection.execute(statement)
        connection.close()
    if wrong == "key":
        key = OTHER_KEY
    elif wrong == "random":
        path.write_bytes(os.urandom(28672))
    elif wrong == "text":
        path.write_bytes(b"Not a database at all.\n" * 500)
    elif wrong == "cut":
        path.write_bytes(path.read_bytes()[:3000])
        (tmp_path / "memory.db-wal").unlink(missing_ok=True)
    before = _bytes(tmp_path)
    database = _database(tmp_path, key)
    with pytest.raises(StorageUnavailable) as told:
        database.open()
    after = _bytes(tmp_path)
    # SQLite makes the index of a log it reads, which holds no row.
    after.pop("memory.db-shm", None), before.pop("memory.db-shm", None)
    assert after == before
    # And it says why, to every call from then on.
    reason, words = {
        "newer": ("other_version", "newer release"),
        "older": ("other_version", "does not open"),
        "another": ("other_program", "another program")}.get(
            wrong, ("key_or_file", "key does not open"))
    assert told.value.reason == reason and words in str(told.value)
    with pytest.raises(Failure) as failure:
        Memory(database, lambda: 4).record_message(**said("k", "a"))
    assert failure.value.kind == "storage_unavailable"
    assert failure.value.reason == reason
    assert str(told.value) in failure.value.message
    database.close()


def test_a_file_that_is_damaged_further_in_says_so_as_it_is_read(tmp_path):
    """In what its messages take, past all that an empty memory has."""
    path = tmp_path / "memory.db"
    _made(tmp_path)
    empty = path.stat().st_size
    _made(tmp_path, *[f"harbour {place} {'filler ' * 300}"
                      for place in range(60)])
    held = bytearray(path.read_bytes())
    held[empty:-4096] = os.urandom(len(held) - empty - 4096)
    path.write_bytes(held)
    database = _database(tmp_path)
    try:
        database.open()
        with pytest.raises(Failure) as failure:
            Memory(database, lambda: 4).search_text("harbour")
        assert failure.value.kind == "storage_unavailable"
        # The word that a wrong key has too, since the two are not told
        # apart.
        assert failure.value.reason == "key_or_file"
        assert failure.value.message.endswith("try again later.")
    finally:
        database.close()


def test_an_error_there_is_no_word_for_still_leaves_an_answer(tmp_path,
                                                              monkeypatch):
    """Met as the file is opened. As a call is carried out it is a fault of
    the code, and is raised as it is."""
    error = driver.Error("harbour")
    error.sqlite_errorcode, error.sqlite_errorname = 1, "SQLITE_ERROR"

    def broken(connection):
        raise error

    database = _database(tmp_path)
    monkeypatch.setattr(schema, "version_of", broken)
    with pytest.raises(StorageUnavailable, match="SQLITE_ERROR") as told:
        database.open()
    assert told.value.reason == "failed" and "harbour" not in str(told.value)
    monkeypatch.undo()
    # It can be opened again.
    database.open()
    with pytest.raises(driver.Error):
        with database.reading(3, lambda: False) as unit:
            unit.connection.execute("SELECT nothing")
    database.close()


def test_a_file_that_another_process_holds_is_told_from_one_that_fails(
        tmp_path, monkeypatch):
    monkeypatch.setattr(driver, "BUSY_TIMEOUT", 0.1)
    holding = driver.connect(tmp_path / "memory.db", MEMORY_KEY)
    holding.execute("BEGIN EXCLUSIVE")
    database = _database(tmp_path)
    with pytest.raises(StorageUnavailable) as told:
        database.open()
    assert told.value.reason == "in_use"
    holding.execute("ROLLBACK")
    holding.close()
    database.open()
    database.close()


@pytest.fixture
def changing(tmp_path):
    """A file, a look at it in two steps, and what each look has read. In
    the first of them another connection opens the file between the steps,
    as another process would, changes most of it and closes it again."""
    path, looks = tmp_path / "memory.db", []

    def writing(*statements):
        connection = driver.connect(path, MEMORY_KEY)
        connection.execute("PRAGMA journal_mode = WAL").fetchall()
        for statement in statements:
            connection.execute(statement)
        connection.close()

    fill = ("WITH RECURSIVE n (i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n "
            "WHERE i < 200) INSERT INTO t (a) "
            "SELECT hex(randomblob(500)) FROM n")
    writing("CREATE TABLE t (id INTEGER PRIMARY KEY, a TEXT)", fill)

    def look(connection):
        rows = connection.execute("SELECT a FROM t")
        first = rows.fetchmany(5)
        looks.append(len(first))
        if len(looks) == 1:
            writing("DELETE FROM t WHERE id > 1", "VACUUM")
        return len(first) + len(rows.fetchall())

    return path, look, looks


def test_a_look_that_another_process_changed_the_file_in_is_made_again(
        changing):
    """With no log beside it the file is read with no lock, and what was
    read may be half of a change."""
    path, look, looks = changing
    assert driver.looked_at(path, MEMORY_KEY, look) == 1
    assert len(looks) == 2
    assert [each.name for each in path.parent.iterdir()] == ["memory.db"]


def test_what_a_look_found_before_a_change_is_not_taken(changing):
    """Though it is whole, since it may be of a moment that is over."""
    path, look, looks = changing

    def counted(connection):
        [count] = connection.execute("SELECT count(*) FROM t").fetchone()
        if not looks:
            with suppress(driver.Error):
                look(connection)
        return count

    assert driver.looked_at(path, MEMORY_KEY, counted) == 1


def test_and_half_of_a_change_is_what_it_would_have_met(changing):
    path, look, _ = changing
    connection = driver.connect(path, MEMORY_KEY, reading=True)
    with pytest.raises(driver.Error, match="malformed"):
        look(connection)
    connection.close()


def test_a_look_at_a_file_that_nobody_changes_is_made_once(tmp_path):
    """Whether it finds something or fails, and beside a service that
    writes, whose log says that it is there."""
    _made(tmp_path, "The harbour")
    path, looks = tmp_path / "memory.db", []

    def look(connection):
        looks.append(connection)
        if len(looks) > 1:
            raise StorageUnavailable("failed", "it fails")
        return "found"

    assert driver.looked_at(path, MEMORY_KEY, look) == "found"
    with pytest.raises(StorageUnavailable, match="it fails"):
        driver.looked_at(path, MEMORY_KEY, look)
    assert len(looks) == 2
    del looks[:]
    database = _database(tmp_path)
    database.open()

    def beside(connection):
        looks.append(connection)
        record(Memory(database, lambda: 4), f"A boat, {len(looks)}")
        return len(looks)

    assert driver.looked_at(path, MEMORY_KEY, beside) == 1
    database.close()


def test_a_look_is_not_made_again_for_ever(changing, monkeypatch):
    path, look, looks = changing
    monkeypatch.setattr(driver, "BUSY_TIMEOUT", 0)
    with pytest.raises(StorageUnavailable):
        driver.looked_at(path, MEMORY_KEY, look)
    assert len(looks) == 1


def test_every_reason_is_one_of_a_fixed_set():
    given = {why for why, _ in driver._WHY.values()} | {
        "opening", "stopping", "key_missing", "key_refused",
        "other_version", "other_program"}
    assert given == set(REASONS)


def test_before_it_is_open_and_after_it_is_closed_every_call_says_so(
        tmp_path):
    database = _database(tmp_path)
    memory = Memory(database, lambda: 4)
    with pytest.raises(Failure, match="still being opened") as failure:
        memory.search_text("a")
    assert failure.value.reason == "opening"
    database.open()
    memory.search_text("a")
    database.close()
    with pytest.raises(Failure, match="stopping") as failure:
        memory.record_message(**said("k", "a"))
    assert failure.value.reason == "stopping"


def test_a_full_disk_refuses_the_write_and_goes_on_reading(tmp_path,
                                                           database, memory):
    record(memory, "The harbour")
    pages = database._connection.execute("PRAGMA page_count").fetchone()[0]
    database._connection.execute(f"PRAGMA max_page_count = {pages}")
    with pytest.raises(Failure) as failure:
        memory.record_message(**said("large", "a boat " * 100_000))
    assert failure.value.kind == "storage_unavailable"
    assert failure.value.reason == "disk_full"
    assert "disk is full" in failure.value.message
    assert len(memory.search_text("harbour")["rows"]) == 1
    assert memory.search_text("boat")["rows"] == []
    database._connection.execute("PRAGMA max_page_count = 100000")
    assert memory.record_message(**said("large", "a boat " * 100_000)) == {
        "message_id": "message:2", "created": True,
        "name_refused": False}


# The rules the schema itself holds, whatever the code above it does.

ROW = ("INSERT INTO messages (key, time, utc_offset, sender, name, text, "
       "attachments) VALUES ({})")
GOOD = {"key": "'k'", "time": "'2026-12-07T10:15:00.000Z'",
        "utc_offset": "480", "sender": "'user'", "name": "'Ines'",
        "text": "'a'", "attachments": "'[]'"}


def test_a_row_that_keeps_every_rule_is_taken(connection):
    connection.execute(ROW.format(", ".join(GOOD.values())))


@pytest.mark.parametrize("column, value", [
    ("time", "'2026-12-07T10:15:00Z'"), ("time", "'2026-12-07 10:15:00.000'"),
    ("time", "'2026-02-30T10:15:00.000Z'"),
    ("time", "'2026-12-07T10:15:00.000+08:00'"), ("utc_offset", "1440"),
    ("utc_offset", "'east'"), ("sender", "'system'"), ("name", "''"),
    ("text", "''"), ("text", "NULL"), ("text", "x'00'"),
    ("attachments", "'{}'"), ("attachments", "'none'"),
    ("key", "(SELECT key FROM messages)")])
def test_a_row_that_breaks_a_rule_is_refused(connection, column, value):
    with pytest.raises(driver.Error):
        connection.execute(ROW.format(", ".join(
            {**GOOD, column: value}.values())))
    assert connection.execute(
        "SELECT count(*) FROM messages").fetchone()[0] == 1


@pytest.mark.parametrize("statement", [
    "UPDATE messages SET text = 'b'", "UPDATE messages SET id = 9",
    "DELETE FROM messages",
    "REPLACE INTO messages SELECT id, key, time, utc_offset, sender, name, "
    "'b', attachments FROM messages"])
def test_a_message_is_never_changed_and_never_deleted(connection, statement):
    with pytest.raises(driver.Error, match="a message is never"):
        connection.execute(statement)


VERSIONS = {
    "moment_versions": {
        "moment": "1", "version": "1",
        "made_at": "'2026-12-07T10:15:00.000Z'", "made_offset": "480",
        "made_by": "'keep_moment'", "made_from": "NULL", "what": "'a'",
        "note": "'b'", "kept_at": "'2026-12-07T10:15:00.000Z'",
        "kept_offset": "480", "last_message": "1"},
    "instructions_versions": {
        "version": "1", "made_at": "'2026-12-07T10:15:00.000Z'",
        "made_offset": "480", "made_by": "'edit_instructions'",
        "made_from": "NULL", "text": "'a'", "edits": "'[]'"}}


def _version(connection, table, verb="INSERT", **changed):
    """Write a version, by SQL alone."""
    row = {**VERSIONS[table], **changed}
    connection.execute(f"{verb} INTO {table} ({', '.join(row)}) "
                       f"VALUES ({', '.join(row.values())})")


def _numbers(connection, table):
    return [version for version, in connection.execute(
        f"SELECT version FROM {table} ORDER BY rowid")]


@pytest.mark.parametrize("table", VERSIONS)
def test_a_version_is_one_more_than_the_last(connection, table):
    for version in ("0", "2", "-1", "NULL"):
        with pytest.raises(driver.Error, match="one more than the last|"
                                               "NOT NULL"):
            _version(connection, table, version=version)
    _version(connection, table)
    for version in ("1", "3"):
        for verb in ("INSERT", "REPLACE", "INSERT OR IGNORE"):
            with pytest.raises(driver.Error, match="one more than the last"):
                _version(connection, table, verb, version=version,
                         made_from="1")
    _version(connection, table, version="2", made_from="1")
    _version(connection, table, version="3", made_from="1")
    assert _numbers(connection, table) == [1, 2, 3]


def test_each_moment_has_versions_of_its_own(connection):
    _version(connection, "moment_versions")
    with pytest.raises(driver.Error, match="one more than the last"):
        _version(connection, "moment_versions", moment="2", version="2",
                 made_from="1")
    _version(connection, "moment_versions", moment="2")
    # And is made from none of another's.
    _version(connection, "moment_versions", version="2", made_from="1")
    with pytest.raises(driver.Error, match="FOREIGN KEY"):
        _version(connection, "moment_versions", moment="2", version="2",
                 made_from="0")
    with pytest.raises(driver.Error, match="CHECK"):
        _version(connection, "moment_versions", moment="0")


@pytest.mark.parametrize("table", VERSIONS)
def test_a_version_is_never_changed_and_never_deleted(connection, table):
    _version(connection, table)
    for column in VERSIONS[table]:
        with pytest.raises(driver.Error, match="a version is never changed"):
            connection.execute(f"UPDATE {table} SET {column} = {column}")
    with pytest.raises(driver.Error, match="a version is never deleted"):
        connection.execute(f"DELETE FROM {table}")
    assert _numbers(connection, table) == [1]


@pytest.mark.parametrize("table, column, value", [
    *((table, column, value) for table in VERSIONS for column, value in (
        ("made_at", "'2026-12-07T10:15:00Z'"), ("made_at", "NULL"),
        ("made_offset", "1440"), ("made_offset", "'east'"),
        ("made_by", "''"), ("made_by", "NULL"), ("made_from", "1"),
        ("made_from", "0"))),
    ("moment_versions", "what", "''"), ("moment_versions", "note", "''"),
    ("moment_versions", "what", "x'00'"),
    ("moment_versions", "kept_at", "'2026-12-07 10:15:00.000Z'"),
    ("moment_versions", "kept_offset", "-1440"),
    ("moment_versions", "last_message", "2"),
    ("instructions_versions", "text", "NULL"),
    ("instructions_versions", "edits", "'{}'"),
    ("instructions_versions", "edits", "'none'")])
def test_a_version_that_breaks_a_rule_is_refused(connection, table, column,
                                                 value):
    with pytest.raises(driver.Error):
        _version(connection, table, **{column: value})
    assert _numbers(connection, table) == []


@pytest.mark.parametrize("table", VERSIONS)
@pytest.mark.parametrize("source", ["NULL", "2", "3"])
def test_a_later_version_is_made_from_one_before_it(connection, table,
                                                    source):
    _version(connection, table)
    with pytest.raises(driver.Error, match="CHECK"):
        _version(connection, table, version="2", made_from=source)


def test_a_moment_may_be_kept_in_an_empty_log(connection):
    _version(connection, "moment_versions", last_message="NULL")


def test_the_file_says_what_it_is_and_of_which_version(connection):
    assert connection.execute("PRAGMA application_id").fetchone()[0] == \
        int.from_bytes(b"PALC", "big")
    assert connection.execute("PRAGMA user_version").fetchone()[0] == 8


def test_the_index_is_written_in_the_transaction_of_its_row(memory,
                                                            database):
    """A message whose write is undone is in neither."""
    with pytest.raises(RuntimeError):
        with database.writing() as unit:
            unit.add_message(NewMessage(
                "k", datetime.now(timezone.utc), "user", "Ines", "harbour",
                ()))
            assert unit.search_messages(["harbour"], newest=9, skip=0,
                                        most=9)
            raise RuntimeError
    assert memory.search_text("harbour")["rows"] == []
    assert memory.record_message(**said("k", "boat"))["message_id"] == \
        "message:1"
    database._connection.execute(
        "INSERT INTO messages_text (messages_text, rank) "
        "VALUES ('integrity-check', 1)")


TOKYO = "\u6771\u4eac"


def _indexed(connection):
    """The rows that each index holds, by its own count of them."""
    return {name: [number for number, in connection.execute(
        f"SELECT id FROM {name}_docsize ORDER BY id")] for name in (
        "messages_text", "messages_characters", "moments_text",
        "moments_characters")}


def test_every_row_is_in_both_its_indexes_and_each_is_whole(memory,
                                                            database):
    """Whatever its script, after a write that was undone, and for a moment
    after its versions."""
    record(memory, "harbour", TOKYO, "", attachments=[
        {"name": "a", "media_type": "b"}])
    for version in range(1, 5):
        memory.keep_moment(f"{TOKYO}, {version}", "harbour",
                           "moment:1" if version > 1 else None)
    memory.keep_moment("harbour", "Why")
    with pytest.raises(RuntimeError):
        with database.writing() as unit:
            unit.add_message(NewMessage("k", datetime.now(timezone.utc),
                                        "user", "Ines", TOKYO, ()))
            raise RuntimeError
    connection = database._connection
    assert _indexed(connection) == {
        "messages_text": [1, 2, 3], "messages_characters": [1, 2, 3],
        "moments_text": [1, 2], "moments_characters": [1, 2]}
    for name in _indexed(connection):
        connection.execute(f"INSERT INTO {name} ({name}, rank) "
                           f"VALUES ('integrity-check', 1)")
    assert connection.execute("PRAGMA integrity_check").fetchall() == [
        ("ok",)]


def test_no_row_is_written_that_only_one_index_would_hold(tmp_path):
    """The second form is made by a function of the adapter's. Whoever
    opens the file without it can write neither a message nor a moment."""
    _made(tmp_path, "The harbour")
    connection = driver.connect(tmp_path / "memory.db", MEMORY_KEY)
    for write in (lambda: connection.execute(ROW.format(
            ", ".join(GOOD.values()))),
            lambda: _version(connection, "moment_versions")):
        with pytest.raises(driver.Error, match="by_character"):
            write()
    assert _indexed(connection) == {
        "messages_text": [1], "messages_characters": [1],
        "moments_text": [], "moments_characters": []}
    assert _numbers(connection, "moment_versions") == []
    connection.close()


def test_a_copy_put_back_opens_with_its_key(tmp_path):
    """What the user does with an older memory: the file alone is enough."""
    _made(tmp_path, "The harbour")
    other = tmp_path / "other"
    other.mkdir()
    shutil.copy(tmp_path / "memory.db", other)
    database = _database(other)
    database.open()
    assert Memory(database, lambda: 4).search_text("harbour")["rows"]
    database.close()
