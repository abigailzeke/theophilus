"""What a run makes of the episodes that it wrote: batch after batch a model
says which of them are one thing, and writes the event; with the episodes of
each moment, and the requests that wait. Then what of it is gone on with after
a stop, an end or a failure, what is asked again, and what a host is told. The
answers are the tests' own, and what is asked is read from the prompts."""

import json
import threading
from itertools import count

import pytest

from palace.core import consolidation, limits
from palace.core.failures import Failure
from palace.core.running import Running
from palace.core.versions import restore
from palace.ports.db import Making, NewMoment, StorageUnavailable
from palace.ports.provider import (
    AnswerCutOff,
    CallFailed,
    DeadlinePassed,
    ModelUnavailable,
    ProviderLimited,
    ProviderUnavailable,
    RefusedByModel,
    RequestInvalid,
)
from runs import (
    NOTHING,
    Model,
    Units,
    answered,
    by_topic,
    decision,
    each_told,
    known,
    nothing_joined,
    number_of,
    told_in,
    unless,
)
from support import MADE, added
from test_consolidation import Ended, Killer, killed_in

MONDAY, TUESDAY = "2026-12-07T18:15:00+08:00", "2026-12-08T09:00:00+08:00"


def telling(asked):
    """An answer of extract by which each message is one episode, whose text
    is the message's own."""
    return answered(*(told_in(number, line.split("Ines: ", 1)[1])
                      for number, line in zip(asked.numbers, asked.part(
                          "messages"), strict=True)))


def mind(**more):
    return Model(otherwise=telling, decides_otherwise=by_topic, **more)


def events(run):
    """The current events: the version and the episodes of each, by its
    number."""
    with run.database.reading(60, lambda: False) as unit:
        found = [unit.event(number)
                 for number in range(1, unit.newest_event() + 1)]
    return {each.number: (each.version, each.episodes) for each in found}


def texts(run):
    with run.database.reading(60, lambda: False) as unit:
        return [unit.event(number).text
                for number in range(1, unit.newest_event() + 1)]


def steps(run, function="decide"):
    """What is stored of a function by every run, in its order."""
    return [json.loads(answer) for answer, in run.database._connection.execute(
        "SELECT answer FROM steps WHERE function = ? ORDER BY id",
        (function,))]


def called(run):
    return [each.function for each in run.model.decided]


# Which episodes are one thing.

def test_a_thing_told_twice_on_a_day_is_one_event(runs):
    run = runs(mind()).start()
    run.say("Ines sold the boat", "It rained on the pier",
            "Somebody bought the boat")
    state = run.run()
    assert (state["state"], state["done"], state["total"],
            state["step"]) == ("completed", 3, 3, None)
    assert called(run) == ["decide", "decide_event"]
    assert events(run) == {1: (1, (1, 3))}
    assert texts(run) == ["What is known of the boat."]
    assert [each.event for each in run.episodes()] == [1, None, 1]
    first, second = run.model.decided
    assert first.episodes == [1, 2, 3] and second.joins == {1: [1, 3]}


def test_each_function_is_given_what_the_parties_are_called(runs):
    """And of one that has said nothing yet, which of the two it is."""
    for agent in ("the agent", "Leo"):
        run = runs(mind()).start()
        if agent == "Leo":
            run.model.answers.append(NOTHING)
            run.say("It rained", sender="agent", name=agent)
            run.run()
        run.say("Ines sold the boat", "Somebody bought the boat")
        run.run()
        asked = [run.model.asked[-1], *run.model.decided[-2:]]
        assert [each.function for each in asked] == [
            "extract", "decide", "decide_event"]
        for each in asked:
            assert f"The user is Ines. The agent is {agent}." in each.prompt
        run.stop()


def test_a_thing_told_on_an_earlier_day_is_found_and_joined(runs):
    run = runs(mind()).start()
    run.say("Ines sold the boat", "It rained on the pier", time=MONDAY)
    run.run()
    assert events(run) == {}
    run.say("Somebody bought the boat", time=TUESDAY)
    run.run()
    assert events(run) == {1: (1, (1, 3))}
    asked = run.model.decided[1]
    assert asked.episodes == [3] and asked.part("same_day") == []
    assert asked.part("earlier_episodes") == [
        "[1] Monday 2026-12-07 18:15, said, not lasting, said by the user: "
        "Ines sold the boat"]


def test_three_tellings_become_two_versions(runs):
    run = runs(mind()).start()
    for time in (MONDAY, TUESDAY, "2026-12-09T09:00:00+08:00"):
        run.say("Ines spoke of the boat", time=time)
        run.run()
    assert events(run) == {1: (2, (1, 2, 3))}
    last = run.model.decided[-1]
    assert last.part("joins")[:2] == [
        "Join 1", "The event as it stands: What is known of the boat."]
    assert last.joins == {1: [1, 2, 3]}


def test_a_batch_is_given_the_events_that_the_one_before_it_wrote(runs):
    """And what of it is loose: the thirty-first message is a batch by
    itself."""
    run = runs(mind()).start()
    run.say("Ines sold the boat", "It rained on the pier",
            "Somebody bought the boat",
            *(f"This is about {word}{n}" for word in "ab"
              for n in range(14)),
            "The boat was a loss, that boat", "She swept the pier")
    assert run.run()["state"] == "completed"
    assert [len(each.episodes) for each in run.model.decided
            if each.function == "decide"] == [30, 3]
    assert events(run) == {1: (2, (1, 3, 32)), 2: (1, (2, 33))}
    # The event is given with the day, by every episode of it, and no more.
    assert _candidates(run.model.decided[-2]) == ([], [])
    last = run.model.decided[-2].part("same_day")
    assert last[0] == "[1] 18:15, event 1: Ines sold the boat"
    assert last[1] == "[2] 18:15: It rained on the pier"


def test_an_episode_of_the_day_may_be_named_without_its_event(runs,
                                                              monkeypatch):
    monkeypatch.setattr(limits, "BATCH", 2)
    run = runs(Model(decides=[decision((None, 1, 2)), known,
                              decision((None, 3, 1)), known])).start()
    run.say("One", "Two", "Three")
    run.run()
    assert events(run) == {1: (2, (1, 2, 3))}
    assert steps(run)[1]["kept"]["joins"] == [{"event": 1, "episodes": [3]}]


def test_of_an_event_of_more_than_twenty_the_ten_newest_are_given(runs):
    """And every episode that joins it, and it keeps all that it had."""
    run = runs(mind()).start()
    run.say(*[f"{n} times the boat" for n in range(22)])
    run.run()
    run.say("Again the boat", time=TUESDAY)
    run.run()
    assert events(run) == {1: (2, tuple(range(1, 24)))}
    last = run.model.decided[-1]
    assert last.joins == {1: [*range(13, 24)]}
    assert "12 earlier episodes are left out." in last.part("joins")


@pytest.mark.parametrize("joining, given", [
    (2, range(1, 21)), (3, range(9, 22))])
def test_the_twenty_of_an_event_are_with_the_episodes_that_join_it(
        runs, joining, given):
    """An event of eighteen is given whole beside two, and by its ten newest
    beside three."""
    run = runs(mind()).start()
    run.say(*[f"{n} times the boat" for n in range(18)])
    run.run()
    run.say(*["Again the boat"] * joining, time=TUESDAY)
    run.run()
    assert run.model.decided[-1].joins == {1: [*given]}


def test_what_is_not_one_thing_writes_nothing(runs):
    """And its episodes stay loose, whatever the other joins of the call
    are."""
    run = runs(Model(decides=[decision((None, 1, 2), (None, 3, 4)),
                              lambda asked: known(asked, 1)])).start()
    run.say("One", "Two", "Three", "Four")
    assert run.run()["state"] == "completed"
    assert events(run) == {1: (1, (3, 4))}


def test_a_thing_that_came_about_otherwise_is_one_event_as_it_is_answered(
        runs):
    """With the time that it tells of. A plan and its doing, which are not
    joined, stay two."""
    said = {"text": "The hotel shut on 3 November, and not at the year's end.",
            "from": "2026-11-03", "to": None}
    run = runs(Model(decides=[decision((None, 1, 3)), lambda asked: known(
        asked, **said)])).start()
    run.say("The hotel shuts at the year's end", "Ines will paint the shed",
            "The hotel shut on Tuesday", "Ines painted the shed")
    run.run()
    held = run.memory.list_what_happened()["rows"]
    assert [(each["id"], each.get("told")) for each in held] == [
        ("episode:4", None), ("event:1", 2), ("episode:2", None)]
    assert {name: held[1][name] for name in said} == said


def test_the_decision_and_all_it_was_asked_about_are_in_its_step(runs):
    """But for the pairs of people, each of which is said of the episodes that
    change it."""
    pair = {"first": 1, "second": 2, "because": ["episode:1"]}
    answer = decision((None, 1, 2), (None, 2, 1), relationships=[pair])
    run = runs(Model(decides=[answer])).start()
    run.say("One")
    run.say("Two", sender="agent", name="Leo")
    run.model.answers.append(answered(
        told_in(1), told_in(2, said_by="agent", entities=[2], subjects=[2])))
    run.run()
    assert steps(run) == [{
        "batch": [1, 2], "episodes": [1, 2], "answer": answer,
        "kept": {name: held for name, held in decision((None, 1, 2)).items()
                 if name != "relationships"},
        "again": False}]
    assert run.database._connection.execute(
        "SELECT episode, first, second FROM pairs_named").fetchall() == [
        (1, 1, 2)]
    [held] = steps(run, "decide_event")
    assert held == {"episode": 1, "joins": [1],
                    "answer": known(run.model.decided[1])}
    assert run.database._connection.execute(
        "SELECT function, first_message, last_message, part, cut_by, call "
        "FROM steps WHERE function <> 'extract' ORDER BY id").fetchall() == [
        ("decide", 1, 2, None, None, None),
        ("decide_event", 1, 2, None, None, 1)]
    assert run.model.decided[0].part("relationships") == [
        "1 and 2: The user and the agent."]
    with run.database.reading(60, lambda: False) as unit:
        assert len(unit.relationships([1, 2])) == 1


# What is given beside a batch.

def _candidates(asked):
    """The numbers of the earlier events, and of the earlier episodes."""
    return tuple([number_of(line) for line in asked.part(tag) if line]
                 for tag in ("earlier_events", "earlier_episodes"))


@pytest.mark.parametrize("named", [
    {"mentions": ["the Petrel"]}, {"new_entities": ["Mara"]}],
    ids=["a mention", "a person"])
def test_an_earlier_telling_is_found_by_a_name_alone(runs, named):
    """With no word in common, and whether or not either is about it."""
    people = [{"name": name, "other_names": [], "line": "Someone."}
              for name in named.get("new_entities", ())]
    run = runs(Model(answered(told_in(1, "She was painted green.", **named),
                              told_in(2, "It rained."), people=people))
               ).start()
    run.say("One", "Two", time=MONDAY)
    run.run()
    again = {"mentions": ["THE petrel"]} if "mentions" in named else \
        {"entities": [1, 2]}
    run.model.answers.append(answered(told_in(3, "A leak at the stern.",
                                              **again)))
    run.say("Three", time=TUESDAY)
    run.run()
    assert _candidates(run.model.decided[-1]) == ([], [1])


def test_the_candidates_are_as_many_as_have_room_the_best_first(runs,
                                                                monkeypatch):
    run = runs(Model(otherwise=telling)).start()
    run.say("Ines sold the green boat", "The boat leaked in the harbour",
            "She rowed a boat", time=MONDAY)
    run.run()
    monkeypatch.setattr(limits, "CANDIDATES_MOST", 60)
    run.say("The green boat was sold by Ines", time=TUESDAY)
    run.run()
    assert _candidates(run.model.decided[-1]) == ([], [1, 3])


def test_an_episode_that_is_still_to_be_decided_about_is_no_candidate(
        runs, monkeypatch):
    """Of a batch of the run's that comes later, or of the batch itself."""
    monkeypatch.setattr(limits, "BATCH", 2)
    run = runs(Model(otherwise=telling)).start()
    run.say("The boat", time=MONDAY)
    run.run()
    run.say(*["Again the boat"] * 5, time=TUESDAY)
    run.run()
    assert [(each.episodes, _candidates(each)[1], len(each.part("same_day")))
            for each in run.model.decided[1:]] == [
        ([2, 3], [1], 0), ([4, 5], [1], 2), ([6], [1], 4)]


