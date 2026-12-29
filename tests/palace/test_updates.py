"""What a run makes of the profiles once all is decided about: whose is told of
what, in how many calls, and what is written of the answers; what is made again
since something changed under it; what becomes of what is refused, of what has
no answer and of what a run was cut off in; and what a host is told. The
answers are the tests' own, and what is asked is read from the prompts."""

import json
import threading
from dataclasses import replace
from itertools import count

import pytest

from palace.core import limits
from palace.core.failures import Failure
from palace.core.running import Running
from palace.core.stale import flag_stale
from palace.ports.db import Profile, Source
from palace.ports.provider import (
    CallFailed,
    DeadlinePassed,
    ModelUnavailable,
    RefusedByModel,
    RequestInvalid,
)
from runs import (
    Gate,
    Model,
    Units,
    answered,
    decision,
    edit,
    known,
    new,
    number_of,
    taken_in,
    told_in,
    unless,
    updated,
)
from support import MADE, MAKING, joined, rows_of, told
from test_consolidation import Ended, killed_in

LATE = DeadlinePassed("The call was ended at its deadline.")
INVALID = RequestInvalid("The provider refused the request as not valid.")
DECLINED = RefusedByModel("The model declined.")
WORD = "quagga"


def lasting(asked):
    """An answer of extract by which each message is an episode that lasts,
    whose text is the message's own, about those that it begins with, as in
    'Mara and Joan: ...', or about the user. One that ends with a question
    asks, and one with an exclamation is the day's."""
    ids = {line.split("] ")[1].split(":")[0].split(",")[0]: number_of(line)
           for line in asked.part("entities") if line}
    people, episodes = {}, []
    for number, line in zip(asked.numbers, asked.part("messages"),
                            strict=True):
        text = line.split(": ", 1)[1]
        names = text.split(": ")[0].split(" and ") if ": " in text else []
        fresh = [name for name in names if name not in ids]
        people |= {name: new(name) for name in fresh}
        about = [ids[name] for name in names if name in ids] if names else [1]
        episodes.append(told_in(
            number, text, entities=about, subjects=about, new_entities=fresh,
            named_subjects=fresh, lasting=not text.endswith("!"),
            kind="asked" if text.endswith("?") else "said"))
    return answered(*episodes, people=people.values())


def mind(*updates, updates_otherwise=taken_in, **more):
    return Model(otherwise=lasting, updates=updates,
                 updates_otherwise=updates_otherwise, **more)


def theirs(*joins, by):
    """A decision by which these episodes change what Mara and Joan are to
    each other, so that an event that has one goes to the two."""
    return decision(*joins, relationships=[{
        "first": 2, "second": 3, "because": [f"episode:{each}"
                                             for each in by]}])


def told_of(run):
    """Each update that was asked for: whose profile it was of, and the
    records that it was told of."""
    return [(each.prompt.split("The profile is that of ")[1].split(". Today")[
        0].split(",")[0], each.told) for each in run.model.updated]


def profile(run, *names, version=None):
    return run.memory.read_profile(list(names), version)["profile"]


def rows(run, statement, *values):
    return run.database._connection.execute(statement, values).fetchall()


def waits(run):
    """What waits to be taken in, each with how often it was refused."""
    return dict(rows(run, "SELECT ifnull('event:' || event, 'episode:' || "
                          "episode), ifnull(tries, 0) FROM to_take_in "
                          "ORDER BY ifnull(event, episode)"))


def sources(run):
    """What each version of a profile rests on, by whose it is, one person's
    number or two."""
    held = {}
    for one, other, version, event, episode in rows(run, """
            SELECT ifnull(entity, first), second, version, event, episode
            FROM sources LEFT JOIN relationships ON relationships.id =
                relationship ORDER BY sources.id"""):
        held.setdefault(((one,) if other is None else (one, other), version),
                        []).append(f"event:{event}" if event else
                                   f"episode:{episode}")
    return held


def steps(run):
    """What is stored of each update, beside whose it is."""
    return [((one,) if other is None else (one, other), json.loads(answer))
            for one, other, answer in rows(
                run, "SELECT entity, other, answer FROM steps "
                     "WHERE entity IS NOT NULL ORDER BY id")]


def nothing_is_due(run):
    with pytest.raises(Failure) as raised:
        run.ask()
    return raised.value.kind == "nothing_to_consolidate"


# What goes to whom.

def test_each_profile_takes_in_what_lasts_and_goes_to_it(runs):
    """People by their numbers and then pairs, once all is decided about. What
    is only the day's and what is asked go to none, and an event goes in the
    place of its episodes. Two who had nothing together have it from then
    on."""
    run = runs(mind(decides=[decision((None, 2, 7))])).start()
    run.say("Mara and Joan: They share a flat.", "I row.", "I sneezed!",
            "Will you call me Captain?", "Joan: She bakes.",
            "Mara: She paints.", "I row still.")
    state = run.run()
    assert [each.function for each in run.model.calls] == [
        "extract", "decide", "decide_event", *["update_entity_profile"] * 3,
        "update_relationship_profile"]
    assert told_of(run) == [
        ("Ines", ["event:1"]), ("Mara", ["episode:6"]),
        ("Joan", ["episode:5"]), ("Mara and Joan", ["episode:1"])]
    assert (state["state"], state["done"], state["total"],
            state["left_stale"]) == ("completed", 7, 7, 0)
    assert profile(run, "Ines")["facts"] == "Known of 2 7."
    assert profile(run, "Joan")["facts"] == "Joan: She bakes."
    two = profile(run, "Joan", "Mara")
    assert (two["version"], two["line"], two["facts"]) == (
        1, "Two who met.", "Mara and Joan: They share a flat.")
    assert sources(run) == {
        ((1,), 2): ["event:1"], ((2,), 2): ["episode:6"],
        ((3,), 2): ["episode:5"], ((2, 3), 1): ["episode:1"]}
    assert rows(run, "SELECT made_by, made_from FROM entity_profile_versions "
                     "WHERE version = 2") == [("update_entity_profile", 1)] * 3
    assert rows(run, "SELECT made_by, made_from FROM "
                     "relationship_profile_versions") == [
        ("update_relationship_profile", None)]
    assert waits(run) == {} and nothing_is_due(run)


def test_a_step_says_what_a_profile_was_told_of_and_what_was_answered(runs):
    run = runs(mind(decides=[decision(), decision((None, 1, 3))])).start()
    run.say("I row.", "I bake.")
    run.run()
    run.say("I row still.")
    run.run()
    first, second = steps(run)
    assert first == ((1,), {
        "changed": [], "new": ["episode:1", "episode:2"], "again": False,
        "remade": False, "answer": first[1]["answer"]})
    assert first[1]["answer"]["edits"][0]["because"] == ["episode:1"]
    assert (second[1]["changed"], second[1]["new"]) == (["event:1"], [])


def test_a_run_in_which_nothing_goes_to_a_profile_asks_for_none(runs):
    run = runs(mind()).start()
    run.say("I sneezed!", "Will you call me Captain?")
    state = run.run()
    assert run.model.updated == [] and (state["done"], state["total"]) == (
        2, 2)


@pytest.mark.parametrize("names, most", [
    ("Ines", 2004), ("Leo", 2008), ("Ines and Leo", 2012), ("Mara", 2000),
    ("Ines and Mara", 2000), ("Leo and Mara", 2000), ("Mara and Joan", 2000)])
def test_each_profile_has_the_limit_of_whose_it_is(runs, monkeypatch, names,
                                                   most):
    """The user's, the agent's, that of the two, and anybody else's, though
    one of the parties is in it."""
    monkeypatch.setattr("runs.PROFILE_TOKENS",
                        limits.ProfileTokens(502, 501, 503, 500))
    run = runs(mind()).start()
    run.say("I came!")
    run.say("Yes!", sender="agent", name="Leo")
    run.say(f"{names}: They know the sea.")
    run.run()
    assert f"The profile may have {most:,} characters" in \
        run.model.updated[0].prompt


# As many calls as it needs.

def _narrow(monkeypatch, few=2):
    """Room for so many short records in a call."""
    monkeypatch.setattr(limits, "RECORDS", 24 * few)


def test_a_profile_whose_records_take_two_calls_goes_on_after_a_stop(
        runs, monkeypatch):
    """At the second, from the version that the first made."""
    _narrow(monkeypatch)
    first = runs(mind(taken_in)).start()
    first.model.updates_otherwise = first.model.waits
    first.say("I row.", "I bake.", "I sing.", "I paint.")
    given = first.ask()
    first.model.updating(), first.model.updating()
    state = first.status(given)
    assert (state["step"], state["done"], state["total"],
            state["left_stale"]) == ("update_entity_profile", 3, 4, 0)
    first.stop()
    assert waits(first) == {"episode:3": 0, "episode:4": 0}
    second = runs(mind()).start()
    assert second.ended(given)["state"] == "completed"
    assert told_of(second) == [("Ines", ["episode:3", "episode:4"])]
    assert "I bake." in second.model.updated[0].part("profile_facts")
    row = profile(second, "Ines")
    assert (row["version"], row["facts"]) == (
        3, "I row.\n\nI bake.\n\nI sing.\n\nI paint.")
    assert sources(second) == {
        ((1,), 2): ["episode:1", "episode:2"],
        ((1,), 3): ["episode:3", "episode:4"]}


