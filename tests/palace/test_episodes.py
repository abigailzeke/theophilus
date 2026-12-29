"""The episodes as they are stored, with the runs, the people and the hour
that they rest on: what the schema refuses whoever writes, tried on the
connection itself, and what the core's own operations write."""

import json
import random
from dataclasses import replace
from datetime import date, datetime

import pytest

from palace.core.memory import Memory
from palace.core.times import days_told_of
from palace.outbound.sqlite import driver
from palace.ports.db import (
    Aside,
    At,
    DayStart,
    Entity,
    NewStep,
    Place,
    Profile,
    RunFailure,
    SaidToBe,
)
from palace.ports.names import alike
from support import (
    MADE,
    MAKING,
    RUN,
    Uncommitted,
    assert_mentioned_as_when_all_were_numbered,
    person,
    record,
    said,
    told,
)

AT = "'2026-12-07T10:15:00.000Z'"


@pytest.fixture
def connection(memory, database):
    """The adapter's own connection to a memory of three messages, whose
    parties are entities 1 and 2, with a person beside them, a run and the
    hour a day starts."""
    record(memory, "One", "Two")
    record(memory, "Three", sender="agent", name="Leo")
    person(database, "Mara")
    with database.writing() as unit:
        unit.add_run(RUN)
        unit.keep_day_start(DayStart(4, "default"))
    return database._connection


def _row(connection, table, verb="INSERT", **row):
    """Write a row by SQL alone, each value as SQL has it."""
    connection.execute(f"{verb} INTO {table} ({', '.join(row)}) "
                       f"VALUES ({', '.join(map(str, row.values()))})")


def _count(connection, table):
    return connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


# An episode by SQL alone.

EPISODE = {"id": 1, "run": 1, "first_message": 1, "day": "'2026-12-07'",
           "kind": "'said'", "lasting": 0, "said_by": "'user'",
           "text": "'The harbour'"}


def _episode(connection, *, messages=(1,), entities=((1, 1),), mentions=(),
             stands=None, **changed):
    """An episode in one transaction, its own row after those beside it. Its
    names stand at its first message, or at another."""
    row = {**EPISODE, **changed}
    at = row["first_message"] if stands is None else stands
    connection.execute("BEGIN")
    try:
        for message in messages:
            _row(connection, "episode_messages", episode=row["id"],
                 message=message)
        for entity, subject in entities:
            _row(connection, "episode_entities", episode=row["id"],
                 entity=entity, subject=subject, message=at)
        for place, (name, alike, subject, *what) in enumerate(mentions, 1):
            connection.execute(
                "INSERT INTO episode_mentions (episode, place, name, alike, "
                "subject, what, message) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (row["id"], place, name, alike, subject, *(what or [None]),
                 None if at == "NULL" else at))
        _row(connection, "episodes", **row)
        connection.execute("COMMIT")
    finally:
        if connection.in_transaction:
            connection.execute("ROLLBACK")


def test_an_episode_that_keeps_every_rule_is_taken(connection):
    _episode(connection)
    _episode(connection, id=2, messages=(2, 3), first_message=2,
             entities=((1, 0), (3, 1)), mentions=(("The Petrel", "p", 0),),
             kind="'asked'", lasting=1, said_by="'agent'",
             told_from="'2026'", told_to="'2026-12-07T10:15'",
             told_first_day="'2026-01-01'", told_last_day="'2026-12-07'")
    assert _count(connection, "episodes") == 2
    assert connection.execute("SELECT other_phrasings FROM episodes"
                              ).fetchall() == [("[]",)] * 2


@pytest.mark.parametrize("changed, why", [
    ({"messages": ()}, "stands at the first"),
    ({"messages": (), "first_message": "NULL"}, "NOT NULL"),
    ({"messages": (2, 3), "first_message": 3}, "stands at the first"),
    ({"messages": (2,), "first_message": 1}, "stands at the first"),
    ({"messages": (9,), "first_message": 9}, "FOREIGN KEY"),
    ({"entities": ()}, "about something it names"),
    ({"entities": ((1, 0), (2, 0)), "mentions": (("a", "a", 0),)},
     "about something it names"),
    ({"entities": ((9, 1),)}, "FOREIGN KEY"),
    ({"entities": ((1, 1), (1, 0))}, "UNIQUE"),
    ({"entities": ((1, 2),)}, "CHECK"),
    ({"mentions": (("A", "a", 1), ("a", "a", 0))}, "UNIQUE"),
    ({"mentions": (("a", "a", 2),)}, "CHECK"),
    ({"mentions": (("a", "", 1),)}, "CHECK"), ({"run": 2}, "FOREIGN KEY"),
    ({"mentions": (("a", "a", 1),), "entities": (), "messages": (1, 2),
      "stands": 2}, "a mention stands where its episode does"),
    ({"messages": (1, 2), "stands": 2},
     "a name stands where its episode does"),
    ({"run": "NULL"}, "NOT NULL"), ({"id": "NULL"}, "NOT NULL")])
def test_an_episode_rests_on_what_is_there(connection, changed, why):
    """On a message, the first of which is its place, on a run, and on a
    subject among what it names, each of which it names once."""
    with pytest.raises(driver.Error, match=why):
        _episode(connection, **changed)
    for table in ("episodes", "episode_messages", "episode_entities",
                  "episode_mentions"):
        assert _count(connection, table) == 0


@pytest.mark.parametrize("column, value", [
    ("day", "'2026-12-7'"), ("day", "'2026-02-30'"), ("day", "NULL"),
    ("day", "'2026-12-07T10:15'"), ("day", "'now'"), ("kind", "'thought'"),
    ("kind", "NULL"), ("lasting", 2), ("lasting", "NULL"),
    ("said_by", "'system'"), ("text", "''"), ("text", "NULL"),
    ("text", "'One' || char(10) || 'line'"), ("text", "'a' || char(9)"),
    ("text", "'a' || char(8232)"), ("text", "'a' || char(0) || 'b'"),
    ("text", "printf('%.*c', 501, 'a')"),
    ("other_phrasings", "'[\"a\"]'"), ("other_phrasings", "NULL"),
    *((column, value) for column in ("told_from", "told_to") for value in (
        "''", "'26'", "'2026-1'", "'2026-13'", "'2026-12-7'", "'2026-02-30'",
        "'2026-12-07T10'", "'2026-12-07T24:00'", "'2026-12-07 10:15'",
        "'2026-12-07T10:15:00'", "'0000'", "'-026'", "'now'", "2026.5"))])
