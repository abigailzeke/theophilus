"""The profiles as they are stored: what a version of one was made from, how
it is marked once that has changed, what it has still to take in, and the
form of its parts; what the schema refuses of these whoever writes, tried on
the connection itself, and what the port's own operations write and give. And
whose profile a thing goes to, what marks one, and what begins to wait for
one as a run decides."""

from dataclasses import replace
from datetime import date

import pytest

from palace.core.lines import id_of
from palace.core.stale import flag_stale
from palace.core.whose import begins_to_wait, whose
from palace.outbound.sqlite import driver
from palace.ports.db import (
    Entity,
    Event,
    Pair,
    Place,
    Profile,
    Refusal,
    RelationshipProfile,
    Source,
    Waiting,
)
from palace.ports.provider import ModelUnavailable, RefusedByModel
from runs import Model, answered, decision, known, new, told_in
from support import MADE, MAKING, RUN, joined, person, record, told
from test_episodes import AT, _count, _row, _set

MARA, JOAN = 3, 4


@pytest.fixture
def people(memory, database):
    """A memory of four messages whose parties are entities 1 and 2, with Mara
    and Joan beside them, who are relationship 2; an episode of each of the
    messages, about Mara, of which the first two are event 1; and a run."""
    record(memory, "1", "2", "3")
    record(memory, "4", sender="agent", name="Leo")
    assert (person(database, "Mara"), person(database, "Joan")) == (MARA,
                                                                    JOAN)
    with database.writing() as unit:
        assert unit.add_relationship(JOAN, MARA, RelationshipProfile(
            "Sisters."), MAKING) == 2
    ids = [told(database, f"Thing {number}.", messages=(number,),
                about=(MARA,), lasting=True) for number in range(1, 5)]
    joined(database, *ids[:2])
    return database


@pytest.fixture
def connection(people):
    return people._connection


def _asked(database, name, *given, **more):
    with database.reading(60, lambda: False) as unit:
        return getattr(unit, name)(*given, **more)


def _write(database, name, *given, **more):
    with database.writing() as unit:
        return getattr(unit, name)(*given, **more)


def _next(database, whose, *sources, source=None, by="update", **parts):
    """The next version of a profile, made from the last or from another, as
    that has it but for its parts, which says it by these sources. Returns its
    number."""
    with database.writing() as unit:
        held = unit.entity(*whose) if len(whose) == 1 else unit.pair_of(
            *whose)
        making = replace(MAKING, by=by, source=source or held.version)
        version = held.version + 1
        (unit.add_profile if len(whose) == 1 else
         unit.add_relationship_profile)(
            held.number, version, replace(held.profile, **parts), making)
        unit.add_sources(whose, version, sources)
        return version


# What a version was made from, and why one is marked, by SQL alone.

SOURCE = {"entity": MARA, "relationship": "NULL", "version": 1, "event": 1,
          "event_version": 1, "episode": "NULL"}
MARK = {**SOURCE, "run": 1, "command": "NULL"}
OF_THE_TWO = {"entity": "NULL", "relationship": 2}
AN_EPISODE = {"event": "NULL", "event_version": "NULL", "episode": 3}


@pytest.mark.parametrize("table, good", [("sources", SOURCE),
                                         ("stale_marks", MARK)])
def test_a_source_and_a_mark_are_of_one_profile_and_of_one_record(
        connection, table, good):
    """Each by its version, but for an episode, which has none. Nothing is
    there twice, and nothing of what is there is changed or taken out."""
    rows = [good, {**good, **OF_THE_TWO}, {**good, **AN_EPISODE},
            {**good, **OF_THE_TWO, **AN_EPISODE}]
    for row in rows:
        _row(connection, table, **row)
    for changed, why in (
            ({"relationship": 2}, "of one profile"),
            ({"entity": "NULL"}, "of one profile"),
            ({"episode": 3}, "an event by its version or an episode"),
            ({"event": "NULL"}, "an event by its version or an episode"),
            ({"event_version": "NULL"}, "an event by its version or an"),
            ({"event": "NULL", "event_version": "NULL"}, "an event by its"),
            ({**AN_EPISODE, "event_version": 1}, "an event by its version"),
            ({"version": 2}, "FOREIGN KEY"), ({"version": "NULL"},
                                              "NOT NULL"),
            ({"entity": 9}, "FOREIGN KEY"),
            ({**OF_THE_TWO, "relationship": 9}, "FOREIGN KEY"),
            ({"event": 2}, "FOREIGN KEY"),
            ({"entity": JOAN, "event_version": 2}, "FOREIGN KEY"),
            ({**AN_EPISODE, "episode": 9}, "FOREIGN KEY")):
        with pytest.raises(driver.Error, match=why):
            _row(connection, table, **{**good, **changed})
    for row in rows:
        with pytest.raises(driver.Error, match="is there once"):
            _row(connection, table, **row)
    for statement, why in ((f"UPDATE {table} SET version = 1", "changed"),
                           (f"DELETE FROM {table}", "deleted")):
        with pytest.raises(driver.Error, match=f"is never {why}"):
            connection.execute(statement)
    assert _count(connection, table) == 4


