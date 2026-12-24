"""The conversation record's file: what its schema refuses, the steps that
make it, its key, why it cannot be used in each case, and the file opened
again once what failed is mended. Everything is on a real file under a key
of its own."""

import os
import shutil
import stat
import subprocess
import sys

import pytest
from sqlcipher3 import dbapi2 as sqlcipher

import theophilus.adapters.outbound.sqlite_conversation as adapter
from conversation_support import (  # noqa: F401
    WORDS,
    Kept,
    _conversed,
    file,
    kept,
    unfilled,
)
from theophilus.adapters.outbound.key_file import (
    KeyExists,
    create_conversation_key,
)
from theophilus.ports.conversation import ConversationUnavailable


def raw(kept, key=None):
    """The record's file, opened beside the adapter as SQL reaches it."""
    db = sqlcipher.connect(kept.file, isolation_level=None, timeout=0.1)
    db.execute(f"PRAGMA key = \"x'"
               f"{key or kept.keys.conversation.read_text()}'\"")
    db.execute("PRAGMA foreign_keys = ON")
    return db


def refusal(kept):
    """Why the record cannot be read now."""
    with pytest.raises(ConversationUnavailable) as raised:
        kept.record.read_messages(1)
    with pytest.raises(ConversationUnavailable) as again:
        kept.record.filled()
    assert raised.value.reason == again.value.reason
    return raised.value


# What the schema refuses.


@pytest.mark.parametrize("change", [
    "text = 'Another text.'", "id = 'other'", "name = 'Somebody'",
    "session = 's-open'", "time = '2026-12-03T00:00:00.000Z'",
    "utc_offset = 0", "place = 9", "sender = 'agent'", "job = 'other'",
    "conversation_id = NULL"])
def test_a_message_is_never_changed(kept, change):
    with pytest.raises(sqlcipher.IntegrityError, match="only the delivery"):
        raw(kept).execute(f"UPDATE messages SET {change} WHERE id = 'f-1'")


@pytest.mark.parametrize("statement", [
    "DELETE FROM messages WHERE id = 'f-1'",
    "DELETE FROM attachments WHERE id = '0000000000000001'",
    "UPDATE attachments SET name = 'x' WHERE id = '0000000000000001'",
    "UPDATE attachments SET message = NULL, position = NULL "
    "WHERE id = '0000000000000001'",
    "UPDATE attachments SET message = 'no such message', position = 1 "
    "WHERE id = '0000000000000006'"])
def test_a_message_is_never_deleted_and_keeps_its_files(kept, statement):
    with pytest.raises(sqlcipher.IntegrityError):
        raw(kept).execute(statement)


def test_every_message_is_undelivered_once_filled(kept):
    assert raw(kept).execute(
        "SELECT DISTINCT delivery, memory_id FROM messages").fetchall() == \
        [("undelivered", None)]


@pytest.mark.parametrize("delivery, memory_id, taken", [
    ("held", "'P-1'", True), ("set_aside", "NULL", True),
    ("undelivered", "NULL", True), ("held", "NULL", False),
    ("held", "''", False), ("undelivered", "'P-1'", False),
    ("set_aside", "'P-1'", False), ("lost", "NULL", False),
    ("NULL", "NULL", False)])
def test_only_a_held_message_has_the_memorys_id(kept, delivery, memory_id,
                                                taken):
    said = "NULL" if delivery == "NULL" else f"'{delivery}'"
    change = (f"UPDATE messages SET delivery = {said}, "
              f"memory_id = {memory_id} WHERE id = 'f-1'")
    if not taken:
        with pytest.raises(sqlcipher.IntegrityError):
            raw(kept).execute(change)
        return
    raw(kept).execute(change)
    [message] = [message for message in kept.record.read_messages(1000)
                 if message.id == "f-1"]
    assert (message.delivery, message.memory_id) == \
        (delivery, None if memory_id == "NULL" else "P-1")


# The steps.


def test_a_later_step_adds_to_a_file_and_keeps_what_it_holds(kept,
                                                             monkeypatch):
    before = kept.record.read_messages(1000)
    kept.record.close()
    monkeypatch.setattr(adapter, "STEPS", (
        *adapter.STEPS, ("CREATE TABLE later (id INTEGER) STRICT",),
        ("INSERT INTO later (id) VALUES (3)",)))
    later = Kept(kept.root)
    assert later.record.filled()
    assert later.record.read_messages(1000) == before
    db = raw(later)
    assert db.execute("PRAGMA user_version").fetchone() == (3,)
    assert db.execute("SELECT id FROM later").fetchall() == [(3,)]
    later.close()


