"""The store: what it keeps and for how long, what each thing that can be
wrong with it is told as, that a file which does not open is then left as it
was byte for byte, and that it is over at the next call once it is put
right."""

import errno
import itertools
import json
import os
import resource
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from datetime import timedelta

import pytest

from hudson import composition, whole_file
from hudson.composition import _StoreKey
from hudson.folder import Folder
from hudson.keys import made_key
from hudson.outbound import sqlite
from hudson.outbound.sqlite import SqliteStore, driver, schema
from hudson.ports.store import (
    DISK_FULL,
    FAILED,
    FILE_MISSING,
    HIGHEST,
    IN_USE,
    KEY_MISSING,
    KEY_OR_FILE,
    KEY_REFUSED,
    NEWER_VERSION,
    NO_ACCESS,
    OPENING,
    REASONS,
    Answer,
    StoreUnavailable,
)
from support import STORE_KEY, Clock, as_it_lies, until

TOOL = "a tool"
SAVE, REMOVE = "save", "remove"
TEN_MINUTES = timedelta(minutes=10)


def put(store, held, number=1):
    with store.part(TOOL).writing() as writing:
        return writing.put(number, held)


def record(store, number=1):
    with store.part(TOOL).reading() as reading:
        return reading.record(number)


# What is kept.

def test_a_record_is_put_read_and_put_again(store, clock):
    assert record(store) is None
    first = put(store, {"text": "one é \U0001f95b"})
    assert (first.number, first.revision, first.held) == \
        (1, 1, {"text": "one é \U0001f95b"})
    assert first.made == first.changed == clock.now.replace(
        microsecond=789_000)
    clock.pass_(milliseconds=2)
    second = put(store, {"text": "two"})
    assert (second.revision, second.held) == (2, {"text": "two"})
    assert second.made == first.made
    assert second.changed == first.changed + timedelta(milliseconds=2)
    assert record(store) == second


@pytest.mark.parametrize("year", [2001, 2101])
def test_the_store_reads_no_time_but_its_clocks(store, clock, year):
    """Whether the day of the test is long past it or long before."""
    clock.now = clock.now.replace(year=year)
    answer(store, "toolu_1", {})
    assert put(store, {}).changed.year == year
    store._let_go()
    assert kept_answers(store) == {"toolu_1"}
    clock.pass_(minutes=10)
    put(store, {})
    assert kept_answers(store) == set()


def test_a_part_has_its_own_records_and_no_others(store):
    put(store, {"n": 1})
    with store.part("another").writing() as writing:
        assert writing.record(1) is None
        writing.put(1, {"n": 2})
        writing.answer("toolu_1", SAVE, {}, {"n": 2}, TEN_MINUTES)
    assert record(store).held == {"n": 1}
    with store.part(TOOL).writing() as writing:
        assert writing.answered("toolu_1", SAVE, {}) is None


def writing(store, do, tool=TOOL):
    with store.part(tool).writing() as writing:
        return do(writing)


def add(store, held, tool=TOOL):
    return writing(store, lambda part: part.add(held), tool)


def remove(store, number, tool=TOOL):
    writing(store, lambda part: part.remove(number), tool)


def records(store, tool=TOOL):
    with store.part(tool).reading() as reading:
        return list(reading.records())


def test_records_are_added_under_the_numbers_after_the_last(store, clock):
    assert records(store) == []
    added = [add(store, {"n": n}) for n in range(3)]
    assert [(each.number, each.revision, each.held) for each in added] == [
        (1, 1, {"n": 0}), (2, 1, {"n": 1}), (3, 1, {"n": 2})]
    clock.pass_(milliseconds=1)
    changed = put(store, {"n": 7}, number=2)
    assert (changed.revision, changed.made) == (2, added[1].made)
    # By their numbers, whichever was changed last.
    assert records(store) == [added[0], changed, added[2]]


def test_the_highest_number_that_is_told_is_the_highest_there_can_be(store):
    assert put(store, {"n": 1}, HIGHEST) == record(store, HIGHEST)
    with pytest.raises(OverflowError):
        record(store, HIGHEST + 1)


def test_a_part_adds_removes_and_gives_its_own_records_alone(store):
    add(store, {"n": 1})
    add(store, {"n": 2}, "another")
    assert add(store, {"n": 3}, "another").number == 2
    remove(store, 2)
    remove(store, 1, "another")
    assert [each.held for each in records(store)] == [{"n": 1}]
    assert [each.held for each in records(store, "another")] == [{"n": 3}]


def test_no_number_is_given_twice(store):
    """Whether it is the last that was removed or the only one there was,
    and whether it was given by an add or was the tool's own to choose."""
    for number in range(1, 5):
        assert add(store, {}).number == number
        remove(store, number)
    remove(store, 9)
    store._let_go()
    assert add(store, {}).number == 5
    put(store, {}, number=8)
    remove(store, 8)
    assert add(store, {}).number == 9
    put(store, {}, number=2)
    assert add(store, {}).number == 10


def test_a_number_that_was_given_in_a_write_that_was_taken_back_was_not(
        store):
    with pytest.raises(ZeroDivisionError):
        writing(store, lambda part: (part.add({}), 1 / 0))
    assert records(store) == []
    assert add(store, {}).number == 1


