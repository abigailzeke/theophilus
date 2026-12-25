"""The limits of a run, and when one is reached.

Limits holds the two numbers of a run: for how long the provider may write
nothing, and how long it may take in all. Watch says which is due, by a
clock and by whether a permission request waits for the user. It has no
thread and no process: whoever reads a run tells it of each line, and asks
it.

The silence asks whether the provider is alive, and not whether its work is
good, so every line it writes begins the silence again, whatever it holds.
While a permission request waits, the run waits for the user and is not
silent. The ceiling is a deadline: nothing extends it, a waiting request
among them, and it covers every process that one message starts.

The causes that it gives are those of a Stop (ports/provider.py): SILENT and
TIMED_OUT. The numbers are the composition root's."""

from collections.abc import Callable
from dataclasses import dataclass

from theophilus.ports.provider import SILENT, TIMED_OUT


@dataclass(frozen=True)
class Limits:
    """The two limits of a run, in seconds, each None for none: silence, for
    how long the provider may write nothing, and ceiling, how long it may
    take in all."""
    silence: float | None = None
    ceiling: float | None = None

    def of(self, cause: str) -> float | None:
        """The seconds of the limit whose reaching is cause, or None for a
        cause that is no limit's."""
        return {SILENT: self.silence, TIMED_OUT: self.ceiling}.get(cause)


class Watch:
    """Says when a limit is reached, from the moment it is made.

    clock is a monotonic clock, in seconds, and waits whether a permission
    request waits for the user."""

    def __init__(self, limits: Limits, clock: Callable[[], float],
                 waits: Callable[[], bool] = lambda: False) -> None:
        self.limits = limits
        self._clock = clock
        self._waits = waits
        self._began = self._heard = clock()

    def heard(self) -> None:
        """Take it that the provider has just written a line."""
        self._heard = self._clock()

    def due(self) -> str | None:
        """The cause that is due, or None. Asked while a request waits, it
        begins the silence again from then."""
        now = self._clock()
        silence, ceiling = self.limits.silence, self.limits.ceiling
        if ceiling is not None and now - self._began >= ceiling:
            return TIMED_OUT
        if self._waits():
            self._heard = now
        if silence is not None and now - self._heard >= silence:
            return SILENT
        return None