def test_a_step_that_fails_leaves_the_file_as_it_was(kept, monkeypatch):
    kept.record.close()
    with monkeypatch.context() as patched:
        patched.setattr(adapter, "STEPS", (
            *adapter.STEPS, ("CREATE TABLE later (id INTEGER) STRICT",
                             "INSERT INTO nowhere VALUES (1)")))
        assert refusal(Kept(kept.root)).reason == "failed"
    again = Kept(kept.root)
    assert again.record.filled()
    assert raw(again).execute("PRAGMA user_version").fetchone() == (1,)
    again.close()


# The key, and who can read the file.


def test_the_file_is_its_owners_alone_and_holds_no_word_in_the_clear(kept):
    assert stat.S_IMODE(kept.file.stat().st_mode) == 0o600
    beside = [path for path in kept.root.iterdir()
              if path.name.startswith("conversation.db")]
    assert len(beside) > 1
    for path in beside:
        held = path.read_bytes()
        for word in (*WORDS, "SQLite format", "CREATE TABLE"):
            assert word.encode() not in held, (path.name, word)


def test_a_key_is_never_made_for_a_record_that_exists(kept):
    kept.keys.conversation.unlink()
    with pytest.raises(KeyExists):
        create_conversation_key(kept.keys.conversation, database=kept.file)
    assert not kept.keys.conversation.exists()


def key_lost(kept):
    kept.keys.conversation.unlink()


def key_open_to_others(kept):
    kept.keys.conversation.chmod(0o644)


def key_cut_short(kept):
    kept.keys.conversation.write_text("abc")


def key_of_another(kept):
    kept.keys.conversation.write_text("ab" * 32)


def first_page_damaged(kept):
    damage(kept, 200)


def every_page_but_the_first_damaged(kept):
    size = kept.file.stat().st_size
    for at in range(4096, size, 4096):
        damage(kept, at + 100)


def damage(kept, at):
    with open(kept.file, "r+b") as held:
        held.seek(at)
        held.write(os.urandom(64))


