"""The requests that wait: how read_instructions gives them, and how
edit_instructions settles them, with an edit and without one."""

import base64
import json

import pytest

from palace.core import cursors
from palace.core.failures import Failure
from palace.core.versions import restore
from support import (
    MADE,
    added,
    at_once,
    ended,
    joined,
    record,
    said,
    size_of,
    told,
)


def asked(database, text="Ines asked for something.", message=1,
          waits=True):
    """Write a lasting request, and leave it to wait. Returns its ID."""
    id = told(database, text, messages=(message,), kind="asked",
              lasting=True)
    if waits:
        with database.writing() as unit:
            unit.leave_pending(int(id.split(":")[1]))
    return id


def _waiting(memory):
    """The IDs of the requests that wait, over all the pages."""
    pages = [memory.read_instructions()]
    while cursor := pages[-1]["pending"]["next"]:
        assert len(pages) < 20
        pages.append(memory.read_instructions(cursor=cursor))
    return [row["id"] for page in pages for row in page["pending"]["rows"]]


def _held(database):
    """Each request, whether it waits, and what closed it."""
    return {f"episode:{episode}": (bool(waits), by) for episode, waits, by in
            database._connection.execute("SELECT * FROM pending_requests")}


def _refused(call, **given):
    with pytest.raises(Failure) as failure:
        call(**given)
    return failure.value.kind, failure.value.message


@pytest.fixture
def three(memory, database):
    """A memory of six messages and three requests that wait."""
    record(memory, *map(str, range(1, 7)))
    return [asked(database, f"Request {number}.", number)
            for number in (1, 2, 3)]


# How they are given.

def test_a_request_waits_beside_the_instructions(agent, memory, database):
    memory.record_message(**said("k", "a",
                                 time="2026-12-08T02:00:00.000+08:00"))
    memory.edit_instructions(0, added("Be brief."))
    asked(database, "Ines asked for dates to be written out in full.")
    asked(database, "Ines asked for the time.", waits=False)
    for given in ({}, {"version": 0}, {"version": 1}):
        assert agent.call("read_instructions", **given).held["pending"] == {
            "rows": [{"id": "episode:1", "day": "2026-12-07", "text":
                      "Ines asked for dates to be written out in full."}],
            "next": None}


def test_the_newest_is_first_by_the_order_of_the_log(memory, database):
    """And not of what was written last."""
    record(memory, "1", "2", "3")
    for message in (2, 3, 1, 3):
        asked(database, message=message)
    assert _waiting(memory) == ["episode:4", "episode:2", "episode:1",
                                "episode:3"]


def test_one_asked_twice_in_an_event_is_the_latest_of_the_two(memory,
                                                              database):
    """Of those that wait: one that does not is not given for them."""
    record(memory, *map(str, range(1, 6)))
    ids = [asked(database, f"Request {message}.", message, waits)
           for message, waits in ((3, True), (1, True), (4, False),
                                  (2, True))]
    joined(database, *ids[:3], text="It was asked for three times.")
    page = memory.read_instructions()["pending"]
    assert page["rows"] == [
        {"id": "episode:1", "day": "2026-12-07",
         "text": "It was asked for three times."},
        {"id": "episode:4", "day": "2026-12-07", "text": "Request 2."}]


def test_one_taken_back_is_read_as_such(memory, database):
    """By its event's text, as that is now, under its own episode's ID."""
    record(memory, "Call me Nes", "a", "No, call me Ines")
    id = asked(database, "Ines asked to be called Nes.")
    back = told(database, "Ines asked to be called Ines again.",
                messages=(3,), kind="asked", lasting=True)
    text = "Ines asked to be called Nes, and took it back."
    joined(database, id, back, text="First.")
    joined(database, event="event:1", text=text)
    assert memory.read_instructions()["pending"]["rows"] == [
        {"id": id, "day": "2026-12-07", "text": text}]


