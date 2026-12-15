"""Corrections: a statement that something said or recorded before is
wrong, taken into the record without editing it.

A correction is an episode of the kind "correction", which EXTRACT stores
as any other. Within its segment, after the EXTRACT and before the DECIDE,
each correction is resolved in turn, by one SELECT for each page of its
candidates read, at most PAGES:

  EXTRACT ─▶ SELECT, page by page,
             for each correction
          ─▶ DECIDE, given what each
             replaced episode touched

A correction can be resolved while it is live, replaces nothing and its
message is not the agent's. A correction the agent states is never
resolved: it supersedes nothing and stays an episode, as anything else
the agent states does, so no profile changes for it. The user's
confirmation of it is the user's own correction, and is resolved as any
other.

A correction's candidates are found here, in code: live episodes
recorded before it, by id, never itself, found three ways: by the
entities it concerns, by its words in the full-text index, and by the
time it states, when it states one: those whose range overlaps its own.
A correction states a time when its range is not the moment of its
message. They are ranked by how many of the three ways find them, then by
how well their words match, then by how many of its entities they share,
then the latest first, PAGE to a page. A page leaves out what the earlier
pages of the same correction showed, so a row written between two pages
moves none of them, and a page asked for again is the same page.

A selection sets the correction's replaces, marks the older episode
replaced by it, and marks stale the summaries of the older episode's
period; no event and no profile changes then. What the replaced episode
touched is read here for DECIDE: the event it belongs to now, open to
replacement, and that event's other live episodes, which follow its
replacement.

Every function runs inside a unit the caller opened."""

from collections.abc import Collection, Iterable
from typing import NamedTuple

from ..errors import WriteRefusedError
from ..store.port import Episode, Event, Owner, Unit
from .record import current_event, not_the_agents
from .staleness import mark_stale
from .times import is_moment
from .words import words

# The kind of episode that says something before it was wrong.
CORRECTION = "correction"

# Candidates to a page, and the most pages one correction's selection
# reads.
PAGE = 30
PAGES = 3


class Page(NamedTuple):
    """One page of a correction's candidates, best first, and whether a
    further page can be read."""
    candidates: tuple[Episode, ...]
    more: bool

    @property
    def ids(self) -> list[int]:
        return [candidate.id for candidate in self.candidates]


def resolvable(unit: Unit, episode: Episode | None) -> bool:
    """Whether an episode is a correction that can still be resolved:
    live, of the kind correction, replacing nothing yet, and not the
    agent's."""
    return (episode is not None and episode.kind == CORRECTION
            and episode.replaces is None and episode.replaced_by is None
            and not_the_agents(unit, [episode]) == [episode])


def correction(unit: Unit, id: int) -> Episode | None:
    """The correction with this id while it can still be resolved, or
    None."""
    found = unit.episode(id)
    return found if resolvable(unit, found) else None


def next_correction(unit: Unit, extract: int, after: int) -> int | None:
    """The first correction an EXTRACT stored after the episode after, by
    id, that can still be resolved and has a candidate at all, or None. A
    correction with no candidate has no selection: it goes to DECIDE as
    any other episode. One the agent stated has none either."""
    for episode in unit.episodes_of_tasks([extract]):
        if episode.id > after and resolvable(unit, episode) and \
                _ranked(unit, episode)[0]:
            return episode.id
    return None


def page(unit: Unit, found: Episode, shown: Collection[int],
         number: int) -> Page:
    """Page number of a correction's candidates: the best PAGE of those no
    earlier page showed, and whether a further page can be read, which it
    can while there are more and number is below PAGES."""
    ranked, known = _ranked(unit, found)
    left = [id for id in ranked if id not in set(shown)]
    candidates = tuple(known[id] if id in known else unit.episode(id)
                       for id in left[:PAGE])
    return Page(candidates, number < PAGES and len(left) > PAGE)


def replace(unit: Unit, found: Episode, older: int) -> None:
    """A selection's write: the correction replaces the older episode,
    which is marked replaced by it, and the summaries of the older
    episode's period, and of every period above it, are marked stale. No
    event and no profile changes. A correction replaces only while it can
    be resolved, and only a live episode recorded before it."""
    episode = unit.episode(older)
    if not resolvable(unit, found) or episode is None or \
            episode.replaced_by is not None or episode.id >= found.id:
        raise WriteRefusedError("a correction that can still be resolved "
                                "supersedes only a live episode recorded "
                                "before it")
    unit.replace_episode(found.id, older)
    mark_stale(unit, [episode.period])


