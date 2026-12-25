"""read_moments and keep_moment: what is kept and when, a moment replaced and
sent twice, the thirty there may be, and the pages of both lists."""

import base64
import json
from datetime import UTC, datetime

import pytest

from palace.core import cursors, limits
from palace.core.failures import Failure
from palace.core.memory import Memory
from support import Uncommitted, at_once, record, told


def _kept(memory, *whats, **shared):
    """Keep a moment for each, and return their IDs."""
    return [memory.keep_moment(what, f"Why {what}", **shared)["moment_id"]
            for what in whats]


def _refused(call, **given):
    with pytest.raises(Failure) as failure:
        call(**given)
    return failure.value.kind, failure.value.message


def _pages(memory, id=None):
    pages = [memory.read_moments(id)]
    while pages[-1]["next"]:
        assert len(pages) < 20
        pages.append(memory.read_moments(id, pages[-1]["next"]))
    return pages


def _size(page):
    return len(json.dumps(page, ensure_ascii=False, separators=(",", ":")))


# What is kept.

def test_with_nothing_kept_the_page_is_empty(agent):
    assert agent.call("read_moments").held == {"rows": [], "next": None}


def test_a_moment_is_kept_and_read_as_it_was_given(agent, database, log):
    memory = Memory(database, lambda: 4, log, lambda: datetime(
        2026, 12, 24, 2, 30, 0, 123456, tzinfo=UTC))
    record(memory, "The harbour", time="2026-12-07T18:15:00.000+08:00")
    assert memory.keep_moment("Two\r\nlines", "\tWhy \"so\"") == {
        "moment_id": "moment:1", "version": 1, "count": 1, "limit": 30}
    # By the core's clock, at the offset of the newest message.
    assert agent.call("read_moments").held == {"rows": [{
        "id": "moment:1", "version": 1,
        "kept_at": "2026-12-24T10:30:00.123+08:00", "what": "Two\nlines",
        "note": "\tWhy \"so\"", "episodes": []}], "next": None}
    assert log.lines == [("moment_kept", {"moment": "moment:1",
                                          "version": 1})]


def test_when_it_is_kept_goes_by_the_message_that_came_last(database):
    """Whatever the times of the messages say, and in an empty log by UTC.
    The last message is kept with the moment."""
    memory = Memory(database, lambda: 4, clock=lambda: datetime(
        2026, 12, 24, 23, 0, tzinfo=UTC))
    _kept(memory, "First")
    record(memory, "a", time="2026-12-09T12:00:00-05:00")
    record(memory, "b", time="2026-12-07T12:00:00+05:30")
    _kept(memory, "Second")
    assert [row["kept_at"] for row in memory.read_moments()["rows"]] == [
        "2026-12-24T23:00:00.000+00:00", "2026-12-25T04:30:00.000+05:30"]
    with database.writing() as unit:
        assert [each.last_message for each in unit.moments()] == [None, 2]


@pytest.mark.parametrize("character", ["\x00", "\x1f", "\x7f", "\x9f", "\r"])
@pytest.mark.parametrize("name", ["what", "note"])
def test_a_control_character_is_refused(memory, name, character):
    given = {"what": "a", "note": "b", name: f"a{character}b"}
    kind, told = _refused(memory.keep_moment, **given)
    assert kind == "invalid_argument"
    assert told.startswith(f"{name} holds a control character")
    assert memory.read_moments()["rows"] == []


def test_a_moment_has_the_episodes_that_a_run_found_for_it(memory, database):
    """In the order of the log, and each version its own: one that takes its
    place has none until a run has looked for them."""
    record(memory, "a", "b")
    _kept(memory, "One", "Two")
    for message in (2, 1, 1):
        told(database, messages=(message,))
    with database.writing() as unit:
        unit.link_moment(1, 1, (1, 2))
        unit.link_moment(2, 1, (3,))

    def episodes(id=None):
        return [row["episodes"] for row in memory.read_moments(id)["rows"]]

    assert episodes() == [["episode:2", "episode:1"], ["episode:3"]]
    memory.keep_moment("One again", "Why", "moment:1")
    assert episodes() == [[], ["episode:3"]]
    assert episodes("moment:1") == [[], ["episode:2", "episode:1"]]