def test_what_is_removed_is_overwritten(store, path):
    kept = add(store, {"text": "socrates"})
    gone = add(store, {"text": "xanthippe " * 2_000})
    assert b"xanthippe" in as_it_lies(path, STORE_KEY)
    remove(store, gone.number)
    lies = as_it_lies(path, STORE_KEY)
    assert b"xanthippe" not in lies and b"socrates" in lies
    assert records(store) == [kept]


def test_records_that_are_damaged_are_told_as_that(folder, kept):
    writing(kept, lambda part: [part.add({"n": n}) for n in range(300)])
    whole = folder.store.read_bytes()
    kept._let_go()
    found = 0
    for page in range(1, len(whole) // 4096):
        with holding(folder.store, damaged(folder, page)):
            try:
                assert len(records(kept)) == 301
            except StoreUnavailable as unavailable:
                found += 1
                assert unavailable.reason == KEY_OR_FILE
        kept._let_go()
    assert found > 5


def numbers(path, key=STORE_KEY):
    return sqlite.last_numbers(path, key)


def test_the_last_numbers_are_told_and_brought_no_lower_in_another(
        store, path, tmp_path):
    """Each tool's by itself, and none that is higher there is lowered."""
    assert numbers(path) == {}
    for tool, count in ("one", 3), ("two", 1), ("three", 5):
        for _ in range(count):
            remove(store, add(store, {}, tool).number, tool)
    assert numbers(path) == {"one": 3, "two": 1, "three": 5}
    copy = tmp_path / "copy.db"
    sqlite.copied(path, STORE_KEY, copy)
    assert numbers(copy) == numbers(path)
    sqlite.raised(copy, STORE_KEY, {"one": 9, "three": 2, "four": 4})
    assert numbers(copy) == {"one": 9, "two": 1, "three": 5, "four": 4}
    assert [each.name for each in tmp_path.glob("copy*")] == ["copy.db"]
    with closing(SqliteStore(copy, lambda: STORE_KEY, Clock())) as other:
        assert [add(other, {}, tool).number
                for tool in ("one", "two", "three", "four", "five")] == [
                    10, 2, 6, 5, 1]


def test_the_last_numbers_of_a_store_that_cannot_be_read_are_not_told(
        folder, kept, monkeypatch):
    monkeypatch.setattr(driver, "BUSY_TIMEOUT", 0.05)
    key = folder.store_key.read_text()
    for wrong in ("the file is missing", "the file is empty",
                  "the file is newer", "another process holds the file"):
        reason, make = WRONG[wrong]
        with make(folder):
            for do in (lambda _: numbers(folder.store, key),
                       lambda _: sqlite.raised(folder.store, key, {"a": 1})):
                assert told(kept, do) == reason
    assert numbers(folder.store, key) == {TOOL: 1}


def test_what_a_block_wrote_is_taken_back_when_it_raises(store):
    before = put(store, {"n": 1})
    with pytest.raises(ZeroDivisionError):
        with store.part(TOOL).writing() as writing:
            writing.put(1, {"n": 2})
            writing.answer("toolu_1", SAVE, {}, {"n": 2}, TEN_MINUTES)
            1 / 0
    assert record(store) == before
    with store.part(TOOL).writing() as writing:
        assert writing.answered("toolu_1", SAVE, {}) is None


def answer(store, call, came_to, asked=None, counts_for=TEN_MINUTES):
    with store.part(TOOL).writing() as writing:
        writing.answer(call, SAVE, asked or {}, came_to, counts_for)


def kept_answers(store):
    """The calls whose answers the file holds, however old they are."""
    with store.transaction("BEGIN") as connection:
        return {call for [call] in connection.execute(
            "SELECT call FROM answers").fetchall()}


def test_an_answer_is_what_a_write_came_to(store):
    answer(store, "toolu_1", {"revision": 7, "room": 0})
    with store.part(TOOL).writing() as writing:
        assert writing.answered("toolu_1", SAVE, {}) == Answer(
            True, {"revision": 7, "room": 0})
        assert writing.answered("toolu_2", SAVE, {}) is None


def test_an_answer_knows_what_was_asked_and_does_not_hold_it(store, path):
    asked = {"add": "xanthippe", "at": {"line": 1, "half": "\ud83e"}}
    answer(store, "toolu_1", {}, asked)
    with store.part(TOOL).writing() as writing:
        for again, same in [
                (asked, True),
                ({"at": {"half": "\ud83e", "line": 1}, "add": "xanthippe"},
                 True),
                ({**asked, "add": "xanthippe "}, False),
                ({**asked, "at": {"line": 2}}, False), ({}, False)]:
            assert writing.answered("toolu_1", SAVE, again).same is same
    assert b"xanthippe" not in as_it_lies(path, STORE_KEY)


def test_an_answer_knows_which_operation_was_asked_for(store):
    """A removal that has the ID and the arguments of a save is no second of
    it, and is not to be answered as done."""
    answer(store, "toolu_1", {"number": 3}, {"number": 3})
    with store.part(TOOL).writing() as writing:
        assert writing.answered("toolu_1", SAVE, {"number": 3}).same
        assert not writing.answered("toolu_1", REMOVE, {"number": 3}).same


@pytest.mark.parametrize("came_to", [
    {"was": "the page as it was"}, {"revision": 1, "item": {"title": "x"}},
    {"revision": "1"}, {"room": None}, {"room": 1.5}])
def test_an_answer_holds_no_words(store, came_to):
    """Whichever tool gives them: what a record held is not kept beside it."""
    with pytest.raises(TypeError):
        answer(store, "toolu_1", came_to)
    assert kept_answers(store) == set()


def written_nothing(store):
    """A write of another tool's, which finds that it has nothing to put."""
    with store.part("another").writing():
        pass


@pytest.mark.parametrize("then", [
    SqliteStore._let_go, written_nothing,
    lambda store: put(store, {"n": 1}),
    lambda store: answer(store, "newest", {})],
    ids=["the store is opened", "another tool's write", "a write",
         "a write with an ID"])
@pytest.mark.parametrize("counts_for", [TEN_MINUTES, timedelta(days=40)])
def test_an_answer_goes_with_its_time_at_whatever_comes_next(
        store, clock, then, counts_for):
    """Its tool says how long that is, and it is kept no shorter either."""
    a_moment = timedelta(milliseconds=1)
    answer(store, "first", {}, counts_for=counts_for)
    answer(store, "next", {}, counts_for=counts_for + a_moment)
    clock.now += counts_for - a_moment
    then(store)
    assert kept_answers(store) - {"newest"} == {"first", "next"}
    clock.now += a_moment
    then(store)
    assert kept_answers(store) - {"newest"} == {"next"}


def test_an_answer_that_cannot_be_cleared_now_keeps_nobody_from_reading(
        folder, kept, clock):
    """As on a full disk, or where the file is only to be read. It goes once
    the file can be written again."""
    answer(kept, "old", {})
    clock.pass_(minutes=10)
    for path, mode in (folder.path, 0o500), (folder.store, 0o400):
        kept._let_go()
        with without_permission(path, mode):
            assert record(kept).revision == 1
            assert kept_answers(kept) == {"old"}
    kept._let_go()
    assert kept_answers(kept) == set()


def test_what_is_put_away_and_what_is_cleared_is_overwritten(store, path,
                                                             clock):
    """Nothing of it is left in the file, on a page that nothing uses or
    beside what took its place."""
    put(store, {"text": "xanthippe " * 2_000})
    put(store, {"text": "socrates"}, number=2)
    answer(store, "toolu_" + "alcibiades" * 500, {})
    lies = as_it_lies(path, STORE_KEY)
    assert b"xanthippe" in lies and b"alcibiades" in lies

    clock.pass_(minutes=10)
    put(store, {"text": "new"})
    lies = as_it_lies(path, STORE_KEY)
    assert b"xanthippe" not in lies and b"alcibiades" not in lies
    assert b"socrates" in lies and json.dumps({"text": "new"}).encode() in lies


def test_the_file_at_rest_is_the_whole_store_and_its_owners_alone(store,
                                                                  path):
    put(store, {"text": "x" * 20_000})
    assert [each.name for each in path.parent.iterdir()] == ["hudson.db"]
    assert path.stat().st_mode & 0o777 == 0o600


def test_a_write_is_on_disk_before_it_returns(folder, kept):
    """By what the connection that writes is set to, as the store is made and
    as it is opened again: every step of a write is flushed, on a Mac past
    the disk's own cache too, and its journal goes only after it."""
    kept._let_go()
    for _ in range(2):
        with kept.transaction("BEGIN IMMEDIATE") as connection:
            assert {setting: connection.execute(
                f"PRAGMA {setting}").fetchall() for setting in (
                    "synchronous", "fullfsync", "journal_mode")} == {
                "synchronous": [(3,)], "fullfsync": [(1,)],
                "journal_mode": [("delete",)]}
        kept._let_go()


def test_the_file_is_encrypted_and_marked(store, path):
    put(store, {"text": "a marked word"})
    held = path.read_bytes()
    assert b"marked" not in held and not held.startswith(b"SQLite format")
    with closing(driver.connect(path, STORE_KEY)) as connection:
        assert connection.execute("PRAGMA application_id").fetchall() == \
            [(schema.APPLICATION_ID,)]
        assert connection.execute("PRAGMA user_version").fetchall() == [(1,)]
        strict = connection.execute(
            "SELECT name, strict FROM pragma_table_list "
            "WHERE schema = 'main' AND name NOT LIKE 'sqlite_%' "
            "ORDER BY name").fetchall()
        assert strict == [("answers", 1), ("numbers", 1), ("records", 1)]


def test_a_store_that_was_cut_off_as_it_was_made_is_made_anew(path):
    (path.parent / ".hudson.db.new").write_bytes(b"half")
    (path.parent / ".hudson.db.new-journal").write_bytes(b"half")
    with closing(SqliteStore(path, lambda: STORE_KEY, Clock())) as store:
        assert put(store, {}).revision == 1
        assert [each.name for each in path.parent.iterdir()] == ["hudson.db"]


# What can be wrong with it.

@pytest.fixture
def folder(tmp_path):
    folder = Folder(tmp_path / "hudson")
    folder.make()
    return folder


@pytest.fixture
def kept(folder, clock):
    """A store on a folder, as the service has it, with one record that
    takes several pages of the file. It is not open."""
    store = SqliteStore(folder.store, _StoreKey(folder), clock)
    put(store, {"text": "x" * 20_000})
    store._let_go()
    yield store
    store.close()


@contextmanager
def moved(path):
    """A file that is away for a while."""
    away = path.with_name("away")
    path.rename(away)
    yield
    away.rename(path)


@contextmanager
def holding(path, held, mode=0o600):
    """A file that holds something else for a while."""
    was, was_mode = path.read_bytes(), path.stat().st_mode
    path.write_bytes(held)
    path.chmod(mode)
    yield
    path.write_bytes(was)
    path.chmod(was_mode)


@contextmanager
def without_permission(path, mode=0):
    was = path.stat().st_mode
    path.chmod(mode)
    yield
    path.chmod(was)


@contextmanager
def of_version(folder, version):
    key = folder.store_key.read_text()
    for each in (version, None):
        with closing(driver.connect(folder.store, key)) as connection:
            connection.execute(
                f"PRAGMA user_version = {each or schema.VERSION}")
        if each:
            yield


@contextmanager
def held_by_another(folder, begin="BEGIN EXCLUSIVE"):
    key = folder.store_key.read_text()
    with closing(driver.connect(folder.store, key)) as connection:
        connection.execute(begin)
        yield connection


def damaged(folder, page):
    """The store's file with a few bytes of one of its pages turned."""
    held = bytearray(folder.store.read_bytes())
    for place in range(4096 * page + 200, 4096 * page + 240):
        held[place] ^= 0xFF
    return bytes(held)


WRONG = {
    "the key is missing": (KEY_MISSING, lambda f: moved(f.store_key)),
    "the key is another": (KEY_OR_FILE,
                           lambda f: holding(f.store_key, b"d4" * 32)),
    "the key is no key": (KEY_REFUSED,
                          lambda f: holding(f.store_key, b"secret")),
    "the key is open to others": (
        KEY_REFUSED, lambda f: without_permission(f.store_key, 0o644)),
    "the key is not to be read": (KEY_REFUSED,
                                  lambda f: without_permission(f.store_key)),
    "the key's folder is refused": (
        KEY_REFUSED, lambda f: without_permission(f.store_key.parent)),
    "the file is missing": (FILE_MISSING, lambda f: moved(f.store)),
    "the file is not to be read": (NO_ACCESS,
                                   lambda f: without_permission(f.store)),
    "the file is empty": (KEY_OR_FILE, lambda f: holding(f.store, b"")),
    "the file is noise": (KEY_OR_FILE,
                          lambda f: holding(f.store, os.urandom(9_000))),
    "the file is cut": (KEY_OR_FILE, lambda f: holding(
        f.store, f.store.read_bytes()[:-4096])),
    "the file's first page is damaged": (
        KEY_OR_FILE, lambda f: holding(f.store, damaged(f, 0))),
    "the file is newer": (NEWER_VERSION, lambda f: of_version(f, 2)),
    "the file has no version": (KEY_OR_FILE, lambda f: of_version(f, -1)),
    "another process holds the file": (IN_USE, held_by_another),
}


def told(store, do):
    with pytest.raises(StoreUnavailable) as raised:
        do(store)
    return raised.value.reason


@pytest.mark.parametrize("wrong", WRONG)
def test_each_wrong_has_its_reason_changes_nothing_and_ends(
        folder, kept, wrong, monkeypatch):
    monkeypatch.setattr(driver, "BUSY_TIMEOUT", 0.05)
    reason, make = WRONG[wrong]
    before = folder.store.read_bytes()
    with make(folder):
        lies = {path: os.path.lexists(path) and path.stat().st_mode & 0o400
                and path.read_bytes()
                for path in (folder.store, folder.store_key)
                } if reason != IN_USE else {}
        for do in (SqliteStore.open, record, lambda s: put(s, {"n": 2})):
            assert told(kept, do) == reason
        for path, was in lies.items():
            assert (os.path.lexists(path) and path.stat().st_mode & 0o400
                    and path.read_bytes()) == was
        assert {each.name for each in folder.path.rglob("*")} <= \
            {"hudson.db", "keys", "hudson.key", "clients", "away"}
    if "version" in wrong or "newer" in wrong:
        before = folder.store.read_bytes()
    assert folder.store.read_bytes() == before
    assert record(kept).revision == 1
    assert put(kept, {"n": 2}).revision == 2


@pytest.mark.parametrize("wrong", WRONG)
def test_the_store_says_what_its_last_use_came_to(folder, kept, wrong,
                                                  monkeypatch):
    """Until it is used again, whatever has been put right meanwhile."""
    monkeypatch.setattr(driver, "BUSY_TIMEOUT", 0.05)
    reason, make = WRONG[wrong]
    for do in SqliteStore.open, record, lambda s: put(s, {"n": 2}):
        kept._let_go()
        assert kept.unusable() is None
        with make(folder):
            told(kept, do)
            assert kept.unusable() == reason
        assert kept.unusable() == reason
        do(kept)
        assert kept.unusable() is None


def test_a_store_that_is_not_open_yet_says_so_at_once(path):
    """And waits for no opening that is under way."""
    asked, go_on = threading.Event(), threading.Event()

    def key():
        asked.set()
        assert go_on.wait(20)
        return STORE_KEY
    sqlite.begin(path)
    with closing(SqliteStore(path, key, Clock())) as store:
        assert store.unusable() == OPENING
        opening = threading.Thread(target=store.open)
        opening.start()
        assert asked.wait(20)
        assert store.unusable() == OPENING
        assert told(store, record) == OPENING
        go_on.set()
        opening.join()
        assert store.unusable() is None


def test_a_store_that_a_tool_refused_to_write_can_be_used(folder, kept):
    """What a block raises of its own says nothing of the store."""
    with moved(folder.store_key):
        told(kept, record)
    with pytest.raises(ZeroDivisionError), kept.part(TOOL).writing():
        1 / 0
    assert kept.unusable() is None


@contextmanager
def no_room_for_any_byte():
    """A disk that takes no byte more, as a full one does, though it still
    makes a file and removes one."""
    limits = resource.getrlimit(resource.RLIMIT_FSIZE)
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, limits[1]))
    try:
        yield
    finally:
        resource.setrlimit(resource.RLIMIT_FSIZE, limits)


