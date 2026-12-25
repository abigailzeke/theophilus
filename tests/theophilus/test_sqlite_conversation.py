"""The conversation record's file: what its schema refuses, the steps that
make it, its key, why it cannot be used in each case, and the file opened
again once what failed is mended. Everything is on a real file under a key
of its own."""

import contextlib
import errno
import json
import os
import random
import resource
import shutil
import signal
import stat
import subprocess
import sys
import threading
import types
from dataclasses import replace

import pytest
from sqlcipher3 import dbapi2 as sqlcipher

import theophilus.adapters.outbound.sqlite_conversation as adapter
from conversation_support import (  # noqa: F401
    WORDS,
    Kept,
    _conversed,
    file,
    kept,
    recorded,
    unfilled,
)
from theophilus.adapters.outbound.key_file import (
    KeyExists,
    create_conversation_key,
)
from theophilus.ports.conversation import (
    ConversationUnavailable,
    RecordedEnding,
    Unreplied,
)
from theophilus.ports.provider import USER_STOPPED, CutCall, Ending

# The bytes of one page of the file.
PAGE = 4096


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
    "number = 900", "text = 'Another text.'", "id = 'other'",
    "name = 'Somebody'", "session = 's-open'",
    "time = '2026-12-03T00:00:00.000Z'", "utc_offset = 0", "place = 9", "sender = 'agent'", "job = 'other'",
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


def test_an_ending_is_there_once_the_record_is_opened_again(kept):
    ended = Ending(USER_STOPPED, "On the way", (CutCall("Bash", "make"),))
    reply = recorded("s-open", 900, "On the way", id="r-1", sender="agent")
    kept.record.add_messages((reply,), (RecordedEnding(
        "s-open-219", ended, "r-1"),))
    again = kept.again()
    assert again.record.unreplied() == Unreplied((ended,))
    assert again.record.read_messages(1)[0].ended == USER_STOPPED
    again.close()


def test_a_call_that_was_cut_is_kept_by_the_names_of_its_parts(kept):
    kept.record.add_messages((), (RecordedEnding("s-open-219", Ending(
        USER_STOPPED, "", (CutCall("Bash", "make"), CutCall("WebSearch")))),))
    [[cut]] = raw(kept).execute("SELECT cut FROM endings").fetchall()
    assert json.loads(cut) == [{"tool": "Bash", "what": "make"},
                               {"tool": "WebSearch", "what": None}]


@pytest.mark.parametrize("cut, read", [
    ([{"tool": "Bash", "what": "make", "by": "subagent-1"}],
     (CutCall("Bash", "make"),)),
    ([{"tool": "Bash"}, {"tool": "Bash", "what": ["make"]}],
     (CutCall("Bash"),) * 2),
    ([{"count": 2}, {"tool": 7, "what": "make"}, ["Bash", "make"], "Bash",
      None, {"tool": "Read", "what": "/w/a.md"}],
     (CutCall("Read", "/w/a.md"),)),
    ({"calls": [{"tool": "Bash", "what": "make"}]}, ()), (None, ())],
    ids=["a member more", "a member less, and one of another kind",
         "what is no call", "no list", "nothing"])
def test_what_an_ending_holds_that_nobody_here_knows_is_passed_over(
        kept, cut, read):
    """As a later version may have recorded it, before its user went back:
    the ending is read all the same, by what of it is known."""
    kept.record.add_messages((recorded("s-open", 900, "And then?",
                                       id="m-900"),))
    raw(kept).execute(
        "INSERT INTO endings (message, cause, missing, cut, started) "
        "VALUES ('m-900', 'call_failed', 'On the way', ?, 1)",
        (json.dumps(cut),))
    assert kept.record.unreplied() == Unreplied((
        Ending("call_failed", "On the way", read),))


@pytest.mark.parametrize("statement", [
    "UPDATE endings SET cause = 'silent'",
    "UPDATE endings SET reply = NULL",
    "UPDATE endings SET number = 9",
    "DELETE FROM endings"])
def test_an_ending_is_never_changed_and_never_deleted(kept, statement):
    kept.record.add_messages((), (RecordedEnding(
        "f-1", Ending(USER_STOPPED)),))
    with pytest.raises(sqlcipher.IntegrityError, match="an ending"):
        raw(kept).execute(statement)


