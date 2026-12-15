"""The task queue: model work that the memory prepares and checks, and its
host runs, one task at a time. No model is called here.

          next_task
 pending ──────────▶ running
    ▲                   │
    │ release, or       ├─valid─▶ done
    │ first attempt ◀───┤
    │                   ▼
    └──retry_task──── failed

A task is queued pending. An attempt is counted when complete_task
refuses an output or fail_task reports a failed call; release_task and
recover count none. A refused output's reasons are added to the prompt of
the next attempt, and a task's usage adds up across its attempts.

Each kind of task is one Kind: it builds its prompt and the JSON Schema of
its output from its input, checks an output, and stores a valid one with
what follows it. The kinds come from a registry, which the caller passes,
so that the queue knows no kind by name.

A kind's code runs inside a savepoint of the caller's unit. When it fails,
the savepoint rolls back what it wrote, which restores the unit, and the
queue carries on: a refused write becomes a reason the output is refused,
a fault of the kind's own code fails the task with no attempt counted, and
the database itself failing goes on to the caller, whose unit rolls back
whole, so that the task stays as it was.

Every function here runs inside a unit the caller opened, and is given the
current time."""

import json
from abc import ABC, abstractmethod
from collections.abc import Mapping
from contextlib import contextmanager
from datetime import datetime

from ..errors import (
    MindPalaceError,
    NotFoundError,
    StorageError,
    WriteRefusedError,
)
from ..interface import Task
from ..store.port import StatementError, TaskRow, Unit
from .checking import Reason, rule
from .output import added_usage, parsed, with_reasons

STATES = ("pending", "running", "done", "failed")

# After the first counted attempt a task is pending again; after the
# second it has failed.
ATTEMPTS = 2

# The most tasks one listing gives.
LIST_LIMIT = 1_000

# The fields of a task that a listing gives, in order: never its input,
# prompt or output, which hold the user's words.
LISTED = ("id", "kind", "state", "attempts", "error", "consolidation",
          "created", "started", "finished", "usage")


class Kind(ABC):
    """One kind of task. A subclass sets name and defines the three
    methods, each given the task as a Step."""

    name = ""

    @abstractmethod
    def build(self, step) -> tuple[str, dict]:
        """The whole prompt to send, and the JSON Schema of the expected
        output, from step.input. It may read the record, and writes
        nothing."""

    @abstractmethod
    def check(self, step, output) -> list[str]:
        """Why the output, parsed JSON, cannot be stored: one sentence for
        each reason, which the next attempt's prompt repeats to the model,
        or an empty list when it can be stored. It writes nothing."""

    @abstractmethod
    def store(self, step, output) -> None:
        """Stores a checked output, and queues what follows with
        step.queue, in the unit that completes the task. A write the rules
        of the record refuse refuses the output as a whole."""


class Unneeded(Exception):
    """Raised by a kind's build() when its task has nothing left for a
    model to do: the task is done with no call and no output, and the next
    is taken. then, when given, is a function of the task's Step that
    queues what follows it, as its store() would; when it fails, the task
    fails as one whose store() fails does."""

    def __init__(self, then=None):
        super().__init__()
        self.then = then


class Overtaken(Exception):
    """Raised by a kind's build() or store() when a later write has
    overtaken its task: the task is done with nothing stored and no
    attempt counted, its message kept as its error, and the next is taken.
    The message is the kind's own wording, and holds nothing of the output
    or the prompt."""


class KindError(LookupError):
    """Raised by a kind's own code when it cannot go on, as when a row it
    needs is not in the record. Its message is the kind's own wording, and
    holds nothing of the output or the prompt, so a task's error keeps it;
    the message of any other exception is left out."""


class Step:
    """One task as its kind sees it: its id, kind, parsed input, parent,
    consolidation and attempt, from 1; the time of the call; unit, the
    caller's unit, through which it reads the record and writes it; and
    queue(), for the tasks that follow it."""

    def __init__(self, unit: Unit, registry: Mapping[str, Kind],
                 row: TaskRow, now: datetime):
        self.unit = unit
        self.id = row.id
        self.kind = row.kind
        self.input = row.input
        self.parent = row.parent
        self.consolidation = row.consolidation
        self.attempt = row.attempts + 1
        self.now = now
        self._registry = registry

    def queue(self, kind: str, input) -> int:
        """Queues a task that follows this one, in its consolidation, and
        gives its id."""
        return queue(self.unit, self._registry, kind, input, self.now,
                     parent=self.id, consolidation=self.consolidation)


def queue(unit: Unit, registry: Mapping[str, Kind], kind: str, input,
          now: datetime, parent: int | None = None,
          consolidation: int | None = None) -> int:
    """Queues one task, pending, and gives its id. Its kind is one the
    registry holds, or a ValueError; its input is any JSON value, or a
    TypeError or ValueError."""
    if not isinstance(kind, str) or kind not in registry:
        raise ValueError(f"no kind of task is registered as {kind!r}")
    try:
        json.dumps(input, allow_nan=False)
    except (TypeError, ValueError, RecursionError) as error:
        raise ValueError(f"a task's input is a JSON value: "
                         f"{type(error).__name__}") from None
    return unit.add_task(kind, input, now, parent=parent,
                         consolidation=consolidation)


