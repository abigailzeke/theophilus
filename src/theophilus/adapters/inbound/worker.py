"""The Worker: the background loop, an inbound adapter, that calls the
Memory task function (docs/theophilus.md, 4 and 5.3).

It is the task runner of Mind Palace's task queue (docs/mind-palace.md,
8.4), on a thread of its own:

  start        Recovers the tasks left running, by recover_tasks, then
               loops.
  the queue    Takes tasks one at a time until none is pending. When it
               has run at least one, it calls when_empty, which may queue
               more and wake it.
  asleep       Until wake is called, by whoever queued work, or stop.
  unavailable  While the provider cannot make the call, it waits before
               the next task, each wait twice the last, from first_wait up
               to longest_wait: 5 seconds, then 10, 20 and so on up to 5
               minutes. A wake does not cut a wait short.
  a fault      Anything else the Memory task raises is recorded by its
               class and waited out the same way, and the loop goes on.
  stop         Takes no further task, and stops the call in flight by
               stop_call. The Memory task records nothing for it, so its
               task is left running, and the next start's recover_tasks
               makes it pending again with no attempt counted.

A call that hangs is timed out by the provider the Memory task is bound
to, whose timeout the composition root sets. The call then fails, and
its task with it, so no task is left running.

Log entries, through the Log port it is given:

- attempt_failed, for each attempt that did not succeed: the task's
  number, kind and attempt, and the failure's kind. That is "refused" for
  an answer the memory refused, "call_failed" for a failed call (with its
  exit code or its timeout only), or "failed" for anything else the
  provider raised (with the error's class).
- waiting, for a wait before the next task: its seconds, why
  ("provider_unavailable" or "fault"), the error's class and the exit
  code.
- queue_empty, when the queue is run empty and when_empty is called.
- outcome_dropped, when a task's outcome arrived after it stopped
  running, with what was dropped.

No entry holds a word of a prompt or an answer, an error's message, or
anything the provider's program wrote. The log never ends the loop: an
entry that cannot be recorded is dropped.

A task fails for good at its second such attempt, as the memory counts
them, and its successors wait (docs/mind-palace.md, 8.5). A failed rollup
task is made pending again by a request for rollups on another day, as
the Scheduler makes at the start of a day. A consolidation whose task has
failed for good is retried only at the user's press in the App, which
makes its failed tasks pending again and wakes the Worker.

Design: docs/theophilus.md 5.3 and 6.2.3; docs/mind-palace.md 8.4 and
8.5."""

import re
import threading
from collections.abc import Callable
from datetime import datetime
from typing import Any

from theophilus.ports.log import Entry, Log
from theophilus.ports.memory import Task
from theophilus.ports.provider import CallFailed, Unavailable

# The first and the longest wait while the provider is unavailable, in
# seconds.
FIRST_WAIT = 5.0
LONGEST_WAIT = 300.0

# How the provider's adapter writes a run's exit code and timeout in its
# errors. Read only when the error carries neither as an attribute: the
# one part of an error's words an entry takes.
_EXIT_CODE = re.compile(r"exit code (-?[0-9]+)")
_STOPPED = re.compile(r"stopped after ([0-9.]+) seconds")


