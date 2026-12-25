"""What else of the memory is given beside a batch, in which a new episode's
thing may have been told before: current events, and loose episodes, which no
event joins. The database finds them, for each episode by its words and by the
names in it, and here is said which of them are kept and in what order.

An episode keeps seven at most: four by its words, for which the best events
and the best loose episodes are taken in turn, an event first, since the
ranks of two searches are not on one scale; and three by a name, the latest,
none that is among those four. A place that no name fills goes to the
words."""

from collections.abc import Iterator, Sequence
from datetime import date
from itertools import chain, zip_longest
from typing import NamedTuple

from palace.core import limits
from palace.core.lines import episode_line, event_line, fitting
from palace.core.words import telling_words
from palace.ports.db import Episode, Person

# How many records each of the three searches for an episode is asked for, so
# that no place stays empty that something could fill: by its words all seven,
# and by a name three beside the four that may be found by words already.
SEARCHED = limits.BY_WORDS + limits.BY_NAME


class GivenEvent(NamedTuple):
    """What decide is given of an event: its number, whether it lasts, the
    days on which it was said, each once, the time that it tells of, and its
    text."""

    number: int
    lasting: bool
    days: Sequence[date]
    told_from: str | None
    told_to: str | None
    text: str


Candidate = GivenEvent | Episode


class Found(NamedTuple):
    """What the searches for one new episode found, each at most SEARCHED:
    events and loose episodes by its words, the best first; and either by a
    name, the latest first. None is of the batch, nor given with the day."""

    events: Sequence[GivenEvent] = ()
    loose: Sequence[Episode] = ()
    named: Sequence[Candidate] = ()


class Sought(NamedTuple):
    """What the candidates of a new episode are looked for by: words, any of
    which a text may hold, and the numbers of people and the mentions, any of
    which a record may name."""

    words: tuple[str, ...]
    people: tuple[int, ...]
    mentions: tuple[str, ...]


def sought(episode: Episode, people: Sequence[Person]) -> Sought:
    """What an episode's candidates are looked for by, of all that it names,
    whether or not it is about them. The parties are left out, and the words
    of their names, since they are in nearly every episode."""
    parties = [each.entity for each in people if each.entity.role]
    numbers = {each.number for each in parties}
    return Sought(
        telling_words(episode.text, [
            name for each in parties
            for name in (each.profile.name, *each.profile.other_names)]),
        tuple(each for each in episode.entities if each not in numbers),
        tuple(episode.mentions))


def chosen(found: Sequence[Found], room: int) -> tuple[Candidate, ...]:
    """The candidates of a batch that fit into so many tokens, of what was
    found for each of its episodes: the first by words of every episode, then
    the first by a name of every one, then the second by words, and so on.
    Each is given once, and the first that does not fit ends them. The events
    come first, and each kind by its numbers."""
    once: dict[tuple[bool, int], Candidate] = {}
    for each in _in_turn(list(map(_seven, found))):
        once.setdefault(_key(each), each)
    kept = list(once.values())
    kept = kept[:fitting(map(candidate_line, kept), room)]
    return tuple(sorted(kept, key=_key))


def candidate_line(each: Candidate) -> str:
    return event_line(*each) if isinstance(each, GivenEvent) else \
        episode_line(each)


def _seven(found: Found) -> tuple[list[Candidate], list[Candidate]]:
    """Those that an episode keeps by its words, and those by a name."""
    words = [each for pair in zip_longest(found.events, found.loose)
             for each in pair if each is not None]
    first = set(map(_key, words[:limits.BY_WORDS]))
    named = [each for each in found.named
             if _key(each) not in first][:limits.BY_NAME]
    held = set(map(_key, named))
    words = [each for each in words if _key(each) not in held]
    return words[:SEARCHED - len(named)], named


def _in_turn(sevens: Sequence[tuple[list[Candidate], list[Candidate]]]
             ) -> Iterator[Candidate]:
    for place in range(SEARCHED):
        for by in range(2):
            yield from chain.from_iterable(
                each[by][place:place + 1] for each in sevens)


def _key(each: Candidate) -> tuple[bool, int]:
    """Which record it is. An event comes before an episode."""
    return not isinstance(each, GivenEvent), each.number
