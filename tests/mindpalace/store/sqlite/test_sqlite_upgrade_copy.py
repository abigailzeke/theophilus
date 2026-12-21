"""The copy kept before an upgrade: before anything of a version-3 or
version-4 file is changed, one copy of it is made beside it, under the
write lock, for its owner alone, named for the version it holds; it is
whole, at that version, with every row the file held; a later start never
writes it again, and a copy already there is never overwritten; Mind
Palace never opens it; and a file whose copy cannot be made is refused
and left at its version, with a line that says why. A version-3 file is
brought to version 5 with that one copy. Every file here is in the
write-ahead log, as a real memory is."""

import os
import stat
from datetime import datetime

import pytest

from mindpalace.errors import SchemaVersionError
from mindpalace.store.sqlite import SqliteStore, copy_name, driver
from test_sqlite_upgrade_loses_nothing import killed, raw_state, real_version

VERSIONS = pytest.mark.parametrize("version", [3, 4])

# The first statement each upgrade runs after its copy is made.
FIRST_STEP = {3: "ALTER TABLE", 4: "CREATE TABLE attachments"}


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
    assert copy_name(3) == "palace.db.version-3-copy"
    assert copy_name(4) == "palace.db.version-4-copy"


@VERSIONS
def test_a_whole_copy_at_its_version_is_kept_beside_the_file(
        directory, key, version):
    real_version(directory, key, version)
    before = rows(directory / "palace.db", key)
    assert before[0] == version and before[2] and before[3]
    SqliteStore(directory, key).close()
    assert raw_state(directory, key)[0] == 5
    kept = directory / copy_name(version)
    assert rows(kept, key) == before
    assert stat.S_IMODE(kept.stat().st_mode) == 0o600
    # One file, whole: nothing of its making is left beside it, and no
    # copy of the version a version-3 file passes through.
    assert sorted(path.name for path in directory.iterdir()
                  if path.name.startswith("palace.db.")) == [
        copy_name(version)]


@VERSIONS
def test_a_later_start_never_writes_the_copy_again(directory, key, version):
    real_version(directory, key, version)
    SqliteStore(directory, key).close()
    kept = directory / copy_name(version)
    held = (kept.read_bytes(), kept.stat().st_mtime_ns)
    for _ in range(2):
        store = SqliteStore(directory, key)
        with store.write() as unit:
            unit.add_message("s-3", datetime.now().astimezone(), "user",
                             "Later.", None, None)
        store.close()
    assert (kept.read_bytes(), kept.stat().st_mtime_ns) == held


@VERSIONS
def test_a_copy_already_there_is_never_overwritten(directory, key, version):
    real_version(directory, key, version)
    kept = directory / copy_name(version)
    kept.write_bytes(b"an earlier copy")
    SqliteStore(directory, key).close()
    assert kept.read_bytes() == b"an earlier copy"
    assert raw_state(directory, key)[0] == 5


@VERSIONS
def test_an_upgrade_stopped_after_its_copy_keeps_that_copy(directory, key,
                                                           version):
    real_version(directory, key, version)
    before = rows(directory / "palace.db", key)
    code, err = killed(directory, key, FIRST_STEP[version])
    assert code == 9, err
    kept = directory / copy_name(version)
    held = kept.read_bytes()
    assert rows(kept, key) == before
    SqliteStore(directory, key).close()
    assert raw_state(directory, key)[0] == 5
    assert kept.read_bytes() == held


@VERSIONS
def test_mind_palace_opens_the_file_and_never_the_copy(directory, key,
                                                       version):
    real_version(directory, key, version)
    SqliteStore(directory, key).close()
    store = SqliteStore(directory, key)
    try:
        assert store.path.name == "palace.db"
        assert store.schema_version == 5
    finally:
        store.close()
    assert rows(directory / copy_name(version), key)[0] == version


@VERSIONS
def test_a_file_whose_copy_cannot_be_made_is_refused_at_its_version(
        directory, key, version):
    real_version(directory, key, version)
    before = raw_state(directory, key)
    copy = copy_name(version)
    # Something in the way of the copy's making, which cannot be removed.
    (directory / f"{copy}.partial").mkdir()
    (directory / f"{copy}.partial" / "held").write_text("held")
    with pytest.raises(SchemaVersionError) as refused:
        SqliteStore(directory, key)
    said = str(refused.value)
    assert said.startswith(f"this database is at schema version {version}, "
                           "and was not upgraded to version 5, since its "
                           "copy could not be kept beside it: ")
    assert str(directory) not in said
    assert raw_state(directory, key) == before
    assert not (directory / copy).exists()


def test_a_new_file_and_a_file_at_version_5_keep_no_copy(directory, key):
    SqliteStore(directory, key).close()
    SqliteStore(directory, key).close()
    assert sorted(path.name for path in directory.iterdir()
                  if "copy" in path.name) == []
    assert not os.path.exists(directory / copy_name(4))
