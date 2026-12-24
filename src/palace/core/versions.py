"""The versions of the records that the agent writes, the moments and the
instructions: how a version comes to be made."""

from collections.abc import Callable
from datetime import datetime

from palace.ports.db import Making, Unit

Clock = Callable[[], datetime]


def made_now(unit: Unit, clock: Clock, by: str,
             source: int | None) -> Making:
    """How a version is made that is written now: by the clock, an aware
    time, at the UTC offset of the newest message, since the memory has no
    time zone of its own. In an empty log it is the clock's own."""
    now, newest = clock(), unit.message(unit.newest_message())
    return Making(now.astimezone(newest.time.tzinfo) if newest else now, by,
                  source)