class Worker:
    """The task runner. It calls recover_tasks as it starts, and
    memory_task for each task.

    memory_task gets stopped, which says whether the Worker is stopping;
    failed, told of each attempt that did not succeed, with the task and
    the provider's error, or None for an answer refused; and dropped, told
    of an outcome dropped for a task no longer running, with the task and
    what was dropped.

    when_empty is called each time the queue is run empty after at least
    one task. stop_call stops the call in flight. wait waits a number of
    seconds before the next task and returns True if the Worker was
    stopped meanwhile; by default it waits on the Worker's own stop. log
    is the Log port for its entries; with None, they are not recorded."""

    def __init__(self, memory_task: Callable[..., bool],
                 recover_tasks: Callable[[], int], *,
                 when_empty: Callable[[], object] = lambda: None,
                 stop_call: Callable[[], None] = lambda: None,
                 first_wait: float = FIRST_WAIT,
                 longest_wait: float = LONGEST_WAIT,
                 wait: Callable[[float], bool] | None = None,
                 log: Log | None = None) -> None:
        self.memory_task = memory_task
        self.recover_tasks = recover_tasks
        self.when_empty = when_empty
        self.stop_call = stop_call
        self.first_wait = first_wait
        self.longest_wait = longest_wait
        self._stopping = threading.Event()
        self._woken = threading.Event()
        self._wait = wait if wait is not None else self._stopping.wait
        self.log = log
        self._thread: threading.Thread | None = None

    @property
    def stopping(self) -> bool:
        """Whether stop has been called."""
        return self._stopping.is_set()

    def start(self) -> None:
        """Recover the tasks left running, then run the queue on a thread of
        its own. What recover_tasks raises is raised, and the loop is not
        started."""
        self.recover_tasks()
        self._thread = threading.Thread(target=self._run, name="worker",
                                        daemon=True)
        self._thread.start()

    def wake(self) -> None:
        """Wake the loop, which then takes tasks until none is pending. Work
        queued while it runs the queue is taken too."""
        self._woken.set()

    def stop(self, timeout: float | None = None) -> bool:
        """Take no further task, stop the call in flight, and wait at most
        timeout seconds for the loop to end. Returns whether it has."""
        self._stopping.set()
        self._woken.set()
        self.stop_call()
        if self._thread is None:
            return True
        self._thread.join(timeout)
        return not self._thread.is_alive()

    def _run(self) -> None:
        waited = 0.0
        ran = False
        while not self._stopping.is_set():
            # Cleared before the queue is asked, so a wake from then on is
            # kept for the sleep below.
            self._woken.clear()
            try:
                if self.memory_task(stopped=self._stopping.is_set,
                                    failed=self._failed,
                                    dropped=self._dropped):
                    ran, waited = True, 0.0
                    continue
                waited = 0.0
                if ran:
                    ran = False
                    self._record("queue_empty", "debug", {})
                    self.when_empty()
            except Unavailable as error:
                waited = self._longer(waited)
                self._record("waiting", "warning", {
                    "wait_seconds": round(waited),
                    "why": "provider_unavailable",
                    "error": type(error).__name__, **_detail(error)})
                if self._wait(waited):
                    return
                continue
            except Exception as error:
                if self._stopping.is_set():
                    return
                waited = self._longer(waited)
                self._record("waiting", "warning", {
                    "wait_seconds": round(waited), "why": "fault",
                    "error": type(error).__name__})
                if self._wait(waited):
                    return
                continue
            self._woken.wait()

    def _longer(self, waited: float) -> float:
        """Return the next wait: the first, or twice the last, up to the
        longest."""
        return self.first_wait if not waited else \
            min(waited * 2, self.longest_wait)

    def _failed(self, task: Task, error: Exception | None) -> None:
        if error is None:
            fields: dict[str, Any] = {"failure": "refused"}
        elif isinstance(error, CallFailed):
            fields = {"failure": "call_failed", **_detail(error)}
        else:
            fields = {"failure": "failed", "error": type(error).__name__}
        self._record("attempt_failed", "warning",
                     {"task_kind": task.kind, "attempt": task.attempt,
                      **fields}, task=task.id)

    def _dropped(self, task: Task, what: str) -> None:
        self._record("outcome_dropped", "warning",
                     {"task_kind": task.kind, "what": what}, task=task.id)

    def _record(self, name: str, level: str, fields: dict[str, Any], *,
                task: int | None = None) -> None:
        """Record one of the Worker's entries. One that cannot be made or
        recorded is dropped, so the log never ends the loop."""
        if self.log is None:
            return
        try:
            self.log.record(Entry(
                time=datetime.now().astimezone(), component="worker",
                name=name, level=level,  # type: ignore[arg-type]
                task=task if isinstance(task, int) else None,
                fields={key: value for key, value in fields.items()
                        if value is not None}))
        except Exception:
            pass


def _detail(error: Exception) -> dict[str, int]:
    """Return what an entry keeps of a provider's error: its timeout, or
    its run's exit code, from its attributes, or from its words when it
    carries neither. Nothing else of them."""
    after = getattr(error, "timed_out_after", None)
    if after is None:
        stopped = _STOPPED.search(str(error))
        after = float(stopped.group(1)) if stopped else None
    if isinstance(after, (int, float)) and not isinstance(after, bool):
        return {"timed_out_after": int(after)}
    code = getattr(error, "exit_code", None)
    if code is None:
        found = _EXIT_CODE.search(str(error))
        code = int(found.group(1)) if found else None
    return {"exit_code": code} if isinstance(code, int) else {}
