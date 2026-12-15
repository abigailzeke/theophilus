"""A session's context stored once: built and stored at the session's first
call, with the time of that call, and given back unchanged at every later
call, on a later day, after the memory has moved on, once the palace is
opened again, and from any thread or palace; a build that writes nothing
but its parts and queues nothing; a stored context that logic never asks
the store to write again, and that the adapter refuses to change or
delete behind it; a store that fails part way leaving nothing, so that
the next call builds again; and the arguments of a call checked before
anything is stored."""

import threading
from datetime import datetime, timedelta, timezone

import pytest
from session_fixtures import AGENT, S1, USER
from consolidation_runner import beside, consolidate, tables
from context_support import (
    Happening,
    Joined,
    New,
    at,
    happened,
    profile,
    statement_round,
    summarised,
)
from door_support import calls_to

from mindpalace import MindPalace, Part, StorageError, WriteRefusedError
from mindpalace.store.sqlite import SqliteUnit

NOW = at(10, 23, 30)


def snapshot(palace):
    return {table: palace._query(f"SELECT * FROM {table} ORDER BY 1")
            for table in tables(palace)}


def stored(palace, session):
    return palace._query(
        "SELECT position, name, part_group, text, built FROM contexts "
        "WHERE session = ? ORDER BY position", (session,))


@pytest.fixture
def ready(palace):
    palace.set_parties(AGENT, USER)
    return palace


def move_everything_on(palace):
    """A change to what every part is made from, each through the
    door."""
    happened(palace, "s-moved", [
        Happening(at(9, 22), "Jonah Price feels well.",
                  entities=(AGENT, USER)),
        Happening(at(10, 22), "Jonah Price met Marta Kovač.",
                  entities=(USER, "Marta Kovač"))],
        events=[Joined("Jonah Price is well.",
                       ("Jonah Price feels well.",),
                       entities=(AGENT, USER), pairs=((AGENT, USER),))],
        profiles={AGENT: profile(["Quill keeps the diary."], "The agent."),
                  USER: profile(["Jonah Price is well."], "The user."),
                  f"{AGENT} & {USER}": profile(
                      ["They talk each evening."], "Old friends.",
                      relationship=True)},
        new=[New("Marta Kovač", "A neighbour.")])
    summarised(palace, {at(7).date(): "A busy day."})
    palace.record_message("s-2", at(10, 23), "user", "One more thing.")
    palace.set_settings({"recent_messages_tokens": 100})


# Stored at the first call, and given back after.

def test_the_first_call_stores_the_parts_with_the_time_of_the_call(ready):
    parts = ready.build_context("s-1", NOW)
    assert stored(ready, "s-1") == [
        (position, part.name, part.group, part.text,
         "2026-12-10T23:30:00.000+01:00")
        for position, part in enumerate(parts, start=1)]
    assert all(isinstance(part, Part) for part in parts)
    assert isinstance(parts, list)


def test_every_later_call_gives_the_stored_parts_unchanged(directory, key):
    with MindPalace(directory, key) as palace:
        palace.set_parties(AGENT, USER)
        palace.record_message("s-0", at(9, 20), "user", "Hello, Quill.")
        first = palace.build_context("s-1", NOW)
        move_everything_on(palace)
        # A later call, on a later day, after the memory has moved on.
        assert palace.build_context("s-1", NOW + timedelta(days=3)) == first
        assert palace.build_context("s-1") == first
        # A new session sees every change.
        later = palace.build_context("s-2", NOW)
        assert [a.text == b.text for a, b in zip(first, later)] == \
            [False] * 7
    with MindPalace(directory, key) as palace:
        assert palace.build_context("s-1", NOW) == first


def test_a_build_writes_nothing_but_its_parts_and_queues_nothing(palace):
    consolidate(palace, S1)
    palace.record_message("s-0", at(9, 20), "user", "Hello, Quill.")
    before = snapshot(palace)
    palace.build_context("s-1", NOW)
    after = snapshot(palace)
    assert len(after.pop("contexts")) == 7
    before.pop("contexts")
    assert after == before
    again = snapshot(palace)
    palace.build_context("s-1", NOW)
    palace.build_context("s-1", NOW + timedelta(days=1))
    assert snapshot(palace) == again


def test_each_sessions_context_is_its_own(ready):
    first = ready.build_context("s-1", NOW)
    ready.record_message("s-1", at(10, 23, 31), "user", "Hello, Quill.")
    second = ready.build_context("s-2", NOW)
    assert second != first and "Hello, Quill." in second[6].text
    assert [len(stored(ready, session)) for session in ("s-1", "s-2")] == \
        [7, 7]
    assert ready.build_context("s-1", NOW) == first


# Never written again: refused by logic first, by the adapter behind it.

def test_logic_never_asks_the_store_to_write_a_stored_context(ready,
                                                              monkeypatch):
    saves = calls_to(monkeypatch, "save_context")
    first = ready.build_context("s-1", NOW)
    assert len(saves) == 1
    ready.record_message("s-0", at(10, 9), "user", "Something new.")
    assert ready.build_context("s-1", NOW + timedelta(days=1)) == first
    assert ready.build_context("s-1") == first
    assert len(saves) == 1


def test_the_store_refuses_to_store_a_sessions_context_again(ready, key):
    first = ready.build_context("s-1", NOW)
    forged = [Part(part.name, part.group, "# Forged\n\nForged.")
              for part in first]
    for parts in (first, forged, forged[:1]):
        with pytest.raises(WriteRefusedError,
                           match="a session's part is stored once"):
            with beside(ready, key) as unit:
                unit.save_context("s-1", parts, NOW)
    assert ready.build_context("s-1", NOW) == first
    assert len(stored(ready, "s-1")) == 7


