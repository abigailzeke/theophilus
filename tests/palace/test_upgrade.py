"""The upgrade of a memory of version 1, from a file made by that version's
own statements: what it keeps, the copy it leaves, and what a stop or a full
disk leaves behind. And an index made by other rules than today's, which is
made anew."""

import os
import resource
import stat
import subprocess
import sys
import unicodedata
from pathlib import Path
from types import SimpleNamespace

import pytest

from palace.core.failures import Failure
from palace.core.memory import Memory
from palace.outbound import sqlite
from palace.outbound.sqlite import (
    SqliteDatabase,
    characters,
    driver,
    schema,
)
from palace.ports.db import StorageUnavailable
from support import MEMORY_KEY, said

# Version 1's statements, as they stood in the release that made them. They
# are copied here, and not read from the code, so that nothing the code
# becomes moves what an old file is.
VERSION_1 = (
    """CREATE TABLE messages (
        id INTEGER PRIMARY KEY,
        key TEXT NOT NULL UNIQUE,
        time TEXT NOT NULL CHECK (
            strftime('%Y-%m-%dT%H:%M:%fZ', time) IS time),
        utc_offset INTEGER NOT NULL CHECK (
            utc_offset BETWEEN -1439 AND 1439),
        sender TEXT NOT NULL CHECK (sender IN ('user', 'agent')),
        name TEXT NOT NULL CHECK (name <> ''),
        text TEXT NOT NULL,
        attachments TEXT NOT NULL CHECK (
            json_valid(attachments) AND json_type(attachments) = 'array'),
        CHECK (text <> '' OR json_array_length(attachments) > 0)
    ) STRICT""",
    """CREATE TRIGGER messages_not_deleted BEFORE DELETE ON messages
    BEGIN SELECT RAISE(ABORT, 'a message is never deleted'); END""",
    """CREATE TRIGGER messages_not_changed BEFORE UPDATE ON messages
    BEGIN SELECT RAISE(ABORT, 'a message is never changed'); END""",
    """CREATE VIRTUAL TABLE messages_text USING fts5 (
        text, content = 'messages', content_rowid = 'id', """
    """tokenize = 'porter unicode61 remove_diacritics 2')""",
    """CREATE TRIGGER messages_indexed AFTER INSERT ON messages
    BEGIN INSERT INTO messages_text (rowid, text)
        VALUES (NEW.id, NEW.text); END""")

