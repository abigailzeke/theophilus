"""The Worker with a fake Memory task: recovery at start, the queue run
empty, the sleep and the waking, the backing off, a fault survived, the
lines it logs, and the stop (docs/theophilus.md, 5.3; docs/mind-palace.md,
8.4)."""

import threading
import time

import pytest

from fakes import FakeLog
from theophilus.adapters.inbound.worker import (
    FIRST_WAIT,
    LONGEST_WAIT,
    Worker,
)
from theophilus.ports.memory import Task
from theophilus.ports.provider import CallFailed, Unavailable

SECRET = "Ana's sister Wren keeps bees in Harrowgate"


def eventually(condition, seconds=5):
    """Waits until condition() is true, and gives whether it became so."""
    ends = time.monotonic() + seconds
    while time.monotonic() < ends:
        if condition():
            return True
        time.sleep(0.01)
    return condition()


class Script:
    """A fake Memory task: each call gives the next of its outcomes, True,
    False, or an exception raised, or a function called with stopped and
    failed whose result it gives. With none left, it gives False. It keeps
    a log of what was done, shared with recover_tasks and when_empty."""

    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)
        self.log = []
        self.calls = 0
        self.called = threading.Event()

    def __call__(self, *, stopped, failed, dropped):
        self.dropped = dropped
        self.calls += 1
        self.log.append("memory_task")
        self.called.set()
        if not self.outcomes:
            return False
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        if callable(outcome):
            return outcome(stopped, failed)
        return outcome

    def recover_tasks(self):
        self.log.append("recover_tasks")
        return 0

    def when_empty(self):
        self.log.append("when_empty")


class Lines(FakeLog):
    """The log, with each entry recorded but queue_empty read as one line:
    its name, its fields, and its task."""

    @property
    def lines(self):
        return [" ".join([entry.name, *(f"{name}={value}" for name, value
                                        in entry.fields.items())] +
                         ([f"task={entry.task}"] if entry.task else []))
                for entry in self.entries if entry.name != "queue_empty"]


class Waits:
    """A way to wait that waits not at all: it keeps each wait asked for,
    and gives False, the Worker not stopped."""

    def __init__(self):
        self.asked = []

    def __call__(self, seconds):
        self.asked.append(seconds)
        return False


@pytest.fixture
def made():
    """Makes a Worker, and stops each one made."""
    workers = []

    def make(script, **given):
        worker = Worker(script, script.recover_tasks,
                        when_empty=script.when_empty, **given)
        workers.append(worker)
        return worker

    yield make
    for worker in workers:
        worker.stop(5)


def test_it_recovers_the_tasks_left_running_before_it_takes_one(made):
    script = Script(True, False)
    worker = made(script)
    worker.start()
    assert eventually(lambda: script.calls == 2)
    assert script.log[:2] == ["recover_tasks", "memory_task"]
    assert script.log.count("recover_tasks") == 1


def test_a_recovery_that_fails_stops_the_start_and_no_task_is_taken():
    script = Script(True)

    def failing():
        raise OSError("the memory is unavailable")

    worker = Worker(script, failing)
    with pytest.raises(OSError):
        worker.start()
    time.sleep(0.1)
    assert script.calls == 0


def test_it_runs_the_queue_empty_and_then_calls_when_empty_once(made):
    script = Script(True, True, True, False)
    worker = made(script)
    worker.start()
    assert eventually(lambda: "when_empty" in script.log)
    time.sleep(0.1)
    assert script.log == ["recover_tasks"] + ["memory_task"] * 4 + \
        ["when_empty"]


def test_with_no_task_run_when_empty_is_not_called(made):
    script = Script(False)
    worker = made(script)
    worker.start()
    assert eventually(lambda: script.calls == 1)
    time.sleep(0.1)
    assert "when_empty" not in script.log


