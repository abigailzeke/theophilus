"""The evidence that palace.db is encrypted at rest: no recorded byte is in
its files in clear, the standard library's sqlite3 cannot read them, a
wrong key is refused with the data left as it was, after a crash too, and
the key is checked before anything is made and written nowhere."""

import hashlib
import logging
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from mindpalace.errors import InvalidKeyError, MindPalaceError, WrongKeyError
from mindpalace.keys import generate_key
from mindpalace.store.sqlite import SqliteStore, driver

WORDS = "Quillback fourteen lanterns over Tanjong Rhu, said Ottoline Vasquez."
SESSION = "session-marmalade-0042"
NOON = datetime(2026, 12, 4, 12, 0, tzinfo=timezone(timedelta(hours=8)))
SECRETS = (WORDS, "Quillback", "Ottoline", "Marisol Okafor", "Okafor",
           SESSION, "2026-12-04T12:00:00.000+08:00", "segment-lantern")


def recorded(store):
    with store.write() as unit:
        unit.add_message(SESSION, NOON, "user", WORDS, None, None)
        unit.add_entity("Marisol Okafor", "marisol okafor", ["Okafor"],
                        "Ottoline's neighbour.", None)
        unit.add_task("extract", {"note": "segment-lantern"}, NOON)


def files(directory):
    return {path.name: path.read_bytes() for path in directory.iterdir()}


def fingerprint(directory):
    return {name: hashlib.sha256(content).hexdigest()
            for name, content in files(directory).items()}


def test_no_recorded_byte_is_in_the_files_in_clear(directory, key):
    store = SqliteStore(directory, key)
    recorded(store)
    while_open = files(directory)
    store.close()
    after_close = files(directory)
    assert "palace.db-wal" in while_open
    assert set(after_close) == {"palace.db"}
    for snapshot in (while_open, after_close):
        for name, content in snapshot.items():
            for secret in SECRETS:
                assert secret.encode() not in content, (name, secret)
                assert secret.encode("utf-16-le") not in content, name


def _refused_by_sqlite3(path):
    plain = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        with pytest.raises(sqlite3.DatabaseError, match="not a database"):
            plain.execute("SELECT count(*) FROM sqlite_master").fetchall()
    finally:
        plain.close()


def test_the_standard_librarys_sqlite3_cannot_read_the_files(directory, key):
    store = SqliteStore(directory, key)
    recorded(store)
    _refused_by_sqlite3(directory / "palace.db")
    store.close()
    _refused_by_sqlite3(directory / "palace.db")


def test_a_wrong_key_is_refused_and_the_files_are_left_as_they_were(
        directory, key):
    store = SqliteStore(directory, key)
    recorded(store)
    store.close()
    before = fingerprint(directory)
    wrong = generate_key()
    with pytest.raises(WrongKeyError) as refused:
        SqliteStore(directory, wrong)
    assert wrong not in str(refused.value) and key not in str(refused.value)
    assert fingerprint(directory) == before
    store = SqliteStore(directory, key)
    try:
        assert store.inspect("SELECT text FROM messages") == [(WORDS,)]
    finally:
        store.close()


def test_a_wrong_key_after_a_crash_leaves_every_row_for_the_right_key(
        tmp_path, directory, key):
    # The files of an open store, copied as they are, are what a crash
    # leaves: committed pages still in the log.
    crashed = tmp_path / "crashed" / ".mindpalace"
    crashed.mkdir(parents=True)
    store = SqliteStore(directory, key)
    recorded(store)
    for name, content in files(directory).items():
        (crashed / name).write_bytes(content)
    store.close()
    assert "palace.db-wal" in files(crashed)
    with pytest.raises(WrongKeyError):
        SqliteStore(crashed, generate_key())
    store = SqliteStore(crashed, key)
    try:
        assert store.inspect("SELECT text FROM messages") == [(WORDS,)]
        assert store.inspect("PRAGMA integrity_check") == [("ok",)]
    finally:
        store.close()


