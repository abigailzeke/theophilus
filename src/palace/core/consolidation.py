"""The consolidation: the workflow that turns the messages of the log into
records, a run at a time.

A host asks for a run by request_consolidation, which writes it down and
returns before its work, and follows it by consolidation_status. The work is
done on one thread of the service's own, by the functions in their order, and
one run works at a time, with one call of a model at a time. A run is what the
database says of it: one that a stop or the end of the service cut off is
still working there, and goes on by itself at the next start.

A run reads first. It has all that is unread read, and only then all that is
undecided decided about, and the profiles brought up to date last, with all
that lasts of what was decided and with what has changed under them; and what a
failed run before it had left has no turn of its own before what is new. In
each function what nobody has asked about comes before what was refused once
and is asked about again, but for the moments, which all come last in the
deciding, and the profiles that take nothing in, which come last of all. What
the provider did not take, or the model declined, is given beside nothing else
that is to be read or decided about until there is an answer about it. What
is not taken for something else that stands beside it is asked about without
that. So one thing that is taken nowhere, or that only the model before took,
keeps the memory from nothing that was said beside it or since: neither a
message, nor a part of one, nor the line of a person, nor an episode, nor an
event. The limits of that are said by each function. A run fails, and says why,
where the provider takes nothing or gives no answer, and where a model can do
nothing with too much of what is new. But where all that came to nothing so
waits already, nothing is lost, and the run completes, though it may then say
that it did none of what it asked about. One step alone comes before that
order, whichever function it is of: the one that is counted.

What is unread or undecided, or is still to be taken in by a profile, waits in
the memory, whichever run left it, and so does a profile that is out of date. A
request makes a run wherever a function has any of it to do, as after a change
of the model, though nothing is new.

No run stays as working for ever. Whatever ends its work, but a stop, ends the
run and says why. Where that itself cannot be written, as on a full disk, it
is held here and told for as long as the service runs.

A step that ends the service, or that a fault of the service's own ends, is
counted, and is begun by a start no more once it has FAULTS of them. Only a
run that is asked for then begins it again. Two things clear the count: the
step is done, or another release of the service starts."""

import secrets
import threading
from collections.abc import Callable, Sequence
from contextlib import suppress
from dataclasses import dataclass, replace
from datetime import UTC, datetime, tzinfo
from queue import SimpleQueue
from typing import Any

from palace.core import limits
from palace.core.access import Access, Stopped, Wait
from palace.core.choices import Choices, Chosen
from palace.core.decide import Decide
from palace.core.decided import undecided
from palace.core.extract import Extract
from palace.core.failures import (
    NOTHING_TO_CONSOLIDATE,
    UNKNOWN_MESSAGE,
    UNKNOWN_TASK,
    Failure,
    invalid,
)
from palace.core.ids import MESSAGE, number_of, shown_id
from palace.core.owed import refused_and_not_there
from palace.core.running import (
    SERVICE_FAULT,
    SETTINGS_UNREADABLE,
    STORAGE_FAILED,
    Function,
    RunFailed,
    Running,
    shown_usage,
)
from palace.core.segments import set_aside, unread
from palace.core.storage import read, stored, waiting
from palace.core.times import given_time, shown_time
from palace.core.update import Update
from palace.core.versions import Clock
from palace.ports.db import (
    OPENING,
    Database,
    Gone,
    NewRun,
    Run,
    RunFailure,
    StorageUnavailable,
    Unit,
)
from palace.ports.log import Log
from palace.ports.provider import Provider

WORKING = "working"
COMPLETED = "completed"
FAILED = "failed"

# How long a host waits before it asks for the state of a run again.
POLL_INTERVAL_MS = 5_000

_LATE = ("The state of the run could not be read in time, because the memory "
         "was at work on something else. Ask for it again.")

_ENDED_AGAIN = ("The memory's service ended, or met a fault of its own, each "
                "time that it came to one step of this run.")
_FAULT = "The memory's service met a fault of its own during this run."

# What a run's failure says beside, once nothing but a hand begins it again.
_BY_HAND = " The run is not tried again by itself."


def in_utc() -> datetime:
    """The time by this machine's clock."""
    return datetime.now(UTC)