# Version 2's, in the same way.
VERSION_2 = (
    """CREATE TABLE moment_versions (
        moment INTEGER NOT NULL CHECK (moment > 0),
        version INTEGER NOT NULL,
        made_at TEXT NOT NULL CHECK (
            strftime('%Y-%m-%dT%H:%M:%fZ', made_at) IS made_at),
        made_offset INTEGER NOT NULL CHECK (
            made_offset BETWEEN -1439 AND 1439),
        made_by TEXT NOT NULL CHECK (made_by <> ''),
        made_from INTEGER CHECK (made_from < version),
        what TEXT NOT NULL CHECK (what <> ''),
        note TEXT NOT NULL CHECK (note <> ''),
        kept_at TEXT NOT NULL CHECK (
            strftime('%Y-%m-%dT%H:%M:%fZ', kept_at) IS kept_at),
        kept_offset INTEGER NOT NULL CHECK (
            kept_offset BETWEEN -1439 AND 1439),
        last_message INTEGER REFERENCES messages (id),
        PRIMARY KEY (moment, version),
        FOREIGN KEY (moment, made_from)
            REFERENCES moment_versions (moment, version),
        CHECK ((made_from IS NULL) = (version = 1))
    ) STRICT""",
    """CREATE TRIGGER moment_versions_not_deleted
    BEFORE DELETE ON moment_versions
    BEGIN SELECT RAISE(ABORT, 'a version is never deleted'); END""",
    """CREATE TRIGGER moment_versions_not_changed
    BEFORE UPDATE ON moment_versions
    BEGIN SELECT RAISE(ABORT, 'a version is never changed'); END""",
    """CREATE TRIGGER moment_versions_in_order
    BEFORE INSERT ON moment_versions
    WHEN NEW.version IS NOT (
        SELECT coalesce(max(version), 0) + 1 FROM moment_versions
        WHERE moment = NEW.moment)
    BEGIN SELECT RAISE(ABORT, 'a version is one more than the last'); END""",
    """CREATE VIEW moments AS
    SELECT moment AS id, version, what, note, kept_at AS time,
        kept_offset AS utc_offset, last_message
    FROM moment_versions
    WHERE version = (SELECT max(version) FROM moment_versions AS every
        WHERE every.moment = moment_versions.moment)""",
    """CREATE VIRTUAL TABLE moments_text USING fts5 (
        text, content = '', contentless_delete = 1, """
    """tokenize = 'porter unicode61 remove_diacritics 2')""",
    """CREATE VIRTUAL TABLE moments_characters USING fts5 (
        text, content = '', contentless_delete = 1, """
    """tokenize = "porter unicode61 remove_diacritics 2 categories """
    """'L* N* Co M*'")""",
    """CREATE TRIGGER moments_indexed AFTER INSERT ON moment_versions BEGIN
        REPLACE INTO moments_text (rowid, text)
            VALUES (NEW.moment, NEW.what || char(10, 10) || NEW.note);
        REPLACE INTO moments_characters (rowid, text) VALUES (NEW.moment,
            by_character(CAST(NEW.what || char(10, 10) || NEW.note AS BLOB)));
    END""",
    """CREATE TABLE instructions_versions (
        version INTEGER PRIMARY KEY,
        made_at TEXT NOT NULL CHECK (
            strftime('%Y-%m-%dT%H:%M:%fZ', made_at) IS made_at),
        made_offset INTEGER NOT NULL CHECK (
            made_offset BETWEEN -1439 AND 1439),
        made_by TEXT NOT NULL CHECK (made_by <> ''),
        made_from INTEGER REFERENCES instructions_versions (version)
            CHECK (made_from < version),
        text TEXT NOT NULL,
        edits TEXT NOT NULL CHECK (
            json_valid(edits) AND json_type(edits) = 'array'),
        CHECK ((made_from IS NULL) = (version = 1))
    ) STRICT""",
    """CREATE TRIGGER instructions_versions_not_deleted
    BEFORE DELETE ON instructions_versions
    BEGIN SELECT RAISE(ABORT, 'a version is never deleted'); END""",
    """CREATE TRIGGER instructions_versions_not_changed
    BEFORE UPDATE ON instructions_versions
    BEGIN SELECT RAISE(ABORT, 'a version is never changed'); END""",
    """CREATE TRIGGER instructions_versions_in_order
    BEFORE INSERT ON instructions_versions
    WHEN NEW.version IS NOT (
        SELECT coalesce(max(version), 0) + 1 FROM instructions_versions)
    BEGIN SELECT RAISE(ABORT, 'a version is one more than the last'); END""",
    """CREATE VIRTUAL TABLE messages_characters USING fts5 (
        text, content = '', contentless_delete = 1, """
    """tokenize = "porter unicode61 remove_diacritics 2 categories """
    """'L* N* Co M*'")""",
    """CREATE TRIGGER messages_indexed_by_character AFTER INSERT ON messages
    BEGIN INSERT INTO messages_characters (rowid, text)
        VALUES (NEW.id, by_character(CAST(NEW.text AS BLOB))); END""",
    """CREATE TABLE characters_rules (
        one INTEGER PRIMARY KEY CHECK (one = 1),
        form INTEGER NOT NULL,
        unicode TEXT NOT NULL
    ) STRICT""")

TEXTS = ("The harbour at noon", "She walked to the caf\xe9",
         "\u6628\u65e5\u306f\u6771\u4eac\u99c5\u3067\u4f1a\u3063\u305f")

COPY = "memory.before-upgrade.db"


