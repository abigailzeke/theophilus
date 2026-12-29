"""What a model may answer extract with, what is asked for again and what then,
and what is stored of an answer that is taken. Each check refuses its slip and
lets its neighbour pass."""

import json
import re

import pytest

from palace.core import limits
from palace.core.answers import EXTRACT, wrong_with
from palace.core.failures import Failure
from palace.core.limits import tokens
from palace.core.reasons import Reason, told
from palace.core.running import Running
from palace.core.schemas import faults
from palace.ports.db import DayStart, Entity, Person, Profile
from palace.ports.provider import (
    AnswerCutOff,
    DeadlinePassed,
    ModelUnavailable,
    RefusedByModel,
    RequestInvalid,
)
from runs import (
    NOTHING,
    Model,
    answered,
    each_told,
    new,
    nothing_joined,
    told_in,
    unless,
)
from support import person
from test_given import _message

PEOPLE = [Person(Entity(1, "user", "Ines", (), 1, Profile("The user.")),
                 None),
          Person(Entity(2, "agent", "Leo", (), 1, Profile("The agent.")),
                 None),
          Person(Entity(3, None, "Mara Lund", ("M.",), 1,
                        Profile("A friend.")), None)]

# Two messages of the user's on 7 December and one of the agent's.
MESSAGES = [_message(11, "a"), _message(12, "b"),
            _message(13, "c", "Leo", "agent")]


def wrong(answer, numbers=(1, 2, 3), messages=MESSAGES, hour=4):
    return [each.text for each in wrong_with(answer, messages, set(numbers),
                                             PEOPLE, hour)]


# The checks, each with what it says and its neighbour.

@pytest.mark.parametrize("slip, says, fine", [
    ({"text": " "}, "has a text that is empty", {"text": "a"}),
    ({"text": "x" * 501}, "is 501 characters long, and may be 500 at most",
     {"text": "x" * 500}),
    ({"text": "a\nb"}, "line break", {"text": "a  b"}),
    ({"text": "a\u2028b"}, "line break", {"text": "a\u200bb"}),
    ({"text": "a\x07"}, "line break", {"text": "\U0001f600"}),
    ({"entities": [1, 9]}, "names the entity 9", {"entities": [1, 3]}),
    ({"new_entities": ["Dan"]}, 'names "Dan" in its new_entities', {}),
    ({"mentions": [" "]}, "a mention", {"mentions": ["Rex"]}),
    ({"mentions": ["x" * 201]}, "is 201 characters long",
     {"mentions": ["x" * 200]}),
    ({"mentions": ["a\tb"]}, "line break", {"mentions": ["Mara Lund"]}),
    ({"entities": [1, 2, 3], "mentions": [f"m{n}" for n in range(10)]},
     "names 13 people and mentions, and may name 12 at most. Keep the 12 "
     "that it is most about",
     {"entities": [1, 2, 3, 3], "mentions": [
         *(f"m{n}" for n in range(9)), "M1"]}),
    ({"mentions": ["Rex"], "things": [{"name": "Max", "what": "a dog"}]},
     'has "Max" in its things, which is not among its mentions',
     {"mentions": ["Rex"], "things": [{"name": "rex", "what": "a dog"}]}),
    # A person is no thing.
    ({"new_entities": [], "things": [{"name": "Ines", "what": "a user"}]},
     'has "Ines" in its things', {"things": []}),
    ({"mentions": ["Rex"], "things": [{"name": "Rex", "what": "a dog"},
                                      {"name": "REX", "what": "a pup"}]},
     'has "REX" in its things twice',
     {"mentions": ["Rex", "Max"], "things": [
         {"name": "Rex", "what": "a dog"}, {"name": "Max", "what": "a dog"}]}),
    ({"mentions": ["Rex"], "things": [{"name": "Rex", "what": " "}]},
     'has in its things, for "Rex", a what that is empty',
     {"mentions": ["REX", "rex"], "things": [{"name": "Rex", "what": "a"}]}),
    ({"mentions": ["Rex"], "things": [{"name": "Rex", "what": "x" * 101}]},
     "is 101 characters long, and may be 100 at most",
     {"mentions": ["Rex"], "things": [{"name": "Rex", "what": "x" * 100}]}),
    ({"mentions": ["Rex"], "things": [{"name": "Rex", "what": "a\ndog"}]},
     "line break",
     {"mentions": ["Rex"], "things": [{"name": "Rex", "what": "a  dog"}]}),
    ({"mentions": ["Rex"], "things": [{"name": "Rex", "what": "a\x07"}]},
     "line break", {"mentions": ["Rex"], "things": []}),
    ({"subjects": [3]}, "has the subject 3",
     {"entities": [1, 3], "subjects": [3]}),
    ({"named_subjects": ["Rex"]}, 'has the subject "Rex"',
     {"mentions": ["REX"], "named_subjects": ["Rex"], "subjects": []}),
    ({"subjects": []}, "has no subject", {}),
    ({"messages": []}, "comes from no message", {"messages": [11, 12]}),
    ({"messages": [10]}, "comes from message 10", {"messages": [12]}),
    ({"messages": [11, 13]}, "two senders", {"messages": [12, 11]}),
    ({"said_by": "agent"}, "is said by the agent, and its messages are the "
                           "user's", {"messages": [13], "said_by": "agent"}),
    ({"from": "yesterday"}, "no time in one of the four forms",
     {"from": "2025"}),
    ({"from": "2026-02-30"}, "no time", {"from": "2026-02-28"}),
    ({"from": "2026-12-07T24:00"}, "no time", {"from": "2026-12-07T23:59"}),
    ({"from": "0001-01-01"}, "no time", {"from": "0001-01-02"}),
    ({"to": "2026-13"}, "no time", {"to": "2027-01"}),
    ({"from": "2026-12-09", "to": "2026-12-08"}, "ends before it starts",
     {"from": "2026-12-09", "to": "2026-12-09"}),
    ({"from": "2026-12-09T10:00", "to": "2026-12-09T09:59"},
     "ends before it starts", {"from": "2026-12-09T10:00",
                               "to": "2026-12-09"}),
    ({"from": "2026-12", "to": "2025"}, "ends before it starts",
     {"from": "2026-12", "to": "2026"}),
    # With no beginning it is held against its message's own time.
    ({"to": "2026-12-06"}, "ends before it starts", {"to": "2026-12-07"}),
    ({"to": "2026-12-07T12:39"}, "ends before it starts",
     {"to": "2026-12-07T12:40"}),
    ({"to": "2026-11"}, "ends before it starts", {"to": "2026-12"})])
