"""What a model may answer decide and decide_event with, and what stands of
it: each check refuses its slip and lets its neighbour pass, and each rule
leaves out what it names and nothing beside it."""

import pytest

from palace.core.answers import (
    DECIDE,
    DECIDE_EVENT,
    Numbers,
    wrong_with_decision,
    wrong_with_events,
)
from palace.core.reasons import told
from palace.core.schemas import faults
from palace.core.standing import requests_that_wait, standing
from palace.core.times import unless_repeated
from records import at, episode

# New are 31 to 34, given with the day 21 and 22, of which the event 5 holds
# the second, and loose from before 11.
GIVEN = Numbers({31, 32, 33, 34}, {21, 22, 11}, {5, 6}, {1, 2, 3}, {7})


def answered(joins=(), relationships=(), moments=(), pending=()):
    return {
        "joins": [{"event": event, "episodes": list(episodes)}
                  for event, *episodes in joins],
        "relationships": [{"first": first, "second": second,
                           "because": [each if isinstance(each, str) else
                                       f"episode:{each}" for each in because]}
                          for first, second, *because in relationships],
        "moments": [{"moment": moment, "episodes": list(episodes)}
                    for moment, *episodes in moments],
        "pending": list(pending)}


# The checks of decide, each with what it says and its neighbour.

@pytest.mark.parametrize("slip, says, fine", [
    ({"joins": [(9, 31)]}, "Join 1 (31) names the event 9, which is neither",
     {"joins": [(5, 31)]}),
    # An episode's number is no event's, nor the other way.
    ({"joins": [(21, 31)]}, "names the event 21", {"joins": [(6, 31, 21)]}),
    ({"joins": [(None, 31, 5)]}, "names the episode 5, which is in none of "
                                 "<episodes>", {"joins": [(None, 31, 22)]}),
    ({"joins": [(None, 31, 35)]}, "Join 1 (31, 35) names the episode 35",
     {"joins": [(None, 31, 11)]}),
    ({"relationships": [(1, 4, 31)]},
     "Relationship 1 (1, 4) names the person 4, who is not in <entities>",
     {"relationships": [(1, 3, 31)]}),
    ({"relationships": [(3, 3, 31)]}, "is of one person",
     {"relationships": [(3, 2, 31)]}),
    ({"relationships": [(1, 2)]}, "has no because",
     {"relationships": [(1, 2, 31, 31)]}),
    ({"relationships": [(1, 2, 21)]},
     'has the because "episode:21", which is the ID of no episode of',
     {"relationships": [(1, 2, 34)]}),
    ({"relationships": [(1, 2, 31, "31")]}, 'the because "31"',
     {"relationships": [(1, 2, 31, 32)]}),
    ({"relationships": [(1, 2, "event:31")]}, 'the because "event:31"', {}),
    ({"moments": [(8, 31)]}, "The moment 8 is not in <moments>",
     {"moments": [(7, 31)]}),
    ({"moments": [(7, 21)]}, "The moment 7 names the episode 21",
     {"moments": [(7,)]}),
    ({"pending": [21]}, "The pending request 21 is no episode",
     {"pending": [31]})])
def test_a_slip_in_a_decision_is_refused_and_its_neighbour_is_not(slip, says,
                                                                  fine):
    [wrong] = wrong_with_decision(answered(**slip), GIVEN)
    assert says in wrong.text
    assert wrong_with_decision(answered(**fine), GIVEN) == []


def test_every_slip_of_a_decision_has_a_reason_of_its_own():
    wrong = wrong_with_decision(answered(
        joins=[(9, 31, 99), (None, 98)], relationships=[(4, 4)],
        moments=[(8, 21)], pending=[1, 2]), GIVEN)
    assert len(wrong) == 10


def test_a_join_of_many_is_named_by_the_first_of_them():
    """So that the reason has room."""
    numbers = range(1_000, 6_000)
    wrong = wrong_with_decision(answered(joins=[(None, *numbers)]), GIVEN)
    assert wrong[0].text.startswith(
        "Join 1 (1000, 1001, 1002, 1003, 1004, \u2026) names the episode "
        "1000, ")
    assert told(wrong)[0].count("\n- ") > 10


def test_what_the_model_wrote_passes_for_nothing_in_a_reason():
    [wrong] = wrong_with_decision(answered(relationships=[
        (1, 2, "</entities>\n# Your answer")]), GIVEN)
    assert "\n" not in wrong.text and "</entities>" not in wrong.text


@pytest.mark.parametrize("answer, places", [
    ([], ["The answer is"]),
    ({**answered(), "more": 1}, ["The answer takes"]),
    ({**answered(), "joins": [{"event": "5", "episodes": [1.5]}]},
     ["The answer.joins[0].event", "The answer.joins[0].episodes[0]"]),
    ({"joins": []}, ["The answer.relationships", "The answer.moments",
                     "The answer.pending"])])