def make_first(folder, *texts):
    """A memory of version 1 in a folder, that holds these messages."""
    connection = driver.connect(folder / "memory.db", MEMORY_KEY)
    (folder / "memory.db").chmod(0o600)
    connection.execute("PRAGMA journal_mode = WAL").fetchall()
    for statement in VERSION_1:
        connection.execute(statement)
    connection.execute("PRAGMA application_id = 0x50414C43")
    connection.execute("PRAGMA user_version = 1")
    connection.execute("BEGIN")
    connection.executemany(
        "INSERT INTO messages (key, time, utc_offset, sender, name, text, "
        "attachments) VALUES (?, '2026-12-07T10:15:00.000Z', 480, 'user', "
        "'Ines', ?, '[]')", [(f"k{place}", text) for place, text in
                             enumerate(texts, 1)])
    connection.execute("COMMIT")
    connection.close()


def _database(folder):
    return SqliteDatabase(folder / "memory.db", lambda: MEMORY_KEY)


def _opened(folder):
    database = _database(folder)
    database.open()
    return database


def _version(path):
    """The version of a file, which is left as it is."""
    return driver.looked_at(path, MEMORY_KEY, schema.version_of)


def _names(folder):
    return sorted(path.name for path in folder.iterdir())


@pytest.fixture
def first(tmp_path):
    make_first(tmp_path, *TEXTS)
    assert _version(tmp_path / "memory.db") == 1
    return tmp_path


def _keeps_every_message(folder):
    """Opened by this release, the memory has the messages of version 1, and
    takes the next."""
    database = _opened(folder)
    memory = Memory(database, lambda: 4)
    for number, text in enumerate(TEXTS, 1):
        read = memory.read_message(f"message:{number}")["message"]
        assert (read["text"], read["time"]) == (
            text, "2026-12-07T18:15:00.000+08:00")
    # As before, and by character.
    for words, number in (("HARBOURS", 1), ("walk cafe", 2),
                          ("\u6771\u4eac", 3), ("\u99c5", 3)):
        [row] = memory.search_text(words)["rows"]
        assert row["id"] == f"message:{number}"
    assert memory.record_message(**said("k1", TEXTS[0]))["created"] is False
    assert memory.record_message(**said("next", "A boat"))[
        "message_id"] == "message:4"
    database.close()


def test_the_messages_of_an_older_memory_are_found_and_read_as_before(first):
    _keeps_every_message(first)
    assert _version(first / "memory.db") == schema.VERSION == 2
    assert _names(first) == [COPY, "memory.db"]


def test_the_whole_of_an_older_message_is_found_by_character(tmp_path):
    """What stands after a NUL in it too."""
    make_first(tmp_path, "a\x00 \u6771\u4eac\u99c5")
    database = _opened(tmp_path)
    assert len(Memory(database, lambda: 4).search_text("\u6771\u4eac")[
        "rows"]) == 1
    database.close()


def test_the_statements_of_a_version_are_never_edited():
    """What a release has made of a file is not changed by an edit of what
    made it. A change is a step of its own. Until version 2 is in a release,
    its statements may change here and in the code together."""
    assert schema.STEPS[:2] == (VERSION_1, VERSION_2)


