"""The events as they are stored: what the schema refuses whoever writes,
tried on the connection itself, and with it the other rows that the decisions
of a run leave, which are the episodes of a moment and the requests that
wait; and an event as the core writes it and as it is read."""

from datetime import date

import pytest

from palace.core import limits
from palace.outbound.sqlite import driver
from palace.ports.db import DayStart, Event
from support import (
    Uncommitted,
    added,
    joined,
    person,
    record,
    said,
    told,
)
from test_episodes import AT, _count, _row, _set

EVENT = {"event": 1, "version": 1, "made_at": AT, "made_offset": 480,
         "made_by": "'decide_event'", "made_from": "NULL",
         "text": "'The boat cost 850 pounds.'"}

# A text as long as the core lets one be, by which it refuses a longer one of
# a model's: the schema takes no other for the longest.
LONGEST = f"printf('%.*c', {limits.EVENT}, 'a')"


@pytest.fixture
def connection(memory, database):
    """The adapter's own connection to a memory of six messages, each with an
    episode of its number."""
    record(memory, *map(str, range(1, 7)))
    for number in range(1, 7):
        told(database, f"Thing {number}.", messages=(number,))
    return database._connection


def _event(connection, *episodes, **changed):
    """A version of an event in one transaction, its own row after those of
    its episodes. One that is not the first is made from the one before."""
    row = {**EVENT, **changed}
    if "made_from" not in changed and isinstance(row["version"], int):
        row["made_from"] = row["version"] - 1 or "NULL"
    connection.execute("BEGIN")
    try:
        for episode in episodes:
            _row(connection, "event_episodes", event=row["event"],
                 version=row["version"], episode=episode)
        _row(connection, "event_versions", **row)
        connection.execute("COMMIT")
    finally:
        if connection.in_transaction:
            connection.execute("ROLLBACK")


def _joined(connection):
    return dict(connection.execute("SELECT episode, event FROM joined"))


def test_an_event_that_keeps_every_rule_is_taken(connection):
    """Its current version alone holds an episode."""
    _event(connection, 1, 2)
    _event(connection, 1, 2, 5, version=2, told_from="'2026'",
           told_to="'2026-12-07T10:15'", told_first_day="'2026-01-01'",
           told_last_day="'2026-12-07'", text=LONGEST)
    _event(connection, 6, 4, event=2)
    assert _joined(connection) == {1: 1, 2: 1, 5: 1, 4: 2, 6: 2}
    assert connection.execute("SELECT id, version FROM events ORDER BY id"
                              ).fetchall() == [(1, 2), (2, 1)]
    assert _count(connection, "event_versions") == 3


@pytest.mark.parametrize("episodes, why", [
    ((), "two episodes or more"), ((1,), "two episodes or more"),
    ((1, 9), "FOREIGN KEY"), ((1, 1), "UNIQUE"), ((1, "NULL"), "NOT NULL")])
def test_an_event_joins_two_episodes_that_there_are(connection, episodes,
                                                    why):
    with pytest.raises(driver.Error, match=why):
        _event(connection, *episodes)
    assert _count(connection, "event_versions") == 0
    assert _count(connection, "event_episodes") == 0


@pytest.mark.parametrize("version", [2, 3])
def test_nor_may_a_later_version_join_fewer(connection, version):
    for before in range(1, version):
        _event(connection, 1, 2, version=before)
    with pytest.raises(driver.Error, match="two episodes or more"):
        _event(connection, 1, version=version)


@pytest.mark.parametrize("column, value", [
    ("text", "''"), ("text", "NULL"), ("text", f"{LONGEST} || 'a'"),
    ("text", "'One' || char(10) || 'line'"), ("text", "'a' || char(13)"),
    ("text", "'a' || char(8233)"), ("text", "'a' || char(133)"),
    ("text", "'a' || char(9)"), ("text", "'a' || char(127)"),
    ("text", "'a' || char(0) || 'b'"), ("event", 0), ("event", -1),
    ("event", "NULL"), ("made_at", "'2026-12-07'"), ("made_offset", 1440),
    ("made_by", "''"), ("made_from", 1),
    *((column, value) for column in ("told_from", "told_to") for value in (
        "''", "'26'", "'2026-13'", "'2026-02-30'", "'2026-12-07T24:00'",
        "'2026-12-07T10:15:00'", "'now'"))])
