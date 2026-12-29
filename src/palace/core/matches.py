"""What a search finds, over every kind of record it covers.

Each kind is ranked by itself, and the rows of a search take one from each
in turn, in the order of KINDS, for as long as it has more. That order holds
over the whole of a search and not within a page alone: a page goes on with
the kind whose turn it is, which the rows given of each kind tell."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any, NamedTuple

from palace.core import limits
from palace.core.cursors import Places
from palace.core.episodes import mention_rows
from palace.core.events import event_row
from palace.core.ids import EPISODE, EVENT, MESSAGE, MOMENT
from palace.core.references import Names, shown
from palace.core.times import Days, day_of
from palace.ports.db import Episode, Event, Message, Moment, Unit


@dataclass(frozen=True)
class Match:
    """A record that a search found, its text whole, as it is given. said_by
    is None for a kind that nobody says, and mentions, each with what it is,
    for one that has none. by_another is whether the text of another record
    finds it too, so that its own may hold none of the words."""

    kind: str
    number: int
    day: date
    said_by: str | None
    text: str
    mentions: list[dict[str, Any]] | None = None
    by_another: bool = False


def _message(found: Message, start_hour: int, names: Names) -> Match:
    """Its text is what somebody said, word for word, and refers to nobody."""
    return Match(MESSAGE, found.number, day_of(found.time, start_hour),
                 found.sender, found.text)


def _moment(found: Moment, start_hour: int, names: Names) -> Match:
    return Match(MOMENT, found.number, day_of(found.kept, start_hour), None,
                 shown(f"{found.what}\n{found.note}", names))


def _episode(found: Episode, start_hour: int, names: Names) -> Match:
    """Its day is stored with it."""
    return Match(EPISODE, found.number, found.day, found.said_by,
                 shown(found.text, names),
                 mention_rows(found.mentions, found.what, names))


def _event(found: Event, start_hour: int, names: Names) -> Match:
    """It is of the day of its last episode. Its episodes find it, and are not
    given: one may say what was put right since."""
    row = event_row(found, names)
    return Match(EVENT, found.number, found.days[-1], None, row["text"],
                 row["mentions"], by_another=True)


def _by_the_clock(days: Days) -> dict[str, Any]:
    return {"since": days.since, "before": days.before}


def _by_the_day(days: Days) -> dict[str, Any]:
    return {"first": days.first, "last": days.last}


class _Kind(NamedTuple):
    """How a kind of record is searched, by a unit's own operations; what
    bounds that to the days looked in; and what one that is found is as a
    match, by the hour a day starts and the names of the day."""

    newest: Callable[[Unit], int]
    search: Callable[[Unit], Callable[..., Sequence[Any]]]
    bounds: Callable[[Days], dict[str, Any]]
    match: Callable[[Any, int, Names], Match]


_KINDS = {
    MESSAGE: _Kind(lambda unit: unit.newest_message(),
                   lambda unit: unit.search_messages, _by_the_clock,
                   _message),
    MOMENT: _Kind(lambda unit: unit.newest_moment(),
                  lambda unit: unit.search_moments, _by_the_clock, _moment),
    EVENT: _Kind(lambda unit: unit.newest_event(),
                 lambda unit: unit.search_events, _by_the_day, _event),
    EPISODE: _Kind(lambda unit: unit.newest_episode(),
                   lambda unit: unit.search_episodes, _by_the_day, _episode)}

# The kinds of record a search covers.
KINDS = tuple(_KINDS)


def begins(unit: Unit, kinds: Sequence[str]) -> Places:
    """Where the first page of a search of these kinds begins."""
    return {kind: (_KINDS[kind].newest(unit), 0) for kind in kinds}


def found_in_turn(unit: Unit, places: Places, words: Sequence[str],
                  days: Days) -> list[Match]:
    """The matches from places on, of the days looked in, in the order they
    are given in: those of a page and, where there are more, at least one
    after it."""
    turns, names = [], unit.names()
    for order, kind in enumerate(kind for kind in KINDS if kind in places):
        newest, given = places[kind]
        held = _KINDS[kind]
        found = held.search(unit)(
            words, newest=newest, skip=given, most=limits.PAGE + 1,
            **held.bounds(days))
        turns += [((place, order), held.match(each, days.start_hour, names))
                  for place, each in enumerate(found, given)]
    return [match for _, match in sorted(turns, key=lambda turn: turn[0])]


def places_after(places: Places, given: Sequence[Match]) -> Places:
    """Where the page after these matches begins."""
    return {kind: (newest, count + sum(match.kind == kind for match in given))
            for kind, (newest, count) in places.items()}
