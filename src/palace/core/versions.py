"""The versions of the records that the agent writes, the moments and the
instructions: how a version comes to be made, and an earlier one made
current again.

restore is the one function here that writes, and it is no tool's: the
command restore calls it, beside the service."""

from collections.abc import Callable
from datetime import datetime

from palace.core.failures import BUSY, UNKNOWN_RECORD, Failure, invalid
from palace.core.ids import INSTRUCTIONS, MOMENT, number_of
from palace.ports.db import Database, Instructions, Making, Moment, Unit

Clock = Callable[[], datetime]


def made_now(unit: Unit, clock: Clock, by: str,
             source: int | None) -> Making:
    """How a version is made that is written now: by the clock, an aware
    time, at the UTC offset of the newest message, since the memory has no
    time zone of its own. In an empty log it is the clock's own."""
    now, newest = clock(), unit.message(unit.newest_message())
    return Making(now.astimezone(newest.time.tzinfo) if newest else now, by,
                  source)


def may_be_restored(record: str) -> bool:
    """Whether record names one that restore makes current again: a moment
    by its ID, or the instructions."""
    return record == INSTRUCTIONS or number_of(MOMENT, record) is not None


def found(unit: Unit, record: str, version: int
          ) -> tuple[Moment | Instructions, Moment | Instructions]:
    """The record's current version, and the one of this number. Raises
    Failure for a record there is not and for a version it does not have, and
    StorageUnavailable for a moment while none can be written. The
    instructions are not searched, and can be written then."""
    moment = number_of(MOMENT, record)
    current = _version(unit, moment)
    if current is None:
        raise Failure(UNKNOWN_RECORD, "There are no instructions yet."
                      if moment is None else f"There is no {record}.")
    if not 0 < version <= current.version:
        raise invalid(f"{record} has no version {version}: the last is "
                      f"{current.version}.")
    if moment is not None:
        unit.ready_for_moments()
    return current, _version(unit, moment, version)


def restore(database: Database, clock: Clock, record: str,
            version: int) -> tuple[int, bool]:
    """Write a version of the record that is equal to an earlier one, and
    made from it, in one transaction. Nothing is written when the current
    version is equal to it already. Returns the number of the version that
    is then current, and whether it was written.

    A moment is as it was in that version, kept when it was kept then. Raises
    what found does, and StorageUnavailable, and a Failure while a run is
    working, one that a stop cut off among them, since what a run has read of
    the memory stays as it was until it ends."""
    with database.writing() as unit:
        if unit.run_is_working():
            raise Failure(BUSY, "A consolidation is under way, or was cut "
                                "off and goes on when the service starts "
                                "again. Nothing was restored. Do it once the "
                                "consolidation has ended.")
        current, earlier = found(unit, record, version)
        if _content(current) == _content(earlier):
            return current.version, False
        making = made_now(unit, clock, "restore", version)
        if isinstance(earlier, Moment):
            unit.add_moment(earlier.number, current.version + 1, earlier,
                            making)
        else:
            unit.add_instructions(current.version + 1, earlier.text, (),
                                  making)
    return current.version + 1, True


def _version(unit: Unit, moment: int | None, version: int | None = None
             ) -> Moment | Instructions | None:
    """A version of a moment, or for None of the instructions; the current
    one when none is named."""
    return unit.instructions(version) if moment is None else \
        unit.moment(moment, version)


def _content(held: Moment | Instructions) -> tuple:
    """What makes two versions of a record equal."""
    return (held.what, held.note, held.kept, held.last_message) \
        if isinstance(held, Moment) else (held.text,)
