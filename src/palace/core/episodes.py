"""An episode: how it is written, on the day it was said, and the hour a day
starts, which is kept with the first."""

from dataclasses import replace

from palace.core.times import day_of, days_told_of
from palace.ports.db import DayStart, NewEpisode, Unit
from palace.ports.names import alike


def start_hour(unit: Unit, running: int) -> int:
    """The hour a day starts: the one that was kept with the first episode,
    and until there is one that of the settings, running, which is asked for
    before the unit opens."""
    kept = unit.day_start()
    return running if kept is None else kept.hour


def written(unit: Unit, episode: NewEpisode, running: DayStart) -> int:
    """Write an episode, and return its number. Its day, and those of the time
    it tells of, are worked out by the hour that was kept with the first. The
    first keeps running, which is that of the settings and what gave it.

    Of mentions of one name the first is kept, and the episode is about it
    when it is about any of them."""
    if unit.day_start() is None:
        unit.keep_day_start(running)
    hour = start_hour(unit, running.hour)
    first = unit.message(min(episode.messages))
    day = day_of(first.time, hour)
    return unit.add_episode(
        _with_each_name_once(episode), day,
        days_told_of(episode.told_from, episode.told_to, day, hour))


def _with_each_name_once(episode: NewEpisode) -> NewEpisode:
    held: dict[str, str] = {}
    for name in episode.mentions:
        held.setdefault(alike(name), name)
    return replace(episode, mentions={
        name: any(subject for other, subject in episode.mentions.items()
                  if alike(other) == each)
        for each, name in held.items()})