def test_thirty_one_are_two_pages_each_with_the_instructions(memory,
                                                             database):
    record(memory, "a")
    memory.edit_instructions(0, added("Be brief."))
    ids = [asked(database) for _ in range(30)]
    assert memory.read_instructions()["pending"]["next"] is None
    ids.append(asked(database))
    first = memory.read_instructions()
    second = memory.read_instructions(cursor=first["pending"]["next"])
    assert [len(page["pending"]["rows"]) for page in (first, second)] == [30,
                                                                         1]
    assert first["instructions"] == second["instructions"] == {
        "version": 1, "text": "Be brief."}
    assert _waiting(memory) == ids[::-1]


def test_the_pages_go_on_beside_the_longest_instructions(memory, database):
    """Whose every character is written as two, and so is each request's: no
    page is left empty, and none passes a result's limit."""
    record(memory, "a")
    memory.edit_instructions(0, added('"' * 8_000))
    ids = []
    for _ in range(20):
        ids.append(asked(database, '"' * 500))
        joined(database, ids[-1], told(database), text='"' * 1000)
    pages = [memory.read_instructions()]
    while cursor := pages[-1]["pending"]["next"]:
        pages.append(memory.read_instructions(cursor=cursor))
    assert [row["id"] for page in pages for row in
            page["pending"]["rows"]] == ids[::-1]
    assert len(pages) == 3 and size_of(pages[0]) > 29_000
    for page in pages:
        assert page["pending"]["rows"] and size_of(page) <= 32_000


def test_one_that_was_settled_between_two_pages_moves_no_other(memory,
                                                               database):
    record(memory, "a")
    ids = [asked(database) for _ in range(40)]
    first = memory.read_instructions()
    memory.edit_instructions(0, [], [ids[35], ids[5]])
    asked(database)
    second = memory.read_instructions(cursor=first["pending"]["next"])
    assert [row["id"] for row in second["pending"]["rows"]] == [
        id for id in ids[9::-1] if id != ids[5]]


def test_a_cursor_goes_on_with_its_own_page_of_requests(memory, database):
    record(memory, "a")
    memory.edit_instructions(0, added("Be brief."))
    for _ in range(40):
        asked(database)
    cursor = memory.read_instructions()["pending"]["next"]
    own = memory.read_instructions(1)["pending"]["next"]
    assert len(memory.read_instructions(1, own)["pending"]["rows"]) == 10
    listed = memory.list_episodes()["next"]
    for given in ({"version": 1, "cursor": cursor}, {"cursor": own},
                  {"cursor": listed}, {"cursor": "abc"},
                  {"cursor": "A" + cursor[1:]}):
        kind, told_of = _refused(memory.read_instructions, **given)
        assert kind == "invalid_argument" and "cursor" in told_of
    # Its digest is no secret, and what it holds is checked.
    for held, found in (([["episode", 40, 11]], 10), ([["episode", 40, 99]],
                                                      0),
                        ([["episode", -1, 1]], None), ([], None)):
        written = json.dumps(held, separators=(",", ":"))
        digest = cursors._digest(["read_instructions", None], written)
        forged = base64.urlsafe_b64encode(digest + written.encode()).decode()
        if found is None:
            assert _refused(memory.read_instructions, cursor=forged)[0] == \
                "invalid_argument"
        else:
            page = memory.read_instructions(cursor=forged)["pending"]
            assert (len(page["rows"]), page["next"]) == (found, None)


# How they are settled.

def test_an_edit_settles_what_it_keeps(agent, memory, database, log, three):
    """In its own transaction, and by the version that it made."""
    made = agent.call("edit_instructions", version=0, edits=added("One."),
                      settles=[three[0], three[2]]).held
    assert made == {"version": 1, "characters": 4, "limit": 8_000}
    assert _waiting(memory) == [three[1]]
    assert _held(database) == {three[0]: (False, 1), three[1]: (True, None),
                               three[2]: (False, 1)}
    assert log.lines == [("instructions_edited", {"version": 1,
                                                  "settled": 2})]