def states_a_time(unit: Unit, found: Episode) -> bool:
    """Whether an episode states when its thing happened: its range is not
    the moment of its message. A day, a month, a year, a span of days and
    a stated clock time are each stated; a moment at its message is where
    an episode with no time of its own is put."""
    [message] = unit.messages([found.message])
    return not (is_moment(found.start, found.end)
                and found.start == message.time)


def _ranked(unit, found):
    """Every candidate of a correction by id, best first, with the rows the
    ways that found them gave."""
    known, shared = {}, {}
    for episode, count in unit.episodes_concerning(found.id, found.entities):
        known[episode.id], shared[episode.id] = episode, count
    matched = {match.id: match.rank for match in unit.search(
        "episode", words(found.sentence), before=found.id)}
    dated = set()
    if states_a_time(unit, found):
        for episode in unit.episodes_overlapping(found.id, found.start,
                                                 found.end):
            known[episode.id] = episode
            dated.add(episode.id)

    def rank(id):
        ways = (id in shared) + (id in matched) + (id in dated)
        return (-ways, id not in matched, matched.get(id, 0),
                -shared.get(id, 0), -id)

    return sorted(set(shared) | set(matched) | dated, key=rank), known


# What a replaced episode touched.


def event_of(unit: Unit, episode: Episode) -> Event | None:
    """The event an episode belongs to now, its own event's current one.
    An episode that joined none, as a correction not yet decided on,
    belongs to the event of the episode it replaced, and so on back, so
    that a correction of a correction in one segment reaches the event the
    first one opened. None when no episode of the line joined an event."""
    while episode is not None:
        if episode.event is not None:
            return current_event(unit, episode.event)
        episode = None if episode.replaces is None else \
            unit.episode(episode.replaces)
    return None


def followers(unit: Unit, event: Event) -> tuple[Episode, ...]:
    """An event's live episodes, which follow it to its replacement: those
    that joined it or any event it replaced, in the order they
    happened."""
    line = [event.id]
    while event.replaces is not None:
        event = unit.event(event.replaces)
        line.append(event.id)
    return unit.episodes_of_events(line)


class Replaced(NamedTuple):
    """An episode that a correction of the segment replaced: the
    correction, the older episode, and the id of the event it belongs to
    now, or None."""
    correction: int
    episode: Episode
    event: int | None


class OpenEvent(NamedTuple):
    """An event open to replacement: the event as it stands now, the
    owners whose profiles it changed, in the order they were recorded, its
    live episodes, and the corrections whose replaced episodes belong to
    it, by id."""
    event: Event
    changes: tuple[Owner, ...]
    followers: tuple[Episode, ...]
    opened_by: tuple[int, ...]

    def owners(self, kind: str) -> list[int]:
        """The ids of the entities or the relationships it changed."""
        return [owner.id for owner in self.changes if owner.kind == kind]


class Resolved(NamedTuple):
    """What the resolved corrections among a segment's episodes touched:
    each replaced episode, in the order of its correction, and each event
    open to replacement, by id."""
    replaced: tuple[Replaced, ...]
    open_events: dict[int, OpenEvent]

    def __bool__(self) -> bool:
        return bool(self.replaced)


def resolved(unit: Unit, episodes: Iterable[Episode]) -> Resolved:
    """What the resolved corrections among these live episodes touched:
    each episode a correction replaced, with the event it belongs to now;
    and each such event, open to replacement, with what it changed, its
    live episodes and the corrections that opened it."""
    replaced, opened = [], {}
    for episode in episodes:
        if episode.kind != CORRECTION or episode.replaces is None:
            continue
        older = unit.episode(episode.replaces)
        event = event_of(unit, older)
        replaced.append(Replaced(episode.id, older,
                                 None if event is None else event.id))
        if event is not None:
            opened.setdefault(event.id, (event, []))[1].append(episode.id)
    open_events = {}
    for id in sorted(opened):
        event, opened_by = opened[id]
        open_events[id] = OpenEvent(event, unit.changes_of(id),
                                    followers(unit, event),
                                    tuple(opened_by))
    return Resolved(tuple(replaced), open_events)
