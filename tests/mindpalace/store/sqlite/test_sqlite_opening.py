"""Opening the SQLite adapter: the files it makes and their modes, the
connection's configuration, version 5 whole, an empty file built in one
transaction, a file at version 3 or 4 upgraded to it in one transaction,
and any other file refused unchanged, a file at version 2 among them."""

import shutil
import stat
from datetime import datetime, timedelta, timezone

import pytest

from mindpalace.errors import SchemaVersionError, WrongKeyError
from mindpalace.keys import generate_key
from mindpalace.store.port import Naming, StatementError
from mindpalace.store.sqlite import SqliteStore, driver, schema

NOON = datetime(2026, 12, 7, 12, 0, tzinfo=timezone(timedelta(hours=8)))

TABLES = {
    "messages", "consolidations", "tasks", "entities", "relationships",
    "settings", "episodes", "episode_entities", "events", "event_changes",
    "profile_history", "patterns", "pattern_episodes", "summaries",
    "contexts", "attachments"}

INDEXES = {
    "messages_by_session", "messages_by_instant",
    "messages_by_conversation_id", "tasks_by_state", "tasks_one_running",
    "tasks_by_parent",
    "tasks_by_consolidation", "episodes_by_period", "episodes_by_start",
    "episodes_by_event", "episodes_by_task", "episode_entities_by_entity",
    "events_by_period", "events_by_start", "events_by_task",
    "event_changes_by_event", "event_changes_by_entity",
    "event_changes_by_relationship", "relationships_by_b",
    "profile_history_by_entity", "profile_history_by_relationship",
    "patterns_by_week", "patterns_by_entity", "summaries_stale",
    "attachments_by_message", "attachments_unattached"}

COLUMNS = {
    "messages": ["id", "session", "time", "instant", "sender", "text", "job",
                 "conversation_id"],
    "consolidations": ["id", "session", "begun", "requested_by"],
    "tasks": ["id", "kind", "state", "input", "output", "parent",
              "consolidation", "attempts", "error", "reasons", "usage",
              "created", "started", "finished"],
    "entities": ["id", "name", "name_key", "aliases", "index_line",
                 "profile", "profile_time", "profile_through", "task",
                 "profile_task"],
    "relationships": ["id", "entity_a", "entity_b", "index_line", "profile",
                      "profile_time", "profile_through", "task",
                      "profile_task"],
    "settings": ["id", "agent_entity", "user_entity", "day_start_hour",
                 "segment_tokens", "overlap_tokens", "agent_profile_tokens",
                 "user_profile_tokens", "parties_profile_tokens",
                 "profile_tokens", "entity_index_tokens",
                 "day_summaries_tokens", "yesterday_and_today_tokens",
                 "recent_messages_tokens", "rollup_max_tasks"],
    "episodes": ["id", "starts", "start_instant", "ends", "end_instant",
                 "period_kind", "period_first_day", "sentence", "kind",
                 "message", "event", "replaces", "replaced_by", "task"],
    "episode_entities": ["episode", "entity"],
    "events": ["id", "starts", "start_instant", "ends", "end_instant",
               "period_kind", "period_first_day", "text", "replaces",
               "replaced_by", "task"],
    "event_changes": ["id", "event", "entity", "relationship"],
    "profile_history": ["id", "entity", "relationship", "time", "text",
                        "event", "task"],
    "patterns": ["id", "entity", "week", "text", "written", "task",
                 "replaced_by"],
    "pattern_episodes": ["pattern", "episode"],
    "summaries": ["id", "kind", "first_day", "text", "stale", "written",
                  "task"],
    "contexts": ["id", "session", "position", "name", "part_group", "text",
                 "built"],
    "attachments": ["id", "direction", "turn", "message", "position", "path",
                    "name", "media_type", "bytes", "width", "height", "time"],
}


def files(directory):
    return {path.name: path.read_bytes() for path in directory.iterdir()}


def mode(path):
    return stat.S_IMODE(path.stat().st_mode)


def test_the_first_opening_makes_the_directory_and_its_files_for_their_owner(
        directory, key):
    assert not directory.exists()
    store = SqliteStore(directory, key)
    try:
        with store.write() as unit:
            unit.add_message("s", NOON, "user", "Hello.", None, None)
        assert mode(directory) == 0o700
        assert set(files(directory)) == {"palace.db", "palace.db-wal",
                                         "palace.db-shm"}
        for name in ("palace.db", "palace.db-wal", "palace.db-shm"):
            assert mode(directory / name) == 0o600
    finally:
        store.close()
    assert set(files(directory)) == {"palace.db"}


