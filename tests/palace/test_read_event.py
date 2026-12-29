"""read_event: an event and its episodes in full, as it is and as each of its
versions had it, in pages that never pass a result's limit."""

import base64
import json

import pytest

from palace.core import cursors
from palace.core.failures import Failure
from support import joined, named, person, record, said, size_of, told


def _refused(call, **given):
    with pytest.raises(Failure) as failure:
        call(**given)
    return failure.value.kind, failure.value.message


def _pages(memory, id="event:1", version=None):
    """Every page, each held to the limit and with the one event."""
    pages = [memory.read_event(id, version)]
    while cursor := pages[-1]["episodes"]["next"]:
        assert len(pages) < 50
        pages.append(memory.read_event(id, version, cursor))
    for page in pages:
        assert size_of(page) <= 32_000 and page["episodes"]["rows"]
        assert page["event"] == pages[0]["event"]
    return pages


def _ids(pages):
    return [row["id"] for page in pages for row in page["episodes"]["rows"]]


def test_an_event_is_given_with_its_episodes_in_full(agent, memory,
                                                     database):
    """In the order of the log, so that a correction follows what it
    corrects, each as a list of episodes gives it, with its event."""
    record(memory, "One", "Two", "Three")
    told(database, "The boat cost 850 pounds.", messages=(3,),
         mentions=("the Petrel",), lasting=True, told_from="2026-11")
    told(database, "Ines slept.", messages=(2,))
    told(database, "The boat cost 600 pounds.", messages=(1,))
    joined(database, "episode:1", "episode:3", text="It cost 850 pounds.")
    held = agent.call("read_event", id="event:1").held
    [listed] = agent.call("list_what_happened", about=["Ines"]).held[
        "rows"][:1]
    assert held["event"] == listed and listed["text"] == "It cost 850 pounds."
    assert held["episodes"] == {"rows": [
        memory.read_episode(id)["episode"]
        for id in ("episode:3", "episode:1")], "next": None}
    assert {row["event"] for row in held["episodes"]["rows"]} == {"event:1"}
    assert held["episodes"]["rows"][1]["mentions"] == named("the Petrel")


def test_each_version_is_as_it_was(memory, database):
    """The event and its episodes alike, but for the names that people have
    now and for the event that holds each episode now."""
    record(memory, "1", "2")
    mara = person(database, "Mara")
    for names in ((), (), (mara,), ()):
        told(database, messages=(2 if names else 1,), names=names,
             lasting=bool(names))
    joined(database, "episode:1", "episode:2", text="First.",
           told_from="2026")
    joined(database, "episode:3", event="event:1", text="Second.",
           told_to="2027")
    first, second = (_pages(memory, version=version)
                     for version in (1, 2))
    assert _ids(first) == ["episode:1", "episode:2"]
    assert _ids(second) == ["episode:1", "episode:2", "episode:3"]
    assert first[0]["event"] == {
        "id": "event:1", "version": 1, "days": ["2026-12-07"],
        "from": "2026", "to": None, "lasting": False, "text": "First.",
        "entities": [{"id": "entity:1", "name": "Ines"}], "mentions": [],
        "episodes": ["episode:1", "episode:2"], "told": 2}
    assert (second[0]["event"]["lasting"], second[0]["event"]["to"],
            second[0]["event"]["told"]) == (True, "2027", 3)
    assert _pages(memory) == second
    memory.record_message(**said("k", "a", name="Zoe"))
    assert _pages(memory, version=1)[0]["event"]["entities"] == [
        {"id": "entity:1", "name": "Zoe"}]


def test_an_event_of_more_episodes_than_a_page_holds(memory, database):
    """Of which its row has the newest thirty, and says how many there
    are."""
    record(memory, *map(str, range(70)))
    ids = [told(database, messages=(number,)) for number in range(70, 0, -1)]
    joined(database, *ids)
    pages = _pages(memory)
    assert [len(page["episodes"]["rows"]) for page in pages] == [30, 30, 10]
    assert _ids(pages) == ids[::-1]
    assert pages[0]["event"]["episodes"] == ids[::-1][-30:]
    assert pages[0]["event"]["told"] == 70


def test_thirty_episodes_just_fill_a_page(memory, database):
    record(memory, "a")
    joined(database, *(told(database) for _ in range(30)))
    assert len(_pages(memory)) == 1


def test_a_page_goes_on_with_the_version_that_the_first_was_of(memory,
                                                               database):
    """Though the event has gained another between the two."""
    record(memory, *map(str, range(1, 41)))
    ids = [told(database, messages=(number,)) for number in range(1, 41)]
    joined(database, *ids[1:39], text="First.")
    first = memory.read_event("event:1")
    joined(database, ids[0], ids[39], event="event:1", text="Second.")
    second = memory.read_event("event:1", cursor=first["episodes"]["next"])
    assert second["event"] == first["event"]
    assert _ids([first, second]) == ids[1:39]
    assert second["episodes"]["next"] is None
    assert memory.read_event("event:1")["event"]["text"] == "Second."


