"""The database as a run uses it. A run lasts for hours beside every other
caller, so that it waits for its turn, and for another process that holds the
memory for a moment, where a tool would say that it cannot be done."""

import threading
from collections.abc import Callable
from typing import TypeVar

from palace.core import limits
from palace.core.storage import waiting
from palace.ports.db import (
    IN_USE,
    Database,
    OutOfTime,
    StorageUnavailable,
    Unit,
)

_Given = TypeVar("_Given")

# Waits for an event for at most so many seconds, and returns whether it was
# set.
Wait = Callable[[threading.Event, float], bool]


class Stopped(Exception):
    """The service is stopping, and what was under way was cut off."""


class Access:
    """database, until stopping is set. wait is how anything is waited
    for."""

    def __init__(self, database: Database, stopping: threading.Event,
                 wait: Wait) -> None:
        self._database = database
        self._stopping = stopping
        self._wait = wait

    def write(self, work: Callable[[Unit], _Given]) -> _Given:
        """What work gives, in one transaction that may write. It is tried
        once at the least, whatever is stopping. Raises StorageUnavailable
        where the database fails, and Stopped."""
        while True:
            try:
                with self._database.writing() as unit:
                    return work(unit)
            except StorageUnavailable as error:
                if error.reason != IN_USE:
                    raise
            self.pause(limits.RUN_AGAIN)

    def read(self, work: Callable[[Unit], _Given]) -> _Given:
        """The same, in one that only reads. A turn that did not come in time
        is asked for again. Raises OutOfTime where it came, and the reading
        itself took all the time there is."""
        while True:
            self.go_on()
            try:
                with self._database.reading(limits.RUN_READING,
                                            waiting) as unit:
                    return work(unit)
            except OutOfTime as error:
                if not error.waited:
                    raise
            except StorageUnavailable as error:
                if error.reason != IN_USE:
                    raise
            self.pause(limits.RUN_AGAIN)

    def pause(self, seconds: float) -> None:
        """Let so many seconds pass. Raises Stopped at once when the service
        is to stop."""
        if self._wait(self._stopping, seconds):
            raise Stopped

    def go_on(self) -> None:
        """Raises Stopped once the service is to stop."""
        if self._stopping.is_set():
            raise Stopped
