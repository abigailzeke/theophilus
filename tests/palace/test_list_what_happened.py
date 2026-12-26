"""list_what_happened: the events and the loose episodes in one list, each
thing once; whom and what an event is looked for by; where it stands; and the
pages."""

import base64
import json

import pytest

from palace.core import cursors
from palace.core.failures import Failure
from support import (
    joined,
    named,
    pages_of,
    person,
    record,
    said,
    size_of,
    told,
)


def _ids(*pages):
    return [row["id"] for page in pages for row in page["rows"]]


def _refused(call, **given):
    with pytest.raises(Failure) as failure:
        call(**given)
    return failure.value.kind, failure.value.message


def _on(memory, *days):
    """Record a message on each of these days of December, at noon."""
    for place, day in enumerate(days):
        memory.record_message(**said(f"{place} {day}", "a",
                                     time=f"2026-12-{day:02}T12:00:00Z"))


def test_a_page_has_both_kinds_of_row_each_with_all_there_is_of_it(
        agent, memory, database):
    _on(memory, 7, 8, 9)
    mara = person(database, "Mara Lund")
    told(database, "The boat cost 600 pounds.", messages=(1,),
         mentions=("the Petrel",), names=(mara,), lasting=True)
    told(database, "Ines slept.", messages=(2,))
    told(database, "The boat cost 850 pounds.", messages=(3,),
         mentions=("the boat",))
    joined(database, "episode:1", "episode:3",
           text="The boat cost 850 pounds.", told_from="2026-11",
           told_to="2026-12-01")
    page = agent.call("list_what_happened").held
    [loose] = memory.search_text("slept", ["episode"])["rows"]
    listed = memory.read_episode(loose["id"])["episode"]
    assert page == {"rows": [{
        "id": "event:1", "version": 1, "days": ["2026-12-07", "2026-12-09"],
        "from": "2026-11", "to": "2026-12-01", "lasting": True,
        "text": "The boat cost 850 pounds.",
        "entities": [{"id": f"entity:{mara}", "name": "Mara Lund"},
                     {"id": "entity:1", "name": "Ines"}],
        "mentions": named("the Petrel", "the boat"),
        "episodes": ["episode:1", "episode:3"], "told": 2}, listed],
        "next": None}
    assert listed["text"] == "Ines slept." and listed["event"] is None


def test_with_nothing_told_the_page_is_empty(memory):
    assert memory.list_what_happened() == {"rows": [], "next": None}
    record(memory, "a")
    assert memory.list_what_happened(["ines"], "2026-12-07") == {
        "rows": [], "next": None}


def test_an_old_thing_told_again_today_is_on_top(memory, database):
    """An event stands at its latest episode, by the order of the log and not
    by when that one was written, nor by the time it tells of."""
    record(memory, *map(str, range(1, 8)))
    for message in (1, 2, 7, 4, 5, 3):
        told(database, messages=(message,), told_from="2020")
    joined(database, "episode:6", "episode:3")
    joined(database, "episode:5", "episode:2")
    assert _ids(memory.list_what_happened()) == [
        "event:1", "event:2", "episode:4", "episode:1"]
    joined(database, "episode:4", event="event:2")
    assert _ids(memory.list_what_happened()) == ["event:1", "event:2",
                                                 "episode:1"]
    told(database, messages=(6,))
    joined(database, "episode:7", event="event:2")
    assert _ids(memory.list_what_happened()) == ["event:1", "event:2",
                                                 "episode:1"]
    told(database, messages=(7,))
    joined(database, "episode:8", event="event:2")
    assert _ids(memory.list_what_happened()) == ["event:2", "event:1",
                                                 "episode:1"]


# About whom.

@pytest.fixture
def known(memory, database):
    """The user, two people who are called Mara, and Joan; an event whose one
    telling names a Mara and whose other names Joan; another of the second
    Mara alone; and a loose episode of each of the three, and one of nobody."""
    record(memory, "a")
    first, second, joan = (person(database, name)
                           for name in ("Mara", "mara", "Joan"))
    for names in ((first,), (joan,), (second,), (), (first,), (second,),
                  (joan,), (1,)):
        told(database, about=(), names=names, mentions=("the Petrel",))
    joined(database, "episode:1", "episode:2", text="Of two.")
    joined(database, "episode:3", "episode:4", text="Of one.")
    return memory