def test_the_directorys_parent_must_exist(tmp_path, key):
    directory = tmp_path / "missing" / ".mindpalace"
    with pytest.raises(FileNotFoundError):
        SqliteStore(directory, key)
    assert not (tmp_path / "missing").exists()


def test_an_existing_directory_keeps_its_mode(directory, key):
    directory.mkdir()
    directory.chmod(0o750)
    SqliteStore(directory, key).close()
    assert mode(directory) == 0o750


def test_an_existing_file_keeps_its_mode(directory, key):
    directory.mkdir()
    (directory / "palace.db").touch()
    (directory / "palace.db").chmod(0o640)
    SqliteStore(directory, key).close()
    assert mode(directory / "palace.db") == 0o640


@pytest.mark.parametrize("opening", ["first", "again"])
def test_the_connection_is_configured_on_every_opening(directory, key,
                                                       opening):
    if opening == "again":
        SqliteStore(directory, key).close()
    store = SqliteStore(directory, key)
    try:
        assert store.inspect("PRAGMA journal_mode") == [("wal",)]
        assert store.inspect("PRAGMA synchronous") == [(2,)]  # FULL
        assert store.inspect("PRAGMA fullfsync") == [(1,)]
        assert store.inspect("PRAGMA checkpoint_fullfsync") == [(1,)]
        assert store.inspect("PRAGMA foreign_keys") == [(1,)]
        assert store.inspect("PRAGMA recursive_triggers") == [(1,)]
        assert store.inspect("PRAGMA temp_store") == [(2,)]  # MEMORY
        assert store.inspect("PRAGMA busy_timeout") == [(5000,)]
        with store.write() as unit:
            assert unit._rows("PRAGMA query_only") == [(0,)]
    finally:
        store.close()


def test_the_file_is_this_mind_palaces_at_version_5(store):
    assert store.inspect("PRAGMA user_version") == [(5,)]


def test_the_schema_version_is_read_from_the_file(store, key):
    assert store.schema_version == schema.VERSION == 5
    raw = driver.connect(store.path, key)
    try:
        raw.execute("PRAGMA user_version = 7")
    finally:
        raw.close()
    assert store.schema_version == 7
    assert store.inspect("PRAGMA application_id") == [(0x4D494E44,)]
    assert schema.APPLICATION_ID == 0x4D494E44 and schema.VERSION == 5


def test_version_5_holds_its_tables_with_their_columns(store):
    tables = {name for (name,) in store.inspect(
        "SELECT name FROM sqlite_master WHERE type = 'table' "
        "AND name NOT LIKE '%fts%'")}
    assert tables == TABLES
    for table, columns in COLUMNS.items():
        found = [row[1] for row in store.inspect(
            f"PRAGMA table_xinfo({table})")]
        assert found == columns, table


def test_every_table_is_strict(store):
    for table in TABLES:
        [(sql,)] = store.inspect(
            "SELECT sql FROM sqlite_master WHERE name = ?", (table,))
        assert sql.rstrip().endswith(("STRICT", "STRICT, WITHOUT ROWID")), \
            table


def test_version_5_holds_its_twenty_six_indexes(store):
    indexes = {name for (name,) in store.inspect(
        "SELECT name FROM sqlite_master WHERE type = 'index' "
        "AND name NOT LIKE 'sqlite_autoindex%'")}
    assert indexes == INDEXES and len(INDEXES) == 26


def test_the_four_full_text_indexes_stem_and_fold_and_keep_no_copy(store):
    found = dict(store.inspect(
        "SELECT name, sql FROM sqlite_master WHERE type = 'table' "
        "AND sql LIKE 'CREATE VIRTUAL TABLE%'"))
    assert set(found) == {"episodes_fts", "events_fts", "entities_fts",
                          "relationships_fts"}
    for name, sql in found.items():
        table = name.removesuffix("_fts")
        assert f"content = '{table}'" in sql
        assert "content_rowid = 'id'" in sql
        assert "tokenize = 'porter unicode61 remove_diacritics 2'" in sql