UNWRITTEN = {
    "the file is only to be read": (
        NO_ACCESS, lambda f: without_permission(f.store, 0o400)),
    "the folder takes no file": (
        NO_ACCESS, lambda f: without_permission(f.path, 0o500)),
    # By the system it is another error than a full disk's, and is met at the
    # same step.
    "the disk takes nothing": (FAILED, lambda f: no_room_for_any_byte()),
    "another process writes": (
        IN_USE, lambda f: held_by_another(f, "BEGIN IMMEDIATE")),
}


@pytest.mark.parametrize("wrong", UNWRITTEN)
def test_a_store_that_can_be_read_and_not_written_says_why(
        folder, kept, wrong, monkeypatch):
    """From the opening on, however often it is opened again and read, until
    it can be written: and what is found out about it changes no byte."""
    monkeypatch.setattr(driver, "BUSY_TIMEOUT", 0.05)
    reason, make = UNWRITTEN[wrong]
    before = record(kept)
    was = folder.store.read_bytes()
    for first in (lambda: told(kept, lambda s: put(s, {"n": 2})),
                  lambda: None):
        kept._let_go()
        with make(folder):
            first()
            for do in SqliteStore.open, record, SqliteStore.open, record:
                assert do(kept) in (None, before)
                assert kept.unusable() == reason
            assert [each.name for each in folder.path.glob("*.db*")] == \
                ["hudson.db"]
        assert kept.unusable() == reason
        kept.open()
        assert kept.unusable() is None
        assert folder.store.read_bytes() == was
    assert record(kept) == before