def test_an_event_is_a_source_once_and_marks_by_each_of_its_versions(
        people, connection):
    joined(people, "episode:3", event="event:1")
    _row(connection, "sources", **SOURCE)
    with pytest.raises(driver.Error, match="a source is there once"):
        _row(connection, "sources", **{**SOURCE, "event_version": 2})
    for version in (1, 2):
        _row(connection, "stale_marks", **{**MARK, "event_version": version})
    assert _count(connection, "stale_marks") == 2


def test_a_mark_is_raised_by_a_run_or_by_a_command(connection):
    for changed in ({"command": "'restore'"}, {"run": "NULL"}, {"run": 9},
                    {"run": "NULL", "command": "''"}):
        with pytest.raises(driver.Error, match="CHECK|FOREIGN KEY"):
            _row(connection, "stale_marks", **{**MARK, **changed})
    _row(connection, "stale_marks", **{**MARK, "run": "NULL",
                                       "command": "'restore'"})
    # Whoever raises it again, it is the same mark.
    with pytest.raises(driver.Error, match="a mark is there once"):
        _row(connection, "stale_marks", **MARK)


# The form of a part.

@pytest.mark.parametrize("part, taken", [
    ("", True), ("One line.", True), ("One.\n\nTwo.\n\nThree.", True),
    ("\U0001f600 \xe9 \xa0 \u200b \xad", True), (" a ", True),
    ("One.\nTwo.", False), ("One.\n\n\nTwo.", False),
    ("One.\n\n\n\nTwo.", False), ("\nOne.", False), ("\n\nOne.", False),
    ("One.\n", False), ("One.\n\n", False), ("\n\n", False), ("\n", False),
    *((f"One.{each}Two.", False) for each in (
        "\r\n", "\r", "\t", "\x00", "\x01", "\x08", "\x0b", "\x0c", "\x1b",
        "\x1f", "\x7f", "\x80", "\x85", "\x9f", "\u2028", "\u2029",
        "\x00\n"))])
@pytest.mark.parametrize("table, of, columns", [
    ("entity_profile_versions", "entity", ("facts", "state", "essence")),
    ("relationship_profile_versions", "relationship",
     ("facts", "state", "essence", "for_each_other"))])
def test_a_part_is_paragraphs_of_one_line_with_an_empty_line_between(
        connection, table, of, columns, part, taken):
    """In every part of either kind, whoever writes it."""
    names = [name for _, name, *_ in connection.execute(
        f"PRAGMA table_info({table})")]
    for version, column in enumerate(columns, 2):
        changed = {"version": str(version), "made_from": "1", column: "?"}
        statement = (f"INSERT INTO {table} SELECT "
                     f"{', '.join(changed.get(each, each) for each in names)} "
                     f"FROM {table} WHERE {of} = 2 AND version = 1")
        if taken:
            connection.execute(statement, (part,))
        else:
            with pytest.raises(driver.Error, match="a part is paragraphs"):
                connection.execute(statement.replace(
                    f" {version}, ", " 2, "), (part,))
    assert connection.execute(f"SELECT count(*) FROM {table} WHERE {of} = 2"
                              ).fetchone() == (1 + taken * len(columns),)


# The pair that an episode changes, and what waits.

def test_the_pair_of_an_episode_is_said_once_and_for_good(people,
                                                          connection):
    good = {"episode": 3, "first": 1, "second": 3}
    _row(connection, "pairs_named", **good)
    for changed, why in (({}, "UNIQUE"), ({"second": 4}, "UNIQUE"),
                         ({"episode": 9}, "FOREIGN KEY"),
                         ({"episode": "NULL"}, "NOT NULL"),
                         ({"episode": 4, "second": 9}, "FOREIGN KEY"),
                         ({"episode": 4, "second": 1}, "CHECK"),
                         ({"episode": 4, "first": 4}, "CHECK")):
        with pytest.raises(driver.Error, match=why):
            _row(connection, "pairs_named", **{**good, **changed})
    for statement, why in (("UPDATE pairs_named SET first = 2", "changed"),
                           ("DELETE FROM pairs_named", "deleted")):
        with pytest.raises(driver.Error,
                           match=f"the pair of an episode is never {why}"):
            connection.execute(statement)
    # Of several episodes it is the pair that was named before any other's.
    _write(people, "name_pair", 1, 4, 2)
    assert _asked(people, "pair_named", [1]) == (2, 4)
    assert _asked(people, "pair_named", [4, 1, 3]) == (1, 3)
    assert _asked(people, "pair_named", [4]) is _asked(
        people, "pair_named", []) is None


