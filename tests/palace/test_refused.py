"""One thing that a provider does not take, or that a model declines, and all
that stands round it: a message, a part of one, an episode or a moment. The
provider judges the whole of each prompt, as a real one does, so that what it
refuses would be refused again wherever it was given beside something else.
What of it is read and decided about, in how many runs, what a host is told,
and when it is asked about again."""

import threading

import pytest

from palace.core import limits
from palace.core.events import written
from palace.core.failures import Failure
from palace.core.quoting import LEFT_OUT
from palace.ports.provider import (
    AnswerCutOff,
    DeadlinePassed,
    ProviderLimited,
    RefusedByModel,
    RequestInvalid,
)
from runs import (
    NOW,
    Model,
    answered,
    by_topic,
    decision,
    each_told,
    known,
    new,
    nothing_joined,
    number_of,
    told_in,
    unless,
)
from test_consolidation import Ended
from test_decides import (
    events,
    given_moments,
    moments,
    steps,
    telling,
    telling_moments,
)

# The one word that is taken nowhere, and a text of 27 tokens, with it or
# without.
WORD = "quagga"
SAID = "Ines walked along the harbour and said that it had rained since the " \
       "morning, and that she had no umbrella."

INVALID = RequestInvalid("The provider refused the request as not valid.")
DECLINED = RefusedByModel("The model declined.")
BOTH = pytest.mark.parametrize("error", [INVALID, DECLINED],
                               ids=["not valid", "declined"])


def saying(count, *places):
    """So many texts, with the word in those at these places, from 1."""
    return [f"{SAID} {WORD}" if place in places else SAID
            for place in range(1, count + 1)]


def until_nothing_is_due(run):
    """Runs over nothing new, each of which completes, until none has anything
    to ask about."""
    for _ in range(20):
        try:
            given = run.ask()
        except Failure as failure:
            assert "nothing left to try again" in failure.message
            return
        assert run.ended(given)["state"] == "completed"
    pytest.fail("Something is due still.")


# A message.

@BOTH
@pytest.mark.parametrize("place", [1, 10], ids=["the first", "the tenth"])
def test_a_message_that_is_taken_nowhere_holds_up_no_other(runs, error,
                                                           place):
    """Neither the reading of what is said after it nor the deciding, in the
    run that comes to it and in each after it, though it is the first of the
    log."""
    run = runs(Model(otherwise=unless(WORD, error, each_told))).start()
    for number in range(4):
        run.say(*(saying(60, place) if not number else saying(20)))
        state = run.run()
        assert (state["state"], state["unread"]) == ("completed", 1)
        assert run.read() == [each for each in range(1, 61 + 20 * number)
                              if each != place]
        assert run.loose() == []


@BOTH
@pytest.mark.parametrize("part", [1, 2, 4])
def test_a_part_that_is_taken_nowhere_holds_up_no_other_part(runs, error,
                                                             part):
    """Nor the message after it, which is given what else that one says. The
    line by which each part after the first says how the message begins, says
    it of what is taken."""
    parts = []
    for number in range(1, 5):
        word = WORD if number == part else "line"
        parts.append(f"{word} {number} {'x' * 7000} {word} {number}")
    run = runs(Model(otherwise=unless(WORD, error, each_told))).start()
    run.say("Before", "\n".join(parts), "After")
    state = run.run()
    assert (state["state"], state["set_aside"], state["unread"]) == (
        "completed", 1, 1)
    assert run.read() == [1, 2, 2, 2, 3] and run.loose() == []
    after = run.model.asked[-1]
    assert after.numbers == [3]
    held = after.part("before")
    first, last = 2 if part == 1 else 1, 3 if part == 4 else 4
    assert held[0].split("Ines: ")[1].startswith(f"line {first} xx")
    assert held[1] == LEFT_OUT and held[-1].endswith(f"x line {last}")


def test_a_message_stands_beside_the_others_again_once_it_is_read(runs):
    """By a model that takes it. That it came to no answer in time says
    nothing else of it: one that is only late is given all the while, and one
    that was declined before is not, though the last call about it was
    late."""
    run = runs(Model(otherwise=unless(WORD, DECLINED, each_told))).start()

    def before(*said):
        """The messages that are given beside the first call of a run."""
        count = len(run.model.asked)
        run.say(*said)
        run.run()
        return [number_of(line) for line in run.model.asked[count].part(
            "before")]

    before("a", f"b {WORD}", "c")
    assert before("d") == [1, 3]
    run.choices.change_settings({"model": "large"})
    run.model.otherwise = unless(WORD, DeadlinePassed("Late."), each_told)
    assert before("e") == [1, 3, 4]
    assert before("f") == [1, 3, 4, 5]
    run.model.otherwise = each_told
    assert before("g") == [1, 3, 4, 5, 6]
    assert before("h") == [*range(1, 8)] and run.read() == [*range(1, 9)]
    run.model.answers.append(DeadlinePassed("Late."))
    before("i")
    run.model.answers.append(each_told)
    assert before("j")[-1] == 9


@pytest.mark.parametrize("answer", [
    answered(told_in(999_999)), AnswerCutOff("Cut off.")],
    ids=["refused", "cut off"])
def test_a_message_that_was_not_kept_for_what_was_answered_is_given_beside(
        runs, answer):
    """Nothing in it is refused: only what the model wrote of it was."""
    run = runs(Model(*[answer] * 3)).start()
    run.say("a")
    assert run.run()["set_aside"] == 1
    run.model.answers.clear()
    run.say("b")
    run.run()
    new, again = run.model.asked[-2:]
    assert (new.numbers, again.numbers) == ([2], [1])
    assert [number_of(line) for line in new.part("before")] == [1]


def test_what_is_not_valid_where_nothing_is_answered_is_given_beside_nothing(
        runs):
    """Nobody can tell yet whether it or the provider is why, so that it is
    late; and what is said after it is asked about without it."""
    run = runs(Model(otherwise=unless(WORD, INVALID, each_told))).start()
    run.say(*saying(3, 1))
    assert run.run()["state"] == "completed" and run.read() == [2, 3]
    assert run.database._connection.execute(
        "SELECT message, tries, late, not_taken FROM set_aside").fetchall(
        ) == [(1, 0, 1, 1)]


# What stands beside a message, and is why that is not taken.

@BOTH
def test_a_word_on_the_cut_of_a_long_message_holds_up_no_other(runs, error):
    """Each of its two parts is taken, and has a half of the word. What is
    said after it is given the end of it, with the whole."""
    run = runs(Model(otherwise=unless(WORD, error, each_told))).start()
    for number in range(3):
        run.say(*["x" * 7517 + WORD + "x" * 401] * (not number), *saying(20))
        state = run.run()
        assert (state["state"], state["unread"]) == ("completed", 0)
    assert run.read() == [1, *range(1, 62)]