def test_a_slip_in_an_episode_is_refused_and_its_neighbour_is_not(slip, says,
                                                                  fine):
    [said] = wrong(answered({**told_in(11), **slip}))
    assert says in said and said.startswith("Episode 1, ")
    assert wrong(answered({**told_in(11), **fine})) == []


@pytest.mark.parametrize("slip, says, fine", [
    (new(" "), "has a name that is empty", new("Dan")),
    (new("x" * 201), "is 201 characters long", new("x" * 200)),
    (new("a\nb"), "line break", new("a b")),
    (new("Dan", ""), "has another name that is empty", new("Dan", "D.")),
    (new("Dan", "x" * 201), "another name", new("Dan", "x" * 200)),
    (new("Dan", line=" "), "has a line that is empty", new("Dan", line="a")),
    (new("Dan", line="x" * 201), "is 201 characters long",
     new("Dan", line="x" * 200)),
    (new("mara  LUND"), "[3] Mara Lund, also M.: A friend.",
     new("Mara Lunde")),
    (new("m."), "the name of one that is known already", new("M")),
    # A party is named by its messages alone, and others may have its name.
    (new("mara lund"), "number", new("Ines"))])
def test_a_slip_in_a_new_person_is_refused_and_its_neighbour_is_not(
        slip, says, fine):
    for given, count in ((slip, 1), (fine, 0)):
        found = wrong(answered(told_in(11, new_entities=[given["name"]]),
                               people=[given]))
        assert len(found) == count, found
        assert all(says in each and each.startswith("New entity 1, ")
                   for each in found)


def test_a_new_person_is_given_once_and_named_by_an_episode():
    episode = told_in(11, new_entities=["DAN"], named_subjects=["dan"],
                      subjects=[])
    assert wrong(answered(episode, people=[new("Dan")])) == []
    [said] = wrong(answered(episode, people=[new("Dan"), new("dan")]))
    assert 'New entity 2, "dan", is given twice.' == said
    [said] = wrong(answered(told_in(11), people=[new("Dan")]))
    assert said == 'New entity 1, "Dan", is named by no episode.'


def test_a_name_is_a_person_in_one_episode_and_a_mention_in_the_next():
    """And in one episode it is one of the two."""
    first = told_in(11, new_entities=["Dan"], named_subjects=["Dan"])
    second = told_in(12, mentions=["Dan"], named_subjects=["Dan"])
    assert wrong(answered(first, second, people=[new("Dan")])) == []
    [said] = wrong(answered({**first, "mentions": ["dan"]},
                            people=[new("Dan")]))
    assert "both as a new entity and as a mention" in said


def test_an_answer_may_say_what_a_thing_is_in_two_of_its_episodes():
    """Each of which is then kept with what it says."""
    assert wrong(answered(*(told_in(
        number, mentions=["Rex"], things=[{"name": "Rex", "what": what}])
        for number, what in ((11, "a pup"), (12, "a dog"))))) == []


def test_a_thing_that_is_wrong_in_two_ways_is_told_both():
    said = wrong(answered(told_in(11, things=[{"name": "Rex", "what": ""}])))
    assert len(said) == 2


def test_the_time_of_an_episode_is_that_of_the_first_of_its_messages():
    """In the log, in whatever order they are given."""
    later = MESSAGES[1].__class__(**{**MESSAGES[1].__dict__, "time": MESSAGES[
        1].time.replace(day=9)})
    assert wrong(answered(told_in([12, 11], to="2026-12-07")),
                 messages=[MESSAGES[0], later]) == []


def test_a_day_is_that_of_the_hour_it_starts_at():
    """Of a message at half past two, the day before is today."""
    late = [_message(11, "a")]
    late[0] = late[0].__class__(**{**late[0].__dict__, "time": late[
        0].time.replace(hour=2, minute=30)})
    assert wrong(answered(told_in(11, to="2026-12-06")), messages=late) == []
    assert wrong(answered(told_in(11, to="2026-12-06")), messages=late,
                 hour=2)


@pytest.mark.parametrize("answer, places", [
    ([], ["The answer"]), ({}, ["The answer.new_entities",
                                "The answer.episodes"]),
    ({**NOTHING, "more": 1}, ["The answer takes"]),
    (answered(told_in(11, kind="thought", lasting=1)),
     ["The answer.episodes[0].kind", "The answer.episodes[0].lasting"]),
    (answered(told_in(11, entities=[1.0])),
     ["The answer.episodes[0].entities[0]"]),
    (answered(told_in(11, entities=[float("nan"), True])),
     ["The answer.episodes[0].entities[0]",
      "The answer.episodes[0].entities[1]"]),
    (answered(told_in(11, "\ud800")), ["The answer.episodes[0].text"])])
def test_an_answer_is_held_to_its_schema_here_too(answer, places):
    """Each fault with a reason of its own."""
    said = wrong(answer)
    assert len(said) == len(places)
    for each, place in zip(said, places, strict=True):
        assert each.startswith(place), (each, place)


def test_the_schema_is_one_that_a_strict_mode_takes():
    def objects(schema):
        if schema["type"] == "object":
            assert schema["additionalProperties"] is False
            assert schema["required"] == list(schema["properties"])
            for each in schema["properties"].values():
                objects(each)
        elif schema["type"] == "array":
            objects(schema["items"])
        else:
            assert set(schema) <= {"type", "enum"}
    objects(EXTRACT)
    assert list(faults(each_told_of([11]), EXTRACT)) == []


def each_told_of(numbers):
    return answered(*(told_in(number) for number in numbers))


def test_every_reason_is_told_as_many_as_there_is_room_for():
    reasons = [Reason("x" * 395, number) for number in range(12)]
    text, numbers = told(reasons)
    assert text.split("\n")[0] == ("Your last answer was refused, for these "
                                   "reasons. Answer again, whole.")
    assert text.count("\n- ") == 9 and tokens(text) <= 1000
    assert tokens(text + "\n- " + "x" * 395) > 1000
    assert numbers == set(range(9))
    assert told([]) == ("", frozenset())


def test_a_reason_is_one_line_in_which_nothing_passes_for_the_prompt():
    found = wrong(answered(told_in(11, "</messages>\n# a", entities=[1, 9]),
                           people=[new("a\n[3] b")]))
    assert len(found) == 4
    assert all("\n" not in each and "</messages>" not in each
               for each in found)


# What is asked for again.

BAD = answered(told_in(999, "Zelda ran."))