def test_an_episode_that_breaks_a_rule_is_refused(connection, column, value):
    """Whose days are there, where a time is told of."""
    days = {} if not column.startswith("told") else {
        "told_first_day": "'2026-01-01'", "told_last_day": "'2026-12-07'"}
    with pytest.raises(driver.Error, match="CHECK|NOT NULL"):
        _episode(connection, **{**days, column: value})
    assert _count(connection, "episodes") == 0


@pytest.mark.parametrize("told_of", ["2026", "2026-12", "2026-12-07",
                                     "2026-12-07T00:00", "0001"])
def test_a_time_is_told_of_in_one_of_four_forms(connection, told_of):
    _episode(connection, told_from=f"'{told_of}'",
             told_first_day="'2026-01-01'", told_last_day="'2026-01-01'")
    assert _count(connection, "episodes") == 1


@pytest.mark.parametrize("changed", [
    {"told_from": "'2026'"}, {"told_first_day": "'2026-01-01'"},
    {"told_first_day": "'2026-01-01'", "told_last_day": "'2026-01-02'"},
    {"told_to": "'2026'", "told_first_day": "'2026-01-01'"},
    {"told_from": "'2026'", "told_last_day": "'2026-01-02'"},
    {"told_from": "'2026'", "told_first_day": "'2026-01-02'",
     "told_last_day": "'2026-01-01'"}])
def test_the_days_of_the_time_told_of_are_there_with_it_alone(connection,
                                                              changed):
    with pytest.raises(driver.Error, match="CHECK"):
        _episode(connection, **changed)


def test_an_episode_has_at_most_twelve_names(connection):
    """Those of its entities and of its mentions together."""
    names = [(f"n{place}", f"n{place}", 0) for place in range(11)]
    _episode(connection, mentions=names[:11])
    with pytest.raises(driver.Error, match="at most twelve"):
        _episode(connection, id=2, mentions=names,
                 entities=((1, 1), (2, 0)))


@pytest.mark.parametrize("what, taken", [
    (None, True), ("a", True), ("\U0001f600" * 100, True), ("a  \xb7 b", True),
    ("a" * 101, False), ("", False), ("a\nb", False), ("a\u2028b", False),
    ("a\x85b", False), ("a\x01", False), ("a\tb", False), ("a\x7f", False),
    ("a\x00b", False)])
def test_what_a_thing_is_is_one_line_of_at_most_a_hundred_characters(
        connection, what, taken):
    """Or nothing, where its episode does not say it."""
    given = {"mentions": (("a", "a", 1, what),)}
    if taken:
        _episode(connection, **given)
        assert connection.execute("SELECT what FROM episode_mentions"
                                  ).fetchall() == [(what,)]
    else:
        with pytest.raises(driver.Error, match="CHECK"):
            _episode(connection, **given)
        assert _count(connection, "episode_mentions") == 0


def test_an_episode_is_written_whole_and_never_changed(connection):
    """Its row and those beside it: none is changed, taken out or added."""
    _episode(connection, mentions=(("a", "a", 0),))
    tables = {"episodes": "text", "episode_messages": "message",
              "episode_entities": "subject", "episode_mentions": "name"}
    for table, column in tables.items():
        with pytest.raises(driver.Error, match="episode is never changed"):
            connection.execute(f"UPDATE {table} SET {column} = {column}")
        with pytest.raises(driver.Error, match="episode is never deleted"):
            connection.execute(f"DELETE FROM {table}")
    with pytest.raises(driver.Error, match="UNIQUE"):
        _episode(connection, id=1, messages=(), entities=())
    with pytest.raises(driver.Error, match="never deleted"):
        _row(connection, "episodes", "REPLACE", **EPISODE)
    for table, row in (("messages", {"message": 2}),
                       ("entities", {"entity": 2, "subject": 0}),
                       ("mentions", {"place": 2, "name": "'b'",
                                     "alike": "'b'", "subject": 0})):
        for verb in ("INSERT", "REPLACE", "INSERT OR IGNORE"):
            with pytest.raises(driver.Error, match="written whole"):
                _row(connection, f"episode_{table}", verb, episode=1, **row)
    assert [_count(connection, table) for table in tables] == [1, 1, 1, 1]


@pytest.mark.parametrize("table, row", [
    ("messages", {"message": 1}), ("entities", {"entity": 1, "subject": 1}),
    ("mentions", {"place": 1, "name": "'a'", "alike": "'a'", "subject": 1})])
def test_what_belongs_to_an_episode_that_never_came_is_not_kept(connection,
                                                                table, row):
    with pytest.raises(driver.Error, match="FOREIGN KEY"):
        _row(connection, f"episode_{table}", episode=7, **row)
    assert _count(connection, f"episode_{table}") == 0


# The entities.

def _profile(connection, entity, version=1, **changed):
    row = {"entity": entity, "version": version, "made_at": AT,
           "made_offset": 480, "made_by": "'extract'",
           "made_from": version - 1 or "NULL", "line": "'Someone.'",
           "facts": "''", "state": "''", "essence": "''", **changed}
    _row(connection, "entity_profile_versions", **row)


def _entity(connection, id=4, role="NULL", profile=True, name="'Zoe'",
            other_names="'[]'", **changed):
    """An entity, and the first version of its profile, which has no name."""
    connection.execute("BEGIN")
    try:
        _row(connection, "entities", id=id, role=role, name=name,
             other_names=other_names)
        if profile:
            _profile(connection, id, **changed)
        connection.execute("COMMIT")
    finally:
        if connection.in_transaction:
            connection.execute("ROLLBACK")


def test_an_entity_is_there_with_the_first_version_of_its_profile(
        connection):
    with pytest.raises(driver.Error, match="FOREIGN KEY"):
        _entity(connection, profile=False)
    with pytest.raises(driver.Error, match="FOREIGN KEY"):
        _profile(connection, 4)
    _entity(connection)
    assert _count(connection, "entities") == 4
    for statement in ("UPDATE entities SET role = 'user' WHERE id = 4",
                      "DELETE FROM entities WHERE id = 4",
                      "UPDATE entities SET id = 7, name = 'Al' WHERE id = 4",
                      "REPLACE INTO entities (id, name, other_names) "
                      "VALUES (4, 'Al', '[]')"):
        with pytest.raises(driver.Error, match="an entity is never"):
            connection.execute(statement)
    for role in ("'user'", "'agent'"):
        with pytest.raises(driver.Error, match="UNIQUE"):
            _entity(connection, id=5, role=role)
    with pytest.raises(driver.Error, match="CHECK"):
        _entity(connection, id=5, role="'friend'")


LONGEST = "printf('%.*c', 200, 'a')"
LONGER = "printf('%.*c', 201, 'a')"


@pytest.mark.parametrize("changed", [
    {"name": LONGEST}, {"other_names": f"json_array({LONGEST})"},
    {"line": LONGEST}, {"other_names": "'[\"a\", \"b\"]'"}])
