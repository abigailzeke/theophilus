"""The notice board: the class behind the Notices port. It numbers each
notice and hands it to every open stream of notices, one per open App
(docs/theophilus.md, 5.1).

  numbers    Each notice's is one more than the last. A process's first
             board starts at its creation time in milliseconds since
             1970, so a later process's numbers are higher.
  a stream   A listener: the notices announced since it was opened, in
             number order, each once.
  STREAMS    The most listeners open at once. Opening one more closes the
             oldest, as "replaced".
  HELD       The most notices a listener may hold that its stream has not
             taken. One further behind is closed, as "behind", and what it
             held is dropped, since its App reads everything again once
             it opens another.
  closing    Closes every listener, as "stopping", and every later one at
             once.

Notices reach a listener under the board's own locks, held only to
number a notice and to append it. No lock is held while anything is
written, and announce never waits on a stream. So a slow stream, or one
nobody reads, never slows or holds up a message's turn, a wrap-up or the
stop. A notice says that something of a kind changed, never what.

Design: docs/theophilus.md 5.1 and 7.4."""

import threading
import time
from collections import deque
from collections.abc import Callable

from theophilus.ports.notices import KINDS

# The most listeners open at once, and the most notices one may hold.
STREAMS = 16
HELD = 256

# Why a listener ended.
REPLACED = "replaced"
BEHIND = "behind"
STOPPING = "stopping"
CLOSED = "closed"


class Listener:
    """One open stream's notices. since is the number of the last notice
    announced before it opened, so every notice it returns is numbered
    above it."""

    def __init__(self, since: int, held: int) -> None:
        self.since = since
        self._held = held
        self._ready = threading.Condition()
        self._queue: deque[tuple[int, str]] = deque()
        self._ended: str | None = None

    @property
    def ended(self) -> str | None:
        """Return why it ended, or None while it is open."""
        with self._ready:
            return self._ended

    def next(self, timeout: float) -> tuple[int, str] | str | None:
        """Return the next notice as (number, kind), once there is one; why
        it ended, once it has ended and every held notice has been taken;
        or None after timeout seconds with neither."""
        with self._ready:
            self._ready.wait_for(lambda: self._queue or self._ended,
                                 timeout)
            if self._queue:
                return self._queue.popleft()
            return self._ended

    def close(self, why: str = CLOSED) -> None:
        """End it, unless it has ended already. What it holds is still
        returned, except after "behind"."""
        with self._ready:
            if self._ended is None:
                self._ended = why
                if why == BEHIND:
                    self._queue.clear()
                self._ready.notify_all()

    def _put(self, number: int, kind: str) -> None:
        with self._ready:
            if self._ended is not None:
                return
            self._queue.append((number, kind))
            if len(self._queue) > self._held:
                self._ended = BEHIND
                self._queue.clear()
            self._ready.notify_all()


class NoticeBoard:
    """Numbers each notice announced and hands it to every open listener.

    first is the number before the first notice, by default the time in
    milliseconds. streams and held are the limits above."""

    def __init__(self, *, first: int | None = None, streams: int = STREAMS,
                 held: int = HELD,
                 clock: Callable[[], float] = time.time) -> None:
        self._lock = threading.Lock()
        self._number = int(clock() * 1000) if first is None else first
        self._streams = streams
        self._held = held
        self._listeners: list[Listener] = []
        self._closed = False

    def announce(self, kind: str) -> int:
        """Number a notice of kind, hand it to every open listener, and
        return its number. Never raises, and never waits on a stream."""
        try:
            if kind not in KINDS:
                raise ValueError(kind)
            with self._lock:
                self._number += 1
                number = self._number
                ended = []
                for listener in self._listeners:
                    listener._put(number, kind)
                    if listener.ended is not None:
                        ended.append(listener)
                for listener in ended:
                    self._listeners.remove(listener)
            return number
        except Exception:
            return 0

    def number(self) -> int:
        """Return the number of the last notice announced."""
        with self._lock:
            return self._number

    def listen(self) -> Listener:
        """Open a listener for the notices from now on. Past the limit, the
        oldest open one is closed, as "replaced". Once the board is closed,
        the listener has already ended, as "stopping"."""
        with self._lock:
            listener = Listener(self._number, self._held)
            if self._closed:
                listener.close(STOPPING)
                return listener
            self._listeners = [each for each in self._listeners
                               if each.ended is None]
            while len(self._listeners) >= self._streams:
                self._listeners.pop(0).close(REPLACED)
            self._listeners.append(listener)
            return listener

    def leave(self, listener: Listener) -> None:
        """Close a listener and release it."""
        listener.close(CLOSED)
        with self._lock:
            if listener in self._listeners:
                self._listeners.remove(listener)

    def open(self) -> int:
        """Return how many listeners are open."""
        with self._lock:
            return sum(1 for each in self._listeners if each.ended is None)

    def close(self) -> None:
        """Close every listener, as "stopping", and every later one at once.
        Notices are still numbered."""
        with self._lock:
            self._closed = True
            listeners, self._listeners = self._listeners, []
        for listener in listeners:
            listener.close(STOPPING)