def test_a_version_of_an_event_that_breaks_a_rule_is_refused(connection,
                                                             column, value):
    days = {} if not column.startswith("told") else {
        "told_first_day": "'2026-01-01'", "told_last_day": "'2026-12-07'"}
    with pytest.raises(driver.Error, match="CHECK|NOT NULL"):
        _event(connection, 1, 2, **{**days, column: value})
    assert _count(connection, "event_versions") == 0


@pytest.mark.parametrize("changed", [
    {"told_from": "'2026'"}, {"told_first_day": "'2026-01-01'"},
    {"told_first_day": "'2026-01-01'", "told_last_day": "'2026-01-02'"},
    {"told_to": "'2026'", "told_first_day": "'2026-01-01'"},
    {"told_from": "'2026'", "told_first_day": "'2026-01-02'",
     "told_last_day": "'2026-01-01'"}])
def test_the_days_an_event_tells_of_are_there_with_its_time_alone(connection,
                                                                  changed):
    with pytest.raises(driver.Error, match="CHECK"):
        _event(connection, 1, 2, **changed)


def test_an_episode_is_in_the_current_version_of_one_event_at_most(
        connection):
    """Of a new event and of the next version of one there is alike. One that
    has left an event may be in another, and then not come back."""
    _event(connection, 1, 2, 3)
    _event(connection, 5, 6, event=2)
    for given in ({"event": 3}, {"event": 2, "version": 2}):
        with pytest.raises(driver.Error, match="in one event at most"):
            _event(connection, 3, 4, **given)
    # What it held already is its own.
    _event(connection, 1, 2, version=2)
    assert _joined(connection) == {1: 1, 2: 1, 5: 2, 6: 2}
    _event(connection, 3, 4, event=3)
    with pytest.raises(driver.Error, match="in one event at most"):
        _event(connection, 1, 2, 3, version=3)
    assert _joined(connection) == {1: 1, 2: 1, 3: 3, 4: 3, 5: 2, 6: 2}


def test_a_version_of_an_event_is_written_whole_and_never_changed(
        connection):
    _event(connection, 1, 2)
    for table, column in (("event_versions", "text"),
                          ("event_episodes", "episode")):
        with pytest.raises(driver.Error, match="version is never changed"):
            connection.execute(f"UPDATE {table} SET {column} = {column}")
        with pytest.raises(driver.Error, match="version is never deleted"):
            connection.execute(f"DELETE FROM {table}")
    for verb in ("INSERT", "REPLACE", "INSERT OR IGNORE"):
        with pytest.raises(driver.Error, match="written whole"):
            _row(connection, "event_episodes", verb, event=1, version=1,
                 episode=3)
    # Nor is an episode kept for a version that never came.
    with pytest.raises(driver.Error, match="FOREIGN KEY"):
        _row(connection, "event_episodes", event=1, version=2, episode=3)
    assert _count(connection, "event_episodes") == 2


def test_a_version_of_an_event_is_one_more_than_the_last(connection):
    """So that no event is given the number of another."""
    with pytest.raises(driver.Error, match="one more than the last"):
        _event(connection, 1, 2, version=2)
    _event(connection, 1, 2)
    for version in (3, 0):
        with pytest.raises(driver.Error, match="one more than the last"):
            _event(connection, 1, 2, version=version)
    with pytest.raises(driver.Error, match="written whole"):
        _event(connection, 1, 3)
    for source in ("NULL", 2, 9):
        with pytest.raises(driver.Error, match="CHECK"):
            _event(connection, 1, 2, version=2, made_from=source)
    _event(connection, 1, 2, version=2)
    _event(connection, 1, 2, version=3, made_from=1)
    assert connection.execute("SELECT version, made_from FROM event_versions "
                              "ORDER BY version").fetchall() == [
        (1, None), (2, 1), (3, 1)]