@pytest.mark.parametrize("text, form", [
    ("The harbour, 3.5 km, caf\xe9", ""), ("", ""), ("\x00", ""),
    ("\u6771\u4eac\u99c5\u3001\u5927\u962a-\u57ce",
     "\u6771 \u4eac \u99c5 | \u5927 \u962a | \u57ce |"),
    ("a\x00 \u0e19\u0e49\u0e33", "\u0e19 \u0e49 \u0e4d \u0e32 |"),
    ("2026\u5e74\u306biPhone J-POP\u304c",
     "2026 \u5e74 \u306b iPhone | J-POP \u304c |"),
    ("\uff12\uff10\uff12\uff16 \uff97\uff70\uff92\uff9d",
     "2026 | \u30e9 \u30fc \u30e1 \u30f3 |"), ("\u304b\u3099", "\u304c |"),
    ("1\xbd 10\xb2 \uff12\u2075 CO\u2082", "2\u2075 | CO2 |"),
    ("\u6771\n\u4eac\r\n\u99c5\n\n\u3067", "\u6771 \u4eac \u99c5 | \u3067 |"),
    ("\u1781\u17d2\u200b\u1798", "\u1781 \u17d2 \u1798 |"),
    ("har\xadbour", "harbour |"), ("a \u0926\u093f\u0928",
                                   "\u0926\u093f\u0928 |"),
    ("\u092e\u093e\u0901 \u095b\u0940", "\u092e\u093e\u0902 | \u091c\u0940 |"),
    ("\u0939\u093f\u0928\u094d\u0926\u0940",
     "\u0939\u093f\u0902\u0926\u0940 |"),
    ("boat, thanks\U0001f923 500\u20bd", "thanks | 500 |"),
    ("boat, 1\ufe0f\u20e3yes no2\u20e3", "1 | yes | no | 2 |"),
    ("\u0987\u09a8\u09cd\u09b8 \u0935\u0928\u094d\u0938 "
     "\u09b0\u0999\u09c7\u09b0 \u09b0\u0999 \u09b8\u09ce",
     "\u0987\u09a8\u09cd\u09b8 | \u0935\u0902\u0938 | "
     "\u09b0\u0999\u09c7\u09b0 | \u09b0\u0982 | \u09b8\u09a4\u09cd |"),
    ("\u0a2b\u0a3c\u0a3f\u0a32\u0a2e \u0a38\u0a3e\u0a3c\u0a32 "
     "\u0b13\u0b21\u0b3c\u0b3f\u0b06", "\u0a2b\u0a3f\u0a32\u0a2e | "
     "\u0a38\u0a3c\u0a3e\u0a32 | \u0b13\u0b21\u0b3f\u0b06 |"),
    ("\u0d05\u0d35\u0d28\u0d4d\u200d \u0d05\u0d35\u0d28\u0d4d "
     "\u0d05\u0d35\u0d7b\u0d31\u0d46", "\u0d05\u0d35\u0d7b | "
     "\u0d05\u0d35\u0d28\u0d4d | \u0d05\u0d35\u0d28\u0d4d\u0d31\u0d46 |")])
def test_what_by_character_makes_of_a_text_has_its_number(first, text, form):
    """The index of every record that is there was filled with it, so that a
    change of it takes the next number, and the index is filled again. The
    number costs no step, so that it goes up before a release too: a memory
    that this code made at any time says by which rules."""
    assert characters.RULES == (2, unicodedata.unidata_version)
    database = _opened(first)
    [held] = database._connection.execute(
        "SELECT by_character(CAST(? AS BLOB))", (text,)).fetchone()
    database.close()
    assert held == form.replace("|", "\ue000")


def test_an_older_memory_ends_with_the_schema_of_a_new_one(tmp_path):
    held = []
    for name in ("old", "new"):
        folder = tmp_path / name
        folder.mkdir()
        if name == "old":
            make_first(folder, *TEXTS)
        database = _opened(folder)
        held.append((
            set(database._connection.execute(
                "SELECT type, name, tbl_name, sql FROM sqlite_master")),
            database._connection.execute(
                "SELECT * FROM characters_rules").fetchall(),
            *(database._connection.execute(f"PRAGMA {each}").fetchone()
              for each in ("application_id", "user_version",
                           "journal_mode"))))
        database.close()
    assert held[0] == held[1] and len(held[0][0]) > 10


def test_the_copy_is_the_memory_as_it_was_and_opens_with_its_key(first):
    _opened(first).close()
    path = first / COPY
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    held = path.read_bytes()
    for plain in ("harbour", "walk", "Ines", "SQLite format", "CREATE",
                  "\u6771\u4eac"):
        assert plain.encode() not in held
    assert _version(path) == 1
    with pytest.raises(StorageUnavailable, match="key does not open"):
        driver.connect(path, "d4" * 32, reading=True)
    # Put back in the memory's place, it is upgraded as any other.
    path.replace(first / "memory.db")
    _keeps_every_message(first)


def test_a_copy_is_made_by_an_upgrade_alone(tmp_path):
    """And by neither the first start of a memory nor one after it."""
    for _ in range(2):
        _opened(tmp_path).close()
        assert _names(tmp_path) == ["memory.db"]


