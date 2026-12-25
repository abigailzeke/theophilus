"""The Scheduler's and the Worker's log entries, as the composition root
wires them: the Scheduler at start, at the hour with a wrap-up and without,
waiting for a turn, a rollup that failed, the timer that failed and a stop
while it waited; the Worker's tasks run and none pending, each of the three
failures of an attempt, an outcome dropped, each of its two waits and the
queue run empty; and the calls they make through the memory's proxies,
stamped with the task."""

import threading
import time
from functools import partial

import pytest

from fakes import FakeMemory, FakeProvider
from log_support import eventually, fake_log  # noqa: F401
from test_scheduler import Clock, local, zone  # noqa: F401
from theophilus.adapters.inbound.scheduler import Scheduler
from theophilus.adapters.inbound.worker import Worker
from theophilus.ports.memory import Message, Parties
from theophilus.ports.provider import Answer, CallFailed, Unavailable
from theophilus.recording import Recorder
from theophilus.use_cases.memory_task import memory_task
from theophilus.use_cases.wrap_up import wrap_up


def scheduler(log, clock, memory=None, turn=None):
    memory = memory or FakeMemory()
    recorder = Recorder(log)
    scheduled = recorder.proxy(memory, "scheduler", "memory")
    made = Scheduler(
        recorder.wrap_up(partial(wrap_up, memory=recorder.proxy(
            memory, "wrap_up", "memory")), "scheduler"),
        scheduled.request_rollup, open_session=scheduled.open_session,
        day_start_hour=scheduled.day_start_hour,
        turn=turn or threading.Lock(),
        wake=recorder.wake(lambda: None, "scheduler"), clock=clock,
        wait=clock.wait, log=log)
    made.fake = memory
    return made


def names(log, component):
    return [entry.name for entry in log.entries
            if entry.component == component]


def test_at_start_with_nothing_to_wrap_up(zone, fake_log):
    made = scheduler(fake_log, Clock(local(2026, 12, 10, 9, 0)))
    made.at_start()
    assert names(fake_log, "scheduler") == [
        "memory.day_start_hour", "memory.open_session", "at_start",
        "memory.request_rollup", "memory.request_rollup",
        "memory.request_rollup", "memory.request_rollup",
        "rollups_requested"]
    assert fake_log.named("scheduler", "at_start")[0].fields == \
        {"wrapped": False}
    assert fake_log.named("scheduler", "rollups_requested")[0].fields == \
        {"queued": 0}


def test_at_the_hour_with_a_wrap_up(zone, fake_log):
    made = scheduler(fake_log, Clock(local(2026, 12, 10, 9, 0)))
    made.fake.record_message(Message("s-1", local(2026, 12, 9, 22, 0),
                                     "user", "Good night, SENTINEL."))
    made.at_day_start(local(2026, 12, 10, 4, 0))
    [hour] = fake_log.named("scheduler", "at_day_start")
    assert hour.fields == {"due": local(2026, 12, 10, 4, 0).isoformat(
        timespec="milliseconds"), "wrapped": True}
    [ran] = fake_log.named("wrap_up", "ran")
    assert (ran.session, ran.fields) == ("s-1", {"caller": "scheduler"})
    [begun] = fake_log.named("wrap_up", "memory.begin_consolidation")
    assert begun.session == "s-1"
    assert fake_log.named("worker", "woken")[0].fields == \
        {"by": "scheduler"}
    assert fake_log.named("scheduler", "rollups_requested") == []
    assert "SENTINEL" not in repr(fake_log.entries)


def test_a_session_with_a_message_since_is_not_logged_as_none_open(
        zone, fake_log):
    made = scheduler(fake_log, Clock(local(2026, 12, 10, 9, 0)))
    made.fake.record_message(Message("s-1", local(2026, 12, 10, 5, 0),
                                     "user", "Good morning."))
    made.at_start()
    made.at_day_start(local(2026, 12, 11, 4, 0))
    assert [(entry.session, entry.fields) for entry in fake_log.named(
        "scheduler", "memory.open_session")] == [
        (None, {}), ("s-1", {"open": True})]


def test_waiting_for_a_turn_and_a_stop_while_it_waits(zone, fake_log):
    turn = threading.Lock()
    made = scheduler(fake_log, Clock(local(2026, 12, 10, 9, 0)), turn=turn)
    turn.acquire()
    threading.Timer(0.6, turn.release).start()
    made.at_start()
    [waited] = fake_log.named("scheduler", "waited_for_turn")
    assert waited.level == "debug" and waited.fields["waited_ms"] >= 500
    turn.acquire()
    stopping = threading.Thread(target=lambda: (time.sleep(0.2),
                                                made.stop()))
    stopping.start()
    with pytest.raises(Exception):
        made.at_start()
    stopping.join()
    assert fake_log.named("scheduler", "stopped")


def test_a_rollup_that_failed_and_the_timer_that_failed(zone, fake_log):
    clock = Clock(local(2026, 12, 10, 3, 59), until=local(2026, 12, 10, 4, 2))
    made = scheduler(fake_log, clock)
    failing = [True]
    inner = made.open_session

    def open_session(**given):
        if failing:
            failing.clear()
            raise RuntimeError("SENTINEL locked")
        return inner(**given)

    def request_rollup(kind):
        raise ValueError(f"SENTINEL {kind}")

    made.open_session = open_session
    made.request_rollup = request_rollup
    made.run()
    [failed] = fake_log.named("scheduler", "failed")
    assert (failed.level, failed.fields) == ("error",
                                             {"error": "RuntimeError"})
    assert [entry.fields for entry in
            fake_log.named("scheduler", "rollup_failed")] == [
        {"period": period, "error": "ValueError"}
        for period in ("day", "week", "month", "year")]
    assert "SENTINEL" not in repr(fake_log.entries)


