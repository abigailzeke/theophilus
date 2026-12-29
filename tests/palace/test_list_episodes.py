"""list_episodes: whom and what an episode is looked for by, the days that it
is of, its order, and its pages."""

import base64
import json
from dataclasses import replace
from itertools import product

import pytest

from palace.core import cursors
from palace.core.failures import Failure
from palace.ports.db import DayStart, Profile
from support import (
    MAKING,
    joined,
    named,
    pages_of,
    person,
    record,
    said,
    size_of,
    told,
)


def _ids(page):
    return [int(row["id"].split(":")[1]) for row in page["rows"]]


def _refused(call, **given):
    with pytest.raises(Failure) as failure:
        call(**given)
    return failure.value.kind, failure.value.message


def _on(memory, *times):
    """Record a message at each of these times."""
    for place, time in enumerate(times):
        memory.record_message(**said(f"{place} {time}", "a", time=time))


def test_an_episode_is_a_row_with_all_there_is_of_it(agent, memory,
                                                     database):
    record(memory, "We took the Petrel")
    record(memory, "How was it?", sender="agent", name="Leo")
    mara = person(database, "Mara Lund")
    told(database, "The user took the ferry with Mara Lund.",
         messages=(1,), about=(1, mara), mentions_only=("the Petrel",
                                                        "Lisbon"),
         told_from="2026-11", told_to="2026-12-01T18:00", lasting=True)
    told(database, "The agent asked how it was.", messages=(2,), about=(2,),
         said_by="agent", kind="said")
    page = agent.call("list_episodes").held
    assert page == {"rows": [{
        "id": "episode:2", "day": "2026-12-07",
        "time": "2026-12-07T18:15:00.000+08:00", "from": None, "to": None,
        "kind": "said", "lasting": False, "said_by": "agent",
        "text": "The agent asked how it was.",
        "entities": [{"id": "entity:2", "name": "Leo"}], "mentions": [],
        "event": None}, {
        "id": "episode:1", "day": "2026-12-07",
        "time": "2026-12-07T18:15:00.000+08:00", "from": "2026-11",
        "to": "2026-12-01T18:00", "kind": "happened", "lasting": True,
        "said_by": "user", "text": "The user took the ferry with Mara Lund.",
        "entities": [{"id": "entity:1", "name": "Ines"},
                     {"id": "entity:3", "name": "Mara Lund"}],
        "mentions": named("the Petrel", "Lisbon"), "event": None}],
        "next": None}


def test_with_no_episode_the_page_is_empty(memory):
    assert memory.list_episodes() == {"rows": [], "next": None}
    record(memory, "a")
    assert memory.list_episodes(["ines"], "2026-12-07") == {"rows": [],
                                                            "next": None}


def test_the_last_in_the_log_is_first_by_its_first_message(memory, database):
    """Whatever was written last, or is said to be of a later time."""
    _on(memory, "2026-12-09T12:00:00Z", "2026-12-07T12:00:00Z",
        "2026-12-08T12:00:00Z")
    for messages in ((3,), (1,), (2, 3), (1, 3), (3,), (2,)):
        told(database, messages=messages)
    assert _ids(memory.list_episodes()) == [5, 1, 6, 3, 4, 2]


def test_an_entity_has_the_name_it_has_now(memory, database):
    record(memory, "a")
    told(database, "Ines came by.")
    memory.record_message(**said("k", "b", name="Zoe"))
    [row] = memory.list_episodes()["rows"]
    assert row["entities"] == [{"id": "entity:1", "name": "Zoe"}]
    assert row["text"] == "Ines came by."


# Of which events.

def test_an_episode_that_an_event_holds_is_listed_with_joined_alone(
        agent, memory, database):
    """With the event that holds it, as it has it when it is read. Without
    joined, and with it false, the loose ones alone are listed."""
    record(memory, "a", "b", "c")
    for message in (1, 2, 3, 1):
        told(database, messages=(message,))
    joined(database, "episode:1", "episode:3")

    def held(**asked):
        rows = agent.call("list_episodes", **asked).held["rows"]
        assert rows == [memory.read_episode(row["id"])["episode"]
                        for row in rows]
        return {row["id"]: row["event"] for row in rows}

    assert held() == held(joined=False) == {"episode:2": None,
                                            "episode:4": None}
    assert held(joined=True) == {"episode:3": "event:1", "episode:2": None,
                                 "episode:4": None, "episode:1": "event:1"}
    # It narrows beside the others, and one that an event let go is loose.
    joined(database, "episode:4", event="event:1")
    assert held(kind="happened", about=["Ines"]) == {"episode:2": None}
    with database.writing() as unit:
        unit.add_event(1, 3, replace(unit.event(1), episodes=(1, 4)),
                       replace(MAKING, source=2))
    assert held() == {"episode:3": None, "episode:2": None}


