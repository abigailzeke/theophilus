"""What decide_event is asked about: joins, each of episodes that are taken
for one thing, with the event that they would belong to, where there is one.

An event that comes to more than EVENT_EPISODES is given by its text, by every
episode that joins it and by the newest of the rest, and the prompt says how
many are left out."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, NamedTuple

from palace.core import limits
from palace.core.answers import wrong_with_events
from palace.core.batches import place_of
from palace.core.lines import (
    join_lines,
    names_of_the_parties,
    size,
    standing_line,
)
from palace.core.reasons import Reason
from palace.core.templates import Template
from palace.core.times import unless_repeated
from palace.ports.db import Episode, Person

_TEMPLATE = Template("decide_event")


class Stated(NamedTuple):
    """What an event states: its text, and the time that it tells of."""

    text: str
    told_from: str | None
    told_to: str | None


@dataclass(frozen=True)
class Join:
    """A join by its number in the prompt. stands is what its event states,
    and earlier has all of that event's episodes, None and none for an event
    that is new. joining are the episodes that join it, none of which it
    has."""

    number: int
    stands: Stated | None
    earlier: tuple[Episode, ...]
    joining: tuple[Episode, ...]

    @property
    def episodes(self) -> list[Episode]:
        """All that the event is then made of, in the order of the log."""
        return sorted((*self.earlier, *self.joining), key=place_of)

    @property
    def text(self) -> str:
        """The join as the prompt has it."""
        earlier = sorted(self.earlier, key=place_of)
        if len(earlier) + len(self.joining) > limits.EVENT_EPISODES:
            earlier = earlier[-limits.NEWEST_EPISODES:]
        return join_lines(
            self.number, self.stands and standing_line(
                self.stands.told_from, self.stands.told_to,
                self.stands.text), len(self.earlier) - len(earlier),
            sorted((*earlier, *self.joining), key=place_of))


def calls_of(joins: Sequence[Join]) -> list[tuple[Join, ...]]:
    """The joins of a batch as they are asked about, as many in each call as
    fit into JOINS tokens, in their order."""
    calls: list[tuple[Join, ...]] = []
    room = 0
    for join in joins:
        # An empty line stands between each two.
        length = sum(map(size, (*join.text.split("\n"), "")))
        if not calls or length > room:
            calls.append(())
            room = limits.JOINS
        calls[-1] += (join,)
        room -= length
    return calls


@dataclass(frozen=True)
class ToJoin:
    """All that a call of decide_event is asked about, and what is made of
    its answer. people are those that the memory knows, of whom the parties
    are named, and start_hour is the hour a day starts."""

    joins: tuple[Join, ...]
    people: Sequence[Person]
    start_hour: int

    def prompt(self, reasons: str) -> str:
        """The prompt, with the reasons for which the answer before was
        refused, or nothing."""
        return _TEMPLATE.filled(
            **names_of_the_parties(self.people),
            joins="\n\n".join(join.text for join in self.joins),
            reasons=reasons)

    def wrong_with(self, answer: Any) -> list[Reason]:
        """Why an answer is refused, or nothing."""
        return wrong_with_events(answer, {
            join.number: join.episodes[0].time for join in self.joins},
            self.start_hour)

    def stated(self, answer: Any) -> dict[int, Stated | None]:
        """What the event of each join states, by the join's number, of an
        answer that was not refused, and None for one that is not one thing.
        A beginning that only repeats when the first of the episodes was said
        is left out where all of them were said on that day. Where they were
        not, it says which of the days it was."""
        held = {}
        events = {each["join"]: each for each in answer["events"]}
        for join in self.joins:
            event, told = events[join.number], join.episodes
            begins = event["from"]
            if len({each.day for each in told}) == 1:
                begins = unless_repeated(begins, told[0].time,
                                         self.start_hour)
            held[join.number] = Stated(event["text"], begins, event["to"]) \
                if event["one_thing"] else None
        return held