def test_a_name_of_two_hundred_characters_is_taken(connection, changed):
    _entity(connection, **changed)
    assert _count(connection, "entities") == 4


NO_LINES = (LONGER, "''", "NULL", "'a' || char(10) || 'b'",
            "'a' || char(8233)", "'a' || char(133)", "'a' || char(9)",
            "'a' || char(0)")
NO_NAMES = [
    *({"name": value} for value in NO_LINES),
    *({"other_names": value} for value in (
        f"json_array({LONGER})", "'[\"\"]'", "'[5]'", "'[null]'", "'{}'",
        "'none'", "NULL", "json_array('a', 'b' || char(10))",
        "json_array('a' || char(1))"))]


@pytest.mark.parametrize("changed", NO_NAMES)
def test_a_name_that_breaks_a_rule_is_refused_of_whoever_has_one(connection,
                                                                 changed):
    """Who is there is given no such name either, and keeps theirs."""
    [[column, value]] = changed.items()
    before = connection.execute("SELECT * FROM entities").fetchall()
    with pytest.raises(driver.Error, match="CHECK|NOT NULL|a name |JSON"):
        connection.execute(f"UPDATE entities SET {column} = {value} "
                           f"WHERE id = 3")
    assert connection.execute("SELECT * FROM entities").fetchall() == before


@pytest.mark.parametrize("changed", [
    *NO_NAMES, *({"line": value} for value in NO_LINES),
    {"facts": "NULL"}, {"state": "NULL"}, {"essence": "NULL"},
    {"made_by": "''"}, {"made_at": "'2026-12-07'"}, {"made_offset": 1440}])
def test_a_profile_that_breaks_a_rule_is_refused(connection, changed):
    with pytest.raises(driver.Error, match="CHECK|NOT NULL|a name |JSON"):
        _entity(connection, **changed)
    assert _count(connection, "entities") == 3


def test_a_partys_name_may_hold_what_a_sender_s_does(connection):
    """All that record_message takes, which is one line too."""
    renamed = ("UPDATE entities SET name = ?1, other_names = json_array(?1) "
               "WHERE id = ?2")
    connection.execute(renamed, ("\x00\x01\t\x1f\x7f", 1))
    with pytest.raises(driver.Error, match="a name is one line"):
        connection.execute(renamed, ("a\x0b", 1))
    with pytest.raises(driver.Error, match="a name holds no control"):
        connection.execute(renamed, ("\x01", 3))


def _relationship(connection, first=1, second=3, profile=True, **changed):
    connection.execute("BEGIN")
    try:
        _row(connection, "relationships", id=2, first=first, second=second)
        if profile:
            _row(connection, "relationship_profile_versions", **{
                "relationship": 2, "version": 1, "made_at": AT,
                "made_offset": 480, "made_by": "'code'", "line": "'Friends.'",
                "facts": "''", "state": "''", "essence": "''",
                "for_each_other": "''", **changed})
        connection.execute("COMMIT")
    finally:
        if connection.in_transaction:
            connection.execute("ROLLBACK")


def test_a_relationship_is_of_two_entities_and_there_once(connection):
    """With the first version of its profile."""
    for changed in ({"profile": False}, {"second": 9}, {"first": 3},
                    {"first": 3, "second": 1}, {"second": 2}, {"line": "''"},
                    {"line": LONGER}, {"for_each_other": "NULL"}):
        with pytest.raises(driver.Error, match="FOREIGN|CHECK|UNIQUE|NULL"):
            _relationship(connection, **changed)
    _relationship(connection)
    for table, what in (("relationships", "a relationship"),
                        ("relationship_profile_versions", "a version")):
        assert _count(connection, table) == 2
        with pytest.raises(driver.Error, match=f"{what} is never changed"):
            connection.execute(f"UPDATE {table} SET rowid = rowid")
        with pytest.raises(driver.Error, match=f"{what} is never deleted"):
            connection.execute(f"DELETE FROM {table}")


@pytest.mark.parametrize("table, of", [
    ("entity_profile_versions", "entity"),
    ("relationship_profile_versions", "relationship")])
def test_a_version_of_a_profile_is_one_more_than_the_last(connection, table,
                                                          of):
    columns = [name for _, name, *_ in connection.execute(
        f"PRAGMA table_info({table})")]

    def write(version, source, verb="INSERT"):
        changed = {"version": version, "made_from": source}
        connection.execute(
            f"{verb} INTO {table} ({', '.join(columns)}) SELECT "
            f"{', '.join(str(changed.get(each, each)) for each in columns)} "
            f"FROM {table} WHERE {of} = 1 AND version = 1")

    for version in (0, 1, 3, "NULL"):
        for verb in ("INSERT", "REPLACE", "INSERT OR IGNORE"):
            with pytest.raises(driver.Error, match="one more than the last"):
                write(version, 1, verb)
    for source in ("NULL", 2, 3):
        with pytest.raises(driver.Error, match="CHECK"):
            write(2, source)
    write(2, 1)
    write(3, 1)
    for column in columns:
        with pytest.raises(driver.Error, match="a version is never changed"):
            connection.execute(f"UPDATE {table} SET {column} = {column}")
    with pytest.raises(driver.Error, match="a version is never deleted"):
        connection.execute(f"DELETE FROM {table}")
    assert connection.execute(f"SELECT version FROM {table} WHERE {of} = 1"
                              ).fetchall() == [(1,), (2,), (3,)]


# The run.

FAILED = {"state": "'failed'", "ended_at": AT, "ended_offset": 480,
          "failure": "'service_fault'", "failure_message": "'It ended.'"}


def _set(connection, number=1, **changed):
    setting = ", ".join(f"{column} = {value}"
                        for column, value in changed.items())
    connection.execute(f"UPDATE runs SET {setting} WHERE id = {number}")


def _run(connection, id=1):
    rows = connection.execute("SELECT * FROM runs WHERE id = ?", (id,))
    names = [each[0] for each in rows.description]
    return dict(zip(names, rows.fetchone(), strict=True))


def test_a_run_is_added_as_it_starts(connection, database):
    assert _run(connection) == {
        "id": 1, "task": "0" * 32, "state": "working",
        "requested_by": "user", "requested_at": "2026-12-07T12:00:00.000Z",
        "requested_offset": 480, "through": 1, "after": None,
        "started_at": "2026-12-07T12:00:00.000Z", "started_offset": 480,
        "ended_at": None, "ended_offset": None, "provider": "claude_code",
        "model": "a-model", "last_model": None, "usage": None,
        "total": 0, "unanswered": 0, "function": None,
        "at_message": None, "at_part": None, "at_call": None,
        "at_entity": None, "at_other": None, "left_stale": 0,
        "count": 0, "counted_by": "0.5.0", "failure": None,
        "failure_message": None, "failure_until": None,
        "failure_until_offset": None, "day_start_hour": 4,
        "day_start_set_by": "default", "leaves_aside": 0, "not_valid": 0,
        "waited": 0}