@BOTH
def test_a_message_that_only_the_model_before_took_holds_up_no_other(runs,
                                                                     error):
    """Each segment that it stands beside is asked about once more without it,
    and read then."""
    run = runs().start()
    run.say(*saying(60, 58))
    run.run()
    run.choices.change_settings({"model": "large"})
    run.model.otherwise = unless(WORD, error, each_told)
    calls = []
    for number in range(4):
        count = len(run.model.asked)
        run.say(*saying(20))
        state = run.run()
        assert (state["state"], state["unread"]) == ("completed", 0)
        calls.append(len(run.model.asked) - count)
    first = 5 if error is INVALID else 4
    assert calls == [first, first, 1, 1]
    assert run.read() == [*range(1, 141)]


@BOTH
def test_an_episode_that_nobody_was_asked_about_yet_holds_up_no_reading(
        runs, error):
    """As the last to name a thing, whose line it is. What is asked about once
    more has nothing beside it but the people."""
    run = runs(Model(answered(told_in(1, f"The boat is a {WORD}.",
                                      mentions=["the Petrel"])),
                     otherwise=unless(WORD, error, each_told),
                     decides_otherwise=unless(WORD, error, nothing_joined)),
               segment=20).start()
    run.say("The boat came at noon, and it rained.",
            "The boat left again, and it still rained.")
    state = run.run()
    assert (state["state"], state["unread"]) == ("completed", 0)
    beside, alone = run.model.asked[-2:]
    assert beside.numbers == alone.numbers == [2]
    assert beside.part("mentions") == [f"the Petrel: The boat is a {WORD}."]
    assert len(beside.part("before")) == 1
    assert alone.part("mentions") == alone.part("before") == []
    assert alone.part("entities") == beside.part("entities") != []


def naming(asked):
    """An answer by which each message that names Mara, or Mum, who is she,
    tells of her: by her number where the prompt says that name of anybody,
    and else as somebody new."""
    people, told = {}, []
    for number, line in zip(asked.numbers, asked.part("messages"),
                            strict=True):
        text = line.split("Ines: ", 1)[1]
        name = "Mum" if "Mum" in text else "Mara"
        there = [number_of(each) for each in asked.part("entities")
                 if name in each.split(": ")[0]]
        if name not in text:
            told.append(told_in(number, text))
        elif there:
            told.append(told_in(number, text, entities=[1, *there]))
        else:
            people[name] = new(name)
            told.append(told_in(number, text, new_entities=[name]))
    return answered(*told, people=people.values())


def people_of(run):
    """The people that the memory knows, each by the names that it has."""
    with run.database.reading(60, lambda: False) as unit:
        return [(each.profile.name, *each.profile.other_names)
                for each in unit.entities()]


@BOTH
@pytest.mark.parametrize("said", [1, 3, 4, 20])
def test_a_line_of_a_person_that_is_not_taken_holds_up_no_reading(runs, error,
                                                                  said):
    """Which the model before took, and which stands beside every segment. One
    that is not taken beside the people alone is asked about once more with no
    more than the names of those whom it names, and read then; and she whose
    line it is stays the one that she is, by any of her names."""
    run = runs(Model(answered(told_in(1, new_entities=["Mara"]), people=[
        new("Mara", "Mum", line=f"She keeps a {WORD}.")]))).start()
    run.say("Hello")
    run.run()
    run.choices.change_settings({"model": "large"})
    run.model.otherwise = unless(WORD, error, naming)
    for number, name in enumerate(("Mara", "Mum", "Nobody"), 1):
        count = len(run.model.asked)
        run.say(*[f"{name} came"] * said)
        state = run.run()
        assert (state["state"], state["unread"], state["set_aside"]) == (
            "completed", 0, 0)
        # Once with all there is, for each attempt; with the people; and with
        # their names.
        assert len(run.model.asked) - count == (6 if error is INVALID else 5)
        *_, alone, last = run.model.asked
        assert alone.part("entities") == [
            "[1] Ines: The user.", f"[2] Mara, also Mum: She keeps a {WORD}."]
        assert last.part("entities") == ["[1] Ines", *(
            ["[2] Mara, also Mum"] if name != "Nobody" else [])]
        assert last._replace(prompt="") == alone._replace(prompt="")
        assert last.part("messages") == alone.part("messages")
        assert last.part("before") == last.part("mentions") == []
    assert run.read() == [*range(1, 3 * said + 2)]
    assert people_of(run) == [("Ines",), ("Mara", "Mum")]
    assert [sorted(each.entities) for each in run.episodes()] == [
        *[[1, 2]] * (2 * said + 1), *[[1]] * said]


@BOTH
@pytest.mark.parametrize("said", [1, 3])
def test_a_name_of_a_person_that_is_not_taken_holds_up_what_names_her_alone(
        runs, error, said):
    """By that name or by another of hers. All else is read, by each run and
    in as few calls; and once a model takes the name she is the one that she
    was."""
    run = runs(Model(answered(told_in(1, new_entities=[f"Ada {WORD}"]),
                              people=[new(f"Ada {WORD}", "Mum")]))).start()
    run.say("Hello")
    run.run()
    run.choices.change_settings({"model": "large"})
    run.model.otherwise = unless(WORD, error, naming)
    for number in range(1, 4):
        count = len(run.model.asked)
        run.say(*["It rained"] * said)
        state = run.run()
        assert (state["state"], state["unread"]) == ("completed", 0)
        assert len(run.model.asked) - count == (6 if error is INVALID else 5)
        assert run.model.asked[-1].part("entities") == ["[1] Ines"]
    run.say("Mum came", "It snowed")
    state = run.run()
    assert (state["state"], state["unread"]) == ("completed", 1)
    assert run.read() == [*range(1, 3 * said + 2), 3 * said + 3]
    run.choices.change_settings({"model": "small-2"})
    run.model.otherwise = naming
    assert run.run()["unread"] == 0
    assert people_of(run) == [("Ines",), (f"Ada {WORD}", "Mum")]
    assert [sorted(each.entities) for each in run.episodes()][-1] == [1, 2]


@pytest.mark.parametrize("name, called", [
    ("Mara Vance", "Mara"), ("Mara", "Maras"), ("Marabel", "Mara"),
    ("Dr Will Vance", "Will"), ("\u7530\u4e2d\u592a\u90ce",
                              "\u7530\u4e2d\u3055\u3093")])
def test_nobody_is_made_twice_who_is_named_by_a_part_of_a_name(runs, name,
                                                               called):
    """Or by another form of it. A model that is not given her name takes her
    for somebody new, by what she is called, and nothing that the memory holds
    refuses that."""
    def reads(asked):
        [line] = asked.part("messages")
        known = [number_of(each) for each in asked.part("entities")
                 if name in each]
        return answered(told_in(asked.numbers, line, **(
            {"entities": [1, *known]} if known else
            {"new_entities": [called]})), people=[] if known else [
                new(called)])

    run = runs(Model(answered(told_in(1, new_entities=[name]), people=[
        new(name, line=f"She keeps a {WORD}.")]))).start()
    run.say("Hello")
    run.run()
    run.choices.change_settings({"model": "large"})
    run.model.otherwise = unless(WORD, DECLINED, reads)
    run.say(f"{called} came")
    assert run.run()["unread"] == 0
    assert people_of(run) == [("Ines",), (name,)]