def test_what_waits_is_an_event_or_an_episode_and_is_refused_whole(
        connection):
    refused = {"run": 1, "tries": 1, "provider": "'claude_code'",
               "model": "'small'"}
    for changed, why in (
            ({}, "CHECK"), ({"event": 1, "episode": 1}, "CHECK"),
            ({"event": 2}, "FOREIGN KEY"), ({"episode": 9}, "FOREIGN KEY"),
            *(({"event": 1, **refused, name: value}, "CHECK|FOREIGN KEY")
              for name, value in (("run", "NULL"), ("run", 9),
                                  ("tries", "NULL"), ("tries", 0),
                                  ("provider", "NULL"), ("provider", "''"),
                                  ("model", "''"), ("late", 2))),
            ({"event": 1, "model": "'small'"}, "CHECK"),
            ({"event": 1, "late": 1}, "CHECK")):
        with pytest.raises(driver.Error, match=why):
            _row(connection, "to_take_in", **{"event": "NULL", **changed})
    _row(connection, "to_take_in", event=1)
    _row(connection, "to_take_in", episode=3, **{**refused, "model": "NULL"})
    for again in ({"event": 1}, {"episode": 3}):
        with pytest.raises(driver.Error, match="UNIQUE"):
            _row(connection, "to_take_in", **again)


def test_a_profile_that_could_not_be_made_again_is_one_persons_or_twos(
        connection):
    good = {"entity": 1, "other": "NULL", "run": 1, "tries": 1,
            "provider": "'claude_code'", "model": "NULL"}
    for changed, why in (({"entity": "NULL"}, "NOT NULL"),
                         ({"entity": 9}, "FOREIGN KEY"),
                         ({"other": 9}, "FOREIGN KEY"),
                         ({"other": 1}, "CHECK"),
                         ({"entity": 2, "other": 1}, "CHECK"),
                         ({"tries": 0}, "CHECK"), ({"run": 9}, "FOREIGN"),
                         ({"provider": "''"}, "CHECK"),
                         ({"late": 2}, "CHECK")):
        with pytest.raises(driver.Error, match=why):
            _row(connection, "refused_profiles", **{**good, **changed})
    for other in ("NULL", 2, 3):
        _row(connection, "refused_profiles", **{**good, "other": other})
        with pytest.raises(driver.Error, match="UNIQUE"):
            _row(connection, "refused_profiles", **{**good, "other": other})


# The step of a profile.

def test_a_step_and_the_place_of_a_run_name_a_profile_by_its_people(
        connection):
    """And no message beside them. A pair is named so that has no relationship
    yet."""
    good = {"run": 1, "function": "'update'", "answer": "'{}'"}
    for people in ({"entity": 1}, {"entity": 1, "other": 4}):
        _row(connection, "steps", **good, **people)
        _set(connection, function="'update'",
             **{f"at_{name}": value for name, value in people.items()})
    for changed in ({"other": 2}, {"entity": 2, "other": 2},
                    {"entity": 2, "other": 1}, {"entity": 9},
                    {"entity": 1, "other": 9},
                    {"entity": 1, "first_message": 1, "last_message": 1}):
        with pytest.raises(driver.Error, match="CHECK|FOREIGN KEY"):
            _row(connection, "steps", **good, **changed)
    for changed in ({"at_entity": "NULL"}, {"at_other": 1}, {"at_other": 9},
                    {"at_entity": 4}, {"at_message": 1},
                    {"function": "NULL"}, {"left_stale": -1},
                    {"left_stale": "NULL"}):
        with pytest.raises(driver.Error, match="CHECK|FOREIGN KEY|NOT NULL"):
            _set(connection, **changed)
    _set(connection, function="'update'", at_entity=1, at_other="NULL",
         state="'completed'", ended_at=AT, ended_offset=480, left_stale=2)
    for column in ("at_entity", "at_other", "left_stale"):
        with pytest.raises(driver.Error, match="a run that has ended"):
            _set(connection, **{column: 1})


# What the port's operations write, and what they give.

def test_a_profile_is_given_as_it_is_and_as_each_version_has_it(people):
    """Of a person and of two, whichever of these is named first."""
    parts = {"facts": "One.\n\nTwo.", "state": "Now.", "essence": "Ever."}
    assert _next(people, (MARA,), facts="One.") == 2
    assert _next(people, (MARA,), **parts, name="Mara Ro") == 3
    assert _next(people, (MARA, JOAN), **parts, for_each_other="Bread.") == 2
    mara = Profile("Mara", (), "Someone.")
    assert _asked(people, "entity", MARA) == Entity(
        MARA, None, 3, replace(mara, name="Mara Ro", **parts))
    assert _asked(people, "entity", MARA, 2) == Entity(
        MARA, None, 2, replace(mara, facts="One."))
    assert _asked(people, "entity", 1).role == "user"
    sisters = RelationshipProfile("Sisters.")
    whole = Pair(2, MARA, JOAN, 2, replace(sisters, **parts,
                                           for_each_other="Bread."))
    assert _asked(people, "pair", 2) == _asked(
        people, "pair_of", MARA, JOAN) == _asked(
            people, "pair_of", JOAN, MARA) == whole
    assert _asked(people, "pair", 2, 1) == Pair(2, MARA, JOAN, 1, sisters)
    for name, *given in (("entity", 9), ("entity", MARA, 4), ("pair", 3),
                         ("pair", 2, 3), ("pair_of", 1, MARA)):
        assert _asked(people, name, *given) is None