def test_one_run_works_at_a_time(connection, database):
    """And one that has failed is never the one again."""
    second = replace(RUN, task="1" * 32, through=3, after=2)
    with pytest.raises(driver.Error, match="UNIQUE"):
        with database.writing() as unit:
            unit.add_run(second)
    _set(connection, **FAILED)
    with database.writing() as unit:
        assert unit.add_run(second) == 2
    with pytest.raises(driver.Error, match="a run that has ended"):
        _set(connection, state="'working'")
    assert [_run(connection, id)["state"] for id in (1, 2)] == [
        "failed", "working"]


def test_a_run_takes_over_the_count_of_the_failed_one_it_finishes(
        connection, database):
    """And the release that counted it. Both change as the run works."""
    _set(connection, count=2, counted_by="'0.5.1'")
    _set(connection, **FAILED)
    failed = _run(connection)
    with database.writing() as unit:
        number = unit.add_run(replace(
            RUN, task="1" * 32, count=failed["count"],
            release=failed["counted_by"]))
    added = _run(connection, number)
    assert (added["count"], added["counted_by"]) == (2, "0.5.1")
    _set(connection, number, count=0, function="'extract'")
    assert _run(connection, number)["count"] == 0
    assert _run(connection) == failed


def test_the_count_of_a_failed_run_is_cleared_and_all_else_stays(connection):
    _set(connection, count=3, function="'extract'",
         usage="'{\"used\": 0.5}'", last_model="'another'")
    _set(connection, **FAILED)
    before = _run(connection)
    for column in before.keys() - {"count", "counted_by"}:
        with pytest.raises(driver.Error, match="a run that has ended"):
            _set(connection, **{column: column})
    for count in (1, 2, 4):
        with pytest.raises(driver.Error, match="only cleared"):
            _set(connection, count=count)
    with pytest.raises(driver.Error, match="only cleared"):
        _set(connection, counted_by="'0.6.0'")
    _set(connection, count=0, counted_by="'0.6.0'")
    assert _run(connection) == {**before, "count": 0, "counted_by": "0.6.0"}


def test_a_completed_run_is_never_changed_and_none_is_deleted(connection):
    _set(connection, state="'completed'", ended_at=AT, ended_offset=480)
    for changed in ({"count": 0}, {"state": "'working'"},
                    {"last_model": "'b'"}):
        with pytest.raises(driver.Error, match="ended|only cleared"):
            _set(connection, **changed)
    for statement in ("DELETE FROM runs",
                      "REPLACE INTO runs SELECT * FROM runs"):
        with pytest.raises(driver.Error, match="a run is never deleted"):
            connection.execute(statement)


@pytest.mark.parametrize("kind", [
    "provider_unavailable", "model_unavailable", "provider_limited",
    "output_refused", "settings_unreadable", "storage_failed",
    "service_fault"])
def test_a_failure_has_one_of_seven_kinds_and_its_sentence(connection, kind):
    """And until when, where that was told."""
    failure = {**FAILED, "failure": f"'{kind}'", "failure_until": AT,
               "failure_until_offset": 480}
    with pytest.raises(driver.Error, match="CHECK"):
        _set(connection, **{**failure, "failure_message": "NULL"})
    _set(connection, **failure)
    held = _run(connection)
    assert (held["failure"], held["failure_message"],
            held["failure_until"]) == (kind, "It ended.", AT.strip("'"))


@pytest.mark.parametrize("changed", [
    {"task": "'0'"}, {"task": f"'{'G' * 32}'"}, {"task": f"'{'A' * 32}'"},
    {"state": "'stopped'"}, {"requested_by": "'agent'"},
    {"requested_at": "'2026-12-07'"}, {"requested_offset": 1440},
    {"through": 9}, {"through": "NULL"}, {"after": 9}, {"after": 2},
    {"started_at": "NULL"}, {"provider": "''"}, {"model": "''"},
    {"last_model": "''"}, {"usage": "'none'"}, {"usage": "'[]'"},
    {"function": "''"}, {"count": -1}, {"count": "NULL"},
    {"counted_by": "''"}, {"day_start_hour": 24}, {"day_start_hour": -1},
    {"day_start_set_by": "'user'"}, {"day_start_set_by": "NULL"},
    {"total": -1}, {"total": "NULL"}, {"unanswered": -1},
    {"unanswered": "NULL"},
    {"leaves_aside": 2}, {"leaves_aside": "NULL"},
    # Of those that came to no answer.
    {"not_valid": 1}, {"unanswered": 2, "not_valid": -1},
    {"not_valid": "NULL"}, {"waited": 2}, {"waited": "NULL"},
    {"at_message": 1},
    {"function": "'extract'", "at_message": 9},
    {"function": "'extract'", "at_part": 1},
    {"function": "'extract'", "at_message": 1, "at_part": 0},
    # One that works has not ended, and one that has says when.
    {"ended_at": AT, "ended_offset": 480}, {"state": "'completed'"},
    {"state": "'completed'", "ended_at": AT},
    # A failure is of a run that failed, whole, and of a kind there is.
    {"failure": "'service_fault'", "failure_message": "'a'"},
    {"state": "'failed'", "ended_at": AT, "ended_offset": 480},
    {**FAILED, "failure": "'tired'"}, {**FAILED, "failure_message": "''"},
    {**FAILED, "state": "'completed'"}, {**FAILED, "failure_until": AT},
    {"failure_until": AT, "failure_until_offset": 480}])
def test_a_run_that_breaks_a_rule_is_refused(connection, changed):
    before = _run(connection)
    with pytest.raises(driver.Error, match="CHECK|NOT NULL|FOREIGN KEY"):
        _set(connection, **changed)
    assert _run(connection) == before