# The Worker.


def worker(log, memory, provider):
    recorder = Recorder(log)
    made = Worker(
        recorder.memory_task(partial(
            memory_task, memory=recorder.proxy(memory, "memory_task",
                                               "memory"),
            provider=recorder.proxy(provider, "memory_task", "provider"))),
        recorder.proxy(memory, "worker", "memory").recover_tasks,
        wait=lambda seconds: False, log=log)
    return made


@pytest.fixture
def stopped():
    made = []
    yield made
    for each in made:
        each.stop(5)


def test_a_task_ran_and_none_pending(fake_log, stopped):
    memory = FakeMemory()
    memory.set_parties(Parties("Lark", "Ana Lima"))
    task = memory.add_task("Read SENTINEL", kind="extract")
    provider = FakeProvider(answers=[Answer('{"done": true}',
                                            {"input_tokens": 9,
                                             "output_tokens": 3})])
    made = worker(fake_log, memory, provider)
    stopped.append(made)
    made.start()
    assert eventually(lambda: fake_log.named("worker", "queue_empty"))
    assert [entry.name for entry in fake_log.entries][:6] == [
        "memory.recover_tasks", "memory.next_task", "provider.background",
        "memory.complete_task", "ran", "memory.next_task"]
    ran, idle = fake_log.named("memory_task", "ran")[:2]
    assert (ran.level, ran.task, ran.fields) == ("info", task, {"ran": True})
    assert (idle.level, idle.task, idle.fields) == ("debug", None,
                                                    {"ran": False})
    for name in ("memory.next_task", "provider.background",
                 "memory.complete_task"):
        assert fake_log.named("memory_task", name)[0].task == task, name
    completed = fake_log.named("memory_task", "memory.complete_task")[0]
    assert completed.fields == {"stored": True, "input_tokens": 9,
                                "output_tokens": 3}
    assert all(entry.message_id is None for entry in fake_log.entries)
    assert "SENTINEL" not in repr(fake_log.entries)


@pytest.mark.parametrize("given, failure, fields", [
    (Answer("not json"), "refused", {}),
    (CallFailed("Claude Code's call failed: SENTINEL", reason="failed",
                exit_code=1), "call_failed", {"exit_code": 1}),
    (CallFailed("Claude Code was stopped after 300 seconds",
                reason="timed_out", timed_out_after=300), "call_failed",
     {"timed_out_after": 300}),
    (LookupError("SENTINEL"), "failed", {"error": "LookupError"}),
], ids=["refused", "call failed", "timed out", "failed"])
def test_each_failure_of_an_attempt(fake_log, stopped, given, failure,
                                    fields):
    memory = FakeMemory()
    task = memory.add_task("Read", kind="extract")
    made = worker(fake_log, memory, FakeProvider(answers=[given]))
    stopped.append(made)
    made.start()
    # The first attempt; the second fails too, for want of an answer.
    failed = eventually(lambda: fake_log.named("worker",
                                               "attempt_failed"))[0]
    assert (failed.level, failed.task) == ("warning", task)
    assert dict(failed.fields) == {"task_kind": "extract", "attempt": 1,
                                   "failure": failure, **fields}
    assert "SENTINEL" not in repr(fake_log.entries)


def test_an_outcome_dropped(fake_log, stopped):
    memory = FakeMemory()
    memory.add_task("Read", kind="decide")

    class Recovering(FakeProvider):
        def background(self, prompt, schema):
            # Once: the task is no longer the call's when its answer comes.
            if not self.calls:
                self.calls.append((prompt, schema))
                memory.recover_tasks()
            return Answer("{}")

    made = worker(fake_log, memory, Recovering())
    stopped.append(made)
    made.start()
    dropped = eventually(lambda: fake_log.named("worker",
                                                "outcome_dropped"))[0]
    assert dict(dropped.fields) == {"task_kind": "decide", "what": "answer"}


def test_each_wait(fake_log, stopped):
    memory = FakeMemory()
    memory.add_task("Read")
    memory.add_task("Read again")
    provider = FakeProvider(answers=[
        Unavailable("signed out SENTINEL", reason="refused", exit_code=1),
        Answer("{}"), Answer("{}")])
    made = worker(fake_log, memory, provider)
    original = made.memory_task
    calls = []

    def faulting(**given):
        calls.append(1)
        if len(calls) == 2:
            raise RuntimeError("SENTINEL")
        return original(**given)

    made.memory_task = faulting
    stopped.append(made)
    made.start()
    waits = eventually(lambda: len(fake_log.named("worker", "waiting")) >= 2
                       and fake_log.named("worker", "waiting"))
    assert [dict(entry.fields) for entry in waits] == [
        {"wait_seconds": 5, "why": "provider_unavailable",
         "error": "Unavailable", "exit_code": 1},
        {"wait_seconds": 10, "why": "fault", "error": "RuntimeError"}]
    assert fake_log.named("memory_task", "provider.background")[0] \
        .fields == {"exit_code": 1, "reason": "refused"}
    assert "SENTINEL" not in repr(fake_log.entries)