@pytest.mark.parametrize("statement, rule", [
    ("UPDATE contexts SET text = '# Forged\n\nForged.'", "never changed"),
    ("UPDATE contexts SET session = 's-2'", "never changed"),
    ("DELETE FROM contexts", "never deleted"),
    ("DELETE FROM contexts WHERE position = 7", "never deleted"),
    ("INSERT OR REPLACE INTO contexts (session, position, name, part_group, "
     "text, built) VALUES ('s-1', 1, 'forged', 'stable', '# Forged', "
     "'2026-12-10T23:30:00.000+01:00')", "never deleted"),
    ("INSERT INTO contexts (session, position, name, part_group, text, "
     "built) VALUES ('s-1', 1, 'forged', 'stable', '# Forged', "
     "'2026-12-10T23:30:00.000+01:00') ON CONFLICT DO UPDATE SET "
     "text = excluded.text", "never changed"),
], ids=["text", "session", "all", "one", "replace", "upsert"])
def test_the_adapter_refuses_to_change_or_delete_a_stored_context(
        ready, key, statement, rule):
    first = ready.build_context("s-1", NOW)
    rows = stored(ready, "s-1")
    with pytest.raises(WriteRefusedError, match=rule):
        statement_round(ready, key, statement)
    assert stored(ready, "s-1") == rows
    assert ready.build_context("s-1", NOW) == first


# The database failing in the middle of the store.

def test_a_store_that_fails_part_way_stores_nothing_and_the_next_call_builds(
        ready, monkeypatch):
    ready.record_message("s-0", at(9, 20), "user", "Hello, Quill.")
    original = SqliteUnit.save_context

    def part_way(self, session, parts, built):
        original(self, session, list(parts)[:3], built)
        raise StorageError("the database or disk is full")

    monkeypatch.setattr(SqliteUnit, "save_context", part_way)
    before = snapshot(ready)
    with pytest.raises(StorageError):
        ready.build_context("s-1", NOW)
    assert snapshot(ready) == before
    monkeypatch.setattr(SqliteUnit, "save_context", original)
    parts = ready.build_context("s-1", NOW)
    assert len(stored(ready, "s-1")) == 7
    assert ready.build_context("s-1", NOW + timedelta(days=1)) == parts
    # The same parts as a session whose store never failed.
    assert ready.build_context("s-2", NOW) == parts


# From any thread, and from another palace on the same directory.

def test_two_threads_building_one_sessions_context_get_the_same_parts(
        ready):
    found = []
    threads = [threading.Thread(
        target=lambda: found.append(ready.build_context("s-1", NOW)))
        for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(found) == 2 and found[0] == found[1]
    assert ready._query("SELECT count(*) FROM contexts") == [(7,)]


def test_two_palaces_building_one_sessions_context_get_the_same_parts(
        directory, key):
    with MindPalace(directory, key) as first:
        first.set_parties(AGENT, USER)
        first.record_message("s-0", at(9, 20), "user", "Hello, Quill.")
        with MindPalace(directory, key) as second:
            found = {}
            # Each starts at its own time: whichever stores first, the
            # other is given what it stored.
            threads = [threading.Thread(
                target=lambda palace=palace, now=now: found.setdefault(
                    now, palace.build_context("s-1", now)))
                for palace, now in ((first, NOW),
                                    (second, NOW + timedelta(days=2)))]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
        assert len(found) == 2
        one, other = found.values()
        assert one == other
        assert first._query("SELECT count(*) FROM contexts") == [(7,)]


# The time of the call.

def test_with_no_time_given_the_palaces_clock_gives_it(ready):
    ready._clock = lambda: datetime(2026, 12, 2, 9, 0, 0, 123456,
                                    tzinfo=timezone(timedelta(hours=1)))
    parts = ready.build_context("s-1")
    assert "## Today, Wednesday 2 December 2026" in parts[5].text
    assert {row[4] for row in stored(ready, "s-1")} == {
        "2026-12-02T09:00:00.123+01:00"}


@pytest.mark.parametrize("session, now, error", [
    (7, NOW, TypeError),
    (None, NOW, TypeError),
    ("", NOW, ValueError),
    ("s" * 201, NOW, ValueError),
    ("s\x00", NOW, ValueError),
    ("s\ud800", NOW, ValueError),
    ("s-1", datetime(2026, 12, 10, 23, 30), ValueError),
    ("s-1", "2026-12-10T23:30:00+01:00", TypeError),
    ("s-1", datetime(2026, 12, 10, 23, 30, tzinfo=timezone(
        timedelta(seconds=30))), ValueError),
], ids=["session-int", "session-none", "session-empty", "session-long",
        "session-nul", "session-half-pair", "naive", "text",
        "offset-seconds"])
def test_arguments_of_another_form_are_refused_and_nothing_stored(
        ready, session, now, error):
    with pytest.raises(error):
        ready.build_context(session, now)
    assert ready._query("SELECT count(*) FROM contexts") == [(0,)]


@pytest.mark.parametrize("now", [
    datetime(1, 1, 1, 2, 0, tzinfo=timezone.utc),
    datetime(1, 1, 6, 12, 0, tzinfo=timezone.utc),
], ids=["before-the-first-day-starts", "first-week"])
def test_a_time_before_the_five_days_before_yesterday_is_refused(
        ready, now):
    with pytest.raises(ValueError, match="five days before yesterday"):
        ready.build_context("s-1", now)
    assert ready._query("SELECT count(*) FROM contexts") == [(0,)]
    early = datetime(1, 1, 7, 12, 0, tzinfo=timezone.utc)
    assert "## Today, Sunday 7 January 1" in ready.build_context(
        "s-1", early)[5].text

