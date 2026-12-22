"""Runs one case, in a folder of its own that it makes and removes:

    a fresh memory, its key held in this
    process alone
      │
    for each session: record its messages,
    each after its files, begin_consolidation,
    run the tasks
      │
    for each rollup asked for:
    request_rollup, run the tasks
      │
    a later round, when the case has one:
    its sessions, then its rollups, on its
    own clock
      │
    read the memory back, make the checks

The memory is driven by its door alone, as its host drives it: each task
taken with next_task, its prompt and schema sent to the source, and the
text handed back with complete_task, or fail_task when the call failed or
took longer than the call limit. A source that cannot make the call
releases the task and stops the case, with the reason, since it will not
answer within a run; so does a call the memory itself refuses or fails.
The memory's clock is the case's, so that the periods it rolls up have
ended."""

import asyncio
import json
import shutil
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

from mindpalace import MindPalace, generate_key

from . import cases, checks
from .sources import Handed, Recorder, Unavailable

# The seconds a call may take before it counts as failed, as for the
# host's own task runner.
CALL_LIMIT = 600


@dataclass
class CaseResult:
    name: str
    about: str
    results: list = field(default_factory=list)
    calls: int = 0
    # The characters of every prompt sent, for an estimate of the tokens
    # a run reads where the source gives no usage.
    prompt_characters: int = 0
    usage: dict | None = None
    seconds: float = 0.0
    stopped: str | None = None
    # (task, attempt, reasons) for each output refused and each call that
    # failed, in order: the measure of a prompt the model did not follow,
    # even when a second attempt was valid.
    refusals: list = field(default_factory=list)
    unused: list = field(default_factory=list)
    # A line for each call, as the host's task runner logs it.
    log: list = field(default_factory=list)
    snapshot: dict | None = None
    recording: Recorder | None = None

    @property
    def passed(self):
        return sum(result.passed for result in self.results)

    @property
    def total(self):
        return len(self.results)

    @property
    def ok(self):
        return self.passed == self.total

    @property
    def refused(self):
        """The attempts counted on the case's tasks: outputs refused by
        validation, and calls that were made and failed."""
        if self.snapshot is None:
            return 0
        return sum(task["attempts"] for task in self.snapshot["tasks"])


class _Stopped(Exception):
    """The case cannot go on: its reason is the exception's message."""