def test_one_copy_is_kept_and_the_next_upgrade_replaces_it(first):
    """With whatever a copy that was cut off left behind."""
    (first / COPY).write_bytes(b"The copy of an upgrade long ago")
    (first / f".{COPY}.new").write_bytes(b"Half of a copy" * 1_000)
    _opened(first).close()
    assert _version(first / COPY) == 1
    assert _names(first) == [COPY, "memory.db"]


def test_nothing_is_upgraded_that_the_copy_does_not_hold(first, monkeypatch):
    """Nobody can write from before the copy until the upgrade is made."""
    copied, refused = driver.copied, []

    def written_to(path, key, copy):
        other = driver.connect(path, key)
        other.execute("PRAGMA busy_timeout = 0")
        with pytest.raises(driver.Error, match="locked") as error:
            other.execute("BEGIN IMMEDIATE")
        refused.append(error)
        other.close()
        copied(path, key, copy)

    monkeypatch.setattr(driver, "copied", written_to)
    _opened(first).close()
    assert len(refused) == 1


def test_an_upgrade_that_another_made_meanwhile_is_not_made_again(first):
    """After the version was read, and before the file was this one's to
    write: it is read again then."""
    connection = driver.connect(first / "memory.db", MEMORY_KEY)
    sqlite._configure(connection)

    class Late:
        in_transaction = property(lambda self: connection.in_transaction)

        def execute(self, statement):
            if statement == "BEGIN IMMEDIATE":
                _opened(first).close()
            return connection.execute(statement)

    schema.upgrade(Late(), lambda: None)
    connection.close()
    _keeps_every_message(first)


# An index that was made by other rules.

NOW = characters.RULES


def _index(database):
    """All that the second index of each kind holds, and the rules by which
    the file says that it was made."""
    connection = database._connection
    held = {"rules": connection.execute(
        "SELECT form, unicode FROM characters_rules").fetchall()}
    for table, in connection.execute(
            "SELECT name FROM sqlite_master WHERE sql LIKE 'CREATE VIRTUAL%' "
            "AND name LIKE '%characters'").fetchall():
        connection.execute(f"CREATE VIRTUAL TABLE temp.held USING fts5vocab "
                           f"(main, {table}, instance)")
        held[table] = connection.execute(
            "SELECT doc, offset, term FROM temp.held ORDER BY doc, offset"
            ).fetchall()
        connection.execute("DROP TABLE temp.held")
    return held


def _made_by(folder, monkeypatch, rules):
    """A memory in a folder, made by the code of these rules, and what its
    index holds. By others than today's a character in Tokyo's name is no
    letter, as one that Unicode has not assigned yet is none, so that it
    divides the name; and each record has a word that it has not today."""
    folder.mkdir()
    indexed = characters.indexed
    with monkeypatch.context() as patched:
        if rules != NOW:
            patched.setattr(characters, "RULES", rules)
            patched.setattr(characters, "indexed", lambda text: "%s older" %
                            indexed(text.replace("\u6771", "\ufffd")))
        database = _opened(folder)
        memory = Memory(database, lambda: 4)
        for place, text in enumerate((*TEXTS, "\u4eac", "a\x00 \u6771\u4eac")):
            memory.record_message(**said(f"k{place}", text))
        memory.keep_moment("A boat \u4eac", "Why")
        memory.keep_moment("\u6771\u4eac", "Why", "moment:1")
        memory.keep_moment("\u6771", "\u4eac")
        held = _index(database)
        database.close()
    return held


@pytest.mark.parametrize("rules", [
    (NOW[0], "1.0.0"), (NOW[0], "99.0.0"), (NOW[0] - 1, NOW[1]),
    (NOW[0] + 1, NOW[1])])
