"""The events as they are stored: what the schema refuses whoever writes,
tried on the connection itself, and with it the other rows that the decisions
of a run leave, which are the episodes of a moment and the requests that
wait."""

import pytest

from palace.outbound.sqlite import driver
from support import added, record, told
from test_episodes import AT, _count, _row, _set

EVENT = {"event": 1, "version": 1, "made_at": AT, "made_offset": 480,
         "made_by": "'decide_event'", "made_from": "NULL",
         "text": "'The boat cost 850 pounds.'"}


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
           told_last_day="'2026-12-07'", text="printf('%.*c', 1000, 'a')")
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
    ("text", "''"), ("text", "NULL"), ("text", "printf('%.*c', 1001, 'a')"),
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