def test_an_event_is_in_both_its_indexes_by_its_current_text(connection):
    _event(connection, 1, 2, text="'A boat to \u6771\u4eac.'")
    _event(connection, 1, 2, version=2, text="'A ferry to \u4eac\u90fd.'")
    _event(connection, 3, 4, event=2, text="'A boat.'")
    for index, word, found in (
            ("text", "boat", [2]), ("text", "ferry", [1]),
            ("characters", "\u6771", []), ("characters", "\u90fd", [1])):
        assert [number for number, in connection.execute(
            f"SELECT rowid FROM events_{index} WHERE events_{index} MATCH ?",
            (word,))] == found
        connection.execute(f"INSERT INTO events_{index} (events_{index}, "
                           f"rank) VALUES ('integrity-check', 1)")


# The episodes of a moment.

def test_a_version_of_a_moment_is_tied_to_an_episode_once_and_for_good(
        connection, memory):
    memory.keep_moment("The harbour", "Why")
    good = {"moment": 1, "version": 1, "episode": 2}
    _row(connection, "moment_episodes", **good)
    for changed, why in (({}, "UNIQUE"), ({"episode": 9}, "FOREIGN"),
                         ({"version": 2}, "FOREIGN"),
                         ({"moment": 2}, "FOREIGN")):
        with pytest.raises(driver.Error, match=why):
            _row(connection, "moment_episodes", **{**good, **changed})
    with pytest.raises(driver.Error, match="never changed"):
        connection.execute("UPDATE moment_episodes SET episode = 3")
    with pytest.raises(driver.Error, match="never deleted"):
        connection.execute("DELETE FROM moment_episodes")
    _row(connection, "moment_episodes", **{**good, "episode": 3})
    assert _count(connection, "moment_episodes") == 2


# The requests that wait.

@pytest.fixture
def asking(connection, database):
    """The same memory, with a lasting request for its seventh episode."""
    told(database, "Ines asked to be called Nes.", kind="asked", lasting=True)
    return connection


def test_a_request_waits_until_it_is_settled_and_is_never_deleted(asking,
                                                                  memory):
    memory.edit_instructions(0, added("Call her Nes."))
    _row(asking, "pending_requests", episode=7, waits=1)
    with pytest.raises(driver.Error, match="UNIQUE"):
        _row(asking, "pending_requests", episode=7, waits=1)
    with pytest.raises(driver.Error, match="CHECK"):
        asking.execute("UPDATE pending_requests SET closed_by = 1")
    with pytest.raises(driver.Error, match="FOREIGN KEY"):
        asking.execute("UPDATE pending_requests SET waits = 0, "
                       "closed_by = 2")
    asking.execute("UPDATE pending_requests SET waits = 0, closed_by = 1")
    asking.execute("UPDATE pending_requests SET closed_by = NULL")
    for statement in ("DELETE FROM pending_requests",
                      "REPLACE INTO pending_requests VALUES (7, 1, NULL)"):
        with pytest.raises(driver.Error, match="a request is never deleted"):
            asking.execute(statement)
    assert asking.execute("SELECT * FROM pending_requests").fetchall() == [
        (7, 0, None)]


def test_a_request_is_a_lasting_episode_that_asks(asking, database):
    told(database, "Ines asked for the time.", kind="asked")
    told(database, "Ines is called Nes.", kind="said", lasting=True)
    for episode in (1, 8, 9, 10):
        with pytest.raises(driver.Error, match="lasting episode that asks"):
            _row(asking, "pending_requests", episode=episode, waits=1)
    for waits in (2, "NULL"):
        with pytest.raises(driver.Error, match="CHECK|NOT NULL"):
            _row(asking, "pending_requests", episode=7, waits=waits)


# Two calls of one function at one message.