@pytest.mark.parametrize("about, found", [
    (["Joan"], ["episode:7", "event:1"]),
    (["entity:2"], ["episode:5", "event:1"]),
    (["Mara"], ["episode:6", "episode:5", "event:2", "event:1"]),
    # Two whom no one telling names together.
    (["mara", "joan"], ["event:1"]), (["entity:3", "Joan"], []),
    (["Ines"], ["episode:8"]), (["Ines", "Joan"], []),
    (["Joan", "entity:4", "joan", "Mara", "entity:2"], ["event:1"])])
def test_an_event_names_whomever_its_episodes_name(known, about, found):
    """In whichever of them; and an episode names all of them itself."""
    assert _ids(known.list_what_happened(about=about)) == found


def test_an_earlier_version_of_an_event_names_nobody(known, database):
    """Nor does one that an event has let go."""
    joined(database, "episode:8", event="event:2")
    assert _ids(known.list_what_happened(["Ines"])) == ["event:2"]
    assert _ids(known.list_what_happened(["Ines", "Mara"])) == ["event:2"]


def test_a_name_that_nobody_holds_is_told_by_its_place(known):
    kind, message = _refused(known.list_what_happened, about=["Mara", "Jon"])
    assert kind == "unknown_name"
    assert message.startswith("about[1] is a name that no person here has. "
                              "The nearest are: Joan")
    assert _refused(known.list_what_happened, about=["entity:9"])[0] == \
        "unknown_record"


# Of which days.

@pytest.mark.parametrize("told_from, told_to, found", [
    ("2026", None, True), ("2025", None, False), ("2026-11", None, False),
    ("2026-12-10", None, True), ("2026-12-09", None, False),
    ("2026-12-11", None, False), ("2026-12-10T03:59", None, False),
    ("2026-12-11T03:59", None, True), ("2026-12-05", "2026-12-10", True),
    ("2026-12-05", "2026-12-09", False), ("2026-12-10", "2026-12-20", True),
    ("2026-12-11", "2026-12-20", False),
    # An end alone, from the day of its first episode, which is the 3rd.
    (None, "2026-12-09", False), (None, "2026-12-10", True),
    (None, None, False)])
def test_an_event_is_of_the_days_of_the_time_it_tells_of(
        memory, database, told_from, told_to, found):
    """By its own text's, and not by those of the times that its episodes
    tell of. A list and a search have it alike."""
    _on(memory, 3, 4)
    for message in (1, 2):
        told(database, "harbour", messages=(message,), told_from="2026-12-15")
    joined(database, "episode:2", "episode:1", text="The harbour",
           told_from=told_from, told_to=told_to)
    asked = {"first_day": "2026-12-10", "last_day": "2026-12-10"}
    assert bool(memory.list_what_happened(**asked)["rows"]) is found


def test_an_event_is_of_each_day_on_which_it_was_told(memory, database):
    """Both bounds are included, and either may be given alone; and a loose
    episode is found beside it, by the day it was said and by the time it
    tells of."""
    _on(memory, 3, 9, 6)
    for message in (1, 2, 3):
        told(database, messages=(message,))
    joined(database, "episode:1", "episode:2")

    def found(first=None, last=None):
        return _ids(memory.list_what_happened(
            first_day=first and f"2026-12-{first:02}",
            last_day=last and f"2026-12-{last:02}"))

    both = ["episode:3", "event:1"]
    assert found() == found(3, 9) == found(3) == found(last=9) == both
    assert found(3, 3) == found(last=5) == found(9, 9) == found(7) == [
        "event:1"]
    # Between the two days on which it was told it is of none.
    assert found(4, 8) == found(6, 6) == ["episode:3"]
    assert found(4, 5) == found(10) == found(last=2) == []


def test_every_argument_narrows_the_list_beside_the_others(memory, database):
    _on(memory, 3, 9)
    mara = person(database, "Mara")
    for message, names in ((1, (mara,)), (2, ()), (1, ()), (2, (mara,)),
                           (2, (mara,))):
        told(database, messages=(message,), names=names)
    joined(database, "episode:1", "episode:2")
    joined(database, "episode:3", "episode:4")
    found = memory.list_what_happened(["Mara"], "2026-12-03", "2026-12-03")
    assert _ids(found) == ["event:2", "event:1"]
    assert _ids(memory.list_what_happened(["Mara"])) == [
        "episode:5", "event:2", "event:1"]
    assert _refused(memory.list_what_happened, first_day="2026-12-08",
                    last_day="2026-12-07")[0] == "invalid_argument"


# The pages.