def test_it_sleeps_until_it_is_woken(made):
    script = Script(False, True, False)
    worker = made(script)
    worker.start()
    assert eventually(lambda: script.calls == 1)
    time.sleep(0.2)
    assert script.calls == 1
    worker.wake()
    assert eventually(lambda: "when_empty" in script.log)
    assert script.calls == 3


def test_a_wake_while_it_runs_the_queue_is_kept(made):
    script = Script()
    worker = made(script)

    def waking(stopped, failed):
        worker.wake()
        return False

    script.outcomes = [waking]
    worker.start()
    # Woken while it found nothing, it asks again rather than sleep.
    assert eventually(lambda: script.calls == 2)


def test_work_queued_when_empty_is_taken(made):
    script = Script(True, False)
    worker = made(script)

    def queuing():
        script.log.append("when_empty")
        if script.log.count("when_empty") == 1:
            script.outcomes += [True, False]
            worker.wake()

    worker.when_empty = queuing
    worker.start()
    assert eventually(lambda: script.log.count("when_empty") == 2)
    assert script.calls == 4


def test_while_the_provider_is_unavailable_each_wait_is_longer(made):
    unavailable = Unavailable("Claude Code ended with exit code 1 before it "
                              f"started: {SECRET}")
    waits, lines = Waits(), Lines()
    script = Script(*[unavailable] * 9, True, unavailable, False)
    worker = made(script, wait=waits, log=lines)
    worker.start()
    assert eventually(lambda: "when_empty" in script.log)
    assert waits.asked == [5, 10, 20, 40, 80, 160, 300, 300, 300, 5]
    assert lines.lines[0] == ("waiting wait_seconds=5 "
                              "why=provider_unavailable error=Unavailable "
                              "exit_code=1")
    assert not any(SECRET in line for line in lines.lines)


def test_the_first_wait_and_the_longest_are_five_seconds_and_five_minutes():
    assert (FIRST_WAIT, LONGEST_WAIT) == (5, 300)


def test_a_wake_does_not_cut_a_wait_short(made):
    script = Script(Unavailable("signed out"), True, False)
    worker = made(script, first_wait=0.5)
    worker.start()
    assert eventually(lambda: script.calls == 1)
    worker.wake()
    time.sleep(0.2)
    assert script.calls == 1
    assert eventually(lambda: "when_empty" in script.log)


def test_a_fault_never_ends_the_loop_and_is_logged_by_its_type(made):
    waits, lines = Waits(), Lines()
    script = Script(ValueError(SECRET), True, False)
    worker = made(script, wait=waits, log=lines)
    worker.start()
    assert eventually(lambda: "when_empty" in script.log)
    assert lines.lines == ["waiting wait_seconds=5 why=fault error=ValueError"]
    assert waits.asked == [5]


def test_a_fault_of_when_empty_never_ends_the_loop(made):
    waits, lines = Waits(), Lines()
    script = Script(True, False)
    worker = made(script, wait=waits, log=lines)

    def failing():
        raise RuntimeError(SECRET)

    worker.when_empty = failing
    worker.start()
    assert eventually(lambda: lines.lines)
    worker.wake()
    assert eventually(lambda: script.calls >= 3)
    assert lines.lines == ["waiting wait_seconds=5 why=fault "
                           "error=RuntimeError"]


@pytest.mark.parametrize("task, attempt, error, said", [
    (7, 1, None, "failure=refused"),
    (7, 2, CallFailed(f"Claude Code's call failed: error_during_execution, "
                      f"exit code 1, {SECRET}", {"input_tokens": 3}),
     "failure=call_failed exit_code=1"),
    (8, 1, CallFailed("Claude Code was stopped after 300 seconds"),
     "failure=call_failed timed_out_after=300"),
    (9, 2, CallFailed(f"Claude Code's call failed: {SECRET}"),
     "failure=call_failed"),
    (10, 1, LookupError(SECRET), "failure=failed error=LookupError"),
])
def test_an_attempt_that_failed_is_logged_in_one_line(made, task, attempt,
                                                      error, said):
    lines = Lines()

    def failing(stopped, failed):
        failed(Task(task, "extract", SECRET, {}, attempt), error)
        return True

    script = Script(failing, False)
    worker = made(script, log=lines)
    worker.start()
    assert eventually(lambda: "when_empty" in script.log)
    assert lines.lines == [f"attempt_failed task_kind=extract "
                           f"attempt={attempt} {said} task={task}"]