class _Driver:
    """Takes the memory's tasks one at a time and runs each through the
    source, counting the calls, their prompts and their usage, and keeping
    each output for a recording."""

    def __init__(self, palace, source, result, recorder, call_limit):
        self.palace = palace
        self.source = source
        self.result = result
        self.recorder = recorder
        self.call_limit = call_limit
        self.names = {}

    async def run(self):
        """Runs the queued tasks until none is left. Returns the reason the
        case stopped, or None."""
        try:
            while (task := self._door(self.palace.next_task)) is not None:
                await self._step(task)
        except _Stopped as stopped:
            return str(stopped)
        return None

    async def _step(self, task):
        handed = self._handed(task)
        started = time.monotonic()
        call = asyncio.ensure_future(
            self.source.call(task.prompt, task.schema, handed))
        done, _ = await asyncio.wait({call}, timeout=self.call_limit)
        if not done:
            call.cancel()
            await asyncio.wait({call})
            self._failed(task, handed, started, f"the call took longer "
                         f"than {self.call_limit:g} seconds")
            return
        try:
            answer = call.result()
        except Unavailable as error:
            self._door(self.palace.release_task, task.id, str(error))
            self._log(task, "released, the source cannot answer", started)
            raise _Stopped(f"{handed.name}: {error}") from None
        except Exception as error:
            self._failed(task, handed, started,
                         f"{type(error).__name__}: {error}")
            return
        text = answer.get("text") if isinstance(answer, dict) else None
        try:
            usage = plain_usage(answer.get("usage")
                                if isinstance(answer, dict) else None)
        except ValueError as error:
            self._called(task, handed, {"text": text})
            self._log(task, f"stopped, {error}", started)
            raise _Stopped(f"{handed.name}: {error}") from None
        entry = {"text": text}
        if usage is not None:
            entry["usage"] = usage
        self._called(task, handed, entry, usage)
        if not isinstance(text, str):
            self._failed(task, handed, started, "the provider gave no text",
                         usage, counted=True)
            return
        valid = self._door(self.palace.complete_task, task.id, text, usage)
        if not valid:
            [(reasons, error)] = self.palace._query(
                "SELECT reasons, error FROM tasks WHERE id = ?", (task.id,))
            self.result.refusals.append(
                (handed.name, handed.attempt,
                 json.loads(reasons) if reasons else [error or "refused"]))
        self._log(task, "completed" if valid else "refused by the memory",
                  started, usage)

    def _handed(self, task):
        """The task with its name, which a second task of the same name
        gets with " #2" after it, and so on."""
        name = self.names.get(task.id)
        if name is None:
            name = checks.task_name(self.palace, task.id, task.kind)
            taken = sum(1 for other in self.names.values()
                        if other == name or other.startswith(f"{name} #"))
            if taken:
                name = f"{name} #{taken + 1}"
            self.names[task.id] = name
        return Handed(task.id, name, task.attempt,
                      checks.task_session(self.palace, task.id))

    def _called(self, task, handed, entry, usage=None):
        self.result.calls += 1
        self.result.prompt_characters += len(task.prompt)
        if usage is not None:
            self.result.usage = add_usage(self.result.usage or {}, usage)
        self.recorder.keep(handed, entry)

    def _failed(self, task, handed, started, error, usage=None,
                counted=False):
        """A call made and failed: an attempt counted, with the error."""
        if not counted:
            self._called(task, handed, {"error": error})
        self.result.refusals.append((handed.name, handed.attempt,
                                     [f"the call failed: {error}"]))
        self._door(self.palace.fail_task, task.id, error, usage)
        self._log(task, f"failed, {error}", started, usage)

    def _log(self, task, outcome, started, usage=None):
        tokens = "none" if usage is None else json.dumps(
            {key: value for key, value in usage.items()
             if key.endswith("_tokens") and _number(value)},
            separators=(",", ":"))
        self.result.log.append(
            f"task {task.id}, {task.kind}, attempt {task.attempt}: {outcome} "
            f"in {time.monotonic() - started:.1f} s, tokens {tokens}")

    @staticmethod
    def _door(operation, *arguments):
        """One operation of the memory's door; one that raises stops the
        case, with what it raised."""
        try:
            return operation(*arguments)
        except Exception as error:
            raise _Stopped(f"the memory refused {operation.__name__}: "
                           f"{type(error).__name__}: {error}") from error


def plain_usage(usage):
    """A provider's usage as JSON gives it back, its keys strings, as the
    memory takes it; None when it is not a dict. One that JSON cannot
    write, NaN and infinity included, is a ValueError, before anything
    adds it up, logs it or keeps it."""
    if not isinstance(usage, dict):
        return None
    try:
        return json.loads(json.dumps(usage, allow_nan=False))
    except (TypeError, ValueError, RecursionError) as error:
        raise ValueError(f"the provider gave a usage that JSON cannot "
                         f"write: {error}") from None


def add_usage(total, more):
    """Two usages added key by key: numbers summed, objects added, anything
    else taken from the later."""
    added = dict(total)
    for key, value in more.items():
        before = added.get(key)
        if isinstance(value, dict) and isinstance(before, dict):
            added[key] = add_usage(before, value)
        elif _number(value) and _number(before):
            added[key] = before + value
        elif _number(value) or isinstance(value, dict) or before is None:
            added[key] = value
    return added


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _set(palace, case):
    """The case's settings, given to its fresh memory one at a time, so
    that a setting the memory refuses is named: a CaseError, since the case
    is wrong, with the memory's reason. Each is checked on its own, so one
    at a time is as all at once."""
    for name, value in case.get("settings", {}).items():
        try:
            palace.set_settings({name: value})
        except (TypeError, ValueError) as error:
            raise cases.CaseError(
                f"case {case['name']}: the memory refuses its setting "
                f"{name} = {json.dumps(value)}: {error}") from None


