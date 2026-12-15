"""The read-only inspection, off the port, for tests and the evaluation set
alone: it gives the rows of one statement that reads, and refuses before it
runs any statement that would write, attach a file, change the
connection's settings or end the transaction."""

from datetime import datetime, timedelta, timezone

import pytest

from mindpalace.errors import WriteRefusedError
from mindpalace.store.port import StatementError

NOON = datetime(2026, 12, 7, 12, 0, tzinfo=timezone(timedelta(hours=8)))


def test_an_inspection_gives_the_rows_of_a_read(store):
    with store.write() as unit:
        unit.add_message("s", NOON, "user", "Hello.", None, "c-1")
    assert store.inspect("SELECT session, time, text, conversation_id "
                         "FROM messages WHERE sender = ?", ("user",)) == \
        [("s", "2026-12-07T12:00:00.000+08:00", "Hello.", "c-1")]


def test_an_inspection_reads_a_pragma_and_a_pragma_that_reads_a_table(store):
    assert store.inspect("PRAGMA foreign_keys") == [(1,)]
    assert [row[1] for row in store.inspect(
        "PRAGMA table_info(consolidations)")] == ["id", "session", "begun",
                                                  "requested_by"]
    assert store.inspect("PRAGMA integrity_check") == [("ok",)]


@pytest.mark.parametrize("statement", [
    "INSERT INTO tasks (kind, input, created) "
    "VALUES ('extract', '{}', '2026-12-07T12:00:00.000+08:00')",
    "UPDATE settings SET segment_tokens = 5",
    "DELETE FROM settings",
    "CREATE TABLE notes (text TEXT)",
    "PRAGMA foreign_keys = OFF",
    "PRAGMA user_version = 7",
    "PRAGMA query_only = OFF",
    "COMMIT",
    "SAVEPOINT inside",
], ids=["insert", "update", "delete", "create", "pragma-foreign-keys",
        "pragma-version", "pragma-query-only", "commit", "savepoint"])
def test_an_inspection_refuses_what_does_not_only_read(store, statement):
    before = store.inspect("SELECT * FROM settings")
    with pytest.raises(WriteRefusedError):
        store.inspect(statement)
    assert store.inspect("SELECT * FROM settings") == before
    assert store.inspect("PRAGMA foreign_keys") == [(1,)]
    assert store.inspect("PRAGMA user_version") == [(4,)]
    assert store.inspect("SELECT count(*) FROM tasks") == [(0,)]
    with store.write() as unit:
        assert unit._rows("PRAGMA query_only") == [(0,)]


@pytest.mark.parametrize("statement", [
    "PRAGMA wal_checkpoint", "PRAGMA main.wal_checkpoint",
    "PRAGMA cipher_migrate"])
def test_an_inspection_refuses_a_pragma_that_acts_when_given_nothing(
        store, statement):
    # A checkpoint given no mode copies the log's pages into the file.
    with store.write() as unit:
        unit.add_message("s", NOON, "user", "Hello.", None, None)
    before = (store.directory / "palace.db").read_bytes()
    with pytest.raises(WriteRefusedError):
        store.inspect(statement)
    assert (store.directory / "palace.db").read_bytes() == before


def test_an_inspection_attaches_no_file(store, tmp_path):
    with pytest.raises(WriteRefusedError):
        store.inspect("ATTACH DATABASE ? AS other",
                      (str(tmp_path / "other.db"),))
    assert not (tmp_path / "other.db").exists()


def test_a_statement_an_inspection_cannot_run_is_a_fault_of_code(store):
    with pytest.raises(StatementError):
        store.inspect("SELECT nothing FROM nowhere")


def test_an_inspection_is_a_unit_of_its_own(store):
    with store.write():
        with pytest.raises(StatementError):
            store.inspect("SELECT 1")
    assert store.inspect("SELECT 1") == [(1,)]


def test_after_a_refused_inspection_the_store_writes(store):
    with pytest.raises(WriteRefusedError):
        store.inspect("DELETE FROM settings")
    with store.write() as unit:
        unit.add_message("s", NOON, "user", "Hello.", None, None)
    assert store.inspect("SELECT count(*) FROM messages") == [(1,)]