def functions(segment_tokens: int, profile_tokens: limits.ProfileTokens,
              clock: Clock = in_utc) -> tuple[Function, ...]:
    """The functions of a run, in their order. segment_tokens is the size of a
    segment, profile_tokens the most of each profile, and clock gives the time
    that what they write is made at."""
    return (Extract(segment_tokens, clock), Decide(clock),
            Update(profile_tokens, clock))


@dataclass(frozen=True)
class _End:
    """How a run ended: when, why, or None for one that has completed, and
    the count of the step that it ended at."""

    run: Run
    ended: datetime
    failure: RunFailure | None
    count: int


class Consolidation:
    """The runs of the memory in database, with what choices has chosen.
    functions are what a run does, in their order. log is told of each run and
    of each call. release is the service's. tell is told of a fault of the
    code. clock gives the time, an aware one, and wait is how a run waits.

    start is called once the memory has opened. A stop is two calls: stop,
    after which nothing more is begun and whatever ends is taken for cut off,
    and join, which returns once the thread has ended. Between the two the
    providers are stopped, which ends the call that is under way."""

    def __init__(self, database: Database, choices: Choices,
                 functions: Sequence[Function], log: Log, release: str,
                 tell: Callable[[Exception], None], clock: Clock = in_utc,
                 wait: Wait = threading.Event.wait) -> None:
        self._database = database
        self._choices = choices
        self._log = log
        self._release = release
        self._tell = tell
        self._clock = clock
        self._functions = tuple(functions)
        self._stopping = threading.Event()
        # Set once a start has seen to the run that it found.
        self._begun = threading.Event()
        # What the thread is to work at: a run with the provider that it
        # calls, or None at a stop.
        self._runs: SimpleQueue[tuple[Run, Provider] | None] = SimpleQueue()
        # The end of a run that could not be written.
        self._held: _End | None = None
        self._access = Access(database, self._stopping, wait)
        self._thread = threading.Thread(target=self._works,
                                        name="palace-consolidation",
                                        daemon=True)

    # What a host calls.

    def request_consolidation(self, through: str, time: str,
                              requested_by: str, after: str | None = None
                              ) -> dict[str, Any]:
        """Start a run over the messages up to through, or return the one
        that is working, whatever else is asked for."""
        ended = chosen = None
        with stored():
            self._when_begun()
            with self._database.writing() as unit:
                run, held = unit.last_run(), self._held
                if run and held and run.number == held.run.number:
                    ended = _written(unit, held)
                    run, _ = ended
                if run is None or run.state != WORKING:
                    new, chosen = self._new(unit, run, through, time,
                                            requested_by, after)
                    unit.add_run(new)
                    run = unit.last_run()
        if ended:
            self._held = None
            self._tell_end(*ended)
        if chosen:
            self._log.add("consolidation_started", **_facts(run))
            self._runs.put((run, chosen.provider))
        return {"task_id": run.task, "created": chosen is not None,
                "through": shown_id(MESSAGE, run.through)}

    def _when_begun(self) -> None:
        """Wait until the start has seen to the run that it found, which it
        does as soon as the memory has opened. Raises StorageUnavailable."""
        if self._begun.is_set():
            return
        # Where the memory cannot be used at all, this says why.
        with self._database.writing():
            pass
        if not self._begun.wait(limits.READING):
            raise StorageUnavailable(OPENING, "it is still being opened")

    def _new(self, unit: Unit, last: Run | None, through: str, time: str,
             requested_by: str, after: str | None
             ) -> tuple[NewRun, Chosen]:
        """The run that is asked for, after the last one, which has ended, and
        what it calls. One that failed is finished by it. Raises Failure where
        there is nothing to do, and for a fault of the settings file only
        where there would be a run."""
        requested = given_time(time, "time")
        reaches = _number(unit, through, "through")
        consolidated = unit.consolidated()
        failed = last if last and last.state == FAILED else None
        begins = None
        if after is not None:
            if consolidated is not None:
                raise invalid("after is for the first consolidation alone, "
                              "and one has completed. Leave it out.")
            begins = _number(unit, after, "after")
            if begins >= reaches:
                raise invalid("after is a message before through.")
        elif failed and consolidated is None:
            begins = failed.after
        begins_after = consolidated or begins or 0
        if failed:
            reaches = max(reaches, failed.through)
        # One that another release counted is cleared by this one's first
        # start, even where that could not write it.
        count = failed.count if failed and failed.release == self._release \
            else 0
        by = self._choices.running()
        if reaches <= begins_after and not failed and not any(
                each.is_due(unit, by.name, by.model)
                for each in self._functions):
            raise Failure(NOTHING_TO_CONSOLIDATE,
                          "There is no new message up to through, no run that "
                          "failed, nothing left to try again, and no profile "
                          "that is out of date.")
        chosen = self._choices.chosen()
        return NewRun(
            task=secrets.token_hex(16), requested_by=requested_by,
            requested=requested, through=max(reaches, begins_after),
            after=begins, started=self._now(requested.tzinfo),
            provider=chosen.name, model=chosen.model,
            at=failed.at if count else None, count=count,
            release=self._release,
            day_start=unit.day_start() or self._choices.day_start()), chosen

    def consolidation_status(self, task_id: str, *,
                             gone: Gone = waiting) -> dict[str, Any]:
        """The state of a run, of the one that works and of any that ended,
        with how many messages the memory has not read by now, and how many
        episodes it has not decided about."""
        with read(_LATE, then=""), self._database.reading(limits.READING,
                                                          gone) as unit:
            run = unit.run(task_id)
            aside = run and set_aside(unit, run)
            left = run and (unread(unit), undecided(unit))
        if run is None:
            raise Failure(UNKNOWN_TASK, "There is no run with this task ID.")
        held = self._held
        if held and held.run.number == run.number and run.state == WORKING:
            run = replace(run, state=FAILED, ended=held.ended,
                          failure=held.failure, count=held.count)
        at = run.requested.tzinfo
        return {
            "task_id": run.task, "state": run.state,
            "requested_by": run.requested_by,
            "through": shown_id(MESSAGE, run.through),
            "messages": run.messages, "unread": left[0],
            "undecided": left[1],
            "step": run.at and run.at.function,
            "done": run.done, "total": max(run.done, run.total),
            "started": shown_time(run.started),
            "ended": run.ended and shown_time(run.ended),
            "model": run.last_model,
            "usage": shown_usage(run.usage and replace(
                run.usage, resets_at=run.usage.resets_at.astimezone(at))),
            "failure": run.failure and _shown(run, at),
            "left_stale": run.left_stale, "set_aside": aside,
            "poll_interval_ms": POLL_INTERVAL_MS}

    # The service's start and its stop.

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stopping.set()
        self._runs.put(None)

    def join(self) -> None:
        if self._thread.ident is not None:
            self._thread.join()

    # The thread's work.

    def _works(self) -> None:
        self._guarded(None, self._take_up)
        self._begun.set()
        while (asked := self._runs.get()) and not self._stopping.is_set():
            self._work(*asked)

    def _take_up(self) -> None:
        """See to the run that a start finds. A count that another release
        left is cleared. A run that was cut off goes on, with what is chosen
        now, unless its step has ended the service too often."""
        while True:
            try:
                run = self._access.read(lambda unit: unit.last_run())
                break
            except StorageUnavailable:
                # Nobody else will work at a run that was cut off.
                self._access.pause(limits.RUN_AGAIN)
        if run:
            # What goes wrong here is no failure of one that has ended.
            self._guarded(run if run.state == WORKING else None,
                          lambda: self._goes_on(run))

    def _goes_on(self, run: Run) -> None:
        if run.count and run.release != self._release:
            self._access.write(lambda unit: unit.clear_count(
                run.number, self._release))
            run = replace(run, count=0)
        if run.state != WORKING:
            return
        if run.count >= limits.FAULTS:
            raise RunFailed(RunFailure(SERVICE_FAULT, _ENDED_AGAIN))
        try:
            chosen = self._choices.chosen()
        except Failure as failure:
            raise RunFailed(RunFailure(SETTINGS_UNREADABLE,
                                       failure.message)) from failure

        def choose(unit: Unit) -> Run:
            unit.choose(run.number, chosen.name, chosen.model)
            return unit.last_run()

        self._runs.put((self._access.write(choose), chosen.provider))

    def _work(self, run: Run, provider: Provider) -> None:
        running = Running(run, provider, self._access, self._log,
                          self._release)

        def work() -> None:
            running.prepare()
            self._take_up_counted(running)
            for function in self._functions:
                function.work(running)
            end = _End(run, self._now(run.requested.tzinfo), None, 0)
            self._tell_end(*self._access.write(
                lambda unit: _written(unit, end)))

        self._guarded(run, work, running)

    def _take_up_counted(self, running: Running) -> None:
        """Have the step that has ended the service done before all else,
        whichever function it is of, so that nothing is counted, and nothing
        done, between two tries at it. Any other step waits for its turn, since
        what is new is read first."""
        for function in self._functions if running.before else ():
            if running.at and running.at.function in function.names:
                function.take_up(running)

    def _guarded(self, run: Run | None, work: Callable[[], Any],
                 running: Running | None = None) -> Any:
        """What work gives. Whatever ends it but a stop ends the run, where
        there is one, for a reason of one of the kinds there are. A fault of
        the service's own is counted. What a stop cut off is not, nor any
        other failure."""
        try:
            return work()
        except Stopped:
            if running:
                with suppress(StorageUnavailable, Stopped):
                    running.put_back()
            return None
        except RunFailed as failed:
            failure, fault = failed.failure, None
        except StorageUnavailable as error:
            failure, fault = RunFailure(
                STORAGE_FAILED, f"The memory cannot be used: {error}."), None
        except Exception as error:
            failure, fault = RunFailure(SERVICE_FAULT, _FAULT), error
        if run:
            count = run.count if running is None else \
                running.count if fault else running.before
            self._fail(_End(run, self._now(run.requested.tzinfo), failure,
                            count))
        if fault:
            self._tell_fault(fault)
        return None

    def _fail(self, end: _End) -> None:
        """End a run as failed, or hold that it has where that cannot be
        written."""
        try:
            ended = self._access.write(lambda unit: _written(unit, end))
        except Stopped:
            return
        except Exception as error:
            self._held = end
            if not isinstance(error, StorageUnavailable):
                self._tell_fault(error)
        else:
            self._tell_end(*ended)

    def _tell_end(self, run: Run, aside: int) -> None:
        """Tell the log of a run that has ended, and of how many messages it
        set aside."""
        if aside:
            self._log.add("messages_set_aside", count=aside)
        self._log.add("consolidation_ended", **_facts(run), state=run.state,
                      failure=run.failure and run.failure.kind)

    def _tell_fault(self, error: Exception) -> None:
        # Where nobody can be told, the thread goes on all the same.
        with suppress(Exception):
            self._tell(error)

    def _now(self, at: tzinfo | None) -> datetime:
        """The time by the clock, at the offset of the request."""
        return self._clock().astimezone(at)


