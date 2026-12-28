"""The Scheduler: the timer, an inbound adapter, that calls the Wrap-up
function, requests the memory's rollups, and calls the Forgetting.

  at start     The files no message named in time are forgotten. A
               session left open across the start of a day (the message
               recorded last is from before the latest start) is wrapped
               up; one with a message since is left open. Then the rollups
               are requested.
  at the hour  The files no message named in time are forgotten. The same
               wrap-up for the open session, by that start of a day, so a
               late hour, after a machine slept through it, leaves a
               session begun since alone. Then the rollups are requested
               if nothing was wrapped up. If a session was, the Worker
               requests them after its consolidation: a request now would
               plan periods the consolidation then changes.
  the rollups  Day, week, month and year, in that order, by request_rollup,
               each regardless of the others. A failed request is
               recorded, and never stops the others, the waking or the
               start.
  forgetting   forget, returning how many it forgot. A failure is
               recorded, and never stops the wrap-up, the rollups or the
               start.

The hour a day starts is the memory's own setting, in the process's time
zone, read by day_start_hour at start, and once for each start of a day that
the timer waits for. It is 04:00 by default, so a day runs from 04:00 to
04:00 the next morning, as the memory counts it.

A wrap-up never closes a session under a turn in flight. It holds turn,
the lock a message's turn holds from before its session is chosen until
its reply is recorded, so the session is read and closed under the lock.
Whoever queues work wakes the Worker: wake is called after a wrap-up, and
after the rollups when a request queued anything. While the Scheduler
holds the turn for a wrap-up, wrapping_up is true, so the API server can
tell a message refused for it from one refused while another is answered.

The clock and the way to wait are injected, so a test needs no real hour.
The timer waits at most longest_wait seconds at a time and then reads the
clock again, and reckons the next start of a day from it, so a clock set
back or forward or a machine that slept is caught up within that much. A
failed wrap-up at the hour is recorded by its class and tried again after
the next wait, not a day later.

Log entries, through the Log port it is given: at_start (whether a
session was wrapped up); at_day_start (the start due, and whether a
session was wrapped up); waited_for_turn (how long a wrap-up waited);
rollups_requested (how many tasks were queued); rollup_failed (the period
and the error's class); forgot (how many files were forgotten, when any
were); forgetting_failed (the error's class); failed (the timer
failed, by the error's class);
and stopped (stopped while waiting for the turn). The log never ends the
timer: an entry that cannot be recorded is dropped."""

import threading
from collections.abc import Callable
from datetime import datetime, time, timedelta
from time import monotonic
from typing import Any

from theophilus.ports.log import Entry, Log
from theophilus.turn import Turn

# The kinds of rollup, in the order they are requested.
ROLLUPS = ("day", "week", "month", "year")

# The longest the timer waits before reading the clock again, in seconds.
LONGEST_WAIT = 60.0

# How long the turn is waited for before checking whether whoever waits is
# stopping, in seconds.
TURN_POLL = 0.5


class Stopping(Exception):
    """Whoever waited for the turn was stopped while it did."""


def take_turn(turn: Turn, stopping: threading.Event) -> None:
    """Take the turn, waiting for as long as it is held, which a message's
    run may do for an hour. Raises Stopping, with the turn not taken, where
    stopping is set while it is held."""
    while not turn.acquire(timeout=TURN_POLL):
        if stopping.is_set():
            raise Stopping("stopped while the turn was waited for")