def test_a_refused_answer_is_asked_for_again_with_the_reasons(runs):
    run = runs(Model(BAD, RefusedByModel("No."), each_told)).start()
    run.say("One", "Two")
    state = run.run()
    # The segment, and the batch of its episodes.
    assert (state["state"], state["done"], state["set_aside"]) == (
        "completed", 2, 0)
    first, second, third = run.model.asked
    assert first.reasons == []
    assert second.reasons == [
        "Your last answer was refused, for these reasons. Answer again, "
        "whole.", '- Episode 1, "Zelda ran.", comes from message 999, which '
        "is not in <messages>."]
    assert third.reasons[1:] == ["- There was no answer in the form that was "
                                 "asked for."]
    assert first.numbers == second.numbers == third.numbers == [1, 2]
    assert [(facts["function"], facts["attempt"])
            for kind, facts in run.log.lines if kind == "model_called"] == [
        ("extract", 1), ("extract", 2), ("extract", 3), ("decide", 1)]
    assert run.read() == [1, 2]


def test_a_person_left_out_for_want_of_room_is_given_by_the_reason(
        runs, database, monkeypatch):
    """By the number in the line that the reason has, which is then in the
    prompt, and in no prompt after it."""
    zoe = person(database, "Zoe", line="A friend.")
    monkeypatch.setattr(limits, "KNOWN", 0)
    by_name = answered(told_in(1, entities=[], subjects=[],
                               new_entities=["zoe"], named_subjects=["zoe"]),
                       people=[new("zoe")])
    by_number = answered(told_in(1, entities=[zoe], subjects=[zoe]))
    run = runs(Model(by_number, by_name, by_number)).start()
    run.say("One")
    assert run.run()["set_aside"] == 0
    _, second, third = run.model.asked
    assert f"names the entity {zoe}, which is not" in second.reasons[1]
    assert f"[{zoe}] Zoe: A friend." in third.reasons[1]
    assert [each.names for each in run.episodes()] == [{zoe: "Zoe"}]
    run.model.answers.extend([by_name, BAD, by_number])
    run.say("Two")
    assert run.run()["set_aside"] == 1


def test_a_segment_refused_three_times_is_halved_down_to_one_message(runs):
    """At its middle, the first half to its end before the second, each tried
    once and told no reasons."""
    def reads(asked):
        return BAD if 3 in asked.numbers else each_told(asked)

    run = runs(Model(otherwise=reads)).start()
    run.say(*"abcde")
    state = run.run()
    assert [each.numbers for each in run.model.asked] == [
        [1, 2, 3, 4, 5]] * 3 + [[1, 2], [3, 4, 5], [3], [4, 5]]
    assert [bool(each.reasons) for each in run.model.asked] == [
        False, True, True, False, False, False, False]
    assert (state["state"], state["set_aside"], state["done"],
            state["total"]) == ("completed", 1, 4, 4)
    assert run.read() == [1, 2, 4, 5]
    assert ("messages_set_aside", {"count": 1}) in run.log.lines


def test_a_first_half_that_is_refused_is_tried_once_too(runs):
    def reads(asked):
        return BAD if 1 in asked.numbers else each_told(asked)

    run = runs(Model(otherwise=reads)).start()
    run.say(*"abcde")
    run.run()
    assert [each.numbers for each in run.model.asked[3:]] == [
        [1, 2], [1], [2], [3, 4, 5]]


LONG_ANSWER = answered(*[told_in(1, "x" * 400)] * 100)


def test_an_answer_that_is_too_long_is_not_asked_for_again(runs):
    """Whatever else is wrong with it: its segment is halved at once, and a
    message whose answer is too long by itself is set aside at once."""
    long = answered(*LONG_ANSWER["episodes"], told_in(999))
    run = runs(Model(long, each_told, long)).start()
    run.say("a", "b")
    state = run.run()
    assert [each.numbers for each in run.model.asked] == [[1, 2], [1], [2]]
    assert (state["set_aside"], run.read()) == (1, [1])
    run.model.answers.extend([each_told, LONG_ANSWER])
    run.model.otherwise = each_told
    run.say("c")
    assert run.run()["set_aside"] == 0


LATE = DeadlinePassed("The call was ended at its deadline.")


def test_a_segment_that_took_too_long_is_halved_and_not_asked_for_again(
        runs):
    """As one whose answer is too long is: at once, whichever attempt it was,
    and with no wait. What is stored of the halves is there for good."""
    def reads(asked):
        return LATE if len(asked.numbers) > 2 else each_told(asked)

    run = runs(Model(BAD, otherwise=reads)).start()
    run.say(*"abcde")
    state = run.run()
    assert [each.numbers for each in run.model.asked] == [
        [1, 2, 3, 4, 5], [1, 2, 3, 4, 5], [1, 2], [3, 4, 5], [3], [4, 5]]
    assert run.waits.asked == []
    assert (state["state"], state["done"], state["total"],
            state["set_aside"]) == ("completed", 4, 4, 0)
    assert run.read() == [1, 2, 3, 4, 5]
    # The call was sent, and the log says so.
    assert [facts["function"] for kind, facts in run.log.lines
            if kind == "model_called"] == ["extract"] * 6 + ["decide"]


CUT_OFF = AnswerCutOff("The model's answer was cut off for its length.")


def test_a_segment_whose_answer_was_cut_off_is_halved_as_a_late_one_is(runs):
    """At once, and never asked for again whole. A message alone whose answer
    is cut off is one that the model answered: it is set aside, is tried once
    more, and is no sign of a provider that hangs."""
    def reads(asked):
        return CUT_OFF if len(asked.numbers) > 2 or 5 in asked.numbers \
            else each_told(asked)

    run = runs(Model(otherwise=reads)).start()
    run.say(*"abcde")
    state = run.run()
    assert [each.numbers for each in run.model.asked] == [
        [1, 2, 3, 4, 5], [1, 2], [3, 4, 5], [3], [4, 5], [4], [5]]
    assert run.waits.asked == []
    assert (state["state"], state["set_aside"]) == ("completed", 1)
    assert run.run()["state"] == "completed"
    with pytest.raises(Failure, match="nothing left to"):
        run.ask()
    run.model.otherwise = CUT_OFF
    run.say(*"abcd")
    assert run.run()["failure"]["kind"] == "output_refused"


INVALID = RequestInvalid("The provider refused the request as not valid.")


