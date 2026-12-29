"""What one call of decide is asked about and given: a batch of new episodes,
and beside it what the memory holds that they may be about.

The prompt has room for so much, and it is given in one order. The episodes
take what they take. Beside them stand the people and their relationships, the
moments, each in a room of its own, and the instructions. The episodes that
came before the batch on its day take what these leave, but for the least that
is kept for the candidates, and the candidates what is then left."""

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from functools import cached_property
from typing import Any

from palace.core import limits
from palace.core.answers import Numbers, wrong_with_decision
from palace.core.batches import Batch
from palace.core.candidates import Candidate, candidate_line
from palace.core.decided import FUNCTION
from palace.core.episodes import last_first
from palace.core.limits import tokens
from palace.core.lines import (
    day_line,
    fitting,
    moment_line,
    names_of_the_parties,
    new_episode_line,
    person_line,
    relationship_line,
    size,
)
from palace.core.parties import ROLES
from palace.core.quoting import quoted
from palace.core.reasons import Reason
from palace.core.references import Names, names_of, shown
from palace.core.standing import standing
from palace.core.templates import Template
from palace.ports.db import Episode, Event, Moment, Person, Relationship

_TEMPLATE = Template(FUNCTION)


@dataclass(frozen=True)
class Beside:
    """A batch, and what stands beside it whatever its day is: what the
    parties are called, by their roles; the names of the day, of everybody;
    the lines of the people and the relationships that have room, and the
    numbers of these people; the moments that have, and those that have none
    and are left for another call; and the instructions."""

    batch: Batch
    parties: Mapping[str, str]
    names: Names
    people: tuple[str, ...]
    relationships: tuple[str, ...]
    numbers: frozenset[int]
    moments: tuple[Moment, ...]
    left: tuple[Moment, ...]
    instructions: str

    @cached_property
    def room(self) -> int:
        """The tokens that are left for the day and the candidates."""
        return limits.PROMPT - limits.OWN_WORDS - limits.REASONS - sum(
            map(size, (*self.new_episodes, *self.people,
                       *self.relationships, *self.moment_lines))) - tokens(
            self.as_instructed)

    @property
    def new_episodes(self) -> tuple[str, ...]:
        """The lines of the batch."""
        return tuple(new_episode_line(each, self.names)
                     for each in self.batch)

    @property
    def moment_lines(self) -> tuple[str, ...]:
        return tuple(moment_line(each, self.names) for each in self.moments)

    @property
    def as_instructed(self) -> str:
        """The instructions as the prompt has them."""
        return quoted(shown(self.instructions, self.names))


def beside(batch: Batch, people: Sequence[Person],
           related: Iterable[Relationship], moments: Sequence[Moment],
           instructions: str) -> Beside:
    """What stands beside a batch, of all the people that the memory knows,
    all the relationships that it holds and the moments that go with the
    batch, in the order they are to be given in."""
    ranked = _of_the_batch(batch, people)
    names = names_of(each.entity for each in people)
    lines = [person_line(each.entity, names) for each in ranked]
    count = fitting(lines, limits.PEOPLE)
    numbers = frozenset(each.entity.number for each in ranked[:count])
    pairs = [relationship_line(each.first, each.second, each.line, names)
             for each in sorted(related,
                                key=lambda each: last_first(each.last))
             if {each.first, each.second} <= numbers]
    # The two share one room, in which everybody comes before any pair.
    pairs = pairs[:fitting(pairs, limits.PEOPLE - sum(map(size, lines)))]
    kept = fitting((moment_line(each, names) for each in moments),
                   limits.MOMENTS_GIVEN)
    return Beside(batch, names_of_the_parties(each.entity for each in people),
                  names, tuple(lines[:count]), tuple(pairs), numbers,
                  tuple(moments[:kept]), tuple(moments[kept:]), instructions)


@dataclass(frozen=True)
class Day:
    """What is given of the days of a batch before it, in the order of the
    log, and the room that is then left for the candidates, in tokens. dated
    is whether the batch has several days, so that each line has its date."""

    given: tuple[Episode, ...]
    dated: bool
    room: int

    def lines(self, names: Names) -> tuple[str, ...]:
        return tuple(day_line(each, self.dated, names) for each in self.given)

    def no_candidates(self, episodes_of: Mapping[int, Collection[int]]
                      ) -> tuple[frozenset[int], frozenset[int]]:
        """What is given with the day and is no candidate beside it, by its
        numbers: the loose episodes, and the events of which every episode is
        there. episodes_of has the episodes of each of events."""
        there = {each.number for each in self.given}
        return (frozenset(each.number for each in self.given
                          if each.event is None),
                frozenset(event for event in self.events
                          if there.issuperset(episodes_of[event])))

    @property
    def events(self) -> frozenset[int]:
        """The events that hold an episode which is given."""
        return frozenset(each.event for each in self.given
                         if each.event is not None)