BAD = answered(told_in(999_999))
NO = RefusedByModel("No.")
INVALID = RequestInvalid("Not valid.")


def test_what_was_said_after_a_message_that_is_read_late_is_a_candidate(
        runs):
    """The message has a batch of its own, before the run's."""
    def reads(asked):
        return BAD if 2 in asked.numbers else telling(asked)

    run = runs(Model(otherwise=reads, decides_otherwise=by_topic)).start()
    run.say("Ines rowed", "Ines sold the boat", "They bought the boat",
            time=MONDAY)
    assert run.run()["set_aside"] == 1
    assert events(run) == {}
    run.model.otherwise = telling
    run.say("The boat", "It rained", time=TUESDAY)
    run.run()
    decides = [each for each in run.model.decided
               if each.function == "decide"]
    late, own = decides[1:]
    assert ([each.messages for each in run.episodes()], late.episodes,
            own.episodes) == ([(1,), (3,), (4,), (5,), (2,)], [5], [3, 4])
    assert late.part("same_day") == ["[1] 18:15: Ines rowed"]
    assert _candidates(late) == ([], [2]) and _candidates(own)[0] == [1]
    assert events(run) == {1: (2, (5, 2, 3))}


def test_a_batch_is_given_each_of_its_days_up_to_its_first_episode(runs):
    """One of two messages that are read late has what was said between them
    among its candidates alone."""
    def reads(asked):
        return BAD if {2, 5} & {*asked.numbers} else telling(asked)

    run = runs(Model(otherwise=reads)).start()
    run.say("Ines rowed", "They sold the boat", "It rained", time=MONDAY)
    run.say("She swept", "The boat was old", "A new boat", time=TUESDAY)
    assert run.run()["set_aside"] == 2
    run.model.otherwise = telling
    run.run()
    late = run.model.decided[-1]
    assert [run.episodes()[number - 1].messages for number in
            late.episodes] == [(2,), (5,)]
    assert late.part("same_day") == ["[1] 2026-12-07 18:15: Ines rowed"]
    assert _candidates(late) == ([], [4])
    # And both of its days, where something was said on each before it.
    run.say("She slept", time=MONDAY)
    run.say("She woke", time=TUESDAY)
    run.run()
    assert [line.split(": ", 1)[1] for line in
            run.model.decided[-1].part("same_day")] == [
        "Ines rowed", "They sold the boat", "It rained", "She swept",
        "The boat was old", "A new boat"]


# The requests.

def asking(*messages, lasting=True):
    return answered(*(told_in(number, f"Ines asks for dates {number}.",
                              kind="asked", lasting=lasting)
                      for number in messages))


def _asks_all(asked):
    return asking(*asked.numbers)


def waiting(run):
    return [(each["id"], each["text"]) for each in
            run.memory.read_instructions()["pending"]["rows"]]


def test_a_request_that_is_made_twice_waits_once(runs):
    """By the later of the two, and by what the event says of them."""
    run = runs(Model(asking(1), asking(2), decides=[
        decision(pending=[1]), decision((None, 1, 2), pending=[2]),
        lambda asked: known(asked, text="Ines asks for it twice.")])).start()
    run.say("One", time=MONDAY)
    run.run()
    assert waiting(run) == [("episode:1", "Ines asks for dates 1.")]
    run.say("Two", time=TUESDAY)
    run.run()
    assert waiting(run) == [("episode:2", "Ines asks for it twice.")]


def test_where_there_are_instructions_what_the_answer_names_waits(runs):
    run = runs(Model(asking(1, 2), decides=[decision(pending=[2])])).start()
    run.memory.edit_instructions(0, added("Do the first."))
    run.say("One", "Two")
    run.run()
    assert run.model.decided[0].part("instructions") == ["Do the first."]
    assert waiting(run) == [("episode:2", "Ines asks for dates 2.")]


def test_no_request_is_lost_where_there_are_no_instructions(runs):
    """Whatever the answer leaves out, and none that is for the day alone."""
    run = runs(Model(answered(*asking(1, 2)["episodes"],
                              *asking(3, lasting=False)["episodes"]))
               ).start()
    run.say("One", "Two", "Three")
    run.run()
    assert [id for id, _ in waiting(run)] == ["episode:2", "episode:1"]


def test_a_request_that_is_kept_while_the_model_is_asked_waits_all_the_same(
        runs):
    run = runs(Model(asking(1)))

    def meanwhile(asked):
        run.memory.edit_instructions(1, added("Do the second."))
        return decision(pending=[1])

    run.memory.edit_instructions(0, added("Do the first."))
    run.model.decides.append(meanwhile)
    run.start()
    run.say("One")
    assert run.run()["state"] == "completed"
    assert len(run.model.decided) == 1
    assert [id for id, _ in waiting(run)] == ["episode:1"]


# The moments.

def moments(run):
    return {each["id"]: (each["version"], each["episodes"])
            for each in run.memory.read_moments()["rows"]}


def given_moments(run):
    """Of each call of decide, the episodes and the moments it was given."""
    return [(each.episodes, [number_of(line) for line in each.part("moments")
                             if line]) for each in run.model.decided
            if each.function == "decide"]


def telling_moments(asked):
    """An answer that gives every moment the first and the last of the
    episodes."""
    if asked.function == "decide_event":
        return known(asked)
    return decision(moments=[(number_of(line), asked.episodes[0],
                              asked.episodes[-1]) for line in
                             asked.part("moments") if line])


def test_a_moment_goes_with_the_batch_that_was_newest_as_it_was_kept(
        runs, monkeypatch):
    """The one that has the last episode before it."""
    monkeypatch.setattr(limits, "BATCH", 2)

    def reads(asked):
        return answered(*(each for each in telling(asked)["episodes"]
                          if each["messages"] != [5]))

    run = runs(Model(otherwise=reads, decides_otherwise=telling_moments))
    for number in range(1, 8):
        run.say(f"Ines: {number}")
        if number in (2, 3, 5, 7):
            run.memory.keep_moment(what=f"After {number}", note="A note.")
    run.start().run()
    assert given_moments(run) == [([1, 2], [1]), ([3, 4], [2, 3]),
                                  ([5, 6], [4])]
    assert moments(run) == {
        "moment:1": (1, ["episode:1", "episode:2"]),
        "moment:2": (1, ["episode:3", "episode:4"]),
        "moment:3": (1, ["episode:3", "episode:4"]),
        "moment:4": (1, ["episode:5", "episode:6"])}
    # What has its episodes is asked about no more, though it was kept at the
    # last message of the run before.
    run.say("Ines: 8")
    run.run()
    assert given_moments(run)[3:] == [([7], [])]


def test_a_moment_that_has_no_room_is_asked_about_after_the_last_batch(
        runs, monkeypatch):
    """In as many calls as there is room for, beside the episodes that stand
    nearest before it, and nothing but the moments is taken of the answer."""
    monkeypatch.setattr(limits, "BATCH", 2)
    monkeypatch.setattr(limits, "MOMENTS_GIVEN", 32)

    def answers(asked):
        """With a moment beside them, all is one thing, and all waits."""
        given = telling_moments(asked)
        return {**given, **decision((None, *asked.episodes),
                                    pending=asked.episodes),
                "moments": given["moments"]} if given.get("moments") else \
            given

    run = runs(Model(otherwise=_asks_all, decides_otherwise=answers))
    run.memory.edit_instructions(0, added("Do it."))
    run.say("One", "Two", "Three")
    for number in range(1, 4):
        run.memory.keep_moment(what=f"{number} " + "w" * 60, note="n")
    run.say("Four", "Five")
    run.start()
    state = run.run()
    assert given_moments(run) == [([1, 2], []), ([3, 4], [1]), ([5], []),
                                  ([2, 3], [2]), ([2, 3], [3])]
    assert moments(run)["moment:3"] == (1, ["episode:2", "episode:3"])
    assert (state["done"], state["total"], state["set_aside"]) == (7, 7, 0)
    assert events(run) == {1: (1, (3, 4))}
    assert [each["kept"]["joins"] + each["kept"]["pending"]
            for each in steps(run)[3:]] == [[], []]
    assert [id for id, _ in waiting(run)] == ["episode:4"]
    last = run.model.decided[-1]
    for empty in ("same_day", "earlier_events", "earlier_episodes",
                  "relationships", "instructions"):
        assert last.part(empty) == []


def test_a_moment_that_is_kept_once_its_batch_is_decided_is_not_lost(runs):
    """Between a run that failed after that and the one that finishes it."""
    gone = ModelUnavailable("Gone.")
    run = runs(Model(decides=[decision((None, 1, 2)), gone],
                     decides_otherwise=telling_moments)).start()
    run.say("One", "Two")
    assert run.run()["step"] == "decide_event"
    run.memory.keep_moment(what="After", note="A note.")
    run.say("Three")
    run.run()
    assert [each.function for each in run.model.calls] == [
        "extract", "decide", "decide_event", "extract", "decide_event",
        "decide", "decide"]
    assert given_moments(run) == [([1, 2], []), ([3], []), ([1, 2], [1])]
    assert moments(run) == {"moment:1": (1, ["episode:1", "episode:2"])}


def test_a_moment_kept_since_a_failed_run_waits_for_what_was_said_since(
        runs):
    """It is given with the batch that they are in, since they are read before
    anything is decided about."""
    run = runs(Model(decides=[GONE], decides_otherwise=telling_moments)
               ).start()
    run.say("One", "Two")
    assert run.run()["step"] == "decide"
    run.say("Three")
    run.memory.keep_moment(what="After it", note="A note.")
    run.run()
    assert given_moments(run) == [([1, 2], []), ([1, 2, 3], [1])]


def test_a_batch_that_is_taken_up_first_is_given_no_moment_of_what_is_unread(
        runs):
    """Which was kept after what the run has still to read."""
    run = runs(Model(decides=[KeyError("a fault")],
                     decides_otherwise=telling_moments)).start()
    run.say("One")
    assert run.run()["failure"]["kind"] == "service_fault"
    run.say("Two")
    run.memory.keep_moment(what="After two", note="A note.")
    run.run()
    assert _told(run)[2:] == [("decide", [1]), ("extract", [2]),
                              ("decide", [2])]
    assert given_moments(run)[1:] == [([1], []), ([2], [1])]


def test_a_moment_of_a_run_with_no_episode_has_those_of_the_run_before(runs):
    """And one is asked about by nobody where there is none before it."""
    run = runs(Model(otherwise=answered(),
                     decides_otherwise=telling_moments)).start()
    run.say("Hello")
    run.memory.keep_moment(what="The first", note="A note.")
    assert run.run()["done"] == 1
    run.model.answers.append(each_told)
    run.say("One", "Two", time=MONDAY)
    run.run()
    run.say("Good night")
    run.memory.keep_moment(what="The second", note="A note.")
    state = run.run()
    assert (state["done"], state["total"]) == (2, 2)
    assert given_moments(run)[-1] == ([1, 2], [2])
    assert moments(run) == {"moment:1": (1, []), "moment:2": (
        1, ["episode:1", "episode:2"])}


def test_the_moments_of_refused_batches_are_asked_about_together_at_the_end(
        runs, monkeypatch):
    """Beside the nearest of each, and not all that stand before the first;
    but beside none that was declined, which would be again."""
    monkeypatch.setattr(limits, "BATCH", 2)
    run = runs(Model(decides_otherwise=unless(
        "message 3.", NO, unless("message 6.", NO, telling_moments))))
    for number in range(1, 7):
        run.say(str(number))
        if number in (3, 6):
            run.memory.keep_moment(what=f"After {number}", note="n")
    assert run.start().run()["state"] == "completed"
    assert run.loose() == [3, 6]
    assert given_moments(run)[-1] == ([2, 5], [1, 2])
    assert moments(run) == {f"moment:{n}": (1, ["episode:2", "episode:5"])
                            for n in (1, 2)}
    # What was answered, and not as it was asked for, stands beside a moment.
    run.say("7", "8")
    run.memory.keep_moment(what="After 8", note="n")
    run.model.decides.extend([decision((None, 98, 99))] * 9)
    assert run.run()["state"] == "completed"
    assert given_moments(run)[-1] == ([7, 8], [3])