def test_a_step_is_kept_as_it_was_stored(connection):
    good = {"run": 1, "function": "'extract'", "first_message": 1,
            "last_message": 3, "answer": "'{}'"}
    _row(connection, "steps", **good)
    _row(connection, "steps", **{**good, "last_message": 1, "part": 2,
                                 "cut_by": 1880})
    for changed in ({"run": 9}, {"function": "''"}, {"first_message": 9},
                    {"last_message": "NULL"}, {"first_message": 4},
                    {"last_message": 2, "first_message": 3},
                    {"answer": "'none'"}, {"answer": "NULL"},
                    {"part": 1, "cut_by": 1880}, {"cut_by": 1880},
                    {"part": 1, "last_message": 1},
                    {"part": 1, "cut_by": 0, "last_message": 1},
                    {"part": 0, "cut_by": 1880, "last_message": 1}):
        with pytest.raises(driver.Error, match="CHECK|NOT NULL|FOREIGN"):
            _row(connection, "steps", **{**good, **changed})
    with pytest.raises(driver.Error, match="a step is never changed"):
        connection.execute("UPDATE steps SET answer = '{}'")
    with pytest.raises(driver.Error, match="a step is never deleted"):
        connection.execute("DELETE FROM steps")
    assert _count(connection, "steps") == 2


def test_a_message_is_set_aside_once_and_so_is_each_part_of_one(connection):
    """And is tried again, though it may never have been answered about, and
    taken out once it was read. The model is none where the provider's own was
    meant."""
    good = {"message": 1, "part": "NULL", "cut_by": "NULL", "run": 1,
            "tries": 1, "late": 0,
            "provider": "'claude_code'", "model": "'a-model'"}
    for part in ("NULL", 1, 2):
        given = {**good, "part": part, "cut_by": "NULL" if part == "NULL"
                 else 1880}
        _row(connection, "set_aside", **given)
        with pytest.raises(driver.Error, match="UNIQUE"):
            _row(connection, "set_aside", **given)
    for changed in ({"message": 9}, {"part": 0, "cut_by": 1880}, {"run": 9},
                    {"tries": -1}, {"tries": 0}, {"late": 2},
                    {"late": "NULL"}, {"part": 1}, {"cut_by": 1880},
                    {"part": 1, "cut_by": 0},
                    {"provider": "''"}, {"model": "''"}):
        with pytest.raises(driver.Error, match="CHECK|NOT NULL|FOREIGN"):
            _row(connection, "set_aside", **{**good, "message": 2,
                                             **changed})
    connection.execute("UPDATE set_aside SET tries = 0, late = 1 "
                       "WHERE part = 1")
    connection.execute("UPDATE set_aside SET tries = 2, model = 'another' "
                       "WHERE part = 1")
    connection.execute("UPDATE set_aside SET tries = 3, model = NULL "
                       "WHERE part = 1")
    connection.execute("DELETE FROM set_aside WHERE part = 2")
    assert _count(connection, "set_aside") == 2


# The hour a day starts.

def _start(database):
    with database.reading(60, lambda: False) as unit:
        return unit.day_start()


def test_the_hour_is_kept_with_the_first_episode_and_not_before(memory,
                                                                database):
    """And with what gave it then, in the episode's own transaction."""
    record(memory, "harbour")
    memory.search_text("harbour")
    assert _start(database) is None
    held, database._connection = database._connection, Uncommitted(
        database._connection)
    with pytest.raises(Exception, match="disk is full"):
        told(database, start=lambda: DayStart(3, "file"))
    database._connection = held
    assert _start(database) is None
    told(database, start=lambda: DayStart(3, "file"))
    told(database, start=lambda: DayStart(5, "variable"))
    assert _start(database) == DayStart(3, "file")


def test_an_episode_is_refused_without_the_hour(memory, database):
    record(memory, "a")
    with database.writing() as unit:
        unit.add_run(RUN)
    with pytest.raises(driver.Error, match="needs the hour a day starts"):
        _episode(database._connection)


def test_the_hour_is_kept_once_and_for_good(connection):
    for hour, set_by in ((24, "'file'"), (-1, "'file'"), (4, "'user'")):
        with pytest.raises(driver.Error, match="CHECK"):
            _row(connection, "day_start", one=1, hour=hour, set_by=set_by)
    with pytest.raises(driver.Error, match="CHECK"):
        _row(connection, "day_start", one=2, hour=4, set_by="'file'")
    for statement in ("UPDATE day_start SET hour = 5", "DELETE FROM day_start",
                      "REPLACE INTO day_start VALUES (1, 5, 'file')"):
        with pytest.raises(driver.Error, match="the hour kept is never"):
            connection.execute(statement)


def test_whatever_works_out_a_day_keeps_to_the_hour_that_was_kept(database):
    """The day of a message, what bounds a search, and the next episode,
    though the settings give another hour by then."""
    hour = [4]
    memory = Memory(database, lambda: hour[0])
    record(memory, "harbour", time="2026-12-07T03:30:00+08:00")

    def days():
        [row] = memory.search_text("harbour", ["message"])["rows"]
        found = [day for day in ("2026-12-06", "2026-12-07") if
                 memory.search_text("harbour", ["message"], day, day)["rows"]]
        assert found == [row["day"]]
        return row["day"]

    assert days() == "2026-12-06"
    hour[0] = 3
    assert days() == "2026-12-07"
    hour[0] = 4
    told(database, start=lambda: DayStart(4, "variable"))
    hour[0] = 0
    assert days() == "2026-12-06"
    told(database, start=lambda: DayStart(0, "file"),
         told_from="2026-12-07T03:30")
    assert _held(database, "episode:2").day == date(2026, 12, 6)
    assert database._connection.execute(
        "SELECT told_first_day, told_last_day FROM episodes WHERE id = 2"
        ).fetchall() == [("2026-12-06", "2026-12-06")]


# An episode as the core writes it.

def _held(database, id="episode:1"):
    with database.reading(60, lambda: False) as unit:
        return unit.episode(int(id.split(":")[1]))


def test_an_episode_is_read_as_it_was_written(memory, database):
    record(memory, "One", "Two")
    mara = person(database, "Mara", "M.")
    id = told(database, "Mara took \"the ferry\".", messages=(2, 1),
              about=(mara,), names=(1,), mentions=("the Petrel",),
              mentions_only=("Lisbon",), kind="asked", lasting=True,
              said_by="agent", told_from="2026-11", told_to="2026-12-01")
    held = _held(database, id)
    assert (held.number, held.run, held.messages) == (1, 1, (1, 2))
    assert held.entities == {1: False, mara: True}
    assert held.names == {1: "Ines", mara: "Mara"}
    assert [*held.mentions.items()] == [("the Petrel", True),
                                        ("Lisbon", False)]
    assert (held.kind, held.lasting, held.said_by, held.text) == (
        "asked", True, "agent", "Mara took \"the ferry\".")
    assert (held.told_from, held.told_to) == ("2026-11", "2026-12-01")
    assert held.things == held.what == {}
    assert held.time == datetime.fromisoformat("2026-12-07T18:15:00+08:00")
    assert held.day == date(2026, 12, 7)
    assert _held(database, "episode:2") is None