def test_the_full_text_indexes_keep_in_step_with_every_write(store):
    with store.write() as unit:
        id = unit.add_entity("Élodie Roux", "élodie roux", ["Lodie"],
                             "A glassblower, running a kiln.", None)
        other = unit.add_entity("Theo", "theo", (), "", None)
        unit.add_relationship(id, other, None)

    def found(index, words):
        return [row for (row,) in store.inspect(
            f"SELECT rowid FROM {index} WHERE {index} MATCH ?", (words,))]

    assert found("entities_fts", "elodie") == [id]
    assert found("entities_fts", "lodie") == [id]
    assert found("entities_fts", "runs") == [id]
    with store.write() as unit:
        unit.rename_entities([Naming(id, "Odile Brandt", "odile brandt",
                                     ("Élodie Roux",))])
    assert found("entities_fts", "odile") == [id]
    assert found("entities_fts", "lodie") == []
    assert found("entities_fts", "elodie") == [id]
    with store.write() as unit:
        unit._rows("UPDATE relationships SET index_line = 'Cousins, "
                   "glassblowers both.'")
        unit._rows("INSERT INTO tasks (kind, input, created) VALUES "
                   "('extract', '{}', '2026-12-07T12:00:00.000+08:00')")
        unit._rows("INSERT INTO messages (session, time, sender, text) "
                   "VALUES ('s', '2026-12-07T12:00:00.000+08:00', 'user', "
                   "'I fired the kiln.')")
        unit._rows("INSERT INTO episodes (starts, ends, period_kind, "
                   "period_first_day, sentence, kind, message, task) VALUES "
                   "('2026-12-07T12:00:00.000+08:00', "
                   "'2026-12-07T12:00:00.000+08:00', 'day', '2026-12-07', "
                   "'Odile fired the kiln.', 'happening', 1, 1)")
        unit._rows("INSERT INTO events (starts, ends, period_kind, "
                   "period_first_day, text, task) VALUES "
                   "('2026-12-07T12:00:00.000+08:00', "
                   "'2026-12-07T12:00:00.000+08:00', 'day', '2026-12-07', "
                   "'Odile opened a studio.', 1)")
    assert found("relationships_fts", "glassblower") == [1]
    assert found("episodes_fts", "fired") == [1]
    assert found("events_fts", "studios") == [1]


def test_an_empty_file_is_built(directory, key):
    directory.mkdir()
    (directory / "palace.db").touch()
    store = SqliteStore(directory, key)
    try:
        assert store.inspect("PRAGMA user_version") == [(5,)]
    finally:
        store.close()


def test_a_build_that_fails_leaves_the_file_empty(directory, key,
                                                  monkeypatch):
    monkeypatch.setattr(schema, "STATEMENTS",
                        schema.STATEMENTS + ("CREATE TABLE messages (x)",))
    with pytest.raises(StatementError):
        SqliteStore(directory, key)
    raw = driver.connect(directory / "palace.db", key)
    try:
        assert raw.execute("SELECT count(*) FROM sqlite_master").fetchall() \
            == [(0,)]
        assert raw.execute("PRAGMA user_version").fetchall() == [(0,)]
        assert raw.execute("PRAGMA application_id").fetchall() == [(0,)]
    finally:
        raw.close()
    monkeypatch.undo()
    store = SqliteStore(directory, key)
    try:
        assert store.inspect("PRAGMA user_version") == [(5,)]
    finally:
        store.close()


def _raw(directory, key, *statements):
    """A file made by the driver alone, as another program would make it,
    with no journal left beside it."""
    directory.mkdir(exist_ok=True)
    raw = driver.connect(directory / "palace.db", key)
    try:
        for statement in statements:
            raw.execute(statement)
    finally:
        raw.close()


@pytest.mark.parametrize("statements, said", [
    (("CREATE TABLE notes (text TEXT)",), "not this Mind Palace's"),
    (("PRAGMA application_id = 305419896", "PRAGMA user_version = 3",
      "CREATE TABLE messages (text TEXT)"), "not this Mind Palace's"),
    ((f"PRAGMA application_id = {0x4D494E44}", "PRAGMA user_version = 6",
      "CREATE TABLE messages (text TEXT)"), "schema version 6"),
    ((f"PRAGMA application_id = {0x4D494E44}", "PRAGMA user_version = 2",
      "CREATE TABLE messages (text TEXT)"), "schema version 2"),
    ((f"PRAGMA application_id = {0x4D494E44}",), "schema version 0"),
], ids=["another-programs", "another-application-id", "a-newer-version",
        "the-version-before", "this-application-id-at-no-version"])