def test_a_moment_does_not_go_with_a_message_that_is_read_late(runs,
                                                               monkeypatch):
    """Which was said long before it, though it is the last that this run has
    an episode of. What stands nearest before it is another run's."""
    monkeypatch.setattr(limits, "BATCH", 1)

    def reads(asked):
        return BAD if 1 in asked.numbers else each_told(asked)

    run = runs(Model(otherwise=reads, decides_otherwise=telling_moments)
               ).start()
    run.say("One", "Two")
    assert run.run()["set_aside"] == 1
    run.say("Three")
    run.memory.keep_moment(what="After three", note="A note.")
    run.model.answers.extend([answered(), each_told])
    run.run()
    assert [each.messages for each in run.episodes()] == [(2,), (1,)]
    assert given_moments(run) == [([1], []), ([2], []), ([1], [1])]


def test_a_moment_kept_after_a_run_and_before_the_next_message_is_the_nexts(
        runs):
    """And is asked about once where nothing tells of it, as is one that was
    kept at the same message before that run."""
    run = runs(Model(otherwise=each_told)).start()
    run.say("One")
    run.memory.keep_moment(what="Before it", note="A note.")
    run.run()
    run.memory.keep_moment(what="After it", note="A note.")
    for text in ("Two", "Three"):
        run.say(text)
        run.run()
    assert given_moments(run) == [([1], [1]), ([2], []), ([1], [2]),
                                  ([3], [])]


def test_a_moment_is_asked_about_once_however_many_runs_end_at_its_message(
        runs):
    """As one does that has no new message, and only tries again what was set
    aside. It asks about what was kept since the run before it, and the run
    after it about neither."""
    def reads(asked):
        return BAD if 1 in asked.numbers else each_told(asked)

    run = runs(Model(otherwise=reads)).start()
    run.say("One", "Two")
    for what in ("Before it", "After it"):
        run.memory.keep_moment(what=what, note="A note.")
        assert run.run()["set_aside"] == (what == "Before it")
    run.say("Three")
    run.run()
    assert given_moments(run) == [([1], [1]), ([1], [2]), ([2], [])]


def test_a_moment_replaced_before_a_run_and_restored_after_it_is_asked_about(
        runs):
    """Once, however old it is by then, and beside the episodes that stand
    before it in the log, and nothing that was said since."""
    run = runs(Model(decides_otherwise=telling_moments)).start()
    run.say("One")
    run.memory.keep_moment(what="After one", note="n")
    run.say("Two", "Three")
    run.memory.keep_moment(what="After three", note="n", replaces="moment:1")
    run.run()
    restore(run.database, lambda: MADE, "moment:1", 1)
    for text in ("Four", "Five"):
        run.say(text)
        run.run()
    assert given_moments(run) == [([1, 2, 3], [1]), ([4], []), ([1], [1]),
                                  ([5], [])]
    assert [(each["version"], each["what"], each["episodes"]) for each in
            run.memory.read_moments(id="moment:1")["rows"]] == [
        (3, "After one", ["episode:1"]),
        (2, "After three", ["episode:1", "episode:3"]), (1, "After one", [])]


@pytest.mark.parametrize("told", [True, False], ids=["told of", "not told of"])
def test_a_moment_that_a_run_was_given_stays_given_when_it_is_restored(
        runs, told):
    """Under a later number too, whether anything told of it or not. The same
    words that are kept once more was said are another moment."""
    run = runs(Model(decides_otherwise=telling_moments if told else
                     nothing_joined)).start()
    run.say("One")
    run.memory.keep_moment(what="After one", note="n")
    run.run()
    run.memory.keep_moment(what="Otherwise", note="n", replaces="moment:1")
    restore(run.database, lambda: MADE, "moment:1", 1)
    run.say("Two")
    run.run()
    assert given_moments(run) == [([1], [1]), ([2], [])]
    run.memory.keep_moment(what="Otherwise", note="n", replaces="moment:1")
    run.memory.keep_moment(what="After one", note="n", replaces="moment:1")
    run.say("Three")
    run.run()
    assert given_moments(run)[2:] == [([3], []), ([1, 2], [1])]
    assert moments(run)["moment:1"] == (
        5, ["episode:1", "episode:2"] if told else [])


def test_a_moment_that_nothing_tells_of_is_asked_about_once(runs):
    """Whatever is said since, and though a run after that has nothing new."""
    def reads(asked):
        return BAD if 1 in asked.numbers else each_told(asked)

    run = runs(Model(otherwise=reads)).start()
    run.say("One", "Two")
    run.memory.keep_moment(what="After two", note="n")
    for text in ("", "Three", "Four"):
        run.run()
        run.say(*filter(None, [text]))
    run.run()
    assert [given for given in given_moments(run) if given[1]] == [([1], [1])]


def test_a_moment_by_itself_is_given_the_nearest_of_all_that_was_said(
        runs, monkeypatch):
    """As many as a batch has, of whichever run and joined or not, and by the
    log: what was read late of a message before it is among them, and what was
    said after it is not, though it was read before that."""
    monkeypatch.setattr(limits, "BATCH", 3)

    def reads(asked):
        return BAD if 3 in asked.numbers else each_told(asked)

    run = runs(Model(otherwise=reads, decides=[decision((None, 1, 2))],
                     decides_otherwise=telling_moments)).start()
    run.say("One", "Two", "Three")
    run.run()
    run.memory.keep_moment(what="After three", note="n")
    run.memory.keep_moment(what="Otherwise", note="n", replaces="moment:1")
    run.model.otherwise = each_told
    run.say("Four")
    run.run()
    assert [each.messages for each in run.episodes()] == [
        (1,), (2,), (4,), (3,)]
    assert given_moments(run)[-1] == ([1, 2, 4], [1])


def test_a_moment_that_is_replaced_while_it_is_asked_about_is_not_mistaken(
        runs):
    """What was found is said of the version that was given."""
    run = runs(Model())

    def meanwhile(asked):
        run.memory.keep_moment(what="Otherwise", note="b",
                               replaces="moment:1")
        return telling_moments(asked)

    run.model.decides.append(meanwhile)
    run.model.decides_otherwise = telling_moments
    run.say("One")
    run.memory.keep_moment(what="At first", note="a")
    run.start().run()
    versions = run.memory.read_moments(id="moment:1")["rows"]
    assert [(each["what"], each["episodes"]) for each in versions] == [
        ("Otherwise", ["episode:1"]), ("At first", ["episode:1"])]
    assert given_moments(run) == [([1], [1])] * 2


# A stop, and an end, at every place.

def _busy(asked):
    """An answer with something of everything: joins of an event and of none,
    a moment and requests."""
    if asked.function == "decide_event":
        return known(asked)
    last = [line for line in asked.part("same_day") if "event" in line]
    first, *rest = asked.episodes
    return decision(
        *[(1, first)] * bool(last), *[(None, *rest)] * (len(rest) > 1),
        moments=[(number_of(line), first) for line in asked.part("moments")
                 if line], pending=asked.episodes)


def _say_all(run):
    """Six requests, which are two batches of three, with a moment in each and
    one after them."""
    for number in range(1, 7):
        run.say(f"Do {number}")
        if number in (2, 5):
            run.memory.keep_moment(what=f"After {number}", note="n")


WHOLE = {1: (2, (2, 3, 4)), 2: (1, (5, 6))}, {
    "moment:1": (1, ["episode:1"]), "moment:2": (1, ["episode:4"])}


def _stopped_in(runs, call):
    """The state of a run that was stopped in this one of its calls of the
    deciding, and the run that went on with it."""
    first = runs(Model(otherwise=_asks_all))
    _say_all(first)
    first.start()
    first.model.decides.extend([_busy] * (call - 1))
    first.model.decides_otherwise = first.model.waits
    given = first.ask()
    for _ in range(call):
        first.model.deciding()
    first.stop()
    assert first.status(given)["state"] == "working"
    second = runs(Model(otherwise=_asks_all, decides_otherwise=_busy)).start()
    assert second.ended(given)["state"] == "completed"
    return first, second


@pytest.mark.parametrize("call", [1, 2, 3, 4])
def test_a_run_that_is_stopped_in_any_call_goes_on_with_that_call(
        runs, monkeypatch, call):
    """Of the two of each batch: nothing that is stored is asked again."""
    monkeypatch.setattr(limits, "BATCH", 3)
    first, second = _stopped_in(runs, call)
    assert (events(second), moments(second)) == WHOLE
    assert [id for id, _ in waiting(second)] == ["episode:6", "episode:4",
                                                 "episode:1"]
    assert second.model.asked == []
    asked = [(each.function, each.prompt) for each in second.model.decided]
    assert len(asked) == 5 - call
    assert asked[0] == (first.model.decided[-1].function,
                        first.model.decided[-1].prompt)


def test_a_stop_between_two_tries_of_a_decision_is_no_failure(runs):
    first = runs(Model(otherwise=_asks_all, decides=[
        ProviderUnavailable("Busy.")])).start()
    first.waits.held = True
    _say_all(first)
    given = first.ask()
    assert first.waits.reached.wait(30)
    first.stop()
    assert first.waits.asked == [10]
    assert first.status(given)["state"] == "working"
    second = runs(Model(decides_otherwise=_busy)).start()
    assert second.ended(given)["state"] == "completed"
    assert events(second) == {1: (1, (2, 3, 4, 5, 6))}


def test_a_stop_in_a_halving_leaves_what_is_done_and_cuts_the_rest_anew(
        runs):
    first = runs(Model(decides=[NO, NO, NO, decision()])).start()
    first.model.decides_otherwise = first.model.waits
    first.say(*map(str, range(5)))
    given = first.ask()
    for _ in range(5):
        first.model.deciding()
    first.stop()
    assert [each.episodes for each in first.model.decided] == [
        [1, 2, 3, 4, 5]] * 3 + [[1, 2], [3, 4, 5]]
    second = runs(Model(decides=[NO] * 8)).start()
    state = second.ended(given)
    # Each once more without what stands beside it, which are the first two.
    assert [each.episodes for each in second.model.decided] == [
        [3, 4, 5]] * 4 + [[3]] * 4 + [[4, 5]]
    assert state["state"] == "completed"


def test_what_a_stop_leaves_of_a_batch_is_asked_about_by_itself(runs,
                                                                monkeypatch):
    """And the batch after it is the one that it was."""
    monkeypatch.setattr(limits, "BATCH", 3)
    first = runs(Model(decides=[NO, NO, NO, decision()])).start()
    first.model.decides_otherwise = first.model.waits
    first.say(*map(str, range(6)))
    given = first.ask()
    for _ in range(5):
        first.model.deciding()
    first.stop()
    second = runs().start()
    assert second.ended(given)["state"] == "completed"
    assert [each.episodes for each in second.model.decided] == [
        [2, 3], [4, 5, 6]]


def _ended_at_each(runs, database, before, during):
    """Have one service after another take up the run there is, each of which
    is ended outright at one statement more than the one before it, counted
    from the first answer to a call of the function during, until one comes to
    the end of the run. Returns how many were ended so."""
    whole, ended = database._connection, 0
    for place in count(1):
        killed = []

        def answer(asked, place=place, killed=killed):
            if asked.function == during and not killed:
                database._connection, seen = killed_in(database, place,
                                                       before)
                killed.append(seen)
            return _busy(asked)

        each = runs(Model(otherwise=_asks_all,
                          decides_otherwise=answer)).start()
        while each.itself._thread.is_alive() and \
                "consolidation_ended" not in dict(each.log.lines):
            each.itself._thread.join(0.002)
        alive = each.itself._thread.is_alive()
        database._connection = whole
        if whole.in_transaction:
            whole.execute("ROLLBACK")
        if alive:
            each.stop()
            return ended
        ended += bool(killed)
        # Three ends at one step fail the run. The kill is the test's.
        whole.execute("UPDATE runs SET count = 0")


