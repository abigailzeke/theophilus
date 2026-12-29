"""Runs in chains made by chance: messages of every length, requests of every
kind, answers that are refused, calls that fail, faults, stops, services that
are ended outright, and starts with another model and another size of a
segment.

Whatever comes, no message and no part of one is stored twice, and a run that
completes leaves none of its own that was neither read nor set aside. No
episode is in two events, no version of an event says again what the one
before it did, and what is in an event is one thing. No episode is decided
about twice, none is of two batches, and every request waits once. A run that
completes leaves none that nobody was asked about, and no join: what is loose
for want of an answer waits, and a host is told how many do. What lasts and is
about somebody waits for a profile to take it in, each thing once, an event in
the place of its episodes, from when it is decided about on. What a thing is,
is what the last message in the log that said it says, in whatever order the
messages were read; and what is asked of the names that were mentioned before
a message, and of the people, is answered as by the statements that numbered
every one there is. Once every call is answered, the next run completes, and
nothing is left that there was no answer about.

Some messages and some episodes no provider takes, wherever in a prompt they
stand. What stands beside them is read and decided about all the same, and
they are all that is left in the end.

Each chain is made of its number alone, so that one that fails is the same
chain when it is made again."""

import json
import random
import re
import threading

import pytest

from palace.core import limits
from palace.core.decided import undecided
from palace.core.episodes import place_of
from palace.core.failures import Failure
from palace.ports.provider import (
    AnswerCutOff,
    CallFailed,
    DeadlinePassed,
    ModelUnavailable,
    RefusedByModel,
    RequestInvalid,
)
from runs import (
    Model,
    answered,
    by_topic,
    decision,
    known,
    new,
    number_of,
    told_in,
)
from support import (
    assert_mentioned_as_when_all_were_numbered,
    assert_people_as_when_all_were_numbered,
)
from test_consolidation import Ended

BAD = answered(told_in(999_999))

# A word of a message that no prompt of extract may hold, and one of an
# episode that none of decide may.
UNREADABLE, UNDECIDABLE = "okapi", "quagga"


def _part(line):
    return int(line.split(", part ")[1].split()[0]) if ", part " in line \
        else 1


def _said(number, part):
    """The one of two things that a message or a part names, and which of two
    words it says that this is, or None for a third of them."""
    return f"Boat {number % 2}", random.Random(f"{number}, {part}").choice(
        ("a ferry", "a tug", None))


def _told(number, part, beyond=None, **who):
    name, what = _said(number, part)
    beyond = f" {UNDECIDABLE}" if beyond and number % beyond == 0 else ""
    return told_in(
        number, f"Of {number}, {part},{beyond} thing{number % 5}",
        mentions=[name],
        things=[] if what is None else [{"name": name, "what": what}],
        **{"kind": "asked", "lasting": True} if number % 7 == 0 else {
            "lasting": number % 4 == 0},
        **who)


def _each_part(asked, beyond=None):
    """An episode for each message or part, whose text says which it is, and
    then which of five things it tells of. Every seventh message asks, every
    third names one of two people, and what every so many tell of is beyond
    any model."""
    known = {line.split("] ")[1].split(":")[0]: number_of(line)
             for line in asked.part("entities") if line}
    people = {}

    def names(number):
        if number % 3:
            return {}
        name = f"Mara {number % 2}"
        if name in known:
            return {"entities": [1, known[name]]}
        people[name] = new(name)
        return {"new_entities": [name]}

    return answered(*(
        _told(number, _part(line), beyond, **names(number)) for number, line in
        zip(asked.numbers, (line for line in asked.part("messages")
                            if line.startswith("[")), strict=True)),
        people=people.values())