def test_an_episode_may_be_about_a_mention_alone(memory, database):
    record(memory, "The Petrel is late")
    told(database, about=(), names=(1,), mentions=("the Petrel",))
    assert _held(database).mentions == {"the Petrel": True}
    with pytest.raises(driver.Error, match="about something it names"):
        told(database, about=(), names=(1,), mentions_only=("the Petrel",))


def test_one_name_in_two_cases_is_one_mention(memory, database):
    """As it was given first, which the episode is about when it is about
    either."""
    record(memory, "a")
    told(database, mentions=("the  PETREL",),
         mentions_only=("Lisbon", "the Petrel", "The petrel", "lisbon"))
    assert _held(database).mentions == {"the  PETREL": True, "Lisbon": False}
    told(database, about=(), mentions=("lisbon",), mentions_only=("Oslo",))
    assert _held(database, "episode:2").mentions == {"lisbon": True,
                                                     "Oslo": False}


@pytest.mark.parametrize("name, taken", [
    ("n" * 200, True), ("\U0001f600" * 200, True), ("n" * 201, False),
    ("", False), ("a\nb", False), ("a\u2028b", False), ("a\x01", False)])
def test_a_mention_is_one_line_of_at_most_two_hundred_characters(
        memory, database, name, taken):
    record(memory, "a")
    if taken:
        told(database, mentions=(name,))
        assert [*_held(database).mentions] == [name]
    else:
        with pytest.raises(driver.Error, match="CHECK"):
            told(database, mentions=(name,))
        assert _held(database) is None


# What a thing is.

def _what(database, *names):
    """What stands for each of these names, in every episode that has it."""
    held = {}
    with database.reading(60, lambda: False) as unit:
        for number in range(1, unit.newest_episode() + 1):
            episode = unit.episode(number)
            for name in episode.mentions:
                held.setdefault(alike(name), set()).add(
                    episode.what.get(name))
    assert all(len(each) == 1 for each in held.values()), held
    return tuple(held[alike(name)].pop() for name in names)


def _gave(database):
    """What each episode says itself that its things are."""
    with database.reading(60, lambda: False) as unit:
        return [dict(unit.episode(number).things)
                for number in range(1, unit.newest_episode() + 1)]


def test_what_a_thing_is_is_given_once_and_stands_with_its_name_everywhere(
        memory, database):
    """In an episode of before and in one of after, whatever the case of the
    name and its spaces, and none in one of another name."""
    record(memory, "1", "2", "3")
    told(database, mentions=("the Petrel", "Oslo"))
    assert _what(database, "the Petrel") == (None,)
    told(database, messages=(2,), mentions=("THE  petrel",),
         things={"THE  petrel": "a ferry"})
    told(database, messages=(3,), mentions=("The Petrel", "Rex"))
    assert _what(database, "the petrel", "Oslo", "Rex") == ("a ferry", None,
                                                            None)
    # The episode alone that gave the words says that it did.
    assert _gave(database) == [{}, {"THE  petrel": "a ferry"}, {}]


def test_of_all_that_was_said_of_a_thing_the_last_in_the_log_stands(
        memory, database):
    """And what a message said that was read late does not pass what was said
    since, though it is kept."""
    record(memory, *map(str, range(1, 6)))
    for message, what in ((1, "a canoe"), (4, "a kayak"), (3, "a barge"),
                          (4, "a boat"), (2, "a raft")):
        told(database, messages=(message,), mentions=("Gannet",),
             things={"Gannet": what})
    told(database, messages=(5,), mentions=("gannet",))
    # Of two from one message the later stands.
    assert _what(database, "Gannet") == ("a boat",)
    assert [*map(len, _gave(database))] == [1, 1, 1, 1, 1, 0]


@pytest.mark.parametrize("first, again", [
    ("a ferry", "a ferry"), ("a ferry", "A  Ferry"),
    ("a f\xe9rry", "a fe\u0301rry")])
def test_words_that_only_repeat_what_stands_are_not_kept_again(
        memory, database, first, again):
    """So that the first to say them stays the one that does. Said again after
    another word, they are new."""
    record(memory, *map(str, range(1, 5)))
    for message, what in ((1, first), (2, again), (3, "a tug"), (4, again)):
        told(database, messages=(message,), mentions=("the Petrel",),
             things={"the Petrel": what})
        _covered(database, (message, message, None))
    assert _gave(database) == [{"the Petrel": first}, {},
                               {"the Petrel": "a tug"},
                               {"the Petrel": again}]
    assert _what(database, "the Petrel") == (again,)


def test_what_is_said_of_one_name_in_two_spellings_is_kept_with_the_first(
        memory, database):
    record(memory, "a")
    told(database, mentions=("the  PETREL",), mentions_only=("the petrel",),
         things={"the petrel": "a ferry"})
    assert _held(database).mentions == {"the  PETREL": True}
    assert _held(database).things == _held(database).what == {
        "the  PETREL": "a ferry"}


def _covered(database, *steps, run=1):
    """Say that the run has read these messages, or, where that is said, that
    it set them aside: each the first, the last and the part."""
    with database.writing() as unit:
        for first, last, part, *aside in steps:
            unit.add_step(run, NewStep("extract", first, last, part,
                                       part and 9, None if aside else {}))
            if aside:
                unit.put_aside(run, Aside(first, part, part and 9, 1,
                                          "claude_code", None, False))


READ = [((1, 4, None), (5, 5, None)), ((1, 1, None), (2, 3, None),
                                       (4, 4, None))]
UNREAD = [((1, 2, None), (4, 4, None)), ((1, 3, None),), (),
          ((1, 2, None), (3, 3, None, "aside"), (4, 4, None)),
          # Of one that is read in parts another may be to come, and of the
          # one that gave the words too.
          ((1, 2, None), (3, 3, 1), (3, 3, 2), (4, 4, None)),
          ((1, 1, 2), (2, 4, None))]


@pytest.mark.parametrize("steps, kept", [*((each, False) for each in READ),
                                         *((each, True) for each in UNREAD)])
def test_what_is_said_again_is_kept_where_one_between_is_still_to_be_read(
        memory, database, steps, kept):
    """That one may yet say otherwise. It stands then until this message, and
    not past it, though the two said the same before."""
    record(memory, *map(str, range(1, 7)))
    told(database, mentions=("Gannet",), things={"Gannet": "a canoe"})
    _covered(database, *steps)
    told(database, messages=(5,), mentions=("Gannet",),
         things={"Gannet": "a canoe"})
    assert _gave(database)[1] == ({"Gannet": "a canoe"} if kept else {})
    told(database, messages=(3,), mentions=("Gannet",),
         things={"Gannet": "a raft"})
    assert _what(database, "Gannet") == ("a canoe" if kept else "a raft",)