@pytest.mark.parametrize("during", ["decide", "decide_event"])
@pytest.mark.parametrize("before", [True, False])
def test_an_end_at_any_statement_after_an_answer_loses_and_doubles_nothing(
        runs, database, monkeypatch, before, during):
    """Of the transaction that stores it, and of all that comes after: the
    event of the decision, and the next batch."""
    monkeypatch.setattr(limits, "BATCH", 3)
    monkeypatch.setattr(threading, "excepthook", lambda ended: None)
    first = runs(Model(otherwise=_asks_all, decides=[Ended()]))
    _say_all(first)
    given = first.start().ask()
    first.itself._thread.join(30)
    # What keeps the answer's model takes three, and the transaction the rest.
    assert _ended_at_each(runs, database, before, during) > 10
    assert first.status(given)["state"] == "completed"
    assert (events(first), moments(first)) == WHOLE
    assert len(waiting(first)) == 3
    assert len(steps(first)) == len(steps(first, "decide_event")) == 2


# A failed run, and the one that finishes it.

GONE = ModelUnavailable("Gone.")


def _told(run):
    """Each call of either kind, by what it was about: messages, episodes, or
    the numbers of joins."""
    return [(each.function, each.numbers if each.function == "extract" else
             each.episodes if each.function == "decide" else [*each.joins])
            for each in run.model.calls]


def test_a_run_reads_first_and_then_goes_on_at_the_batch_of_the_failed_one(
        runs, monkeypatch):
    """And decides about what was said since after all that this one had
    left."""
    monkeypatch.setattr(limits, "BATCH", 2)
    run = runs(Model(otherwise=telling, decides=[by_topic, GONE],
                     decides_otherwise=by_topic)).start()
    run.say("The boat", "The pier", "The shed", "A boat")
    failed = run.run()
    assert (failed["state"], failed["step"], failed["done"],
            failed["total"]) == ("failed", "decide", 2, 3)
    run.say(*[f"The thing{number}" for number in range(100)])
    count = len(run.model.calls)
    state = run.run()
    assert state["state"] == "completed" and state["messages"] == 104
    told = _told(run)[count:]
    assert told[:4] == [("extract", [*range(5, 105)]), ("decide", [3, 4]),
                        ("decide_event", [1]), ("decide", [5, 6])]
    assert [numbers for _, numbers in told[3:]] == [
        [number, number + 1] for number in range(5, 105, 2)]
    assert state["done"] == state["total"] == len(told)
    assert events(run) == {1: (1, (1, 4))}


def test_a_model_that_decides_nothing_keeps_no_run_from_what_is_new(
        runs, monkeypatch):
    """Whatever batches the runs before it had left: what is said is read by
    the first run that has it."""
    monkeypatch.setattr(limits, "BATCH", 4)
    run = runs(Model(decides_otherwise=NO)).start()
    for number in range(1, 4):
        run.say(*["a"] * 20)
        assert run.run()["failure"]["kind"] == "output_refused"
        assert run.read() == [*range(1, 20 * number + 1)]


def test_an_event_that_a_failed_run_left_is_written_once_all_is_read(runs):
    """And before anything more is decided about."""
    run = runs(Model(decides=[decision((None, 1, 2)), GONE])).start()
    run.say("One", "Two")
    assert run.run()["step"] == "decide_event"
    run.say("Three")
    assert run.run()["state"] == "completed"
    assert _told(run)[3:] == [("extract", [3]), ("decide_event", [1]),
                              ("decide", [3])]
    assert events(run) == {1: (1, (1, 2))}


def test_where_the_failed_run_was_still_reading_all_is_read_first(runs):
    long = "word " * 1504
    run = runs(Model(each_told, GONE)).start()
    run.say(long, long)
    assert run.run()["step"] == "extract"
    run.say("Three")
    run.run()
    assert _told(run)[2:] == [("extract", [2]), ("extract", [3]),
                              ("decide", [1, 2, 3])]


def test_a_run_whose_episodes_are_all_decided_about_asks_nothing(
        runs, monkeypatch):
    """One whose last word alone could not be written."""
    run = runs(Model(decides=[decision((None, 1, 2))])).start()
    run.say("One", "Two")
    held, ends = consolidation._written, []

    def written(unit, end):
        if not ends:
            ends.append(end)
            raise StorageUnavailable("disk_full", "the disk is full")
        return held(unit, end)

    monkeypatch.setattr(consolidation, "_written", written)
    assert run.run()["failure"]["kind"] == "storage_failed"
    state = run.run()
    assert (state["state"], state["done"], state["total"]) == (
        "completed", 0, 0)
    assert len(run.model.calls) == 3


def test_what_a_failed_run_was_refused_is_decided_about_again(runs,
                                                              monkeypatch):
    """With what stands after it in the log, which is decided about already,
    among its candidates, and beside none of that until then; and no request
    is left to wait twice."""
    monkeypatch.setattr(limits, "BATCH", 1)
    run = runs(Model(otherwise=lambda asked: asking(*asked.numbers),
                     decides=[decision((None, 98, 99))] * 3 + [
                         decision(), GONE])).start()
    run.say("One", "Two", "Three", time=MONDAY)
    assert run.run()["step"] == "decide"
    assert [id for id, _ in waiting(run)] == ["episode:2", "episode:1"]
    run.model.decides.extend([decision(),
                              lambda asked: decision((None, 1, 2))])
    run.run()
    last, first, _ = run.model.decided[-3:]
    assert (last.episodes, _candidates(last)) == ([3], ([], []))
    assert [number_of(line) for line in last.part("same_day")] == [2]
    assert (first.episodes, _candidates(first)) == ([1], ([], [2, 3]))
    assert events(run) == {1: (1, (1, 2))}
    assert [id for id, _ in waiting(run)] == ["episode:3", "episode:2"]


@pytest.fixture
def stuck(runs, monkeypatch):
    """A run of four messages, each of which asks, in two batches, of which
    the first is refused whatever is asked. Beside it, what one run more asks
    about that is asked again: after a message, which is a batch by itself,
    and once it was given what to do before."""
    monkeypatch.setattr(limits, "BATCH", 2)
    run = runs(Model(otherwise=_asks_all, decides_otherwise=_declines)
               ).start()
    run.say(*"abcd")

    def asked(model=None):
        if model:
            run.choices.change_settings({"model": model})
        count = len(run.model.decided)
        run.say("e")
        assert run.run()["state"] == "completed"
        first, *rest = [each.episodes for each in run.model.decided[count:]
                        if each.function == "decide"]
        assert len(first) == 1 and first[0] > 4
        return rest

    assert run.run()["state"] == "completed"
    return run, asked


FIRST = [*[[1, 2]] * 3, *[[1]] * 3, *[[2]] * 3]
# The same with each once more by itself, since something stands beside them by
# then.
AGAIN = [*[[1, 2]] * 4, *[[1]] * 4, *[[2]] * 4]


def _declines(asked):
    """Whatever holds the first or the second of these."""
    return unless("dates 1.", NO, unless("dates 2.", NO, nothing_joined))(
        asked)


def test_a_batch_that_was_refused_is_asked_about_once_more_by_the_next_run(
        stuck):
    """And then only once the model is another than the last that refused it,
    each time once, though each of these runs completed; after all that nobody
    has asked about yet."""
    run, asked = stuck
    assert [each.episodes for each in run.model.decided] == [*FIRST, [3, 4]]
    assert (asked(), asked()) == (AGAIN, [])
    assert (asked("large"), asked()) == (AGAIN, [])
    assert (asked("small-2"), asked()) == (AGAIN, [])
    # By the one before that too, which is another than the last.
    assert asked("large") == AGAIN
    run.model.decides_otherwise = nothing_joined
    assert asked() == []
    assert (asked("small-2"), asked("large")) == ([[1, 2]], [])
    # Its requests have waited since it was refused.
    assert [id for id, _ in waiting(run)] == [
        f"episode:{number}" for number in range(14, 0, -1)]


def test_which_model_refused_a_batch_is_that_of_the_call_and_not_of_the_run(
        runs, stuck):
    """A run calls another once it goes on after a start: it asks about what
    the one before had refused, and what it was refused itself by the first of
    its two is asked about again by the run after it."""
    def restarted(run, model):
        """What a run asks again that is stopped as it asks about a message,
        and goes on with another model."""
        run.model.decides_otherwise = run.model.waits
        count = len(run.model.decided)
        run.say("e")
        given = run.ask()
        while not run.model.decided[count:]:
            run.model.deciding()
        run.stop()
        run.choices.change_settings({"model": model})
        last = runs(Model(decides_otherwise=_declines)).start()
        assert last.ended(given)["state"] == "completed"
        return last, [each.episodes for each in last.model.decided[1:]]

    def refused_by():
        return run.database._connection.execute(
            "SELECT DISTINCT tries, provider, model FROM refused_episodes"
        ).fetchall()

    run, asked = stuck
    assert (asked(), asked()) == (AGAIN, [])
    assert refused_by() == [(2, "claude_code", None)]
    run, again = restarted(run, "large")
    # The row of the run said that it called none by name.
    assert again == AGAIN and refused_by() == [(3, "claude_code", "large")]
    run.say("e")
    count = len(run.model.decided)
    run.run()
    assert len(run.model.decided) == count + 1


def test_what_goes_with_a_batch_that_is_not_asked_about_again_is_not_lost(
        stuck):
    """Its moment is asked about after the last batch. It is no candidate
    beside the rest while it waits since it was declined, and is one as any
    loose episode is once it waits for another reason."""
    run, asked = stuck
    asked(), asked()
    with run.database.writing() as unit:
        unit.add_moment(1, 1, NewMoment("After d", "n", MADE, 4),
                        Making(MADE, "keep_moment", None))
    run.model.decides_otherwise = telling_moments
    assert asked() == [[3, 4]]
    assert _candidates(run.model.decided[-2]) == ([], [])
    assert run.model.decided[-2].part("same_day")[0].startswith("[3] ")
    assert moments(run) == {"moment:1": (1, ["episode:3", "episode:4"])}
    # Refused for what was answered, which said no episode there is.
    run.model.decides_otherwise = lambda asked: decision((None, 98, 99)) \
        if {1, 2} & {*asked.episodes} else decision()
    assert asked("large") == FIRST
    run.model.decides_otherwise = nothing_joined
    run.model.decides.append(lambda asked: decision((None, 1, 9)))
    assert asked() == []
    assert events(run) == {1: (1, (1, 9))}
    # It is asked about again all the same, and is in that event still.
    run.model.decides.extend([decision(), decision((None, 1, 2))])
    assert asked("small-2") == [[1, 2]]
    assert events(run) == {1: (2, (1, 2, 9))}


def test_a_batch_that_is_asked_about_again_has_nothing_new_in_it(runs):
    """Though only a half of it came to be refused before the run failed: the
    other is of that batch still, and is asked about for the first time. It is
    counted no second time."""
    run = runs(Model(decides=[NO, NO, NO, NO, NO, NO, GONE])).start()
    run.say(*"ab")
    assert run.run()["step"] == "decide"
    run.say(*"cd")
    count = len(run.model.decided)
    assert run.run()["state"] == "completed"
    assert [each.episodes for each in run.model.decided[count:]] == [
        [2], [3, 4], [1]]
    assert [each["batch"] for each in steps(run)] == [
        [1, 2], [1, 2], [3, 4], [1]]


def test_what_is_asked_about_again_counts_towards_no_failure(runs,
                                                              monkeypatch):
    """Neither among what is refused nor among all that there is, so that each
    run comes to batches that nobody has asked about, and four of those are
    one too many in each. Once there are none of these the run completes, and
    has asked again about four and no more, where so many are too many: the
    next goes on with the rest."""
    monkeypatch.setattr(limits, "BATCH", 1)
    monkeypatch.setattr(limits, "AGAIN", 4)
    run = runs(Model(decides_otherwise=NO)).start()
    for said, about, asked in (
            (8, "4 of 8", range(1, 5)), (2, "4 of 6", range(5, 9)),
            (0, None, [9, 10, 1, 2, 3, 4]), (0, None, range(5, 9)),
            (1, None, [11, 9, 10])):
        run.say(*["a"] * said)
        count = len(run.model.decided)
        state = run.run()
        failure = state["failure"]
        assert (failure and failure["message"].split("about ")[1].split(
            " groups")[0]) == about
        assert [each.episodes[0] for each in run.model.decided[count:]] == [
            number for number in asked for _ in range(3)]
        assert about or state["done"] == state["total"]
    assert events(run) == {} and state["undecided"] == 11