def next_task(unit: Unit, registry: Mapping[str, Kind],
              now: datetime) -> Task | None:
    """Marks the next pending task running and gives it, or None: the
    oldest task of a consolidation before any other, as the store takes
    them. A task whose prompt cannot be built, because its kind is not
    registered or its kind's code fails, fails with no attempt counted. A
    task its kind finds unneeded is done, and what follows it is queued;
    one it finds overtaken is done with its reason as its error. Either
    way the next is taken.

    One task at a time runs in a memory: while any task is running, none
    is given, so that nothing is written between a prompt being built and
    its answer being checked and stored. The test is made in the unit that
    takes the task, which holds the database's write lock, so that it
    holds across threads and processes."""
    if unit.tasks_in(("running",)):
        return None
    while True:
        row = unit.next_pending()
        if row is None:
            return None
        kind = registry.get(row.kind)
        if kind is None:
            _save(unit, row, state="failed", error=_unregistered(row.kind),
                  finished=now)
            continue
        step = Step(unit, registry, row, now)
        try:
            with _kind_code(unit):
                prompt, schema = kind.build(step)
                if not isinstance(prompt, str) or not prompt.strip():
                    raise TypeError("build() gave no prompt")
                if not isinstance(schema, dict):
                    raise TypeError("build() gave no schema")
                # A copy of its own for the caller, and proof that it is
                # JSON.
                schema = json.loads(json.dumps(schema, allow_nan=False))
        except Unneeded as unneeded:
            failure = None
            if unneeded.then is not None:
                failure = _follow(unit, step, unneeded.then)
            if failure is None:
                _save(unit, row, state="done", error=None, reasons=None,
                      finished=now)
            else:
                _save(unit, row, state="failed", error=failure,
                      finished=now)
            continue
        except Overtaken as overtaken:
            _end_overtaken(unit, row, overtaken, row.usage, now)
            continue
        except StorageError:
            raise
        except Exception as error:
            _save(unit, row, state="failed",
                  error=_failure("the prompt could not be built", error),
                  finished=now)
            continue
        if row.reasons:
            prompt = with_reasons(prompt, row.reasons)
        _save(unit, row, state="running", started=now)
        return Task(row.id, row.kind, prompt, schema, row.attempts + 1)


def complete(unit: Unit, registry: Mapping[str, Kind], id: int,
             output: str, usage: dict | None, now: datetime) -> bool:
    """The call gave output, the model's text, for a running task. A valid
    output is stored, what follows is queued and the task is done with
    it: True. An output refused counts an attempt and keeps its reasons
    for the next prompt: False. The usage is added either way, and a sum
    beyond a double's range is a ValueError before anything is written.

    A task whose kind is no longer registered fails. A fault in the kind's
    own code, a statement it could not run included, rolls back what the
    kind wrote and fails the task with no attempt counted: False. A task
    the kind finds overtaken is done with nothing stored: False."""
    row = _running(unit, id)
    usage = added_usage(row.usage, usage)
    kind = registry.get(row.kind)
    if kind is None:
        _save(unit, row, state="failed", error=_unregistered(row.kind),
              usage=usage, finished=now)
        return False
    step = Step(unit, registry, row, now)
    value, reasons = parsed(output)
    try:
        if not reasons:
            reasons = _check(unit, kind, step, value)
        if not reasons:
            reasons = _store(unit, kind, step, value)
    except _KindFailed as failed:
        _save(unit, row, state="failed", error=str(failed), usage=usage,
              finished=now)
        return False
    except Overtaken as overtaken:
        _end_overtaken(unit, row, overtaken, usage, now)
        return False
    if reasons:
        # The reasons go back to the model whole; the error, which a
        # listing of the tasks gives, names each rule and none of the
        # values.
        _count_attempt(unit, row, "the output was refused: "
                       + "; ".join(rule(reason) for reason in reasons),
                       reasons, usage, now)
        return False
    # A done task shows no error: one left by a release or an earlier
    # attempt is cleared.
    _save(unit, row, state="done", output=value, error=None, reasons=None,
          usage=usage, finished=now)
    return True


def fail(unit: Unit, id: int, error: str, usage: dict | None,
         now: datetime) -> None:
    """The call was made and failed: an attempt is counted, with the
    host's error, and the usage is added."""
    row = _running(unit, id)
    _count_attempt(unit, row, error, None, added_usage(row.usage, usage),
                   now)


def release(unit: Unit, id: int, error: str) -> None:
    """The call was never made: the task is pending again with the host's
    error, its reasons and attempts kept, and no attempt counted."""
    row = _running(unit, id)
    _save(unit, row, state="pending", error=error)