def test_what_is_left_of_what_has_changed_marks_the_version_between(
        runs, monkeypatch):
    """Where that takes two calls too, so that a stop between them loses none
    of it."""
    run = runs(mind(decides=[decision(), decision(
        (None, 1, 4), (None, 2, 5), (None, 3, 6))])).start()
    run.say("I row.", "I bake.", "I sing.")
    run.run()
    _narrow(monkeypatch)
    run.say("I row still.", "I bake still.", "I sing still.")
    run.model.updates.append(taken_in)
    run.model.updates_otherwise = run.model.waits
    given = run.ask()
    for _ in range(3):
        run.model.updating()
    run.stop()
    held = profile(run, "Ines")
    assert held["version"] == 3 and held["stale"] is True
    assert "I sing." in held["facts"] and "I row." not in held["facts"]
    after = runs(mind()).start()
    assert after.ended(given)["left_stale"] == 0
    assert told_of(run)[1:] + told_of(after) == [
        ("Ines", ["episode:1", "event:1", "episode:2", "event:2"]),
        *[("Ines", ["episode:3", "event:3"])] * 2]
    assert profile(after, "Ines")["facts"] == (
        "Known of 1 4.\n\nKnown of 2 5.\n\nKnown of 3 6.")


def test_what_has_changed_comes_first_though_it_was_said_later(runs,
                                                               monkeypatch):
    """So that what one call has no room for is what the next is told of."""
    run = runs(mind(decides=[decision(), decision((None, 1, 3)), known])
               ).start()
    run.say("I row.")
    run.run()
    _narrow(monkeypatch, 1)
    run.say("I bake.", "I row still.")
    run.run()
    assert told_of(run)[1:] == [("Ines", ["episode:1", "event:1"]),
                                ("Ines", ["episode:2"])]
    assert profile(run, "Ines")["facts"] == "Known of 1 3.\n\nI bake."


def test_what_a_failed_run_left_is_taken_in_once_with_the_rest(runs):
    gone = ModelUnavailable("Gone.")
    run = runs(mind(taken_in, gone)).start()
    run.say("I row.", "Mara: She paints.", "Joan: She bakes.")
    state = run.run()
    assert (state["failure"]["kind"], state["step"]) == (
        "model_unavailable", "update_entity_profile")
    assert waits(run) == {"episode:2": 0, "episode:3": 0}
    run.say("Mara: She rows.")
    assert run.run()["state"] == "completed"
    assert told_of(run)[2:] == [("Mara", ["episode:2", "episode:4"]),
                                ("Joan", ["episode:3"])]
    assert profile(run, "Mara")["facts"] == (
        "Mara: She paints.\n\nMara: She rows.")


def test_what_is_undecided_waits_for_no_profile_until_it_is_decided(runs):
    """A batch that a completed run was refused, and an episode of a join
    whose event was."""
    run = runs(mind(decides=[
        DECLINED, DECLINED, DECLINED, DECLINED, DECLINED, DECLINED, DECLINED
        ])).start()
    run.say("I row.")
    assert run.run()["undecided"] == 1
    assert run.model.updated == []
    run.model.decides.clear()
    run.model.decides.extend([decision(), decision(), DECLINED])
    run.say("I bake.")
    assert run.run()["undecided"] == 0
    assert told_of(run) == [("Ines", ["episode:1", "episode:2"])]
    run.say("I sing.")
    run.model.decides.clear()
    run.model.decides.extend([decision((None, 1, 3)), *[DECLINED] * 3])
    assert run.run()["undecided"] == 2
    assert waits(run) == {"episode:3": 0} and len(run.model.updated) == 1
    assert run.run()["undecided"] == 0
    assert told_of(run)[1:] == [("Ines", ["episode:1", "event:1"])]


# What has changed.

def test_a_changed_event_is_given_as_the_profile_took_it_in_and_once(runs):
    """By the last version that this rests on, though there was one between,
    and as what has changed alone, though it is new as well."""
    run = runs(mind(decides=[decision(), decision((None, 1, 2)), known,
                             decision((1, 3)), known, decision((1, 4))])
               ).start()
    for text in ("I row.", "I row still."):
        run.say(text)
        run.run()
    run.say("I row well.")
    run.model.updates.append(ModelUnavailable("Gone."))
    assert run.run()["state"] == "failed"
    run.say("I row best.")
    assert run.run()["state"] == "completed"
    last = run.model.updated[-1]
    assert last.part("changed_records") == [
        "[event:1] was: Known of 1 2.", "[event:1] is now: Known of 1 2 3 4."]
    assert last.part("new_records") == []
    assert profile(run, "Ines")["facts"] == "Known of 1 2 3 4."
    assert waits(run) == {}


def test_all_that_a_profile_says_by_an_event_is_given_together(runs):
    """What it took in of the event, and each episode that it took in by
    itself and that has joined since. What is left out is told of no more."""
    run = runs(mind(decides=[
        decision(), decision((None, 1, 4)), known, decision((1, 2, 3, 5)),
        known, decision((1, 6))])).start()
    run.say("I row.", "I row at dawn.", "I row alone.")
    run.run()
    run.say("I row still.")
    run.run()
    run.say("I row well.")
    run.model.updates.append(updated)
    run.run()
    assert run.model.updated[-1].part("changed_records") == [
        "[episode:2] was: I row at dawn.", "[episode:3] was: I row alone.",
        "[event:1] was: Known of 1 4.",
        "[event:1] is now: Known of 1 2 3 4 5."]
    row = profile(run, "Ines")
    assert (row["version"], row["stale"]) == (4, False)
    assert nothing_is_due(run)
    run.say("I row best.")
    run.run()
    assert run.model.updated[-1].part("changed_records")[2:] == [
        "[event:1] was: Known of 1 4.",
        "[event:1] is now: Known of 1 2 3 4 5 6."]


def test_of_many_episodes_that_one_event_joined_the_newest_ten_are_given(
        runs):
    """As they were, so that what is given of one event fits into a call. All
    of them are answered for by it."""
    run = runs(mind(decides=[decision(), decision((None, *range(1, 14))),
                             known])).start()
    run.say(*(f"I row {number}." for number in range(1, 13)))
    run.run()
    run.model.updates.append(updated)
    run.say("I row still.")
    run.run()
    lines = run.model.updated[-1].part("changed_records")
    assert [number_of(line.replace("episode:", "")) for line in lines[:-1]
            ] == [*range(3, 13)]
    assert lines[-1].startswith("[event:1] said on 2026-12-07: Known of 1 2")
    assert waits(run) == {} and nothing_is_due(run)


@pytest.mark.parametrize("first, second, name", [
    ("Mara: She fell on the seventeenth.",
     "Joan and Mara: She fell on the fourteenth.", "Mara"),
    ("I was operated on the left knee.",
     "Mara and Ines: It was the right knee.", "Ines")],
    ids=["somebody else's", "the user's own"])
def test_what_is_put_right_of_one_person_is_put_right_in_their_profile(
        runs, first, second, name):
    """Whoever else is a subject of what puts it right. The profile of the two
    is told of nothing, since it would leave out what is of one alone."""
    run = runs(mind(decides=[decision(), decision((None, 1, 2)), known])
               ).start()
    run.say(first)
    run.run()
    run.say(second)
    assert run.run()["left_stale"] == 0
    assert told_of(run)[1:] == [(name, ["episode:1", "event:1"])]
    assert run.model.updated[-1].part("changed_records") == [
        f"[episode:1] was: {first}",
        "[event:1] said on 2026-12-07: Known of 1 2."]
    row = profile(run, name)
    assert (row["facts"], row["stale"]) == ("Known of 1 2.", False)
    assert waits(run) == {} and rows(run, "SELECT * FROM relationships") == []


def test_what_a_day_alone_told_of_others_takes_nothing_from_a_profile(runs):
    """Though it was told first. The profile has the thing by the first
    telling that lasts, and what puts it right reaches it."""
    run = runs(mind(decides=[decision(), decision(), decision((None, 1, 2, 3)),
                             known])).start()
    for text in ("Joan and Mara: They were on the stairs!",
                 "Mara: She fell on the seventeenth.",
                 "Mara: It was on the fourteenth."):
        run.say(text)
        assert run.run()["left_stale"] == 0
    assert told_of(run) == [("Mara", ["episode:2"]),
                            ("Mara", ["episode:2", "event:1"])]
    assert profile(run, "Mara")["facts"] == "Known of 1 2 3."
    assert waits(run) == {} and rows(run, "SELECT * FROM relationships") == []


def test_a_pair_that_is_named_for_a_day_alone_moves_nothing(runs):
    """The slip is put right in the profile that has it, though what was said
    beside that on the same day changes what two are to each other."""
    run = runs(mind(decides=[decision(), theirs((None, 1, 2, 3), by=[2]),
                             known])).start()
    run.say("Mara: She fell on the seventeenth.")
    run.run()
    run.say("Mara and Joan: They spoke of it!",
            "Mara and Joan: It was on the fourteenth.")
    run.run()
    assert told_of(run)[1:] == [("Mara", ["episode:1", "event:1"])]
    assert profile(run, "Mara")["facts"] == "Known of 1 2 3."
    assert rows(run, "SELECT * FROM relationships") == []