def test_what_stands_before_something_decided_has_a_batch_of_its_own(
        runs, monkeypatch):
    """A piece that a failed run was refused, and a message that it could not
    read and the next one can. Else a batch would have two places in the
    day."""
    monkeypatch.setattr(limits, "BATCH", 3)

    def reads(asked):
        return BAD if 3 in asked.numbers else each_told(asked)

    run = runs(Model(otherwise=reads, decides_otherwise=unless(
        "message 1.", NO, unless("message 7.", GONE, nothing_joined)))
        ).start()
    run.say(*map(str, range(1, 8)))
    assert run.run()["step"] == "decide"
    assert [each.episodes for each in run.model.decided] == [
        [1, 2, 3]] * 3 + [[1]] * 3 + [[2, 3], [4, 5, 6]]
    assert run.read() == [1, 2, 4, 5, 6, 7]
    run.model.otherwise = each_told
    run.model.decides_otherwise = nothing_joined
    run.say("Eight")
    count = len(run.model.calls)
    run.run()
    # Episode 8 is of message 3, and stands before the third.
    assert _told(run)[count:] == [
        ("extract", [8]), ("extract", [3]), ("decide", [8]),
        ("decide", [4, 5, 6]), ("decide", [7]), ("decide", [1])]


@pytest.mark.parametrize("joins, held", [
    ([(1, 4), (None, 3, 5)], (1, 2, 3, 4, 5)),
    ([(None, 3, 5)], (1, 2, 3, 5)),
    ([(None, 3, 5), (None, 4, 6)], (1, 2, 3, 5))])
def test_a_join_of_a_failed_run_is_held_to_what_is_joined_by_then(runs,
                                                                  joins,
                                                                  held):
    """An event may be restored between the two. What was loose as the join
    was decided is then in that event, and the join is one with it: it is
    asked about after the one that the event had already."""
    def boat(asked):
        return known(asked, text="The boat.")

    run = runs(Model(otherwise=telling, decides=[
        decision((None, 1, 2)), boat, decision((1, 3)), boat,
        decision(*joins), GONE], decides_otherwise=boat)).start()
    run.say("The boat", "A boat")
    run.run()
    run.say("My boat", time=TUESDAY)
    run.run()
    restore(run.database, lambda: MADE, "event:1", 1)
    assert events(run) == {1: (3, (1, 2))}
    run.say("Your boat", "Her boat", "His boat", time=TUESDAY)
    assert run.run()["step"] == "decide_event"
    restore(run.database, lambda: MADE, "event:1", 2)
    run.model.decides.append(boat)
    assert run.run()["state"] == "completed"
    assert events(run)[1] == (4 + len(held) - 3, held)
    assert (2 in events(run)) is (joins[-1] == (None, 4, 6))


# The count of a step that ends the service.

@pytest.fixture
def killer(runs, database, monkeypatch):
    monkeypatch.setattr(limits, "BATCH", 1)
    runs().say("One", "Two", "Three")
    return Killer(runs, database, monkeypatch)


def _ends_deciding(killer, *decides, request=False):
    """A service that ends at the call of the deciding after these."""
    each = killer.runs(Model(decides=decides, decides_otherwise=Ended()),
                       release=killer.release).start()
    given = each.ask() if request else None
    each.itself._thread.join(30)
    assert not each.itself._thread.is_alive()
    assert len(each.model.decided) == len(decides) + 1
    return given


@pytest.mark.parametrize("where, before", [
    ("decide", [decision()]), ("decide_event", [decision(),
                                                decision((None, 1, 2))])])
def test_a_step_that_ends_the_service_is_the_first_that_the_next_run_begins(
        killer, where, before):
    """Whatever function it is of, and though a batch before it was refused
    and is to be decided about again: nothing takes the count, or clears it,
    and no start begins it once it is spent."""
    if where == "decide":
        before = [NO] * 3
    given = _ends_deciding(killer, *before, request=True)
    _ends_deciding(killer), _ends_deciding(killer)
    assert killer.count() == 3
    last = killer.start()
    state = last.ended(given)
    assert (state["step"], state["failure"]["kind"],
            state["failure"]["retryable"]) == (where, "service_fault", False)
    assert last.model.calls == []
    # Asked for by hand it is begun once more, before all else.
    last.say("Four")
    last.model.decides_otherwise = Ended()
    last.ask()
    last.itself._thread.join(30)
    [only] = last.model.calls
    assert only.function == where and killer.count() == 4
    if where == "decide":
        assert only.episodes == [2]
        # What stands before it that day is not given: it is still to come.
        assert only.part("same_day") == []
    # Stored, it is counted no more, and the rest comes after it.
    after = killer.runs(Model(), release=killer.release).start()
    if after.itself._begun.wait(30):
        after.run()
    told = _told(after)
    assert told[0] == (("decide", [2]) if where == "decide" else
                       ("decide_event", [1]))
    assert told[1] == ("extract", [4])
    assert (("decide", [1]) in told) is (where == "decide")
    assert killer.count() == 0


def test_a_join_that_is_asked_about_again_is_counted_as_at_the_first_time(
        killer):
    """Though a batch that waits stands before it, which is not valid, so that
    nothing is stored of that where nothing else is answered."""
    first = killer.runs(Model(decides=[
        *[NO] * 3, decision(), decision((None, 2, 3)), *[NO] * 3])).start()
    state = first.run()
    assert (state["state"], state["undecided"]) == ("completed", 3)

    def ends(request=False):
        each = killer.runs(Model(decides_otherwise=lambda asked: Ended()
                                 if asked.function == "decide_event" else
                                 INVALID), release=killer.release).start()
        given = each.ask() if request else None
        each.itself._thread.join(30)
        assert not each.itself._thread.is_alive()
        assert each.model.decided[-1].function == "decide_event"
        return given

    given = ends(request=True)
    for count in (1, 2):
        assert killer.count() == count
        ends()
    last = killer.start()
    failure = last.ended(given)["failure"]
    assert (failure["kind"], failure["retryable"]) == ("service_fault", False)
    assert last.model.calls == [] and killer.count() == 3
    # Asked for by hand it is the first that is begun, and then stored.
    last.model.otherwise = each_told
    assert last.run()["undecided"] == 0
    assert _told(last) == [("decide_event", [1]), ("decide", [1])]
    assert events(last) == {1: (1, (2, 3))} and killer.count() == 0


@pytest.mark.parametrize("before", [[GONE], [NO] * 5],
                         ids=["for the first time", "again"])
def test_a_join_is_counted_behind_one_of_its_batch_that_is_held_back(
        runs, database, monkeypatch, before):
    """One that is not valid, where nothing else is answered: nothing is
    stored of that, and each start asks about it once more before the one that
    ends the service. Each has a number of its own once both are stored."""
    runs().say(*"abcd")
    killer = Killer(runs, database, monkeypatch)
    killer.runs(Model(decides=[decision((None, 1, 2), (None, 3, 4)), *before]
                      )).start().run()

    def writes(then):
        """An answer that is not valid wherever the first is asked about."""
        return lambda asked: INVALID if 1 in asked.joins else then(asked)

    given, counts = None, []
    for _ in range(3):
        each = killer.runs(Model(decides_otherwise=writes(
            lambda asked: Ended()))).start()
        given = given or each.ask()
        each.itself._thread.join(30)
        assert not each.itself._thread.is_alive()
        assert _told(each)[-2:] == [("decide_event", [1]),
                                    ("decide_event", [2])]
        counts.append(killer.count())
    assert counts == [1, 2, 3]
    last = killer.start()
    failure = last.ended(given)["failure"]
    assert (failure["kind"], failure["retryable"]) == ("service_fault", False)
    assert last.model.calls == []
    # By hand, and once the second is answered, by which the first is why.
    last.model.decides_otherwise = writes(known)
    assert last.run()["undecided"] == 2 and killer.count() == 0
    assert events(last) == {1: (1, (3, 4))}
    stored = [(json.loads(answer)["joins"], call) for answer, call in
              database._connection.execute(
                  "SELECT answer, call FROM steps WHERE function = "
                  "'decide_event' ORDER BY id DESC LIMIT 2")]
    assert stored == [([2], 2), ([1], 1)]


def test_the_count_of_a_batch_comes_to_three_whatever_is_said_meanwhile(runs):
    """It is the first that each run takes up, before what is new, and so is
    counted on. Once it is done, all that was said is read, and only then is
    more decided about."""
    run = runs(Model(decides_otherwise=KeyError("a fault"))).start()
    failures = []
    for text in ("One", "Two", "Three"):
        run.say(text)
        state = run.run()
        assert state["step"] == "decide"
        failures.append(state["failure"])
    assert [(each["kind"], each["retryable"]) for each in failures] == [
        ("service_fault", True)] * 2 + [("service_fault", False)]
    assert _told(run) == [("extract", [1]), *[("decide", [1])] * 3]
    run.model.decides_otherwise = nothing_joined
    assert run.run()["state"] == "completed"
    assert _told(run)[4:] == [("decide", [1]), ("extract", [2, 3]),
                              ("decide", [2, 3])]


def test_a_step_that_no_end_is_counted_at_holds_up_nothing_that_is_new(
        runs, database, monkeypatch):
    """Though the run which finishes the failed one is itself ended before its
    first step: what is counted then is no step of the failed run's."""
    monkeypatch.setattr(threading, "excepthook", lambda ended: None)
    first = runs(Model(decides=[GONE])).start()
    first.say("One")
    assert first.run()["step"] == "decide"
    first.say("Two")

    def ends(*given):
        raise Ended

    with monkeypatch.context() as patch:
        patch.setattr("palace.core.extract.Read", ends)
        given = first.ask()
        first.itself._thread.join(30)
    with database.reading(60, lambda: False) as unit:
        assert (unit.last_run().at, unit.last_run().count) == (None, 1)
    last = runs().start()
    assert last.ended(given)["state"] == "completed"
    assert _told(last) == [("extract", [2]), ("decide", [1, 2])]


def test_an_event_that_may_be_written_again_waits_for_the_counted_batch(
        runs, monkeypatch):
    """One whose join did not stand as the failed run came to it, since an
    episode was in another event then, and is loose again by now."""
    monkeypatch.setattr(limits, "BATCH", 1)
    run = runs(Model(decides=[
        decision(), decision((None, 1, 2)), known,
        decision(), decision((None, 3, 4)), known,
        decision((2, 5)), known,
        decision((1, 5, 6)), GONE, KeyError("a fault")])).start()
    for texts in ("ab", "cd", "e"):
        run.say(*texts)
        assert run.run()["state"] == "completed"
    restore(run.database, lambda: MADE, "event:2", 1)
    run.say(*"fg")
    assert run.run()["step"] == "decide_event"
    restore(run.database, lambda: MADE, "event:2", 2)
    assert run.run()["failure"]["kind"] == "service_fault"
    restore(run.database, lambda: MADE, "event:2", 1)
    assert run.run()["state"] == "completed"
    assert _told(run)[-3:] == [("decide", [7]), ("decide", [7]),
                               ("decide_event", [1])]
    assert events(run)[1] == (2, (1, 2, 5, 6))


def test_a_batch_has_the_count_of_a_half_that_it_holds(runs, killer,
                                                       monkeypatch):
    """A batch that waits is asked about again whole, once the model is
    another, and that has the half in it which ended the service."""
    monkeypatch.setattr(limits, "BATCH", 30)
    first = runs(Model(decides_otherwise=NO)).start()
    first.say("Four")
    assert first.run()["state"] == "completed"
    # Three attempts at the whole, at its first half and at the two quarters.
    given = _ends_deciding(killer, *[NO] * 12, request=True)
    _ends_deciding(killer), _ends_deciding(killer)
    last = killer.start()
    assert last.ended(given)["failure"]["retryable"] is False
    last.choices.change_settings({"model": "large"})
    last.model.decides_otherwise = Ended()
    last.ask()
    last.itself._thread.join(30)
    assert [each.episodes for each in last.model.decided] == [[1, 2, 3, 4]]
    assert killer.count() == 4


