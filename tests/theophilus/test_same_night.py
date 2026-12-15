"""A day's summary the same night, against a real memory, with a key made
for the test, and nothing faked but the Model.

What Mind Palace's code says (src/mindpalace/logic/rollups.py, Survey and
request): a period is due when it has ended, holds a row that belongs to
it, and has no current summary, and the rows a day holds are its events
and its episodes that joined no event. A session's messages are not rows:
its EXTRACT writes the episodes. So a request made as the session is
wrapped up queues nothing for its day, which holds nothing yet; once the
first EXTRACT has stored an episode, the day is due, and its pass is
queued, behind the consolidation's tasks, since next_task gives those
first.

So the order is: the Scheduler wraps the session up and requests the
rollups, which queue nothing for that day; the Worker runs the
consolidation; and its request when the queue has run empty queues the
day, which it then runs, the same night. Without that request the day
waits for the next hour a day starts, a day late."""

import json
import secrets
import threading
import time
from datetime import timedelta
from functools import partial

import pytest

from clocks import FRIDAY, NOON
from fakes import FakeSecretStore
from test_wrap_up_whole_path import AGENT, FIRST, SECOND, USER, canned
from theophilus.adapters.inbound.scheduler import Scheduler
from theophilus.adapters.inbound.worker import Worker
from theophilus.adapters.outbound.mind_palace import MindPalaceMemory
from theophilus.ports.memory import Message, Parties
from theophilus.ports.provider import Answer
from theophilus.ports.secret_store import MemoryKey
from theophilus.use_cases.memory_task import memory_task
from theophilus.use_cases.wrap_up import wrap_up


class CannedModel:
    """The Provider port with the Model faked: each memory prompt is
    answered with what canned gives for its schema."""

    def __init__(self):
        self.prompts = 0

    def submit(self, submission, on_text=None):
        raise AssertionError("no message is sent here")

    def background(self, prompt, schema):
        self.prompts += 1
        return Answer(json.dumps(canned(prompt, schema)),
                      {"output_tokens": 20})


@pytest.fixture
def memory(tmp_path):
    made = MindPalaceMemory(tmp_path / "memory",
                            FakeSecretStore(MemoryKey(secrets.token_hex(32))))
    # The memory and the Scheduler are held on the Friday after
    # Wednesday's noon: that day has ended and its week has not.
    made._memory()._clock = lambda: FRIDAY
    made.set_parties(Parties(AGENT, USER))
    made.record_message(Message("s-1", NOON, "user", FIRST))
    made.record_message(Message("s-1", NOON + timedelta(seconds=5), "agent",
                                "Bees in Harrowgate: noted."))
    made.record_message(Message("s-1", NOON + timedelta(seconds=9), "user",
                                SECOND))
    yield made
    made.close()


def tasks(memory):
    return [(task["kind"], task["state"])
            for task in reversed(memory._memory().tasks())]


def test_a_day_whose_session_is_being_consolidated_is_not_yet_due(memory):
    memory.begin_consolidation("s-1")
    assert [memory.request_rollup(kind)
            for kind in ("day", "week", "month", "year")] == [0, 0, 0, 0]
    task = memory.next_task()
    assert memory.complete_task(task.id, json.dumps(canned(task.prompt,
                                                           task.schema)))
    # The day holds an episode now: its pass and its summary are counted,
    # and the pass waits behind the consolidation's DECIDE.
    assert memory.request_rollup("day") == 2
    assert tasks(memory) == [("extract", "done"), ("decide", "pending"),
                             ("decide_day", "pending")]
    memory.next_task()
    assert tasks(memory)[1:] == [("decide", "running"),
                                 ("decide_day", "pending")]


def run(memory, request_again):
    """Wraps the session up at the hour a day starts, with a real
    Scheduler and a real Worker on the memory, the Worker requesting the
    rollups again when it has run the queue empty only when request_again,
    and gives the memory's tasks once the Worker is asleep."""
    model = CannedModel()
    scheduler = None

    def when_empty():
        if request_again:
            scheduler.request_rollups()

    worker = Worker(partial(memory_task, memory=memory, provider=model),
                    memory.recover_tasks, when_empty=when_empty)
    scheduler = Scheduler(
        partial(wrap_up, memory=memory), memory.request_rollup,
        open_session=memory.open_session,
        read_messages=memory.read_messages,
        day_start_hour=memory.day_start_hour, turn=threading.Lock(),
        wake=worker.wake, clock=lambda: FRIDAY)
    worker.start()
    try:
        scheduler.at_day_start()
        last, quiet = None, 0
        while quiet < 10:
            now = tasks(memory)
            done = now and all(state != "pending" and state != "running"
                               for _, state in now)
            quiet = quiet + 1 if done and now == last else 0
            last = now
            time.sleep(0.05)
    finally:
        worker.stop(5)
    return last


def test_the_worker_requesting_again_gets_the_day_summarised_the_same_night(
        memory):
    assert run(memory, request_again=True) == [
        ("extract", "done"), ("decide", "done"), ("decide_day", "done"),
        ("rollup_day", "done")]


def test_without_requesting_again_the_day_waits_a_day(memory):
    assert run(memory, request_again=False) == [
        ("extract", "done"), ("decide", "done")]