def test_stopped_it_stops_the_call_in_flight_and_takes_no_further_task(
        made):
    in_call = threading.Event()
    call_stopped = threading.Event()
    seen = []

    def calling(stopped, failed):
        in_call.set()
        assert call_stopped.wait(5)
        seen.append(stopped())
        return True

    script = Script(calling, True, True)
    worker = made(script, stop_call=call_stopped.set)
    worker.start()
    assert in_call.wait(5)
    assert worker.stop(5) is True
    assert seen == [True] and worker.stopping
    assert script.calls == 1


def test_stopped_while_it_sleeps_it_ends_at_once(made):
    script = Script(False)
    worker = made(script)
    worker.start()
    assert eventually(lambda: script.calls == 1)
    began = time.monotonic()
    assert worker.stop(5) is True
    assert time.monotonic() - began < 1


def test_stopped_while_it_waits_out_the_provider_it_ends_at_once(made):
    script = Script(Unavailable("signed out"), True)
    worker = made(script, first_wait=60)
    worker.start()
    assert eventually(lambda: script.calls == 1)
    began = time.monotonic()
    assert worker.stop(5) is True
    assert time.monotonic() - began < 1
    assert script.calls == 1


def test_stopped_before_it_started_it_stops_the_call_and_ends():
    stopped = []
    worker = Worker(Script(), lambda: 0, stop_call=lambda: stopped.append(1))
    assert worker.stop(1) is True
    assert stopped == [1]


@pytest.mark.parametrize("what", ["answer", "failure", "release"])
def test_an_outcome_dropped_for_a_task_no_longer_running_is_logged(made,
                                                                   what):
    lines = Lines()
    script = Script()

    def dropping(stopped, failed):
        script.dropped(Task(12, "decide", SECRET, {}, 1), what)
        return True

    script.outcomes = [dropping, False]
    worker = made(script, log=lines)
    worker.start()
    assert eventually(lambda: "when_empty" in script.log)
    assert lines.lines == [f"outcome_dropped task_kind=decide what={what} "
                           f"task=12"]


def test_the_wait_starts_again_from_the_first_once_the_queue_is_empty(
        made):
    waits = Waits()
    script = Script(Unavailable("signed out"), False)
    worker = made(script, wait=waits)
    worker.start()
    assert eventually(lambda: script.calls == 2)
    script.outcomes = [Unavailable("signed out"), False]
    worker.wake()
    assert eventually(lambda: script.calls == 4)
    assert waits.asked == [5, 5]


class Raising:
    """A log that cannot be written: each entry raises, as a closed pipe
    does."""

    def __init__(self):
        self.tried = 0

    def record(self, entry):
        self.tried += 1
        raise BrokenPipeError("the log's pipe is closed")


def test_a_log_that_raises_never_ends_the_loop(made):
    log, waits = Raising(), Waits()

    def failing(stopped, failed):
        failed(Task(3, "extract", SECRET, {}, 1), None)
        return True

    def dropping(stopped, failed):
        script.dropped(Task(4, "decide", SECRET, {}, 1), "answer")
        return True

    script = Script(Unavailable("signed out"), ValueError(SECRET), failing,
                    dropping, True, False)
    worker = made(script, wait=waits, log=log)
    worker.start()
    assert eventually(lambda: "when_empty" in script.log)
    assert log.tried == 5 and waits.asked == [5, 10]
    assert worker._thread.is_alive()
    script.outcomes = [True, False]
    worker.wake()
    assert eventually(lambda: script.log.count("when_empty") == 2)
    assert worker._thread.is_alive()