def test_a_write_that_is_carried_out_shows_that_the_store_can_be_written(
        folder, kept, monkeypatch):
    """Though another process kept it from that as the store was opened for
    it, and has let go since."""
    with held_by_another(folder, "BEGIN IMMEDIATE") as other:
        def lets_go(connection):
            assert kept._unwritable == IN_USE
            other.execute("ROLLBACK")
            driver.wait(connection)
        monkeypatch.setattr(sqlite, "wait", lets_go)
        assert put(kept, {"n": 2}).revision == 2
        assert kept.unusable() is None


def test_a_page_that_is_damaged_further_on_is_found_as_it_is_read(folder,
                                                                  kept):
    """Whichever of the record's pages it is: none is read as anything but
    what was written."""
    whole = folder.store.read_bytes()
    found = 0
    for page in range(len(whole) // 4096):
        with holding(folder.store, damaged(folder, page)):
            lies = folder.store.read_bytes()
            try:
                assert record(kept).held == {"text": "x" * 20_000}
            except StoreUnavailable as unavailable:
                found += 1
                assert unavailable.reason == KEY_OR_FILE
                with pytest.raises(StoreUnavailable):
                    with kept.part(TOOL).writing() as writing:
                        writing.put(1, {"after": writing.record(1).revision})
            assert folder.store.read_bytes() == lies
        kept._let_go()
    # Its first page, the tables' and the record's own.
    assert found >= 6
    assert record(kept).held == {"text": "x" * 20_000}


@pytest.mark.parametrize("column", ["held", "made", "changed"])
def test_zeros_in_any_part_of_a_record_are_damage(folder, kept, column):
    """As SQLCipher gives them of a damaged page, whatever stood on it."""
    with kept.transaction("BEGIN IMMEDIATE") as connection:
        connection.execute("PRAGMA ignore_check_constraints = ON")
        connection.execute(
            f"UPDATE records SET {column} = CAST(zeroblob(24) AS TEXT)")
    assert told(kept, record) == KEY_OR_FILE


def test_a_disk_with_no_room_takes_the_write_back(folder, kept):
    before = record(kept)
    was = folder.store.read_bytes()
    [[pages]] = kept._connection.execute("PRAGMA page_count").fetchall()
    kept._connection.execute(f"PRAGMA max_page_count = {pages}")
    assert told(kept, lambda store: put(store, {"text": "y" * 90_000})) == \
        DISK_FULL
    assert folder.store.read_bytes() == was
    # The next call opens the file again, and there is room.
    assert record(kept) == before
    assert put(kept, {"text": "y" * 90_000}).revision == 2


@pytest.mark.parametrize("error, reason", [
    (errno.ENOSPC, DISK_FULL), (errno.EDQUOT, DISK_FULL),
    (errno.EACCES, NO_ACCESS), (errno.EROFS, NO_ACCESS),
    (errno.EMFILE, FAILED), (errno.EIO, FAILED), (None, NO_ACCESS)])
def test_a_file_that_sqlite_cannot_open_is_told_by_what_the_system_says(
        store, path, monkeypatch, error, reason):
    """SQLite says only that it could not, as it does of the journal that it
    has no room to make. Where the system finds nothing wrong with the file
    and its folder, what it was is over, and only that much is said."""
    store.close()
    path.chmod(0)
    if error:
        def refused(*_, **__):
            raise OSError(error, os.strerror(error))
        monkeypatch.setattr(tempfile, "TemporaryFile", refused)
    with pytest.raises(StoreUnavailable) as told:
        with driver.translated(path):
            driver.connect(path, STORE_KEY)
    assert told.value.__cause__.sqlite_errorname == "SQLITE_CANTOPEN"
    assert told.value.reason == reason


def test_a_folder_that_takes_no_file_takes_no_write(folder, kept):
    with without_permission(folder.path, 0o500):
        assert told(kept, lambda store: put(store, {})) == NO_ACCESS
    assert put(kept, {}).revision == 2


def test_a_file_that_is_swapped_beneath_an_open_store_is_not_written(
        folder, kept):
    """A write to a file that no longer has its name would be lost."""
    record(kept)
    with moved(folder.store):
        assert told(kept, lambda store: put(store, {"n": 2})) == FILE_MISSING
        assert told(kept, record) == FILE_MISSING
    assert put(kept, {"n": 3}).revision == 2
    # Another that has its name is a file like any other, at the next call.
    folder.store.with_name("away").write_bytes(folder.store.read_bytes())
    folder.store.with_name("away").rename(folder.store)
    assert told(kept, lambda store: put(store, {"n": 4})) == FAILED
    assert put(kept, {"n": 4}).revision == 3


def test_a_file_that_is_only_to_be_read_is_read(folder, kept):
    with without_permission(folder.store, 0o400):
        assert told(kept, lambda store: put(store, {})) == NO_ACCESS
        assert record(kept).revision == 1


@contextmanager
def no_descriptor_left():
    """A process that has as many files open as it may."""
    limits, held = resource.getrlimit(resource.RLIMIT_NOFILE), []
    resource.setrlimit(resource.RLIMIT_NOFILE, (min(256, limits[0]),
                                                limits[1]))
    try:
        with pytest.raises(OSError) as full:
            while True:
                held.append(os.open(os.devnull, os.O_RDONLY))
        assert full.value.errno == errno.EMFILE
        yield
    finally:
        for each in held:
            os.close(each)
        resource.setrlimit(resource.RLIMIT_NOFILE, limits)


@pytest.mark.parametrize("opened", [True, False])
def test_a_process_with_no_descriptor_left_blames_neither_file_nor_key(
        folder, kept, opened):
    """Whether it is the journal of an open store that has none, or the key
    of one that is to be opened."""
    if opened:
        record(kept)
    with no_descriptor_left():
        reason = told(kept, lambda store: put(store, {"n": 2}))
    assert reason == FAILED
    assert put(kept, {"n": 2}).revision == 2


def test_a_lost_file_is_not_begun_anew(folder, kept):
    folder.store.unlink()
    for _ in range(2):
        assert told(kept, SqliteStore.open) == FILE_MISSING
    assert not list(folder.path.glob("*.db*"))
    assert not list(folder.path.glob(".*"))


def test_a_store_that_nobody_began_is_not_made(path):
    """By the adapter alone, whatever key it is given."""
    with closing(SqliteStore(path, lambda: STORE_KEY, Clock())) as store:
        assert told(store, SqliteStore.open) == FILE_MISSING
    assert list(path.parent.iterdir()) == []


# A first start.

def begin(folder):
    """Open a store on a folder that may have none, and put a record."""
    with closing(SqliteStore(folder.store, _StoreKey(folder),
                             Clock())) as store:
        return put(store, {"n": 1}).revision


# Each step at which a first start can be ended, by the function that takes
# it, from the first to the last.
STEPS = [(composition, "begin"), (whole_file.os, "fsync"),
         (whole_file.os, "replace"), (sqlite, "connect"),
         (schema, "make"), (sqlite.os, "rename"), (sqlite, "_flush_folder")]


def test_a_folder_with_no_store_and_no_key_is_given_both(folder):
    assert begin(folder) == 1
    assert {each.name for each in folder.path.rglob("*")} == {
        "hudson.db", "keys", "hudson.key", "clients"}


@pytest.mark.parametrize("module, step", STEPS)
def test_a_first_start_that_is_cut_off_is_gone_on_with(
        folder, monkeypatch, module, step):
    """As a kill cuts it off, which no code hears of."""
    class Cut(BaseException):
        pass

    def cut(*_):
        raise Cut
    with monkeypatch.context() as patched:
        patched.setattr(module, step, cut)
        with pytest.raises(Cut):
            begin(folder)
    assert begin(folder) in (1, 2)
    assert {each.name for each in folder.path.rglob("*")} == {
        "hudson.db", "keys", "hudson.key", "clients"}


@pytest.mark.parametrize("module, step", STEPS)
def test_a_first_start_with_no_room_is_over_once_there_is_some(
        folder, monkeypatch, module, step):
    def full(*_):
        raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))
    with closing(SqliteStore(folder.store, _StoreKey(folder),
                             Clock())) as store:
        with monkeypatch.context() as patched:
            patched.setattr(module, step, full)
            assert told(store, SqliteStore.open) == DISK_FULL
        assert put(store, {"n": 1}).revision == 1