def test_a_new_release_clears_the_count_of_a_decision_too(killer):
    given = _ends_deciding(killer, decision(), request=True)
    _ends_deciding(killer), _ends_deciding(killer)
    killer.release = "0.6.0"
    last = killer.runs(Model(), release="0.6.0").start()
    assert last.ended(given)["state"] == "completed"
    assert [each.episodes for each in last.model.decided] == [[2], [3]]


def test_the_call_about_moments_has_a_count_of_its_own(runs, database,
                                                       monkeypatch):
    """Which the batch that was refused, and is asked about again, does not
    take. The moment that would go with that batch waits for it, and is then
    asked about by itself."""
    monkeypatch.setattr(limits, "BATCH", 1)
    # The first has room beside its batch, and the second has none.
    monkeypatch.setattr(limits, "MOMENTS_GIVEN", 25)
    first = runs()
    first.say("One")
    first.memory.keep_moment(what="c", note="b")
    first.say("Two")
    for what in ("a", "w" * 60):
        first.memory.keep_moment(what=what, note="b")
    killer = Killer(runs, database, monkeypatch)
    given = _ends_deciding(killer, NO, NO, NO, decision(), request=True)
    _ends_deciding(killer), _ends_deciding(killer)
    last = killer.runs(Model(decides_otherwise=telling_moments),
                       release=killer.release).start()
    assert last.ended(given)["failure"]["retryable"] is False
    last.run()
    assert given_moments(last) == [([2], [3]), ([1], []), ([1], [1])]


def test_a_message_that_gives_more_than_a_batch_is_decided_about_in_several(
        runs, database, monkeypatch):
    """Each a step by its number, by which its count is known."""
    monkeypatch.setattr(limits, "BATCH", 2)
    monkeypatch.setattr(threading, "excepthook", lambda ended: None)
    five = answered(*(told_in(1, f"Thing {n}.") for n in range(5)),
                    told_in(2), told_in(2))
    first = runs(Model(five, decides=[NO] * 3 + [Ended()])).start()
    first.say("One", "Two")
    given = first.ask()
    first.itself._thread.join(30)
    with database.reading(60, lambda: False) as unit:
        assert (unit.last_run().at.call, unit.last_run().count) == (2, 1)
    last = runs(Model(decides=[GONE])).start()
    last.ended(given)
    last.run()
    assert [each.episodes for each in last.model.decided] == [
        [3, 4], [3, 4], [5], [6, 7], [1, 2]]
    assert database._connection.execute(
        "SELECT first_message, last_message, call FROM steps "
        "WHERE function = 'decide' ORDER BY id").fetchall() == [
        (1, 1, 1), (1, 1, 2), (1, 1, 3), (2, 2, None), (1, 1, 1)]


# What is refused.

def _all_one(asked):
    """All that is asked about together is one thing, and nothing waits."""
    return known(asked) if asked.function == "decide_event" else decision(
        (None, *asked.episodes), pending=[])


def test_a_batch_that_is_refused_is_cut_in_two_twice_at_the_most(runs):
    """Each with three attempts, the first half to its end before the second.
    What is refused still stays loose, and its request waits, whatever there
    are of instructions; and what is taken of the rest is kept."""
    run = runs(Model(otherwise=_asks_all, decides_otherwise=unless(
        "dates 3.", NO, _all_one))).start()
    run.memory.edit_instructions(0, added("Do it all."))
    run.say(*map(str, range(1, 9)))
    state = run.run()
    assert [numbers for name, numbers in _told(run)[1:]
            if name == "decide"] == [
        [*range(1, 9)]] * 3 + [[1, 2, 3, 4]] * 3 + [[1, 2]] + [
        [3, 4]] * 4 + [[5, 6, 7, 8]]
    assert events(run) == {1: (1, (1, 2)), 2: (1, (5, 6, 7, 8))}
    assert [id for id, _ in waiting(run)] == ["episode:4", "episode:3"]
    # A batch that is refused is no message that could not be read.
    assert (state["state"], state["set_aside"], state["done"],
            state["total"]) == ("completed", 0, 6, 6)
    assert [(each["batch"], each["episodes"], each["answer"] is None)
            for each in steps(run)] == [
        ([*range(1, 9)], *piece) for piece in (
            ([1, 2], False), ([3, 4], True), ([5, 6, 7, 8], False))]


def test_the_second_attempt_is_told_why_the_first_was_refused(runs):
    run = runs(Model(decides=[decision((None, 1, 9)), NO, decision()])
               ).start()
    run.say("One", "Two")
    run.run()
    reasons = [each.prompt.rsplit("</instructions>\n\n", 1)[1].split("\n")
               for each in run.model.decided]
    assert reasons[0] == ["", ""]
    assert reasons[1][1].startswith("- Join 1 (1, 9) names the episode 9")
    assert reasons[2][1] == ("- There was no answer in the form that was "
                             "asked for.")


@pytest.mark.parametrize("batches, ends", [(79, "failed"),
                                           (80, "completed")])
def test_a_run_fails_as_soon_as_more_than_one_batch_in_twenty_is_refused(
        runs, monkeypatch, batches, ends):
    """And more than three. The sentence names the model."""
    monkeypatch.setattr(limits, "BATCH", 1)

    decides = nothing_joined
    for number in range(1, 5):
        decides = unless(f"message {number}.", NO, decides)
    run = runs(Model(decides_otherwise=decides), PALACE_MODEL="small-1"
               ).start()
    run.say(*["a"] * batches)
    state = run.run()
    assert (state["state"], state["set_aside"]) == (ends, 0)
    if ends == "completed":
        return
    failure = state["failure"]
    assert (failure["kind"], failure["retryable"]) == ("output_refused", True)
    assert "The model small-1 could not tell" in failure["message"]
    assert "about 4 of 79 groups" in failure["message"]
    assert len(run.model.decided) == 12
    # The run that takes it up asks about those again, after the rest, and
    # completes though it is refused all of them once more.
    count = len(run.model.decided)
    assert run.run()["state"] == "completed"
    assert [each.episodes[0] for each in run.model.decided[count:]] == [
        *range(5, 80), *(number for number in range(1, 5) for _ in range(4))]


def test_the_bound_is_on_all_the_batches_that_the_run_finishes(runs,
                                                               monkeypatch):
    """Those that the failed run decided about are among them, as its messages
    are among the run's."""
    monkeypatch.setattr(limits, "BATCH", 1)
    monkeypatch.setattr(limits, "ASIDE", 1)
    monkeypatch.setattr(limits, "ASIDE_IN", 2)
    run = runs(Model(decides=[decision(), decision(), GONE],
                     decides_otherwise=NO)).start()
    run.say(*"abcd")
    assert run.run()["step"] == "decide"
    assert run.run()["state"] == "completed"
    run.say(*"abc")
    assert "about 2 of 3 groups" in run.run()["failure"]["message"]


def test_a_batch_of_which_two_pieces_are_refused_counts_once(runs):
    """By the batches, as a message that is read in parts does: four pieces
    are not one too many."""
    run = runs(Model(decides_otherwise=NO)).start()
    run.say(*map(str, range(1, 5)))
    state = run.run()
    assert (state["state"], len(steps(run))) == ("completed", 4)
    assert len(run.model.decided) == 21


def test_a_batch_counts_once_however_often_the_service_is_stopped_in_it(runs):
    """Between two of its pieces: what is left of it is of that batch still,
    and four that were refused of one are not four of four."""
    run, given = runs(), None
    run.say(*map(str, range(1, 9)))
    for _ in range(3):
        run = runs(Model(decides=[NO] * 9)).start()
        run.model.decides_otherwise = run.model.waits
        given = given or run.ask()
        for _ in range(10):
            run.model.deciding()
        run.stop()
    last = runs(Model(decides_otherwise=NO)).start()
    assert last.ended(given)["state"] == "completed"
    assert last.model.decided[0].episodes == [5, 6, 7, 8]
    assert [each["episodes"] for each in steps(last)] == [
        [1, 2], [3], [4], [5], [6], [7], [8]]
    assert {(*each["batch"],) for each in steps(last)} == {
        (*range(1, 9),)}


def test_an_end_just_after_one_batch_too_many_does_not_lose_that(
        runs, monkeypatch):
    """The start after it finds it in what is stored."""
    monkeypatch.setattr(limits, "BATCH", 1)
    first = runs(Model(decides_otherwise=NO)).start()
    first.say(*"abcdefgh")
    store = Running.store

    def ended_after(running, step, write):
        store(running, step, write)
        if step.function == "decide" and step.first == 4:
            raise Ended

    monkeypatch.setattr(threading, "excepthook", lambda ended: None)
    with monkeypatch.context() as patch:
        patch.setattr(Running, "store", ended_after)
        given = first.ask()
        first.itself._thread.join(30)
    assert first.status(given)["state"] == "working"
    second = runs().start()
    state = second.ended(given)
    assert state["failure"]["kind"] == "output_refused"
    assert second.model.calls == []


def test_a_join_that_is_refused_with_others_is_asked_about_alone_once(runs):
    """And then waits, while the rest are written. A host is told of it, by its
    episodes. It is asked about once more by the next run, after what is new,
    and then once at each change of the model."""
    def decides(asked):
        if asked.function == "decide":
            return decision((None, 1, 2), (None, 3, 4), (None, 5, 6))
        return NO if 2 in asked.joins else known(asked)

    run = runs(Model(decides_otherwise=decides)).start()
    run.say(*map(str, range(1, 7)))
    state = run.run()
    assert [numbers for name, numbers in _told(run)
            if name == "decide_event"] == [[1, 2, 3]] * 3 + [[1], [2], [3]]
    assert events(run) == {1: (1, (1, 2)), 2: (1, (5, 6))}
    assert (state["state"], state["done"], state["total"],
            state["undecided"]) == ("completed", 5, 5, 2)

    def asked(*said):
        count = len(run.model.calls)
        run.say(*said)
        state = run.run()
        assert (state["state"], state["undecided"]) == ("completed", len(
            {3, 4}.difference(*(held for _, held in events(run).values()))))
        return _told(run)[count:]

    run.model.decides_otherwise = lambda asked: \
        NO if asked.function == "decide_event" else decision()
    assert asked("7") == [("extract", [7]), ("decide", [7]),
                          *[("decide_event", [2])] * 3]
    assert asked("8") == [("extract", [8]), ("decide", [8])]
    run.choices.change_settings({"model": "large"})
    assert asked() == [("decide_event", [2])] * 3
    with pytest.raises(Failure, match="nothing left to try again"):
        run.ask()
    run.choices.change_settings({"model": "small-2"})
    run.model.decides_otherwise = nothing_joined
    assert asked() == [("decide_event", [2])]
    assert events(run)[3] == (1, (3, 4))
    # That it is answered is said once and for good.
    run.choices.change_settings({"model": "large"})
    with pytest.raises(Failure, match="nothing left to try again"):
        run.ask()


def test_a_join_that_was_asked_about_by_itself_is_left_after_three(runs):
    run = runs(Model(decides=[decision((None, 1, 2)), NO, NO, NO])).start()
    run.say("One", "Two")
    assert run.run()["state"] == "completed"
    assert called(run) == ["decide"] + ["decide_event"] * 3
    assert events(run) == {}


@pytest.mark.parametrize("error", [NO, INVALID], ids=["declined",
                                                      "not valid"])