def test_an_event_that_comes_to_be_of_two_leaves_the_profile_of_one(runs):
    """By the pair that a decision names. The two take it in, and the one is
    made again, which has nothing to take in: it is told what holds now, and
    with whom that is kept."""
    run = runs(mind(decides=[decision(), theirs((None, 1, 2), by=[2]), known,
                             decision((1, 3))])).start()
    for text in ("Mara: She paints.", "Mara and Joan: They paint."):
        run.say(text)
        run.run()
    assert told_of(run)[1:] == [("Mara and Joan", ["event:1"]),
                                ("Mara", ["episode:1", "event:1"])]
    assert run.model.updated[-1].part("changed_records") == [
        "[episode:1] was: Mara: She paints.",
        "[event:1] said on 2026-12-07: Known of 1 2.",
        "[event:1] is kept with Mara and Joan now"]
    assert profile(run, "Mara")["facts"] == ""
    assert profile(run, "Mara", "Joan")["facts"] == "Known of 1 2."
    assert [step["remade"] for _, step in steps(run)] == [False, False, True]
    # And one that asks something for good is in no profile.
    run.say("Mara and Joan: Will you call them painters?")
    run.run()
    assert run.model.updated[-1].part("changed_records") == [
        "[event:1] was: Known of 1 2.", "[event:1] is now: Known of 1 2 3.",
        "[event:1] is kept in no profile now"]
    assert profile(run, "Mara", "Joan")["facts"] == ""


@pytest.mark.parametrize("answer", [taken_in, DECLINED],
                         ids=["taken in", "refused"])
def test_what_has_left_a_profile_waits_for_the_other_all_the_same(runs,
                                                                  answer):
    """Whatever the one answers that it has left, which is asked first, since
    it takes something else in; and though a stop comes between."""
    first = runs(mind(decides=[decision(), theirs((None, 1, 2), by=[2]),
                               known])).start()
    first.say("Mara: She paints.")
    first.run()
    first.say("Mara and Joan: They paint.", "Mara: She bakes.")
    first.model.updates_otherwise = lambda asked: first.model.waits(asked) \
        if asked.function == "update_relationship_profile" else \
        answer(asked) if callable(answer) else answer
    given, refused = first.ask(), answer is DECLINED
    for _ in range(7 if refused else 3):
        first.model.updating()
    first.stop()
    calls = told_of(first)[1:]
    assert calls[0] == ("Mara", ["episode:1", "event:1", "episode:3"])
    assert calls[-1] == ("Mara and Joan", ["event:1"])
    assert waits(first) == {"event:1": 0, **(
        {"episode:3": 1} if refused else {})}
    second = runs(mind()).start()
    assert second.ended(given)["state"] == "completed"
    assert told_of(second) == [("Mara and Joan", ["event:1"])]
    assert profile(second, "Mara", "Joan")["facts"] == "Known of 1 2."


def test_an_update_that_changes_nothing_writes_no_version(runs):
    """And what it was told of waits no more. But a marked profile has another
    version all the same, which nothing marks."""
    run = runs(mind(taken_in, updated, updated, decides=[
        decision(), decision(), decision((None, 1, 3))])).start()
    for text, version in (("I row.", 2), ("I bake.", 2), ("I row on.", 3)):
        run.say(text)
        assert run.run()["left_stale"] == 0
        row = profile(run, "Ines")
        assert (row["version"], row["facts"], row["stale"]) == (
            version, "I row.", False)
        assert waits(run) == {}
    assert sources(run) == {((1,), 2): ["episode:1"]}


def test_two_of_whom_nothing_is_kept_have_no_profile(runs):
    run = runs(mind(updated)).start()
    run.say("Mara and Joan: They met.")
    assert run.run()["state"] == "completed"
    assert waits(run) == {} and rows(run, "SELECT * FROM relationships") == []


# A plan whose day has passed.

def _planned(run, text, day):
    """A message that is an episode of a plan for this day."""
    def answer(asked):
        held = lasting(asked)
        held["episodes"][0]["from"] = day
        return held
    run.model.answers.append(answer)
    run.say(text)
    run.run()


def _on(day):
    return {"time": f"2026-12-{day:02}T20:30:00.000+08:00"}


def test_a_plan_whose_day_has_passed_is_told_of_once_and_beside_others(runs):
    """Once an update last made the profile before the day was over, whatever
    the user is called since; and by itself it is no reason to ask."""
    today = [7]
    run = runs(mind(), clock=lambda: MADE.replace(day=today[0])).start()
    _planned(run, "I sail on the ninth.", "2026-12-09")
    assert nothing_is_due(run)
    for day, text, passed in ((9, "I row.", 0), (10, "I bake.", 1),
                              (11, "I sing.", 0)):
        today[0] = day
        run.say(text, name=f"Ines {day}")
        run.run(**_on(day))
        lines = run.model.updated[-1].part("changed_records")
        assert lines == ["[episode:1] its day has passed: I sail on the "
                         "ninth."] * passed
        assert len(run.model.updated[-1].part("new_records")) == 1


def test_what_tells_of_the_day_it_was_said_on_is_no_plan(runs):
    """Though that is over since an update last made the profile."""
    today = [7]
    run = runs(mind(), clock=lambda: MADE.replace(day=today[0])).start()
    _planned(run, "I was at the dentist at ten.", "2026-12-07T10:00")
    today[0] = 11
    run.say("I row.")
    run.run(**_on(11))
    assert told_of(run)[1:] == [("Ines", ["episode:2"])]


def test_a_plan_that_was_never_taken_in_is_told_of_as_new(runs):
    """Though it marks the profile, and its day has passed by then."""
    run = runs(mind(*[DECLINED] * 3)).start()
    _planned(run, "I sail on the ninth.", "2026-12-09")
    assert profile(run, "Ines")["stale"] is True
    run.run(**_on(11))
    asked = run.model.updated[-1]
    assert asked.part("changed_records") == []
    assert len(asked.part("new_records")) == 1


def test_a_plan_that_was_told_again_is_one_whose_day_passes_all_the_same(
        runs):
    """Though the profile said it already, so that it rests on the first
    telling alone, and the day is that of the last."""
    today = [7]
    run = runs(mind(decides=[
        decision(), decision((None, 1, 2)),
        lambda asked: known(asked, **{"from": "2026-12-10"})]),
        clock=lambda: MADE.replace(day=today[0])).start()
    _planned(run, "I sail on the ninth.", "2026-12-09")
    run.model.updates.append(updated)
    for day, text in ((8, "I sail on the tenth."), (10, "I row."),
                      (11, "I bake."), (12, "I sing.")):
        today[0] = day
        run.say(text)
        run.run(**_on(day))
    assert [each.part("changed_records") for each in run.model.updated[2:]
            ] == [[], ["[event:1] its day has passed: Known of 1 2."], []]


def test_a_plan_that_has_left_a_profile_is_no_more_a_plan_of_its(runs):
    """Though the profile rests on it still, by the edit that took it out."""
    today = [7]
    run = runs(mind(decides=[
        decision(), theirs((None, 1, 2), by=[2]),
        lambda asked: known(asked, **{"from": "2026-12-09"})]),
        clock=lambda: MADE.replace(day=today[0])).start()
    _planned(run, "Mara: She sails on the ninth.", "2026-12-09")
    for day, text in ((8, "Mara and Joan: They sail on the ninth."),
                      (11, "Mara: She rows.")):
        today[0] = day
        run.say(text)
        run.run(**_on(day))
    assert told_of(run)[-2:] == [("Mara", ["episode:1", "event:1"]),
                                 ("Mara", ["episode:3"])]


def test_a_plan_that_is_told_otherwise_by_now_is_no_plan_whose_day_passed(
        runs):
    """An event has joined it since, which tells of no day."""
    today = [7]
    run = runs(mind(decides=[decision(), decision((None, 1, 2)), known]),
               clock=lambda: MADE.replace(day=today[0])).start()
    _planned(run, "I sail on the ninth.", "2026-12-09")
    for day, text in ((8, "I sail some day."), (11, "I row.")):
        today[0] = day
        run.say(text)
        run.run(**_on(day))
    assert told_of(run)[1:] == [("Ines", ["episode:1", "event:1"]),
                                ("Ines", ["episode:3"])]


@pytest.mark.parametrize("day, told_of_it", [("2026-12-08", True),
                                             ("2026-12-20", False)])
def test_a_plan_marks_a_profile_that_has_still_to_be_told_of_it(
        runs, day, told_of_it):
    """An event that is as the profile took it in. Where its day is still to
    come there is nothing to tell, and the profile is written as it stands."""
    run = runs(mind()).start()
    run.say("I came!")
    run.run()
    ids = [told(run.database, "Ines sails.", about=(1,), kind="said",
                lasting=True) for _ in range(2)]
    joined(run.database, *ids, text="Ines sails soon.", told_from=day)
    with run.database.writing() as unit:
        unit.wait_no_more(episodes=[1, 2])
        unit.add_profile(1, 2, Profile("The user.", "Ines sails soon."),
                         replace(
            MAKING, by="update_entity_profile", source=1,
            time=MADE.replace(day=3)))
        unit.add_sources((1,), 2, [Source(1, 1)])
        unit.mark((1,), Source(1, 1), "restore")
    assert run.run(**_on(9))["left_stale"] == 0
    assert [each.part("changed_records") for each in run.model.updated] == [
        ["[event:1] its day has passed: Ines sails soon."]] * told_of_it
    row = profile(run, "Ines")
    assert (row["version"], row["facts"]) == (
        3, "" if told_of_it else "Ines sails soon.")


def test_a_plan_that_has_no_room_is_told_of_in_the_next_call(runs,
                                                             monkeypatch):
    """Though the version between was made after its day, and a stop comes
    then."""
    today = [7]
    clock = {"clock": lambda: MADE.replace(day=today[0])}
    run = runs(mind(), **clock).start()
    for text in ("I sail on the ninth.", "I bake on the ninth."):
        _planned(run, text, "2026-12-09")
    _narrow(monkeypatch, 1)
    run.model.updates.append(taken_in)
    run.model.updates_otherwise = run.model.waits
    run.say("I sing.")
    for _ in run.model.updated:
        run.model.updating()
    today[0] = 11
    given = run.ask(**_on(11))
    run.model.updating(), run.model.updating()
    run.stop()
    after = runs(mind(), **clock).start()
    assert after.ended(given)["state"] == "completed"
    assert told_of(run)[-2:] + told_of(after) == [
        ("Ines", ["episode:1"]), *[("Ines", ["episode:2"])] * 2,
        ("Ines", ["episode:3"])]


