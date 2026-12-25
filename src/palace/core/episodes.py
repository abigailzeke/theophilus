"""An episode: how it is written, on the day it was said, and the row by which
it is given; and the hour a day starts, which is kept with the first."""

from collections.abc import Callable
from dataclasses import replace
from typing import Any, NamedTuple

from palace.core.failures import UNKNOWN_RECORD, Failure, invalid
from palace.core.ids import ENTITY, EPISODE, EVENT, number_of, shown_id
from palace.core.times import day_of, days_told_of, shown_time
from palace.ports.db import DayStart, Episode, NewEpisode, Place, Unit
from palace.ports.names import alike


class KeptHour(NamedTuple):
    """What the memory says of the hour a day starts: the one it keeps, or
    None while that of the settings holds, and whether the settings may still
    be given another."""

    start: DayStart | None
    may_change: bool


def kept_hour(unit: Unit) -> KeptHour:
    """The hour may change until it is kept, and not while a run works."""
    start = unit.day_start()
    return KeptHour(start, start is None and not unit.run_is_working())


def start_hour(unit: Unit, running: int) -> int:
    """The hour a day starts: the one that was kept with the first episode,
    and until there is one that of the settings, running, which is asked for
    before the unit opens."""
    kept = unit.day_start()
    return running if kept is None else kept.hour


def written(unit: Unit, episode: NewEpisode,
            by_settings: Callable[[], DayStart]) -> int:
    """Write an episode, and return its number. Its day, and those of the time
    it tells of, are worked out by the hour that was kept with the first. The
    first keeps that of the settings, with what gave it, which by_settings
    gives. It is asked within this unit, as the settings' hour is changed
    within one that writes, so that none is kept that was just changed.

    Of mentions of one name the first is kept, and the episode is about it
    when it is about any of them."""
    start = unit.day_start()
    if start is None:
        start = by_settings()
        unit.keep_day_start(start)
    first = unit.message(min(episode.messages))
    day = day_of(first.time, start.hour)
    return unit.add_episode(
        _with_each_name_once(episode), day,
        days_told_of(episode.told_from, episode.told_to, day, start.hour))


def _with_each_name_once(episode: NewEpisode) -> NewEpisode:
    held: dict[str, str] = {}
    for name in episode.mentions:
        held.setdefault(alike(name), name)
    return replace(episode, mentions={
        name: any(subject for other, subject in episode.mentions.items()
                  if alike(other) == each)
        for each, name in held.items()})


def place_of(episode: Episode) -> Place:
    """Where an episode stands in the order of the log."""
    return Place(episode.messages[0], episode.number)


def last_first(place: Place | None) -> tuple[int, int]:
    """A key by which the last in the order of the log comes first, and what
    stands nowhere in it last."""
    return (0, 0) if place is None else (-place.message, -place.episode)


def episode_number(id: str) -> int:
    number = number_of(EPISODE, id)
    if number is None:
        raise invalid(f"id is the ID of an episode, such as "
                      f"{shown_id(EPISODE, 31)}, as list_episodes and "
                      f"search_text give it.")
    return number


def no_episode() -> Failure:
    return Failure(UNKNOWN_RECORD, "There is no episode with this ID. Find "
                                   "it with list_episodes or search_text, "
                                   "and take its ID from there.")


def episode_row(episode: Episode) -> dict[str, Any]:
    return {
        "id": shown_id(EPISODE, episode.number),
        "day": episode.day.isoformat(), "time": shown_time(episode.time),
        "from": episode.told_from, "to": episode.told_to,
        "kind": episode.kind, "lasting": episode.lasting,
        "said_by": episode.said_by, "text": episode.text,
        "entities": [{"id": shown_id(ENTITY, number), "name": name}
                     for number, name in episode.names.items()],
        "mentions": list(episode.mentions), "event":
        None if episode.event is None else shown_id(EVENT, episode.event)}