def test_the_pages_of_the_loose_and_of_all_have_cursors_of_their_own(
        memory, database):
    record(memory, "a")
    ids = [told(database) for _ in range(80)]
    joined(database, *ids[::2])
    loose = pages_of(memory.list_episodes)
    assert [_ids(page) for page in loose] == [
        list(range(80, 20, -2)), list(range(20, 0, -2))]
    whole = pages_of(memory.list_episodes, joined=True)
    assert sum(map(_ids, whole), []) == list(range(80, 0, -1))
    for asked, cursor in (({"joined": True}, loose[0]["next"]),
                          ({}, whole[0]["next"])):
        assert _refused(memory.list_episodes, **asked, cursor=cursor)[0] == \
            "invalid_argument"
    assert memory.list_episodes(joined=False, cursor=loose[0]["next"]) == \
        loose[1]


# About whom.

@pytest.fixture
def known(memory, database):
    """The user, who was called Ines R before, the agent, two people who are
    called Mara, and one who has it among their other names; and an episode
    for some of them, the last of which is about nobody."""
    memory.record_message(**said("1", "a", name="Ines R"))
    memory.record_message(**said("2", "a", name="Ines"))
    record(memory, "a", sender="agent", name="Leo")
    for name, *others in (["Mara"], ["mara", "Mara Lund"],
                          ["Marit", "Mara", "Leo"], ["Joan"]):
        person(database, name, *others)
    for about, names in (((1,), ()), ((1,), (3,)), ((4,), (1, 2)),
                         ((5,), (2,)), ((), (1, 6))):
        told(database, about=about, names=names,
             mentions=() if about else ("the Petrel",))
    return memory


@pytest.mark.parametrize("about, found", [
    (["Ines"], [5, 3, 2, 1]), (["  INES "], [5, 3, 2, 1]),
    (["Ines  r"], [5, 3, 2, 1]), (["entity:1"], [5, 3, 2, 1]),
    # Any of those who hold the name will do for it, and first those who have
    # it for their own.
    (["Mara"], [3, 2]), (["entity:3"], [2]), (["mara lund"], [3]),
    (["Marit"], [4]), (["Leo"], [4, 3]), (["entity:2"], [4, 3]),
    # Everyone who is asked for, though only named.
    (["Ines", "Mara"], [3, 2]), (["mara", "leo"], [3]),
    (["Ines", "Joan"], [5]), (["Ines", "entity:5"], []),
    (["Ines", "ines", "entity:1", "Leo", "Mara"], [3]), (["Joan"], [5])])
def test_an_episode_is_found_by_everyone_it_names(known, about, found):
    """Whether or not it is about them, by a name, a former one or an ID."""
    assert _ids(known.list_episodes(about=about)) == found


@pytest.mark.parametrize("asked, told_of", [
    ("Jon", "Joan"), ("Lund", "Mara Lund"), ("Mara Lunt", "Mara Lund"),
    ("ines", None)])
def test_a_name_that_nobody_holds_is_told_with_the_nearest(known, asked,
                                                           told_of):
    if told_of is None:
        assert known.list_episodes(about=[asked])["rows"]
        return
    kind, message = _refused(known.list_episodes, about=["Ines", asked])
    assert kind == "unknown_name"
    assert message.startswith(
        f"about[1] is a name that no person here has. The nearest are: "
        f"{told_of}")
    assert "Only a person has a profile" in message
    assert "search_text" in message


def test_the_nearest_names_are_five_at_most_the_nearest_first(known,
                                                              database):
    for place in range(9):
        person(database, f"Rosa {'xyz' * place}")
    person(database, "Rosa  Lind")
    _, message = _refused(known.list_episodes, about=["Rosa Lint"])
    [near] = [part for part in message.split(". ") if "nearest" in part]
    names = near.split(": ")[1].split("; ")
    assert names[0] == "Rosa Lind" and len(names) == 5