def test_a_plan_is_told_of_once_where_a_profile_has_two_calls(runs):
    """Beside what is new to it, and not beside what is asked about again."""
    today = [7]
    run = runs(mind(), clock=lambda: MADE.replace(day=today[0])).start()
    _planned(run, "I sail on the ninth.", "2026-12-09")
    run.model.updates.extend([DECLINED] * 3)
    run.say("I row.")
    run.run()
    today[0] = 11
    run.say("I bake.")
    run.run(**_on(11))
    assert told_of(run)[-2:] == [("Ines", ["episode:1", "episode:3"]),
                                 ("Ines", ["episode:2"])]


def test_a_plan_that_was_refused_is_told_of_once_as_it_is_asked_again(runs):
    """Though no version was made since its day."""
    today = [7]
    run = runs(mind(), clock=lambda: MADE.replace(day=today[0])).start()
    _planned(run, "I sail on the ninth.", "2026-12-09")
    today[0] = 11
    run.say("I row.")
    run.model.updates.extend([DECLINED] * 5)
    run.run(**_on(11))
    assert waits(run) == {"episode:2": 1}
    run.run(**_on(11))
    assert run.model.updated[-1].part("changed_records") == [
        "[episode:1] its day has passed: I sail on the ninth."]
    assert profile(run, "Ines")["facts"] == "I row."
    assert nothing_is_due(run)


# What is refused.

def _until_nothing_is_due(run, **more):
    """Runs over nothing new, each of which completes, until none has anything
    to ask about. Returns the state of the last."""
    state = None
    for _ in range(9):
        try:
            state = run.run(**more)
        except Failure:
            return state
        assert state["state"] == "completed"
    pytest.fail("Something is due still.")


@pytest.mark.parametrize("error", [DECLINED, INVALID, {"edits": []}],
                         ids=["declined", "not valid", "not kept"])
def test_one_record_that_a_model_never_takes_waits_and_no_other_does(
        runs, error):
    """Twenty are asked about whole, then in halves twice, and what is refused
    still waits, and marks the profile. The next run cuts that down to the
    one, which is asked about once more by each other model alone."""
    run = runs(mind(updates_otherwise=unless(WORD, error, taken_in))).start()
    run.say("I row.", *(f"I do {number}." for number in range(2, 20)),
            f"I met a {WORD}.")
    # The first request of a run that is not valid is waited for, thrice.
    whole = 4 if error is INVALID else limits.ATTEMPTS
    state = run.run()
    counts = [len(each.told) for each in run.model.updated]
    assert counts == [20] * whole + [10, 10, 5, 5]
    assert (state["state"], state["left_stale"]) == ("completed", 1)
    assert waits(run) == {f"episode:{number}": 1 for number in range(16, 21)}
    assert profile(run, "Ines")["stale"] is True
    del run.model.updated[:]
    assert _until_nothing_is_due(run)["left_stale"] == 1
    assert waits(run) == {"episode:20": 2}
    assert [len(each.told) for each in run.model.updated] == [
        5] * whole + [3, 2, 1, 1]
    facts = profile(run, "Ines")["facts"].split("\n\n")
    assert len(facts) == len({*facts}) == 19 and "I do 19." in facts
    del run.model.updated[:]
    # What is new is told of without it, and marks nothing less.
    run.say("I rest.")
    assert run.run()["left_stale"] == 1
    assert told_of(run) == [("Ines", ["episode:21"])]
    run.choices.change_settings({"model": "other"})
    run.say("I came!")
    assert run.run()["left_stale"] == 1
    assert told_of(run)[1:] == [("Ines", ["episode:20"])] * whole
    assert waits(run) == {"episode:20": 3} and nothing_is_due(run)
    run.choices.change_settings({"model": "third"})
    run.model.updates_otherwise = taken_in
    assert run.run()["left_stale"] == 0
    assert waits(run) == {} and WORD in profile(run, "Ines")["facts"]


def test_what_waits_is_cut_down_to_one_however_much_it_is(runs):
    """By the run that asks about it again, in one call for each piece."""
    run = runs(mind(updates_otherwise=DECLINED)).start()
    run.say(*(f"I do {number}." for number in range(1, 13)),
            f"I met a {WORD}.")
    run.run()
    assert {*waits(run).values()} == {1} and len(waits(run)) == 13
    run.model.updates_otherwise = unless(WORD, DECLINED, taken_in)
    del run.model.updated[:]
    assert run.run()["state"] == "completed"
    assert waits(run) == {"episode:13": 2}
    assert [len(each.told) for each in run.model.updated] == [
        *[13] * 3, 7, 6, 3, 3, 2, 1]


def test_two_without_a_profile_that_is_refused_have_none_and_wait(runs):
    """A person's is as it was, and is marked by what it was refused. That of
    the two is made by what comes later, and is marked from then on. A host is
    told of it as of one that is out of date before that too."""
    run = runs(mind(updates_otherwise=unless(WORD, DECLINED, taken_in))
               ).start()
    run.say(f"Mara: She keeps a {WORD}.",
            f"Mara and Joan: They keep a {WORD}.")
    assert run.run()["left_stale"] == 2
    assert (profile(run, "Mara")["version"], profile(run, "Mara")["stale"]
            ) == (1, True)
    assert rows(run, "SELECT * FROM relationships") == []
    state = run.run()
    assert (state["state"], state["left_stale"]) == ("completed", 2)
    assert waits(run) == {"episode:1": 2, "episode:2": 2}
    assert nothing_is_due(run)
    run.say("Mara and Joan: They sing.")
    assert run.run()["left_stale"] == 2
    row = profile(run, "Mara", "Joan")
    assert (row["version"], row["facts"], row["stale"]) == (
        1, "Mara and Joan: They sing.", True)


def test_what_was_refused_marks_each_version_that_comes_after_it(runs):
    """In the same run too, where the other half of it is taken in."""
    run = runs(mind(updates_otherwise=unless(WORD, DECLINED, taken_in))
               ).start()
    run.say(f"I met a {WORD}.", "I row.", "I bake.", "I sing.")
    assert run.run()["left_stale"] == 1
    row = profile(run, "Ines")
    assert (row["version"], row["facts"], row["stale"]) == (
        3, "I row.\n\nI bake.\n\nI sing.", True)
    assert waits(run) == {"episode:1": 1}


def test_what_two_without_a_profile_were_refused_gives_a_run_to_do(runs):
    """Though nothing is new, and nothing marks a profile that is not
    there."""
    run = runs(mind(ModelUnavailable("Gone."), *[DECLINED] * 5)).start()
    run.say("Mara and Joan: They met.", "Mara and Joan: They sing.")
    # Nobody was asked yet, and then they are two that are refused.
    assert run.run()["left_stale"] == 0
    assert run.run()["left_stale"] == 1
    state = run.run()
    assert (state["state"], state["messages"], state["left_stale"]) == (
        "completed", 0, 0)
    assert waits(run) == {} and nothing_is_due(run)
    assert profile(run, "Mara", "Joan")["version"] == 1


def test_what_was_refused_comes_after_all_that_is_new(runs):
    """With nothing new beside it, and the first asked about are those that
    nobody has asked about, whoever they are of."""
    run = runs(mind(DECLINED, DECLINED, DECLINED)).start()
    run.say("I row.")
    run.run()
    run.say("I bake.", "Mara: She paints.")
    run.run()
    assert told_of(run)[3:] == [("Ines", ["episode:2"]),
                                ("Mara", ["episode:3"]),
                                ("Ines", ["episode:1"])]
    assert profile(run, "Ines")["facts"] == "I bake.\n\nI row."


def test_a_run_fails_as_soon_as_more_than_three_profiles_are_refused(runs):
    """And more than one in twenty, of those that are asked about for the
    first time: that is counted over a stop, and what is asked about again is
    not counted."""
    run = runs(mind(updates_otherwise=DECLINED)).start()
    run.say(*(f"{name}: They sing." for name in (
        "Mara", "Joan", "Rolf", "Tove", "Siri")))
    state = run.run()
    assert (state["state"], state["failure"]["kind"], state["step"],
            state["done"]) == (
        "failed", "output_refused", "update_entity_profile", 6)
    assert "4 of 5" in state["failure"]["message"]
    assert waits(run) == {**{f"episode:{number}": 1 for number in range(1, 5)},
                          "episode:5": 0}
    state = run.run()
    assert (state["state"], state["left_stale"]) == ("completed", 5)
    assert [each[0] for each in told_of(run)[12:]] == [
        *["Siri"] * 3, *["Mara"] * 3, *["Joan"] * 3, *["Rolf"] * 3,
        *["Tove"] * 3]


def _each_sings(run, *names):
    """A message about each of these people, on a day of their own."""
    run.say(*(f"{name}: They sing." for name in names))