def test_a_step_may_be_one_of_several_calls_at_a_message(connection):
    good = {"run": 1, "function": "'decide'", "first_message": 1,
            "last_message": 1, "answer": "'{}'"}
    for call in ("NULL", 1, 2):
        _row(connection, "steps", **good, call=call)
    for changed in ({"call": 0}, {"call": -1}, {
            "call": 1, "first_message": "NULL", "last_message": "NULL"}):
        with pytest.raises(driver.Error, match="CHECK"):
            _row(connection, "steps", **{**good, **changed})
    for changed in ({"function": "'decide'", "at_call": 1},
                    {"function": "'decide'", "at_message": 1, "at_call": 0}):
        with pytest.raises(driver.Error, match="CHECK"):
            _set(connection, **changed)
    _set(connection, function="'decide'", at_message=1, at_call=2)
    _set(connection, state="'completed'", ended_at=AT, ended_offset=480)
    with pytest.raises(driver.Error, match="a run that has ended"):
        _set(connection, at_call=1)


# An event as the core writes it.

def _held(database, number=1, version=None):
    with database.reading(60, lambda: False) as unit:
        return unit.event(number, version)


def _episode(database, number):
    with database.reading(60, lambda: False) as unit:
        return unit.episode(number)


def _on_days(memory, *days):
    """Record a message on each of these days of December, at noon."""
    for place, day in enumerate(days):
        memory.record_message(**said(f"{place} {day}", "a",
                                     time=f"2026-12-{day:02}T12:00:00Z"))


def test_an_event_is_what_its_episodes_are(memory, database):
    """The days, the people and the mentions are each there once, where an
    episode last had it, and as that one has it. Nothing of them is stored
    again."""
    _on_days(memory, 7, 9, 8, 9)
    mara, joan = person(database, "Mara"), person(database, "Joan")
    ids = [told(database, "One", messages=(1,), names=(mara, joan),
                mentions=("the  PETREL", "Oslo")),
           told(database, "Two", messages=(4,), about=(1,), lasting=True,
                mentions_only=("The Petrel",)),
           told(database, "Three", messages=(3,), about=(mara,)),
           told(database, "Four", messages=(2,), about=(1,),
                mentions=("oslo", "Bergen"))]
    assert joined(database, *ids[::-1], text="It is \"known\".",
                  told_from="2026-11", told_to="2026-12-01") == "event:1"
    held = _held(database)
    assert held == Event(
        "It is \"known\".", "2026-11", "2026-12-01",
        (date(2026, 11, 1), date(2026, 12, 1)), (1, 4, 3, 2), 1, 1, True,
        (date(2026, 12, 7), date(2026, 12, 8), date(2026, 12, 9)),
        {joan: "Joan", mara: "Mara", 1: "Ines"},
        ("oslo", "Bergen", "The Petrel"), {}, (1,), False, True)
    assert [*held.names] == [joan, mara, 1]
    memory.record_message(**said("k", "a", name="Zoe"))
    assert _held(database).names[1] == "Zoe"
    # No episode was changed, and each says which event holds it.
    assert [_episode(database, number).event for number in (1, 2, 3, 4)] == \
        [1] * 4
    assert _episode(database, 1).text == "One"
    assert _held(database, 2) is None and _held(database, 1, 2) is None


def test_what_a_thing_of_an_event_is_may_come_from_an_episode_outside_it(
        memory, database):
    """That is in no event at all, and was said before or since. A version of
    before gives it as it is now, as it does the names of the people."""
    _on_days(memory, 7, 8, 9)
    told(database, messages=(1,), mentions=("OSLO", "the petrel"),
         things={"OSLO": "a city"})
    ids = [told(database, messages=(2,), mentions=("the Petrel", "Oslo")),
           told(database, messages=(2,), mentions=("Rex", "the Petrel"))]
    joined(database, *ids)
    assert _held(database).mentions == ("Oslo", "Rex", "the Petrel")
    assert _held(database).what == {"Oslo": "a city"}
    told(database, messages=(3,), mentions=("the Petrel", "Rex"),
         things={"the Petrel": "a ferry"})
    assert _held(database).what == {"Oslo": "a city",
                                    "the Petrel": "a ferry"}
    joined(database, "episode:4", event="event:1")
    assert _held(database, 1, 1).what == _held(database).what