def test_a_thing_is_nobody_and_is_found_by_a_search(known):
    kind, message = _refused(known.list_episodes, about=["the Petrel"])
    assert kind == "unknown_name" and "nearest" not in message
    assert message.endswith("give its name to search_text, which finds it.")
    [row] = known.search_text("petrel")["rows"]
    assert row["id"] == "episode:5"


@pytest.mark.parametrize("id, kind", [
    ("entity:7", "unknown_record"), (f"entity:{2 ** 63}", "unknown_record"),
    ("entity:0", "unknown_name"), ("episode:1", "unknown_name"),
    ("moment:1", "unknown_name"), (" ", "unknown_name")])
def test_an_id_that_nothing_has_is_an_unknown_record(known, id, kind):
    """And one of another kind of record is no person's."""
    met, message = _refused(known.list_episodes, about=[id])
    assert met == kind and message.startswith("about[0] is ")


# Of which days.

# What a list of the 10th finds of an episode that was said on the 1st: each
# time that may be told of, of a day before it, on each end of it, and after.
TOLD = [
    ("2025", None, False), ("2026", None, True), ("2027", None, False),
    ("2026-11", None, False), ("2026-12", None, True),
    ("2027-01", None, False),
    ("2026-12-09", None, False), ("2026-12-10", None, True),
    ("2026-12-11", None, False),
    ("2026-12-10T03:59", None, False), ("2026-12-10T04:00", None, True),
    ("2026-12-11T03:59", None, True), ("2026-12-11T04:00", None, False),
    ("2026-12-05", "2026-12-09", False), ("2026-12-05", "2026-12-10", True),
    ("2026-12-10", "2026-12-20", True), ("2026-12-11", "2026-12-20", False),
    ("2026-12-05", "2026-12-20", True), ("2026", "2026-11", False),
    ("2026-12-05", "2026-12-10T03:00", False),
    ("2026-12-05", "2026-12-10T05:00", True),
    # An end alone, from the day it was said.
    (None, "2026-12-09", False), (None, "2026-12-10", True),
    (None, "2026", True), (None, "2026-12-10T03:00", False),
    (None, None, False)]


@pytest.mark.parametrize("told_from, told_to, found", TOLD)
def test_an_episode_is_of_the_days_of_the_time_it_tells_of(
        memory, database, told_from, told_to, found):
    """In a list and in a search alike."""
    _on(memory, "2026-12-01T12:00:00Z")
    told(database, "The harbour", told_from=told_from, told_to=told_to)
    asked = {"first_day": "2026-12-10", "last_day": "2026-12-10"}
    assert bool(memory.list_episodes(**asked)["rows"]) is found
    assert bool(memory.search_text("harbour", **asked)["rows"]) is found


def test_an_episode_is_of_the_day_it_was_said_on_too(memory, database):
    """Both bounds are included, and either may be given alone."""
    for day in (6, 7, 8, 9):
        _on(memory, f"2026-12-{day:02}T12:00:00Z")
        told(database, messages=(day - 5,), told_from="2020",
             told_to="2020-02")

    def found(first=None, last=None):
        return _ids(memory.list_episodes(first_day=first, last_day=last))

    assert found("2026-12-07", "2026-12-08") == [3, 2]
    assert found("2026-12-08") == [4, 3]
    assert found(last="2026-12-06") == [4, 3, 2, 1]
    assert found("2020-03-01", "2026-12-06") == [1]
    assert found("2020-02-29", "2020-02-29") == [4, 3, 2, 1]
    assert found("2020-03-01", "2026-12-05") == []
    assert found("2026-12-10") == found(last="2019-12-31") == []


def test_a_first_day_after_the_last_is_refused(memory):
    assert _refused(memory.list_episodes, first_day="2026-12-08",
                    last_day="2026-12-07")[0] == "invalid_argument"


# Each argument alone, and all together.

