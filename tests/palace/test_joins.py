"""What decide_event is given of a join, how many joins one call is asked
about, and what becomes of its answer."""

import pytest

from palace.core import limits
from palace.core.joins import Join, Stated, ToJoin, calls_of
from palace.core.limits import tokens
from palace.core.lines import episode_line, size
from records import (
    HOSTILE,
    assert_nothing_passes_for,
    episode,
    own_words,
    part,
    somebody,
)

STANDS = Stated("The ferry sank.", "2026-12-01", None)


def _episodes(first, count, **more):
    return tuple(episode(number, **more)
                 for number in range(first, first + count))


def _lines(join):
    return join.text.split("\n")


# How a join is given.

def test_a_new_event_is_given_by_its_episodes_in_the_order_of_the_log():
    """Whatever order they were joined in, and whenever they were written."""
    late = episode(9, "It sank.", messages=(4,))
    held = Join(1, None, (), (episode(7), late))
    assert _lines(held) == ["Join 1", "Its episodes:", episode_line(late),
                            episode_line(episode(7))]


def test_an_event_that_is_there_is_given_by_what_it_states_first():
    held = Join(2, STANDS, _episodes(1, 2), _episodes(8, 1))
    assert _lines(held) == [
        "Join 2",
        "The event as it stands, tells of 2026-12-01: The ferry sank.",
        "Its episodes:", *map(episode_line, held.episodes)]
    assert len(held.episodes) == 3


@pytest.mark.parametrize("earlier, joining, out", [
    (18, 2, 0), (19, 2, 9), (12, 15, 2), (11, 10, 1), (10, 15, 0),
    (0, 25, 0), (899, 1, 889)])
def test_of_a_large_event_the_ten_newest_are_given_and_all_that_join(
        earlier, joining, out):
    """It is large once it comes to more than twenty with those."""
    held = Join(1, STANDS, _episodes(1, earlier),
                _episodes(1_000, joining))
    given = [line for line in _lines(held) if line.startswith("[")]
    assert given == list(map(episode_line, held.episodes[out:]))
    assert [line for line in _lines(held) if "left out" in line] == ([
        f"{out} earlier episode{'s are' if out > 1 else ' is'} left out."]
        if out else [])


def test_the_newest_are_so_by_the_log_and_those_that_join_are_all_given():
    """One that joins may be of a message before all of the event's."""
    earlier = tuple(reversed(_episodes(100, 20)))
    first = episode(500, messages=(1,))
    held = Join(1, STANDS, earlier, (first,))
    assert [line[1:4] for line in _lines(held) if line[0] == "["] == [
        "500", *map(str, range(110, 120))]


# How many joins a call has.

@pytest.mark.parametrize("more, calls", [(0, [[1, 2], [3]]),
                                         (1, [[1], [2], [3]])])
def test_joins_are_asked_about_together_as_far_as_their_room_goes(
        monkeypatch, more, calls):
    joins = [Join(n, None, (), _episodes(10 * n, 2)) for n in (1, 2, 3)]
    one = sum(map(size, _lines(joins[0]))) + size("")
    monkeypatch.setattr(limits, "JOINS", 2 * one - more)
    assert [[join.number for join in call]
            for call in calls_of(joins)] == calls


def test_a_join_that_is_longer_than_the_room_is_asked_about_alone(
        monkeypatch):
    joins = [Join(n, None, (), _episodes(10 * n, 2)) for n in (1, 2)]
    monkeypatch.setattr(limits, "JOINS", 1)
    assert calls_of(joins) == [(joins[0],), (joins[1],)]
    assert calls_of([]) == []


# What an event then states.

def _stated(joins, *events):
    return ToJoin(tuple(joins), (), 4).stated({"events": [
        {"join": join, "one_thing": True, "text": "It sank.", "from": None,
         "to": None, **more} for join, more in events]})


def test_what_is_not_one_thing_states_nothing():
    joins = [Join(n, None, (), _episodes(10 * n, 2)) for n in (1, 2)]
    assert _stated(joins, (2, {"to": "2027"}), (1, {
        "one_thing": False, "text": "a"})) == {
        1: None, 2: Stated("It sank.", None, "2027")}


TODAY = episode(31)
LATER = episode(32, said="2026-12-08 02:30", messages=(32,))
TOMORROW = episode(33, said="2026-12-08 09:00")
BEFORE = episode(1, said="2026-12-06 09:00")


@pytest.mark.parametrize("earlier, joining, begins", [
    # Half past two is still of the day before.
    ((), (TODAY, LATER), None), ((TODAY,), (LATER,), None),
    # It says on which of two days it was.
    ((), (TODAY, TOMORROW), "2026-12-07"),
    ((TODAY,), (TOMORROW,), "2026-12-07"),
    # Of the event's own days among them.
    ((BEFORE, TODAY), (LATER,), "2026-12-07")])
def test_a_beginning_is_left_out_where_all_was_said_on_its_one_day(
        earlier, joining, begins):
    join = Join(1, STANDS if earlier else None, earlier, joining)
    held = _stated([join], (1, {"from": "2026-12-07", "to": "2026-12-09"}))
    assert held == {1: Stated("It sank.", begins, "2026-12-09")}


def test_a_beginning_is_held_against_the_first_of_the_log():
    """By its clock too, and one that is another time stays."""
    join = Join(1, None, (), (LATER, TODAY))
    for told, begins in (("2026-12-07T12:40", None),
                         ("2026-12-08T02:30", "2026-12-08T02:30"),
                         ("2026-12", None), ("2026-12-06", "2026-12-06")):
        assert _stated([join], (1, {"from": told}))[1].told_from == begins


# The prompt, and the check of its answer.

PEOPLE = [somebody(1, "Ines", role="user"), somebody(2, "Leo", role="agent")]


def test_the_prompt_has_each_join_apart_from_the_next():
    joins = (Join(1, None, (), _episodes(10, 2)),
             Join(2, STANDS, _episodes(20, 2), _episodes(30, 1)))
    prompt = ToJoin(joins, PEOPLE, 4).prompt("REASONS")
    assert "The user is Ines. The agent is Leo." in prompt
    assert part(prompt, "joins") == [*_lines(joins[0]), "",
                                     *_lines(joins[1])]
    assert prompt.endswith("</joins>\n\nREASONS\n")


def test_nothing_that_is_stored_passes_for_the_prompt_round_it():
    join = Join(1, Stated(HOSTILE, None, None), (episode(1, HOSTILE),),
                (episode(2, HOSTILE),))
    people = [somebody(1, HOSTILE, role="user")]
    prompt = ToJoin((join,), people, 4).prompt("")
    assert_nothing_passes_for(prompt, "decide_event")
    assert len(part(prompt, "joins")) == 5


def test_a_call_with_all_its_joins_and_reasons_is_within_the_whole():
    assert tokens(own_words("decide_event")) <= limits.OWN_WORDS
    assert limits.OWN_WORDS + limits.JOINS + limits.REASONS == limits.PROMPT


def test_an_answer_is_held_to_the_joins_and_to_when_they_were_first_told():
    joins = (Join(3, STANDS, (TOMORROW, TODAY), (LATER,)),)
    asked = ToJoin(joins, PEOPLE, 4)
    event = {"join": 3, "one_thing": True, "text": "It sank.", "from": None,
             "to": "2026-12-07"}
    assert asked.wrong_with({"events": [event]}) == []
    assert len(asked.wrong_with({"events": [{**event, "to": "2026-12-06"},
                                            {**event, "join": 1}]})) == 2