@pytest.fixture
def many(memory, database):
    """Ninety episodes from ten messages, every third of which is one thing
    with the one ten after it, where neither is joined yet; and what a list of
    them gives, in its order, by the place of each in the log."""
    _on(memory, *range(1, 11))
    places = {}
    for number in range(1, 91):
        message = 1 + number * 7 % 10
        places[f"episode:{number}"] = (message, number)
        told(database, messages=(message,))
    for number in range(3, 81, 3):
        ids = [f"episode:{number}", f"episode:{number + 10}"]
        if all(id in places for id in ids):
            last = max(map(places.pop, ids))
            places[joined(database, *ids)] = last
    return sorted(places, key=places.get, reverse=True)


def test_everything_is_given_once_over_the_pages(memory, many):
    """No episode that an event holds is given, and nothing twice."""
    pages = pages_of(memory.list_what_happened)
    assert _ids(*pages) == many
    assert [len(page["rows"]) for page in pages[:-1]] == [30] * (
        len(pages) - 1) and len(pages) == 3
    held = {id for page in pages for row in page["rows"]
            for id in row.get("episodes", ())}
    assert len(held) == 2 * sum(id.startswith("event") for id in many) > 40
    assert not held & set(many)


def test_a_page_that_ends_in_an_event_goes_on_from_its_last_episode(
        memory, database):
    """Though the event was first told long before."""
    record(memory, "a")
    for _ in range(40):
        told(database)
    joined(database, "episode:1", "episode:11")
    first, second = pages_of(memory.list_what_happened)
    assert _ids(first)[-2:] == ["episode:12", "event:1"]
    assert _ids(second) == [f"episode:{number}" for number in range(10, 1,
                                                                    -1)]


def test_a_page_goes_on_with_its_arguments(memory, many):
    asked = {"about": ["Ines"], "first_day": "2026-12-03"}
    pages = pages_of(memory.list_what_happened, **asked)
    whole = [id for id in many if id in _ids(*pages)]
    assert _ids(*pages) == whole and 30 < len(whole) < len(many)


def test_what_is_written_between_two_pages(memory, database, many):
    """A new event of two that are still to come stands at the later of them,
    and is given in their place; one of two of which the later was given is
    given no more; and an episode that was written since is not."""
    first = memory.list_what_happened()
    loose = [id for id in many if id.startswith("episode")]
    given = [id for id in loose if id in _ids(first)]
    to_come = [id for id in loose if id not in _ids(first)]
    coming = joined(database, to_come[0], to_come[1])
    joined(database, given[0], to_come[2])
    told(database, messages=(1,))
    rest = pages_of(lambda cursor=first["next"]:
                    memory.list_what_happened(cursor=cursor))
    expected = [coming if id == to_come[0] else id for id in many
                if id not in _ids(first) and id not in to_come[1:3]]
    assert _ids(*rest) == expected


def test_a_page_that_is_just_full_has_none_after_it(memory, database):
    record(memory, "a")
    for number in range(1, 32):
        told(database)
    joined(database, "episode:1", "episode:2")
    [page] = pages_of(memory.list_what_happened)
    assert len(page["rows"]) == 30


def test_the_largest_rows_are_each_given_once_within_a_result(memory,
                                                              database):
    """Of events that name more people and things than a row gives, whose
    names are written with six characters for each one, as the parties', and
    with two, as any other, with what each thing is as long as it may be. Such
    a row would pass a page by itself, and end the list there: it gives fewer
    of each, the newest, and says how often it was told all the same."""
    for sender in ("user", "agent"):
        memory.record_message(**said(sender, "a", sender=sender,
                                     name="\x01" * 200))
    people = [person(database, f"{place:02}" + '"' * 198)
              for place in range(40)]
    names = [[f"{event}{place:02}" + "\\" * 197 for place in range(40)]
             for event in range(3)]
    for event in range(3):
        ids = [told(database, '"' * 500,
                    about=(1, 2, *people[place:place + 5]),
                    mentions=names[event][place:place + 5],
                    things=dict.fromkeys(names[event][place:place + 5],
                                         '"' * 100))
               for place in range(0, 40, 5)]
        joined(database, *ids, text='"' * 1000,
               told_from="2026-12-07T10:00", told_to="2026-12-07T11:00")
    told(database)
    pages = pages_of(memory.list_what_happened)
    assert _ids(*pages) == ["episode:25", "event:3", "event:2", "event:1"]
    assert max(map(size_of, pages)) > 30_500
    for page, held in zip(pages[-3:], reversed(names), strict=True):
        assert size_of(page) <= 32_000
        [row] = page["rows"][-1:]
        given = len(row["mentions"])
        assert 20 < given < 30 and row["told"] == len(row["episodes"]) == 8
        assert row["mentions"] == named(*(
            (name, '"' * 100) for name in held[-given:]))
        assert [each["id"] for each in row["entities"]][-1] == \
            f"entity:{people[-1]}" and len(row["entities"]) == given


