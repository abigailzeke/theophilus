"""A file at version 3 or 4 opened by version 5: it is brought to version 5
in one transaction, version 3 by adding who requested each consolidation,
unknown for those it holds, and then the attachments, of which it holds
none; everything it held is kept; it then holds what a file built at
version 5 holds, its rules on attachments among them; an upgrade that
fails leaves it as it was, at its version; and a file at version 5 is not
upgraded again."""

from datetime import datetime, timedelta, timezone

import pytest

from mindpalace.errors import WriteRefusedError
from mindpalace.interface import Attachment, Message
from mindpalace.store.port import StatementError
from mindpalace.store.sqlite import SqliteStore, driver, schema

NOON = datetime(2026, 12, 12, 12, 0, tzinfo=timezone(timedelta(hours=8)))
LATER = NOON + timedelta(hours=16)

# Version 4's statements: version 5's, before the attachments.
VERSION_4 = tuple(statement for statement in schema.STATEMENTS
                  if statement not in schema.UPGRADES[4])

# Version 3's statements: version 4's, with consolidations as version 3
# made it, before who requested each was kept.
VERSION_3 = tuple(statement.replace(f",\n        {schema._REQUESTED_BY}", "")
                  for statement in VERSION_4)


def at_version(directory, key, version):
    """A file built whole at version 3 or 4, holding a session wrapped up
    and a session still open, as Theophilus's memory held them before;
    at version 4, the schedule requested the wrap-up."""
    directory.mkdir(exist_ok=True)
    raw = driver.connect(directory / "palace.db", key)
    try:
        raw.execute("BEGIN IMMEDIATE")
        for statement in {3: VERSION_3, 4: VERSION_4}[version]:
            raw.execute(statement)
        raw.execute(f"PRAGMA application_id = {schema.APPLICATION_ID}")
        raw.execute(f"PRAGMA user_version = {version}")
        raw.execute("COMMIT")
        raw.execute("INSERT INTO messages (session, time, sender, text, "
                    "conversation_id) VALUES ('s-1', "
                    "'2026-12-12T12:00:00.000+08:00', 'user', "
                    "'Plan Saturday.', 'c-1')")
        raw.execute("INSERT INTO consolidations (session, begun) VALUES "
                    "('s-1', '2026-12-13T04:00:00.000+08:00')"
                    if version == 3 else
                    "INSERT INTO consolidations (session, begun, "
                    "requested_by) VALUES ('s-1', "
                    "'2026-12-13T04:00:00.000+08:00', 'schedule')")
        raw.execute("INSERT INTO messages (session, time, sender, text, "
                    "conversation_id) VALUES ('s-2', "
                    "'2026-12-13T09:00:00.000+08:00', 'user', "
                    "'And Sunday.', 'c-2')")
    finally:
        raw.close()


def at_version_3(directory, key):
    at_version(directory, key, 3)


def at_version_4(directory, key):
    at_version(directory, key, 4)


def columns(store, table):
    return [row[1] for row in store.inspect(f"PRAGMA table_xinfo({table})")]


def tables(raw):
    return [name for (name,) in raw.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' "
        "AND name NOT LIKE '%fts%' ORDER BY name")]


@pytest.mark.parametrize("version", [3, 4])
def test_each_earlier_version_is_what_it_was(directory, key, version):
    at_version(directory, key, version)
    raw = driver.connect(directory / "palace.db", key)
    try:
        assert raw.execute("PRAGMA user_version").fetchall() == [(version,)]
        assert [row[1] for row in raw.execute(
            "PRAGMA table_xinfo(consolidations)")] == [
            "id", "session", "begun", *(["requested_by"] * (version == 4))]
        assert "attachments" not in tables(raw)
    finally:
        raw.close()


# The messages each earlier file holds, as the store reads them back.
SGT = timezone(timedelta(hours=8))
HELD = (
    Message(id=2, conversation_id="c-2", session="s-2",
            time=datetime(2026, 12, 13, 9, 0, tzinfo=SGT), sender="user",
            text="And Sunday.", job=None),
    Message(id=1, conversation_id="c-1", session="s-1",
            time=datetime(2026, 12, 12, 12, 0, tzinfo=SGT), sender="user",
            text="Plan Saturday.", job=None))


@pytest.mark.parametrize("version, requested_by", [(3, None),
                                                   (4, "schedule")])