def test_a_run_does_not_fail_twice_in_a_row_by_the_profiles(runs):
    """Its user was told once. The next counts none of them, though more that
    are new are refused, and nobody waits behind them; and the one after that
    may fail again. That holds over a stop too."""
    run = runs(mind(updates_otherwise=DECLINED)).start()
    for day, (state, unasked) in enumerate((
            ("failed", 1), ("completed", 0), ("failed", 1),
            ("completed", 0))):
        _each_sings(run, *(f"Person {day}{number}" for number in range(5)))
        ended = run.run()
        assert ended["state"] == state
        assert (ended["failure"] or {}).get("kind") == (
            "output_refused" if state == "failed" else None)
        assert [*waits(run).values()].count(0) == unasked
    _each_sings(run, *(f"Person 4{number}" for number in range(5)))
    assert run.run()["state"] == "failed"
    run.model.updates_otherwise = run.model.waits
    asked = len(run.model.updated)
    given = run.ask()
    while len(run.model.updated) == asked:
        run.model.updating()
    run.stop()
    after = runs(mind(updates_otherwise=DECLINED)).start()
    assert after.ended(given)["state"] == "completed"


@pytest.mark.parametrize("between", ["another model", "another failure",
                                     "a failure of the deciding"])
def test_a_run_may_fail_by_the_profiles_after_any_other_end(runs, database,
                                                            between):
    """It is judged afresh where it calls another model than the one that
    failed so, and where the last run failed for something else, or so but at
    another function."""
    run = runs(mind(updates_otherwise=DECLINED)).start()
    _each_sings(run, "Mara", "Joan", "Rolf", "Tove", "Siri")
    assert run.run()["failure"]["kind"] == "output_refused"
    if between == "another model":
        run.choices.change_settings({"model": "other"})
    else:
        run.say("I row!")
        run.model.answers.append(ModelUnavailable("Gone."))
        assert run.run()["failure"]["kind"] == "model_unavailable"
    if between == "a failure of the deciding":
        database._connection.executescript(
            "DROP TRIGGER runs_not_changed_once_ended; UPDATE runs SET "
            "failure = 'output_refused', function = 'decide' WHERE id = 2")
    _each_sings(run, "Edda", "Pim", "Otti", "Hal")
    state = run.run()
    assert (state["failure"]["kind"], state["step"]) == (
        "output_refused", "update_entity_profile")


def test_a_failure_says_how_many_profiles_lack_something_and_not_all(runs):
    """Each of the four took what it was told of but for one thing."""
    run = runs(mind(updates_otherwise=unless(WORD, DECLINED, taken_in))
               ).start()
    names = ("Mara", "Joan", "Rolf", "Tove", "Siri", "Edda")
    run.say(*(text for name in names for text in (
        f"{name}: They row.", f"{name}: They bake.",
        *([f"{name}: They keep a {WORD}."] if name not in names[4:] else ()))))
    state = run.run()
    assert state["failure"]["message"].partition(" could not ")[2] == (
        "bring the profiles of the people in the conversation up to date: 4 "
        "of 6 of them still lack something, about which it gave nothing that "
        "can be kept, so that another model may be needed.")
    assert profile(run, "Mara")["facts"] == (
        "Mara: They row.\n\nMara: They bake.")


def test_an_end_just_after_one_profile_too_many_does_not_lose_that(
        runs, monkeypatch):
    """The start after it finds it in what is stored, and asks no more."""
    monkeypatch.setattr(threading, "excepthook", lambda ended: None)
    first = runs(mind(updates_otherwise=DECLINED)).start()
    first.say(*(f"{name}: They sing." for name in (
        "Mara", "Joan", "Rolf", "Tove", "Siri")))
    store, stored = Running.store, []

    def ended_after(running, step, write):
        number = store(running, step, write)
        stored.append(step.whose)
        if len({*filter(None, stored)}) == 4:
            raise Ended
        return number

    with monkeypatch.context() as patch:
        patch.setattr(Running, "store", ended_after)
        given = first.ask()
        first.itself._thread.join(30)
    assert first.status(given)["state"] == "working"
    second = runs(mind()).start()
    assert second.ended(given)["failure"]["kind"] == "output_refused"
    assert second.model.calls == []


def test_what_is_asked_about_again_is_none_of_those_a_run_may_fail_by(runs):
    """Neither of the refused nor of all: ninety that wait make no model of
    one that is refused all that is new."""
    names = [f"Person {number}" for number in range(100, 195)]
    run = runs(mind(ModelUnavailable("Gone."), updates_otherwise=DECLINED)
               ).start()
    run.say(*(f"{name}: They sing." for name in names[:90]))
    run.run()
    with run.database.writing() as unit:
        unit.refuse_waiting(1, episodes=range(1, 91))
    run.say(*(f"{name}: They sing." for name in names[90:]))
    state = run.run()
    assert state["failure"]["kind"] == "output_refused"
    assert "4 of 5" in state["failure"]["message"]


def test_four_in_eighty_profiles_that_are_refused_fail_no_run(runs,
                                                              monkeypatch):
    """Nor do they as a run goes on after a stop, though most of the eighty
    are still to come then."""
    people = [f"Person {number}" for number in range(100, 180)]
    first = runs(mind(*[DECLINED] * 12)).start()
    first.model.updates_otherwise = first.model.waits
    first.say(*(f"{name}: They sing." for name in people))
    given = first.ask()
    for _ in range(13):
        first.model.updating()
    first.stop()
    second = runs(mind()).start()
    assert second.ended(given)["state"] == "completed"
    assert len(second.model.updated) == 76
    assert sorted(waits(second).values()) == [1] * 4


def test_a_run_asks_again_until_thirty_things_are_refused_once_more(runs):
    """However many wait, over a stop too. The next run goes on with the
    others."""
    run = runs(mind()).start()
    names = [f"Person {number}" for number in range(100, 200)]
    run.say(*(f"{name}: They sing." for name in names))
    run.run()
    run.say(*(f"{name}: They keep a {WORD}." for name in names[:40]))
    run.model.updates_otherwise = unless(WORD, DECLINED, taken_in)
    assert run.run()["state"] == "failed"
    for twice in (4, 34, 40):
        assert run.run()["state"] == "completed"
        assert sorted(waits(run).values()) == [1] * (40 - twice) + [2] * twice
    assert nothing_is_due(run)


# What has no answer.

def test_a_provider_that_hangs_at_the_updates_ends_the_run_at_the_third(runs):
    """After three calls, of three profiles, whatever each was to be told.
    Nothing is said of them, and the run after it asks about all."""
    run = runs(mind(taken_in, updates_otherwise=LATE)).start()
    run.say("I row.", "Mara: She paints.", "Mara: She bakes.",
            "Joan: She sings.", "Rolf: He rows.", "Tove: She sails.")
    state = run.run()
    assert (state["state"], state["failure"]["kind"], state["left_stale"],
            state["done"]) == ("failed", "provider_unavailable", 0, 3)
    assert "did not answer in time" in state["failure"]["message"]
    assert [each[0] for each in told_of(run)] == ["Ines", "Mara", "Joan",
                                                  "Rolf"]
    assert run.waits.asked == []
    assert {*waits(run).values()} == {0} and len(waits(run)) == 5
    del run.model.updated[:]
    state = run.run()
    assert (state["failure"]["kind"], state["messages"],
            len(run.model.updated)) == ("provider_unavailable", 6, 3)
    run.model.updates_otherwise = taken_in
    assert run.run()["state"] == "completed" and waits(run) == {}


def late_of(*names):
    """An answer that does not come in time for these, and else is one."""
    return lambda asked: LATE if any(
        f"The profile is that of {name}" in asked.prompt
        for name in names) else taken_in(asked)


def test_one_profile_that_is_always_late_ends_no_run(runs):
    """It is asked about in halves once another has had an answer, or once no
    other is left. From then on it costs each run one call, whatever it is to
    be told, which comes after all else."""
    run = runs(mind(updates_otherwise=late_of("Ines"))).start()
    run.say("I row.", "I bake.", "I sing.", "I sail.", "Mara: She paints.",
            "Joan: She sings.")
    state = run.run()
    assert [(name, len(held)) for name, held in told_of(run)] == [
        ("Ines", 4), ("Mara", 1), ("Ines", 2), ("Ines", 2), ("Joan", 1),
        *[("Ines", 1)] * 4]
    assert (state["state"], state["left_stale"]) == ("completed", 1)
    assert waits(run) == {f"episode:{number}": 1 for number in range(1, 5)}
    late = ("Ines", [f"episode:{number}" for number in range(1, 5)])
    for text, told in ((None, [late]), ("Joan: She rows.", [
            ("Joan", ["episode:7"]), late])):
        del run.model.updated[:]
        run.say(*filter(None, [text]))
        state = run.run()
        assert (state["state"], state["left_stale"], told_of(run)) == (
            "completed", 1, told)
    assert profile(run, "Ines")["version"] == 1


def test_an_answer_that_is_refused_shows_too_that_the_provider_gives_any(
        runs):
    """So that what was late before it is asked about in halves at once, and
    not after what is left."""
    late = late_of("Ines", "Mara")
    run = runs(mind(updates_otherwise=lambda asked: DECLINED if
                    "that of Joan." in asked.prompt else late(asked))).start()
    run.say("I row.", "I bake.", "Mara: She paints.", "Joan: She sings.",
            "Rolf: He rows.")
    assert run.run()["state"] == "completed"
    assert [(name, len(held)) for name, held in told_of(run)] == [
        ("Ines", 2), ("Mara", 1), *[("Joan", 1)] * 3, ("Ines", 1),
        ("Ines", 1), ("Rolf", 1)]