def marks(folder):
    """What lies in the folder under a hidden name."""
    return [each.name for each in folder.path.glob(".*")]


def test_a_store_that_is_lost_with_its_keys_is_not_begun_over_the_loss(
        folder, kept):
    """As where both are away while the service runs, and the keys alone are
    back: a beginning that came to no key has left nothing behind."""
    record(kept)
    with moved(folder.store_key.parent):
        folder.store.unlink()
        for do in lambda store: put(store, {}), record, SqliteStore.open:
            assert told(kept, do) == FILE_MISSING
        assert marks(folder) == []
    for do in record, lambda store: put(store, {}):
        assert told(kept, do) == FILE_MISSING
    assert not folder.store.exists() and marks(folder) == []


def without_both(folder):
    """A folder whose store's file and key are both gone, and nothing else."""
    folder.store.unlink()
    folder.store_key.unlink()


@pytest.mark.parametrize("was", ["begun", "open", "never open"])
def test_a_store_that_is_gone_with_its_key_is_not_begun_anew(folder, was):
    """Though the folders of both are there: it is told as missing to every
    call, until the service is started again."""
    if was != "begun":
        begin(folder)
    with closing(SqliteStore(folder.store, _StoreKey(folder), Clock())
                 ) as store:
        if was == "never open":
            with moved(folder.store_key):
                assert told(store, SqliteStore.open) == KEY_MISSING
        else:
            put(store, {})
        without_both(folder)
        for do in (lambda s: put(s, {}), record, SqliteStore.open) * 2:
            assert told(store, do) == FILE_MISSING
        assert {each.name for each in folder.path.rglob("*")} == {"keys",
                                                                  "clients"}
    assert begin(folder) == 1


