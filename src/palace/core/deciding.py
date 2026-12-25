"""What one call of decide is asked about and given: a batch of new episodes,
and beside it what the memory holds that they may be about.

The prompt has room for so much, and it is given in one order. The episodes
take what they take. Beside them stand the people and their relationships, the
moments, each in a room of its own, and the instructions. The episodes that
came before the batch on its day take what these leave, but for the least that
is kept for the candidates, and the candidates what is then left."""

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from functools import cached_property
from typing import NamedTuple

from palace.core import limits
from palace.core.batches import Batch
from palace.core.candidates import Candidate
from palace.core.limits import tokens
from palace.core.lines import (
    day_line,
    fitting,
    moment_line,
    new_episode_line,
    person_line,
    relationship_line,
    size,
)
from palace.core.quoting import quoted
from palace.ports.db import Episode, Moment, Person, Place


class Related(NamedTuple):
    """What the memory holds of two people, by their numbers, with the last
    episode that names both, or None where none does."""

    first: int
    second: int
    line: str
    last: Place | None


class OfTheDay(NamedTuple):
    """An episode that was said before a batch on a day of the batch's, and
    the event that holds it, or None."""

    episode: Episode
    event: int | None


@dataclass(frozen=True)
class Beside:
    """A batch, and what stands beside it whatever its day is: the lines of
    the people and the relationships that have room, and the numbers of these
    people; the moments that have, and those that have none and are left for
    another call; and the instructions."""

    batch: Batch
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
            map(size, (*map(new_episode_line, self.batch), *self.people,
                       *self.relationships,
                       *map(moment_line, self.moments)))) - tokens(
            quoted(self.instructions))


def beside(batch: Batch, people: Iterable[Person],
           related: Iterable[Related], moments: Sequence[Moment],
           instructions: str) -> Beside:
    """What stands beside a batch, of all the people that the memory knows,
    all the relationships that it holds and the moments that go with the
    batch, in the order they are to be given in."""
    ranked = _of_the_batch(batch, people)
    lines = [person_line(each.entity.number, each.entity.profile)
             for each in ranked]
    count = fitting(lines, limits.PEOPLE)
    numbers = frozenset(each.entity.number for each in ranked[:count])
    pairs = [relationship_line(each.first, each.second, each.line)
             for each in sorted(related, key=lambda each: _last_first(
                 each.last)) if {each.first, each.second} <= numbers]
    # The two share one room, in which everybody comes before any pair.
    pairs = pairs[:fitting(pairs, limits.PEOPLE - sum(map(size, lines)))]
    kept = fitting(map(moment_line, moments), limits.MOMENTS_GIVEN)
    return Beside(batch, tuple(lines[:count]), tuple(pairs), numbers,
                  tuple(moments[:kept]), tuple(moments[kept:]), instructions)


@dataclass(frozen=True)
class Day:
    """What is given of the days of a batch before it, in the order of the
    log, and the room that is then left for the candidates, in tokens. dated
    is whether the batch has several days, so that each line has its date."""

    given: tuple[OfTheDay, ...]
    dated: bool
    room: int

    @property
    def lines(self) -> tuple[str, ...]:
        return tuple(_line_of(each, self.dated) for each in self.given)

    def no_candidates(self, episodes_of: Mapping[int, Collection[int]]
                      ) -> tuple[frozenset[int], frozenset[int]]:
        """What is given with the day and is no candidate beside it, by its
        numbers: the loose episodes, and the events of which every episode is
        there. episodes_of has the episodes of each of events."""
        there = {each.episode.number for each in self.given}
        return (frozenset(each.episode.number for each in self.given
                          if each.event is None),
                frozenset(event for event in self.events
                          if there.issuperset(episodes_of[event])))

    @property
    def events(self) -> frozenset[int]:
        """The events that hold an episode which is given."""
        return frozenset(each.event for each in self.given
                         if each.event is not None)


def the_day(around: Beside, before: Sequence[OfTheDay]) -> Day:
    """What is given of the episodes that were said before a batch on its
    days, which are before, in the order of the log: every one where there is
    room, and else in turn the last and the first that is left, until one does
    not fit, so that what is left out is the middle."""
    dated = len({each.day for each in around.batch}) > 1
    sizes = [size(_line_of(each, dated)) for each in before]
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
               max(0, min(left, limits.CANDIDATES_MOST)))


@dataclass(frozen=True)
class ToDecide:
    """All that a call of decide is asked about and given."""

    around: Beside
    day: Day
    candidates: tuple[Candidate, ...]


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
            return 0, 0 if role == "user" else 1, 0, number
        return 1 if about[number] else 2, *_last_first(person.last), number

    return sorted((each for each in people if each.entity.role or
                   each.entity.number in about), key=rank)


def _last_first(place: Place | None) -> tuple[int, int]:
    return (0, 0) if place is None else (-place.message, -place.episode)


def _line_of(each: OfTheDay, dated: bool) -> str:
    return day_line(each.episode, each.event, dated)
