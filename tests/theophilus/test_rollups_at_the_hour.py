"""At the hour a day starts, the rollups are requested only when nothing was
wrapped up: shown on a real memory, with a key made for the test and its
clock set by the test, on a week's first day.

Last week, Wednesday's session was consolidated and its day summarised.
Sunday's session, which speaks of the same person, is still open at
Monday's 04:00. Each way the Scheduler wraps it up, and a Worker runs the
queue, asking for the rollups again each time it has run it empty, as the
composition root binds it:

  both      the rollups requested at the hour
            as well, as before: the week is
            planned before Sunday holds
            anything, so its pattern step runs
            on the week, its summary is then
            overtaken by Sunday's day, and the
            step runs again
  wrap-up   as now: nothing requested at the
  alone     hour; the Worker's request after
            the consolidation plans the week
            once Sunday holds its episode"""

import json
import re
import secrets
import threading
from datetime import datetime
from functools import partial

import pytest

from fakes import FakeSecretStore
from theophilus.adapters.inbound.scheduler import Scheduler
from theophilus.adapters.outbound.mind_palace import MindPalaceMemory
from theophilus.ports.memory import Message, Parties
from theophilus.ports.provider import Answer
from theophilus.ports.secret_store import MemoryKey
from theophilus.use_cases.memory_task import memory_task
from theophilus.use_cases.wrap_up import wrap_up

USER = "Ana Lima"
WEDNESDAY = "My sister Wren keeps bees."
SUNDAY = "Wren's bees swarmed today."


def local(*parts):
    return datetime(*parts).astimezone()


def answer(prompt, schema):
    """The Model's answer by the schema it is given: an EXTRACT finds one
    episode about Wren, said in the user's message, Wren being made the
    first time; a DECIDE and a day's pass find no event; a pattern step
    finds no pattern; a summary is one sentence."""
    asked = schema.get("properties", {})
    if "new_entities" in asked:
        said = re.search(rf'<message id="([0-9]+)"[^>]*sender="{USER}">',
                         prompt).group(1)
        known = re.search(r"\[([0-9]+)\] Wren", prompt)
        return {"new_entities": [] if known else [
                    {"name": "Wren", "aliases": [],
                     "index_line": "Ana Lima's sister, who keeps bees."}],
                "episodes": [{"sentence": "Ana Lima's sister Wren keeps "
                                          "bees.", "kind": "happening",
                              "entities": [int(known.group(1)) if known
                                           else "Wren"],
                              "message": int(said), "when": None}]}
    if "events" in asked:
        return {"events": [], **({"joins": []} if "joins" in asked else {})}
    if "patterns" in asked:
        return {"patterns": []}
    if "summary" in asked:
        return {"summary": "Ana Lima spoke of her sister Wren's bees."}
    raise AssertionError(f"no answer for {sorted(asked)}")


class Model:
    """The Provider port, with the Model faked by answer."""

    def submit(self, submission, on_text=None):
        raise AssertionError("no message is sent here")

    def background(self, prompt, schema):
        return Answer(json.dumps(answer(prompt, schema)), {"output_tokens": 9})


def tasks(memory):
    """Each task, in the order it was queued, by its kind and its state,
    and whether a call of the Model was made for it."""
    return [(task["kind"], task["state"], task["usage"] is not None)
            for task in reversed(memory._memory().tasks())]


def drain(memory, then=lambda: 0):
    """Runs the queue as the Worker does: tasks until none is pending, and
    then, when at least one ran, then(), again while it queues any."""
    run = partial(memory_task, memory=memory, provider=Model())
    while True:
        ran = False
        while run():
            ran = True
        if not ran or not then():
            return


@pytest.fixture
def monday(tmp_path):
    """A real memory at Monday 7 December 2026, 04:00:30: Wednesday's
    session consolidated and its day summarised, and Sunday's session
    open; and a Scheduler on it, at that time."""
    memory = MindPalaceMemory(
        tmp_path / "memory", FakeSecretStore(MemoryKey(secrets.token_hex(32))))
    now = [local(2026, 12, 2, 20, 0)]
    memory._memory()._clock = lambda: now[0]
    memory.set_parties(Parties("Lark", USER))
    memory.record_message(Message("s-wed", local(2026, 12, 2, 19, 0), "user",
                                  WEDNESDAY))
    memory.begin_consolidation("s-wed")
    drain(memory)
    now[0] = local(2026, 12, 3, 9, 0)
    assert memory.request_rollup("day") == 2
    drain(memory)
    assert [kind for kind, state, _ in tasks(memory) if state == "done"] == \
        ["extract", "decide", "decide_day", "rollup_day"]
    memory.record_message(Message("s-sun", local(2026, 12, 6, 21, 0), "user",
                                  SUNDAY))
    now[0] = local(2026, 12, 7, 4, 0, 30)
    scheduler = Scheduler(
        partial(wrap_up, memory=memory), memory.request_rollup,
        open_session=memory.open_session, read_messages=memory.read_messages,
        day_start_hour=memory.day_start_hour, turn=threading.Lock(),
        clock=lambda: now[0])
    before = len(tasks(memory))
    yield memory, scheduler, before
    memory.close()


def test_with_the_rollups_requested_at_the_hour_too_the_week_is_planned_twice(
        monday):
    memory, scheduler, before = monday
    # As before this round: the wrap-up, then the rollups at once.
    assert scheduler._wrap_up_open(before=local(2026, 12, 7, 4, 0))
    scheduler.request_rollups()
    assert tasks(memory)[before:] == [("extract", "pending", False),
                                      ("pattern", "pending", False)]
    drain(memory, scheduler.request_rollups)
    # The week's first pattern step makes its call; the week's summary is
    # overtaken, with no call, by Sunday's day, which the consolidation
    # made due; and the step is queued and called again: seven calls.
    assert tasks(memory)[before:] == [
        ("extract", "done", True), ("pattern", "done", True),
        ("decide", "done", True), ("rollup_week", "done", False),
        ("decide_day", "done", False), ("rollup_day", "done", True),
        ("pattern", "done", True), ("rollup_week", "done", True),
        ("rollup_month", "done", True)]


def test_with_the_wrap_up_alone_at_the_hour_the_week_is_planned_once(monday):
    memory, scheduler, before = monday
    scheduler.at_day_start(local(2026, 12, 7, 4, 0))
    assert tasks(memory)[before:] == [("extract", "pending", False)]
    drain(memory, scheduler.request_rollups)
    # One pattern step, and every summary written once: six calls.
    assert tasks(memory)[before:] == [
        ("extract", "done", True), ("decide", "done", True),
        ("decide_day", "done", False), ("rollup_day", "done", True),
        ("pattern", "done", True), ("rollup_week", "done", True),
        ("rollup_month", "done", True)]