@pytest.mark.parametrize("step", ["open", "fsync", "replace", "rename"])
def test_a_beginning_that_failed_leaves_no_mark_without_its_key(
        tmp_path, monkeypatch, step):
    """Whichever time it is that the disk refuses the step, from the first to
    the last. Without its key the folder is as it was, so that one which is
    put back there is a lost store's."""
    does = getattr(os, step)
    for number in itertools.count(1):
        calls = []

        def full(*given, **more):
            calls.append(given)
            if len(calls) == number:
                raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))
            return does(*given, **more)
        folder = Folder(tmp_path / f"{number}")
        folder.make()
        with closing(SqliteStore(folder.store, _StoreKey(folder),
                                 Clock())) as store:
            with monkeypatch.context() as patched:
                patched.setattr(os, step, full)
                try:
                    store.open()
                except StoreUnavailable as unavailable:
                    assert unavailable.reason == DISK_FULL
                else:
                    break
            assert folder.store_key.exists() or marks(folder) == []
            # It is gone on with, or begun again, once there is room.
            assert put(store, {}).revision == 1
    assert number > 1


@pytest.mark.parametrize("number", [1, 2])
def test_a_restore_that_is_cut_off_leaves_no_mark(folder, kept, tmp_path,
                                                  monkeypatch, number):
    """At either of its moves: the store that is there is not in its place
    then, and is not to be begun anew."""
    class Cut(BaseException):
        pass
    rename, calls = os.rename, []

    def cut(*given):
        calls.append(given)
        if len(calls) == number:
            raise Cut
        rename(*given)
    sqlite.begin(folder.store)
    copy = tmp_path / "copy"
    copy.write_bytes(b"a copy")
    with monkeypatch.context() as patched:
        patched.setattr(sqlite.os, "rename", cut)
        with pytest.raises(Cut):
            sqlite.put_in_place(copy, folder.store, tmp_path / "aside.db")
    assert marks(folder) == []
    folder.store.unlink(missing_ok=True)
    assert told(kept, record) == FILE_MISSING