# Replaced.

def test_a_moment_replaced_is_its_next_version_and_keeps_its_place(memory,
                                                                   log):
    _kept(memory, "One", "Two", "Three")
    del log.lines[:]
    assert memory.keep_moment("Two again", "Better", "moment:2") == {
        "moment_id": "moment:2", "version": 2, "count": 3, "limit": 30}
    assert [(row["id"], row["version"], row["what"])
            for row in memory.read_moments()["rows"]] == [
        ("moment:1", 1, "One"), ("moment:2", 2, "Two again"),
        ("moment:3", 1, "Three")]
    assert [(row["version"], row["what"], row["note"])
            for row in memory.read_moments("moment:2")["rows"]] == [
        (2, "Two again", "Better"), (1, "Two", "Why Two")]
    assert log.lines == [("moment_replaced", {"moment": "moment:2",
                                              "version": 2})]


@pytest.mark.parametrize("replaces", ["moment:2", f"moment:{2 ** 63}",
                                      "moment:" + "9" * 5_000])
def test_an_unknown_moment_is_refused_before_the_rest_is_looked_at(
        memory, log, replaces):
    """Though the same words are kept already."""
    _kept(memory, "One")
    del log.lines[:]
    for given in ({"what": "One", "note": "Why One"},
                  {"what": "Two", "note": "b"}):
        kind, told = _refused(memory.keep_moment, **given, replaces=replaces)
        assert kind == "unknown_record" and "read_moments" in told
    assert _refused(memory.read_moments, id=replaces)[0] == "unknown_record"
    assert len(memory.read_moments()["rows"]) == 1 and log.lines == []


# Sent twice.

@pytest.mark.parametrize("replaces", [None, "moment:1"])
def test_a_moment_sent_twice_is_kept_once(agent, log, replaces):
    agent.call("keep_moment", what="One", note="Why")
    del log.lines[:]
    given = {"what": "Two", "note": "Why", **(
        {"replaces": replaces} if replaces else {})}
    first, again = (agent.call("keep_moment", **given).held
                    for _ in range(2))
    assert first == again == {
        "moment_id": replaces or "moment:2", "version": 2 if replaces else 1,
        "count": 1 if replaces else 2, "limit": 30}
    assert len(log.lines) == 1


@pytest.mark.parametrize("through", ["memory", "endpoint"])
@pytest.mark.parametrize("replaces", [None, "moment:1"])
def test_one_moment_sent_eight_times_at_once_is_kept_once(
        memory, agent, log, through, replaces):
    _kept(memory, "One")
    del log.lines[:]
    given = {"what": "Two", "note": "Why", **(
        {"replaces": replaces} if replaces else {})}
    ended = at_once([
        lambda: memory.keep_moment(**given) if through == "memory"
        else agent.call("keep_moment", **given).held] * 8)
    assert ended == [ended[0]] * 8 and ended[0]["count"] == (
        1 if replaces else 2)
    assert len(log.lines) == 1


def test_the_words_of_a_current_moment_return_that_moment(memory, log):
    """Another moment's too, and not those of a version that was replaced:
    those are kept again."""
    _kept(memory, "One", "Two")
    memory.keep_moment("Uno", "Why", "moment:1")
    del log.lines[:]
    assert memory.keep_moment("Two", "Why Two", "moment:1")[
        "moment_id"] == "moment:2"
    assert log.lines == []
    assert memory.keep_moment("Two", "Another why")["moment_id"] == "moment:3"
    assert memory.keep_moment("One", "Why One") == {
        "moment_id": "moment:4", "version": 1, "count": 4, "limit": 30}


# The limit.

