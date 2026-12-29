"""An event: how it is written, out of the episodes that are one thing, and
the row by which it is given.

What an event is, is read from its episodes, and is stored nowhere again: it
is lasting when one of them is, names whatever they name, is about whom the
first that was told and that lasts is about, and belongs to every day on which
one of them was said. A version holds, beside them, what is now known of the
one thing, and the time that this tells of."""

from collections.abc import Collection
from typing import Any

from palace.core import limits
from palace.core.episodes import episode_row, mention_rows, place_of
from palace.core.failures import UNKNOWN_RECORD, Failure, invalid
from palace.core.ids import ENTITY, EPISODE, EVENT, number_of, shown_id
from palace.core.json_text import size
from palace.core.references import Names, shown
from palace.core.times import days_told_of
from palace.core.versions import Clock, made_now
from palace.ports.db import Episode, Event, NewEvent, Unit


def written(unit: Unit, clock: Clock, by: str, text: str,
            told_from: str | None, told_to: str | None,
            joins: Collection[int], event: int | None = None
            ) -> tuple[int, int]:
    """Write what is now known of one thing, as the next version of an event,
    or where none is named as the first of a new one, and return the number of
    the event and that of the version. by is what made it, in one word.

    It has every episode that the version before it had, and those of the
    numbers in joins, which no other event holds. The days of the time that it
    tells of are worked out by the hour that was kept with the first episode
    there is, and where only the end of that time is told, from the day of the
    first of its own episodes in the log."""
    if event is None:
        number, last, had = unit.newest_event() + 1, None, ()
    else:
        held = unit.event(event)
        number, last, had = held.number, held.version, held.episodes
    # Of those that it had, the first in the log is known.
    first = min(map(unit.episode, {*had[:1], *joins}), key=place_of)
    version = (last or 0) + 1
    unit.add_event(number, version, NewEvent(
        text, told_from, told_to, days_told_of(
            told_from, told_to, first.day, unit.day_start().hour),
        tuple(dict.fromkeys((*had, *joins)))),
        made_now(unit, clock, by, last))
    return number, version


def event_number(id: str) -> int:
    number = number_of(EVENT, id)
    if number is None:
        raise invalid(f"id is the ID of an event, such as "
                      f"{shown_id(EVENT, 12)}, as list_what_happened and "
                      f"search_text give it.")
    return number


def no_event() -> Failure:
    return Failure(UNKNOWN_RECORD, "There is no event with this ID. Find it "
                                   "with list_what_happened or search_text, "
                                   "and take its ID from there.")


def stands_at(happened: Event | Episode) -> int:
    """The number of the episode at which one of either stands in the order of
    the log: an event stands at its last."""
    return happened.episodes[-1] if isinstance(happened, Event) else \
        happened.number


def happened_row(happened: Event | Episode, names: Names,
                 room: int) -> dict[str, Any]:
    """The row of either, that of an event no longer than room."""
    return event_row_within(happened, names, room) \
        if isinstance(happened, Event) else episode_row(happened, names)


def event_row_within(event: Event, names: Names, room: int
                     ) -> dict[str, Any]:
    """An event, which gives fewer of each where its names are so long that
    its row would take more than room."""
    for most in range(limits.PAGE, 0, -1):
        row = event_row(event, names, most)
        if size(row) <= room:
            break
    return row


def event_row(event: Event, names: Names,
              most: int = limits.PAGE) -> dict[str, Any]:
    """An event, with the newest of its days, its people, its mentions and
    its episodes, at most so many of each, in the order of the log: the last
    is the one that an episode had last. told says how many episodes it has,
    so that a reader sees where a list goes on. With a page's rows of each,
    and names as long as they may be, it can be longer than a page is."""
    return {
        "id": shown_id(EVENT, event.number), "version": event.version,
        "days": [day.isoformat() for day in event.days[-most:]],
        "from": event.told_from, "to": event.told_to,
        "lasting": event.lasting, "text": shown(event.text, names),
        "entities": [{"id": shown_id(ENTITY, number), "name": name}
                     for number, name in [*event.names.items()][-most:]],
        "mentions": mention_rows(event.mentions[-most:], event.what, names),
        "episodes": [shown_id(EPISODE, number)
                     for number in event.episodes[-most:]],
        "told": len(event.episodes)}