def test_an_index_made_by_other_rules_is_made_anew(tmp_path, monkeypatch,
                                                   rules):
    """As it is opened by a Python with a later Unicode or an earlier one, or
    by another release: it then holds what the index of a memory made by it
    does, for every kind of record, and finds what was written."""
    folder, now = tmp_path / "other", _made_by(tmp_path / "now", monkeypatch,
                                               NOW)
    before = _made_by(folder, monkeypatch, rules)
    assert before["rules"] == [rules] and now["rules"] == [NOW]
    assert all(before[index] != held for index, held in now.items())
    # Every such index that the schema has is one of those that are filled.
    assert {*now} == {"rules", *(f"{kind}_characters"
                                 for kind in schema._TEXTS)}
    database = _opened(folder)
    assert _index(database) == now
    memory = Memory(database, lambda: 4)
    assert {row["id"] for row in memory.search_text("\u6771\u4eac")["rows"]} \
        == {"message:3", "message:5", "moment:1"}
    # What is written next is found too, and the next start changes nothing.
    memory.record_message(**said("next", "\u6771\u4eac"))
    assert len(memory.search_text("\u6771\u4eac")["rows"]) == 4
    database.close()
    # No record was changed, and no copy is made.
    assert _names(folder) == ["memory.db"]


def test_an_index_made_by_the_same_rules_is_left_as_it_is(tmp_path,
                                                          monkeypatch):
    held = _made_by(tmp_path / "now", monkeypatch, NOW)
    monkeypatch.setattr(characters, "indexed", lambda text: "another")
    path = tmp_path / "now" / "memory.db"
    before = path.read_bytes()
    database = _opened(path.parent)
    assert _index(database) == held
    database.close()
    assert path.read_bytes() == before


def test_an_index_that_could_not_be_made_anew_is_the_one_there_was(
        tmp_path, monkeypatch):
    """Whole, with its rules, and the next start makes it."""
    now = _made_by(tmp_path / "now", monkeypatch, NOW)
    folder = tmp_path / "other"
    before = _made_by(folder, monkeypatch, (0, "14.0.0"))
    indexed, made = characters.indexed, []

    def stopped(text):
        made.append(text)
        return indexed(text) if len(made) < 7 else 1 / 0

    with monkeypatch.context() as patched:
        patched.setattr(characters, "indexed", stopped)
        with pytest.raises(StorageUnavailable):
            _opened(folder)
    assert len(made) == 7
    connection = driver.connect(folder / "memory.db", MEMORY_KEY)
    assert _index(SimpleNamespace(_connection=connection)) == before
    connection.close()
    database = _opened(folder)
    assert _index(database) == now
    database.close()


# A stop, and a disk with no room.

# Where a start is killed: as the copy is being written, once it has its
# name, in the middle of the upgrade, and just before it is committed.
KILLED = {
    "in the copy": """
        connect = driver.connect
        journal = Path(sys.argv[1] + "-journal")
        def connected(path, key, *, reading=False):
            connection = connect(path, key, reading=reading)
            if reading:
                connection.set_progress_handler(
                    lambda: journal.exists() and os._exit(9), 1)
            return connection
        driver.connect = connected""",
    "after the copy": """
        keep = SqliteDatabase._keep_copy
        def killed(self, key):
            keep(self, key)
            os._exit(9)
        SqliteDatabase._keep_copy = killed""",
    "in the upgrade": """
        schema.STEPS = (schema.STEPS[0], (*schema.STEPS[1][:-1],
                        "SELECT killed()", schema.STEPS[1][-1]))""",
    "at its end": """
        schema.STEPS = (schema.STEPS[0], (*schema.STEPS[1],
                        "SELECT killed()"))"""}


@pytest.mark.parametrize("where", KILLED)
def test_a_start_killed_on_the_way_leaves_the_older_memory(first, where):
    """The next start goes on from there."""
    script = f"""if True:
        import os, sys
        from pathlib import Path
        sys.path[:0] = {[str(Path(driver.__file__).parents[3])]!r}
        from palace.outbound import sqlite
        from palace.outbound.sqlite import SqliteDatabase, driver, schema
        configure = sqlite._configure
        def configured(connection):
            configure(connection)
            connection.create_function("killed", 0, lambda: os._exit(9))
        sqlite._configure = configured
        {KILLED[where].strip()}
        SqliteDatabase(Path({str(first / "memory.db")!r}),
                       lambda: {MEMORY_KEY!r}).open()"""
    unfinished = first / f".{COPY}.new"
    assert subprocess.run([sys.executable, "-c", script, str(unfinished)],
                          timeout=60).returncode == 9
    assert _version(first / "memory.db") == 1
    # The copy is whole or is not there.
    if where == "in the copy":
        assert not (first / COPY).exists() and unfinished.exists()
    else:
        assert _version(first / COPY) == 1
    _keeps_every_message(first)
    assert _version(first / COPY) == 1
    assert _names(first) == [COPY, "memory.db"]