@pytest.mark.parametrize("statement", [
    "REPLACE INTO messages SELECT * FROM messages WHERE id = 'f-1'",
    "REPLACE INTO attachments SELECT * FROM attachments "
    "WHERE id = '0000000000000001'",
    "UPDATE OR REPLACE attachments SET id = '0000000000000001' "
    "WHERE id = '0000000000000006'",
    "REPLACE INTO endings SELECT * FROM endings",
    "REPLACE INTO endings SELECT number + 1, message, reply, 'silent', "
    "missing, cut, started FROM endings"],
    ids=["a message", "a file", "a file, by another", "an ending",
         "the ending of a reply"])
def test_no_row_that_never_changes_can_be_replaced(kept, statement):
    """SQLite takes the row that is in the way with none of the triggers of
    its deletion, unless a connection asks for them: so it is the record's
    own that is asked here."""
    reply = recorded("s-open", 900, "On the way", id="r-1", sender="agent")
    kept.record.add_messages((reply,), (RecordedEnding(
        "s-open-219", Ending(USER_STOPPED), "r-1"),))
    before = kept.record.read_messages(1000), kept.record.unreplied()
    with pytest.raises(ConversationUnavailable,
                       match="never deleted|keeps its attachments"):
        with kept.record._writing() as db:
            db.execute(statement)
    assert (kept.record.read_messages(1000),
            kept.record.unreplied()) == before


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
    found = {}

    def looked_at():
        yield recorded("s-open", 900, WORDS[0], id="m-1")
        for path in kept.root.glob("conversation.db*"):
            found[path.name] = path.stat().st_mode, path.read_bytes()

    kept.record.add_messages(looked_at())
    # As a write is made, its journal lies beside the file, and no longer.
    assert set(found) == {"conversation.db", "conversation.db-journal"}
    assert lying(kept) == ["conversation.db"]
    found["after"] = kept.file.stat().st_mode, kept.file.read_bytes()
    for name, (mode, held) in found.items():
        assert stat.S_IMODE(mode) == 0o600, name
        for word in (*WORDS, "SQLite format", "CREATE TABLE"):
            assert word.encode() not in held, (name, word)


def lying(kept):
    """The record's file and whatever lies beside it, by name."""
    return sorted(path.name for path in kept.root.glob("conversation.db*"))


def test_a_write_is_on_the_disk_itself_as_it_returns(kept):
    """What only a power cut would show is asked of the connection. EXTRA is
    3: with less, a write is undone where its journal's end is lost."""
    assert kept.record.filled()
    for name, value in [("journal_mode", "delete"), ("synchronous", 3),
                        ("fullfsync", 1), ("foreign_keys", 1)]:
        assert kept.record._connection.execute(
            f"PRAGMA {name}").fetchone() == (value,), name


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
    for at in range(PAGE, kept.file.stat().st_size, PAGE):
        damage(kept, at + 100)