def test_a_file_not_this_schemas_at_its_version_is_refused_unchanged(
        directory, key, statements, said):
    _raw(directory, key, *statements)
    before = files(directory)
    with pytest.raises(SchemaVersionError, match=said):
        SqliteStore(directory, key)
    assert files(directory) == before


def _crashed(directory, key, *statements):
    """A file made by the driver alone whose last writes are still in the
    log beside it, as a crash leaves it."""
    directory.mkdir(exist_ok=True)
    source = directory.parent / "source"
    source.mkdir()
    raw = driver.connect(source / "palace.db", key)
    try:
        raw.execute("PRAGMA journal_mode = WAL").fetchall()
        raw.execute("PRAGMA wal_autocheckpoint = 0")
        for statement in statements:
            raw.execute(statement)
        for name in ("palace.db", "palace.db-wal"):
            shutil.copy(source / name, directory / name)
    finally:
        raw.close()


NEWER = (f"PRAGMA application_id = {0x4D494E44}", "PRAGMA user_version = 6",
         "CREATE TABLE messages (text TEXT)",
         "INSERT INTO messages VALUES ('Held.')")
BEFORE = (f"PRAGMA application_id = {0x4D494E44}", "PRAGMA user_version = 2",
          "CREATE TABLE messages (text TEXT)",
          "INSERT INTO messages VALUES ('Held.')")
FOREIGN = ("PRAGMA application_id = 305419896", "PRAGMA user_version = 3",
           "CREATE TABLE messages (text TEXT)",
           "INSERT INTO messages VALUES ('Held.')")


@pytest.mark.parametrize("statements, same_key, raised", [
    (NEWER, True, SchemaVersionError), (BEFORE, True, SchemaVersionError),
    (FOREIGN, True, SchemaVersionError), (NEWER, False, WrongKeyError)],
    ids=["newer-version", "the-version-before", "another-application-id",
         "wrong-key"])
def test_a_file_refused_is_left_byte_for_byte_with_the_log_a_crash_left(
        directory, key, statements, same_key, raised):
    _crashed(directory, key, *statements)
    names = ("palace.db", "palace.db-wal")
    before = {name: (directory / name).read_bytes() for name in names}
    with pytest.raises(raised):
        SqliteStore(directory, key if same_key else generate_key())
    assert {name: (directory / name).read_bytes() for name in names} == \
        before


def test_a_directory_whose_name_holds_the_marks_of_a_uri_opens(tmp_path,
                                                              key):
    directory = tmp_path / "a b?c#d%20e"
    SqliteStore(directory, key).close()
    store = SqliteStore(directory, key)
    try:
        assert store.schema_version == 5
    finally:
        store.close()
    assert {path.name for path in directory.iterdir()} == {"palace.db"}


@pytest.mark.parametrize("version", [2, 6], ids=["before", "newer"])
def test_a_file_at_another_version_of_its_own_is_refused_unchanged(
        directory, key, version):
    SqliteStore(directory, key).close()
    raw = driver.connect(directory / "palace.db", key)
    raw.execute(f"PRAGMA user_version = {version}")
    raw.close()
    before = files(directory)
    with pytest.raises(SchemaVersionError) as refused:
        SqliteStore(directory, key)
    assert str(refused.value) == (
        f"this database is at schema version {version}, and this Mind "
        "Palace opens version 5 alone, and upgrades versions 3 and 4 to "
        "it")
    assert files(directory) == before


def test_reopening_keeps_everything_and_builds_nothing(directory, key):
    store = SqliteStore(directory, key)
    with store.write() as unit:
        unit.add_message("s", NOON, "user", "Kept.", None, None)
    schema_before = store.inspect("SELECT type, name, sql FROM sqlite_master")
    store.close()
    store = SqliteStore(directory, key)
    try:
        assert store.inspect("SELECT type, name, sql FROM sqlite_master") \
            == schema_before
        assert store.inspect("SELECT text FROM messages") == [("Kept.",)]
    finally:
        store.close()


def test_closing_twice_does_nothing_and_the_repr_says_whether_it_is_open(
        store, key):
    assert repr(store).endswith("palace.db' open>")
    store.close()
    store.close()
    assert repr(store).endswith("palace.db' closed>")
    assert key not in repr(store)


def test_a_store_is_not_closed_while_a_unit_is_open(store):
    with store.read():
        with pytest.raises(StatementError):
            store.close()
    store.close()