def test_what_a_step_reads_is_read_with_it(memory, database):
    """Though it is not stored yet as its episodes are written: a thing of
    which two of its messages say the same is said once. One that the run has
    passed over, as where it takes up another step first, is still to come."""
    record(memory, *map(str, range(1, 9)))
    told(database, messages=(2,), mentions=("Gannet",),
         things={"Gannet": "a canoe"})
    _covered(database, (1, 2, None))
    with database.writing() as unit:
        unit.begin_step(1, At("extract", 3), 1, "0.5.0", 1)
    told(database, messages=(5,), mentions=("Gannet",),
         things={"Gannet": "a canoe"})
    with database.writing() as unit:
        unit.begin_step(1, At("extract", 7), 1, "0.5.0", 1)
    told(database, messages=(8,), mentions=("Gannet",),
         things={"Gannet": "a canoe"})
    assert [*map(len, _gave(database))] == [1, 0, 1]


@pytest.mark.parametrize("aside, kept", [(3, True), (1, True), (5, False),
                                         (6, False)])
def test_what_completed_runs_took_in_is_read_but_for_what_they_set_aside(
        memory, database, aside, kept):
    """Whichever run asks."""
    record(memory, *map(str, range(1, 7)))
    told(database, mentions=("Gannet",), things={"Gannet": "a canoe"})
    _covered(database, (1, aside - 1 or 1, None), (aside, aside, None,
                                                   "aside"))
    with database.writing() as unit:
        unit.end_run(1, MADE, None, 0)
        unit.add_run(replace(RUN, task="1" * 32, through=6))
    # The first took in one message alone, by its through.
    database._connection.execute("DROP TRIGGER runs_not_changed_once_ended")
    database._connection.execute("UPDATE runs SET through = 5 WHERE id = 1")
    told(database, messages=(5,), mentions=("Gannet",),
         things={"Gannet": "a canoe"})
    assert _gave(database)[1] == ({"Gannet": "a canoe"} if kept else {})


def test_what_a_completed_run_left_of_a_failed_one_is_still_to_be_read(
        memory, database):
    """So that what is said again after it is kept."""
    record(memory, *map(str, range(1, 7)))
    told(database, mentions=("Gannet",), things={"Gannet": "a canoe"})
    _covered(database, (1, 2, None), (3, 3, None, "aside"))
    with database.writing() as unit:
        unit.end_run(1, MADE, RunFailure("output_refused", "It ended."), 0)
        unit.add_run(replace(RUN, task="1" * 32, through=5))
    _covered(database, (4, 5, None), run=2)
    with database.writing() as unit:
        unit.end_run(2, MADE, None, 0)
        unit.add_run(replace(RUN, task="2" * 32, through=6))
    for message in (6, 2):
        told(database, messages=(message,), mentions=("Gannet",),
             things={"Gannet": "a canoe"})
    assert _gave(database) == [{"Gannet": "a canoe"}, {"Gannet": "a canoe"},
                               {}]


def test_the_first_message_is_so_by_its_place_and_not_by_its_time(memory,
                                                                  database):
    """And its time is the episode's."""
    for key, time in (("1", "2026-12-09T12:00:00Z"),
                      ("2", "2026-12-07T12:00:00Z")):
        memory.record_message(**said(key, "a", time=time))
    told(database, messages=(2, 1))
    held = _held(database)
    assert held.time == datetime.fromisoformat("2026-12-09T12:00:00+00:00")
    assert held.day == date(2026, 12, 9)


@pytest.mark.parametrize("time, day", [
    ("2026-12-07T03:59:59.999+14:00", "2026-12-06"),
    ("2026-12-07T04:00:00.000+14:00", "2026-12-07"),
    ("2026-12-07T03:59:59.999-12:00", "2026-12-06"),
    ("2026-12-07T04:00:00.000-12:00", "2026-12-07")])
def test_an_episodes_day_is_that_of_its_own_clock(memory, database, time,
                                                  day):
    """At offsets on either side of the line of dates."""
    memory.record_message(**said("k", "a", time=time))
    told(database)
    held = _held(database)
    assert held.time.isoformat(timespec="milliseconds") == time
    assert held.day.isoformat() == day


@pytest.mark.parametrize("told_from, told_to, first, last", [
    (None, None, None, None), ("2026", None, "2026-01-01", "2026-12-31"),
    ("2026-02", None, "2026-02-01", "2026-02-28"),
    ("2028-02", None, "2028-02-01", "2028-02-29"),
    ("2026-12-01", None, "2026-12-01", "2026-12-01"),
    ("2026-12-01T03:59", None, "2026-11-30", "2026-11-30"),
    ("2026-12-01T04:00", None, "2026-12-01", "2026-12-01"),
    ("2026", "2026-03", "2026-01-01", "2026-03-31"),
    ("2026-12-01T22:00", "2026-12-02T02:00", "2026-12-01", "2026-12-01"),
    ("2026-12-01T22:00", "2026-12-02T05:00", "2026-12-01", "2026-12-02"),
    ("2025-11", "2026", "2025-11-01", "2026-12-31"),
    # With its end alone it runs from the day it was said.
    (None, "2026-12-20", "2026-12-07", "2026-12-20"),
    (None, "2027", "2026-12-07", "2027-12-31"),
    (None, "2026-12-07T02:00", "2026-12-07", "2026-12-07"),
    # An hour of the night that belongs to the day before.
    ("2026-12-07", "2026-12-07T03:00", "2026-12-07", "2026-12-07"),
    ("9999-12-31", None, "9999-12-31", "9999-12-31")])
def test_the_days_of_the_time_an_episode_tells_of(told_from, told_to, first,
                                                  last):
    days = days_told_of(told_from, told_to, date(2026, 12, 7), 4)
    assert days == (None if first is None else (
        date.fromisoformat(first), date.fromisoformat(last)))


# What a run reads.

def _read(database, name, *given):
    with database.reading(60, lambda: False) as unit:
        return getattr(unit, name)(*given)


def test_every_person_is_read_with_what_last_named_them(memory, database):
    """By the order of the log, and not of what was written last."""
    record(memory, "1", "2", "3", "4")
    mara = person(database, "Mara", "M.", line="The user's sister.")
    person(database, "Zoe")
    told(database, messages=(3,), about=(1,), names=(mara,))
    told(database, messages=(1,), about=(mara,))
    told(database, messages=(4, 2), about=(1,))
    told(database, messages=(2,), about=(1,))
    people = _read(database, "people")
    assert [(each.entity.number, each.last) for each in people] == [
        (1, Place(3, 1)), (2, Place(3, 1)), (3, None)]
    assert people[1].entity == Entity(mara, None, "Mara", ("M.",), 1,
                                      Profile("The user's sister."))
    assert [each.entity for each in people] == _read(database, "entities")