def test_without_an_edit_no_version_settles_it(agent, memory, database, log,
                                               three):
    """And no version is made; the one that is given is the current one."""
    memory.edit_instructions(0, added("One."))
    del log.lines[:]
    assert agent.call("edit_instructions", version=1, edits=[],
                      settles=[three[1]]).held == {
        "version": 1, "characters": 4, "limit": 8_000}
    assert _held(database)[three[1]] == (False, None)
    assert _waiting(memory) == [three[2], three[0]]
    assert log.lines == [("instructions_edited", {"version": 1,
                                                  "settled": 1})]
    for version in (0, 2, 10 ** 30):
        kind, told_of = _refused(memory.edit_instructions, version=version,
                                 edits=[], settles=[three[0]])
        assert kind == "version_conflict" and "which is 1" in told_of
    assert _waiting(memory) == [three[2], three[0]] and len(log.lines) == 1


def test_before_the_first_instructions_a_request_can_be_settled(memory,
                                                                database,
                                                                three):
    """Of version 0, which there is no row of: with no edit, and with edits
    that leave nothing."""
    assert memory.edit_instructions(0, [], [three[0]])["version"] == 0
    assert memory.edit_instructions(
        0, [*added("a"), {"find": "a", "replace": ""}], [three[1]])[
        "version"] == 0
    assert _held(database) == {three[0]: (False, None),
                               three[1]: (False, None),
                               three[2]: (True, None)}


def test_edits_that_change_nothing_settle_by_the_version_there_is(
        memory, database, log, three):
    """Which holds what is asked already."""
    memory.edit_instructions(0, added("One."))
    del log.lines[:]
    same = [{"find": "One.", "replace": "One."}]
    assert memory.edit_instructions(1, same, [three[0]])["version"] == 1
    assert _held(database)[three[0]] == (False, 1)
    assert log.lines == [("instructions_edited", {"version": 1,
                                                  "settled": 1})]


def test_what_settles_one_settles_every_one_of_its_event(memory, database,
                                                         log):
    """Named by any of them, one that is settled already among these; and
    none that the event has let go, or that another holds."""
    record(memory, *map(str, range(1, 8)))
    ids = [asked(database, message=message) for message in range(1, 8)]
    joined(database, *ids[:3], told(database))
    joined(database, *ids[4:6])
    memory.edit_instructions(0, [], [ids[0]])
    assert _waiting(memory) == [ids[6], ids[5], ids[3]]
    assert log.lines.pop() == ("instructions_edited", {"version": 0,
                                                       "settled": 3})
    # One told again since, which was left to wait, goes with the old ID.
    late = asked(database, message=7)
    joined(database, late, event="event:1")
    assert _waiting(memory) == [late, ids[6], ids[5], ids[3]]
    memory.edit_instructions(0, added("One."), [ids[1]])
    assert _waiting(memory) == [ids[6], ids[5], ids[3]]
    assert _held(database)[late] == (False, 1)
    assert _held(database)[ids[1]] == (False, None)
    assert log.lines.pop() == ("instructions_edited", {"version": 1,
                                                       "settled": 1})


# Sent twice.

def test_a_call_sent_twice_settles_once(agent, memory, database, log, three):
    """Known by its edits, as it is without settles; and what it settles is
    settled each time it is taken, so that the same edits sent with another
    request settle that one too."""
    given = {"version": 0, "edits": added("One."), "settles": [three[0]]}
    first, again = (agent.call("edit_instructions", **given).held
                    for _ in range(2))
    assert first == again and first["version"] == 1
    assert len(log.lines) == 1
    assert agent.call("edit_instructions", **{
        **given, "settles": [three[0], three[1]]}).held == first
    assert _held(database)[three[1]] == (False, 1)
    assert log.lines[1:] == [("instructions_edited", {"version": 1,
                                                      "settled": 1})]
    for _ in range(2):
        assert agent.call("edit_instructions", version=1, edits=[],
                          settles=[three[2]]).held["version"] == 1
    assert _waiting(memory) == [] and len(log.lines) == 3