def test_a_request_that_is_not_valid_keeps_nothing_behind_it_from_being_read(
        runs, database):
    """Its segment is halved down to the one message that it is about, each
    half asked about once, and where it is not taken once more beside the
    people alone, if anything else stands there, and once beside their names;
    and the first request alone is made again after the waits.
    The message was tried, since others were answered: it is tried once more,
    and then with another model alone."""
    run = runs(Model(otherwise=unless("quagga", INVALID, each_told))).start()
    run.say("a", "b", "quagga", "d", "e", "c" * 7520)
    state = run.run()
    assert [each.numbers for each in run.model.asked] == [
        [1, 2, 3, 4, 5]] * 5 + [
        [1, 2], *[[3, 4, 5]] * 3, *[[3]] * 3, [4, 5], [6]]
    assert run.waits.asked == [10, 60, 300]
    assert (state["state"], state["set_aside"]) == ("completed", 1)
    assert run.read() == [1, 2, 4, 5, 6]
    assert aside(database) == [(3, None, None, 1, None)]
    assert [each["function"] for kind, each in run.log.lines
            if kind == "model_called"] == ["extract"] * 14 + ["decide"]
    run.say("d")
    assert run.run()["state"] == "completed" and 7 in run.read()
    assert aside(database) == [(3, None, None, 2, None)]
    with pytest.raises(Failure, match="nothing left to"):
        run.ask()


def test_the_only_message_whose_request_is_not_valid_is_due_at_every_run(
        runs, database):
    """Since nobody can tell whether it or the provider is why, where the run
    had no answer. That it is late uses up no try."""
    run = runs(Model(otherwise=INVALID)).start()
    run.say("a")
    for _ in range(2):
        assert run.run()["state"] == "completed"
        assert aside(database) == [(1, None, None, 0, None)]
    # Four times, for the waits, and with the name alone of who is known.
    assert [each.numbers for each in run.model.asked] == [[1]] * 10
    run.model.otherwise = each_told
    assert run.run()["state"] == "completed" and run.read() == [1]


def test_a_part_whose_request_is_not_valid_is_set_aside_by_itself(runs,
                                                                  database):
    run = runs(Model(otherwise=unless("quagga", INVALID, each_told))).start()
    run.say("x" * 9_000 + "quagga" + "x" * 51_000, "a")
    assert run.run()["set_aside"] == 1
    assert aside(database) == [(1, 2, 1880, 1, None)]
    assert run.read() == [*[1] * 7, 2]


def test_what_three_in_a_row_came_to_is_told_of_as_it_was(runs):
    run = runs(Model(otherwise=INVALID)).start()
    run.model.answers.extend([LATE] * 4)
    run.say(*"abcd")
    assert run.run()["failure"]["message"] == (
        "The provider did not answer in time, or took what it was asked for "
        "a request that is not valid, 3 times in a row.")
    assert [each.numbers for each in run.model.asked] == [
        [1, 2, 3, 4], [1, 2], [1], [2], *[[3, 4]] * 6, *[[3]] * 3]


def test_a_message_that_reaches_the_deadline_by_itself_is_due_at_every_run(
        runs, database):
    """It holds up nothing behind it, and costs one call a run, however often
    that comes to nothing. Once the model answers, an answer that is refused
    counts as it does for any message."""
    slow = {2}

    def reads(asked):
        return LATE if slow & {*asked.numbers} else each_told(asked)

    run = runs(Model(otherwise=reads)).start()
    run.say(*"abc")
    state = run.run()
    assert [each.numbers for each in run.model.asked] == [
        [1, 2, 3], [1], [2, 3], [2], [3]]
    assert (state["state"], state["set_aside"]) == ("completed", 1)
    assert aside(database) == [(2, None, None, 0, None)]

    def asked(*said, model=None):
        before = len(run.model.asked)
        if model:
            run.choices.change_settings({"model": model})
        run.say(*said)
        assert run.run()["state"] == "completed"
        return [each.numbers for each in run.model.asked[before:]]

    # Whether there is anything new or not, which then comes first, and with
    # the same model.
    assert asked("d") == [[4], [2]]
    assert asked() == [[2]] and asked() == [[2]]
    assert asked(model="large") == [[2]]
    assert aside(database) == [(2, None, None, 0, None)]
    run.model.answers.append(BAD)
    assert asked() == [[2]]
    assert aside(database) == [(2, None, None, 1, "large")]
    run.model.answers.append(BAD)
    assert asked() == [[2]]
    with pytest.raises(Failure, match="nothing left to"):
        run.ask()
    # A change of model that comes to no answer is not used up by it.
    assert asked(model="small-2") == [[2]] and asked() == [[2]]
    assert aside(database) == [(2, None, None, 2, "large")]
    # Nor by a change back to the one that did answer.
    assert asked(model="large") == [[2]] and asked() == [[2]]
    slow.clear()
    assert asked() == [[2]]
    assert aside(database) == [] and run.read() == [1, 2, 3, 4]


def slow_ones(runs, slow, *said, **more):
    """A run that has completed, each of whose messages in slow came to its
    deadline and is late, with what stops being slow taken out of the set; and
    what each run after it asks about: with these new messages, how it ends
    and the messages of each call."""
    def reads(asked):
        return LATE if slow & {*asked.numbers} else each_told(asked)

    run = runs(Model(otherwise=reads), **more).start()
    run.say(*said)
    assert run.run()["state"] == "completed"

    def asked(*said):
        before = len(run.model.asked)
        run.say(*said)
        state = run.run()
        return (state["failure"] or state)[
            "kind" if state["failure"] else "state"], [
            each.numbers for each in run.model.asked[before:]]

    return run, asked


def test_a_run_asks_about_what_is_late_until_three_in_a_row_come_to_nothing(
        runs):
    """And then goes on to what comes after, where anything of it was
    answered. The rest is the next run's, and is asked about in turn, what was
    tried longest ago first, so that seven runs try all twenty."""
    slow = {*range(2, 42, 2)}
    run, asked = slow_ones(runs, slow, *["a"] * 40)
    tried = []
    for number in range(41, 48):
        ended, (new, *late) = asked("b")
        assert (ended, new, len(late)) == ("completed", [number], 3)
        tried += [message for [message] in late]
    assert tried == [*sorted(slow), 2]
    assert run.model.decided[-1].episodes == [27]
    # One that is answered between them begins the count anew.
    slow -= {8}
    assert asked("b") == ("completed", [[48], [4], [6], [8], [10], [12],
                                        [14]])
    slow.clear()
    assert asked() == ("completed", [[number] for number in (
        16, 18, 20, 22, 24, 26, 28, 30, 32, 34, 36, 38, 40, 2, 4, 6, 10, 12,
        14)])
    assert run.read() == [*range(1, 49)]


def test_a_run_that_is_answered_nothing_asks_about_three_and_the_next_goes_on(
        runs):
    """With the three that were tried longest ago, whichever those before it
    were. A run of which none is new completes over them, since nothing is lost
    by it, and one of which any is fails."""
    slow = {*range(2, 12, 2)}
    run, asked = slow_ones(runs, slow, *["a"] * 10)
    for late in ([2, 4, 6], [8, 10, 2], [4, 6, 8]):
        assert asked() == ("completed", [[each] for each in late])
    # What is new, and late, is among the three in a row, and comes first.
    slow |= {11, 12}
    assert asked("b") == ("provider_unavailable", [[11], [10], [2]])
    # Three that are new end a run that was answered.
    slow |= {13, 14, 15}
    run.say("c" * 7520)
    run.say("d" * 7520, "e" * 7520, "f" * 7520)
    slow.discard(12)
    assert asked() == ("provider_unavailable", [[12], [13], [14], [15]])
    slow.clear()
    assert asked()[0] == "completed" and run.read() == [*range(1, 16)]