class Chain:
    def __init__(self, runs, seed):
        self.chance = random.Random(seed)
        # In some chains nearly every run fails, so that the first of them to
        # complete has many before it to finish.
        self.goes_well = self.chance.choice((0.4, 0.5, 0.85))
        # In some there are episodes that no model can decide about, and
        # messages that none can read; and of either whether they are declined
        # or are not valid.
        beyond = random.Random(f"beyond {seed}")
        self.beyond = beyond.choice((None, None, 2, 5, 9))
        self.unread = beyond.choice((0, 0, 0.05, 0.3))
        self.refusal = beyond.choice((RefusedByModel("No."),
                                      RequestInvalid("Not valid.")))
        self.said = random.Random(f"said {seed}")
        self.runs = runs
        self.run = None
        self.start()

    def start(self):
        self.run = self.runs(Model(otherwise=self.answer,
                                   decides_otherwise=self.answer),
                             segment=self.chance.choice((4, 8, 20))
                             ).start()

    def answer(self, asked):
        reads = asked.function == "extract"
        if (UNREADABLE if reads else UNDECIDABLE) in asked.prompt:
            return self.refusal
        good = _each_part(asked, self.beyond) if reads else by_topic(asked)
        what = self.chance.random()
        if what < 0.1:
            # A stop, before the answer has come or just as it does; or an end
            # in the call.
            how = self.chance.random()
            if how < 0.3:
                return Ended()
            self.run.itself.stop()
            return good if how < 0.65 else CallFailed("Cut.")
        return good if what < 0.1 + 0.9 * \
            self.goes_well else self.chance.choice(
            (BAD if reads else self.wrong(asked), RefusedByModel("No."),
             RefusedByModel("No."), DeadlinePassed("Late."),
             DeadlinePassed("Late."), AnswerCutOff("Cut off."),
             RequestInvalid("Not valid."), ModelUnavailable("Gone."),
             KeyError("a fault")))

    def wrong(self, asked):
        """An answer that is refused, or that says of nothing that it is one
        thing with another."""
        return self.chance.choice((decision((None, 999_999)), decision())) \
            if asked.function == "decide" else self.chance.choice(
            (known(asked, text=" "), known(asked, *asked.joins)))

    def newest(self):
        with self.run.database.reading(60, lambda: False) as unit:
            return unit.newest_message()

    def first(self):
        """Whether no run has completed yet."""
        with self.run.database.reading(60, lambda: False) as unit:
            return unit.consolidated() is None

    def step(self):
        """Say something more, and have a run come to its end."""
        for _ in range(self.chance.randint(*(8, 14) if self.first() else
                                           (0, 4))):
            self.run.say("w" * self.chance.choice((1, 1, 1, 9, 9, 200)) + (
                f" {UNREADABLE}" if self.said.random() < self.unread else ""))
        if self.chance.random() < 0.3:
            self.run.choices.change_settings({
                "model": f"m{self.chance.randint(1, 3)}"})
        newest = self.newest()
        if not newest:
            return
        through, more = self.chance.randint(1, newest), {}
        if through > 1 and self.chance.random() < (
                0.7 if self.first() else 0.05):
            more["after"] = f"message:{self.chance.randint(1, through - 1)}"
        try:
            given = self.run.ask(through, **more)
        except Failure as failure:
            assert failure.kind in ("nothing_to_consolidate",
                                    "invalid_argument")
            return
        while True:
            self.run.itself._thread.join(0 if not self.run.itself._stopping
                                         .is_set() else 30)
            if self.run.itself._stopping.is_set() or \
                    not self.run.itself._thread.is_alive():
                self.run.stop()
                self.start()
            elif self.run.status(given)["state"] != "working":
                break
        self.held(given)

    def held(self, given):
        episodes = self.run.episodes()
        texts = [episode.text for episode in episodes]
        assert len(texts) == len(set(texts)), sorted(texts)
        said = {}
        for episode in sorted(episodes, key=place_of):
            name, what = _said(*map(int, re.findall(r"\d+", episode.text)[:2]))
            if what is not None:
                said[name] = what
        for episode in episodes:
            assert episode.what == {name: said[name] for name in
                                    episode.mentions if name in said}
        with self.run.database.reading(60, lambda: False) as unit:
            run = unit.run(given["task_id"])
            covered = unit.covered(run.number, "extract")
            for before in range(1, unit.newest_message() + 2, 3):
                assert_mentioned_as_when_all_were_numbered(unit, before)
            self.named = assert_people_as_when_all_were_numbered(unit)
        self.held_together(run)
        if run.state == "completed":
            done = {number for each in covered
                    for number in range(each.first, each.last + 1)}
            assert done >= set(range(run.begins_after + 1, run.through + 1))

    def held_together(self, run):
        read = self.run.database._connection.execute
        versions = {}
        for event, version, episode, text in read(
                "SELECT event, version, episode, episodes.text "
                "FROM event_episodes JOIN episodes ON episodes.id = episode "
                "ORDER BY 1, 2, 3"):
            versions.setdefault(event, {}).setdefault(version, set()).add(
                (episode, text.rsplit(" ", 1)[1]))
        current = []
        for every in versions.values():
            assert all(every[version] < every[version + 1]
                       for version in range(1, len(every))), every
            current += every[len(every)]
            assert len({thing for _, thing in every[len(every)]}) == 1
        assert len(current) == len(set(current))
        # What is decided about is so by the one answer that there was about
        # it, whichever run had it; and in no run was it refused twice.
        stands, batches, asks, refused = set(), {}, set(), set()
        for by, answer in read("SELECT run, answer FROM steps WHERE function "
                               "= 'decide' ORDER BY id").fetchall():
            held = json.loads(answer)
            asks.update(held["kept"]["pending"])
            assert {*held["episodes"]} <= {*(held["batch"] or ())}
            for episode in held["episodes"]:
                assert episode not in stands and (by, episode) not in refused
                if held["answer"]:
                    stands.add(episode)
                else:
                    refused.add((by, episode))
            for episode in held["batch"] or () if not held["again"] else ():
                assert batches.setdefault(
                    episode, held["batch"]) == held["batch"]
        assert {episode for episode, in read(
            "SELECT episode FROM pending_requests")} == asks
        made = {episode for episode, in read("SELECT id FROM episodes")}
        waits = {episode for episode, in read(
            "SELECT episode FROM refused_episodes")}
        assert waits == {episode for _, episode in refused} - stands
        held = dict(read("SELECT episode, event FROM joined").fetchall())
        unwritten, refused_joins = self.joins(read, held)
        assert {*read("SELECT step, number FROM refused_joins")} == \
            refused_joins.keys()
        with self.run.database.reading(60, lambda: False) as unit:
            assert undecided(unit) == len((made - stands).union(
                *refused_joins.values()) - held.keys())
        self.waits_for_a_profile(read, stands - held.keys())
        if run.state == "completed":
            assert made == stands | waits and not unwritten
            assert asks == {episode for episode, in read(
                "SELECT id FROM episodes WHERE kind = 'asked'")}

    def waits_for_a_profile(self, read, loose):
        """What does is each event, and each of these episodes, which none
        holds and which are decided about, that lasts by one of what it is
        made of, and in none of these is a lasting request. All that is told
        here is about somebody."""
        things = {("event", event): [] for event, in read(
            "SELECT id FROM events")}
        for episode, event, kind, lasting in read(
                "SELECT id, event, kind, lasting FROM episodes "
                "LEFT JOIN joined ON episode = id").fetchall():
            if event or episode in loose:
                things.setdefault(("event", event) if event else
                                  ("episode", episode), []).append(
                    (kind, lasting))
        assert {("event", event) if event else ("episode", episode)
                for event, episode in read(
                    "SELECT event, episode FROM to_take_in")} == {
            thing for thing, told in things.items()
            if any(lasting for _, lasting in told) and
            ("asked", 1) not in told}

    def joins(self, read, held):
        """Of the joins of every decision, each by its step and its number
        there: those that stand and that nobody was asked for the event of;
        and those of which the last answer about that was refused, with the
        episodes of each that stands."""
        answers, unwritten, refused = {}, set(), {}
        for answer, in read("SELECT answer FROM steps WHERE function = "
                            "'decide_event' ORDER BY id"):
            answer = json.loads(answer)
            for number in answer["joins"]:
                answers[answer["episode"], number] = answer["answer"]
        for step, answer in read("SELECT id, answer FROM steps WHERE function "
                                 "= 'decide'").fetchall():
            answer = json.loads(answer)
            for number, join in enumerate(answer["kept"]["joins"], 1):
                key = answer["episodes"][0], number
                loose = {*join["episodes"]} - held.keys()
                events = {join["event"], *map(held.get, join["episodes"])
                          } - {None}
                stands = len(events) < 2 and len(loose) + len(events) > 1
                if key not in answers and stands and loose:
                    unwritten.add((step, number))
                elif key in answers and answers[key] is None:
                    refused[step, number] = loose if stands else set()
        return unwritten, refused

    def answers_all_but_the_words(self, asked):
        reads = asked.function == "extract"
        return self.refusal if (UNREADABLE if reads else UNDECIDABLE) in \
            asked.prompt else _each_part(asked, self.beyond) if reads else \
            by_topic(asked)

    def ends_but_for_the_words(self):
        """What is left once a model has answered all that it was asked about
        but these words, and nothing is due with it any more. A message before
        each run is answered, by which the words are known for why the rest is
        not. Returns the state that a host is then told of."""
        self.run.stop()
        self.run = self.runs(Model(
            otherwise=self.answers_all_but_the_words,
            decides_otherwise=self.answers_all_but_the_words), segment=20
            ).start()
        self.run.choices.change_settings({"model": "well"})
        for _ in range(30):
            self.run.say("w")
            given = self.run.ask()
            self.run.ended(given)
            self.held(given)
            try:
                given = self.run.ask()
            except Failure:
                break
            self.run.ended(given)
        else:
            pytest.fail("Something is due still.")
        return self.leaves_only_the_words(given)

    def leaves_only_the_words(self, given):
        begins = self.run.database._connection.execute(
            "SELECT coalesce(after, 0) FROM runs WHERE state = 'completed' "
            "ORDER BY id LIMIT 1").fetchone()[0]
        state = self.run.status(given)
        assert state["unread"] == \
            self.run.database._connection.execute(
                "SELECT count(*) FROM messages WHERE id > ? AND instr(text, "
                "?)", (begins, UNREADABLE)).fetchone()[0]
        assert self.run.loose() == [
            each.number for each in self.run.episodes()
            if UNDECIDABLE in each.text]
        assert state["undecided"] == len(self.run.loose())
        return state

    def ends_well(self):
        self.run.stop()
        self.run = self.runs(Model(otherwise=_each_part,
                                   decides_otherwise=by_topic), segment=20
                             ).start()
        self.run.choices.change_settings({"model": "last"})
        self.run.say("w")
        given = self.run.ask()
        state = self.run.ended(given)
        assert (state["state"], state["unread"], state["undecided"]) == (
            "completed", 0, 0)
        self.held(given)
        assert self.named == 3
        # But for what stands before an after that a later request named, and
        # that no run takes in any more.
        with self.run.database.reading(60, lambda: False) as unit:
            assert [each for each in unit.left_aside() if each.late] == []
            before = unit.run(given["task_id"]).begins_after
        left = self.run.database._connection.execute(
            "SELECT message, state FROM set_aside JOIN runs "
            "ON runs.id = run WHERE late").fetchall()
        assert all(message <= before and state == "failed"
                   for message, state in left), left