def test_the_thirtieth_is_kept_and_the_next_refused_with_those_there_are(
        memory, log):
    whats = [f"Moment number {place}" for place in range(1, 31)]
    _kept(memory, *whats[:29])
    memory.keep_moment("Replaced\nin two lines", "It mattered\tmore",
                       "moment:7")
    assert memory.keep_moment(whats[29], "Why")["count"] == 30
    del log.lines[:]
    kind, told = _refused(memory.keep_moment, what="One more", note="Why")
    assert kind == "limit_reached"
    head, *listed = told.split("\n")
    assert "There are 30 moments" in head and "replaces" in head
    assert len(listed) == 30
    assert listed[0] == "moment:1: Moment number 1 (Why Moment number 1)"
    # As it is now, each on a line of its own whatever it holds.
    assert listed[6] == "moment:7: Replaced in two lines (It mattered more)"
    assert "Moment number 7" not in told
    assert log.lines == []
    # One of them may still be replaced, and one sent again is there.
    assert memory.keep_moment("One more", "Why", "moment:7") == {
        "moment_id": "moment:7", "version": 3, "count": 30, "limit": 30}
    assert memory.keep_moment(whats[29], "Why")["moment_id"] == "moment:30"


def test_two_at_once_for_the_last_place_are_one_kept_and_one_refused(memory):
    _kept(memory, *map(str, range(29)))
    ended = at_once([lambda what=what: memory.keep_moment(what, "Why")
                     for what in ("One", "Another")])
    [kept] = [each for each in ended if isinstance(each, dict)]
    [refused] = [each for each in ended if isinstance(each, Failure)]
    assert kept["count"] == 30 and refused.kind == "limit_reached"
    assert len(memory.read_moments()["rows"]) == 30


def test_the_longest_moments_fit_what_a_refusal_may_hold(memory):
    for place in range(30):
        memory.keep_moment(f"{place:02}" + '"' * 298, "\u2028" + '"' * 299)
    _, told = _refused(memory.keep_moment, what="a", note="b")
    assert len(told) < limits.RESULT and len(told.splitlines()) == 31


# The pages.

@pytest.mark.parametrize("character, least", [("a", 1), ('"', 2), ("\n", 2)])
def test_thirty_of_the_longest_moments_are_each_given_once(memory, character,
                                                           least):
    """Of quotes alone they pass what one result holds, and take two pages:
    each ends before the row that would pass the limit."""
    for place in range(30):
        memory.keep_moment(f"{place:02}" + character * 297 + ".",
                           character * 299 + ".")
    pages = _pages(memory)
    assert len(pages) == least
    for page in pages:
        assert _size(page) <= 32_000
        assert page["next"] is None or \
            _size(page) + _size(page["rows"][0]) > 31_800
    assert [row["id"] for page in pages for row in page["rows"]] == [
        f"moment:{place}" for place in range(1, 31)]


def test_a_moment_of_more_versions_than_a_page_holds(memory):
    """The newest first, and one written between two pages is not given."""
    _kept(memory, "Version 1", "Another moment")
    for version in range(2, 66):
        memory.keep_moment(f"Version {version}", "Why", "moment:1")
    pages = [memory.read_moments("moment:1")]
    memory.keep_moment("Late", "Why", "moment:1")
    while pages[-1]["next"]:
        pages.append(memory.read_moments("moment:1", pages[-1]["next"]))
    assert [len(page["rows"]) for page in pages] == [30, 30, 5]
    rows = [row for page in pages for row in page["rows"]]
    assert [row["version"] for row in rows] == list(range(65, 0, -1))
    assert [row["what"] for row in rows] == [
        f"Version {version}" for version in range(65, 0, -1)]
    assert {row["id"] for row in rows} == {"moment:1"}


def test_versions_that_just_fill_a_page_have_none_after_it(memory):
    _kept(memory, "1")
    for version in range(2, 31):
        memory.keep_moment(str(version), "Why", "moment:1")
    assert [len(page["rows"]) for page in _pages(memory, "moment:1")] == [30]