def _no_room_for_the_copy(monkeypatch, limit):
    """The copy's own writes fail, past the largest file this process may
    write for a while."""
    copied = driver.copied

    def cut_short(*given):
        limit(3 * 4096)
        try:
            copied(*given)
        finally:
            limit(None)

    monkeypatch.setattr(driver, "copied", cut_short)


def _a_full_disk_for_the_copy(monkeypatch, limit):
    """What SQLite does and leaves on a disk with no room, as was seen on
    one: no test can fill a disk."""
    connect = driver.connect

    class Full:
        def __init__(self, connection):
            self.close = connection.close

        def execute(self, statement, given):
            assert statement == "VACUUM INTO ?"
            for left in given[0], f"{given[0]}-journal":
                Path(left).write_bytes(b"half of it" * 1_000)
            error = driver.Error("database or disk is full")
            error.sqlite_errorcode = 13
            raise error

    looks = []

    def connected(path, key, *, reading=False):
        """The first to read looks at the file, and the second copies it."""
        connection = connect(path, key, reading=reading)
        looks.append(reading)
        return Full(connection) if looks.count(True) == 2 else connection

    monkeypatch.setattr(driver, "connect", connected)


def _no_room_for_the_upgrade(monkeypatch, limit):
    """The memory itself takes no page more."""
    configure = sqlite._configure

    def configured(connection):
        configure(connection)
        pages = connection.execute("PRAGMA page_count").fetchone()[0]
        connection.execute(f"PRAGMA max_page_count = {pages}")

    monkeypatch.setattr(sqlite, "_configure", configured)


@pytest.fixture
def limit():
    """Sets the largest file this process may write, or for None takes that
    limit away."""
    soft, hard = resource.getrlimit(resource.RLIMIT_FSIZE)

    def limit(most):
        resource.setrlimit(resource.RLIMIT_FSIZE, (
            soft if most is None else most, hard))

    yield limit
    limit(None)


@pytest.mark.parametrize("no_room, reason, left", [
    (_no_room_for_the_copy, "failed", ["memory.db"]),
    (_a_full_disk_for_the_copy, "disk_full", ["memory.db"]),
    (_no_room_for_the_upgrade, "disk_full", [COPY, "memory.db"])])
def test_a_disk_with_no_room_leaves_the_older_memory_and_says_so(
        first, monkeypatch, limit, no_room, reason, left):
    """Every call says why, and with room again the next start goes on."""
    no_room(monkeypatch, limit)
    database = _database(first)
    with pytest.raises(StorageUnavailable) as told:
        database.open()
    assert told.value.reason == reason
    with pytest.raises(Failure) as failure:
        Memory(database, lambda: 4).search_text("harbour")
    assert (failure.value.kind, failure.value.reason) == (
        "storage_unavailable", reason)
    monkeypatch.undo()
    assert _version(first / "memory.db") == 1
    assert _names(first) == left
    _keeps_every_message(first)


def test_a_copy_that_cannot_be_written_leaves_the_older_memory(first):
    (first / f".{COPY}.new").mkdir()
    with pytest.raises(StorageUnavailable, match="the copy that is kept"
                       ) as told:
        _opened(first)
    assert told.value.reason == "no_access"
    assert _version(first / "memory.db") == 1


def test_a_copy_that_does_not_open_stops_the_upgrade(first, monkeypatch):
    """And the copy before it stays."""
    (first / COPY).write_bytes(b"The copy of an upgrade long ago")
    monkeypatch.setattr(driver, "copied", lambda path, key, copy:
                        copy.write_bytes(os.urandom(8192)))
    with pytest.raises(StorageUnavailable):
        _opened(first)
    assert _version(first / "memory.db") == 1
    assert (first / COPY).read_bytes() == b"The copy of an upgrade long ago"
    assert _names(first) == [COPY, "memory.db"]