def test_a_call_about_what_is_late_is_told_of_as_it_is_made(runs):
    """Since the run may leave it: so all that was said to be needed was made,
    once the run has ended."""
    run, _ = slow_ones(runs, {2, 4, 6, 8, 10}, *["a"] * 10)
    given, totals = {}, []

    def told(answer):
        def seen(asked):
            given.update(run.ask())
            totals.append(run.status(given)["total"])
            return answer
        return seen

    run.say("b", "c" * 7520)
    run.model.answers.extend(map(told, [NOTHING, NOTHING, *[LATE] * 3]))
    state = run.run()
    assert totals == [2, 2, 3, 4, 5]
    assert (state["state"], state["done"], state["total"]) == (
        "completed", 5, 5)


@pytest.mark.parametrize("stopped_in", [2, 3, "decide"])
def test_what_a_run_leaves_of_the_late_it_leaves_over_a_stop_too(
        runs, stopped_in):
    """After the second of three, with the third to come; just after the
    third; and in the function after, though that was answered."""
    slow = {2, 4, 6, 8, 10}
    first, _ = slow_ones(runs, slow, *["a"] * 10, segment=20)
    first.say("b", "c")
    store, lone = Running.store, []

    def stops(running, step, write):
        store(running, step, write)
        lone.append(step.function if step.function == "decide" else
                    step.first)
        if lone.count("decide") or len(lone) == 1 + (
                stopped_in if stopped_in != "decide" else 99):
            first.itself.stop()

    Running.store = stops
    try:
        given = first.ask()
        first.itself._thread.join(30)
    finally:
        Running.store = store
    second = runs(Model(otherwise=LATE)).start()
    assert second.ended(given)["state"] == "completed"
    assert [each.numbers for each in second.model.asked] == [[6]] * (
        stopped_in == 2)


def test_what_a_failed_run_set_aside_and_the_next_left_is_read_after_both(
        runs):
    """The run that finished the failed ones completed without a try at it."""
    slow, asks = {*range(1, 7)}, []

    def reads(asked):
        asks.append(asked.numbers)
        return LATE if slow & {*asked.numbers} else each_told(asked)

    run = runs(Model(otherwise=reads), segment=20).start()
    for _ in range(2):
        run.say(*["a " * 40] * 3)
        assert run.run()["failure"]["kind"] == "provider_unavailable"
    asks.clear()
    run.say("b")
    state = run.run()
    assert (state["state"], state["set_aside"]) == ("completed", 3)
    assert asks == [[7], [1], [2], [3]] and run.read() == [7]
    slow.clear()
    asks.clear()
    # There is nothing else to do, and it is due.
    assert run.run()["state"] == "completed"
    assert asks == [[4], [5], [6], [1], [2], [3]]
    assert run.read() == [*range(1, 8)]


def test_a_try_that_came_to_no_answer_is_made_once_in_a_run(runs):
    """Also where the run is stopped after it, and goes on."""
    first = runs(Model(otherwise=LATE)).start()
    first.say("a", "b")
    first.run()
    first.say("c")
    first.model.answers.extend([each_told, LATE])
    first.model.otherwise = first.model.waits
    given = first.ask()
    for _ in range(6):
        first.model.begun()
    assert [each.numbers for each in first.model.asked[3:]] == [[3], [1], [2]]
    first.stop()
    second = runs().start()
    assert second.ended(given)["state"] == "completed"
    assert [each.numbers for each in second.model.asked] == [[2]]
    assert second.run()["messages"] == 0
    assert second.read() == [1, 2, 3]


def test_the_parts_of_a_message_are_due_again_each_by_itself(runs, database):
    text = "x" * 60_000

    def reads(asked):
        return LATE if re_part(asked) in (2, 5) else each_told(asked)

    run = runs(Model(otherwise=reads)).start()
    run.say(text)
    assert run.run()["set_aside"] == 1
    assert aside(database) == [(1, 2, 1880, 0, None), (1, 5, 1880, 0, None)]
    count = len(run.model.asked)
    run.run()
    assert [re_part(each) for each in run.model.asked[count:]] == [2, 5]


HANGS = "did not answer in time"


@pytest.mark.parametrize("messages, calls", [(3, 5), (8, 7), (20, 8)])
def test_a_provider_that_hangs_is_no_model_that_cannot_read(runs, messages,
                                                            calls):
    """The third message in a row that comes to its deadline by itself ends
    the run, which says so and may be tried again; and it is read whole once
    the provider answers."""
    run = runs(Model(otherwise=LATE), PALACE_MODEL="small-1").start()
    run.say(*["a"] * messages)
    state = run.run()
    failure = state["failure"]
    assert (state["state"], failure["kind"], failure["retryable"],
            failure["until"]) == ("failed", "provider_unavailable", True,
                                  None)
    assert HANGS in failure["message"]
    assert not re.search("small-1|model|read|kept", failure["message"])
    assert len(run.model.asked) == calls and run.waits.asked == []
    run.model.otherwise = each_told
    assert run.run()["state"] == "completed"
    assert run.read() == list(range(1, messages + 1))


def test_messages_tried_again_are_among_the_three_in_a_row(runs):
    """So that a provider that hangs once more is told of after three
    calls."""
    run = runs(Model(otherwise=LATE)).start()
    run.say(*"ab")
    assert run.run()["state"] == "completed"
    run.say("c")
    failure = run.run()["failure"]
    assert failure["kind"] == "provider_unavailable"
    assert [each.numbers for each in run.model.asked[3:]] == [[3], [1], [2]]


@pytest.mark.parametrize("behind", [0, 5])
def test_messages_that_always_take_too_long_hold_up_nothing_behind_them(
        runs, behind):
    """A long letter each of whose parts is too much for a slow model, and
    what was said after it. A run may end at them, and the next goes on behind
    them, until all else is read. Then every run completes, whether anything
    new is answered or there is nothing new."""
    def reads(asked):
        return LATE if 2 in asked.numbers else each_told(asked)

    run = runs(Model(otherwise=reads)).start()
    run.say("a", "x" * 60_000, *["b"] * behind)     # Eight parts.
    states = []
    while not states or states[-1]["state"] == "failed" and len(states) < 6:
        states.append(run.run())
    # Three of the parts end a run as long as any is asked about for the first
    # time, which could be a hang.
    assert {each["failure"]["kind"] for each in states[:-1]} == {
        "provider_unavailable"}
    if not behind:
        assert len(states) == 4 and states[-1]["unread"] == 1
        run.say("c")
        states.append(run.run())
    assert states[-1]["state"] == "completed"
    rest = [1, *range(3, 3 + behind), *[3] * (not behind)]
    assert run.read() == rest
    for number in range(2):
        run.say("d")
        state = run.run()
        assert (state["state"], state["set_aside"]) == ("completed", 0)
    assert len(run.read()) == len(rest) + 2