def test_nobody_is_made_twice_where_the_names_of_the_people_alone_are_given(
        runs):
    """Though the model says that she is somebody new, by her name or by
    another of hers, whose line it was not given: that is refused, and what it
    says so of waits for a model which takes the line. What is said beside it
    is read."""
    run = runs(Model(answered(told_in(1, new_entities=["Mara"]), people=[
        new("Mara", "Mum", line=f"She keeps a {WORD}.")]))).start()
    run.say("Hello")
    run.run()
    run.choices.change_settings({"model": "large"})
    run.model.otherwise = unless(WORD, DECLINED, lambda asked: naming(
        asked._replace(prompt=asked.prompt.replace(
            "[2] Mara, also Mum\n", ""))))
    run.say("Mara came", "It rained", "Mum left", "It snowed")
    state = run.run()
    assert (state["state"], state["unread"]) == ("completed", 2)
    assert run.read() == [1, 3, 5]
    assert people_of(run) == [("Ines",), ("Mara", "Mum")]
    run.choices.change_settings({"model": "small-2"})
    run.model.otherwise = naming
    assert run.run()["unread"] == 0 and run.read() == [1, 2, 3, 4, 5]
    assert people_of(run) == [("Ines",), ("Mara", "Mum")]


def test_a_part_stands_alone_without_the_first_line_of_its_message(runs):
    """Which the model before took, and this one does not."""
    run = runs(Model(each_told, DeadlinePassed("Late."))).start()
    run.say(f"The {WORD}\n" + "x" * 7600)
    assert run.run()["unread"] == 1
    run.choices.change_settings({"model": "large"})
    run.model.otherwise = unless(WORD, DECLINED, each_told)
    assert run.run()["unread"] == 0
    beside, alone = run.model.asked[-2:]
    begins = ', part 2 of 2 of a message that begins "{}": x'
    assert begins.format(f"The {WORD}") in beside.part("messages")[0]
    assert begins.format("") in alone.part("messages")[0]


def test_what_is_taken_alone_is_not_set_aside_as_not_taken(runs):
    """Whatever becomes of it: it is late where it then came to its deadline,
    and tried where its answer could not be kept."""
    run = runs().start()
    run.say("a", "b")
    run.run()
    for last in (DeadlinePassed("Late."), answered(told_in(999_999))):
        run.model.answers.extend([DECLINED] * 3 + [last])
        run.say("c")
        assert run.run()["set_aside"] == 1
    assert run.database._connection.execute(
        "SELECT message, tries, late, not_taken FROM set_aside").fetchall(
        ) == [(4, 1, 0, 0)]


def test_what_was_not_taken_takes_its_room_all_the_same(runs):
    """No older message stands in its place, which would stand there before
    all that is said from then on, whatever it is."""
    long = "word " * 800                    # Of 1,500 tokens it takes 1,000.
    run = runs(Model(otherwise=unless(WORD, DECLINED, each_told))).start()

    run.say("a", long, long + WORD)
    run.run()
    count = len(run.model.asked)
    run.say("b")
    run.run()
    assert run.model.asked[count].numbers == [4]
    assert run.model.asked[count].part("before") == []
    # Where there is room beside it the older ones are given as ever.
    run.say(WORD)
    run.run()
    count = len(run.model.asked)
    run.say("c")
    run.run()
    assert [number_of(line) for line in run.model.asked[count].part(
        "before")] == [4]


# An episode.

def day_of(number, run, error, *places, said=120):
    """A day of so many messages, each an episode, and what is loose once the
    run over it has ended, and how it ended."""
    run.model.decides_otherwise = unless(WORD, error, nothing_joined)
    run.say(*saying(said, *places),
            time=f"2026-12-{number:02}T12:00:00.000+08:00")
    state = run.run()
    assert state["undecided"] == len(run.loose())
    return state["state"], run.loose()


@BOTH
@pytest.mark.parametrize("place", [1, 40], ids=["at the front",
                                                "in the middle"])
def test_an_episode_that_is_taken_nowhere_holds_up_no_other(runs, error,
                                                            place):
    """Of its day, or of a later one. What is refused with it is a quarter of
    its batch, which the next run cuts down to what is refused by its own
    words."""
    run = runs(Model(otherwise=telling)).start()
    first, last = (1, 7) if place == 1 else (38, 45)
    assert day_of(7, run, error, place) == (
        "completed", [*range(first, last + 1)])
    assert day_of(8, run, error) == ("completed", [place])
    calls = len(run.model.decided)
    assert day_of(9, run, error) == ("completed", [place])
    # It is asked about no more until the model is another.
    assert len(run.model.decided) == calls + 4
    run.choices.change_settings({"model": "large"})
    run.model.decides_otherwise = nothing_joined
    assert run.run()["state"] == "completed" and run.loose() == []


@BOTH
def test_no_episode_waits_beside_another_once_it_was_asked_about_again(
        runs, error):
    """Three of each day are taken nowhere, and are all that is left of a day
    once the next has passed; and of the last once another model is asked
    about each, and takes none of these either."""
    run = runs(Model(otherwise=telling)).start()
    places, taken_nowhere = (4, 17, 26), []
    for day in range(6):
        ended, left = day_of(7 + day, run, error, *places, said=30)
        assert ended == "completed"
        assert {*left}.issuperset(taken_nowhere)
        assert [each for each in left if each <= 30 * day] == taken_nowhere
        taken_nowhere += [30 * day + place for place in places]
    run.choices.change_settings({"model": "large"})
    run.model.decides_otherwise = unless(WORD, error, nothing_joined)
    # What was refused once is asked about before what was twice, so that the
    # good ones are come to though nothing new is said.
    assert run.run()["state"] == "completed" and run.loose() == taken_nowhere
    for _ in range(5):
        run.say(SAID)
        assert run.run()["state"] == "completed"
    until_nothing_is_due(run)
    assert run.loose() == taken_nowhere