def test_an_event_is_lasting_when_one_of_its_episodes_is(memory, database):
    record(memory, "a")
    ids = [told(database) for _ in range(3)]
    event = joined(database, *ids[:2])
    assert _held(database).lasting is False
    joined(database, told(database, lasting=True), event=event)
    assert _held(database).lasting is True
    assert _held(database, 1, 1).lasting is False
    # Its latest episode decides nothing.
    joined(database, ids[2], event=event)
    assert _held(database).lasting is True


def test_an_event_is_about_whom_its_first_telling_that_lasts_is(memory,
                                                                database):
    """And not whom that only names, nor whom one of a day alone is about,
    though this was told before it. Whatever joins it since changes nothing of
    that, though it was said before all the others, or was known before them
    and was in no event."""
    _on_days(memory, 7, 8, 9)
    mara, joan = person(database, "Mara"), person(database, "Joan")
    ids = [told(database, messages=(message,), about=about, names=names,
                lasting=lasting)
           for message, about, names, lasting in (
               (2, (1, joan), (), True), (2, (mara,), (), False),
               (3, (joan,), (mara,), True),
               # Of a message that was read late.
               (1, (mara, joan), (), True), (3, (1,), (), True))]
    event = joined(database, *ids[1:4])
    assert _held(database).episodes == (4, 2, 3)
    for joins in ((), (ids[4],), (ids[0],)):
        joined(database, *joins, event=event)
        assert _held(database).about == (joan,)
    assert _held(database).episodes == (4, 1, 2, 3, 5)


def test_an_event_about_things_alone_comes_to_be_about_the_first_that_is_named(
        memory, database):
    """By a telling that lasts, as before. One of a day alone gives nobody."""
    record(memory, "a")
    mara, joan = person(database, "Mara"), person(database, "Joan")
    event = joined(database, told(database, about=(joan,)), *(
        told(database, about=(), names=(mara,), mentions=("Oslo",),
             lasting=True) for _ in range(2)))
    for about, lasting, now in (((joan,), False, ()),
                                ((mara, 1), True, (1, mara)),
                                ((joan,), True, (1, mara))):
        assert _held(database, 1, 1).about == ()
        joined(database, told(database, about=about, lasting=lasting),
               event=event)
        assert _held(database).about == now


@pytest.mark.parametrize("kinds, asks, happened", [
    ((("said", True), ("said", False)), False, False),
    ((("said", True), ("happened", False)), False, True),
    # What is asked for that day alone is no lasting request, though the
    # event lasts by another of its episodes.
    ((("asked", False), ("said", True)), False, False),
    ((("asked", True), ("said", False)), True, False),
    ((("asked", True), ("happened", False)), True, True)])
def test_an_event_says_whether_it_asks_and_whether_it_happened(
        memory, database, kinds, asks, happened):
    record(memory, "a")
    joined(database, *(told(database, kind=kind, lasting=lasting)
                       for kind, lasting in kinds))
    assert (_held(database).asks, _held(database).happened) == (
        asks, happened)


def test_the_next_version_has_every_episode_of_the_one_before(memory,
                                                              database):
    """And those that join, each once, of forty as of two. A version stays as
    it was."""
    record(memory, *map(str, range(1, 44)))
    ids = [told(database, messages=(number,)) for number in range(1, 44)]
    assert joined(database, *ids[2:42], text="First.") == "event:1"
    assert joined(database, ids[42], ids[0], text="Other.") == "event:2"
    assert joined(database, ids[1], ids[5], text="Second.",
                  event="event:1") == "event:1"
    assert _held(database).episodes == tuple(range(2, 43))
    assert _held(database).text == "Second."
    assert _held(database, 1, 1).episodes == tuple(range(3, 43))
    assert _held(database, 1, 1).text == "First."
    assert _held(database, 2).version == 1
    assert database._connection.execute(
        "SELECT event, version, made_at, made_offset, made_by, made_from "
        "FROM event_versions ORDER BY event, version").fetchall() == [
        (1, 1, "2026-12-07T12:00:00.000Z", 480, "decide_event", None),
        (1, 2, "2026-12-07T12:00:00.000Z", 480, "decide_event", 1),
        (2, 1, "2026-12-07T12:00:00.000Z", 480, "decide_event", None)]