def retry(unit: Unit, id: int) -> None:
    """Makes a failed task pending again, its attempts and reasons
    cleared, so that its chain resumes from it. A task that has not failed
    is refused."""
    row = _task(unit, id)
    if row.state != "failed":
        raise WriteRefusedError(
            f"task {id} is {row.state}, and only a failed task is retried")
    _save(unit, row, state="pending", attempts=0, reasons=None,
          finished=None)


def recover(unit: Unit) -> int:
    """Makes every running task pending again, counting no attempt, and
    gives how many there were. Nothing else touches a running task."""
    return unit.recover_running()


def listed(unit: Unit, state: str | None, limit: int) -> list[dict]:
    """At most limit tasks, newest first, all of them or those in one
    state: each a dict of LISTED, its times aware datetimes and its usage a
    dict or None."""
    return [{name: getattr(row, name) for name in LISTED}
            for row in unit.list_tasks(limit, state)]


# The rest.


class _KindFailed(Exception):
    """The kind's own check() or store() failed: the code, not the
    model. Its message is the task's error."""


@contextmanager
def _kind_code(unit):
    """Two savepoints round a kind's code. When the code raises, they roll
    back what it wrote, which restores the unit. When the code swallowed
    the error of an operation and went on, the inner savepoint raises as
    it ends, and the outer one then rolls back, so that the unit is
    restored all the same."""
    with unit.savepoint():
        with unit.savepoint():
            yield


def _check(unit, kind, step, value):
    """The reasons the kind's check() gives. Its own code failing raises
    _KindFailed; the database failing goes on."""
    try:
        with _kind_code(unit):
            reasons = kind.check(step, value)
    except StorageError:
        raise
    except Exception as error:
        raise _KindFailed(_failure("the output could not be checked",
                                   error)) from error
    if (not isinstance(reasons, (list, tuple))
            or not all(isinstance(reason, str) for reason in reasons)):
        raise _KindFailed("the output could not be checked: check() gives "
                          "a list of reasons, each a string")
    return list(reasons)


def _store(unit, kind, step, value):
    """Stores the output, and what follows it, inside the kind's
    savepoints: no reason when it is stored. A write the record's rules
    refuse rolls back, and is the one reason the output is refused. The
    kind's own code failing rolls back too, and raises _KindFailed; an
    overtaken task rolls back and goes on; the database failing goes
    on."""
    try:
        with _kind_code(unit):
            kind.store(step, value)
    except WriteRefusedError as refused:
        return [Reason(f"the output could not be stored: {refused}")]
    except (Overtaken, StorageError):
        raise
    except Exception as error:
        raise _KindFailed(_failure("the output could not be stored",
                                   error)) from error
    return []


def _follow(unit, step, then):
    """Queues what follows an unneeded task: None when it is queued, or the
    task's error when the kind's own code failed, with what it wrote rolled
    back. The database failing goes on."""
    try:
        with _kind_code(unit):
            then(step)
    except StorageError:
        raise
    except Exception as error:
        return _failure("what follows could not be queued", error)
    return None


def _failure(what, error):
    """The error of a task whose kind's own code raised: what could not be
    done and the type of the exception, with its message only when Mind
    Palace, the store or the kind's KindError worded it, since any other
    message may quote the output or the prompt."""
    if isinstance(error, (MindPalaceError, StatementError, KindError)):
        return f"{what}: {type(error).__name__}: {error}"
    return f"{what}: {type(error).__name__}"


def _unregistered(kind):
    return f"no kind of task is registered as {kind!r}"


def _end_overtaken(unit, row, overtaken, usage, now):
    """A task overtaken by a later write: done, with no output, its reason
    as its error and its usage kept, counting no attempt."""
    _save(unit, row, state="done", output=None, error=str(overtaken),
          reasons=None, usage=usage, finished=now)


def _count_attempt(unit, row, error, reasons, usage, now):
    """Counts an attempt: pending again after the first, with its reasons
    for the next prompt, and failed after the second."""
    attempts = row.attempts + 1
    failed = attempts >= ATTEMPTS
    _save(unit, row, state="failed" if failed else "pending",
          attempts=attempts, error=error,
          reasons=None if reasons is None else [str(r) for r in reasons],
          usage=usage, finished=now if failed else None)


def _save(unit, row, **changed):
    """Saves a task's fields that change: those given, the rest as the row
    holds them. An error is kept as it can be stored: a str may hold half
    of a surrogate pair, which cannot be written as UTF-8, and is kept as
    its escape, so that reporting a failure cannot itself fail."""
    fields = {name: getattr(row, name) for name in (
        "state", "attempts", "output", "error", "reasons", "usage",
        "started", "finished")} | changed
    if fields["error"] is not None:
        fields["error"] = fields["error"].encode(
            "utf-8", "backslashreplace").decode("utf-8")
    unit.save_task(row.id, **fields)


def _task(unit, id):
    row = unit.task(id)
    if row is None:
        raise NotFoundError(f"no task has the id {id}")
    return row


def _running(unit, id):
    row = _task(unit, id)
    if row.state != "running":
        raise WriteRefusedError(f"task {id} is {row.state}, not running")
    return row