def test_a_relationship_may_begin_with_all_that_is_known_of_it(people):
    given = RelationshipProfile("Friends.", "Facts.", "State.", "Essence.",
                                "What each does.")
    assert _write(people, "add_relationship", JOAN, 1, given, MAKING) == 3
    assert _asked(people, "pair", 3) == Pair(3, 1, JOAN, 1, given)


def test_a_profile_rests_on_the_sources_of_every_version_on_its_line(
        people):
    """The last first, and not on those of one that another took the place
    of."""
    event, third, fourth = (Source(event=1, version=1), Source(episode=3),
                            Source(episode=4))
    assert _asked(people, "rests_on", (MARA,)) == []
    _next(people, (MARA,), event, third)
    _next(people, (MARA,), fourth)
    assert _asked(people, "rests_on", (MARA,)) == [
        (3, fourth), (2, event), (2, third)]
    _next(people, (MARA,), source=2, by="restore")
    _next(people, (MARA,), third)
    assert _asked(people, "rests_on", (MARA,)) == [
        (5, third), (2, event), (2, third)]
    _next(people, (MARA, JOAN), fourth)
    assert _asked(people, "rests_on", (MARA, JOAN)) == [(2, fourth)]
    assert _asked(people, "rests_on", (JOAN,)) == []


def test_when_a_profile_was_made_is_that_of_the_last_version_by_these(
        people):
    """On its line alone, so that neither a new name nor what another version
    took the place of counts, and at the offset it was made at."""
    def next_at(hour, whose=(MARA,), **given):
        with people.writing() as unit:
            held = unit.entity(*whose) if len(whose) == 1 else unit.pair_of(
                *whose)
            (unit.add_profile if len(whose) == 1 else
             unit.add_relationship_profile)(
                held.number, held.version + 1, held.profile, replace(
                    MAKING, **{"time": MADE.replace(hour=hour), "by": "update",
                               "source": held.version, **given}))

    def made(*by, whose=(MARA,)):
        return _asked(people, "last_made", whose, by)

    assert made("update") is None and made("extract") == MADE
    next_at(1), next_at(2), next_at(3, by="record_message")
    assert made("update") == MADE.replace(hour=2)
    assert made("update").utcoffset() == MADE.utcoffset()
    assert made("update", "record_message") == MADE.replace(hour=3)
    next_at(4, source=2, by="restore")
    assert made("update") == MADE.replace(hour=1)
    assert made("update", whose=(MARA, JOAN)) is None
    next_at(5, (MARA, JOAN))
    assert made("update", whose=(MARA, JOAN)) == MADE.replace(hour=5)


def test_what_a_profile_rests_on_is_found_by_the_day_that_it_tells_of_last(
        people):
    """Each once, however many versions rest on it, and by what it tells by
    now, an episode by the event that holds it. What tells of no time is never
    among them."""
    ids = [told(people, messages=(4,), about=(MARA,), **given) for given in (
        {"told_from": "2026-12-09"}, {"told_from": "2026-12-08",
                                      "told_to": "2026-12-11"},
        {"told_to": "2026-12-10"})]
    joined(people, "episode:3", "episode:4", told_from="2026-12-10")
    _next(people, (MARA,), Source(episode=5), Source(episode=6),
          Source(event=1, version=1))
    _next(people, (MARA,), Source(episode=5), Source(event=2, version=1))
    _next(people, (MARA, JOAN), Source(episode=7), Source(episode=3))

    def until(first, last, whose=(MARA,)):
        return [id_of(each) for each in _asked(
            people, "told_until", whose, *(
                date(2026, 12, day) for day in (first, last)))]

    assert ids == ["episode:5", "episode:6", "episode:7"]
    assert until(9, 11) == ["event:2", "episode:5", "episode:6"]
    assert until(9, 9) == ["episode:5"] and until(10, 10) == ["event:2"]
    assert until(11, 20) == ["episode:6"]
    assert until(1, 8) == until(12, 30) == until(10, 9) == []
    assert until(1, 30, (MARA, JOAN)) == ["event:2", "episode:7"]
    # Another version of an event may tell of another day.
    joined(people, "episode:5", event="event:2", told_from="2026-12-20")
    assert until(9, 11) == ["episode:6"] and until(20, 20) == ["event:2"]
    # What another took the place of is no longer on the line.
    _next(people, (MARA,), source=1, by="restore")
    assert until(1, 30) == []