def test_an_episode_that_another_event_holds_joins_none(memory, database):
    """Nothing of the version is then kept."""
    record(memory, "a")
    ids = [told(database) for _ in range(5)]
    joined(database, *ids[:2])
    joined(database, *ids[2:4])
    for given in ({}, {"event": "event:2"}):
        with pytest.raises(driver.Error, match="in one event at most"):
            joined(database, ids[1], ids[4], **given)
    assert _held(database).episodes == (1, 2)
    assert _held(database, 2).version == 1 and _held(database, 3) is None
    assert _episode(database, 5).event is None


def test_one_episode_is_no_event_and_an_event_there_is_not_gains_none(
        memory, database):
    record(memory, "a")
    ids = [told(database) for _ in range(2)]
    with pytest.raises(driver.Error, match="two episodes or more"):
        joined(database, ids[0], ids[0])
    with pytest.raises(AttributeError):
        joined(database, *ids, event="event:7")
    assert _held(database) is None and _held(database, 7) is None


@pytest.mark.parametrize("told_from, told_to, first, last", [
    (None, None, None, None), ("2025", None, "2025-01-01", "2025-12-31"),
    ("2026-02", None, "2026-02-01", "2026-02-28"),
    ("2026-12-01", None, "2026-12-01", "2026-12-01"),
    ("2026-12-01T02:59", None, "2026-11-30", "2026-11-30"),
    ("2026-12-01T03:00", None, "2026-12-01", "2026-12-01"),
    ("2026-12-01", "2026-12-24T02:00", "2026-12-01", "2026-12-23"),
    ("2025-11", "2026", "2025-11-01", "2026-12-31"),
    # With its end alone, from the day of its first episode.
    (None, "2026-12-20", "2026-12-07", "2026-12-20"),
    (None, "2027-01", "2026-12-07", "2027-01-31")])
def test_the_days_of_the_time_an_event_tells_of(memory, database, told_from,
                                                told_to, first, last):
    """By the hour that is kept, whichever episode was written first, and in
    the next version by the first of all of them."""
    _on_days(memory, 9, 7, 8)
    ids = [told(database, messages=(message,),
                start=lambda: DayStart(3, "file")) for message in (3, 2, 1)]
    days = None if first is None else (date.fromisoformat(first),
                                       date.fromisoformat(last))
    event = joined(database, *ids[:2], told_from=told_from, told_to=told_to)
    held = _held(database)
    assert (held.told_from, held.told_to, held.told_days) == (
        told_from, told_to, days)
    joined(database, ids[2], event=event, told_to="2026-12-20")
    assert _held(database).told_days == (date(2026, 12, 9),
                                         date(2026, 12, 20))
    # What joins later in the log moves nothing, nor does a new text alone.
    for later in ([told(database, messages=(3,))], []):
        joined(database, *later, event=event, told_to="2026-12-21")
        assert _held(database).told_days == (date(2026, 12, 9),
                                             date(2026, 12, 21))


def test_an_event_of_which_nothing_could_be_kept_is_not_there(memory,
                                                              database):
    record(memory, "a")
    ids = [told(database, "harbour") for _ in range(2)]
    connection = database._connection
    database._connection = Uncommitted(connection)
    with pytest.raises(Exception, match="disk is full"):
        joined(database, *ids)
    database._connection = connection
    assert _held(database) is None and _episode(database, 1).event is None
    assert joined(database, *ids) == "event:1"
