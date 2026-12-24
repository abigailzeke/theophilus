"""The time a test holds, so that it gives the same result on whatever day
and at whatever hour it runs: Friday 11 December 2026 at 09:00, far from
the hour a day starts, and the Wednesday noon before it, a day that has
ended by then, whatever the hour a day starts, in a week that has not.
Each is in the process's own time zone, as the Scheduler reckons the
hour."""

import time
from datetime import datetime, timedelta

NOON = datetime(2026, 12, 9, 12, 0).astimezone()
FRIDAY = datetime(2026, 12, 11, 9, 0).astimezone()


def running_from(start):
    """A clock that runs from start at the rate of the real one."""
    began = time.monotonic()
    return lambda: start + timedelta(seconds=time.monotonic() - began)


def palace_of(theophilus):
    """The memory of a Theophilus as Mind Palace has it, through the seams
    for tests of what stands in front of it."""
    return theophilus.memory.inner._inner._memory()


def holding_memory(theophilus, clock):
    """Holds the memory of a Theophilus that has not started on clock, and
    gives the Theophilus."""
    palace_of(theophilus)._clock = clock
    return theophilus