def test_what_rests_on_an_event_is_found_by_it_and_by_its_episodes(people):
    """People first and then pairs. A version that is no longer on a line is
    found by nothing."""
    joined(people, "episode:3", event="event:1")
    for whose, source in (((MARA, JOAN), Source(episode=2)),
                          ((JOAN,), Source(event=1, version=1)),
                          ((MARA,), Source(event=1, version=2)),
                          ((1, 2), Source(episode=4)), ((1,), Source(
                              episode=3)), ((2,), Source(episode=1))):
        _next(people, whose, source)
    for each in ((1,), (JOAN,)):
        _next(people, each)
    assert _asked(people, "resting_on", 1, 2) == [
        (1,), (2,), (MARA,), (JOAN,), (MARA, JOAN)]
    # The first version of the event has the third episode not yet.
    assert _asked(people, "resting_on", 1, 1) == [
        (2,), (MARA,), (JOAN,), (MARA, JOAN)]
    for each in ((1,), (JOAN,), (MARA, JOAN)):
        _next(people, each, source=1)
    assert _asked(people, "resting_on", 1, 2) == [(2,), (MARA,)]
    assert _asked(people, "resting_on", 2, 1) == []


def test_a_mark_is_of_the_current_version_and_the_next_has_none(people):
    """One cause marks it once, whoever raises it again, and another once
    more. A version that keeps the marks has every one."""
    event, third = Source(event=1, version=1), Source(episode=3)
    for whose, cause, by in (((MARA, JOAN), event, 1), ((JOAN,), third, 1),
                             ((JOAN,), event, "restore"), ((JOAN,), third,
                                                           "restore")):
        _write(people, "mark", whose, cause, by)

    def marks():
        return people._connection.execute(
            "SELECT entity, relationship, version, event, event_version, "
            "episode, run, command FROM stale_marks ORDER BY id").fetchall()

    held = [(None, 2, 1, 1, 1, None, 1, None),
            (JOAN, None, 1, None, None, 3, 1, None),
            (JOAN, None, 1, 1, 1, None, None, "restore")]
    assert marks() == held
    assert _asked(people, "marked") == [(JOAN,), (MARA, JOAN)]
    assert _asked(people, "marks", (JOAN,)) == [third, event]
    assert _asked(people, "marks", (MARA, JOAN)) == [event]
    assert _asked(people, "marks", (MARA,)) == []
    _next(people, (MARA, JOAN)), _next(people, (JOAN,))
    assert _asked(people, "marked") == _asked(people, "marks", (JOAN,)) == []
    assert _asked(people, "is_marked", (JOAN,), 1)
    assert not _asked(people, "is_marked", (JOAN,), 2)
    assert _asked(people, "is_marked", (MARA, JOAN), 1)
    assert not _asked(people, "is_marked", (MARA,), 1)
    _write(people, "keep_marks", (JOAN,), 2)
    assert marks() == [*held, (JOAN, None, 2, None, None, 3, 1, None),
                       (JOAN, None, 2, 1, 1, None, None, "restore")]
    assert _asked(people, "marked") == [(JOAN,)]


def test_the_marked_come_by_the_last_episode_that_each_rests_on(people):
    """By its place in the log and not by its number, whichever version of
    the profile rests on it, and of an event by the last that it has by now.
    What rests on nothing comes last."""
    late = told(people, messages=(1,), about=(MARA,))
    for whose, sources in (((1,), [3]), ((2,), [4, 1]), ((MARA,), [2]),
                           ((MARA, JOAN), [5]), ((1, 2), [])):
        _next(people, whose, *(Source(episode=each) for each in sources))
        _next(people, whose)
        _write(people, "mark", whose, Source(episode=1), 1)
    _write(people, "mark", (JOAN,), Source(episode=1), 1)
    assert late == "episode:5"
    assert _asked(people, "marked") == [
        (2,), (1,), (MARA,), (MARA, JOAN), (JOAN,), (1, 2)]
    _next(people, (JOAN,), Source(event=1, version=1))
    _write(people, "mark", (JOAN,), Source(episode=1), 1)
    joined(people, told(people, messages=(4,), about=(MARA,)),
           event="event:1")
    assert _asked(people, "marked")[:2] == [(JOAN,), (2,)]


def test_what_waits_stands_in_the_log_and_goes_once_it_is_answered(people):
    """An event at the last of its episodes. What is refused says by what, and
    how often it was, until it waits anew."""
    joined(people, "episode:4", event="event:1")
    _write(people, "begin_to_wait", events=[1], episodes=[3])
    waits = [Waiting(Place(3, 3), None, None), Waiting(Place(4, 4), 1, None)]
    assert _asked(people, "waiting") == waits
    _write(people, "refuse_waiting", 1, episodes=[3, 2], events=[1, 7])
    _write(people, "choose", 1, "claude_code", None)
    _write(people, "refuse_waiting", 1, events=[1])
    small = Refusal(1, 1, "claude_code", RUN.model)
    assert _asked(people, "waiting") == [
        waits[0]._replace(refusal=small),
        waits[1]._replace(refusal=Refusal(1, 2, "claude_code", None))]
    # That it was late says nothing of it, so that an answer counts anew.
    for late, tries in ((True, 2), (True, 3), (False, 1), (False, 2)):
        _write(people, "refuse_waiting", 1, episodes=[3], late=late)
        assert _asked(people, "waiting")[0].refusal == Refusal(
            1, tries, "claude_code", None, late)
    _write(people, "refuse_waiting", 1, events=[1], late=True)
    _write(people, "begin_to_wait", events=[1], episodes=[3])
    assert _asked(people, "waiting") == waits
    _write(people, "wait_no_more", episodes=[3, 4])
    assert _asked(people, "waiting") == waits[1:]
    _write(people, "wait_no_more", events=[1])
    assert _asked(people, "waiting") == []