def one_page_damaged(kept):
    damage(kept, kept.file.stat().st_size // 2 // PAGE * PAGE + 100)


def last_page_damaged(kept):
    damage(kept, kept.file.stat().st_size - PAGE + 100)


def an_index_that_lacks_a_row(kept):
    """Every page can be read, and an index has not what its table has."""
    db = raw(kept)
    db.execute("PRAGMA writable_schema = ON")
    db.execute("UPDATE sqlite_master SET sql = replace(sql, "
               "'IS NOT ''done''', 'IS NOT ''failed''') "
               "WHERE name = 'sessions_unfinished'")


def a_file_of_no_message(kept):
    """Every page can be read, and a file belongs to a message that is not
    there."""
    db = raw(kept)
    db.execute("PRAGMA foreign_keys = OFF")
    db.execute("UPDATE attachments SET message = 'gone', position = 1 "
               "WHERE id = '0000000000000006'")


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
    (every_page_but_the_first_damaged, "key_or_file"),
    (one_page_damaged, "key_or_file"), (last_page_damaged, "key_or_file"),
    (an_index_that_lacks_a_row, "key_or_file"),
    (a_file_of_no_message, "key_or_file"), (cut_short, "key_or_file"),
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


def test_a_damage_to_any_page_is_found_as_the_file_is_opened(kept):
    kept.record.close()
    held = kept.file.read_bytes()
    assert len(held) // PAGE > 10
    for at in range(0, len(held), PAGE):
        damage(kept, at + 100)
        assert refusal(reopened(kept)).reason == "key_or_file", at // PAGE
        kept.file.write_bytes(held)
    assert reopened(kept).record.filled()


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


def test_a_write_waits_for_another_process_to_be_done_with_the_file(kept):
    assert adapter.BUSY_TIMEOUT == 2
    holding = raw(kept)
    holding.execute("BEGIN IMMEDIATE")
    raised = []

    def write():
        try:
            kept.record.add_waiting(file(8))
        except ConversationUnavailable as error:
            raised.append(error)

    writing = threading.Thread(target=write)
    writing.start()
    writing.join(0.3)
    holding.execute("ROLLBACK")
    writing.join(60)
    assert raised == []
    assert kept.record.attachment(file(8).id) is not None


def by_a_clock_of_its_own(monkeypatch, sleep=lambda: None):
    """Give the adapter a clock that its own waits alone move on, and return
    it. sleep is called in each."""
    clock = types.SimpleNamespace(now=100.0)

    def slept(seconds):
        sleep()
        clock.now += seconds
        assert clock.now < 200, "it waits on for ever"

    monkeypatch.setattr(adapter, "time", types.SimpleNamespace(
        monotonic=lambda: clock.now, sleep=slept))
    return clock


@pytest.mark.parametrize("call", [
    lambda record: record.read_messages(1), lambda record: record.filled(),
    lambda record: record.add_waiting(file(8))],
    ids=["read", "filled", "write"])
def test_a_wait_for_a_file_that_is_held_ends_for_every_call_alike(
        kept, monkeypatch, call):
    opened = kept.record.openings
    clock = by_a_clock_of_its_own(monkeypatch)
    holding = raw(kept)
    holding.execute("BEGIN EXCLUSIVE")
    with pytest.raises(ConversationUnavailable) as raised:
        call(kept.record)
    assert raised.value.reason == "in_use"
    assert adapter.BUSY_TIMEOUT <= clock.now - 100 < \
        adapter.BUSY_TIMEOUT + 2 * adapter.BUSY_PAUSE
    holding.execute("ROLLBACK")
    # It was held, and no other file: what was known of it still is.
    call(kept.record)
    assert kept.record.openings == opened


def test_callers_wait_for_a_file_that_is_held_at_once_and_not_in_a_row(
        kept, monkeypatch):
    """Each of six is in its wait as the others are, or the barrier breaks."""
    together = threading.Barrier(6)
    by_a_clock_of_its_own(monkeypatch, lambda: together.wait(20))
    holding = raw(kept)
    holding.execute("BEGIN EXCLUSIVE")
    told = []

    def read():
        try:
            kept.record.read_messages(1)
        except ConversationUnavailable as error:
            told.append(error.reason)
            # The others' next wait is for those that still wait.
            together.abort()
        except threading.BrokenBarrierError:
            told.append("in_use")

    reading = [threading.Thread(target=read, daemon=True) for _ in range(6)]
    for each in reading:
        each.start()
    for each in reading:
        each.join(30)
    holding.execute("ROLLBACK")
    assert told == ["in_use"] * 6


@pytest.mark.parametrize("held", ["writing", "reading"])
def test_a_read_goes_on_while_a_write_waits_for_the_file(kept, monkeypatch,
                                                         held):
    """Whatever the other process does with it. A write that finds the file
    read by another waits as it begins, and not as it ends."""
    read = []

    def meanwhile():
        reading = threading.Thread(target=lambda: read.append(
            kept.record.read_messages(1)), daemon=True)
        reading.start()
        reading.join(20)
        assert not reading.is_alive()

    by_a_clock_of_its_own(monkeypatch, meanwhile)
    holding = raw(kept)
    holding.execute("BEGIN IMMEDIATE" if held == "writing" else "BEGIN")
    holding.execute("SELECT * FROM sessions").fetchone()
    with pytest.raises(ConversationUnavailable) as raised:
        kept.record.add_waiting(file(8))
    assert raised.value.reason == "in_use"
    assert len(read) >= adapter.BUSY_TIMEOUT / adapter.BUSY_PAUSE - 1
    holding.execute("ROLLBACK")


def test_a_file_that_can_only_be_read_takes_no_write_and_says_why(kept):
    kept.record.close()
    kept.file.chmod(0o400)
    reopened(kept)
    assert kept.record.read_messages(1)
    with pytest.raises(ConversationUnavailable) as raised:
        kept.record.add_waiting(file(8))
    assert raised.value.reason == "no_access"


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


@contextlib.contextmanager
def no_file_more():
    """Let this process open no file more, so that SQLite cannot make its
    journal and says so by its code 14, whatever the cause: a full disk, on
    which the writes that give its code 13 are never come to, among them."""
    most = resource.getrlimit(resource.RLIMIT_NOFILE)
    next_one = os.open(os.devnull, os.O_RDONLY)
    os.close(next_one)
    resource.setrlimit(resource.RLIMIT_NOFILE, (next_one, most[1]))
    try:
        yield
    finally:
        resource.setrlimit(resource.RLIMIT_NOFILE, most)


@pytest.mark.parametrize("system, reason", [
    (errno.ENOSPC, "disk_full"), (errno.EDQUOT, "disk_full"),
    (errno.EACCES, "no_access"), (errno.EROFS, "no_access"),
    (errno.EIO, "failed"), (None, "no_access")],
    ids=lambda given: errno.errorcode.get(given, str(given)))
def test_a_journal_that_cannot_be_made_is_told_by_the_systems_own_reason(
        kept, monkeypatch, system, reason):
    """None for a system that makes the file: it is then the record's own
    that may not be opened, or there is room again."""
    kept.record.filled()

    def made(path):
        if system is not None:
            raise OSError(system, os.strerror(system))
        os.mkfifo(path)  # Which opens no file, as this process may not.

    monkeypatch.setattr(adapter, "_made", made)
    with no_file_more(), pytest.raises(ConversationUnavailable) as raised:
        kept.record.add_waiting(file(8))
    assert raised.value.__cause__.sqlite_errorcode & 0xFF == 14
    assert raised.value.reason == reason
    # The next write tries it again.
    kept.record.add_waiting(file(8))
    assert lying(kept) == ["conversation.db"]


# Names that the file which asks the system why has had, or may have.
TRIALS = ("conversation.db.trial", f"conversation.db.{'0' * 32}.trial")


def words_in(path):
    path.write_text("The user's own.")


def words_behind_a_link(path):
    (path.parent / "elsewhere").write_text("The user's own.")
    path.symlink_to(path.parent / "elsewhere")


def a_link_to_nothing(path):
    path.symlink_to(path.parent / "nowhere")


@pytest.mark.parametrize("put", [words_in, words_behind_a_link,
                                 a_link_to_nothing],
                         ids=lambda put: put.__name__)
@pytest.mark.parametrize("name", TRIALS)
def test_what_lies_beside_the_record_is_never_removed_to_ask_the_system_why(
        kept, monkeypatch, name, put):
    """Nor written over, nor followed, by whatever name; and a disk that is
    full is told as full with it there, though a name that is taken is
    refused for that alone."""
    kept.record.filled()
    put(kept.root / name)

    def held():
        return {each: (os.lstat(kept.root / each).st_ino,
                       os.path.exists(kept.root / each) and
                       (kept.root / each).read_bytes())
                for each in lying(kept) if each != "conversation.db"}

    before = held()
    made = adapter._made

    def full(path):
        raise OSError(errno.EEXIST if os.path.lexists(path) else
                      errno.ENOSPC, "refused")

    monkeypatch.setattr(adapter, "_made", full)
    with no_file_more(), pytest.raises(ConversationUnavailable) as raised:
        kept.record.add_waiting(file(8))
    assert raised.value.reason == "disk_full" and held() == before
    # And where the system makes the file, as beside a record closed to us.
    monkeypatch.setattr(adapter, "_made", made)
    kept.file.chmod(0)
    kept.record.close()
    assert refusal(reopened(kept)).reason == "no_access"
    assert held() == before
    kept.file.chmod(0o600)
    assert kept.record.filled() and held() == before


def test_an_empty_file_that_a_kill_left_is_cleared_as_the_record_is_opened(
        kept):
    """One made to ask the system why, and never removed."""
    before = kept.record.read_messages(1000)
    kept.close()
    kept.file.chmod(0)
    killed(kept, "asking_why(kept)")
    [_, left] = lying(kept)
    assert left.endswith(".trial")
    assert (kept.root / left).stat().st_size == 0
    kept.file.chmod(0o600)
    again = Kept(kept.root)
    assert again.record.read_messages(1000) == before
    assert lying(kept) == ["conversation.db"]
    again.close()


def written_in(path):
    path.write_text("The user's own.")


def open_to_others(path):
    path.chmod(0o644)


def under_two_names(path):
    os.link(path, path.with_name("conversation.db.kept"))


def under_another_name(path):
    path.rename(path.with_name("conversation.db.notes.trial"))


def behind_a_link(path):
    path.rename(path.with_name("elsewhere"))
    path.symlink_to(path.with_name("elsewhere"))


@pytest.mark.parametrize("change", [
    written_in, open_to_others, under_two_names, under_another_name,
    behind_a_link], ids=lambda change: change.__name__)
def test_an_empty_file_is_cleared_only_as_the_server_makes_one(kept, change):
    kept.close()
    left = kept.root / TRIALS[1]
    left.touch(0o600)
    change(left)
    before = lying(kept)
    assert len(before) > 1
    again = Kept(kept.root)
    assert again.record.filled() and lying(kept) == before
    again.close()


def test_a_process_with_no_file_more_to_open_blames_no_permission(kept):
    kept.record.filled()
    with no_file_more(), pytest.raises(ConversationUnavailable) as raised:
        kept.record.add_waiting(file(8))
    assert raised.value.reason == "failed"
    kept.record.add_waiting(file(8))
    assert lying(kept) == ["conversation.db"]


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
    copy = tmp_path / "copy.db"
    shutil.copy(kept.file, copy)
    kept.record.add_waiting(file(9))
    opened = kept.record.openings
    assert kept.record.attachment(file(9).id) is not None
    copy.replace(kept.file)
    assert kept.record.attachment(file(9).id) is None
    assert kept.record.openings == opened + 1


def test_a_file_written_over_by_another_program_is_opened_again(kept,
                                                                tmp_path):
    copy = tmp_path / "copy.db"
    shutil.copy(kept.file, copy)
    for message in messages(3):
        kept.record.add_messages((message,))
    opened = kept.record.openings
    kept.record.add_waiting(file(9))
    kept.record.forget_attachment(file(9).id)
    assert kept.record.read_messages(1)[0].id == "n-1002"
    # Its own writes are no other program's.
    assert kept.record.openings == opened
    # The same place on the disk, with what an older copy holds.
    shutil.copy(copy, kept.file)
    assert kept.record.read_messages(1)[0].id != "n-1002"
    assert kept.record.openings == opened + 1
    # And so a damage done to it while it is open.
    last_page_damaged(kept)
    assert refusal(kept).reason == "key_or_file"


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


@pytest.mark.parametrize("ended", ["running", "stopped", "killed"])
def test_an_older_copy_put_back_is_read_as_it_was_taken(kept, tmp_path,
                                                        ended):
    """However the server ended after the copy was taken, and though it runs
    on, nothing is left beside the file that is read into the copy."""
    copy = tmp_path / "copy.db"
    shutil.copy(kept.file, copy)
    before = kept.record.read_messages(1000)
    if ended == "killed":
        kept.close()
        killed(kept, "each_added(kept)")
    else:
        each_added(kept)
    if ended == "stopped":
        kept.close()
    shutil.copy(copy, kept.file)
    if ended != "running":
        kept = Kept(kept.root)
    assert lying(kept) == ["conversation.db"]
    assert kept.record.read_messages(1000) == before
    kept.record.add_messages(messages(3))
    again = kept.again()
    assert again.record.read_messages(1000)[3:] == before
    again.close()


def each_added(kept):
    """Add 400 messages to the record, each in a write of its own."""
    for message in messages(400):
        kept.record.add_messages((message,))


@pytest.mark.parametrize("count", [3, 30, 300])
def test_a_write_cut_off_in_the_middle_is_taken_back_whole(kept, count):
    before = kept.record.read_messages(1000)
    kept.close()
    killed(kept, f"cut_off(kept, {count})")
    assert lying(kept) == ["conversation.db", "conversation.db-journal"]
    again = Kept(kept.root)
    assert again.record.read_messages(1000) == before
    assert lying(kept) == ["conversation.db"]
    again.close()


@pytest.mark.parametrize("behind", [1, 2, 4, 40])
def test_the_journal_of_a_write_cut_off_is_never_read_into_an_older_copy(
        kept, tmp_path, behind):
    """The copy lacks as many messages, each with a file, as were written
    after it was taken and before the write that was cut off."""
    copy = tmp_path / "copy.db"
    shutil.copy(kept.file, copy)
    held = copy.read_bytes()
    before = kept.record.read_messages(1000)
    for number, message in enumerate(messages(behind)):
        kept.record.add_messages((replace(
            message, attachments=(file(100 + number),)),))
    kept.close()
    killed(kept, "cut_off(kept, 3)")
    shutil.copy(copy, kept.file)
    assert lying(kept) == ["conversation.db", "conversation.db-journal"]
    again = Kept(kept.root)
    assert again.record.read_messages(1000) == before
    assert lying(kept) == ["conversation.db", adapter.SET_ASIDE]
    assert kept.file.read_bytes() == held
    again.close()


def journal_of(kept):
    return kept.file.with_name("conversation.db-journal")


def caught(kept, written):
    """Write messages in one write, and return the journal and the file as
    they lie in the middle of it, with each page it has changed so far in the
    file already."""
    kept.record.filled()
    kept.record._connection.execute("PRAGMA cache_size = 1")
    found = []

    def until():
        yield from written
        found.extend(path.read_bytes()
                     for path in (journal_of(kept), kept.file))

    kept.record.add_messages(until())
    return found


@pytest.mark.parametrize("since", [1, 2, 3, 60])
@pytest.mark.parametrize("running", [True, False],
                         ids=["running", "stopped"])
def test_an_older_journal_is_never_played_into_the_file_of_a_later_write(
        kept, since, running):
    """As a backup pairs the two that keeps a journal which its next run no
    longer finds."""
    journal, _ = caught(kept, messages(2))
    for message in messages(since, since=2000):
        kept.record.add_messages((message,))
    before, held = kept.record.read_messages(1000), kept.file.read_bytes()
    if not running:
        kept.close()
        kept = Kept(kept.root)
    journal_of(kept).write_bytes(journal)
    assert kept.record.read_messages(1000) == before
    assert kept.file.read_bytes() == held
    # It is kept, where SQLite no longer takes it for the file's.
    assert lying(kept) == ["conversation.db", adapter.SET_ASIDE]
    assert (kept.root / adapter.SET_ASIDE).read_bytes() == journal
    kept.record.add_messages(messages(1, since=2500))
    kept.close()


def test_a_journal_of_another_course_of_the_same_file_is_never_played(
        kept, tmp_path):
    """An older copy was put back and written to since, as many times as the
    file had been when the journal was left."""
    copy = shutil.copy(kept.file, tmp_path / "copy.db")
    kept.record.add_messages(messages(1))
    journal, _ = caught(kept, messages(2, since=2000))
    kept.close()
    shutil.copy(copy, kept.file)
    kept = Kept(kept.root)
    kept.record.add_messages(messages(1, since=1500))
    before = kept.record.read_messages(1000)
    kept.close()
    journal_of(kept).write_bytes(journal)
    kept = Kept(kept.root)
    assert kept.record.read_messages(1000) == before
    assert lying(kept) == ["conversation.db", adapter.SET_ASIDE]
    kept.close()


def test_a_journal_that_would_leave_the_file_broken_is_never_played(
        kept, tmp_path):
    """By the marks it is the file's own: it takes back a write of an older
    copy, which was put back and written to once since. But it knows nothing
    of a page that the later write alone has changed, the file's."""
    kept.close()
    copy = shutil.copy(kept.file, tmp_path / "copy.db")
    killed(kept, "cut_off_as_it_grows(kept)", by=signal.SIGXFSZ)
    journal = journal_of(kept).read_bytes()
    journal_of(kept).unlink()
    shutil.copy(copy, kept.file)
    kept = Kept(kept.root)
    [message] = messages(1)
    kept.record.add_messages((replace(message, attachments=(file(8),)),))
    before, held = kept.record.read_messages(1000), kept.file.read_bytes()
    kept.close()
    journal_of(kept).write_bytes(journal)
    kept = Kept(kept.root)
    assert kept.record.read_messages(1000) == before
    assert kept.file.read_bytes() == held
    assert lying(kept) == ["conversation.db", adapter.SET_ASIDE]
    kept.close()


def test_each_journal_set_aside_is_told_of_once_and_the_last_is_kept(kept):
    told = []
    journals = [caught(kept, messages(2, since=since))[0]
                for since in (1000, 2000)]
    kept.record.add_messages(messages(1, since=3000))
    before = kept.record.read_messages(1000)
    for journal in journals:
        kept.record.close()
        kept.record = adapter.SqliteConversation(
            kept.root, kept.keys, set_aside=lambda: told.append(
                (kept.root / adapter.SET_ASIDE).read_bytes()))
        journal_of(kept).write_bytes(journal)
        for _ in range(2):
            assert kept.record.read_messages(1000) == before
    assert told == journals


def test_a_journal_beside_no_file_is_not_played_into_the_one_made_there(
        kept):
    """The user took the file away, to begin again, and left the journal."""
    journal, _ = caught(kept, messages(2))
    kept.file.unlink()
    journal_of(kept).write_bytes(journal)
    assert kept.record.filled() is False
    assert kept.record.fill((), (), ()) == 0
    assert kept.record.read_messages(1) == ()
    assert lying(kept) == ["conversation.db", adapter.SET_ASIDE]


def test_a_newer_file_that_is_damaged_is_never_mended_by_an_older_journal(
        kept):
    """Whichever page it is, that of the marks among them: nobody can tell
    then whose the journal is, and both are left as they were."""
    journal, _ = caught(kept, messages(2))
    kept.record.add_messages(messages(2, since=2000))
    kept.close()
    whole = kept.file.read_bytes()
    for at in range(0, len(whole), PAGE):
        kept.file.write_bytes(whole)
        damage(kept, at + 100)
        held = kept.file.read_bytes()
        journal_of(kept).write_bytes(journal)
        assert refusal(reopened(kept)).reason == "key_or_file", at // PAGE
        assert kept.file.read_bytes() == held
        assert journal_of(kept).read_bytes() == journal


def test_a_write_cut_off_is_taken_back_whichever_of_its_pages_were_written(
        kept):
    """As after a power cut, which leaves any of them. In the first page is
    the size the file was to have, which it has not."""
    before = kept.record.read_messages(1000)
    older = kept.file.read_bytes()
    kept.close()
    killed(kept, "cut_off_as_it_grows(kept)", by=signal.SIGXFSZ)
    cut, journal = kept.file.read_bytes(), journal_of(kept).read_bytes()
    pages = [at for at in range(0, len(cut), PAGE)
             if cut[at:at + PAGE] != older[at:at + PAGE]]
    assert pages[0] == 0 and len(pages) > 3
    some = random.Random(7)
    chosen = [pages, *([page] for page in pages),
              *(some.sample(pages, some.randrange(2, len(pages)))
                for _ in range(10))]
    for number, written in enumerate(chosen):
        lies = bytearray(older)
        for at in written:
            lies[at:at + PAGE] = cut[at:at + PAGE]
        # And with the size told to the disk, before what is to lie there.
        lies.extend(bytes(PAGE * 5 * (number % 2)))
        kept.file.write_bytes(lies)
        journal_of(kept).write_bytes(journal)
        kept = Kept(kept.root)
        assert kept.record.read_messages(1000) == before, written
        assert lying(kept) == ["conversation.db"], written
        kept.close()


@pytest.mark.parametrize("page", ["the first", "that of the marks"])
def test_a_write_torn_in_the_page_that_tells_whose_its_journal_is_is_refused(
        kept, page):
    """As a power cut may leave it on a disk that writes less than a page at
    once. The two are left as they were; and once the user has moved the file
    away, as the App says, the memory fills another."""
    before = kept.record.read_messages(1000)
    at = 0 if page == "the first" else PAGE * (raw(kept).execute(
        "SELECT rootpage FROM sqlite_master WHERE name = 'written'"
        ).fetchone()[0] - 1)
    older = kept.file.read_bytes()
    kept.close()
    killed(kept, "cut_off_as_it_grows(kept)", by=signal.SIGXFSZ)
    torn = bytearray(kept.file.read_bytes())
    half = slice(at + PAGE // 2, at + PAGE)
    assert torn[half] != older[half]
    torn[half] = older[half]
    kept.file.write_bytes(torn)
    journal = journal_of(kept).read_bytes()
    kept = Kept(kept.root)
    assert refusal(kept).reason == "key_or_file"
    assert kept.file.read_bytes() == torn
    assert journal_of(kept).read_bytes() == journal
    kept.file.rename(kept.root / "elsewhere.db")
    assert kept.memory.bring_level().filled
    assert kept.record.read_messages(1000) == before
    assert (kept.root / adapter.SET_ASIDE).read_bytes() == journal
    kept.close()


def test_the_journal_of_a_write_under_way_is_left_to_the_process_that_writes(
        kept):
    """Its own marks say nothing here: another program sets none, or its
    own."""
    before = kept.record.read_messages(1)
    kept.close()
    child = subprocess.Popen([sys.executable, "-c", f"""
import sys
sys.path[:0] = {[str(path) for path in sys.path]!r}
from pathlib import Path
from conversation_support import Kept
from test_sqlite_conversation import raw
db = raw(Kept(Path({str(kept.root)!r})))
db.execute("PRAGMA cache_size = 1")
db.execute("BEGIN IMMEDIATE")
db.execute("UPDATE written SET mark = 'theirs', mark_before = 'theirs too'")
for number in range(400):
    db.execute("INSERT INTO sessions (session) VALUES (?)",
               (f"{{number}} " * 40,))
print("under way", flush=True)
sys.stdin.read()
db.execute("ROLLBACK")
"""], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        assert child.stdout.readline() == "under way\n"
        again = Kept(kept.root)
        with pytest.raises(ConversationUnavailable) as raised:
            again.record.add_waiting(file(8))
        assert raised.value.reason == "in_use"
        assert lying(kept) == ["conversation.db", "conversation.db-journal"]
    finally:
        child.stdin.close()
        child.wait(60)
        child.stdout.close()
    assert child.returncode == 0
    assert again.record.read_messages(1) == before
    assert lying(kept) == ["conversation.db"]
    again.close()


@pytest.mark.parametrize("cause", [
    one_page_damaged, cut_short, key_of_another],
    ids=lambda cause: cause.__name__)
def test_a_file_refused_with_a_journal_beside_it_is_left_as_it_was(kept,
                                                                   cause):
    each_added(kept)
    older = kept.file.read_bytes()
    kept.record.add_messages(messages(200, since=2000))
    kept.close()
    killed(kept, "cut_off(kept, 3)")
    kept.file.write_bytes(older)
    cause(kept)
    held = {name: (kept.root / name).read_bytes() for name in lying(kept)}
    assert len(held) == 2
    assert refusal(reopened(kept)).reason == "key_or_file"
    assert {name: (kept.root / name).read_bytes()
            for name in lying(kept)} == held


def test_a_file_that_may_not_be_read_says_so_with_a_journal_beside_it(kept):
    kept.record.close()
    kept.file.with_name("conversation.db-journal").touch(0o600)
    kept.file.chmod(0)
    assert refusal(reopened(kept)).reason == "no_access"


def messages(count, since=1000):
    """As many messages to the open session, a minute apart, the first since
    minutes after AT."""
    return [recorded("s-open", since + number, "Bergamot. " * 40,
                     id=f"n-{since + number}") for number in range(count)]


def cut_off(kept, count):
    """Kill the process in the middle of a write of as many messages, with
    each page the write has changed in the file already."""
    kept.record.filled()
    kept.record._connection.execute("PRAGMA cache_size = 1")

    def until():
        yield from messages(count, since=3000)
        os.kill(os.getpid(), 9)

    kept.record.add_messages(until())


def asking_why(kept):
    """Kill the process as the file that asks the system why the record
    cannot be opened is made."""
    made = adapter._made

    def and_killed(path):
        made(path)
        os.kill(os.getpid(), 9)

    adapter._made = and_killed
    kept.record.filled()


def cut_off_as_it_grows(kept):
    """Kill the process in the middle of the end of a write, with the journal
    whole, some pages in the file, and none past its size."""
    kept.record.filled()
    signal.signal(signal.SIGXFSZ, signal.SIG_DFL)
    size = kept.file.stat().st_size
    resource.setrlimit(resource.RLIMIT_FSIZE, (size, size))
    kept.record.add_messages(messages(30, since=3000))


def killed(kept, statement, by=signal.SIGKILL):
    """Run statement on kept's folder in a process of its own that is killed
    as it ends, or by another signal before."""
    child = subprocess.run([sys.executable, "-c", f"""
import os, sys
sys.path[:0] = {[str(path) for path in sys.path]!r}
from pathlib import Path
from conversation_support import Kept
from test_sqlite_conversation import *
kept = Kept(Path({str(kept.root)!r}))
{statement}
os.kill(os.getpid(), 9)
"""], capture_output=True)
    assert child.returncode == -by, child.stderr.decode()
