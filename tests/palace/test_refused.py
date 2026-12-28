"""One thing that a provider does not take, or that a model declines, and all
that stands round it: a message, a part of one, an episode or a moment. The
provider judges the whole of each prompt, as a real one does, so that what it
refuses would be refused again wherever it was given beside something else.
What of it is read and decided about, in how many runs, what a host is told,
and when it is asked about again."""

import pytest

from palace.core import limits
from palace.core.failures import Failure
from palace.core.quoting import LEFT_OUT
from palace.ports.provider import (
    AnswerCutOff,
    DeadlinePassed,
    RefusedByModel,
    RequestInvalid,
)
from runs import (
    Model,
    answered,
    by_topic,
    decision,
    each_told,
    nothing_joined,
    number_of,
    told_in,
    unless,
)
from test_decides import events, given_moments, moments, steps, telling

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
    its batch, which the next run cuts again, down to what is refused by its
    own words."""
    run = runs(Model(otherwise=telling)).start()
    first, last = (1, 7) if place == 1 else (38, 45)
    assert day_of(7, run, error, place) == (
        "completed", [*range(first, last + 1)])
    ended, left = day_of(8, run, error)
    assert ended == "completed" and place in left and len(left) <= 2
    calls = len(run.model.decided)
    assert day_of(9, run, error) == ("completed", left)
    # It is asked about no more until the model is another.
    assert len(run.model.decided) == calls + 4
    run.choices.change_settings({"model": "large"})
    run.model.decides_otherwise = nothing_joined
    assert run.run()["state"] == "completed" and run.loose() == []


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
        # Of thirty, twenty-one calls a batch, and four of them at the most.
        assert len(run.model.decided) - calls <= 6 * 21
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


def test_a_run_asks_again_about_what_waits_until_too_many_are_refused_again(
        runs, monkeypatch):
    """As by a second model that decides nothing: it is asked about four
    batches in each run, of twelve that wait, and each time about others. What
    is new comes first and is decided about, and each run completes. A model
    that can decide about most is asked about all."""
    monkeypatch.setattr(limits, "BATCH", 1)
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
    the next model too: what nobody has asked about yet comes before them."""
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
    # The first request of a run that is not valid is made four times.
    assert [each.episodes for each in run.model.decided[-7:]] == [
        [7], *[[1]] * 4, [3], [5]]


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