def test_every_argument_narrows_the_list_beside_the_others(memory, database):
    """Of an episode of each sort there can be, that one alone fits all."""
    _on(memory, "2026-12-07T12:00:00Z", "2026-12-09T12:00:00Z")
    mara = person(database, "Mara")
    sorts = list(product((1, 2), (1, mara), ("happened", "said", "asked"),
                         (False, True)))
    for message, about, kind, lasting in sorts:
        told(database, messages=(message,), about=(about,), kind=kind,
             lasting=lasting)

    def found(**asked):
        return {sorts[number - 1] for number in _ids(
            memory.list_episodes(**asked))}

    assert found() == set(sorts)
    for place, asked, value in ((0, {"first_day": "2026-12-08"}, 2),
                                (0, {"last_day": "2026-12-08"}, 1),
                                (1, {"about": ["mara"]}, mara),
                                (2, {"kind": "said"}, "said"),
                                (3, {"lasting": True}, True),
                                (3, {"lasting": False}, False)):
        assert found(**asked) == {each for each in sorts
                                  if each[place] == value}
    assert found(first_day="2026-12-08", last_day="2026-12-09",
                 about=["Mara"], kind="asked", lasting=False) == {
        (2, mara, "asked", False)}


# The pages.

def test_every_episode_is_given_once_over_the_pages(memory, database):
    """Of many from few messages, and with one written between two pages
    that belongs in the middle of them, and one that belongs before."""
    _on(memory, *(f"2026-12-07T12:{place:02}:00Z" for place in range(10)))
    for place in range(75):
        told(database, messages=(1 + place * 7 % 10,))
    whole = [_ids(page) for page in pages_of(memory.list_episodes)]
    assert [len(page) for page in whole] == [30, 30, 15]
    first = memory.list_episodes()
    told(database, messages=(5,))
    told(database, messages=(10,))
    second = memory.list_episodes(cursor=first["next"])
    told(database, messages=(1,))
    third = memory.list_episodes(cursor=second["next"])
    assert [_ids(page) for page in (first, second, third)] == whole
    assert third["next"] is None
    assert sorted(sum(whole, [])) == list(range(1, 76))


def test_a_page_goes_on_with_its_arguments(memory, database):
    _on(memory, "2026-12-07T12:00:00Z")
    mara = person(database, "Mara")
    for place in range(80):
        told(database, about=(1 if place % 2 else mara,), lasting=place < 70)
    asked = {"about": ["Mara"], "lasting": True, "kind": "happened",
             "first_day": "2026-12-07"}
    pages = pages_of(memory.list_episodes, **asked)
    assert [_ids(page) for page in pages] == [
        list(range(69, 9, -2)), list(range(9, 0, -2))]


def test_thirty_episodes_just_fill_a_page(memory, database):
    _on(memory, "2026-12-07T12:00:00Z")
    for _ in range(30):
        told(database)
    assert len(pages_of(memory.list_episodes)) == 1


def test_the_largest_rows_are_each_given_once_within_a_result(memory,
                                                              database):
    """Of twelve people, or ten things and what each is, the parties among
    them, whose names are written with six characters for each one, as every
    other name is with two."""
    for sender in ("user", "agent"):
        memory.record_message(**said(sender, "a", sender=sender,
                                     name="\x01" * 200))
    names = [f"{place}" + '"' * 199 for place in range(10)]
    people = [person(database, name) for name in names]
    for _ in range(9):
        told(database, '"' * 500, about=(1, 2, *people),
             told_from="2026-12-07T10:00", told_to="2026-12-07T11:00")
        told(database, '"' * 500, about=(1, 2), mentions=names,
             things=dict.fromkeys(names, '"' * 100),
             told_from="2026-12-07T10:00", told_to="2026-12-07T11:00")
    pages = pages_of(memory.list_episodes)
    assert [len(page["rows"]) for page in pages] == [3] * 6
    assert size_of(pages[0]) > 25_000
    assert sum(map(_ids, pages), []) == list(range(18, 0, -1))
    for page in pages:
        assert size_of(page) <= 32_000


# The cursor.

@pytest.fixture
def listed(memory, database):
    """A memory of forty episodes of two people, and forty versions of a
    moment, with a list of each that has more."""
    _on(memory, "2026-12-07T12:00:00Z")
    person(database, "Mara")
    for _ in range(40):
        told(database, "harbour", names=(2,))
    for place in range(40):
        memory.keep_moment(f"{place}", "Why", "moment:1" if place else None)
    return memory