def cut_short(kept):
    os.truncate(kept.file, kept.file.stat().st_size // 2)


def not_a_database(kept):
    kept.file.write_bytes(b"A letter, and no database at all.\n" * 200)


def newer(kept):
    raw(kept).execute(f"PRAGMA user_version = {len(adapter.STEPS) + 1}")


def of_another_program(kept):
    raw(kept).execute("PRAGMA application_id = 7")


def not_ours_to_open(kept):
    kept.file.chmod(0)


CAUSES = [
    (key_lost, "key_missing"), (key_open_to_others, "key_refused"),
    (key_cut_short, "key_refused"), (key_of_another, "key_or_file"),
    (first_page_damaged, "key_or_file"),
    (every_page_but_the_first_damaged, "key_or_file"), (cut_short, "key_or_file"),
    (not_a_database, "key_or_file"), (newer, "other_version"),
    (of_another_program, "other_program"), (not_ours_to_open, "no_access")]


@pytest.mark.parametrize("cause, reason", CAUSES,
                         ids=[cause.__name__ for cause, _ in CAUSES])
def test_what_cannot_be_opened_says_why_and_is_left_as_it_was(kept, cause,
                                                              reason):
    kept.record.close()
    cause(kept)
    mode = kept.file.stat().st_mode
    held = None if mode & 0o400 == 0 else kept.file.read_bytes()
    beside = sorted(path.name for path in kept.root.iterdir())
    found = refusal(reopened(kept))
    assert found.reason == reason
    assert held is None or kept.file.read_bytes() == held
    assert sorted(path.name for path in kept.root.iterdir()) == beside
    # Nothing it says holds a key or a word of the conversation.
    key = kept.keys.conversation
    said = str(found) + repr(found.__cause__)
    if key.exists():
        assert key.read_text() not in said
    for word in WORDS:
        assert word not in said


def reopened(kept):
    """kept with a new adapter on its file, and no key made."""
    kept.record = adapter.SqliteConversation(kept.root, kept.keys)
    return kept


def test_a_file_another_process_holds_is_in_use(kept, monkeypatch):
    kept.record.close()
    monkeypatch.setattr(adapter, "BUSY_TIMEOUT", 0.05)
    reopened(kept)
    holding = raw(kept)
    holding.execute("BEGIN IMMEDIATE")
    with pytest.raises(ConversationUnavailable) as raised:
        kept.record.add_waiting(file(8))
    assert raised.value.reason == "in_use"
    # A read is not held up, and the write is taken once the file is free.
    assert kept.record.read_messages(1)
    holding.execute("ROLLBACK")
    kept.record.add_waiting(file(8))


def test_a_full_disk_is_told_and_the_reads_go_on(kept):
    kept.record.filled()
    pages = kept.record._connection.execute(
        "PRAGMA page_count").fetchone()[0]
    kept.record._connection.execute(f"PRAGMA max_page_count = {pages}")
    with pytest.raises(ConversationUnavailable) as raised:
        for number in range(8, 2000):
            kept.record.add_waiting(file(number))
    assert raised.value.reason == "disk_full"
    assert kept.record.read_messages(1)


def test_a_record_closed_says_so_and_closes_twice(kept):
    kept.record.close()
    kept.record.close()
    assert refusal(kept).reason == "closed"


# Opened again.


def test_a_key_put_back_opens_the_file_with_nothing_else_done(kept):
    key = kept.keys.conversation.read_text()
    kept.record.close()
    reopened(kept)
    kept.keys.conversation.unlink()
    assert refusal(kept).reason == "key_missing"
    kept.keys.conversation.write_text(key)
    kept.keys.conversation.chmod(0o600)
    assert kept.record.filled() and kept.record.read_messages(1)


def test_a_file_put_in_the_place_of_the_open_one_is_opened(kept, tmp_path):
    # With no log beside it, as one a stop closed has none: the log of the
    # file that was open is no part of it.
    copy = tmp_path / "copy.db"
    raw(kept).execute("PRAGMA wal_checkpoint(TRUNCATE)")
    shutil.copy(kept.file, copy)
    kept.record.add_waiting(file(9))
    opened = kept.record.openings
    assert kept.record.attachment(file(9).id) is not None
    copy.chmod(0o600)
    for beside in ("-wal", "-shm"):
        (kept.root / f"conversation.db{beside}").unlink()
    copy.replace(kept.file)
    assert kept.record.attachment(file(9).id) is None
    assert kept.record.openings == opened + 1


def test_a_file_taken_away_is_no_record_and_asking_makes_none(kept):
    kept.record.filled()
    kept.file.unlink()
    assert kept.record.filled() is False
    assert not kept.file.exists()
    with pytest.raises(ConversationUnavailable):
        kept.record.read_messages(1)
    # The next fill is a new file's, whatever the old one left beside it.
    assert kept.record.fill((), (), ()) == 0
    assert kept.record.read_messages(1) == ()
    assert kept.again().record.filled()


def test_a_file_that_holds_nothing_yet_is_no_record(tmp_path):
    made = Kept(tmp_path / "theo")
    made.file.touch(0o600)
    assert made.record.filled() is False
    assert made.file.stat().st_size == 0
    assert made.record.fill((), (), ()) == 0
    made.close()


def test_a_folder_that_takes_no_file_leaves_no_record(tmp_path):
    made = Kept(tmp_path / "theo")
    made.root.chmod(0o500)
    try:
        assert made.record.filled() is False
        with pytest.raises(ConversationUnavailable) as raised:
            made.record.fill((), (), ())
        assert raised.value.reason == "no_access"
        assert made.record.filled() is False
    finally:
        made.root.chmod(0o700)


def test_a_folder_that_cannot_be_looked_into_may_hold_a_record(kept):
    kept.record.close()
    reopened(kept)
    kept.root.chmod(0)
    try:
        assert refusal(kept).reason == "no_access"
    finally:
        kept.root.chmod(0o700)
    assert kept.record.filled()


def test_a_file_in_the_folders_place_holds_no_record(tmp_path):
    (tmp_path / "taken").write_text("a file")
    made = Kept(tmp_path / "theo")
    record = adapter.SqliteConversation(tmp_path / "taken", made.keys)
    assert record.filled() is False
    with pytest.raises(ConversationUnavailable) as raised:
        record.fill((), (), ())
    assert raised.value.reason == "no_access"
    made.close()


def test_what_a_stop_left_in_the_log_beside_the_file_is_read(kept):
    """A process killed after a write, with the log's index gone too, as it
    is where the two files alone are copied back."""
    kept.record.close()
    child = subprocess.run([sys.executable, "-c", f"""
import os, sys
sys.path[:0] = {[str(path) for path in sys.path]!r}
from pathlib import Path
from conversation_support import Kept, file
kept = Kept(Path({str(kept.root)!r}))
kept.record.add_waiting(file(9))
os.kill(os.getpid(), 9)
"""])
    assert child.returncode == -9
    assert (kept.root / "conversation.db-wal").stat().st_size
    (kept.root / "conversation.db-shm").unlink()
    again = Kept(kept.root)
    assert again.record.attachment(file(9).id) is not None
    again.close()