def test_a_file_at_an_earlier_version_opens_at_version_5_with_all_it_held(
        directory, key, version, requested_by):
    at_version(directory, key, version)
    store = SqliteStore(directory, key)
    try:
        assert store.schema_version == 5
        assert columns(store, "consolidations") == [
            "id", "session", "begun", "requested_by"]
        assert store.inspect("SELECT session, begun, requested_by FROM "
                             "consolidations") == [
            ("s-1", "2026-12-13T04:00:00.000+08:00", requested_by)]
        with store.read() as unit:
            assert unit.latest_messages(10) == HELD
            assert unit.consolidation_requested_by("s-1") == requested_by
        assert store.inspect("SELECT count(*) FROM attachments") == [(0,)]
        assert store.inspect("PRAGMA integrity_check") == [("ok",)]
        assert store.inspect("PRAGMA foreign_key_check") == []
        # The session still open takes a file on its last message, and is
        # wrapped up with who requested it.
        with store.write() as unit:
            unit.add_attachment("f-1", "sent", None, "uploads/f-1.jpg",
                                "Quay.jpg", "image/jpeg", 10, 4, 3, NOON)
            unit.join_message(["f-1"], 2)
            unit.add_consolidation("s-2", LATER, "user")
        with store.read() as unit:
            assert unit.consolidation_requested_by("s-2") == "user"
            assert unit.messages([2])[0].attachments == (Attachment(
                "f-1", "sent", None, 2, 1, "uploads/f-1.jpg", "Quay.jpg",
                "image/jpeg", 10, 4, 3, NOON),)
    finally:
        store.close()


@pytest.mark.parametrize("version", [3, 4])
def test_an_upgraded_file_holds_what_a_built_one_holds(directory, key,
                                                       tmp_path, version):
    at_version(directory, key, version)
    upgraded = SqliteStore(directory, key)
    built = SqliteStore(tmp_path / "built", key)
    try:
        def shape(store):
            tables = [name for (name,) in store.inspect(
                "SELECT name FROM sqlite_master WHERE type = 'table' "
                "ORDER BY name")]
            return ({table: store.inspect(f"PRAGMA table_xinfo({table})")
                     for table in tables},
                    store.inspect("SELECT type, name FROM sqlite_master "
                                  "ORDER BY type, name"),
                    store.inspect("SELECT type, name, sql FROM sqlite_master "
                                  "WHERE tbl_name = 'attachments' "
                                  "ORDER BY type, name"))
        assert shape(upgraded) == shape(built)
        # The rule on who requested it holds in the upgraded file too, and
        # so do the rules of attachments.
        with pytest.raises(WriteRefusedError,
                           match="requested by the user or by the schedule"):
            with upgraded.write() as unit:
                unit.add_consolidation("s-2", LATER, "agent")
        with upgraded.write() as unit:
            unit.add_attachment("p-1", "presented", "c-2",
                                "outputs/notes.md", "notes.md",
                                "text/markdown", 10, None, None, NOON)
            unit.add_attachment("f-1", "sent", None, "uploads/f-1.jpg",
                                "Quay.jpg", "image/jpeg", 10, None, None,
                                NOON)
        for ids, message, rule in ((["p-1"], 2, "attachments_sender"),
                                   (["f-1"], 1, "attachments_session_open")):
            with pytest.raises(WriteRefusedError, match=rf"\({rule}\)$"):
                with upgraded.write() as unit:
                    unit.join_message(ids, message)
    finally:
        upgraded.close()
        built.close()


@pytest.mark.parametrize("version", [3, 4])
def test_an_upgrade_that_fails_leaves_the_file_at_its_version(
        directory, key, monkeypatch, version):
    # The last step fails, so that version 3's first step is undone too.
    at_version(directory, key, version)
    monkeypatch.setattr(schema, "UPGRADES", schema.UPGRADES | {
        4: schema.UPGRADES[4] + ("CREATE TABLE messages (x)",)})
    with pytest.raises(StatementError):
        SqliteStore(directory, key)
    raw = driver.connect(directory / "palace.db", key)
    try:
        assert raw.execute("PRAGMA user_version").fetchall() == [(version,)]
        assert [row[1] for row in raw.execute(
            "PRAGMA table_xinfo(consolidations)")] == [
            "id", "session", "begun", *(["requested_by"] * (version == 4))]
        assert "attachments" not in tables(raw)
    finally:
        raw.close()
    monkeypatch.undo()
    store = SqliteStore(directory, key)
    try:
        assert store.schema_version == 5
    finally:
        store.close()


def test_a_file_at_version_5_is_opened_as_it_is(directory, key):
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
        assert store.schema_version == 5
    finally:
        store.close()


def test_only_versions_3_and_4_are_upgraded():
    assert set(schema.UPGRADES) == {3, 4}
    assert all(statement.startswith("ALTER TABLE consolidations ADD COLUMN ")
               for statement in schema.UPGRADES[3])
    # Version 4 gains the attachments by the very statements that build
    # them: the table, its two indexes and its triggers.
    assert set(schema.UPGRADES[4]) <= set(schema.STATEMENTS)
    assert [statement.split()[:3] for statement in schema.UPGRADES[4]] == [
        ["CREATE", "TABLE", "attachments"],
        ["CREATE", "UNIQUE", "INDEX"],
        ["CREATE", "INDEX", "attachments_unattached"],
        ["CREATE", "TRIGGER", "attachments_attached_once"],
        ["CREATE", "TRIGGER", "attachments_attached"],
        ["CREATE", "TRIGGER", "attachments_fixed"],
        ["CREATE", "TRIGGER", "attachments_not_deleted"]]
