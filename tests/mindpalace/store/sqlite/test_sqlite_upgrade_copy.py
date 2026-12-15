"""The copy kept before an upgrade: before anything of a version-3 file is
changed, one copy of it is made beside it, under the write lock, for its
owner alone, named for the version it holds; it is whole, at version 3,
with every row the file held; a later start never writes it again, and a
copy already there is never overwritten; Mind Palace never opens it; and a
file whose copy cannot be made is refused and left at version 3, with a
line that says why. Every file here is in the write-ahead log, as a real
memory is."""

import os
import stat
from datetime import datetime

import pytest

from mindpalace.errors import SchemaVersionError
from mindpalace.store.sqlite import SqliteStore, copy_name, driver
from test_sqlite_upgrade_loses_nothing import killed, raw_state, real_version_3

COPY = copy_name(3)


def rows(path, key):
    """The copy's version, its consolidations' columns, every message and
    consolidation it holds, and its integrity, read without writing."""
    raw = driver.connect(path, key, read_only=True)
    try:
        return (raw.execute("PRAGMA user_version").fetchone()[0],
                [row[1] for row in raw.execute(
                    "PRAGMA table_xinfo(consolidations)")],
                raw.execute("SELECT session, sender, text FROM messages "
                            "ORDER BY id").fetchall(),
                raw.execute("SELECT session, begun FROM consolidations "
                            "ORDER BY id").fetchall(),
                raw.execute("PRAGMA integrity_check").fetchall())
    finally:
        raw.close()


def test_the_copy_is_named_for_the_version_it_holds():
    assert COPY == "palace.db.version-3-copy"


def test_a_whole_copy_at_version_3_is_kept_beside_the_file(directory, key):
    real_version_3(directory, key)
    before = rows(directory / "palace.db", key)
    assert before[0] == 3 and before[2] and before[3]
    SqliteStore(directory, key).close()
    assert raw_state(directory, key)[0] == 4
    kept = directory / COPY
    assert rows(kept, key) == before
    assert stat.S_IMODE(kept.stat().st_mode) == 0o600
    # One file, whole: nothing of its making is left beside it.
    assert sorted(path.name for path in directory.iterdir()
                  if path.name.startswith(COPY)) == [COPY]


def test_a_later_start_never_writes_the_copy_again(directory, key):
    real_version_3(directory, key)
    SqliteStore(directory, key).close()
    kept = directory / COPY
    held = (kept.read_bytes(), kept.stat().st_mtime_ns)
    for _ in range(2):
        store = SqliteStore(directory, key)
        with store.write() as unit:
            unit.add_message("s-3", datetime.now().astimezone(), "user",
                             "Later.", None, None)
        store.close()
    assert (kept.read_bytes(), kept.stat().st_mtime_ns) == held


def test_a_copy_already_there_is_never_overwritten(directory, key):
    real_version_3(directory, key)
    kept = directory / COPY
    kept.write_bytes(b"an earlier copy")
    SqliteStore(directory, key).close()
    assert kept.read_bytes() == b"an earlier copy"
    assert raw_state(directory, key)[0] == 4


def test_an_upgrade_stopped_after_its_copy_keeps_that_copy(directory, key):
    real_version_3(directory, key)
    before = rows(directory / "palace.db", key)
    code, err = killed(directory, key, "ALTER TABLE")
    assert code == 9, err
    kept = directory / COPY
    held = kept.read_bytes()
    assert rows(kept, key) == before
    SqliteStore(directory, key).close()
    assert raw_state(directory, key)[0] == 4
    assert kept.read_bytes() == held


def test_mind_palace_opens_the_file_and_never_the_copy(directory, key):
    real_version_3(directory, key)
    SqliteStore(directory, key).close()
    store = SqliteStore(directory, key)
    try:
        assert store.path.name == "palace.db"
        assert store.schema_version == 4
    finally:
        store.close()
    assert rows(directory / COPY, key)[0] == 3


def test_a_file_whose_copy_cannot_be_made_is_refused_at_version_3(
        directory, key):
    real_version_3(directory, key)
    before = raw_state(directory, key)
    # Something in the way of the copy's making, which cannot be removed.
    (directory / f"{COPY}.partial").mkdir()
    (directory / f"{COPY}.partial" / "held").write_text("held")
    with pytest.raises(SchemaVersionError) as refused:
        SqliteStore(directory, key)
    said = str(refused.value)
    assert said.startswith("this database is at schema version 3, and was "
                           "not upgraded to version 4, since its copy "
                           "could not be kept beside it: ")
    assert str(directory) not in said
    assert raw_state(directory, key) == before
    assert not (directory / COPY).exists()


def test_a_new_file_and_a_file_at_version_4_keep_no_copy(directory, key):
    SqliteStore(directory, key).close()
    SqliteStore(directory, key).close()
    assert not any(path.name.startswith(COPY)
                   for path in directory.iterdir())
    assert not os.path.exists(directory / COPY)