@pytest.mark.parametrize("edits", [added("One."), []])
def test_one_call_sent_eight_times_at_once_settles_once(memory, agent,
                                                        database, log, three,
                                                        edits):
    given = {"version": 0, "edits": edits, "settles": three[:2]}
    made = at_once([lambda: agent.call("edit_instructions", **given).held]
                   * 8)
    version = 1 if edits else 0
    assert made == [{"version": version, "characters": 4 * version,
                      "limit": 8_000}] * 8
    assert log.lines == [("instructions_edited", {"version": version,
                                                  "settled": 2})]
    assert _waiting(memory) == [three[2]]


def test_settles_alone_is_not_the_restore_sent_again(memory, database, log,
                                                     three):
    """A version that restore wrote has no edits either."""
    memory.edit_instructions(0, added("One."))
    memory.edit_instructions(1, [{"find": "One", "replace": "Two"}])
    ended(database)
    assert restore(database, lambda: MADE, "instructions", 1) == (3, True)
    del log.lines[:]
    kind, told_of = _refused(memory.edit_instructions, version=1, edits=[],
                             settles=[three[0]])
    assert kind == "version_conflict" and "which is 3" in told_of
    assert log.lines == [] and len(_waiting(memory)) == 3
    assert memory.edit_instructions(3, [], [three[0]])["version"] == 3


# What is refused.

@pytest.mark.parametrize("wrong, kind", [
    ("episode:4", "unknown_record"), ("episode:99", "unknown_record"),
    (f"episode:{2 ** 63}", "unknown_record"), ("event:1",
                                               "invalid_argument"),
    ("3", "invalid_argument"), ("episode:0", "invalid_argument")])
@pytest.mark.parametrize("edits", [added("Two."), []])
def test_an_unknown_id_beside_a_good_one_changes_nothing(
        memory, database, log, three, wrong, kind, edits):
    """An episode that nobody left to wait is none, though it asks."""
    asked(database, waits=False)
    memory.edit_instructions(0, added("One."))
    del log.lines[:]
    before = memory.read_instructions()
    for settles, place in (([three[0], wrong], 1), ([wrong, three[0]], 0)):
        met, told_of = _refused(memory.edit_instructions, version=1,
                                edits=edits, settles=settles)
        assert met == kind and told_of.startswith(f"settles[{place}] is ")
        assert "read_instructions" in told_of
    assert memory.read_instructions() == before and log.lines == []


@pytest.mark.parametrize("version, edits, kind", [
    (1, [{"find": "Three", "replace": "x"}], "invalid_argument"),
    (1, added("a" * 8_000), "limit_reached"),
    (0, added("Two."), "version_conflict")])
def test_an_edit_that_is_refused_settles_nothing(memory, database, log,
                                                 three, version, edits,
                                                 kind):
    memory.edit_instructions(0, added("One."))
    del log.lines[:]
    assert _refused(memory.edit_instructions, version=version, edits=edits,
                    settles=three)[0] == kind
    assert len(_waiting(memory)) == 3 and log.lines == []


def test_with_neither_an_edit_nor_settles_it_is_refused(memory, log, three):
    for more in ({}, {"settles": []}):
        kind, told_of = _refused(memory.edit_instructions, version=0,
                                 edits=[], **more)
        assert kind == "invalid_argument" and "edits is empty" in told_of
    assert len(_waiting(memory)) == 3 and log.lines == []


def test_a_request_is_settled_beside_instructions_that_no_edit_may_change(
        memory, database, three):
    """Which hold a character that a later Python knew, and this one takes
    for one that shows nothing. Nothing of them is changed."""
    with database.writing() as unit:
        unit.connection.execute(
            "INSERT INTO instructions_versions (version, made_at, "
            "made_offset, made_by, text, edits) VALUES (1, "
            "'2026-12-07T10:15:00.000Z', 480, 'edit_instructions', "
            "'Say \u0378.', '[]')")
    assert _refused(memory.edit_instructions, version=1, edits=added("a")
                    )[0] == "invalid_argument"
    assert memory.edit_instructions(1, [], [three[0]])["version"] == 1
    assert _waiting(memory) == three[:0:-1]
