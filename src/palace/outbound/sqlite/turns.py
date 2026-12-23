"""Whose turn it is on the database's one connection.

One unit has it at a time. A write goes before the reads that wait, so that
no more than the one read under way holds it up. Writes go in the order they
asked, and so do reads."""

import threading
from collections import deque
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager

from palace.ports.db import OutOfTime


class Turns:
    def __init__(self) -> None:
        self._guard = threading.Lock()
        self._taken = False
        # Those that wait, each by what tells it that its turn has come.
        self._writes: deque[threading.Event] = deque()
        self._reads: deque[threading.Event] = deque()

    def writing(self) -> AbstractContextManager[None]:
        """A turn to write, waited for as long as it takes."""
        return self._turn(self._writes, None)

    def reading(self, seconds: float) -> AbstractContextManager[None]:
        """A turn to read, waited for at most so many seconds. Raises
        OutOfTime after them."""
        return self._turn(self._reads, seconds)

    @contextmanager
    def _turn(self, waiting: deque[threading.Event],
              seconds: float | None) -> Iterator[None]:
        come = threading.Event()
        with self._guard:
            if self._taken:
                waiting.append(come)
            else:
                self._taken = True
                come.set()
        if not come.wait(seconds):
            with self._guard:
                # It may have come since the wait ended, and is then taken.
                if not come.is_set():
                    waiting.remove(come)
                    raise OutOfTime(waited=True)
        try:
            yield
        finally:
            with self._guard:
                # It is handed on, and is never free while anyone waits.
                following = self._writes or self._reads
                if following:
                    following.popleft().set()
                else:
                    self._taken = False