def test_no_join_that_was_refused_is_lost(runs, error):
    """Sixty things, each told twice, by a model that decides and writes no
    event, and then by one that does. The next that cannot is asked about
    thirty of them in a run, and the run after it goes on with the others."""
    def decides(asked):
        return error if asked.function == "decide_event" else by_topic(asked)

    run = runs(Model(otherwise=telling, decides_otherwise=decides)).start()
    run.say(*[f"This is of thing{number % 60}" for number in range(120)])
    state = run.run()
    assert (state["state"], state["undecided"], events(run)) == (
        "completed", 120, {})
    run.run()
    run.choices.change_settings({"model": "large"})
    tried = []
    for number in range(2):
        count = len(run.model.decided)
        run.say(f"This is of rope{number}")
        state = run.run()
        assert (state["state"], state["undecided"]) == ("completed", 120)
        tried.append({(*episodes,) for each in run.model.decided[count:]
                      if each.function == "decide_event" and
                      len(each.joins) == 1 for episodes in
                      each.joins.values()})
    assert len(tried[0]) == len(tried[1]) == 30 and not tried[0] & tried[1]
    run.choices.change_settings({"model": "small-2"})
    run.model.decides_otherwise = by_topic
    state = run.run()
    assert (state["state"], state["undecided"]) == ("completed", 0)
    assert sorted(events(run).values()) == [
        (1, (number, number + 60)) for number in range(1, 61)]
    assert len(steps(run)) == 6         # Nothing is decided about twice.


def test_a_join_that_waits_is_held_to_what_a_later_batch_joined(runs):
    """What that made an event of is with it, and nothing is left to write of
    one that it took all of: it is undecided no more, and due no more."""
    def refuses(asked):
        return NO if asked.function == "decide_event" else decision()

    run = runs(Model(decides=[decision((None, 1, 2), (None, 3, 4)),
                              *[NO] * 5], decides_otherwise=refuses)).start()
    run.say(*"1234")
    assert run.run()["undecided"] == 4
    run.say(*"56")
    run.model.decides.extend([
        decision((None, 1, 5), (None, 3, 4, 6)), nothing_joined])
    # The first of the two stands still, with the event that has one of it,
    # and is refused once more, and without what that has too.
    assert run.run()["undecided"] == 1
    assert events(run) == {1: (1, (1, 5)), 2: (1, (3, 4, 6))}
    assert [each.joins for each in run.model.decided[-4:]] == [
        *[{1: [1, 2, 5]}] * 3, {1: [2]}]
    run.choices.change_settings({"model": "large"})
    run.model.decides_otherwise = nothing_joined
    count = len(run.model.decided)
    state = run.run()
    assert (state["state"], state["undecided"]) == ("completed", 0)
    assert len(run.model.decided) == count + 1
    assert events(run)[1] == (2, (1, 2, 5))
    run.choices.change_settings({"model": "small-2"})
    with pytest.raises(Failure, match="nothing left to try again"):
        run.ask()


def test_a_join_that_a_run_was_refused_is_asked_about_no_more_by_it(
        runs, monkeypatch):
    """Where it is stopped after that and goes on. The next run asks."""
    monkeypatch.setattr(limits, "BATCH", 2)
    first = runs(Model(decides=[decision((None, 1, 2)), NO, NO, NO])).start()
    first.model.decides_otherwise = first.model.waits
    first.say(*"abc")
    given = first.ask()
    for _ in range(5):
        first.model.deciding()
    first.stop()
    second = runs(Model(decides_otherwise=nothing_joined)).start()
    assert second.ended(given)["undecided"] == 2
    assert _told(second) == [("decide", [3])]
    assert second.run()["undecided"] == 0
    assert _told(second)[1:] == [("decide_event", [1])]


def test_a_run_counts_the_joins_that_it_was_refused_again_over_a_stop(
        runs, monkeypatch):
    """Four of the eight are as many as it asks about, two before the stop and
    two after it, though each start asks about what is left of them together
    first."""
    monkeypatch.setattr(limits, "AGAIN", 4)
    first = runs(Model(decides=[decision(*(
        (None, number, number + 1) for number in range(1, 16, 2)))],
        decides_otherwise=NO)).start()
    first.say(*map(str, range(1, 17)))
    assert first.run()["undecided"] == 16
    first.model.decides.extend([NO] * 5)
    first.model.decides_otherwise = first.model.waits
    count = len(first.model.decided)
    given = first.ask()
    while len(first.model.decided) < count + 6:
        first.model.deciding()
    first.stop()
    assert _told(first)[-3:] == [("decide_event", [number])
                                 for number in (1, 2, 3)]
    second = runs(Model(decides_otherwise=NO)).start()
    assert second.ended(given)["undecided"] == 16
    assert _told(second) == [*[("decide_event", [*range(3, 9)])] * 3,
                             ("decide_event", [3]), ("decide_event", [4])]


def test_a_join_that_waited_and_is_not_one_thing_waits_no_more(runs):
    """Its answer writes nothing, and is one."""
    run = runs(Model(decides=[decision((None, 1, 2)), NO, NO, NO])).start()
    run.say("a", "b")
    assert run.run()["undecided"] == 2
    run.model.decides.append(lambda asked: known(asked, 1))
    assert run.run()["undecided"] == 0 and events(run) == {}
    run.choices.change_settings({"model": "large"})
    with pytest.raises(Failure, match="nothing left to try again"):
        run.ask()


def test_joins_with_no_room_together_are_asked_about_in_several_calls(
        runs, monkeypatch):
    """And a stop between two of them loses and doubles none."""
    monkeypatch.setattr(limits, "JOINS", 120)
    joins = decision((None, 1, 2), (None, 3, 4), (None, 5, 6), (None, 7, 8))
    given, states = {}, []

    def told(asked):
        given.update(first.ask())
        states.append(first.status(given))
        return known(asked)

    first = runs(Model(decides=[joins, told])).start()
    first.model.decides_otherwise = first.model.waits
    first.say(*map(str, range(1, 9)))
    given = first.ask()
    for _ in range(3):
        first.model.deciding()
    assert first.model.decided[-1].joins == {3: [5, 6], 4: [7, 8]}
    states.append(first.status(given))
    assert [(state["step"], state["done"], state["total"])
            for state in states] == [("decide_event", 2, 4),
                                     ("decide_event", 3, 4)]
    first.stop()
    second = runs().start()
    assert second.ended(given)["done"] == 4
    assert [each.joins for each in second.model.decided] == [
        {3: [5, 6], 4: [7, 8]}]
    assert events(second) == {n: (1, (2 * n - 1, 2 * n))
                              for n in range(1, 5)}
    assert second.database._connection.execute(
        "SELECT first_message, call FROM steps WHERE function = "
        "'decide_event' ORDER BY id").fetchall() == [(1, 1), (1, 2)]


# The calls that fail.

LATE = DeadlinePassed("The call was ended at its deadline.")


@pytest.mark.parametrize("during", ["decide", "decide_event"])
@pytest.mark.parametrize("error, kind, calls", [
    (ProviderUnavailable("Busy."), "provider_unavailable", 4),
    (CallFailed("It ended."), "provider_unavailable", 4),
    (LATE, "provider_unavailable", 4),
    (GONE, "model_unavailable", 1),
    (ProviderLimited("At its limit."), "provider_limited", 1),
    (KeyError("a fault"), "service_fault", 1)],
    ids=lambda each: type(each).__name__ if isinstance(each, Exception)
    else str(each))
def test_a_call_that_fails_ends_the_run_and_leaves_nothing_loose(
        runs, error, kind, calls, during):
    """A deadline too, for which nothing is cut: the next run goes on at that
    call, and all is joined."""
    before = [decision((None, 1, 2))] * (during == "decide_event")
    run = runs(Model(decides=[*before, *[error] * calls])).start()
    run.say("One", "Two")
    state = run.run()
    assert (state["state"], state["failure"]["kind"], state["step"],
            state["failure"]["retryable"]) == ("failed", kind, during, True)
    assert called(run) == ["decide"] * len(before) + [during] * calls
    assert run.waits.asked == [10, 60, 300] * (calls == 4)
    run.model.decides.append(before[0] if during == "decide_event" else
                             decision((None, 1, 2)))
    if during == "decide_event":
        run.model.decides.clear()
    assert run.run()["state"] == "completed"
    assert events(run) == {1: (1, (1, 2))}
    with run.database.reading(60, lambda: False) as unit:
        assert unit.last_run().unanswered == 0


def test_a_batch_whose_request_is_not_valid_is_cut_and_stays_loose(runs):
    """As one that is refused to the end is, though nothing is asked for again
    as it was: but for the first such request of the run, after the waits. The
    batch after it is decided about."""
    run = runs(Model(otherwise=_asks_all, decides_otherwise=unless(
        "dates 3.", INVALID, _all_one))).start()
    run.memory.edit_instructions(0, added("Do it all."))
    run.say(*map(str, range(1, 33)))
    state = run.run()
    asked = [numbers for name, numbers in _told(run) if name == "decide"]
    assert asked[:7] == [[*range(1, 31)]] * 4 + [
        [*range(1, 16)], [*range(1, 8)], [*range(8, 16)]]
    assert asked[7:] == [[*range(16, 31)], [31, 32]]
    assert run.waits.asked == [10, 60, 300]
    assert (state["state"], state["failure"]) == ("completed", None)
    assert events(run) == {1: (1, (*range(8, 16),)), 2: (
        1, (*range(16, 31),)), 3: (1, (31, 32))}
    assert [id for id, _ in waiting(run)] == [
        f"episode:{number}" for number in range(7, 0, -1)]


def _not_taken(state):
    """That a run failed since the provider took no request of the deciding
    for a valid one, as a host is told of it."""
    failure = state["failure"]
    assert (state["state"], failure and failure["kind"]) == (
        "failed", "provider_unavailable")
    assert (failure["retryable"], failure["until"], failure["message"]) == (
        True, None, "The provider took what it was asked for a request that "
        "is not valid, as often as it was asked which of the things in the "
        "conversation are the same.")
    assert (state["unread"], state["set_aside"]) == (0, 0)
    return True


def test_a_provider_that_takes_no_request_of_the_deciding_leaves_none_loose(
        runs):
    """Whether the batches or the provider is why, nobody can tell. The run
    says that it failed, and keeps nothing of the batches; and the next, which
    is answered, joins all that is told twice in them."""
    run = runs(Model(otherwise=telling, decides_otherwise=INVALID)).start()
    run.say(*[f"This is of the thing{number % 40}" for number in range(60)])
    assert _not_taken(run.run())
    assert steps(run) == [] and events(run) == {}
    run.model.decides_otherwise = by_topic
    count = len(run.model.calls)
    assert run.run()["state"] == "completed"
    assert events(run) == {number: (1, (number, number + 40))
                           for number in range(1, 21)}
    assert [numbers for name, numbers in _told(run)[count:]
            if name == "decide"] == [[*range(1, 31)], [*range(31, 61)]]


@pytest.mark.parametrize("batches, calls", [(1, 6), (2, 9), (3, 11), (9, 11)])
def test_a_run_of_which_no_batch_is_taken_fails_however_few_they_are(
        runs, monkeypatch, batches, calls):
    """Each is cut as any other is, since a smaller one may be taken, and
    after the third in a row the run asks about no more."""
    monkeypatch.setattr(limits, "BATCH", 2)
    run = runs(Model(decides_otherwise=INVALID)).start()
    run.say(*["a"] * 2 * batches)
    assert _not_taken(run.run())
    assert len(run.model.decided) == calls
    assert [each.episodes for each in run.model.decided[:6]] == [
        *[[1, 2]] * 4, [1], [2]]
    assert run.waits.asked == [10, 60, 300]
    run.model.decides_otherwise = nothing_joined
    assert run.run()["state"] == "completed"
    assert [each.episodes for each in run.model.decided[calls:]] == [
        [number, number + 1] for number in range(1, 2 * batches, 2)]


def test_what_goes_with_a_batch_that_was_not_taken_is_not_settled_by_it(
        runs, monkeypatch):
    """Its moment is asked about by the run after it, and is not said to have
    been given, and its requests wait once they are decided about. So is a
    moment that is asked about by itself."""
    monkeypatch.setattr(limits, "BATCH", 2)
    run = runs(Model(otherwise=_asks_all, decides_otherwise=INVALID)).start()

    def given():
        return run.database._connection.execute(
            "SELECT * FROM moments_given").fetchall()

    run.say("One", "Two")
    run.memory.keep_moment(what="After two", note="n")
    assert _not_taken(run.run())
    assert given() == [] and waiting(run) == []
    run.model.decides_otherwise = telling_moments
    assert run.run()["state"] == "completed"
    assert moments(run) == {"moment:1": (1, ["episode:1", "episode:2"])}
    assert [id for id, _ in waiting(run)] == ["episode:2", "episode:1"]
    run.memory.keep_moment(what="After two too", note="n")
    run.say("Good night")
    run.model.answers.append(NOTHING)
    run.model.decides_otherwise = INVALID
    assert _not_taken(run.run())
    assert given() == [(1, 1)]
    run.model.decides_otherwise = telling_moments
    assert run.run()["state"] == "completed"
    assert given_moments(run)[-1] == ([1, 2], [2])
    assert moments(run)["moment:2"] == (1, ["episode:1", "episode:2"])