def test_a_row_is_on_a_page_however_nearly_it_fills_one(memory, database):
    """Beside the cursor of the page: of texts of every length one just fits,
    and the next has one name less beside it."""
    record(memory, "a")
    names = [f"{place:02}" + '"' * 198 for place in range(36)]
    people = [person(database, name) for name in names]
    lengths = range(20, 1_000, 40)
    for length in lengths:
        joined(database, *(told(
            database, about=people[place:place + 6],
            mentions=names[place:place + 6],
            things=dict.fromkeys(names[place:place + 6], '"' * 100))
            for place in range(0, 36, 6)), text='"' * length)
    pages = pages_of(memory.list_what_happened)
    assert _ids(*pages) == [f"event:{number}"
                            for number in range(len(lengths), 0, -1)]
    assert {size_of(page) <= 32_000 for page in pages} == {True}
    assert len({len(row["mentions"]) for page in pages
                for row in page["rows"]}) > 1


def test_an_event_of_nine_hundred_episodes_is_one_row_of_its_newest(
        memory, database):
    """It fits a page, says how many there are, and the list gets beyond
    it."""
    record(memory, "Before")
    for day in range(31):
        for place in range(3):
            memory.record_message(**said(
                f"{day} {place}", "a",
                time=f"2026-{10 + place:02}-{day + 1 - (day == 30):02}"
                     f"T12:00:00Z"))
    people = [person(database, f"Person {place}") for place in range(40)]
    told(database, messages=(1,))
    ids = [told(database, messages=(2 + place * 93 // 900,),
                about=(people[place // 22 % 40],),
                mentions=(f"Thing {place // 20}",)) for place in range(900)]
    joined(database, *ids, text="It hurts.")
    page = memory.list_what_happened()
    assert _ids(page) == ["event:1", "episode:1"] and page["next"] is None
    assert size_of(page) < 8_000
    row = page["rows"][0]
    assert row["told"] == 900
    assert row["episodes"] == [f"episode:{number}"
                               for number in range(872, 902)]
    assert row["mentions"] == named(*(f"Thing {place}"
                                      for place in range(15, 45)))
    assert len(row["days"]) == len(set(row["days"])) == 30
    assert row["days"][-1] == memory.read_episode("episode:901")["episode"][
        "day"]
    assert len(row["entities"]) == 30
    assert row["entities"][-1]["name"] == f"Person {899 // 22 % 40}"


# The cursor.

def test_a_cursor_goes_on_with_its_own_list_alone(memory, database, many):
    cursor = memory.list_what_happened()["next"]
    for asked in ({"about": ["Ines"]}, {"first_day": "2026-12-01"},
                  {"last_day": "2026-12-10"}):
        own = memory.list_what_happened(**asked)["next"]
        assert memory.list_what_happened(**asked, cursor=own)["rows"]
        for given in ({**asked, "cursor": cursor}, {"cursor": own}):
            kind, message = _refused(memory.list_what_happened, **given)
            assert kind == "invalid_argument" and "cursor" in message
    foreign = memory.list_episodes()["next"]
    for call, given in ((memory.list_what_happened, foreign),
                        (memory.list_episodes, cursor),
                        (memory.list_what_happened, cursor[:-4]),
                        (memory.list_what_happened, "A" + cursor[1:])):
        assert _refused(call, cursor=given)[0] == "invalid_argument"


@pytest.mark.parametrize("held, found", [
    ([["episode", 40, 11]], 10), ([["episode", 40, 1]], 0),
    ([["episode", 40, 99]], 0), ([["episode", 2 ** 63 - 1, 11]], 10),
    ([["episode", -1, 11]], None), ([["event", 40, 11]], None), ([], None)])
def test_what_a_forged_cursor_holds_is_checked(memory, database, held,
                                               found):
    record(memory, "a")
    for _ in range(40):
        told(database)
    written = json.dumps(held, separators=(",", ":"))
    digest = cursors._digest(["list_what_happened", [], None, None], written)
    forged = base64.urlsafe_b64encode(digest + written.encode()).decode()
    if found is None:
        assert _refused(memory.list_what_happened, cursor=forged)[0] == \
            "invalid_argument"
    else:
        page = memory.list_what_happened(cursor=forged)
        assert (len(page["rows"]), page["next"]) == (found, None)