def run_case(case, source, tmp_root=None, call_limit=CALL_LIMIT):
    """Runs one case against a source and returns its result. Everything it
    writes is in a temporary folder, under tmp_root when given, which is
    removed, with the memory closed first, before it returns, whatever
    happens. A setting the memory refuses is a CaseError."""
    started = time.monotonic()
    result = CaseResult(case["name"], case["about"])
    recorder = Recorder(case["name"], source.describe)
    result.recording = recorder
    folder = Path(tempfile.mkdtemp(prefix="mindpalace-eval-", dir=tmp_root))
    palace = None
    try:
        palace = MindPalace(folder / ".mindpalace", generate_key())
        clock = cases.now_of(case)
        palace._clock = lambda: clock
        _set(palace, case)
        palace.set_parties(case["agent"], case["user"])
        source.open(case, palace)
        driver = _Driver(palace, source, result, recorder, call_limit)
        result.stopped = asyncio.run(_run(case, palace, driver))
        result.unused = source.unused()
        snapshot = checks.snapshot(palace, case.get("names", ()))
        result.snapshot = snapshot
        result.results = [checks.completed(snapshot, result.stopped,
                                           result.unused)] + [
            checks.apply(check, snapshot) for check in case["checks"]]
    finally:
        try:
            source.close()
        finally:
            if palace is not None:
                palace.close()
            shutil.rmtree(folder)
    result.seconds = time.monotonic() - started
    return result


async def _run(case, palace, driver):
    """Each session recorded and consolidated, then each rollup asked for,
    and then the same of the later round, when the case has one, with the
    memory's clock at its now: on one event loop. Returns the reason the
    case stopped, or None."""
    stopped = await _round(case, palace, driver)
    if stopped or "later" not in case:
        return stopped
    later = case["later"]
    if "now" in later:
        clock = cases.time_of(later["now"])
        palace._clock = lambda: clock
    return await _round(later, palace, driver)


async def _round(case, palace, driver):
    """One round of a case: its sessions recorded and consolidated, then
    each of its rollups asked for. Returns the reason the case stopped, or
    None."""
    for session in case["sessions"]:
        turn = None
        for number, message in enumerate(session["messages"], 1):
            conversation_id = f"{session['id']}-{number}"
            if message["from"] == "user":
                turn = conversation_id
            palace.record_message(
                session["id"], cases.time_of(message["time"]),
                message["from"], message["text"],
                conversation_id=conversation_id,
                attachments=_files(palace, message, conversation_id, turn))
        palace.begin_consolidation(session["id"])
        stopped = await driver.run()
        if stopped:
            return stopped
    for kind in case.get("rollups", []):
        palace.request_rollup(kind)
        stopped = await driver.run()
        if stopped:
            return stopped
    return None


def _files(palace, message, conversation_id, turn):
    """The ids of a message's files, each recorded before the message as a
    host records one: sent with the user's message, or presented with the
    agent's in the turn of the user's message it answers, the last before
    it. A file is given by the name and the type the prompts show of it;
    its id and its path are made from its message's conversation ID and
    its place, and its size is 0, since nothing reads it."""
    sent = message["from"] == "user"
    ids = []
    for position, file in enumerate(message.get("files", ()), 1):
        id = f"{conversation_id}-file-{position}"
        palace.record_attachment(
            id, "sent" if sent else "presented", f"files/{id}",
            file["name"], file["type"], 0, cases.time_of(message["time"]),
            turn=None if sent else turn)
        ids.append(id)
    return ids