# The last is one in which a part of a long message was read late, after a
# message that said again what another part had said.
@pytest.mark.parametrize("seed", [*range(20, 50), 1010])
def test_nothing_is_stored_twice_and_nothing_is_passed_over(
        runs, monkeypatch, seed):
    """With batches of six, and two joins at the most in a call of
    decide_event, so that a run has many of either."""
    monkeypatch.setattr(limits, "BATCH", 6)
    monkeypatch.setattr(limits, "JOINS", 130)
    monkeypatch.setattr(threading, "excepthook", lambda ended: None)
    chain = Chain(runs, seed)
    for _ in range(6):
        chain.step()
    chain.ends_well()


@pytest.mark.parametrize("seed", range(60, 66))
def test_what_no_provider_takes_is_all_that_is_left_in_the_end(
        runs, monkeypatch, seed):
    monkeypatch.setattr(limits, "BATCH", 6)
    monkeypatch.setattr(threading, "excepthook", lambda ended: None)
    chain = Chain(runs, seed)
    chain.beyond, chain.unread = 5, 0
    for text in (f"w {UNREADABLE}", "w", "w " * 60 + UNREADABLE + " w" * 60):
        chain.step()
        chain.run.say(text)
    state = chain.ends_but_for_the_words()
    assert state["unread"] > 0 and state["undecided"] > 0
    chain.ends_well()


# In each of these a message or an episode that only a model before took, or
# three things that waited, once held up all that was said since.
@pytest.mark.parametrize("seed", [880015, 880016, 880018, 880019, 880031,
                                  880034])
def test_a_run_is_asked_for_until_nothing_is_due(runs, monkeypatch, seed):
    """And all is read and decided about by then but what no provider takes."""
    monkeypatch.setattr(limits, "BATCH", 6)
    monkeypatch.setattr(limits, "JOINS", 130)
    monkeypatch.setattr(threading, "excepthook", lambda ended: None)
    chain = Chain(runs, seed)
    for _ in range(6):
        chain.step()
    chain.ends_but_for_the_words()
    chain.ends_well()