@pytest.mark.parametrize("answer", [
    BAD, RefusedByModel("No."), CUT_OFF, each_told],
    ids=["refused", "declined", "cut off", "taken"])
def test_any_answer_between_them_shows_that_the_provider_does_not_hang(
        runs, answer):
    """Though nothing of it can be kept. It is that about 3 and 4, once 1 and
    2 have each come to their deadline."""
    run = runs(Model(LATE, LATE, LATE, LATE, answer, otherwise=LATE)).start()
    run.say(*"abcd")
    state = run.run()
    assert run.model.asked[4].numbers == [3, 4]
    assert (state["state"], state["set_aside"]) == (
        "completed", 2 if answer is each_told else 4)


@pytest.mark.parametrize("error, says", [
    (LATE, "did not answer in time, 3"), (INVALID, "is not valid, 3")])
def test_the_three_in_a_row_are_counted_over_a_stop(runs, error, says):
    """From what is stored: two before it and one after, and a stop just
    after the third. So is why."""
    for stopped_at in (2, 3):
        first = runs(Model(otherwise=error)).start()
        with first.database.reading(60, lambda: False) as unit:
            begins = unit.newest_message()
        store, lone = Running.store, []

        def stops(running, step, write):
            store(running, step, write)
            lone.append(step.first)
            if len(lone) == stopped_at:
                first.itself.stop()

        first.say(*"abc")
        Running.store = stops
        try:
            given = first.ask()
            first.itself._thread.join(30)
        finally:
            Running.store = store
        assert first.status(given)["set_aside"] == stopped_at
        second = runs(Model(otherwise=error)).start()
        failure = second.ended(given)["failure"]
        assert failure["kind"] == "provider_unavailable"
        assert says in failure["message"]
        # What is not valid is asked about with the names alone as well.
        assert len(second.model.asked) == (3 - stopped_at) * (
            1 if error is LATE else 2)
        second.model.otherwise = each_told
        assert second.run()["state"] == "completed"
        assert second.read() == list(range(1, begins + 4))
        second.stop()


def test_what_came_to_no_answer_is_no_output_that_was_refused(runs):
    """However many they are, between answers: the bound is on what the model
    gave that cannot be kept. The state counts them."""
    late = {2, 4, 6, 8, 10, 12}

    def reads(asked):
        return LATE if late & {*asked.numbers} else each_told(asked)

    run = runs(Model(otherwise=reads)).start()
    run.say(*["a"] * 12)
    state = run.run()
    assert (state["state"], state["set_aside"]) == ("completed", 6)
    assert run.read() == [1, 3, 5, 7, 9, 11]


@pytest.mark.parametrize("more, calls", [(0, 1), (1, 3)])
def test_an_answer_of_exactly_its_bound_is_taken(runs, more, calls):
    """And one of a token more is halved."""
    def of(length):
        return answered(*[told_in(1, "x" * 400)] * 40,
                        told_in(1, "x" * 1, other_phrasings=["y" * length]))
    size = len(json.dumps(of(0), separators=(",", ":")))
    run = runs(Model(of(54_000 - size + more))).start()
    run.say("a", "b")
    assert run.run()["state"] == "completed"
    assert len(run.model.asked) == calls


# What is stored.

def test_an_answer_is_stored_as_it_is_with_its_people(runs, database):
    """The people, each with the first version of a profile; the episodes on
    their day, by the numbers of these; and the answer in its step."""
    answer = answered(
        told_in(2, "Mara, a friend of Ines's, sold the Petrel, a boat.",
                kind="happened", lasting=True, new_entities=["mara"],
                mentions=["the Petrel", "THE petrel", "Oslo"],
                things=[{"name": "THE PETREL", "what": "a boat"}],
                named_subjects=["Mara", "the petrel"], subjects=[],
                other_phrasings=["Another way"], **{"from": "2026-11"}),
        told_in([2, 1], "Rex slept.", entities=[], subjects=[],
                new_entities=["Mara"], mentions=["Rex"],
                named_subjects=["rex"]),
        people=[new("Mara", "M.", "mara", "m.", line="A friend.")])
    run = runs(Model(answer)).start()
    run.say("One", "Two")
    given = run.ask()
    run.ended(given)
    # The one of the earlier message is written before the other.
    second, first = run.episodes()
    assert (first.kind, first.lasting, first.said_by, first.text) == (
        "happened", True, "user", answer["episodes"][0]["text"])
    assert first.entities == {1: False, 2: True}
    assert first.mentions == {"the Petrel": True, "Oslo": False}
    assert first.things == first.what == {"the Petrel": "a boat"}
    assert (first.told_from, first.told_to) == ("2026-11", None)
    # An episode whose only subject is a mention is as good as any.
    assert (second.entities, second.mentions, second.messages) == (
        {2: False}, {"Rex": True}, (1, 2))
    with database.reading(60, lambda: False) as unit:
        [_, mara] = unit.entities()
        assert (mara.name, mara.other_names, mara.profile) == (
            "Mara", ("m.",), Profile("A friend."))
        assert unit.day_start() == DayStart(4, "default")
    rows = database._connection.execute(
        "SELECT made_by, made_offset FROM entity_profile_versions "
        "WHERE entity = 2").fetchall()
    assert rows == [("extract", 480)]
    [[step]] = database._connection.execute(
        "SELECT answer FROM steps WHERE function = 'extract'")
    assert json.loads(step) == answer
    assert database._connection.execute(
        "SELECT DISTINCT other_phrasings FROM episodes").fetchall() == [
        ("[]",)]


def test_of_what_two_episodes_of_an_answer_say_of_a_thing_the_later_stands(
        runs):
    """And both are kept. What the second only repeats is not."""
    run = runs(Model(answered(*(told_in(
        1, f"Ines saw {what}.", mentions=["Rex", "Max"], things=[
            {"name": "Rex", "what": what}, {"name": "Max", "what": "a cat"}])
        for what in ("a pup", "a dog"))))).start()
    run.say("a")
    assert run.run()["state"] == "completed"
    first, second = run.episodes()
    assert (first.things, second.things) == (
        {"Rex": "a pup", "Max": "a cat"}, {"Rex": "a dog"})
    assert first.what == second.what == {"Rex": "a dog", "Max": "a cat"}