def test_the_largest_event_has_room_for_its_largest_episode(memory,
                                                            database):
    """Of more names than a row gives, the two parties' written with six
    characters for each one, and what each thing is as long as it may be. The
    event gives fewer of them, the newest, so that every page goes on."""
    for sender in ("user", "agent"):
        memory.record_message(**said(sender, "a", sender=sender,
                                     name="\x01" * 200))
    people = [person(database, f"{place:02}" + '"' * 198)
              for place in range(40)]
    things = [f"{place:02}" + "\\" * 198 for place in range(40)]
    ids = [told(database, '"' * 500, about=(1, 2, *people[place:place + 5]),
                mentions=things[place:place + 5],
                things=dict.fromkeys(things[place:place + 5], '"' * 100),
                told_from="2026-12-07T10:00", told_to="2026-12-07T11:00")
           for place in range(0, 40, 5)]
    joined(database, *ids, text='"' * 1000)
    pages = _pages(memory)
    assert _ids(pages) == ids
    assert [len(page["episodes"]["rows"]) for page in pages] == [1] * 8
    row = pages[0]["event"]
    assert 15 < len(row["entities"]) == len(row["mentions"]) < 30
    assert {each["what"] for each in row["mentions"]} == {'"' * 100}
    whole = memory.list_what_happened()["rows"][0]
    for each in ("entities", "mentions"):
        assert row[each] == whole[each][-len(row[each]):]
    assert row["told"] == whole["told"] == 8
    assert size_of(pages[0]) > 30_000


def test_the_largest_event_fits_the_page_after_its_last_episode(memory,
                                                                database):
    """To which no cursor that was given leads. It has the event alone, which
    gives fewer of each there too."""
    record(memory, "a")
    names = [f"{place:02}" + '"' * 198 for place in range(36)]
    people = [person(database, name) for name in names]
    joined(database, *(told(
        database, about=people[place:place + 6],
        mentions=names[place:place + 6],
        things=dict.fromkeys(names[place:place + 6], '"' * 100))
        for place in range(0, 36, 6)), text='"' * 1000)
    page = memory.read_event("event:1", None, cursors.cursor_of(
        ["read_event", "event:1", None], {"event": (1, 6)}))
    assert page["episodes"] == {"rows": [], "next": None}
    assert 30_000 < size_of(page) <= 32_000
    assert len(page["event"]["mentions"]) == len(page["event"]["entities"])


@pytest.mark.parametrize("id, version, kind, told_of", [
    ("event:2", None, "unknown_record", "no event with this ID"),
    ("event:2", 1, "unknown_record", "no event with this ID"),
    (f"event:{2 ** 63}", None, "unknown_record", "no event with this ID"),
    ("event:1", 3, "invalid_argument", "the last is 2"),
    ("event:1", 0, "invalid_argument", "the last is 2"),
    ("event:1", 10 ** 30, "invalid_argument", "the last is 2"),
    ("episode:1", None, "invalid_argument", "the ID of an event"),
    ("1", None, "invalid_argument", "the ID of an event"),
    ("event:0", None, "invalid_argument", "the ID of an event")])
def test_an_event_or_a_version_there_is_not_is_refused(memory, database, id,
                                                       version, kind,
                                                       told_of):
    record(memory, "a")
    ids = [told(database) for _ in range(3)]
    joined(database, *ids[:2])
    joined(database, ids[2], event="event:1")
    met, message = _refused(memory.read_event, id=id, version=version)
    assert met == kind and told_of in message


@pytest.fixture
def long(memory, database):
    """Two events of forty episodes, the first of which has two versions."""
    record(memory, "a")
    for _ in range(2):
        joined(database, *(told(database) for _ in range(40)))
    joined(database, told(database), event="event:1")
    return memory


def test_a_cursor_goes_on_with_its_own_event_and_version_alone(long):
    cursor = long.read_event("event:1")["episodes"]["next"]
    of_the_first = long.read_event("event:1", 1)["episodes"]["next"]
    assert len(long.read_event("event:1", None, cursor)["episodes"]["rows"]
               ) == 11
    assert len(long.read_event("event:1", 1, of_the_first)["episodes"][
        "rows"]) == 10
    listed = long.list_episodes(joined=True)["next"]
    for given in ({"id": "event:2", "cursor": cursor},
                  {"id": "event:1", "version": 1, "cursor": cursor},
                  {"id": "event:1", "version": 2, "cursor": cursor},
                  {"id": "event:1", "cursor": of_the_first},
                  {"id": "event:1", "cursor": "abc"},
                  {"id": "event:1", "cursor": "A" + cursor[1:]},
                  {"id": "event:1", "cursor": listed}):
        kind, message = _refused(long.read_event, **given)
        assert kind == "invalid_argument" and "cursor" in message


@pytest.mark.parametrize("held, found", [
    ([["event", 2, 30]], 11), ([["event", 1, 30]], 10),
    ([["event", 2, 41]], 0), ([["event", 2, 2 ** 63 - 1]], 0),
    ([["event", 3, 0]], None), ([["event", 0, 0]], None),
    ([["event", 2 ** 63 - 1, 0]], None), ([["event", 2, -1]], None),
    ([["episode", 2, 1]], None), ([], None)])
def test_what_a_forged_cursor_holds_is_checked(long, held, found):
    written = json.dumps(held, separators=(",", ":"))
    digest = cursors._digest(["read_event", "event:1", None], written)
    forged = base64.urlsafe_b64encode(digest + written.encode()).decode()
    if found is None:
        assert _refused(long.read_event, id="event:1", cursor=forged)[0] == \
            "invalid_argument"
    else:
        page = long.read_event("event:1", None, forged)["episodes"]
        assert (len(page["rows"]), page["next"]) == (found, None)
