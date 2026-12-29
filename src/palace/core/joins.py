"""What decide_event is asked about: joins, each of episodes that are taken
for one thing, with the event that they would belong to, where there is one.

An event that comes to more than EVENT_EPISODES is given by its text, by every
episode that joins it and by the newest of the rest, and the prompt says how
many are left out. These are not read either, since an event may be told for
years: earlier_given says how many of its episodes are to be asked for, and of
the others no more is taken than the check of an answer needs."""

from collections.abc import Collection, Sequence
from dataclasses import dataclass, replace
from datetime import date
from typing import Any, NamedTuple

from palace.core import limits
from palace.core.answers import wrong_with_events
from palace.core.decided import EVENTS
from palace.core.episodes import place_of
from palace.core.lines import (
    join_lines,
    names_of_the_parties,
    size,
    standing_line,
)
from palace.core.reasons import Reason
from palace.core.references import Names, names_of
from palace.core.templates import Template
from palace.core.times import unless_repeated
from palace.ports.db import Entity, Episode

_TEMPLATE = Template(EVENTS)


class Stated(NamedTuple):
    """What an event states: its text, and the time that it tells of."""

    text: str
    told_from: str | None
    told_to: str | None


def earlier_given(has: int, joining: int) -> int:
    """How many of its episodes an event is given by, the newest of so many
    that it has, where so many join it: all, or of one that comes to too many
    with those the NEWEST_EPISODES."""
    return has if has + joining <= limits.EVENT_EPISODES else \
        min(has, limits.NEWEST_EPISODES)


class LeftOut(NamedTuple):
    """What is taken of the episodes of an event that are not given: how many
    they are; the first of them, which is the event's first in the log; and
    the days on which the event was said."""

    count: int
    first: Episode
    days: Collection[date]


@dataclass(frozen=True)
class Join:
    """A join by its number in the prompt. stands is what its event states,
    and earlier are the newest of that event's episodes, as many as
    earlier_given says, None and none for an event that is new. joining are
    the episodes that join it, none of which it has. left_out says what there
    is to say of its other episodes, or is None where there are none."""

    number: int
    stands: Stated | None
    earlier: tuple[Episode, ...]
    joining: tuple[Episode, ...]
    left_out: LeftOut | None = None

    def text(self, names: Names) -> str:
        """The join as the prompt has it, its episodes in the order of the
        log."""
        return join_lines(
            self.number, self.stands and standing_line(
                self.stands.told_from, self.stands.told_to,
                self.stands.text, names),
            self.left_out.count if self.left_out else 0,
            sorted((*self.earlier, *self.joining), key=place_of), names)

    def without_earlier(self) -> "Join":
        """The same join with every episode of its event left out, one of
        which may be why it is not taken."""
        out = self.left_out or LeftOut(0, self.earlier[0], ())
        return replace(self, earlier=(), left_out=LeftOut(
            out.count + len(self.earlier), out.first,
            {*out.days, *(each.day for each in self.earlier)}))

    @property
    def first(self) -> Episode:
        """The first in the log of all that the event is then made of."""
        return min((*self.earlier, *self.joining, *(
            [self.left_out.first] if self.left_out else [])), key=place_of)

    @property
    def days(self) -> set[date]:
        """The days on which any of that was said."""
        return {*(each.day for each in (*self.earlier, *self.joining)),
                *(self.left_out.days if self.left_out else ())}


def calls_of(joins: Sequence[Join], names: Names) -> list[tuple[Join, ...]]:
    """The joins of a batch as they are asked about, as many in each call as
    fit into JOINS tokens, in their order."""
    calls: list[tuple[Join, ...]] = []
    room = 0
    for join in joins:
        # An empty line stands between each two.
        length = sum(map(size, (*join.text(names).split("\n"), "")))
        if not calls or length > room:
            calls.append(())
            room = limits.JOINS
        calls[-1] += (join,)
        room -= length
    return calls


@dataclass(frozen=True)
class ToJoin:
    """All that a call of decide_event is asked about, and what is made of
    its answer. everybody are all whom the memory knows, and start_hour is the
    hour a day starts."""

    joins: tuple[Join, ...]
    everybody: tuple[Entity, ...]
    start_hour: int

    def prompt(self, reasons: str) -> str:
        """The prompt, with the reasons for which the answer before was
        refused, or nothing."""
        names = names_of(self.everybody)
        return _TEMPLATE.filled(
            **names_of_the_parties(self.everybody),
            joins="\n\n".join(join.text(names) for join in self.joins),
            reasons=reasons)

    def wrong_with(self, answer: Any) -> list[Reason]:
        """Why an answer is refused, or nothing."""
        return wrong_with_events(answer, {
            join.number: join.first.time for join in self.joins},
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
            event = events[join.number]
            begins = event["from"]
            if len(join.days) == 1:
                begins = unless_repeated(begins, join.first.time,
                                         self.start_hour)
            held[join.number] = Stated(event["text"], begins, event["to"]) \
                if event["one_thing"] else None
        return held