def test_a_store_that_is_lost_after_a_restore_is_not_begun_anew(folder,
                                                                 tmp_path):
    """Though its first start was cut off before the copy was put there."""
    sqlite.begin(folder.store)
    _StoreKey(folder)()
    copy = tmp_path / "copy"
    copy.write_bytes(b"a copy")
    sqlite.put_in_place(copy, folder.store, tmp_path / "aside.db")
    folder.store.unlink()
    with closing(SqliteStore(folder.store, _StoreKey(folder),
                             Clock())) as store:
        assert told(store, SqliteStore.open) == FILE_MISSING


def test_a_store_that_is_there_is_never_made_over(folder, kept):
    """Though the mark of a beginning lies beside it."""
    before = folder.store.read_bytes()
    sqlite.begin(folder.store)
    assert not sqlite.begun(folder.store)
    assert record(kept).revision == 1
    assert folder.store.read_bytes() == before


def test_the_key_of_a_store_that_is_there_is_never_made(folder, kept):
    folder.store_key.unlink()
    assert told(kept, record) == KEY_MISSING
    assert not folder.store_key.exists()


def test_a_lost_file_is_not_begun_anew_where_its_key_cannot_be_seen(folder,
                                                                    kept):
    """What the system does not let be known is not taken for absent, and
    what it refuses is the key, whatever became of the file."""
    folder.store.unlink()
    with without_permission(folder.store_key.parent):
        assert told(kept, record) == KEY_REFUSED
    assert told(kept, record) == FILE_MISSING
    assert [each.name for each in folder.path.iterdir()
            if each.is_file()] == []


def test_a_folder_that_takes_no_key_is_told_as_the_keys(folder):
    """On a first start, where neither file is there for the reason to be
    of."""
    with without_permission(folder.store_key.parent, 0o500):
        with closing(SqliteStore(folder.store, _StoreKey(folder),
                                 Clock())) as store:
            assert told(store, SqliteStore.open) == KEY_REFUSED
    assert begin(folder) == 1


def test_a_key_with_no_store_and_no_beginning_is_a_lost_stores(folder):
    key = made_key(folder.store_key)
    with closing(SqliteStore(folder.store, _StoreKey(folder),
                             Clock())) as store:
        assert told(store, record) == FILE_MISSING
    assert folder.store_key.read_text() == key
    assert [each.name for each in folder.path.iterdir()
            if each.is_file()] == []