def test_the_last_word_on_a_thing_stands_wherever_an_answer_lists_it(runs):
    """The episodes are written in the order of their first messages, so that
    what the last says again is not taken for a repetition of the first."""
    run = runs(Model(answered(*(told_in(
        messages, f"Of {messages}.", mentions=["Bramble"],
        things=[{"name": "Bramble", "what": what}]) for messages, what in (
            ([1], "a caravan"), ([3], "a caravan"), ([3, 2], "a boat")))))
               ).start()
    run.say(*"abc")
    assert run.run()["state"] == "completed"
    assert [(each.text, each.things, each.what) for each in run.episodes()
            ] == [(text, {"Bramble": what}, {"Bramble": "a caravan"})
                  for text, what in (("Of [1].", "a caravan"),
                                     ("Of [3, 2].", "a boat"),
                                     ("Of [3].", "a caravan"))]


def test_what_a_thing_is_stands_though_the_episode_that_said_it_waits(runs):
    """Since it was not taken, by which its text is given to nobody. No
    episode after it says it again, though each was told it, and every
    segment is given it."""
    def reads(asked):
        return answered(*(told_in(
            number, f"The {'quagga' if number == 1 else 'boat'} came, "
                    f"{number}.", mentions=["the Petrel"],
            things=[{"name": "the Petrel", "what": "a ferry"}])
            for number in asked.numbers))

    run = runs(Model(otherwise=reads, decides_otherwise=unless(
        "quagga", RefusedByModel("No."), nothing_joined))).start()
    for number in range(1, 5):
        run.say("a")
        assert run.run()["undecided"] == 1
    assert [each.part("mentions") for each in run.model.asked] == [[], [], *(
        [f"the Petrel (a ferry): The boat came, {number}."]
        for number in (2, 3))]
    assert run.database._connection.execute(
        "SELECT episode FROM episode_mentions WHERE what IS NOT NULL"
        ).fetchall() == [(1,)]
    assert {each.what["the Petrel"] for each in run.episodes()} == {"a ferry"}


def test_what_a_run_is_told_of_a_thing_again_and_again_is_kept_once(runs):
    """In the messages of one segment and in those of the next, and by the
    next run."""
    def says(asked):
        return answered(*(told_in(number, f"Rex, {number}.", mentions=["Rex"],
                                  things=[{"name": "Rex", "what": "a dog"}])
                          for number in asked.numbers))

    run = runs(Model(otherwise=says), segment=3).start()
    run.say(*["a"] * 5)
    run.run()
    run.say("a")
    run.run()
    assert [len(each.numbers) for each in run.model.asked] == [3, 2, 1]
    assert [len(each.things) for each in run.episodes()] == [1, 0, 0, 0, 0, 0]


@pytest.mark.parametrize("told_from, kept", [
    ("2026-12-07", None), ("2026-12", None), ("2026", None),
    ("2026-12-07T18:15", None), ("2026-12-07T18:14", "2026-12-07T18:14"),
    ("2026-12-06", "2026-12-06"), ("2025", "2025"), (None, None)])
def test_a_beginning_that_only_repeats_when_it_was_said_is_cleared(
        runs, told_from, kept):
    """As finely as it was given, by the first of its messages."""
    run = runs(Model(answered(told_in([1, 2], **{"from": told_from})))
               ).start()
    run.say("One")
    run.say("Two", time="2026-12-09T18:15:00+08:00")
    run.run()
    assert run.episodes()[0].told_from == kept


def test_today_said_before_the_hour_a_day_starts_is_the_day_before(runs):
    run = runs(Model(answered(told_in(1, **{"from": "2026-12-06"}),
                              told_in(1, **{"from": "2026-12-07"})))).start()
    run.say("One", time="2026-12-07T02:30:00+08:00")
    run.run()
    assert [each.told_from for each in run.episodes()] == [None,
                                                           "2026-12-07"]


# What is set aside.

def aside(database):
    return database._connection.execute(
        "SELECT message, part, cut_by, tries, model FROM set_aside "
        "ORDER BY message, part").fetchall()


@pytest.mark.parametrize("messages, ends", [(79, "failed"),
                                            (80, "completed")])
def test_a_run_fails_as_soon_as_more_than_one_in_twenty_are_set_aside(
        runs, messages, ends):
    """And more than three."""
    bad = {1, 2, 3, 4}

    def reads(asked):
        return BAD if bad & {*asked.numbers} else each_told(asked)

    run = runs(Model(otherwise=reads), PALACE_MODEL="small-1").start()
    run.say(*["a"] * messages)
    state = run.run()
    assert (state["state"], state["set_aside"]) == (ends, 4)
    if ends == "failed":
        failure = state["failure"]
        assert (failure["kind"], failure["retryable"]) == ("output_refused",
                                                           True)
        assert "The model small-1 could not read" in failure["message"]
        assert run.log.lines[-2:] == [
            ("messages_set_aside", {"count": 4}),
            ("consolidation_ended", {
                "task_id": state["task_id"], "requested_by": "user",
                "messages": 79, "state": "failed",
                "failure": "output_refused"})]


@pytest.mark.parametrize("left", [0, 8], ids=["none left", "eight left"])
def test_a_stop_just_after_one_too_many_is_set_aside_does_not_lose_that(
        runs, monkeypatch, left):
    """The start after it finds it in what is stored, and fails the run
    before it reads anything more."""
    def reads(asked):
        return BAD if {1, 2, 3, 4} & {*asked.numbers} else each_told(asked)

    first = runs(Model(otherwise=reads)).start()
    first.say(*["a"] * (4 + left))
    store = Running.store

    def stopped_after(running, step, write):
        store(running, step, write)
        if step.first == 4:
            first.itself.stop()

    with monkeypatch.context() as patch:
        patch.setattr(Running, "store", stopped_after)
        given = first.ask()
        first.itself._thread.join(30)
    assert (first.status(given)["state"], first.status(given)["set_aside"]
            ) == ("working", 4)
    second = runs().start()
    state = second.ended(given)
    assert (state["state"], state["set_aside"]) == ("failed", 4)
    assert state["failure"]["kind"] == "output_refused"
    assert second.model.asked == []
    # The next run reads them again, and counts from nothing.
    assert second.run()["state"] == "completed"
    assert second.read() == list(range(1, 5 + left))


def test_three_messages_of_three_may_be_set_aside(runs):
    run = runs(Model(otherwise=BAD)).start()
    run.say(*"abc")
    state = run.run()
    assert (state["state"], state["set_aside"]) == ("completed", 3)


