"""The turn: the one lock that a message's turn, the agent's first words, every
wrap-up and the look at start hold, so that one at a time writes the
conversation; and what is left for whoever holds it.

A message that is stopped while it waits for the turn wants nothing more of
it but to be recorded, with how it was ended. So nobody waits for that: it is
left here, and done by whoever holds the turn, before they let it go. It is
then in its place in the conversation, after what they recorded and before
anything of whoever has the turn next."""

import threading
from collections import deque
from collections.abc import Callable


class Turn:
    """A lock, acquired and released as one of threading's is, that is let go
    of only once whatever was left for its holder is done."""

    def __init__(self) -> None:
        self._held = threading.Lock()
        # Held as something is left and as the turn is let go of, so that
        # nothing is left for nobody.
        self._leaving = threading.Lock()
        self._left: deque[Callable[[], None]] = deque()

    def acquire(self, blocking: bool = True, timeout: float = -1) -> bool:
        return self._held.acquire(blocking, timeout)

    def leave(self, step: Callable[[], None]) -> None:
        """Have step done in the turn, after whatever was left before it: by
        whoever holds the turn, on their thread, as they are done with it; or
        here and now, where nobody does. A step raises nothing."""
        with self._leaving:
            self._left.append(step)
            if not self._held.acquire(blocking=False):
                return
        self.release()

    def release(self) -> None:
        """Do what is left, and let the turn go."""
        with self._leaving:
            if not self._left:
                self._held.release()
                return
            step = self._left.popleft()
        try:
            step()
        finally:
            self.release()