def test_what_was_late_is_asked_about_at_every_run_until_there_is_an_answer(
        runs):
    """By the same model too, since that it was says nothing of it: the other
    runs of a provider that hung are no reason to leave it. What the model
    then answers, and is not kept, is asked about once more, as what was never
    late is."""
    run = runs(mind(updates_otherwise=LATE, decides=[
        decision(), decision((None, 1, 2)), known])).start()
    run.say("I row.")
    for _ in range(3):
        state = run.run()
        assert (state["state"], state["left_stale"]) == ("completed", 1)
    assert waits(run) == {"episode:1": 3}
    for tries in (1, 2):
        run.model.updates_otherwise = DECLINED
        assert run.run()["state"] == "completed"
        assert waits(run) == {"episode:1": tries}
    assert nothing_is_due(run)
    run.choices.change_settings({"model": "other"})
    run.model.updates_otherwise = LATE
    run.run(), run.run()
    run.model.updates_otherwise = taken_in
    assert run.run()["left_stale"] == 0
    assert profile(run, "Ines")["facts"] == "I row." and waits(run) == {}
    # And so is what has changed under a profile that has nothing to take in.
    run.say("I row still.")
    run.model.updates_otherwise = LATE
    for _ in range(3):
        assert run.run()["left_stale"] == 1
    run.model.updates_otherwise = taken_in
    assert run.run()["left_stale"] == 0 and nothing_is_due(run)
    assert profile(run, "Ines")["facts"] == "Known of 1 2."


def test_what_was_late_beside_others_is_cut_down_to_one_by_the_next_run(runs):
    """So that one thing which takes too long keeps no other waiting: it alone
    is asked about at every run from then on."""
    run = runs(mind(updates_otherwise=unless(WORD, LATE, taken_in))).start()
    run.say(*(f"I do {number}." for number in range(1, 8)),
            f"I met a {WORD}.")
    run.run()
    assert waits(run) == {"episode:7": 1, "episode:8": 1}
    run.run()
    assert waits(run) == {"episode:8": 2}
    del run.model.updated[:]
    run.run()
    assert told_of(run) == [("Ines", ["episode:8"])]


def _were_late(runs, *names, **more):
    """A run each of whose people was late by itself with one thing, in the
    order in which they are named."""
    run = runs(mind(ModelUnavailable("Gone."), **more)).start()
    run.say(*(f"{name}: They sing." for name in names))
    run.run()
    with run.database.writing() as unit:
        unit.refuse_waiting(1, episodes=range(1, len(names) + 1), late=True)
    del run.model.updated[:]
    return run


def test_what_was_late_is_asked_about_the_longest_ago_first(runs):
    """Three profiles in a row that are late again end the asking and not the
    run, and the next begins with those that this one did not come to."""
    run = _were_late(runs, "Mara", "Joan", "Rolf", "Tove", "Siri",
                     updates_otherwise=LATE)
    for asked in (("Mara", "Joan", "Rolf"), ("Tove", "Siri", "Mara"),
                  ("Joan", "Rolf", "Mara")):
        del run.model.updated[:]
        assert run.run()["state"] == "completed"
        assert tuple(name for name, _ in told_of(run)) == asked


def test_what_was_late_makes_no_run_fail_that_would_not_without_it(runs):
    """Two new profiles that are late are no provider that hangs. What becomes
    of them is said before what was late is asked about, which is a third."""
    run = runs(mind(updates_otherwise=LATE)).start()
    run.say("Siri: She rows.")
    run.run()
    run.say("Mara: She rows.", "Joan: She rows.")
    state = run.run()
    assert (state["state"], state["left_stale"]) == ("completed", 3)
    assert waits(run) == {"episode:1": 2, "episode:2": 1, "episode:3": 1}
    assert [name for name, _ in told_of(run)] == ["Siri", "Mara", "Joan",
                                                  "Siri"]


@pytest.mark.parametrize("late", ["paint", WORD])
def test_what_is_late_and_what_is_refused_of_one_profile_is_due_as_late(
        runs, late):
    """Of two things that have changed under it, whichever comes first. The
    memory says one thing of both, so that they are asked about until there is
    an answer about each."""
    def answer(asked):
        told = "".join(asked.part("changed_records"))
        return taken_in(asked) if asked.function != "update_entity_profile" \
            else LATE if late in told and not (
                "paint" in told and WORD in told) else DECLINED

    run = runs(mind(decides=[decision(), theirs(
        (None, 1, 3), (None, 2, 4), by=[3, 4]), known])).start()
    run.say("Mara: She paints.", f"Mara: She keeps a {WORD}.")
    run.run()
    run.say("Mara and Joan: They sing.", "Mara and Joan: They keep it.")
    run.model.updates_otherwise = answer
    for _ in range(3):
        assert run.run()["left_stale"] == 1
        assert rows(run, "SELECT late FROM refused_profiles") == [(1,)]
    run.model.updates_otherwise = taken_in
    assert run.run()["left_stale"] == 0
    assert profile(run, "Mara")["facts"] == "" and nothing_is_due(run)


def test_what_is_new_is_taken_in_beside_what_has_changed_and_was_late(runs):
    """The version between is marked by what was late, which is told of all the
    same."""
    run = runs(mind(decides=[decision(), theirs((None, 1, 2), by=[2]), known])
               ).start()
    run.say("Mara: She paints.")
    run.run()
    run.model.updates_otherwise = late_of("Mara.")
    run.say("Mara and Joan: They paint.")
    assert run.run()["left_stale"] == 1
    run.say("Mara: She bakes.")
    run.model.updates.append(taken_in)
    assert run.run()["left_stale"] == 1
    assert profile(run, "Mara")["facts"] == (
        "Mara: She paints.\n\nMara: She bakes.")
    run.model.updates_otherwise = taken_in
    assert run.run()["left_stale"] == 0
    assert profile(run, "Mara")["facts"] == "Mara: She bakes."
    assert [step["remade"] for of, step in steps(run) if of == (2,)] == [
        False, True, False, True, True]


def test_a_plan_is_told_of_beside_what_was_late(runs):
    """Its day has passed by then, and the version that comes of the call is
    made after it."""
    today = [7]
    run = runs(mind(), clock=lambda: MADE.replace(day=today[0])).start()
    _planned(run, "I sail on the ninth.", "2026-12-09")
    run.say("I row.")
    run.model.updates.append(LATE)
    run.run()
    today[0] = 11
    assert run.run(**_on(11))["left_stale"] == 0
    assert told_of(run)[-1] == ("Ines", ["episode:1", "episode:2"])
    assert profile(run, "Ines")["facts"] == "I row."


def test_a_stop_in_what_was_late_goes_on_with_it_once(runs):
    first = _were_late(runs, "Mara", "Joan")
    first.model.updates.append(LATE)
    first.model.updates_otherwise = first.model.waits
    given = first.ask()
    while len(first.model.updated) < 2:
        first.model.updating()
    first.stop()
    second = runs(mind(updates_otherwise=LATE)).start()
    state = second.ended(given)
    assert (state["state"], state["left_stale"], told_of(second)) == (
        "completed", 2, [("Mara", ["episode:1"]), ("Joan", ["episode:2"])])
    assert waits(second) == {"episode:1": 2, "episode:2": 2}


def test_an_end_in_what_was_late_is_taken_up_before_all_else(runs,
                                                             monkeypatch):
    """So that the ends at one step are counted, though another that has no
    answer comes before it each time."""
    monkeypatch.setattr(threading, "excepthook", lambda ended: None)
    first = _were_late(runs, "Mara", "Joan")
    first.model.updates.append(LATE)
    first.model.updates_otherwise = Ended()
    given = first.ask()
    first.itself._thread.join(30)
    assert [name for name, _ in told_of(first)] == ["Mara", "Joan"]
    second = runs(mind()).start()
    assert second.ended(given)["left_stale"] == 0
    assert [name for name, _ in told_of(second)] == ["Joan", "Mara"]


def test_where_all_that_has_no_answer_waited_already_the_run_completes(runs):
    """It asks no more after the third, and what it asked about is due as it
    was."""
    run = runs(mind(updates_otherwise=DECLINED)).start()
    run.say(*(f"{name}: They sing." for name in ("Mara", "Joan", "Rolf")))
    run.run()
    run.say("I row!")
    run.model.updates_otherwise = LATE
    del run.model.updated[:]
    assert run.run()["state"] == "completed"
    assert len(run.model.updated) == 3
    assert {*waits(run).values()} == {1}
    run.model.updates_otherwise = taken_in
    assert run.run()["left_stale"] == 0 and waits(run) == {}


def test_what_is_not_valid_where_nothing_was_answered_is_said_nowhere(runs):
    """A run that has the profiles alone to do. Where it was answered anything
    at all it is refused, as by the test above."""
    run = runs(mind(ModelUnavailable("Gone."), updates_otherwise=INVALID)
               ).start()
    run.say("I row.", "I bake.")
    run.run()
    state = run.run()
    assert (state["state"], state["failure"]["kind"]) == (
        "failed", "provider_unavailable")
    assert "not valid" in state["failure"]["message"]
    assert [len(each.told) for each in run.model.updated[1:]] == [
        *[2] * 4, 1, 1]
    assert waits(run) == {"episode:1": 0, "episode:2": 0}
    assert run.itself.consolidation_status(state["task_id"])["left_stale"] == 0


def test_an_update_that_fails_is_made_again_after_the_waits(runs):
    run = runs(mind(*[CallFailed("It ended.")] * 4)).start()
    run.say("I row.")
    assert run.run()["failure"]["kind"] == "provider_unavailable"
    assert run.waits.asked == [10, 60, 300]
    assert waits(run) == {"episode:1": 0}


# A name that comes between, a stop and an end.