def test_a_profile_that_was_refused_waits_until_it_is_answered(people):
    """That of one person apart from that of the same with another, and each
    once for a run, whatever of it that was refused."""
    for whose in ((MARA, JOAN), (MARA,), (MARA,), (1, MARA), (2,)):
        _write(people, "refuse_profile", 1, whose)
    once = Refusal(1, 1, "claude_code", RUN.model)
    assert [*_asked(people, "refused_profiles").items()] == [
        (whose, once) for whose in ((2,), (MARA,), (1, MARA), (MARA, JOAN))]
    # It was late in a run where anything of it was, and is counted anew once
    # there is an answer about all of it.
    for number, given, tries, late in (
            (2, [False], 2, False), (3, [True, False], 3, True),
            (4, [False, True], 1, True), (5, [False], 1, False)):
        _write(people, "end_run", number - 1, MADE, None, 0)
        assert _write(people, "add_run", replace(RUN, task=f"{number:032}")
                      ) == number
        for each in given:
            _write(people, "refuse_profile", number, (MARA,), each)
        assert _asked(people, "refused_profiles")[(MARA,)] == Refusal(
            number, tries, "claude_code", RUN.model, late)
    _write(people, "answer_profile", (MARA,))
    _write(people, "answer_profile", (JOAN,))
    assert [*_asked(people, "refused_profiles")] == [
        (2,), (1, MARA), (MARA, JOAN)]


def test_how_many_profiles_were_marked_is_kept_as_a_run_ends(people):
    """In their current version alone, and it is 0 until then."""
    for whose in ((MARA,), (JOAN,), (MARA, JOAN)):
        _write(people, "mark", whose, Source(episode=3), 1)
    _next(people, (JOAN,))
    assert _asked(people, "last_run").left_stale == 0
    _write(people, "end_run", 1, MADE, None, 0)
    assert _asked(people, "last_run").left_stale == 2
    _next(people, (MARA,))
    assert _asked(people, "last_run").left_stale == 2


# Whose profile a thing goes to.

@pytest.mark.parametrize("asked, goes_to", [
    ({"about": (MARA,)}, (MARA,)), ({"about": (MARA,), "names": (JOAN, 1)},
                                    (MARA,)),
    # About a person and a thing, about things alone, and about two or more.
    ({"about": (MARA,), "mentions": ("Rex",)}, (MARA,)),
    ({"about": (), "names": (MARA,), "mentions": ("Rex",)}, None),
    ({"about": (JOAN, 1)}, (1, JOAN)), ({"about": (JOAN, MARA)},
                                        (MARA, JOAN)),
    ({"about": (JOAN, MARA, 2)}, (2, MARA)),
    # What is only the day's, and what is asked.
    ({"about": (MARA,), "lasting": False}, None),
    ({"about": (MARA,), "kind": "asked"}, None),
    ({"about": (MARA, 1), "kind": "asked"}, None),
    ({"about": (MARA,), "kind": "happened"}, (MARA,)),
    # The pair that was named, though it is about somebody else.
    ({"about": (MARA,), "pair": (JOAN, 1)}, (1, JOAN)),
    ({"about": (MARA, JOAN, 1), "pair": (JOAN, MARA)}, (MARA, JOAN)),
    ({"about": (MARA,), "pair": (JOAN, 1), "lasting": False}, None),
    ({"about": (MARA,), "pair": (JOAN, 1), "kind": "asked"}, None),
    ({"about": (), "mentions": ("Rex",), "pair": (JOAN, 1)}, None)])
def test_a_thing_goes_to_one_profile_or_to_none(people, asked, goes_to):
    """Of an episode, and of an event of it and of one that says nothing of
    anybody."""
    given = {"messages": (3,), "lasting": True, **asked}
    pair = given.pop("pair", None)
    id = told(people, **given)
    with people.writing() as unit:
        if pair:
            unit.name_pair(5, *pair)
        assert whose(unit, unit.episode(5)) == goes_to
    joined(people, id, told(people, messages=(4,), about=(),
                            mentions=("Oslo",)))
    with people.reading(60, lambda: False) as unit:
        assert whose(unit, unit.event(2)) == goes_to


def test_an_event_stays_with_whom_it_was_first_told_of(people):
    """Whomever its other episodes are about, until a decision names two for
    one of them that lasts; and of the pairs of several it is that of the one
    that was named first. Where one asks for something for good it goes to
    none."""
    def goes_to(event=1):
        with people.reading(60, lambda: False) as unit:
            return whose(unit, unit.event(event))

    assert goes_to() == (MARA,)
    for about in ((JOAN, MARA), (1,)):
        joined(people, told(people, messages=(4,), about=about, lasting=True),
               event="event:1")
        assert goes_to() == (MARA,)
    # What is told of a day alone is for no pair either, though it was named
    # before any other.
    joined(people, told(people, messages=(4,), about=(MARA, JOAN)),
           event="event:1")
    _write(people, "name_pair", 7, MARA, JOAN)
    assert goes_to() == (MARA,)
    _write(people, "name_pair", 6, JOAN, 2)
    _write(people, "name_pair", 1, 1, 2)
    assert goes_to() == (2, JOAN)
    joined(people, told(people, messages=(4,), about=(1,), kind="asked",
                        lasting=True), event="event:1")
    assert goes_to() is None