def the_day(around: Beside, before: Sequence[Episode]) -> Day:
    """What is given of the episodes that were said before a batch on its
    days, which are before, in the order of the log: every one where there is
    room, and else in turn the last and the first that is left, until one does
    not fit, so that what is left out is the middle."""
    dated = len({each.day for each in around.batch}) > 1
    sizes = [size(day_line(each, dated, around.names)) for each in before]
    room = around.room - limits.CANDIDATES_LEAST
    first, last = 0, len(before)
    while first < last:
        from_the_end = first == len(before) - last
        room -= sizes[last - 1 if from_the_end else first]
        if room < 0:
            break
        if from_the_end:
            last -= 1
        else:
            first += 1
    left = around.room - sum(sizes[:first]) - sum(sizes[last:])
    return Day((*before[:first], *before[last:]), dated,
               min(left, limits.CANDIDATES_MOST))


@dataclass(frozen=True)
class ToDecide:
    """All that a call of decide is asked about and given, and what is made
    of its answer."""

    around: Beside
    day: Day
    candidates: tuple[Candidate, ...]

    def prompt(self, reasons: str) -> str:
        """The prompt, with the reasons for which the answer before was
        refused, or nothing."""
        around, names = self.around, self.around.names
        return _TEMPLATE.filled(
            **around.parties, episodes=_lines(around.new_episodes),
            same_day=_lines(self.day.lines(names)),
            earlier_events=_lines(candidate_line(each, names)
                                  for each in self._events),
            earlier_episodes=_lines(candidate_line(each, names)
                                    for each in self._loose),
            entities=_lines(around.people),
            relationships=_lines(around.relationships),
            moments=_lines(around.moment_lines),
            instructions=around.as_instructed, reasons=reasons)

    def wrong_with(self, answer: Any) -> list[Reason]:
        """Why an answer is refused, or nothing."""
        return wrong_with_decision(answer, Numbers(
            {each.number for each in self.around.batch},
            {each.number for each in self._earlier},
            {*self.day.events, *(each.number for each in self._events)},
            self.around.numbers,
            {each.number for each in self.around.moments}))

    def stands(self, answer: Any) -> dict[str, Any]:
        """What is kept of an answer that was not refused, or of None where
        every one was, as standing says."""
        return standing(
            answer, self.around.batch, self._earlier,
            {each.number: each.event for each in self.day.given
             if each.event is not None}, self.around.instructions)

    @property
    def beside(self) -> tuple[Candidate, ...]:
        """The episodes and the events that stand beside the batch."""
        return *self.day.given, *self.candidates

    def beside_only(self, first: int, end: int) -> "ToDecide":
        """The same call with no more beside the batch than these of beside,
        from the first to the one before the end."""
        given = len(self.day.given)
        return replace(
            self, day=replace(self.day, given=self.day.given[first:end]),
            candidates=self.candidates[max(first - given, 0):
                                       max(end - given, 0)])

    @property
    def _events(self) -> list[Event]:
        return [each for each in self.candidates if isinstance(each, Event)]

    @property
    def _loose(self) -> list[Episode]:
        return [each for each in self.candidates if isinstance(each, Episode)]

    @property
    def _earlier(self) -> list[Episode]:
        """The episodes that are given beside the new ones."""
        return [*self.day.given, *self._loose]


def _lines(lines: Iterable[str]) -> str:
    return "\n".join(lines)


def _of_the_batch(batch: Batch, people: Iterable[Person]) -> list[Person]:
    """The parties, the people that the episodes are about, and those that
    they only name, each of the two with those that were named last first."""
    about: dict[int, bool] = {}
    for episode in batch:
        for number, subject in episode.entities.items():
            about[number] = about.get(number, False) or subject

    def rank(person: Person) -> tuple[int, int, int, int]:
        number, role = person.entity.number, person.entity.role
        if role:
            return 0, ROLES.index(role), 0, number
        return 1 if about[number] else 2, *last_first(person.last), number

    return sorted((each for each in people if each.entity.role or
                   each.entity.number in about), key=rank)