def _written(unit: Unit, end: _End) -> tuple[Run, int]:
    """Write the end of a run, and return the run as it then is, and how many
    messages it set aside."""
    unit.end_run(end.run.number, end.ended, end.failure, end.count,
                 refused_and_not_there(unit))
    run = unit.last_run()
    return run, set_aside(unit, run)


def _number(unit: Unit, id: str, name: str) -> int:
    """The number of the message that an argument names."""
    number = number_of(MESSAGE, id)
    if number is None:
        raise invalid(f"{name} is the ID of a message, such as "
                      f"{shown_id(MESSAGE, 345)}, as record_message gives "
                      f"it.")
    if not 0 < number <= unit.newest_message():
        raise Failure(UNKNOWN_MESSAGE, f"{name} names no message that there "
                                       f"is.")
    return number


def _facts(run: Run) -> dict[str, Any]:
    return {"task_id": run.task, "requested_by": run.requested_by,
            "messages": run.messages}


def _shown(run: Run, at: tzinfo | None) -> dict[str, Any]:
    """A run's failure as a host is given it. Whether it may be tried again by
    itself is read from the count as it stands."""
    failure = run.failure
    spent = run.count >= limits.FAULTS
    return {"kind": failure.kind,
            "message": failure.message + (_BY_HAND if spent else ""),
            "until": failure.until and shown_time(
                failure.until.astimezone(at)),
            "retryable": not spent}