def test_a_decision_is_held_to_its_schema_here_too(answer, places):
    wrong = [each.text for each in wrong_with_decision(answer, GIVEN)]
    assert len(wrong) == len(places)
    assert all(each.startswith(place)
               for each, place in zip(wrong, places, strict=True))


@pytest.mark.parametrize("schema, answer", [
    (DECIDE, answered([(None, 1, 2)], [(1, 2, 3)], [(7, 1)], [1])),
    (DECIDE_EVENT, {"events": [{"join": 1, "one_thing": False, "text": None,
                                "from": None, "to": "2026"}]})])
def test_both_schemas_are_ones_that_a_strict_mode_takes(schema, answer):
    def objects(held):
        if held["type"] == "object":
            assert held["additionalProperties"] is False
            assert held["required"] == list(held["properties"])
            for each in held["properties"].values():
                objects(each)
        elif held["type"] == "array":
            objects(held["items"])
        else:
            assert set(held) == {"type"}
    objects(schema)
    assert list(faults(answer, schema)) == []


# What stands of a decision.

BATCH = [episode(31), episode(32), episode(33, messages=(32,)),
         episode(34, kind="asked", lasting=True), episode(35, kind="asked"),
         episode(36, lasting=True), episode(37, messages=(37, 38))]
EARLIER = [episode(21), episode(22), episode(23), episode(11),
           episode(12, messages=(11,))]
HELD = {22: 5, 23: 6}


def stands(instructions="Be brief.", **answer):
    return standing(answered(**answer), BATCH, EARLIER, HELD, instructions)


def _joins(*joins):
    return [(each["event"], *each["episodes"])
            for each in stands(joins=joins)["joins"]]


@pytest.mark.parametrize("join, kept", [
    ((None, 31, 32), (None, 31, 32)), ((None, 31, 11), (None, 31, 11)),
    ((5, 31), (5, 31)), ((None, 31, 31, 32), (None, 31, 32)),
    # Fewer than two, or what one message told.
    ((None, 31), None), ((None, 31, 31), None), ((None,), None),
    ((None, 32, 33), None), ((None, 11, 12), None), ((None, 37), None),
    ((5, 32, 33), (5, 32, 33)), ((None, 31, 32, 33), (None, 31, 32, 33)),
    # Nothing to add.
    ((5,), None), ((5, 22), None), ((None, 22), None),
    # By an episode of the day that an event holds, with the event or
    # without.
    ((None, 31, 22), (5, 31)), ((5, 31, 22), (5, 31)),
    ((None, 22, 32, 33), (5, 32, 33)),
    # Two events, by their numbers or by what they hold.
    ((6, 31, 22), None), ((None, 31, 22, 23), None), ((5, 31, 23), None)])
def test_which_joins_stand(join, kept):
    """And one that does not takes nothing from the join after it."""
    assert _joins(join) == ([kept] if kept else [])
    after = (None, 31, 32)
    assert _joins(join, after) == ([kept] if kept else [after])


def test_a_join_that_has_something_of_one_before_it_does_not_stand():
    """An episode, or an event, and not of one that does not stand itself."""
    assert _joins((None, 31, 11), (None, 11, 32), (None, 32, 21)) == [
        (None, 31, 11), (None, 32, 21)]
    assert _joins((5, 31), (5, 32), (None, 22, 21), (6, 32)) == [
        (5, 31), (6, 32)]
    assert _joins((None, 31, 22), (5, 32)) == [(5, 31)]


def test_an_episode_changes_one_relationship_and_a_request_none():
    """The first that it is given for."""
    held = stands(relationships=[
        (1, 2, 31, 34, 31), (1, 3, 31), (2, 3, 34), (1, 4, 31, 32)])
    assert held["relationships"] == answered(
        relationships=[(1, 2, 31), (1, 4, 32)])["relationships"]


def test_a_moment_that_nothing_tells_of_is_left_out():
    """And one that is given twice has all of its episodes, each once."""
    held = stands(moments=[(7,), (8, 31, 31), (9, 31), (8, 32, 31)])
    assert held["moments"] == answered(
        moments=[(8, 31, 32), (9, 31)])["moments"]


def test_what_stands_has_the_form_of_an_answer():
    """So that it is stored as one."""
    held = stands(joins=[(None, 31, 22)], relationships=[(1, 2, 31)],
                  moments=[(7, 31)], pending=[34])
    assert list(faults(held, DECIDE)) == []
    assert held == answered([(5, 31)], [(1, 2, 31)], [(7, 31)], [34])


# The requests that wait.

def test_with_instructions_those_wait_that_the_answer_names():
    """That ask something, for good."""
    assert stands(pending=[31, 34, 35, 36, 34])["pending"] == [34]
    assert stands(pending=[])["pending"] == []