# What marks one.

def _joined_and_flagged(database, *ids, by=1, **given):
    """The next version of the first event, or that of another, as a run
    writes it. Returns which version it is."""
    event = joined(database, *ids, **{"event": "event:1", **given})
    with database.writing() as unit:
        held = unit.event(int(event.split(":")[1]))
        flag_stale(unit, held.number, held.version, by)
        begins_to_wait(unit, held)
        return held.version


def _marks(database):
    """Each mark there is: whose version of which number, by which version of
    an event, and who raised it."""
    return database._connection.execute(
        "SELECT ifnull(entity, 0), ifnull(relationship, 0), version, event, "
        "event_version, ifnull(run, command) FROM stale_marks ORDER BY id"
        ).fetchall()


def test_each_version_of_an_event_marks_what_rests_on_it(people):
    """Through three of them: the version that is then the current one, once
    for each, though it took in the first; and no more of one whose line does
    not have it."""
    _next(people, (MARA,), Source(event=1, version=1))
    _next(people, (JOAN,), Source(event=1, version=1))
    _next(people, (1, 2), Source(episode=4))
    assert _asked(people, "marked") == []
    assert _joined_and_flagged(people, "episode:3") == 2
    held = [(MARA, 0, 2, 1, 2, 1), (JOAN, 0, 2, 1, 2, 1)]
    assert _marks(people) == held
    # Another event marks none of the two, and the fourth episode the pair.
    joined(people, told(people, about=(MARA,), messages=(3,)), "episode:4",
           text="Of another.")
    with people.writing() as unit:
        flag_stale(unit, 2, 1, 1)
    held.append((0, 1, 2, 2, 1, 1))
    assert _marks(people) == held
    # Mara's is made again and marked again. That of Joan is still marked by
    # the one before, and is by the next too.
    _next(people, (MARA,), Source(event=1, version=2))
    assert _asked(people, "marked") == [(1, 2), (JOAN,)]
    third = told(people, about=(MARA,), messages=(3,))
    assert _joined_and_flagged(people, third, by="restore") == 3
    held += [(MARA, 0, 3, 1, 3, "restore"), (JOAN, 0, 2, 1, 3, "restore")]
    assert _marks(people) == held
    # What rests on it no more is a version that another took the place of.
    _next(people, (JOAN,), source=1, by="restore")
    _next(people, (MARA,))
    assert _joined_and_flagged(people, told(people, messages=(3,))) == 4
    assert _marks(people) == [*held, (MARA, 0, 4, 1, 4, 1)]


def test_an_episode_that_a_profile_rests_on_and_an_event_joins_marks_it(
        people):
    """As the first version of an event, and as a later one of another."""
    _next(people, (MARA,), Source(episode=3))
    _next(people, (MARA, JOAN), Source(episode=4))
    assert _joined_and_flagged(people, "episode:3") == 2
    assert _marks(people) == [(MARA, 0, 2, 1, 2, 1)]
    other = told(people, messages=(3,), about=(MARA, JOAN))
    assert _joined_and_flagged(people, "episode:4", other, event=None) == 1
    assert _marks(people)[1:] == [(0, 2, 2, 2, 1, 1)]


# What begins to wait.

def _waits(database):
    """What waits, each by its ID, with whose profile it is to go to now."""
    with database.reading(60, lambda: False) as unit:
        return {f"event:{each.event}" if each.event else
                f"episode:{each.place.episode}": whose(
                    unit, unit.event(each.event) if each.event else
                    unit.episode(each.place.episode))
                for each in unit.waiting()}


