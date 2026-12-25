"""Runs in chains made by chance: messages of every length, requests of every
kind, answers that are refused, calls that fail, faults, stops, and starts
with another model and another size of a segment. Whatever comes, no message
and no part of one is stored twice, and a run that completes leaves none of
its own that was neither read nor set aside. Once every call is answered, the
next run completes, and nothing is left that there was no answer about.

Each chain is made of its number alone, so that one that fails is the same
chain when it is made again."""

import random

import pytest

from palace.core.failures import Failure
from palace.ports.provider import (
    AnswerCutOff,
    CallFailed,
    DeadlinePassed,
    ModelUnavailable,
    RefusedByModel,
    RequestInvalid,
)
from runs import Model, answered, told_in

BAD = answered(told_in(999_999))


def _part(line):
    return int(line.split(", part ")[1].split()[0]) if ", part " in line \
        else 1


def _each_part(asked):
    """An episode for each message or part, whose text says which it is."""
    return answered(*(
        told_in(number, f"Of {number}, {_part(line)}") for number, line in
        zip(asked.numbers, (line for line in asked.part("messages")
                            if line.startswith("[")), strict=True)))


class Chain:
    def __init__(self, runs, seed):
        self.chance = random.Random(seed)
        # In some chains nearly every run fails, so that the first of them to
        # complete has many before it to finish.
        self.goes_well = self.chance.choice((0.4, 0.5, 0.85))
        self.runs = runs
        self.run = None
        self.start()

    def start(self):
        self.run = self.runs(Model(otherwise=self.answer),
                             segment=self.chance.choice((4, 8, 20))
                             ).start()

    def answer(self, asked):
        what = self.chance.random()
        if what < 0.1:
            # A stop, before the answer has come or just as it does.
            self.run.itself.stop()
            return self.chance.choice((_each_part(asked), CallFailed("Cut.")))
        return _each_part(asked) if what < 0.1 + 0.9 * \
            self.goes_well else self.chance.choice(
            (BAD, BAD, RefusedByModel("No."), DeadlinePassed("Late."),
             DeadlinePassed("Late."), AnswerCutOff("Cut off."),
             RequestInvalid("Not valid."), ModelUnavailable("Gone."),
             KeyError("a fault")))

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
            self.run.say("w" * self.chance.choice((1, 1, 1, 9, 9, 200)))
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
            if self.run.itself._stopping.is_set():
                self.run.stop()
                self.start()
            elif self.run.status(given)["state"] != "working":
                break
        self.held(given)

    def held(self, given):
        texts = [episode.text for episode in self.run.episodes()]
        assert len(texts) == len(set(texts)), sorted(texts)
        with self.run.database.reading(60, lambda: False) as unit:
            run = unit.run(given["task_id"])
            covered = unit.covered(run.number, "extract")
        if run.state == "completed":
            done = {number for each in covered
                    for number in range(each.first, each.last + 1)}
            assert done >= set(range(run.begins_after + 1, run.through + 1))


    def ends_well(self):
        self.run.stop()
        self.run = self.runs(Model(otherwise=_each_part), segment=20).start()
        self.run.say("w")
        given = self.run.ask()
        assert self.run.ended(given)["state"] == "completed"
        self.held(given)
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


@pytest.mark.parametrize("seed", range(20, 50))
def test_nothing_is_stored_twice_and_nothing_is_passed_over(runs, seed):
    chain = Chain(runs, seed)
    for _ in range(6):
        chain.step()
    chain.ends_well()