@pytest.mark.parametrize("how", ["stopped", "ended"])
@pytest.mark.parametrize("then", [INVALID, nothing_joined],
                         ids=["still not valid", "valid"])
def test_what_was_not_taken_is_as_it_was_after_a_stop_and_an_end(
        runs, database, monkeypatch, how, then):
    """In the second of three batches: the start after it asks about all of
    them, and waits no more for a request. Nothing is counted of it but the
    end."""
    monkeypatch.setattr(limits, "BATCH", 1)
    first = runs(Model(decides=[INVALID] * 4, decides_otherwise=Ended()))
    if how == "stopped":
        first.model.decides_otherwise = first.model.waits
    else:
        monkeypatch.setattr(threading, "excepthook", lambda ended: None)
    first.say(*"abc")
    given = first.start().ask()
    for _ in range(5):
        first.model.deciding()
    if how == "stopped":
        first.stop()
    first.itself._thread.join(30)
    assert first.status(given)["state"] == "working" and steps(first) == []
    second = runs(Model(decides_otherwise=then)).start()
    state = second.ended(given)
    asked = [each.episodes for each in second.model.decided]
    # The batch that the service ended in is begun before the others.
    if then is INVALID:
        assert _not_taken(state) and steps(second) == []
        assert asked == [[2]] * (how == "ended") + [[1], [2], [3]]
        assert second.waits.asked == []
        second.model.decides_otherwise = nothing_joined
        state = second.run()
        asked = [each.episodes for each in second.model.decided[-1:]]
        assert asked == [[1]] or asked == [[3]]
    else:
        assert asked == ([[2], [1], [3]] if how == "ended" else
                         [[1], [2], [3]])
    assert state["state"] == "completed"
    assert sorted(each["episodes"] for each in steps(second)) == [
        [1], [2], [3]]
    with database.reading(60, lambda: False) as unit:
        assert unit.last_run().count == 0


def test_where_the_deciding_was_answered_before_a_stop_the_batch_is_why(
        runs, monkeypatch):
    """What is stored of it says so. The rest stays loose, and the run
    completes."""
    monkeypatch.setattr(limits, "BATCH", 1)
    first = runs(Model(decides=[decision()])).start()
    first.model.decides_otherwise = first.model.waits
    first.say(*"abc")
    given = first.ask()
    first.model.deciding(), first.model.deciding()
    first.stop()
    second = runs(Model(decides_otherwise=INVALID)).start()
    assert second.ended(given)["state"] == "completed"
    assert [(each["episodes"], each["answer"] is None)
            for each in steps(second)] == [
        ([1], False), ([2], True), ([3], True)]


def test_a_provider_that_takes_none_costs_a_few_calls_a_run_and_spends_nothing(
        runs, monkeypatch):
    """However often it is asked for: what is said meanwhile is read by each
    run, and none counts against a step, so that no hand is needed once the
    provider takes a request again."""
    monkeypatch.setattr(limits, "BATCH", 1)
    run = runs(Model(decides_otherwise=INVALID)).start()
    for number in range(1, 9):
        run.say("a")
        count = len(run.model.decided)
        assert _not_taken(run.run())
        assert run.read() == [*range(1, number + 1)]
        assert len(run.model.decided) - count == 3 + min(number, 3)
        with run.database.reading(60, lambda: False) as unit:
            assert unit.last_run().count == 0
    run.model.decides_otherwise = nothing_joined
    assert run.run()["state"] == "completed"
    assert [each["episodes"] for each in steps(run)] == [
        [number] for number in range(1, 9)]


def test_a_join_that_is_not_taken_where_nothing_is_answered_is_not_left(
        runs):
    """That of a decision which a failed run had made. The run that has it to
    write reads what is new all the same, though that step had ended the
    service, and the run after it writes the event."""
    run = runs(Model(decides=[decision((None, 1, 2)), KeyError("a fault")],
                     decides_otherwise=INVALID)).start()
    run.say("One", "Two")
    assert run.run()["failure"]["kind"] == "service_fault"
    run.say("Three")
    assert _not_taken(run.run())
    assert _told(run)[3:] == [*[("decide_event", [1])] * 4, ("extract", [3]),
                              ("decide_event", [1]), *[("decide", [3])] * 2]
    assert len(steps(run)) == 1 and steps(run, "decide_event") == []
    run.model.decides_otherwise = nothing_joined
    assert run.run()["state"] == "completed"
    assert events(run) == {1: (1, (1, 2))}


def test_many_joins_that_are_not_taken_end_the_run_once_it_has_read(runs):
    """Each asked about alone, and no more than three of them, also where that
    step had ended the service and is taken up first."""
    joins = decision(*[(None, number, number + 1) for number in (1, 3, 5, 7)])
    run = runs(Model(decides=[joins, KeyError("a fault")],
                     decides_otherwise=INVALID)).start()
    run.say(*"abcdefgh")
    run.run()
    run.say("i")
    assert _not_taken(run.run())
    alone = [("decide_event", [number]) for number in (1, 2, 3)]
    assert _told(run)[3:] == [
        *[("decide_event", [1, 2, 3, 4])] * 4, *alone, ("extract", [9]),
        ("decide_event", [1, 2, 3, 4]), *alone]


def test_a_batch_that_is_not_taken_beside_one_that_is_stays_loose_as_any(
        runs, monkeypatch):
    """That the batch is why is known once any call of the deciding is
    answered, though it be the last. What waits of it is given beside none
    that comes after it, which would not be taken either, and its calls are
    known to be needed all the while."""
    monkeypatch.setattr(limits, "BATCH", 2)
    totals = []

    def decides(asked):
        state = run.status(run.ask())
        totals.append((state["done"], state["total"]))
        return unless("quagga", INVALID, by_topic)(asked)

    run = runs(Model(otherwise=telling, decides_otherwise=decides)).start()
    run.say("A quagga boat", "A quagga pier", "A quagga shed",
            "A quagga lamp", "A boat", "A shed")
    state = run.run()
    assert (state["state"], state["done"], state["total"]) == (
        "completed", 6, 6)
    assert events(run) == {} and state["undecided"] == 4
    assert [(each["episodes"], each["answer"] is None)
            for each in steps(run)] == [
        ([1], True), ([2], True), ([3], True), ([4], True), ([5, 6], False)]
    assert totals == [*[(1, 4)] * 4, (1, 5), (1, 5), (1, 5), (1, 6), (1, 6),
                      (1, 6)]
    # Once there is an answer about it, it stands beside the others again.
    run.model.decides_otherwise = by_topic
    run.say("The rope")
    count = len(run.model.calls)
    run.run()
    assert _told(run)[count:] == [
        ("extract", [7]), ("decide", [7]), ("decide", [1, 2]),
        ("decide_event", [1]), ("decide", [3, 4]), ("decide_event", [1])]
    assert events(run) == {1: (1, (1, 5)), 2: (1, (3, 6))}


def test_a_batch_that_had_an_answer_once_is_why_it_is_not_taken_after(runs):
    """An answer that was refused is one, though what is asked again with its
    reasons is not valid."""
    run = runs(Model(decides=[decision((None, 1, 9))],
                     decides_otherwise=INVALID)).start()
    run.say("One")
    assert run.run()["state"] == "completed"
    assert [each["answer"] for each in steps(run)] == [None]


def test_a_join_whose_request_is_not_valid_is_asked_about_alone_and_waits(
        runs):
    """And one that was asked about by itself waits as it is."""
    def decides(asked):
        if asked.function == "decide":
            return decision((None, 1, 2), (None, 3, 4), (None, 5, 6)) \
                if 6 in asked.episodes else decision((None, *asked.episodes))
        return unless("message 3.", INVALID, unless(
            "message 7.", INVALID, known))(asked)

    run = runs(Model(decides_otherwise=decides)).start()
    run.say(*map(str, range(1, 7)))
    assert run.run()["state"] == "completed"
    assert [numbers for name, numbers in _told(run)
            if name == "decide_event"] == [[1, 2, 3]] * 4 + [[1], [2], [3]]
    assert events(run) == {1: (1, (1, 2)), 2: (1, (5, 6))}
    run.say(*"ab")
    count = len(run.model.calls)
    assert run.run()["state"] == "completed"
    assert _told(run)[count:] == [("extract", [7, 8]), ("decide", [7, 8]),
                                  *[("decide_event", [1])] * 4,
                                  ("decide_event", [2])]
    assert len(events(run)) == 2


@pytest.mark.parametrize("during", ["decide", "decide_event"])
def test_an_answer_that_is_cut_off_is_one_that_was_refused(runs, during):
    """It is asked for again at once, with the reason."""
    cut = AnswerCutOff("Cut off.")
    joins = decision((None, 1, 2))
    run = runs(Model(decides=[cut, cut, joins] if during == "decide" else
                     [joins, cut, cut])).start()
    run.say("One", "Two")
    assert run.run()["state"] == "completed"
    assert run.waits.asked == []
    asked = [each for each in run.model.decided if each.function == during]
    assert len(asked) == 3 and "for these reasons" not in asked[0].prompt
    assert all("- The answer was cut off for its length, and may be 13,500 "
               "tokens long at most." in each.prompt for each in asked[1:])
    assert events(run) == {1: (1, (1, 2))}
    assert [facts["attempt"] for kind, facts in run.log.lines
            if kind == "model_called" and facts["function"] == during] == [
        1, 2, 3]


# What a host is told meanwhile.

def test_the_state_of_a_run_counts_what_is_known_to_be_needed(runs,
                                                              monkeypatch):
    """The segments; once they are read the batches; for a batch with joins
    the calls of these; and at the end those about moments."""
    monkeypatch.setattr(limits, "BATCH", 2)
    run = runs(segment=20)
    given, states = {}, []

    def told(answer):
        def seen(asked):
            if not given:
                given.update(run.ask())
            state = run.status(given)
            states.append((state["step"], state["done"], state["total"]))
            return answer(asked) if callable(answer) else answer
        return seen

    run.model.otherwise = told(each_told)
    run.model.decides_otherwise = told(decision())
    run.model.decides.extend(map(told, [
        NO, NO, NO, decision(), decision(), decision((None, 3, 4)), known]))
    run.say("One " * 10, "Two", "Three " * 10, "Four", "Five", "Six")
    run.start()
    monkeypatch.setattr(limits, "MOMENTS_GIVEN", 25)
    for what in ("a", "w" * 60):
        run.memory.keep_moment(what=what, note="b")
    assert run.run()["state"] == "completed"
    assert states == [
        ("extract", 0, 2), ("extract", 1, 2),
        *[("decide", 2, 5)] * 3, ("decide", 2, 6), ("decide", 3, 6),
        ("decide", 4, 6), ("decide_event", 5, 7), ("decide", 6, 7),
        ("decide", 7, 8)]
    assert [facts["function"] for kind, facts in run.log.lines
            if kind == "model_called"] == [step for step, _, _ in states]
    assert {kind for kind, _ in run.log.lines} == {
        "model_called", "consolidation_started", "consolidation_ended",
        "moment_kept"}


def test_a_run_may_be_read_beside_while_a_batch_is_put_together(runs,
                                                                monkeypatch):
    """No unit holds more than one episode's searches, and none is open while
    a model is asked."""
    run = runs(mind())
    units = Units(run, monkeypatch)
    run.model.decides_otherwise = lambda asked: by_topic(asked) \
        if not units.open else pytest.fail("a unit is open")
    run.say("The boat", "A boat", "The pier")
    run.start()
    assert run.run()["state"] == "completed"
    searches = [each for each in units.asked if "events_by_words" in each]
    assert searches == [["events_by_words", "episodes_by_words",
                         "by_name"]] * 3