def test_an_event_waits_in_the_place_of_its_episodes(people):
    """As it is now: one for which two are named for the profile of the two,
    and one about things alone for that of the first person it is about. One
    that comes to hold a lasting request does so no more."""
    with people.writing() as unit:
        for number in range(1, 5):
            begins_to_wait(unit, unit.episode(number))
    # What an event holds already does not begin to.
    assert _waits(people) == {"episode:3": (MARA,), "episode:4": (MARA,)}
    _joined_and_flagged(people, "episode:3")
    assert _waits(people) == {"event:1": (MARA,), "episode:4": (MARA,)}
    _write(people, "refuse_waiting", 1, events=[1], episodes=[4])
    joins = told(people, messages=(3,), about=(JOAN,), lasting=True)
    _write(people, "name_pair", 5, MARA, JOAN)
    _joined_and_flagged(people, joins)
    assert _waits(people) == {"event:1": (MARA, JOAN), "episode:4": (MARA,)}
    # Nobody has asked about it as it is, and of the other somebody has.
    assert [each.refusal and each.refusal.tries for each in
            _asked(people, "waiting")] == [None, 1]
    things = [told(people, messages=(3,), about=(), mentions=("Rex",),
                   lasting=True) for _ in range(2)]
    assert _joined_and_flagged(people, *things, event=None) == 1
    assert "event:2" not in _waits(people)
    # What is told of a day alone gives it to nobody.
    _joined_and_flagged(people, told(people, messages=(3,), about=(JOAN,)),
                        event="event:2")
    assert "event:2" not in _waits(people)
    _joined_and_flagged(people, told(people, messages=(3,), about=(1,),
                                     lasting=True), event="event:2")
    assert _waits(people)["event:2"] == (1,)
    _joined_and_flagged(people, told(people, messages=(3,), about=(1,),
                                     kind="asked", lasting=True),
                        event="event:2")
    assert _waits(people) == {"event:1": (MARA, JOAN), "episode:4": (MARA,)}


def _of(*names, lasting=True, **changed):
    """What an answer of extract says of an episode about these people."""
    return {"lasting": lasting, "entities": list(names),
            "subjects": list(names), **changed}


# A model that is gone once the profiles are to take anything in, so that all of
# it waits still.
GONE = {"updates_otherwise": ModelUnavailable("Gone.")}


def test_what_a_run_decides_about_begins_to_wait(runs):
    """In the transaction of the decision, and with each event it writes,
    which marks what rests on it by the run's own number: what lasts and is
    about somebody, by the pair that the decision names, or by its own
    people."""
    run = runs(Model(answered(
        told_in(1, new_entities=["Mara"], subjects=[],
                named_subjects=["Mara"], lasting=True),
        told_in(2, **_of(1)), told_in(3, **_of(1)),
        told_in(4, **_of(1, kind="asked")),
        told_in(5, **_of(1, lasting=False)),
        told_in(6, **_of(1)), told_in(7, entities=[], subjects=[],
                                      mentions=["Rex"], lasting=True,
                                      named_subjects=["Rex"]),
        people=[new("Mara")]), decides=[decision(
            (None, 2, 6), (None, 5, 7), relationships=[
                {"first": 2, "second": 1, "because": ["episode:3"]}]),
            lambda asked: known(asked, 2)], **GONE)).start()
    run.say(*"abcdefg")
    assert run.run()["step"] == "update_entity_profile"
    assert _waits(run.database) == {
        "episode:1": (2,), "episode:3": (1, 2), "event:1": (1,)}
    # The event, once somebody has a profile that rests on it.
    _next(run.database, (1,), Source(event=1, version=1))
    _write(run.database, "wait_no_more", events=[1])
    run.model.answers.append(answered(told_in(8, **_of(1))))
    run.model.decides.append(decision((1, 8)))
    run.say("h")
    assert run.run()["step"] == "update_entity_profile"
    assert _marks(run.database) == [(1, 0, 2, 1, 2, 2)]
    assert _waits(run.database) == {
        "episode:1": (2,), "episode:3": (1, 2), "event:1": (1,)}


def test_what_is_refused_is_in_no_decision_and_waits_for_none(runs):
    """Until there is an answer about it. One of a join whose event was
    refused was decided about, and waits by itself."""
    def lasting(asked):
        return answered(*(told_in(number, **_of(1))
                          for number in asked.numbers))

    run = runs(Model(otherwise=lasting, decides=[
        *[RefusedByModel("No.")] * 3], **GONE)).start()
    run.say("a")
    assert run.run()["undecided"] == 1 and _waits(run.database) == {}
    run.say("b", "c")
    run.model.decides += [decision((None, 2, 3)), *[RefusedByModel("No.")] * 3]
    assert run.run()["undecided"] == 2
    assert _waits(run.database) == dict.fromkeys(
        ("episode:1", "episode:2", "episode:3"), (1,))
    run.say("d")
    assert run.run()["undecided"] == 0
    assert _waits(run.database) == dict.fromkeys(
        ("episode:1", "event:1", "episode:4"), (1,))


def test_an_event_that_could_not_be_written_marks_nothing(runs,
                                                          monkeypatch):
    """What it marks, and that it waits, are written with it or not at
    all."""
    def fails(unit, thing):
        if isinstance(thing, Event):
            assert unit.is_marked((1,), 2)
            raise RuntimeError("a fault")
        begins_to_wait(unit, thing)

    run = runs(Model(*(answered(told_in(number, **_of(1)))
                       for number in (1, 2)),
                     decides=[decision(), decision((None, 1, 2))], **GONE)
               ).start()
    run.say("a")
    run.run()
    _next(run.database, (1,), Source(episode=1))
    run.say("b")
    monkeypatch.setattr("palace.core.decide.begins_to_wait", fails)
    assert run.run()["failure"]["kind"] == "service_fault"
    assert _marks(run.database) == [] and _asked(
        run.database, "newest_event") == 0
    assert _waits(run.database) == {"episode:1": (1,), "episode:2": (1,)}
