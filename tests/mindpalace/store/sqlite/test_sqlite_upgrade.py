"""A file at version 3 opened by version 4: it is
brought to version 4 in one transaction, by adding who requested each
consolidation, unknown for those it holds; everything it held is kept; it
then holds what a file built at version 4 holds; an upgrade that fails
leaves it as it was, at version 3; and a file at version 4 is not upgraded
again."""

from datetime import datetime, timedelta, timezone

import pytest

from mindpalace.errors import WriteRefusedError
from mindpalace.store.port import StatementError
from mindpalace.store.sqlite import SqliteStore, driver, schema

NOON = datetime(2026, 12, 12, 12, 0, tzinfo=timezone(timedelta(hours=8)))
LATER = NOON + timedelta(hours=16)

# Version 3's statements: version 4's, with consolidations as version 3
# made it, before who requested each was kept.
VERSION_3 = tuple(statement.replace(f",\n        {schema._REQUESTED_BY}", "")
                  for statement in schema.STATEMENTS)


def at_version_3(directory, key):
    """A file built whole at version 3, holding a session wrapped up and a
    session still open, as Theophilus's memory held them before."""
    directory.mkdir(exist_ok=True)
    raw = driver.connect(directory / "palace.db", key)
    try:
        raw.execute("BEGIN IMMEDIATE")
        for statement in VERSION_3:
            raw.execute(statement)
        raw.execute(f"PRAGMA application_id = {schema.APPLICATION_ID}")
        raw.execute("PRAGMA user_version = 3")
        raw.execute("COMMIT")
        raw.execute("INSERT INTO messages (session, time, sender, text) "
                    "VALUES ('s-1', '2026-12-12T12:00:00.000+08:00', 'user', "
                    "'Plan Saturday.')")
        raw.execute("INSERT INTO consolidations (session, begun) VALUES "
                    "('s-1', '2026-12-13T04:00:00.000+08:00')")
        raw.execute("INSERT INTO messages (session, time, sender, text) "
                    "VALUES ('s-2', '2026-12-13T09:00:00.000+08:00', 'user', "
                    "'And Sunday.')")
    finally:
        raw.close()


def columns(store, table):
    return [row[1] for row in store.inspect(f"PRAGMA table_xinfo({table})")]


def test_version_3_is_what_it_was(directory, key):
    at_version_3(directory, key)
    raw = driver.connect(directory / "palace.db", key)
    try:
        assert raw.execute("PRAGMA user_version").fetchall() == [(3,)]
        assert [row[1] for row in raw.execute(
            "PRAGMA table_xinfo(consolidations)")] == ["id", "session",
                                                       "begun"]
    finally:
        raw.close()


def test_a_file_at_version_3_opens_at_version_4_with_everything_kept(
        directory, key):
    at_version_3(directory, key)
    store = SqliteStore(directory, key)
    try:
        assert store.schema_version == 4
        assert columns(store, "consolidations") == [
            "id", "session", "begun", "requested_by"]
        assert store.inspect("SELECT session, begun, requested_by FROM "
                             "consolidations") == [
            ("s-1", "2026-12-13T04:00:00.000+08:00", None)]
        assert store.inspect("SELECT session, text FROM messages "
                             "ORDER BY id") == [("s-1", "Plan Saturday."),
                                                ("s-2", "And Sunday.")]
        assert store.inspect("PRAGMA integrity_check") == [("ok",)]
        assert store.inspect("PRAGMA foreign_key_check") == []
        with store.read() as unit:
            assert unit.consolidation_requested_by("s-1") is None
        # The session still open is wrapped up with who requested it.
        with store.write() as unit:
            unit.add_consolidation("s-2", LATER, "user")
        with store.read() as unit:
            assert unit.consolidation_requested_by("s-2") == "user"
    finally:
        store.close()


def test_an_upgraded_file_holds_what_a_built_one_holds(directory, key,
                                                       tmp_path):
    at_version_3(directory, key)
    upgraded = SqliteStore(directory, key)
    built = SqliteStore(tmp_path / "built", key)
    try:
        def shape(store):
            tables = [name for (name,) in store.inspect(
                "SELECT name FROM sqlite_master WHERE type = 'table' "
                "ORDER BY name")]
            return {table: store.inspect(f"PRAGMA table_xinfo({table})")
                    for table in tables}, store.inspect(
                "SELECT type, name FROM sqlite_master ORDER BY type, name")
        assert shape(upgraded) == shape(built)
        # The rule on who requested it holds in the upgraded file too.
        with pytest.raises(WriteRefusedError,
                           match="requested by the user or by the schedule"):
            with upgraded.write() as unit:
                unit.add_consolidation("s-2", LATER, "agent")
    finally:
        upgraded.close()
        built.close()


def test_an_upgrade_that_fails_leaves_the_file_at_version_3(directory, key,
                                                           monkeypatch):
    at_version_3(directory, key)
    monkeypatch.setattr(schema, "UPGRADES", {3: schema.UPGRADES[3] + (
        "CREATE TABLE messages (x)",)})
    with pytest.raises(StatementError):
        SqliteStore(directory, key)
    raw = driver.connect(directory / "palace.db", key)
    try:
        assert raw.execute("PRAGMA user_version").fetchall() == [(3,)]
        assert [row[1] for row in raw.execute(
            "PRAGMA table_xinfo(consolidations)")] == ["id", "session",
                                                       "begun"]
    finally:
        raw.close()
    monkeypatch.undo()
    store = SqliteStore(directory, key)
    try:
        assert store.schema_version == 4
    finally:
        store.close()


def test_a_file_at_version_4_is_opened_as_it_is(directory, key):
    SqliteStore(directory, key).close()
    store = SqliteStore(directory, key)
    try:
        before = store.inspect("SELECT type, name, sql FROM sqlite_master")
    finally:
        store.close()
    store = SqliteStore(directory, key)
    try:
        assert store.inspect("SELECT type, name, sql FROM sqlite_master") \
            == before
        assert store.schema_version == 4
    finally:
        store.close()


def test_only_version_3_is_upgraded():
    assert set(schema.UPGRADES) == {3}
    assert all(statement.startswith("ALTER TABLE consolidations ADD COLUMN ")
               for statement in schema.UPGRADES[3])