def test_a_cursor_goes_on_with_its_own_list_alone(listed):
    cursor = listed.list_episodes()["next"]
    assert len(listed.list_episodes(cursor=cursor)["rows"]) == 10
    for asked in ({"about": ["Ines"]}, {"first_day": "2026-12-07"},
                  {"last_day": "2026-12-07"}, {"kind": "happened"},
                  {"lasting": False}):
        own = listed.list_episodes(**asked)["next"]
        assert len(listed.list_episodes(**asked, cursor=own)["rows"]) == 10
        for given in ({**asked, "cursor": cursor}, {"cursor": own}):
            kind, message = _refused(listed.list_episodes, **given)
            assert kind == "invalid_argument" and "cursor" in message
    for foreign in (listed.search_text("harbour")["next"],
                    listed.read_moments("moment:1")["next"]):
        assert _refused(listed.list_episodes, cursor=foreign)[0] == \
            "invalid_argument"
    for call, given in ((listed.search_text, {"words": "harbour"}),
                        (listed.read_moments, {"id": "moment:1"}),
                        (listed.read_episode, {"id": "episode:1"})):
        assert _refused(call, **given, cursor=cursor)[0] == \
            "invalid_argument"


def test_a_damaged_cursor_is_an_invalid_argument(listed):
    cursor = listed.list_episodes()["next"]
    damaged = [cursor[:-4], cursor + "AAAA", cursor[4:], "a", "====",
               "caf\xe9", cursor + "\n"]
    damaged += [cursor[:place] + ("A" if cursor[place] != "A" else "B") +
                cursor[place + 1:] for place in range(len(cursor.rstrip("="))
                                                      - 1)]
    for each in damaged:
        assert _refused(listed.list_episodes, cursor=each)[0] == \
            "invalid_argument"


@pytest.mark.parametrize("held, found", [
    ([["episode", 40, 11]], 10), ([["episode", 20, 11]], 10),
    ([["episode", 5, 11]], 5), ([["episode", 40, 1]], 0),
    ([["episode", 40, 99]], 0), ([["episode", 40, 0]], 0),
    ([["episode", 2 ** 63 - 1, 11]], 10), ([["episode", -1, 11]], None),
    ([["episode", 40, 2 ** 63]], None), ([["message", 40, 11]], None),
    ([["episode", 40]], None), ([], None),
    ([["episode", 40, 11], ["message", 1, 1]], None)])
def test_what_a_forged_cursor_holds_is_checked(listed, held, found):
    """Its digest is no secret. One that is taken goes on after the episode
    it names, or gives nothing where there is none."""
    written = json.dumps(held, separators=(",", ":"))
    digest = cursors._digest(
        ["list_episodes", [], None, None, None, None, False], written)
    forged = base64.urlsafe_b64encode(digest + written.encode()).decode()
    if found is None:
        assert _refused(listed.list_episodes, cursor=forged)[0] == \
            "invalid_argument"
    else:
        page = listed.list_episodes(cursor=forged)
        assert (len(page["rows"]), page["next"]) == (found, None)


def test_a_name_changed_between_two_pages_gives_no_episode_twice(memory,
                                                                 database):
    """The list goes on after the last one it gave, whoever has the name by
    then."""
    record(memory, "a")
    mara = person(database, "Mara")
    for place in range(70):
        told(database, about=(1,) if place % 2 else (mara,))
    first = memory.list_episodes(about=["Mara"])
    with database.writing() as unit:
        unit.add_profile(mara, 2, Profile("Zoe", ("Mara",), "Someone."),
                         replace(MAKING, source=1))
    memory.record_message(**said("k", "a", name="Mara"))
    second = memory.list_episodes(about=["Mara"], cursor=first["next"])
    given = _ids(first) + _ids(second)
    assert len(given) == len(set(given)) and given == sorted(given,
                                                            reverse=True)


def test_the_hour_a_day_starts_is_that_of_the_first_episode(memory,
                                                            database):
    _on(memory, "2026-12-07T03:30:00Z")
    told(database, start=lambda: DayStart(3, "file"))
    told(database, start=lambda: DayStart(9, "variable"))
    assert {row["day"] for row in memory.list_episodes()["rows"]} == {
        "2026-12-07"}