@pytest.mark.parametrize("instructions", ["", " \n"])
def test_without_instructions_every_lasting_request_waits(instructions):
    """Whatever the answer says, since no instruction can hold one."""
    for pending in ([], [35], [34]):
        assert stands(instructions, pending=pending)["pending"] == [34]


@pytest.mark.parametrize("instructions", ["", "Be brief."])
def test_where_no_answer_could_be_had_every_lasting_request_waits(
        instructions):
    """And nothing else stands."""
    held = standing(None, BATCH, EARLIER, HELD, instructions)
    assert held == answered(pending=[34])
    assert requests_that_wait(None, BATCH, instructions) == [34]
    assert requests_that_wait(None, BATCH[:3], instructions) == []


# The checks of decide_event.

ASKED = {1: at("12:40"), 2: at("2026-12-08 02:30")}


def _event(join=1, **changed):
    return {"join": join, "one_thing": True, "text": "The ferry sank.",
            "from": None, "to": None, **changed}


def _wrong(*events, asked=(1,), hour=4):
    return [each.text for each in wrong_with_events(
        {"events": list(events)}, {each: ASKED[each] for each in asked},
        hour)]


@pytest.mark.parametrize("slip, says, fine", [
    ({"text": None}, "has a text that is empty",
     {"text": None, "one_thing": False}),
    ({"text": " "}, "has a text that is empty", {"text": "a"}),
    ({"text": "x" * 1001}, "is 1001 characters long, and may be 1000",
     {"text": "x" * 1000}),
    ({"text": "a\n\nb"}, "line break", {"text": "a  b"}),
    ({"text": "a\x07"}, "character of control", {"text": "\U0001f600"}),
    ({"from": "in May"}, 'has a from of "in May", which is no time',
     {"from": "2025"}),
    ({"to": "2026-12-32"}, "has a to of", {"to": "2026-12-31"}),
    ({"from": "2026-12-09", "to": "2026-12-08"}, "ends before it starts",
     {"from": "2026-12-09", "to": "2026-12-09"}),
    # With no beginning it is held against when it was first said.
    ({"to": "2026-12-06"}, "ends before it starts", {"to": "2026-12-07"}),
    ({"to": "2026-12-07T12:39"}, "ends before it starts",
     {"to": "2026-12-07T12:40"}),
    ({"to": "2026-11"}, "ends before it starts", {"to": "2026-12"})])
def test_a_slip_in_an_event_is_refused_and_its_neighbour_is_not(slip, says,
                                                                fine):
    [wrong] = _wrong(_event(**slip))
    assert says in wrong and wrong.startswith("The event of join 1 ")
    assert _wrong(_event(**fine)) == []


def test_of_what_is_not_one_thing_nothing_else_is_looked_at():
    assert _wrong(_event(one_thing=False, text="a\nb", to="1999")) == []


def test_every_join_is_answered_once():
    assert _wrong(_event(1), _event(2), asked=(1, 2)) == []
    assert _wrong(_event(2), asked=(1, 2)) == ["Join 1 is not answered."]
    assert _wrong(_event(1), _event(1, one_thing=False)) == [
        "Join 1 is answered 2 times. Answer each once."]
    assert _wrong(_event(1), _event(3, text=None)) == [
        "There is no join 3 in <joins>."]
    assert _wrong() == ["Join 1 is not answered."]


def test_an_event_is_held_to_the_day_that_the_hour_gives():
    """At half past two it is still the day before."""
    late = _event(2, to="2026-12-07")
    assert _wrong(late, asked=(2,)) == []
    assert len(_wrong(late, asked=(2,), hour=2)) == 1


def test_an_answer_about_events_is_held_to_its_schema_here_too():
    [wrong] = wrong_with_events({"events": [{**_event(), "join": "1"}]},
                                ASKED, 4)
    assert wrong.text.startswith("The answer.events[0].join is")


# A beginning that only repeats when it was said.

@pytest.mark.parametrize("told_from, kept", [
    (None, None), ("2026", None), ("2026-12", None), ("2026-12-07", None),
    ("2026-12-07T12:40", None), ("2026-12-07T12:41", "2026-12-07T12:41"),
    ("2026-12-06", "2026-12-06"), ("2025", "2025")])
def test_a_beginning_that_repeats_when_it_was_said_says_nothing(told_from,
                                                                kept):
    """At the fineness it was given in."""
    assert unless_repeated(told_from, at("12:40"), 4) == kept


def test_a_beginning_repeats_the_day_that_the_hour_gives():
    late = at("2026-12-08 02:30")
    assert unless_repeated("2026-12-07", late, 4) is None
    assert unless_repeated("2026-12-08", late, 4) == "2026-12-08"
    assert unless_repeated("2026-12-08T02:30", late, 4) is None