@BOTH
def test_of_what_one_message_tells_no_episode_waits_for_another(runs, error):
    """Though they are never parted in a batch that is asked about for the
    first time."""
    run = runs(Model(answered(*(told_in(
        min(place, 5) // 5 + 1, WORD if place == 3 else f"It is {place}.")
        for place in range(1, 6))), otherwise=telling,
        decides_otherwise=unless(WORD, error, nothing_joined))).start()
    run.say("a", "b")
    assert run.run()["state"] == "completed" and run.loose() == [1, 2, 3, 4]
    count = len(run.model.decided)
    run.say("c")
    assert run.run()["state"] == "completed" and run.loose() == [3]
    assert [*dict.fromkeys((*each.episodes,) for each in
                           run.model.decided[count:])] == [
        (6,), (1, 2, 3, 4), (1, 2), (3, 4), (3,), (4,)]


@BOTH
def test_an_episode_that_waits_is_no_candidate_until_it_is_decided_about(
        runs, monkeypatch, error):
    """Neither among those of its day nor by its words or a name, nor is it
    the line of a thing that it mentions."""
    monkeypatch.setattr(limits, "BATCH", 1)

    def reads(asked):
        return answered(*(told_in(
            number, line.split("Ines: ", 1)[1], mentions=["the Petrel"])
            for number, line in zip(asked.numbers, asked.part("messages"),
                                    strict=True)))

    run = runs(Model(otherwise=unless(f"the Petrel: The boat {WORD}", error,
                                      reads),
                     decides_otherwise=unless(WORD, error, nothing_joined))
               ).start()
    run.say("The boat sank", "The boat rose", f"The boat {WORD}")
    assert run.run()["state"] == "completed" and run.loose() == [3]
    run.say("The boat left", time="2026-12-09T12:00:00.000+08:00")
    state = run.run()
    assert (state["state"], state["unread"]) == ("completed", 0)
    assert run.loose() == [3]
    assert run.model.asked[-1].part("mentions") == [
        "the Petrel: The boat rose"]
    [asked] = [each for each in run.model.decided if each.episodes == [4]]
    assert [number_of(line) for line in asked.part("earlier_episodes")] == [
        1, 2]
    run.choices.change_settings({"model": "large"})
    run.model.decides_otherwise = nothing_joined
    run.run()
    run.say("The boat is back", time="2026-12-10T12:00:00.000+08:00")
    run.run()
    assert [number_of(line) for line in run.model.decided[-1].part(
        "earlier_episodes")] == [1, 2, 3, 4]


# What stands beside a batch, and is why that is not taken.

MONDAY, TUESDAY, WEDNESDAY = (
    f"2026-12-{day:02}T12:00:00.000+08:00" for day in (7, 8, 9))


def decided_before(runs, *said, told=by_topic):
    """A run over some messages, each an episode, by a model that takes all of
    them; and then a choice of another."""
    run = runs(Model(otherwise=telling, decides_otherwise=told)).start()
    run.say(*said, time=MONDAY)
    assert run.run()["state"] == "completed"
    run.choices.change_settings({"model": "large"})
    return run


def asked_by(run, *said, time):
    """The calls of decide by which a run over these decides about all there
    is, each of which is about these."""
    count = len(run.model.decided)
    run.say(*said, time=time)
    state = run.run()
    assert (state["state"], state["undecided"]) == ("completed", 0)
    calls = [each for each in run.model.decided[count:]
             if each.function == "decide"]
    assert {len(each.episodes) for each in calls} == {len(said)}
    return calls


def beside(asked):
    """The numbers of what stands beside a batch, each with a letter for what
    it is."""
    return [f"{letter}{number_of(line)}" for letter, part in (
        ("d", "same_day"), ("v", "earlier_events"), ("e", "earlier_episodes"))
        for line in asked.part(part)]


@BOTH
@pytest.mark.parametrize("time, first", [(MONDAY, "d"), (TUESDAY, "e")],
                         ids=["of the day", "a candidate"])
def test_an_episode_that_only_the_model_before_took_holds_up_no_batch(
        runs, error, time, first):
    """It is found by halves among all that stands beside, once, and is given
    beside nothing else that this model is asked about. All else is, so that a
    batch is still one thing with what was told before it."""
    run = decided_before(runs, *(
        f"{WORD if number == 38 else 'This'} is of the harbour thing{number}"
        for number in range(1, 41)))
    run.model.decides_otherwise = unless(WORD, error, by_topic)
    why = f"{first}38"
    asked = [*map(beside, asked_by(run, "The harbour thing5", time=time))]
    once = 4 if error is INVALID else 3     # An answer is asked for so often.
    stood, alone, *halves, last = asked[once - 1:]
    assert asked[:once] == [stood] * once and why in stood and alone == []
    # By halves down to the one, and at last without it.
    assert len(halves) <= len(f"{len(stood):b}") + 1
    assert all({*half} < {*stood} for half in halves)
    assert why not in last and {*stood} - {*last} == {why}
    assert events(run) == {1: (1, (5, 41))}
    # It is found once, and stands beside the others again with another model.
    [call] = asked_by(run, "The harbour thing6", time=time)
    assert why not in beside(call)
    run.choices.change_settings({"model": "small-2"})
    run.model.decides_otherwise = by_topic
    asked_by(run, "The harbour thing38", time=time)
    assert events(run)[3] == (1, (38, 43))


def test_an_event_that_only_the_model_before_took_is_left_out_as_it_is(runs):
    """By its text, and until it has another: its next version is another."""
    def told(asked):
        return by_topic(asked) if asked.function == "decide" else known(
            asked, text=f"The {WORD} came to the harbour.")

    run = decided_before(runs, "Of the boat", "Of the boat", told=told)
    run.model.decides_otherwise = unless(WORD, DECLINED, nothing_joined)
    # Three attempts; without what stands beside; and as it is without it.
    assert [*map(beside, asked_by(run, "The harbour came", time=TUESDAY))
            ] == [["v1"]] * 3 + [[], []]
    assert [*map(beside, asked_by(run, "The harbour went", time=WEDNESDAY))
            ] == [["e3"]]
    with run.database.writing() as unit:
        written(unit, lambda: NOW, "decide_event", "The harbour is empty.",
                None, None, [3], 1)
    [call] = asked_by(run, "The harbour froze", time=WEDNESDAY)
    assert "v1" in beside(call)


@BOTH
def test_an_episode_that_only_the_model_before_took_keeps_none_from_its_event(
        runs, error):
    """A join with the event is asked about once more with what this states
    and the new episodes alone, and the event has all of its episodes all the
    same: each time that something joins it."""
    run = decided_before(runs, f"The {WORD} is of the boat",
                         "This is of the boat", "This is of the pier",
                         "That is of the pier")
    run.model.decides_otherwise = unless(WORD, error, by_topic)
    for number in (5, 6):
        count = len(run.model.decided)
        run.say("This is of the boat", time=TUESDAY)
        state = run.run()
        assert (state["state"], state["undecided"]) == ("completed", 0)
        *_, beside, alone = [each for each in run.model.decided[count:]
                             if each.function == "decide_event"]
        assert beside.joins == {1: [1, 2, *range(5, number + 1)]}
        assert alone.part("joins")[:-1] == [
            "Join 1", "The event as it stands: What is known of the boat.",
            "Its episodes:", f"{number - 3} earlier episodes are left out."]
        assert alone.joins == {1: [number]}
    assert events(run) == {1: (3, (1, 2, 5, 6)), 2: (1, (3, 4))}
    # Of two joins that are not taken together each is asked about alone
    # first, and so is one of an event that is new.
    count = len(run.model.decided)
    run.say("Her pier is of the pier", "His boat is of the boat",
            time=WEDNESDAY)
    assert run.run()["undecided"] == 0
    assert [each.joins for each in run.model.decided[count:]
            if each.function == "decide_event"][-3:] == [
        {1: [3, 4, 7]}, {2: [1, 2, 5, 6, 8]}, {2: [8]}]


def test_a_join_that_is_not_taken_for_what_its_event_states_waits(runs):
    """And so does one that is not for its own words: neither is the fault of
    what the event has already."""
    def writes(asked):
        return by_topic(asked) if asked.function == "decide" else known(
            asked, text=f"The {WORD} is of the boat")

    run = decided_before(runs, "This is of the boat", "That is of the boat",
                         told=writes)
    run.model.decides_otherwise = lambda asked: by_topic(asked) \
        if asked.function == "decide" else unless(WORD, DECLINED, known)(
            asked)
    run.say("Hers is of the boat", time=TUESDAY)
    state = run.run()
    assert (state["state"], state["undecided"]) == ("completed", 1)
    assert [each.joins for each in run.model.decided[-4:]] == [
        {1: [1, 2, 3]}] * 3 + [{1: [3]}]
    until_nothing_is_due(run)
    assert events(run) == {1: (1, (1, 2))}


def test_a_join_whose_answers_were_not_kept_is_not_asked_about_with_less(runs):
    """What the event has already is not why it could not be kept."""
    run = decided_before(runs, "This is of the boat", "That is of the boat")
    run.model.decides_otherwise = lambda asked: by_topic(asked) \
        if asked.function == "decide" else known(asked, text=" ")
    run.say("Hers is of the boat", time=TUESDAY)
    assert run.run()["undecided"] == 1
    assert [each.joins for each in run.model.decided
            if each.function == "decide_event"][1:] == [{1: [1, 2, 3]}] * 3


def test_more_of_what_stands_beside_than_a_run_looks_for_is_found_by_the_next(
        runs):
    """Three in a run, after which the batch waits, and nothing of it is cut,
    since nothing in it is why. It is due until all are found, though it had
    its try at the next run, and is decided about then."""
    run = decided_before(runs, *(
        f"{WORD if number in (2, 5, 7, 11, 13, 14, 20) else 'This'} is of "
        f"thing{number}" for number in range(1, 24)))
    run.model.decides_otherwise = unless(WORD, DECLINED, by_topic)
    run.say("This is of thing3", "This is of thing4", time=MONDAY)

    for found, undecided in (([2, 5, 7], 2), ([2, 5, 7, 11, 13, 14], 2),
                             ([2, 5, 7, 11, 13, 14, 20], 0)):
        count = len(run.model.decided)
        state = run.run()
        assert (state["state"], state["undecided"]) == ("completed",
                                                        undecided)
        assert left_out(run) == found
        # What they say themselves was taken, and is given beside the others.
        assert run.database._connection.execute(
            "SELECT count(*) FROM refused_episodes WHERE not_taken"
            ).fetchone() == (0,)
        assert {(*each.episodes,) for each in run.model.decided[count:]
                if each.function == "decide"} == {(24, 25)}
    assert events(run) == {1: (1, (3, 24)), 2: (1, (4, 25))}
    with pytest.raises(Failure, match="nothing left to try again"):
        run.ask()


def unless_all(*words):
    """A model that takes whatever does not hold all of these."""
    return lambda asked: DECLINED if all(
        word in asked.prompt for word in words) else nothing_joined(asked)


def left_out(run):
    return [number for number, in run.database._connection.execute(
        "SELECT episode FROM episodes_left_out ORDER BY episode")]


def test_a_batch_that_no_one_thing_is_why_of_waits_whole(runs):
    """Two that are refused only together: neither is left out, and the batch
    is not cut, since nothing in it is why. It is asked about once more by the
    next run, as whatever waits is, and then by another model alone; and it is
    looked through once for each. It is given beside what is said since, for
    its own words were taken."""
    run = decided_before(runs, "Of a boat", "Of a pier", "Of a shed")

    def asked(*said):
        """What stands beside the batch in each call of a run about it, and
        beside what is said since."""
        count = len(run.model.decided)
        run.say(*said, time=MONDAY)
        assert run.run()["state"] == "completed"
        calls = run.model.decided[count:]
        assert {(*each.episodes,) for each in calls} <= {(4, 5), (6,), (7,)}
        return [beside(each) for each in calls if each.episodes == [4, 5]], [
            beside(each) for each in calls if each.episodes != [4, 5]]

    run.model.decides_otherwise = unless_all("boat", "shed")
    all_of_it = ["d1", "d2", "d3"]
    search = [*[all_of_it] * 3, [], ["d1"], ["d2"], ["d3"]]
    assert asked("Of a rope", "Of a lamp") == (search, [])
    assert asked() == ([all_of_it] * 3, [])
    until_nothing_is_due(run)
    assert run.loose() == [4, 5] and left_out(run) == []
    run.model.decides_otherwise = nothing_joined
    assert asked("Of a tarp") == ([], [[*all_of_it, "d4", "d5"]])
    run.model.decides_otherwise = unless_all("boat", "shed")
    run.choices.change_settings({"model": "small-2"})
    assert asked() == (search, []) and left_out(run) == []
    with pytest.raises(Failure, match="nothing left to try again"):
        run.ask()
    run.model.decides_otherwise = nothing_joined
    run.choices.change_settings({"model": "large"})
    assert asked() == ([all_of_it], []) and run.loose() == []


def test_a_batch_that_was_refused_in_passing_is_decided_by_the_next_run(runs):
    """Though it was looked through in vain, as where a model declines three
    times what it takes the fourth: nothing says then what was why."""
    run = decided_before(runs, "Of a boat", "Of a pier")
    run.model.decides.extend([DECLINED] * 3)
    run.model.decides_otherwise = nothing_joined
    run.say("Of a rope", "Of a lamp", time=MONDAY)
    assert run.run()["undecided"] == 2 and left_out(run) == []
    count = len(run.model.decided)
    assert run.run()["undecided"] == 0
    assert [each.episodes for each in run.model.decided[count:]] == [[3, 4]]


def test_a_batch_beside_which_no_long_prompt_is_taken_costs_one_search(runs):
    """As by a provider that takes a prompt for one that is not valid by its
    length. It waits whole, though it might be taken with less beside it: what
    is left out would be so for no fault of its own."""
    run = decided_before(runs, *(f"Of thing{number}"
                                 for number in range(1, 121)))
    run.model.decides_otherwise = lambda asked: INVALID \
        if len(asked.part("same_day")) > 60 else decision()
    count = len(run.model.decided)
    run.say(*[f"Of rope{number}" for number in range(30)], time=MONDAY)
    state = run.run()
    assert (state["state"], state["undecided"]) == ("completed", 30)
    # Four times whole, once by itself, and seven or eight times by halves.
    assert 12 <= (once := len(run.model.decided) - count) <= 13
    # And by the next run four times whole, and no more, once anything else is
    # answered by which the provider is known to take a request.
    run.say("Of a mast", time=TUESDAY)
    assert run.run()["state"] == "completed" and left_out(run) == []
    assert len(run.model.decided) - count - once == 1 + 4
    with pytest.raises(Failure, match="nothing left to try again"):
        run.ask()


def test_what_one_search_found_is_kept_where_the_next_finds_nothing(runs):
    """And the batch waits whole, as it was, without it."""
    run = decided_before(runs, f"Of a {WORD}", "Of a boat", "Of a pier",
                         "Of a shed")
    run.model.decides_otherwise = unless(
        WORD, DECLINED, unless_all("boat", "shed"))
    count = len(run.model.decided)
    run.say("Of a rope", "Of a lamp", time=MONDAY)
    state = run.run()
    assert (state["state"], state["undecided"]) == ("completed", 2)
    assert left_out(run) == [1]
    until_nothing_is_due(run)
    assert left_out(run) == [1]
    assert {(*each.episodes,) for each in run.model.decided[count:]} == {
        (5, 6)}


def test_a_moment_with_nothing_beside_it_but_what_is_left_out_is_not_due(
        runs):
    """As one before which there is nothing that it may be of."""
    run = decided_before(runs, f"{WORD} is of a boat", told=nothing_joined)
    run.memory.keep_moment(what="After the boat", note="n")
    run.model.decides_otherwise = unless(WORD, DECLINED, nothing_joined)
    run.say("Of a pier", time=MONDAY)
    assert run.run()["undecided"] == 0
    until_nothing_is_due(run)
    assert given_moments(run)[-1] == ([2], [])
    run.choices.change_settings({"model": "small-2"})
    run.model.decides_otherwise = nothing_joined
    until_nothing_is_due(run)
    assert given_moments(run)[-1] == ([1], [1])


@pytest.mark.parametrize("how", ["stopped", "ended"])
def test_what_was_found_beside_a_batch_is_kept_whatever_comes_of_the_batch(
        runs, monkeypatch, how):
    """As soon as it is found, so that where the run is cut off as it looks
    for a second, or just after, only that is looked for again."""
    monkeypatch.setattr(threading, "excepthook", lambda ended: None)
    first = decided_before(runs, *(
        f"{WORD if number in (1, 6) else 'This'} is of thing{number}"
        for number in range(1, 9)))
    refuses = unless(WORD, DECLINED, by_topic)
    # Three attempts with all eight, once with none, and three by halves; and
    # then the same with the seven that are left, up to the first half.
    first.model.decides.extend([refuses] * (7 + 4))
    first.model.decides_otherwise = first.model.waits \
        if how == "stopped" else Ended()
    count = len(first.model.decided)
    first.say("This is of thing5", time=MONDAY)
    given = first.ask()
    while len(first.model.decided) < count + 12:
        first.model.deciding()
    assert beside(first.model.decided[count + 7]) == [
        f"d{number}" for number in range(2, 9)]
    if how == "stopped":
        first.stop()
    first.itself._thread.join(30)
    assert left_out(first) == [1]
    second = runs(Model(otherwise=telling, decides_otherwise=refuses)
                  ).start()
    assert second.ended(given)["state"] == "completed"
    assert left_out(second) == [1, 6]
    asked = [beside(each) for each in second.model.decided
             if each.function == "decide"]
    assert asked[0] == [f"d{number}" for number in range(2, 9)]
    assert not any("d1" in each for each in asked)
    assert events(second) == {1: (1, (5, 9))}
    count = len(second.model.decided)
    second.say("This is of thing7", time=MONDAY)
    assert second.run()["state"] == "completed"
    assert len(second.model.decided) == count + 2


# A moment.

@BOTH
def test_a_moment_that_is_taken_nowhere_is_why_no_other_is_refused(runs,
                                                                   error):
    """Nor the batch that it would go with. It waits, is asked about again
    alone and once, by the next run, and then with another model alone; and a
    moment that was refused with it has its episodes by then."""
    run = runs(Model(otherwise=telling, decides_otherwise=unless(
        WORD, error, lambda asked: decision(moments=[
            (number_of(line), asked.episodes[-1])
            for line in asked.part("moments") if line])))).start()
    run.say("One", "Two")
    for what in (f"The {WORD}", "The pier"):
        run.memory.keep_moment(what=what, note="n")
    state = run.run()
    # The batch is refused with the moments that go with it, down to the half
    # that they do not go with, and is then asked about without them.
    assert state["state"] == "completed"
    assert moments(run)["moment:1"] == (1, [])
    for number in range(3):
        run.say("More")
        assert run.run()["state"] == "completed"
    assert moments(run) == {"moment:1": (1, []),
                            "moment:2": (1, ["episode:2"])}
    assert run.loose() == []
    alone = [each for each, held in given_moments(run) if held == [1]]
    # A run makes the first request that is not valid again after the waits.
    assert len(alone) == (4 if error is INVALID else 1)
    run.choices.change_settings({"model": "large"})
    run.model.decides_otherwise = nothing_joined
    count = len(run.model.decided)
    # There is nothing else to do, and it is due.
    assert run.run()["state"] == "completed"
    assert given_moments(run)[count:] == [([1, 2], [1])]


def test_an_episode_that_is_asked_about_again_waits_for_no_moment(runs):
    """The moment that goes with it is asked about by itself. Else an episode
    would wait that was refused beside it by a run which ended before it came
    to the moment, and that is refused beside it by the next too, until the
    model is another."""
    run = runs(Model(otherwise=telling, decides=[
        *[DECLINED] * 3, decision(), *[DECLINED] * 4,
        ProviderLimited("At its limit.")], decides_otherwise=unless(
            WORD, DECLINED, nothing_joined))).start()
    run.say("One", "Two")
    run.memory.keep_moment(what=f"The {WORD}", note="n")
    assert run.run()["failure"]["kind"] == "provider_limited"
    assert run.loose() == [2]
    until_nothing_is_due(run)
    assert run.loose() == []
    assert given_moments(run) == [
        *[([1, 2], [1])] * 3, ([1], []), *[([2], [1])] * 4, ([1], [1]),
        ([2], []), *[([1, 2], [1])] * 3, ([1, 2], [1])]
    run.choices.change_settings({"model": "large"})
    run.model.decides_otherwise = telling_moments
    until_nothing_is_due(run)
    assert moments(run) == {"moment:1": (1, ["episode:1", "episode:2"])}


def test_a_moment_that_a_run_was_refused_is_asked_about_no_more_by_it(
        runs, monkeypatch):
    """Where it is stopped after that and goes on: the next run does."""
    monkeypatch.setattr(limits, "MOMENTS_GIVEN", 32)
    first = runs(Model(otherwise=telling)).start()
    first.say("One")
    first.run()
    for number in (1, 2):
        first.memory.keep_moment(what=f"{number} " + "w" * 60, note="n")
    first.model.decides.extend([DECLINED] * 3)
    first.model.decides_otherwise = first.model.waits
    count = len(first.model.decided)
    given = first.ask()
    while len(first.model.decided) < count + 4:
        first.model.deciding()
    first.stop()
    second = runs(Model(decides_otherwise=nothing_joined)).start()
    assert second.ended(given)["state"] == "completed"
    assert given_moments(second) == [([1], [2])]
    assert second.run()["state"] == "completed"
    assert given_moments(second)[1:] == [([1], [1])]


# A model that decides nothing, and then one that does.

def undecided(run):
    """How many episodes wait, as a host is told of it by any run and as the
    steps of every run say it."""
    held = run.status({"task_id": run.database._connection.execute(
        "SELECT task FROM runs ORDER BY id LIMIT 1").fetchone()[0]})
    assert held["undecided"] == len(run.loose())
    return held["undecided"]


def joined_twice(count):
    """So many texts, of which each thing is told of twice, at a distance."""
    return [f"This is of the thing{number % (count // 2)}"
            for number in range(count)]


@pytest.mark.parametrize("messages, ended", [
    (60, [None]), (120, ["4 of 4", None]), (300, ["4 of 10", "4 of 6", None]),
    (1200, [*(f"4 of {left}" for left in range(40, 0, -4)), None])])
@pytest.mark.parametrize("more", [False, True], ids=["nothing new",
                                                     "one message more"])
def test_what_no_model_could_decide_is_decided_once_one_can(
        runs, messages, ended, more):
    """Whichever runs it was refused to, and though the last of them
    completed: a host is told how much it is, a request makes a run for it
    where nothing is new, and nothing is lost of it."""
    run = runs(Model(otherwise=telling, decides_otherwise=DECLINED)).start()
    run.say(*joined_twice(messages))
    for why in ended:
        calls = len(run.model.decided)
        state = run.run()
        failure = state["failure"]
        assert (failure and failure["message"].split("about ")[1].split(
            " groups")[0]) == why
        # Of thirty, twenty-one calls a batch, and four of them at the most;
        # and of thirty that are asked about again, down to each by itself,
        # seventy-three.
        assert len(run.model.decided) - calls <= 4 * 21 + 73
        assert undecided(run) == messages
    run.choices.change_settings({"model": "large"})
    run.model.decides_otherwise = by_topic
    if more:
        run.say("A rope")
    assert run.run()["state"] == "completed" and undecided(run) == 0
    assert sorted(events(run).values()) == [
        (1, (number, number + messages // 2))
        for number in range(1, messages // 2 + 1)]
    with pytest.raises(Failure, match="nothing left to try again"):
        run.ask()


def test_a_run_asks_again_until_thirty_are_refused_again_however_many_wait(
        runs):
    """A model that decides nothing is asked about one batch of thirty in each
    run, down to each episode of it, and each time about another. One that is
    beyond one in six of them, and so beyond more than one in twenty, is asked
    about all that waits by one run."""
    run = runs(Model(otherwise=telling, decides_otherwise=DECLINED)).start()
    places = [*range(3, 61, 6)]
    run.say(*[f"This is beyond it, {number}" if number in places else
              f"This is not, {number}" for number in range(1, 61)])
    until_nothing_is_due(run)
    run.choices.change_settings({"model": "large"})
    asked = []
    for _ in range(2):
        count = len(run.model.decided)
        assert run.run()["state"] == "completed"
        asked.append({number for each in run.model.decided[count:]
                      for number in each.episodes})
        # Three times the batch, its halves and its quarters, and once each
        # smaller piece, down to one.
        assert len(run.model.decided) - count == 3 * 7 + 52
    assert asked == [{*range(1, 31)}, {*range(31, 61)}]
    with pytest.raises(Failure, match="nothing left to try again"):
        run.ask()
    run.choices.change_settings({"model": "small-2"})
    run.model.decides_otherwise = unless("beyond", DECLINED, nothing_joined)
    assert run.run()["state"] == "completed" and run.loose() == places
    with pytest.raises(Failure, match="nothing left to try again"):
        run.ask()


def test_a_run_asks_again_about_what_waits_until_too_many_are_refused_again(
        runs, monkeypatch):
    """As by a second model that decides nothing: where four are too many it
    is asked about four batches in each run, of twelve that wait, and each time
    about others. What is new comes first and is decided about, and each run
    completes. A model that can decide about most is asked about all."""
    monkeypatch.setattr(limits, "BATCH", 1)
    monkeypatch.setattr(limits, "AGAIN", 4)
    run = runs(Model(decides_otherwise=DECLINED)).start()
    run.say(*["a"] * 12)
    while run.run()["state"] == "failed":
        pass

    def asked(*said):
        count = len(run.model.decided)
        run.say(*said)
        state = run.run()
        assert state["state"] == "completed"
        assert state["done"] == state["total"]
        return list(dict.fromkeys(each.episodes[0] for each in
                                  run.model.decided[count:]))

    asked(), asked()                     # Each was refused twice by now.
    with pytest.raises(Failure, match="nothing left to try again"):
        run.ask()
    run.choices.change_settings({"model": "large"})
    run.model.decides.append(nothing_joined)
    assert asked("b") == [13, 1, 2, 3, 4]
    assert (asked(), asked()) == ([5, 6, 7, 8], [9, 10, 11, 12])
    with pytest.raises(Failure, match="nothing left to try again"):
        run.ask()
    run.choices.change_settings({"model": "small-2"})
    run.model.decides_otherwise = lambda asked: DECLINED \
        if asked.episodes[0] in (2, 5, 8) else decision()
    assert asked() == [*range(1, 13)] and run.loose() == [2, 5, 8]


# What is left of the hold-up by a request that is not valid.

@pytest.mark.parametrize("places, held_up", [
    (range(1, 10), True), (range(1, 9), False),
    ([*range(1, 7), *range(8, 13)], False)],
    ids=["three", "two", "three but for a piece"])
def test_three_batches_refused_by_their_own_words_alone_hold_up_what_is_behind(
        runs, monkeypatch, places, held_up):
    """Every piece of the first two, however it is cut, and the first of the
    third, and nothing before them that was answered: nobody can tell then
    that they are why. So nothing of them is kept, and each run comes to the
    same three. Two of them hold up nothing, nor do three of which a piece is
    taken before that; and what is said is read all the while."""
    monkeypatch.setattr(limits, "BATCH", 4)
    run = runs(Model(otherwise=telling, decides_otherwise=unless(
        WORD, INVALID, nothing_joined))).start()
    run.say(*saying(20, *places))
    for number in range(3):
        state = run.run()
        assert state["unread"] == 0
        if held_up:
            assert state["failure"]["kind"] == "provider_unavailable"
            assert run.loose() == [*range(1, 21 + number)]
        else:
            assert state["state"] == "completed"
            assert run.loose() == [*places]
        run.say("More")
    # A model that takes them ends it.
    run.model.decides_otherwise = nothing_joined
    run.choices.change_settings({"model": "large"})
    assert run.run()["state"] == "completed" and run.loose() == []


def test_batches_that_wait_hold_up_nothing_that_is_new(runs, monkeypatch):
    """However many they are, and though each is refused by its own words by
    the next model too: what nobody has asked about yet comes before them, and
    what was refused least often before the rest."""
    monkeypatch.setattr(limits, "BATCH", 1)
    run = runs(Model(otherwise=telling, decides_otherwise=unless(
        WORD, INVALID, nothing_joined))).start()
    for _ in range(3):
        run.say(*saying(2, 1))
        assert run.run()["state"] == "completed"
    assert run.loose() == [1, 3, 5]
    run.choices.change_settings({"model": "large"})
    run.say(SAID)
    assert run.run()["state"] == "completed" and run.loose() == [1, 3, 5]
    # The first request of a run that is not valid is made four times, and
    # each once more with nothing beside it.
    assert [each.episodes for each in run.model.decided[-10:]] == [
        [7], *[[5]] * 5, *[[1]] * 2, *[[3]] * 2]


def test_a_batch_that_waits_and_is_alone_is_not_what_a_run_fails_by(
        runs, monkeypatch):
    """Where it is not taken and nothing else is asked, nobody can tell
    whether it or the provider is why. Nothing is lost by that, since it waits
    in the memory: the run completes, and it is due as it was until a run has
    an answer to something else."""
    monkeypatch.setattr(limits, "BATCH", 1)
    run = runs(Model(otherwise=telling, decides_otherwise=unless(
        WORD, INVALID, nothing_joined))).start()
    run.say(*saying(2, 1))
    assert run.run()["state"] == "completed"
    for _ in range(2):
        state = run.run()
        assert (state["state"], state["undecided"]) == ("completed", 1)
        assert [each["episodes"] for each in steps(run)] == [[1], [2]]
    run.say(SAID)
    run.run()
    assert [each["episodes"] for each in steps(run)] == [[1], [2], [3], [1]]
    with pytest.raises(Failure, match="nothing left to try again"):
        run.ask()


# A run that has nothing but what waits already.

@pytest.mark.parametrize("count", [1, 3, 5])
def test_a_run_completes_over_what_waits_however_much_it_is(
        runs, monkeypatch, count):
    """And though none of it is taken by the next model, which nothing else
    shows to take anything. It is no failure of the provider, and nothing of it
    is said to have been tried."""
    monkeypatch.setattr(limits, "BATCH", 1)
    run = runs(Model(otherwise=telling, decides_otherwise=unless(
        WORD, DECLINED, nothing_joined))).start()
    run.say(*[f"{WORD}", SAID] * count)
    run.run(), run.run()
    run.choices.change_settings({"model": "large"})
    run.model.decides_otherwise = unless(WORD, INVALID, nothing_joined)
    waits = [*range(1, 2 * count, 2)]
    for said in ((), (), ("Good night",)):
        run.model.answers.extend([answered()] * len(said))
        asked = len(run.model.decided)
        run.say(*said)
        state = run.run()
        # Of what is not stored it says that it was to be done, and not that it
        # was.
        assert (state["done"], state["total"]) == (
            len(said), len(said) + min(count, 3))
        # It asks about no more than three, as where the provider takes none.
        assert len({(*each.episodes,) for each in
                    run.model.decided[asked:]}) == min(count, 3)
        assert (state["state"], state["undecided"], run.loose()) == (
            "completed", count, waits)
        assert run.database._connection.execute(
            "SELECT DISTINCT model FROM refused_episodes").fetchall() == [
            (None,)]
    # Once something else is answered it is known that each of it is why.
    run.say(SAID)
    assert run.run()["state"] == "completed" and run.loose() == waits
    with pytest.raises(Failure, match="nothing left to try again"):
        run.ask()


def test_a_run_completes_over_the_moments_that_wait(runs):
    run = runs(Model(otherwise=telling, decides_otherwise=unless(
        WORD, DECLINED, nothing_joined))).start()
    run.say("One")
    run.run()
    for number in range(4):
        run.memory.keep_moment(what=f"{number}, {WORD}", note="n")
    run.run(), run.run()
    run.choices.change_settings({"model": "large"})
    run.model.decides_otherwise = unless(WORD, INVALID, nothing_joined)
    for _ in range(2):
        assert run.run()["state"] == "completed"
    run.model.decides_otherwise = nothing_joined
    until_nothing_is_due(run)


@BOTH
def test_messages_that_are_taken_nowhere_hold_up_no_deciding(runs, error):
    """Three of 120, with a model that decides nothing. Then one that decides
    is asked with nothing new: it is not that which could read none of the
    three."""
    run = runs(Model(otherwise=unless(WORD, error, telling),
                     decides_otherwise=DECLINED)).start()
    run.say(*saying(120, 5, 50, 100))
    assert [run.run()["state"] for _ in range(2)] == ["failed", "completed"]
    run.choices.change_settings({"model": "large"})
    run.model.decides_otherwise = nothing_joined
    state = run.run()
    assert (state["state"], state["unread"], state["undecided"]) == (
        "completed", 3, 0)


def test_a_run_that_is_answered_nothing_leaves_all_that_was_set_aside(runs):
    """What the model before declined too, which is due with another: three of
    them, as of what is late, though these are not. The next run goes on with
    those that nobody was asked about since."""
    run = runs(Model(otherwise=unless(WORD, DECLINED, each_told))).start()
    run.say(*saying(100, 10, 30, 50, 70, 90))
    assert run.run()["unread"] == 5
    run.run()
    run.choices.change_settings({"model": "large"})
    run.model.otherwise = DeadlinePassed("Late.")
    for asked in ([[10], [30], [50]], [[70], [90], [10]]):
        count = len(run.model.asked)
        state = run.run()
        assert (state["state"], state["unread"]) == ("completed", 5)
        assert state["done"] == state["total"] == 3
        assert [each.numbers for each in run.model.asked[count:]] == asked


def test_a_run_completes_over_what_is_late_however_much_it_is(runs):
    """A run that failed had left it, or one that completed. It asks about no
    more than three, since the provider may give no answer at all, and the
    next goes on with the others."""
    late = DeadlinePassed("Late.")
    run = runs(Model(otherwise=late)).start()
    run.say(*"abcd")
    kinds = []
    for asked in ([[1, 2, 3, 4], [1, 2], [1], [2], [3, 4], [3]],
                  [[4], [1], [2]], [[3], [4], [1]], [[2], [3], [4]]):
        count = len(run.model.asked)
        state = run.run()
        kinds.append(state["failure"] and state["failure"]["kind"])
        assert state["unread"] == 4
        assert [each.numbers for each in run.model.asked[count:]] == asked
    assert kinds == ["provider_unavailable"] * 2 + [None] * 2


# A request where nothing is new.

def test_a_moment_that_nobody_was_asked_about_is_due_though_nothing_is_new(
        runs):
    """Once, and not one before which there is nothing that it may be of."""
    run = runs(Model(otherwise=answered(), decides_otherwise=lambda asked:
                     decision(moments=[(number_of(line), asked.episodes[-1])
                                       for line in asked.part("moments")
                                       if line]))).start()

    def nothing_is_due():
        with pytest.raises(Failure, match="nothing left to try again"):
            run.ask()

    run.say("Hello")
    run.run()
    run.memory.keep_moment(what="After hello", note="n")
    nothing_is_due()
    run.model.answers.append(each_told)
    run.say("One")
    run.run()
    nothing_is_due()
    run.memory.keep_moment(what="After one", note="n")
    state = run.run()
    assert (state["state"], state["messages"], state["done"]) == (
        "completed", 0, 1)
    assert moments(run) == {"moment:1": (1, []),
                            "moment:2": (1, ["episode:1"])}
    nothing_is_due()