def test_a_name_that_comes_while_the_model_is_asked_is_kept(runs):
    """It is in the row of whom it names, and the answer makes the next
    version of the profile beside it."""
    gate = Gate(taken_in)
    run = runs(mind(gate)).start()
    run.say("I row.")
    given = run.ask()
    gate.wait()
    run.say("I came!", name="Ines Ro")
    gate.opened.set()
    assert run.ended(given)["state"] == "completed"
    row = profile(run, "Ines Ro")
    assert (row["version"], row["name"], row["other_names"], row["facts"]
            ) == (2, "Ines Ro", ["Ines"], "I row.")
    assert rows(run, "SELECT version, made_from, made_by FROM "
                     "entity_profile_versions WHERE entity = 1") == [
        (1, None, "record_message"), (2, 1, "update_entity_profile")]


def test_a_name_that_an_update_gives_is_in_the_row_of_whom_it_names(runs):
    """Beside a version of the profile where that says something else then, and
    alone where the name is all that is new: then no version is written, and
    none is marked."""
    run = runs(mind(
        lambda asked: updated(asked, edit("", "She bakes.", "episode:1"),
                              name="Mara Lund"),
        lambda asked: updated(asked, name="Mara Ro"))).start()
    run.say("Mara: She bakes.")
    run.run()
    row = profile(run, "Mara")
    assert (row["version"], row["name"], row["other_names"], row["facts"]
            ) == (2, "Mara Lund", ["Mara"], "She bakes.")
    before = rows_of(run.database._connection)
    run.say("Mara Lund: She is Mara Ro.")
    run.model.answers.append(answered(told_in(
        2, "Mara Lund is Mara Ro.", entities=[2], subjects=[2],
        lasting=True)))
    assert run.run()["left_stale"] == 0
    after = rows_of(run.database._connection)
    assert [row for row in after["entities"] if row not in before["entities"]
            ] == [(2, None, 1, "Mara Ro", '["Mara","Mara Lund"]')]
    for table in ("entity_profile_versions", "sources", "stale_marks"):
        assert after[table] == before[table]
    assert waits(run) == {} and nothing_is_due(run)
    assert profile(run, "Mara", version=1)["name"] == "Mara Ro"


def test_a_marked_profile_that_a_name_alone_comes_to_is_written_again(runs):
    """As one of which nothing else is new, so that nothing marks it."""
    run = runs(mind(lambda asked: updated(
        asked, edit("", "She rents.", "event:1")),
        lambda asked: updated(asked, name="Mara Ro"),
        decides=[decision((None, 1, 2))])).start()
    run.say("Mara: She rents.", "Mara: She rents a flat.")
    run.run()
    joined(run.database, told(run.database, "Mara rents.", messages=(1,),
                              about=(2,), lasting=True), event="event:1")
    with run.database.writing() as unit:
        flag_stale(unit, 1, 2, "restore")
    assert run.run()["left_stale"] == 0
    row = profile(run, "Mara Ro")
    assert (row["version"], row["facts"], row["stale"]) == (
        3, "She rents.", False)
    assert profile(run, "Mara Ro", version=2)["stale"]


def test_a_stop_in_a_wait_or_a_call_of_an_update_goes_on_with_it(runs):
    first = runs(mind()).start()
    first.model.updates_otherwise = first.model.waits
    first.say("I row.", "Mara: She paints.")
    given = first.ask()
    first.model.updating()
    first.stop()
    second = runs(mind()).start()
    state = second.ended(given)
    assert (state["state"], state["done"], state["total"]) == (
        "completed", 4, 4)
    assert told_of(second) == [("Ines", ["episode:1"]),
                               ("Mara", ["episode:2"])]


@pytest.mark.parametrize("before", [True, False])
@pytest.mark.parametrize("answer", [taken_in, DECLINED],
                         ids=["taken in", "refused"])
@pytest.mark.parametrize("said, told, of, version", [
    ("I row still.", ["event:1"], (1,), 3),
    ("Mara and Joan: They paint.", ["episode:2"], (2, 3), 1)],
    ids=["what has changed", "two without a profile"])
def test_an_end_at_any_statement_of_an_update_loses_and_doubles_nothing(
        runs, database, monkeypatch, before, answer, said, told, of, version):
    """The version, what it rests on, what marks it, what waits and the step
    are all there, or none of them."""
    monkeypatch.setattr(threading, "excepthook", lambda ended: None)
    monkeypatch.setattr(limits, "ATTEMPTS", 1)
    first = runs(mind(decides=[decision(), decision(*(
        [(None, 1, 2)] if of == (1,) else []))])).start()
    for text in ("I row.", said):
        first.say(text)
        first.run()
        first.model.updates.append(ModelUnavailable("Gone."))
    first.stop()
    given, whole, stood = None, database._connection, None
    for place in count(1):
        killed = []

        def answers(asked, place=place, killed=killed):
            database._connection, seen = killed_in(database, place, before)
            killed.append(seen)
            return answer(asked) if callable(answer) else answer

        each = runs(mind(updates_otherwise=answers)).start()
        given = given or each.ask()
        while each.itself._thread.is_alive() and \
                "consolidation_ended" not in dict(each.log.lines):
            each.itself._thread.join(0.002)
        database._connection = whole
        if whole.in_transaction:
            whole.execute("ROLLBACK")
        held = (len(steps(each)), waits(each), sources(each),
                rows(each, "SELECT * FROM stale_marks"))
        stood = stood or held
        if held != stood:
            break
        whole.execute("UPDATE runs SET count = 0 WHERE state = 'working'")
    refused = answer is DECLINED
    assert place > (6 if refused else 9)
    assert len(steps(each)) == 2
    assert waits(each) == ({told[0]: 1} if refused else {})
    assert ((of, version) in sources(each)) is not refused
    after = runs(mind()).start()
    if each.status(given)["state"] == "working":
        assert after.ended(given)["state"] == "completed"
        assert after.model.updated == []
    assert after.status(given)["left_stale"] == refused


def test_an_update_that_ends_the_service_three_times_is_begun_no_more(
        runs, database, monkeypatch):
    """But by a hand, and then before all else, the messages that were said
    since too. Once it is stored the rest has its turn."""
    monkeypatch.setattr(threading, "excepthook", lambda ended: None)

    def ends(*updates, ask=False):
        each = runs(mind(*updates, updates_otherwise=Ended())).start()
        given = each.ask() if ask else None
        each.itself._thread.join(30)
        assert not each.itself._thread.is_alive()
        return given

    runs(mind()).say("I row.", "Mara: She paints.", "Joan: She sings.")
    given = ends(taken_in, ask=True)
    ends(), ends()
    last = runs(mind(updates_otherwise=Ended())).start()
    state = last.ended(given)
    assert (state["step"], state["failure"]["kind"], state["failure"][
        "retryable"]) == ("update_entity_profile", "service_fault", False)
    assert last.model.calls == [] and waits(last) == {"episode:2": 0,
                                                      "episode:3": 0}
    last.say("I bake.")
    last.ask()
    last.itself._thread.join(30)
    [only] = last.model.calls
    assert "that of Mara." in only.prompt
    after = runs(mind()).start()
    after.itself._begun.wait(30)
    after.run()
    assert [each.function for each in after.model.calls][:2] == [
        "update_entity_profile", "extract"]
    assert told_of(after) == [("Mara", ["episode:2"]),
                              ("Ines", ["episode:4"]),
                              ("Joan", ["episode:3"])]


# What is made again.

def _marked(run, count, first=1):
    """So many people, each with a profile that rests on an event of their
    own, which has another version since, and with nothing to take in. The
    last is the one that was told of last."""
    database = run.database
    with database.writing() as unit:
        people = [unit.add_entity(None, f"Person {number:02}", (),
                                  Profile("Someone."), MAKING)
                  for number in range(first, first + count)]
        by = unit.last_run().number
    for number in people:
        ids = [told(database, f"{number} sings.", messages=(1,),
                    about=(number,), lasting=True) for _ in range(3)]
        event = int(joined(database, *ids[:2], text=f"{number} sang.").split(
            ":")[1])
        with database.writing() as unit:
            unit.add_profile(number, 2, Profile(
                "Someone.", f"{number} sang."), replace(
                    MAKING, by="update_entity_profile", source=1))
            unit.add_sources((number,), 2, [Source(event, 1)])
        joined(database, ids[2], event=f"event:{event}",
               text=f"{number} sings now.")
        with database.writing() as unit:
            flag_stale(unit, event, 2, by)
    return people


def test_more_than_twenty_to_make_again_take_two_runs(runs):
    """Over marks alone, with no message. The one that rests on what was said
    last comes first, and the rest stay marked."""
    run = runs(mind()).start()
    run.say("I came!")
    run.run()
    _marked(run, 23)
    state = run.run()
    assert (state["state"], state["messages"], state["done"], state["total"],
            state["left_stale"]) == ("completed", 0, 20, 20, 3)
    assert [each[0] for each in told_of(run)] == [
        f"Person {number:02}" for number in range(23, 3, -1)]
    assert profile(run, "Person 04")["facts"] == "5 sings now."
    assert run.run()["left_stale"] == 0
    assert [each[0] for each in told_of(run)[20:]] == [
        "Person 03", "Person 02", "Person 01"]
    assert nothing_is_due(run)


def test_the_twenty_are_counted_over_a_stop(runs, monkeypatch):
    monkeypatch.setattr(limits, "MADE_AGAIN", 3)
    first = runs(mind(taken_in, taken_in)).start()
    first.model.updates_otherwise = first.model.waits
    first.say("I came!")
    first.run()
    _marked(first, 5)
    given = first.ask()
    for _ in range(3):
        first.model.updating()
    first.stop()
    second = runs(mind()).start()
    assert second.ended(given)["left_stale"] == 2
    assert [each[0] for each in told_of(second)] == ["Person 03"]


