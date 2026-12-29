"""The versions of the records that are changed, the moments, the instructions
and the events: how a version comes to be made, and an earlier one made
current again.

restore is the one function here that writes, and it is no tool's: the
command restore calls it, beside the service."""

from collections.abc import Callable
from datetime import datetime
from typing import Any, NamedTuple

from palace.core.failures import (
    BUSY,
    UNKNOWN_RECORD,
    VERSION_CONFLICT,
    Failure,
    invalid,
)
from palace.core.ids import (
    EPISODE,
    EVENT,
    INSTRUCTIONS,
    MOMENT,
    number_of,
    shown_id,
)
from palace.ports.db import (
    Database,
    Event,
    Instructions,
    Making,
    Moment,
    Unit,
)

Clock = Callable[[], datetime]


def made_now(unit: Unit, clock: Clock, by: str,
             source: int | None) -> Making:
    """How a version is made that is written now: by the clock, an aware
    time, at the UTC offset of the newest message, since the memory has no
    time zone of its own. In an empty log it is the clock's own."""
    now, newest = clock(), unit.message(unit.newest_message())
    return Making(now.astimezone(newest.time.tzinfo) if newest else now, by,
                  source)


class _Kind(NamedTuple):
    """How a kind of record is restored. read gives a version of the record of
    a number, or the current one for None. content is what makes two versions
    equal. write writes one that is equal to an earlier one, as the version of
    this number. free raises a Failure where an earlier one cannot be written
    now. indexed is whether a search finds it, by an index that is written
    with it."""

    read: Callable[[Unit, int, int | None], Any]
    content: Callable[[Any], tuple]
    write: Callable[[Unit, Any, int, Making], None]
    indexed: bool = True
    free: Callable[[Unit, Any], None] = lambda unit, earlier: None


def _write_moment(unit: Unit, earlier: Moment, version: int,
                  making: Making) -> None:
    """With the episodes that it belongs to. Where it has none, the next run
    looks for them, unless one was given that same moment before."""
    unit.add_moment(earlier.number, version, earlier, making)
    unit.link_moment(earlier.number, version, earlier.episodes)


def _joins_no_other(unit: Unit, earlier: Event) -> None:
    """An episode of that version that has left the event since may be in
    another by now, and is in one at most."""
    for number in earlier.episodes:
        event = unit.episode(number).event
        if event not in (None, earlier.number):
            raise Failure(
                VERSION_CONFLICT,
                f"Version {earlier.version} of "
                f"{shown_id(EVENT, earlier.number)} has "
                f"{shown_id(EPISODE, number)}, which is in "
                f"{shown_id(EVENT, event)} now, and an episode is in one "
                f"event at most. Nothing was restored.")


# The instructions are one record, and have no number.
_KINDS = {
    INSTRUCTIONS: _Kind(
        lambda unit, _, version: unit.instructions(version),
        lambda held: (held.text,),
        lambda unit, earlier, version, making: unit.add_instructions(
            version, earlier.text, (), making), indexed=False),
    MOMENT: _Kind(
        lambda unit, number, version: unit.moment(number, version),
        lambda held: (held.what, held.note, held.kept, held.last_message),
        _write_moment),
    EVENT: _Kind(
        lambda unit, number, version: unit.event(number, version),
        lambda held: (held.text, held.told_from, held.told_to,
                      held.episodes),
        lambda unit, earlier, version, making: unit.add_event(
            earlier.number, version, earlier, making),
        free=_joins_no_other)}


def may_be_restored(record: str) -> bool:
    """Whether record names one that restore makes current again: a moment or
    an event by its ID, or the instructions."""
    return _named(record) is not None


def found(unit: Unit, record: str, version: int
          ) -> tuple[Moment | Instructions | Event,
                     Moment | Instructions | Event]:
    """The record's current version, and the one of this number. Raises
    Failure for a record there is not, for a version it does not have and for
    one of an event that has an episode which another event holds now, and
    StorageUnavailable for a record that is searched for while none can be
    written. The instructions are not, and can be written then."""
    kind, number = _named(record)
    current = kind.read(unit, number, None)
    if current is None:
        raise Failure(UNKNOWN_RECORD, "There are no instructions yet."
                      if record == INSTRUCTIONS else f"There is no {record}.")
    if not 0 < version <= current.version:
        raise invalid(f"{record} has no version {version}: the last is "
                      f"{current.version}.")
    earlier = kind.read(unit, number, version)
    kind.free(unit, earlier)
    if kind.indexed:
        unit.ready_to_index()
    return current, earlier


def restore(database: Database, clock: Clock, record: str,
            version: int) -> tuple[int, bool]:
    """Write a version of the record that is equal to an earlier one, and
    made from it, in one transaction. Nothing is written when the current
    version is equal to it already. Returns the number of the version that
    is then current, and whether it was written.

    A moment is as it was in that version, kept when it was kept then, and an
    event has the episodes that it had: one that it gained since is loose
    again. Raises what found does, and StorageUnavailable, and a Failure while
    a run is working, one that a stop cut off among them, since what a run has
    read of the memory stays as it was until it ends."""
    kind, _ = _named(record)
    with database.writing() as unit:
        if unit.run_is_working():
            raise Failure(BUSY, "A consolidation is under way, or was cut "
                                "off and goes on when the service starts "
                                "again. Nothing was restored. Do it once the "
                                "consolidation has ended.")
        current, earlier = found(unit, record, version)
        if kind.content(current) == kind.content(earlier):
            return current.version, False
        kind.write(unit, earlier, current.version + 1,
                   made_now(unit, clock, "restore", version))
    return current.version + 1, True


def _named(record: str) -> tuple[_Kind, int] | None:
    """The kind of a record and its number, or None for one that is of no kind
    that is restored."""
    if record == INSTRUCTIONS:
        return _KINDS[INSTRUCTIONS], 0
    return next(((held, number) for kind, held in _KINDS.items()
                 if (number := number_of(kind, record)) is not None), None)
