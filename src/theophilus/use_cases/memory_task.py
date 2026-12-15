"""The Memory task: the function that runs a memory prompt
(docs/theophilus.md, 5.1 and 5.3).

It requests a task from the Memory port, submits the task's prompt to
the Provider port, and records the answer with the call's usage. Returns
False when no task is pending, and True once one is taken, whatever
became of it:

  an answer      Recorded with the call's usage. One the memory refuses
                 is the memory's to count, as an attempt; the task was run
                 all the same.
  a failed call  Fails the task, with the call's usage if any: an attempt
                 is counted.
  a call never   Releases the task, pending again with no attempt counted,
  made           and raises Unavailable again, so the Worker backs off.
  anything else  Anything else the provider raised fails the task as a
                 failed call does, by the error's type alone.

failed is told of each attempt that did not succeed: the task, and the
provider's error, or None for an answer the memory refused. Neither it
nor the error recorded with a failure, the provider's own message, holds
a word of the prompt or the answer.

When the task is no longer running as its answer, failure or release
arrives, the memory refuses it and nothing is recorded: the task is no
longer this call's. dropped is told, with the task and what was dropped
("answer", "failure" or "release"), and True is returned, since a task
was run. Only recover_tasks, called once as the task runner starts,
takes a running task from it.

If the memory raises anything else as the outcome is recorded, the task
is not left running, which would hold the whole queue until the next
start. A refused argument (TypeError or ValueError) would be refused
again, so the task is failed, counting an attempt, and not tried for
ever. Any other error, such as MemoryUnavailable, releases it. Then the
error is raised, so the Worker logs it and backs off. If failing or
releasing raises in turn, the first error is raised all the same.

stopped says whether the task runner is stopping. A call that fails or
cannot be made while it is, as one stopped under it does, records
nothing: the task is left running, and the next start's recover_tasks
makes it pending again with no attempt counted. An answer that arrives
while stopping is recorded as usual.

What the memory records of a task, an answer or a failure, is announced
through the Notices port as a change of the memory's, since where a
session's consolidation stands may have changed. A release, which leaves
the task pending as before, and anything dropped announce nothing.

Design: docs/theophilus.md 5.3 and 6.2.3; docs/mind-palace.md 8.4 and
8.5."""

from collections.abc import Callable

from theophilus.ports.memory import Memory, Task, TaskNotRunning
from theophilus.ports.notices import MEMORY, UNHEARD, Notices
from theophilus.ports.provider import CallFailed, Provider, Unavailable

# Returned by record when the task was no longer running and nothing was
# recorded.
_MOVED = object()


def memory_task(*, memory: Memory, provider: Provider,
                stopped: Callable[[], bool] = lambda: False,
                failed: Callable[[Task, Exception | None], None] =
                lambda task, error: None,
                dropped: Callable[[Task, str], None] =
                lambda task, what: None,
                notices: Notices = UNHEARD) -> bool:
    """Run one task and return True; return False when none is pending.
    notices is the Notices port, which hears what the memory records of
    it."""
    task = memory.next_task()
    if task is None:
        return False

    def record(what: str, operation: Callable[..., object],
               *arguments) -> object:
        """Return the outcome operation recorded.

        Returns _MOVED, after telling dropped, when the task is no longer
        running. If the memory raises anything else, fails or releases the
        task, and raises the error."""
        try:
            return operation(task.id, *arguments)
        except TaskNotRunning:
            dropped(task, what)
            return _MOVED
        except Exception as error:
            if _let_go(memory, task, error):
                notices.announce(MEMORY)
            raise

    try:
        answer = provider.background(task.prompt, task.schema)
    except Exception as error:
        if stopped():
            return True
        if isinstance(error, Unavailable):
            record("release", memory.release_task,
                   str(error) or "the provider could not make the call")
            raise
        if isinstance(error, CallFailed):
            outcome = record("failure", memory.fail_task,
                             str(error) or "the call failed", error.usage)
        else:
            outcome = record("failure", memory.fail_task,
                             f"the call failed: {type(error).__name__}")
        if outcome is not _MOVED:
            notices.announce(MEMORY)
            failed(task, error)
        return True
    stored = record("answer", memory.complete_task, answer.text,
                    answer.usage)
    if stored is not _MOVED:
        notices.announce(MEMORY)
    if stored is False:
        failed(task, None)
    return True


def _let_go(memory: Memory, task: Task, error: Exception) -> bool:
    """Fail the task when the memory refused what it was given, else
    release it, so it is not left running.

    Whatever that raises in turn is dropped, so the first error is the one
    raised. Returns whether the task was failed."""
    said = f"the outcome could not be recorded: {type(error).__name__}"
    try:
        if isinstance(error, (TypeError, ValueError)):
            memory.fail_task(task.id, said)
            return True
        memory.release_task(task.id, said)
    except Exception:
        pass
    return False