def test_the_run_after_a_failed_one_reads_again_what_that_set_aside(
        runs, database):
    """Each by itself with its three attempts, after what was not asked about
    yet, and it counts from nothing."""
    run = runs(Model(otherwise=BAD)).start()
    run.say(*"abcdefgh")
    failed = run.run()
    assert (failed["state"], failed["set_aside"], failed["messages"]) == (
        "failed", 4, 8)
    count = len(run.model.asked)
    run.model.answers.extend([each_told, each_told, BAD, BAD, each_told, BAD,
                              BAD, BAD])
    run.model.otherwise = each_told
    state = run.run()
    asked = [each.numbers for each in run.model.asked[count:]]
    assert asked == [[5, 6, 7, 8], [1], [2], [2], [2], [3], [3], [3], [4]]
    assert (state["state"], state["set_aside"], state["messages"]) == (
        "completed", 1, 8)
    assert run.read() == [1, 2, 4, 5, 6, 7, 8]
    assert aside(database) == [(3, None, None, 1, None)]


def test_a_message_set_aside_is_tried_at_the_next_run_and_at_each_new_model(
        runs, database):
    """Once each time, alone, after the run's own, with what stands before
    it; and by none while nothing has changed."""
    run = runs(Model(BAD, BAD, BAD, each_told, BAD, BAD, each_told)).start()

    def asked(*said, model=None):
        before = len(run.model.asked)
        if model:
            run.choices.change_settings({"model": model})
        if said:
            run.say(*said)
        state = run.run()
        # What is tried again is no message of the run's own.
        assert (state["messages"], state["set_aside"]) == (len(said), 0) or \
            before == 0
        return [each.numbers for each in run.model.asked[before:]]

    assert asked("a", "b", "c") == [[1, 2, 3]] * 3 + [[1], [2, 3], [2], [3]]
    first = run.model.asked[-2]
    assert run.read() == [1, 3]
    run.model.answers.extend([each_told, BAD])
    assert asked("d") == [[4], [2]]
    again = run.model.asked[-1]
    assert again.part("before") == first.part("before") == [
        "[1] Monday 2026-12-07 18:15, user, Ines: a"]
    assert again.reasons == []
    assert asked("e") == [[5]]
    assert aside(database) == [(2, None, None, 2, None)]
    run.model.answers.append(BAD)
    # Nothing but the new model gives it a run of its own.
    assert asked(model="large") == [[2]]
    assert aside(database) == [(2, None, None, 3, "large")]
    with pytest.raises(Exception, match="nothing|no new message"):
        run.ask()
    assert asked("f") == [[6]]
    assert asked(model="small-2") == [[2]]
    assert aside(database) == [] and run.read() == [1, 2, 3, 4, 5, 6]


def test_messages_that_are_always_declined_keep_no_run_from_what_is_new(
        runs):
    """Four of the first twenty, by which each run fails, however few the new
    ones are behind them."""
    run = runs(Model(otherwise=unless("quagga", RefusedByModel("No."),
                                      each_told))).start()
    run.say(*["quagga"] * 4, *["a"] * 16)
    assert run.run()["failure"]["kind"] == "output_refused"
    for number in range(21, 25):
        run.say("b")
        assert run.run()["failure"]["kind"] == "output_refused"
        assert run.read() == [*range(5, number + 1)]


def test_what_is_new_is_read_before_anything_is_tried_again(runs):
    """Then what the failed run set aside, and then what a completed one did,
    each in the order it was said."""
    run = runs(Model(BAD, BAD, BAD, otherwise=BAD)).start()
    run.say("a")
    assert run.run()["set_aside"] == 1
    run.say(*"bcdefg")
    assert run.run()["state"] == "failed"
    run.choices.change_settings({"model": "large"})
    run.model.otherwise = each_told
    count = len(run.model.asked)
    assert run.run()["state"] == "completed"
    assert [each.numbers for each in run.model.asked[count:]] == [
        [6, 7], [2], [3], [4], [5], [1]]


def test_a_part_that_was_set_aside_is_read_later_by_the_cut_it_had(
        runs, database):
    """That part alone, and the message counts once, whatever a segment may
    hold by then."""
    text = "".join(f"line {number:05}\n" for number in range(3400))

    def reads(asked):
        return BAD if re_part(asked) in (2, 3) else each_told(asked)

    run = runs(Model(otherwise=reads)).start()
    run.say(text)
    state = run.run()
    assert (state["state"], state["set_aside"], state["done"],
            state["total"]) == ("completed", 1, 6, 6)
    assert aside(database) == [(1, 2, 1880, 1, None), (1, 3, 1880, 1, None)]
    second = run.model.asked[1].part("messages")
    run.stop()
    later = runs(segment=2350).start()
    state = later.run()
    # The two parts, and the batch of what they gave.
    assert (state["messages"], state["done"]) == (0, 3)
    assert [re_part(each) for each in later.model.asked] == [2, 3]
    assert later.model.asked[0].part("messages") == second
    assert "part 2 of 5 of a message" in second[0]
    assert aside(database) == []


def re_part(asked):
    head = asked.part("messages")[0]
    return int(head.split(", part ")[1].split()[0]) if ", part " in head \
        else 1


def test_a_run_goes_on_in_a_message_by_the_cut_it_began_with(runs):
    """After a start with another size of a segment."""
    text = "".join(f"line {number:05}\n" for number in range(3400))
    first = runs(Model(each_told)).start()
    first.model.otherwise = first.model.waits
    first.say(text)
    given = first.ask()
    first.model.begun(), first.model.begun()
    first.stop()
    second = runs(segment=1500).start()
    assert second.ended(given)["done"] == 6
    parts = [*first.model.asked[:1], *second.model.asked]
    texts = ["\n".join(each.part("messages")).split(": ", 1)[1]
             if ", part " in each.part("messages")[0] else
             "\n".join(each.part("messages")).split("Ines: ", 1)[1]
             for each in parts]
    assert "\n".join(texts) + "\n" == text


def test_a_failure_in_a_later_run_keeps_the_try_of_what_was_set_aside(runs):
    """A message tried again by a run that then failed is not tried a second
    time by the one that finishes it."""
    run = runs(Model(BAD, BAD, BAD, each_told, BAD,
                     decides=[ModelUnavailable("Gone.")]))
    run.start()
    run.say("a")
    run.run()
    run.say("b")
    assert run.run()["step"] == "decide"
    assert [each.numbers for each in run.model.asked[3:]] == [[2], [1]]
    state = run.run()
    assert (state["state"], state["set_aside"]) == ("completed", 0)
    assert len(run.model.asked) == 5