def test_a_profile_that_is_made_again_in_two_calls_goes_on_after_a_stop(
        runs, monkeypatch):
    """In the same run, of which it is one of those that it may make
    again."""
    monkeypatch.setattr(limits, "MADE_AGAIN", 1)
    first = runs(mind(decides=[decision(), theirs(
        (None, 1, 3), (None, 2, 4), by=[3, 4]), known])).start()
    first.say("Mara: She paints.", "Mara: She bakes.")
    first.run()
    # Of what is kept with others now there are three lines.
    monkeypatch.setattr(limits, "RECORDS", 36)
    first.say("Mara and Joan: They paint.", "Mara and Joan: They bake.")
    first.model.updates.extend([taken_in] * 2)
    first.model.updates_otherwise = first.model.waits
    given = first.ask()
    for _ in range(4):
        first.model.updating()
    first.stop()
    assert profile(first, "Mara")["facts"] == "Mara: She bakes."
    second = runs(mind()).start()
    assert second.ended(given)["left_stale"] == 0
    assert told_of(first)[2:] + told_of(second) == [
        ("Mara", ["episode:1", "event:1"]),
        *[("Mara", ["episode:2", "event:2"])] * 2]
    assert profile(second, "Mara")["facts"] == ""


def test_a_marked_profile_is_refused_once_in_a_run_however_it_is_cut(runs):
    """So that the next run asks about it once more, all of it together."""
    run = runs(mind(decides=[decision(), theirs(
        (None, 1, 3), (None, 2, 4), by=[3, 4]), known])).start()
    run.say("Mara: She paints.", "Mara: She bakes.")
    run.run()
    run.say("Mara and Joan: They paint.", "Mara and Joan: They bake.")
    run.model.updates_otherwise = lambda asked: DECLINED if \
        asked.function == "update_entity_profile" else taken_in(asked)
    for tries, calls in ((1, [2, 2, 2, 1, 1]), (2, [2, 2, 2, 1, 1])):
        del run.model.updated[:]
        assert run.run()["left_stale"] == 1
        assert rows(run, "SELECT tries FROM refused_profiles") == [(tries,)]
        assert [len(each.part("changed_records")) // 3 for each in
                run.model.updated if each.function ==
                "update_entity_profile"] == calls
    assert nothing_is_due(run)


def test_marked_profiles_that_are_refused_end_a_run_as_others_do(runs):
    """At the fourth, and not as they are asked about again."""
    run = runs(mind(updates_otherwise=DECLINED)).start()
    run.say("I came!")
    run.run()
    _marked(run, 5)
    state = run.run()
    assert (state["failure"]["kind"], state["left_stale"], len(
        run.model.updated)) == ("output_refused", 5, 12)
    state = run.run()
    assert (state["state"], state["left_stale"], len(
        run.model.updated)) == ("completed", 5, 12 + 15)


def test_a_marked_profile_that_also_takes_something_in_is_made_once(
        runs, monkeypatch):
    """And is none of those that a run may make again."""
    monkeypatch.setattr(limits, "MADE_AGAIN", 2)
    run = runs(mind()).start()
    run.say("I came!")
    run.run()
    _marked(run, 3)
    run.say("Person 03: They bake.")
    state = run.run()
    assert (state["left_stale"], state["done"]) == (0, 5)
    assert [(name, len(held)) for name, held in told_of(run)] == [
        ("Person 03", 2), ("Person 02", 1), ("Person 01", 1)]
    assert run.model.updated[0].part("changed_records") == [
        "[event:3] was: 4 sang.", "[event:3] is now: 4 sings now."]


def test_a_profile_with_nothing_but_what_no_model_took_is_made_again(runs):
    """What waits for it is not due, so that it takes nothing in: it is one of
    the twenty, and is told of what has changed alone."""
    run = runs(mind()).start()
    run.say("I came!")
    run.run()
    [number] = _marked(run, 1)
    waiting = told(run.database, "They bake.", about=(number,), lasting=True)
    with run.database.writing() as unit:
        unit.begin_to_wait(episodes=[5])
        for _ in range(2):
            unit.refuse_waiting(1, episodes=[5])
        unit.mark((number,), Source(episode=5), 1)
    assert run.run()["left_stale"] == 1
    [(_, step)] = steps(run)
    assert waiting == "episode:5" and waits(run) == {waiting: 2}
    assert (step["remade"], step["changed"], step["new"]) == (
        True, ["event:1"], [])
    assert nothing_is_due(run)


def test_a_marked_profile_that_is_refused_is_asked_about_as_all_else_is(runs):
    """By the next run once more, and then by each other model once; and by
    any once something else has changed under it."""
    run = runs(mind(updates_otherwise=DECLINED)).start()
    run.say("I came!")
    run.run()
    [number] = _marked(run, 1)
    for asked in (3, 3):
        del run.model.updated[:]
        state = run.run()
        assert (state["state"], state["left_stale"],
                len(run.model.updated)) == ("completed", 1, asked)
    assert nothing_is_due(run)
    # What it takes in meanwhile is told of without it.
    run.say("Person 01: They bake.")
    run.model.updates.append(taken_in)
    assert run.run()["left_stale"] == 1
    assert told_of(run)[-1] == ("Person 01", ["episode:5"])
    run.choices.change_settings({"model": "other"})
    assert run.run()["left_stale"] == 1 and nothing_is_due(run)
    with run.database.writing() as unit:
        flag_stale(unit, 1, 2, "restore")
    run.model.updates_otherwise = taken_in
    assert rows(run, "SELECT * FROM refused_profiles") == []
    run.model.updates.extend([DECLINED] * 3)
    assert run.run()["left_stale"] == 1
    assert len(rows(run, "SELECT * FROM refused_profiles")) == 1
    assert run.run()["left_stale"] == 0
    assert "sings now" in profile(run, "Person 01")["facts"]
    assert rows(run, "SELECT * FROM refused_profiles") == []


def test_what_marked_a_profile_and_went_elsewhere_leaves_it_as_it_stands(
        runs):
    """What was refused of one has come to be of two since. Nothing is left to
    tell the one, whose next version says the same with no call."""
    run = runs(mind(*[DECLINED] * 6, decides=[
        decision(), theirs((None, 1, 2), by=[2]), known])).start()
    run.say("Mara: She paints.")
    assert run.run()["left_stale"] == run.run()["left_stale"] == 1
    run.say("Mara and Joan: They paint.")
    state = run.run()
    assert (state["state"], state["left_stale"]) == ("completed", 0)
    assert told_of(run)[6:] == [("Mara and Joan", ["event:1"])]
    row = profile(run, "Mara")
    assert (row["version"], row["facts"], row["stale"]) == (2, "", False)


def test_a_profile_that_nothing_marks_any_longer_gives_a_run_to_do(
        runs, monkeypatch):
    """Where the run that saw to what marked it could make none again. The
    other that is out of date is that of the two, which is not there."""
    run = runs(mind(*[DECLINED] * 6, updates_otherwise=DECLINED, decides=[
        decision((None, 1, 2)), known, theirs((1, 3), by=[3]), known])
        ).start()
    run.say("Mara: She paints.", "Mara: She paints well.")
    run.run(), run.run()
    monkeypatch.setattr(limits, "MADE_AGAIN", 0)
    run.say("Mara and Joan: They paint.")
    run.run()
    assert run.run()["left_stale"] == 2
    assert waits(run) == {"event:1": 2}
    monkeypatch.setattr(limits, "MADE_AGAIN", 20)
    asked = len(run.model.updated)
    assert run.run()["left_stale"] == 1 and nothing_is_due(run)
    assert len(run.model.updated) == asked


def test_a_host_is_told_which_update_works_and_how_many_are_known(runs):
    """The total grows by the profiles once all is decided about, by each call
    more, and by each profile that is made again."""
    gates = [Gate(taken_in) for _ in range(3)]
    run = runs(mind(*gates)).start()
    run.say("I came!")
    run.run()
    _marked(run, 1)
    run.say("I row.", "Ines and Person 01: They met.")
    given = run.ask()
    told_then = []
    for gate in gates:
        gate.wait()
        state = run.status(given)
        told_then.append((state["step"], state["done"], state["total"],
                          state["left_stale"]))
        gate.opened.set()
    assert told_then == [("update_entity_profile", 2, 4, 0),
                         ("update_relationship_profile", 3, 4, 0),
                         ("update_entity_profile", 4, 5, 0)]
    assert run.ended(given)["done"] == 5


def test_a_run_may_be_read_beside_while_the_profiles_are_looked_at(
        runs, monkeypatch):
    """What waits is asked for a few at once, whatever is asked of one profile
    in a unit of its own, and none is open while a model is asked."""
    monkeypatch.setattr(limits, "RUN_EPISODES", 2)
    run = runs(mind())
    units = Units(run, monkeypatch)
    run.model.updates_otherwise = lambda asked: taken_in(asked) \
        if not units.open else pytest.fail("a unit is open")
    run.start()
    run.say("I row.", "I bake.", "Mara: She paints.", "Joan: She sings.",
            "Rolf: He rows.")
    assert run.run()["state"] == "completed"
    assert len(run.model.updated) == 4
    given = [each for each in units.asked if "waiting" in each]
    assert given[:-1] == [["refused_joins", "waiting"]] * 3
    assert given[-1][:2] == ["end_run", "waiting"]
    few = [each.count("episode") for each in units.asked
           if "pair_named" in each and "decided_about" not in each]
    assert few == [2, 2, 1]
    assert all(each == ["people"] for each in units.asked if "people" in each)
    assert [each.count("rests_on") for each in units.asked
            if "rests_on" in each] == [1] * 4