def test_every_name_mentioned_is_read_once_as_it_last_was(memory, database):
    """With the last episode that names it by the order of the log. One that
    was written later from an earlier message, as a message that was set
    aside is read, is not that one."""
    record(memory, "1", "2", "3")
    told(database, "First.", messages=(1,), mentions=("THE PETREL", "Oslo"))
    told(database, "Third.", messages=(3,), mentions_only=("the  Petrel",))
    told(database, "Second.", messages=(2,), mentions=("The Petrel",))
    assert sorted((each.name, each.last, each.text) for each in
                  _read(database, "mentioned", 4)) == [
        ("Oslo", Place(1, 1), "First."), ("the  Petrel", Place(3, 2),
                                          "Third.")]
    # Of two from one message the later is the last.
    told(database, "Fourth.", messages=(3,), mentions=("OSLO", "the petrel"))
    assert {each.name: each.last for each in
            _read(database, "mentioned", 4)} == {
        "OSLO": Place(3, 4), "the petrel": Place(3, 4)}


def test_a_name_is_read_with_what_was_said_of_it_before_that_message(
        memory, database):
    """So that a message that is tried again is given nothing of what was said
    since."""
    record(memory, "1", "2", "3", "4")

    def before(message):
        return {each.name: each.what for each in
                _read(database, "mentioned", message)}

    told(database, messages=(3,), mentions=("Gannet",),
         things={"Gannet": "a kayak"})
    told(database, messages=(1,), mentions=("Gannet", "Oslo"),
         things={"Gannet": "a canoe"})
    told(database, messages=(2,), mentions=("gannet",))
    assert before(1) == {}
    assert before(2) == {"Gannet": "a canoe", "Oslo": None}
    assert before(3) == {"gannet": "a canoe", "Oslo": None}
    assert before(4) == {"Gannet": "a kayak", "Oslo": None}
    assert [_read(database, "said_to_be", "GANNET", message)
            for message in range(4)] == [
        None, SaidToBe("a canoe", Place(1, 2)),
        SaidToBe("a canoe", Place(1, 2)), SaidToBe("a kayak", Place(3, 1))]
    assert _read(database, "said_to_be", "Oslo", 4) is None


def test_the_names_mentioned_are_those_of_a_look_at_every_mention(memory,
                                                                  database):
    """In whatever order the messages were read, and whoever wrote a name
    how."""
    chance = random.Random(6)
    record(memory, *map(str, range(1, 31)))
    for number in range(150):
        names = [chance.choice(("{}", "THE {}", "the  {}")).format(name)
                 for name in chance.sample(["Boat", "caf\xe9", "\u6771",
                                            "Oslo", "a", "b"], 3)]
        told(database, f"Episode {number}.",
             messages=(chance.randint(2, 30),), mentions=names,
             things={name: f"Of {number}." for name in names
                     if chance.random() < 0.2})
    with database.reading(60, lambda: False) as unit:
        for before in range(1, 33):
            assert_mentioned_as_when_all_were_numbered(unit, before)
        assert len(unit.mentioned(31)) == 12


def test_the_names_mentioned_before_a_message_are_the_same_whenever_asked(
        memory, database):
    """So that a message that was set aside, and is tried again after others
    were read, is given what it would have been given at first: no name that
    a later message brought, and no later line or spelling of an earlier
    one."""
    record(memory, "1", "2", "3", "4")

    def before(message):
        return sorted((each.name, each.last, each.text) for each in
                      _read(database, "mentioned", message))

    told(database, "First.", messages=(1,), mentions=("Oslo", "The Petrel"))
    first = [("Oslo", Place(1, 1), "First."),
             ("The Petrel", Place(1, 1), "First.")]
    assert before(1) == [] and before(2) == first
    told(database, "Third.", messages=(4, 3), mentions=("the petrel",
                                                        "Bergen"))
    assert before(1) == [] and before(2) == first == before(3)
    assert before(4) == [("Bergen", Place(3, 2), "Third."), first[0],
                         ("the petrel", Place(3, 2), "Third.")]


# The indexes.

def test_an_episode_is_in_both_its_indexes_in_the_transaction_of_its_row(
        memory, database):
    """And each index is whole, that which keeps to the table held to it."""
    record(memory, "a")
    told(database, "A boat to \u6771\u4eac.", mentions=(
        "the Petrel", "Oslo", "\u4eac\u90fd"), things={
            "the Petrel": "a ferry", "\u4eac\u90fd": "a city"})
    told(database, "Nothing more.")
    connection = database._connection
    database._connection = Uncommitted(connection)
    with pytest.raises(Exception, match="disk is full"):
        told(database, "Undone.", mentions=("Undone",))
    database._connection = connection
    for index in ("episodes_text", "episodes_characters"):
        assert connection.execute(f"SELECT id FROM {index}_docsize"
                                  ).fetchall() == [(1,), (2,)]
        connection.execute(f"INSERT INTO {index} ({index}, rank) "
                           f"VALUES ('integrity-check', 1)")
    assert connection.execute("PRAGMA integrity_check").fetchall() == [
        ("ok",)]
    assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
    assert connection.execute(
        "SELECT mentions FROM episodes_text WHERE rowid = 1").fetchone() == (
            "the Petrel \ue000 a ferry \ue000 Oslo \ue000 \u4eac\u90fd \ue000 "
            "a city",)
    # It holds what the episode gave, and nothing of what stands now.
    told(database, mentions=("the Petrel",), things={"the Petrel": "a tug"})
    connection.execute("INSERT INTO episodes_text (episodes_text, rank) "
                       "VALUES ('integrity-check', 1)")


def test_the_check_of_the_first_index_would_see_a_name_it_lacks(memory,
                                                                database):
    record(memory, "a")
    told(database, mentions=("the Petrel",))
    connection = database._connection
    connection.execute("INSERT INTO episodes_text (episodes_text, rowid, "
                       "text, mentions) VALUES ('delete', 1, "
                       "'Something happened.', 'the Petrel')")
    with pytest.raises(driver.Error, match="malformed"):
        connection.execute("INSERT INTO episodes_text (episodes_text, rank) "
                           "VALUES ('integrity-check', 1)")


def test_the_adapter_writes_a_list_of_names_as_json(memory, database):
    person(database, "Mara", "M\xe1ra \"M\"")
    assert database._connection.execute(
        "SELECT other_names FROM entity_profiles").fetchall() == [
        (json.dumps(["M\xe1ra \"M\""], ensure_ascii=False),)]
    assert MAKING.time == MADE