def test_a_wrong_key_is_refused_while_the_store_is_open(store):
    recorded(store)
    with pytest.raises(WrongKeyError):
        SqliteStore(store.directory, generate_key())
    with store.write() as unit:
        unit.add_message(SESSION, NOON, "agent", "Still here.", None, None)
    assert len(store.inspect("SELECT id FROM messages")) == 2


def test_a_plain_sqlite_database_is_refused_and_left_as_it_was(directory,
                                                              key):
    directory.mkdir()
    plain = sqlite3.connect(directory / "palace.db")
    plain.execute("CREATE TABLE messages (text TEXT)")
    plain.commit()
    plain.close()
    before = fingerprint(directory)
    with pytest.raises(WrongKeyError):
        SqliteStore(directory, key)
    assert fingerprint(directory) == before


def test_the_key_is_written_nowhere(directory, key):
    store = SqliteStore(directory, key)
    recorded(store)
    while_open = files(directory)
    store.close()
    for snapshot in (while_open, files(directory)):
        for name, content in snapshot.items():
            assert key.encode() not in content, name
            assert key.upper().encode() not in content, name
            assert bytes.fromhex(key) not in content, name


def test_the_key_is_not_logged(directory, key, caplog):
    caplog.set_level(logging.DEBUG)
    store = SqliteStore(directory, key)
    recorded(store)
    store.close()
    assert key not in caplog.text and key.upper() not in caplog.text


def test_upper_and_lower_case_are_one_key(directory, key):
    store = SqliteStore(directory, key.upper())
    recorded(store)
    store.close()
    store = SqliteStore(directory, key)
    try:
        assert store.inspect("SELECT text FROM messages") == [(WORDS,)]
    finally:
        store.close()


@pytest.mark.parametrize("bad", [
    None, 42, b"\x00" * 32, bytes.fromhex("ab" * 32), "ab" * 31, "ab" * 33,
    "g" * 64, " " + "ab" * 32, "ab" * 32 + "\n", "",
    "x'" + "ab" * 31 + "'"])
def test_a_key_of_another_form_is_refused_before_anything_is_made(
        directory, bad):
    with pytest.raises(InvalidKeyError) as refused:
        SqliteStore(directory, bad)
    assert isinstance(refused.value, MindPalaceError)
    assert isinstance(refused.value, ValueError)
    assert not directory.exists()
    if isinstance(bad, str) and bad.strip():
        assert bad.strip() not in str(refused.value)


@pytest.mark.parametrize("bad", [
    None, "ab" * 31, "ab" * 32 + "'", "ab" * 31 + "'\"",
    "00'\"; ATTACH DATABASE 'plain.db' AS plain; --", "٠" * 64])
def test_the_driver_refuses_a_key_of_another_form_before_any_statement(
        tmp_path, bad):
    # The driver builds the statement that holds the key, so it checks the
    # key itself, whatever its caller has checked.
    with pytest.raises(InvalidKeyError):
        driver.connect(tmp_path / "palace.db", bad)
    assert list(tmp_path.iterdir()) == []


def test_the_database_is_sqlcipher_4_with_full_text_search(store):
    [(version,)] = store.inspect("PRAGMA cipher_version")
    assert version.startswith("4.")
    assert store.inspect(
        "SELECT sqlite_compileoption_used('ENABLE_FTS5')") == [(1,)]


# The first SQLite whose aggregates take an ORDER BY, by which a page of
# messages is read with each one's attachments in their order.
ORDERED_AGGREGATES = (3, 44, 0)


def test_the_databases_sqlite_orders_what_an_aggregate_gathers(store):
    [(version,)] = store.inspect("SELECT sqlite_version()")
    assert tuple(int(part) for part in version.split(".")[:3]) >= \
        ORDERED_AGGREGATES
    assert store.inspect(
        "SELECT json_group_array(value ORDER BY value DESC) "
        "FROM json_each('[2, 3, 1]')") == [("[3,2,1]",)]
