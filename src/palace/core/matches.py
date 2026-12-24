"""What a search finds, over every kind of record it covers.

Each kind is ranked by itself, and the rows of a search take one from each
in turn, in the order of KINDS, for as long as it has more. That order holds
over the whole of a search and not within a page alone: a page goes on with
the kind whose turn it is, which the rows given of each kind tell."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, NamedTuple

from palace.core import limits
from palace.core.cursors import Places
from palace.core.ids import MESSAGE, MOMENT
from palace.ports.db import Message, Moment, Unit


@dataclass(frozen=True)
class Match:
    """A record that a search found, its text whole. said_by is None for a
    kind that nobody says."""

    kind: str
    number: int
    time: datetime
    said_by: str | None
    text: str


def _message(found: Message) -> Match:
    return Match(MESSAGE, found.number, found.time, found.sender, found.text)


def _moment(found: Moment) -> Match:
    return Match(MOMENT, found.number, found.kept, None,
                 f"{found.what}\n{found.note}")


class _Kind(NamedTuple):
    """How a kind of record is searched, by a unit's own operations, and
    what one that is found is as a match."""

    newest: Callable[[Unit], int]
    search: Callable[[Unit], Callable[..., Sequence[Any]]]
    match: Callable[[Any], Match]


_KINDS = {
    MESSAGE: _Kind(lambda unit: unit.newest_message(),
                   lambda unit: unit.search_messages, _message),
    MOMENT: _Kind(lambda unit: unit.newest_moment(),
                  lambda unit: unit.search_moments, _moment)}

# The kinds of record a search covers.
KINDS = tuple(_KINDS)


def begins(unit: Unit, kinds: Sequence[str]) -> Places:
    """Where the first page of a search of these kinds begins."""
    return {kind: (_KINDS[kind].newest(unit), 0) for kind in kinds}


def found_in_turn(unit: Unit, places: Places, words: Sequence[str],
                  since: datetime | None, before: datetime | None
                  ) -> list[Match]:
    """The matches from places on, in the order they are given in: those of
    a page and, where there are more, at least one after it."""
    turns = []
    for order, kind in enumerate(kind for kind in KINDS if kind in places):
        newest, given = places[kind]
        found = _KINDS[kind].search(unit)(
            words, newest=newest, skip=given, most=limits.PAGE + 1,
            since=since, before=before)
        turns += [((place, order), _KINDS[kind].match(each))
                  for place, each in enumerate(found, given)]
    return [match for _, match in sorted(turns, key=lambda turn: turn[0])]


def places_after(places: Places, given: Sequence[Match]) -> Places:
    """Where the page after these matches begins."""
    return {kind: (newest, count + sum(match.kind == kind for match in given))
            for kind, (newest, count) in places.items()}