class Scheduler:
    """The timer. It calls wrap_up with the session to close, and
    request_rollup with a kind of period.

    open_session, given older_than, a time, returns the open session where
    the message recorded last is from before it, or None; and day_start_hour
    the hour a day starts. turn is the lock a message's turn holds, and wake
    wakes the Worker. clock returns the time, an aware datetime. wait waits
    a number of seconds and returns True if the Scheduler was stopped
    meanwhile; by default it waits on the Scheduler's own stop. log is the
    Log port for its entries; with None, they are not recorded. forget
    forgets the files no message named in time; it returns how many, and
    does nothing unless given."""

    def __init__(self, wrap_up: Callable[[str], None],
                 request_rollup: Callable[[str], int], *,
                 open_session: Callable[..., str | None],
                 day_start_hour: Callable[[], int],
                 turn: Turn,
                 wake: Callable[[], None] = lambda: None,
                 clock: Callable[[], datetime] =
                 lambda: datetime.now().astimezone(),
                 wait: Callable[[float], bool] | None = None,
                 longest_wait: float = LONGEST_WAIT,
                 log: Log | None = None,
                 forget: Callable[[], int] = lambda: 0) -> None:
        self.wrap_up = wrap_up
        self.request_rollup = request_rollup
        self.forget = forget
        self.open_session = open_session
        self.day_start_hour = day_start_hour
        self.turn = turn
        self.wake = wake
        self.clock = clock
        self.longest_wait = longest_wait
        self._stopping = threading.Event()
        self._wrapping = threading.Event()
        self._wait = wait if wait is not None else self._stopping.wait
        self.log = log
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        """Do what is due at start, then time the start of each day on a
        thread of its own. What the start's work raises is raised, and the
        timer is not started."""
        self.at_start()
        self._thread = threading.Thread(target=self.run, name="scheduler",
                                        daemon=True)
        self._thread.start()

    @property
    def wrapping_up(self) -> bool:
        """Whether the Scheduler holds the turn for a wrap-up."""
        return self._wrapping.is_set()

    def stop(self, timeout: float | None = None) -> bool:
        """Stop the timer, including a wrap-up waiting for the turn, and wait
        at most timeout seconds for it to end. Returns whether it has."""
        self._stopping.set()
        if self._thread is None:
            return True
        self._thread.join(timeout)
        return not self._thread.is_alive()

    def at_start(self) -> None:
        """Forget the files no message named in time, wrap up the open
        session if it was left open across the latest start of a day, and
        request the rollups."""
        self._forgetting()
        wrapped = self._wrap_up_open(before=latest_start(
            self.clock(), self.day_start_hour()))
        self._record("at_start", "info", {"wrapped": wrapped})
        self.request_rollups()

    def at_day_start(self, start: datetime | None = None) -> None:
        """Handle the start of a day: start, or the latest by the clock when
        None. Forgets the files no message named in time, wraps up the open
        session if the message recorded last is from before start, and
        requests the rollups if nothing was wrapped up."""
        if start is None:
            start = latest_start(self.clock(), self.day_start_hour())
        self._forgetting()
        wrapped = self._wrap_up_open(before=start)
        self._record("at_day_start", "info", {
            "due": start.isoformat(timespec="milliseconds"),
            "wrapped": wrapped})
        if not wrapped:
            self.request_rollups()

    def request_rollups(self) -> int:
        """Request the rollups that are due, and return how many tasks were
        queued.

        Day, week, month and year, in that order, each regardless of the
        others. Wakes the Worker when any task was queued. A failed request
        is recorded, and nothing is raised."""
        queued = 0
        for kind in ROLLUPS:
            try:
                queued += self.request_rollup(kind)
            except Exception as error:
                self._record("rollup_failed", "warning",
                             {"period": kind, "error": type(error).__name__})
        self._record("rollups_requested", "info", {"queued": queued})
        if queued:
            self.wake()
        return queued

    def run(self) -> None:
        """Time the start of each day, and do what is due at it, until the
        Scheduler is stopped."""
        due = None
        while not self._stopping.is_set():
            try:
                now = self.clock()
                if due is None:
                    hour = self.day_start_hour()
                if due is None or now < due:
                    # Each time, since a clock set back brings it nearer.
                    due = next_start(now, hour)
                if now >= due:
                    # Kept until done, so a failed wrap-up is tried again
                    # after the next wait.
                    self.at_day_start(due)
                    due = None
                    continue
                left = (due - now).total_seconds()
            except Stopping:
                return
            except Exception as error:
                self._record("failed", "error",
                             {"error": type(error).__name__})
                left = self.longest_wait
            if self._wait(min(left, self.longest_wait)):
                return

    def _forgetting(self) -> None:
        """Call forget, and record how many it forgot, when any, or its
        failure, which is never raised."""
        try:
            count = self.forget()
        except Exception as error:
            self._record("forgetting_failed", "warning",
                         {"error": type(error).__name__})
            return
        if count:
            self._record("forgot", "info", {"count": count})

    def _wrap_up_open(self, before: datetime) -> bool:
        """Wrap up the open session, holding the turn, if the message
        recorded last is from before before, and wake the Worker.

        Returns True, or False when there was nothing to wrap up."""
        if not self.turn.acquire(blocking=False):
            began = monotonic()
            try:
                take_turn(self.turn, self._stopping)
            except Stopping:
                self._record("stopped", "info", {})
                raise
            self._record("waited_for_turn", "debug", {
                "waited_ms": round((monotonic() - began) * 1000)})
        self._wrapping.set()
        try:
            session = self.open_session(older_than=before)
            if session is None:
                return False
            self.wrap_up(session)
        finally:
            self._wrapping.clear()
            self.turn.release()
        self.wake()
        return True

    def _record(self, name: str, level: str, fields: dict[str, Any]) -> None:
        """Record one of the Scheduler's entries. One that cannot be made or
        recorded is dropped, so the log never ends the timer."""
        if self.log is None:
            return
        try:
            self.log.record(Entry(
                time=self.clock(), component="scheduler", name=name,
                level=level, fields=fields))  # type: ignore[arg-type]
        except Exception:
            pass


def latest_start(now: datetime, hour: int) -> datetime:
    """Return the latest start of a day at or before now, at hour o'clock
    in the process's time zone."""
    local = now.astimezone()
    start = _at(local.date(), hour)
    return start if start <= now else _at(local.date() - timedelta(days=1),
                                          hour)


def next_start(now: datetime, hour: int) -> datetime:
    """Return the first start of a day after now, at hour o'clock in the
    process's time zone."""
    local = now.astimezone()
    start = _at(local.date(), hour)
    return start if start > now else _at(local.date() + timedelta(days=1),
                                         hour)


def _at(day, hour: int) -> datetime:
    """Return hour o'clock on day, in the process's time zone, as an aware
    datetime."""
    return datetime.combine(day, time(hour)).astimezone()