# Turns.

def test_a_call_that_comes_as_the_store_opens_is_told_so(path):
    """While it still opens, whatever that takes."""
    begun, go_on = threading.Event(), threading.Event()

    def key():
        begun.set()
        assert go_on.wait(20)
        return STORE_KEY
    sqlite.begin(path)
    store = SqliteStore(path, key, Clock())
    opening = threading.Thread(target=store.open)
    opening.start()
    assert begun.wait(20)
    assert told(store, record) == OPENING
    assert opening.is_alive()
    go_on.set()
    opening.join()
    assert record(store) is None
    store.close()


def at_once(store, *calls):
    """What each of the calls is told, all of them made together."""
    together = threading.Barrier(len(calls))

    def one(do):
        together.wait()
        return told(store, do)
    with ThreadPoolExecutor(len(calls)) as threads:
        return list(threads.map(one, calls))


def test_a_file_that_another_process_holds_is_told_as_held_to_every_call(
        folder, kept):
    """However many come together: none waits for it as the store is opened,
    or the others would be told that it is still being opened."""
    with held_by_another(folder):
        assert set(at_once(kept, *[
            record, lambda store: put(store, {"n": 2})] * 10)) == {IN_USE}
    assert record(kept).revision == 1


class Watched:
    """What the adapter measures an opening by, which stands until a test
    moves it on. It knows how often it was read, and gives others a moment to
    go on before it is."""

    def __init__(self):
        self.now = 0.0
        self.reads = 0

    def monotonic(self):
        self.reads += 1
        time.sleep(0.001)
        return self.now


class Passing:
    """A connection to the store's file on which an hour passes before each
    write."""

    def __init__(self, connection, watch):
        self._connection = connection
        self._watch = watch

    def __getattr__(self, name):
        return getattr(self._connection, name)

    def execute(self, statement, *given):
        if statement == "BEGIN IMMEDIATE":
            self._watch.now += 3_600
        return self._connection.execute(statement, *given)


def test_a_file_that_another_process_writes_is_told_as_held_to_every_write(
        folder, kept, monkeypatch):
    """It can be opened and read, and each write waits for it in its turn.
    Between two of them the store is opened again, while the others wait. That
    is told as an opening only where it takes long itself, however long they
    have waited by then."""
    watch, told_so, opened = Watched(), [], kept._key
    monkeypatch.setattr(driver, "BUSY_TIMEOUT", 0)
    monkeypatch.setattr(sqlite, "_PATIENCE", 0.001)
    monkeypatch.setattr(sqlite, "time", watch)
    monkeypatch.setattr(sqlite, "connect", lambda *given, **how: Passing(
        driver.connect(*given, **how), watch))
    writes = [lambda store: put(store, {"n": 2})] * 16

    def looked_at():
        """The key, once another that waits has looked how long this opening
        has lasted, where there is another."""
        reads = watch.reads
        until(lambda: watch.reads > reads or
              len(told_so) >= len(writes) - 1)
        return opened()

    def told_as(do):
        def one(store):
            try:
                do(store)
            finally:
                told_so.append(do)
        return one
    with held_by_another(folder, "BEGIN IMMEDIATE"):
        assert record(kept).revision == 1
        monkeypatch.setattr(kept, "_key", looked_at)
        assert set(at_once(kept, *map(told_as, writes))) == {IN_USE}
    assert put(kept, {"n": 2}).revision == 2


def test_a_call_waits_for_the_write_before_it_however_long(store,
                                                           monkeypatch):
    monkeypatch.setattr(sqlite, "_PATIENCE", 0.01)
    begun, go_on, found = threading.Event(), threading.Event(), []

    def write():
        with store.part(TOOL).writing() as writing:
            writing.put(1, {"n": 1})
            begun.set()
            assert go_on.wait(20)
    writer = threading.Thread(target=write)
    reader = threading.Thread(target=lambda: found.append(record(store)))
    writer.start()
    assert begun.wait(20)
    reader.start()
    time.sleep(0.1)
    assert found == []
    go_on.set()
    writer.join()
    assert until(lambda: found)[0].held == {"n": 1}
    reader.join()


def test_a_store_that_was_closed_stays_closed(store, path):
    store.close()
    with pytest.raises(StoreUnavailable):
        record(store)
    assert store._connection is None


def test_every_reason_is_told_in_words():
    for reason, words in REASONS.items():
        assert str(StoreUnavailable(reason)) == words
        assert not words.endswith(".")
        # What it is, and then what ends it.
        assert ". " in words
    assert len(set(REASONS.values())) == len(REASONS) == 10


def test_each_of_the_two_that_can_be_refused_is_named_by_its_reason():
    """The key and its folder by one, the file and its folder by the
    other."""
    assert REASONS[KEY_REFUSED] == (
        "its key file cannot be used. It must hold nothing but the key, and "
        "only its owner must be able to read it")
    assert REASONS[NO_ACCESS].startswith("the system refuses access to its "
                                         "file.")
    assert "key" not in REASONS[NO_ACCESS]


def test_only_a_file_that_is_missing_or_damaged_is_to_be_restored():
    """Of one that is refused, a copy would take the place of the newer."""
    assert {reason for reason, words in REASONS.items()
            if "restore" in words} == {FILE_MISSING, KEY_OR_FILE}
    assert "permissions" in REASONS[NO_ACCESS]