def test_a_moment_kept_between_two_pages_is_not_given(memory):
    for place in range(28):
        memory.keep_moment(f"{place:02}" + '"' * 298, '"' * 300)
    first = memory.read_moments()
    _kept(memory, "Late")
    second = memory.read_moments(cursor=first["next"])
    assert len(first["rows"]) + len(second["rows"]) == 28
    assert second["next"] is None


# The cursor.

def test_a_cursor_goes_on_with_its_own_list_alone(memory):
    for number in (1, 2):
        _kept(memory, f"Moment {number}")
        for version in range(2, 33):
            memory.keep_moment(f"{number}, {version}", "Why",
                               f"moment:{number}")
    record(memory, *["harbour"] * 31)
    cursor = memory.read_moments("moment:1")["next"]
    assert len(memory.read_moments("moment:1", cursor)["rows"]) == 2
    found = memory.search_text("harbour")["next"]
    for call, given in (
            (memory.read_moments, {"cursor": cursor}),
            (memory.read_moments, {"id": "moment:2", "cursor": cursor}),
            (memory.search_text, {"words": "harbour", "cursor": cursor}),
            (memory.read_moments, {"cursor": found}),
            (memory.read_moments, {"id": "moment:1", "cursor": found}),
            (memory.read_moments, {"id": "moment:1", "cursor": cursor[:-4]}),
            (memory.read_moments, {"id": "moment:1",
                                   "cursor": "A" + cursor[1:]})):
        kind, told = _refused(call, **given)
        assert kind == "invalid_argument" and "cursor" in told
        assert "search_text" not in told


@pytest.mark.parametrize("held, taken", [
    ([["moment", 1, 0]], True), ([["moment", 2 ** 63 - 1, 2 ** 63 - 1]], True),
    ([["message", 1, 0]], False), ([["moment", 1, 0], ["message", 1, 0]],
                                   False),
    ([["moment", 1, -1]], False), ([["moment", 1, 2 ** 63]], False), ([],
                                                                      False)])
def test_what_a_cursor_holds_is_checked_beside_its_digest(memory, held,
                                                          taken):
    """Its digest is no secret. One that is taken gives rows or none."""
    _kept(memory, "One")
    written = json.dumps(held, separators=(",", ":"))
    for id in (None, "moment:1"):
        digest = cursors._digest(["read_moments", id], written)
        forged = base64.urlsafe_b64encode(digest + written.encode()).decode()
        if taken:
            assert memory.read_moments(id, forged)["next"] is None
        else:
            assert _refused(memory.read_moments, id=id, cursor=forged)[0] == \
                "invalid_argument"


def test_the_log_is_told_of_a_moment_once_it_is_committed(
        memory, database, log, monkeypatch):
    """And not of one whose words were written and whose commit failed."""
    _kept(memory, "One")
    del log.lines[:]
    monkeypatch.setattr(database, "_connection",
                        Uncommitted(database._connection))
    for given in ({}, {"replaces": "moment:1"}):
        kind, told = _refused(memory.keep_moment, what="Two", note="Why",
                              **given)
        assert kind == "storage_unavailable" and "Nothing was kept" in told
    monkeypatch.undo()
    assert log.lines == []
    [row] = memory.read_moments()["rows"]
    assert (row["what"], row["version"]) == ("One", 1)


def test_a_write_that_cannot_be_made_says_so_and_logs_nothing(
        memory, database, log):
    pages = database._connection.execute("PRAGMA page_count").fetchone()[0]
    _kept(memory, "One")
    del log.lines[:]
    database._connection.execute(f"PRAGMA max_page_count = {pages}")
    for place in range(100):
        try:
            memory.keep_moment(f"{place}" + "a" * 290, "b" * 300,
                               "moment:1")
        except Failure as failure:
            assert (failure.kind, failure.reason) == ("storage_unavailable",
                                                      "disk_full")
            assert "Nothing was kept" in failure.message
            break
    else:
        pytest.fail("the disk was never full")
    assert len(log.lines) == place
    # What was kept before it is still there.
    assert memory.read_moments("moment:1")["rows"][0]["version"] == place + 1
