"""The Forgetting, against the fakes of the Memory and Files ports: an
attachment no message named within a day is forgotten, and a sent one's
file removed once its forgetting took; at start, uploads/ swept of what
nothing names. And the Scheduler, which calls it at start, with the
sweep, and at the start of each day, and records it."""

import threading
from datetime import datetime, timedelta, timezone

import pytest

from fakes import FakeFiles, FakeLog, FakeMemory
from theophilus.adapters.inbound.scheduler import Scheduler
from theophilus.ports.memory import Attachment, MemoryUnavailable, Message
from theophilus.use_cases.forgetting import KEPT_FOR, forgetting

AT = datetime(2026, 12, 12, 9, 0, tzinfo=timezone(timedelta(hours=8)))
LATER = AT + KEPT_FOR + timedelta(seconds=1)


def sent(memory, files, id, time=AT, extension="txt"):
    """A sent file, stored and recorded at time, no message naming it."""
    path = files.put(f"uploads/2026-12-12/{id}.{extension}", b"Hi.", time)
    return memory.record_attachment(Attachment(
        id, "sent", path, f"notes.{extension}", "text/plain", 3, time))


def presented(memory, files, id, time=AT, turn="m-1"):
    path = files.put(f"outputs/{id}.md", b"# Plan", time)
    return memory.record_attachment(Attachment(
        id, "presented", path, "plan.md", "text/markdown", 6, time,
        turn=turn))


@pytest.fixture
def memory():
    return FakeMemory()


@pytest.fixture
def files():
    return FakeFiles()


def forget(memory, files, now=LATER, sweep=False):
    return forgetting(memory=memory, files=files, clock=lambda: now,
                      sweep=sweep)


def test_kept_for_a_day():
    assert KEPT_FOR == timedelta(hours=24)


def test_a_sent_file_no_message_named_in_a_day_is_forgotten_and_removed(
        memory, files):
    old = sent(memory, files, "0123456789abcdef")
    assert forget(memory, files) == 1
    assert memory.attachment(old.id) is None
    assert files.removed == [old.path] and files.files == {}


def test_a_presented_file_is_forgotten_and_its_file_left_to_the_agent(
        memory, files):
    old = presented(memory, files, "0123456789abcdef")
    assert forget(memory, files) == 1
    assert memory.attachment(old.id) is None
    assert files.removed == [] and old.path in files.files


def test_a_file_the_agent_presented_from_uploads_is_never_removed(memory,
                                                                files):
    # The agent may present her own file back: forgetting what it
    # presented leaves the file her message still names.
    hers = sent(memory, files, "0123456789abcdef", time=LATER)
    memory.record_message(Message("s-1", LATER, "user", "", "m-1",
                                  attachments=(hers,)))
    memory.record_attachment(Attachment(
        "1123456789abcdef", "presented", hers.path, hers.name, "text/plain",
        3, AT, turn="m-2"))
    assert forget(memory, files) == 1
    assert files.removed == [] and hers.path in files.files


def test_a_file_younger_than_a_day_is_kept(memory, files):
    young = sent(memory, files, "0123456789abcdef")
    assert forget(memory, files, now=AT + KEPT_FOR) == 0
    assert memory.attachment(young.id) == young and files.removed == []


def test_a_file_a_message_named_is_kept_however_old(memory, files):
    named = sent(memory, files, "0123456789abcdef")
    memory.record_message(Message("s-1", AT, "user", "", "m-1",
                                  attachments=(named,)))
    assert forget(memory, files, now=AT + timedelta(days=90),
                  sweep=True) == 0
    assert memory.attachment(named.id) == named and files.removed == []


class Named(FakeMemory):
    """The fake memory, where a message names an attachment between its
    being listed and its being forgotten, so the forgetting does not
    take."""

    def forget_attachment(self, id):
        self.record_message(Message("s-1", AT, "user", "", "m-1",
                                    attachments=(self.attachment(id),)))
        return super().forget_attachment(id)


def test_a_file_named_as_it_is_forgotten_is_never_removed(files):
    memory = Named()
    named = sent(memory, files, "0123456789abcdef")
    assert forget(memory, files) == 0
    assert files.removed == [] and named.path in files.files


def test_without_the_sweep_nothing_else_under_uploads_is_touched(memory,
                                                                files):
    loose = files.put("uploads/2026-12-11/1123456789abcdef.txt", b"x", AT)
    files.unfinished.append("uploads/2026-12-11/.1123.part")
    assert forget(memory, files) == 0
    assert loose in files.files and files.unfinished


def test_the_sweep_leaves_a_store_under_way_alone(memory, files):
    """It may come late, once the memory can be used, as files arrive."""
    files.unfinished.append("uploads/2026-12-12/.b.part")
    assert forget(memory, files, sweep=True) == 0
    assert files.unfinished == ["uploads/2026-12-12/.b.part"]


def test_the_sweep_removes_an_old_file_no_attachment_names(memory, files):
    # Left by a crash between a forgetting and its removal, put by hand, or
    # named by an attachment of another path.
    left = files.put("uploads/2026-12-11/1123456789abcdef.jpg", b"x", AT)
    loose = files.put("uploads/notes.txt", b"x", AT)
    other = memory.record_attachment(Attachment(
        "2123456789abcdef", "sent", "uploads/2026-12-12/2123456789abcdef.txt",
        "a.txt", "text/plain", 1, LATER))
    files.put(other.path, b"x", LATER)
    stray = files.put("uploads/2026-12-11/2123456789abcdef.jpg", b"x", AT)
    assert forget(memory, files, sweep=True) == 3
    assert sorted(files.removed) == sorted([left, loose, stray])
    assert other.path in files.files


def test_the_sweep_keeps_what_is_young_or_named_and_all_outside_uploads(
        memory, files):
    young = files.put("uploads/2026-12-13/1123456789abcdef.txt", b"x",
                      LATER - timedelta(hours=1))
    named = sent(memory, files, "0123456789abcdef", time=LATER)
    memory.record_message(Message("s-1", LATER, "user", "", "m-1",
                                  attachments=(named,)))
    files.put(named.path, b"x", AT)
    outside = files.put("outputs/plan.md", b"# Plan", AT)
    assert forget(memory, files, sweep=True) == 0
    assert {young, named.path, outside} <= set(files.files)


def test_forgetting_first_then_sweeping_removes_each_file_once(memory,
                                                               files):
    old = sent(memory, files, "0123456789abcdef")
    assert forget(memory, files, sweep=True) == 1
    assert files.removed == [old.path]


def test_what_a_port_raises_is_raised(memory, files):
    memory.close()
    with pytest.raises(MemoryUnavailable):
        forget(memory, files)


# The Scheduler.


class Forgets:
    """A forgetting that keeps each call, and gives counts in turn or
    raises."""

    def __init__(self, *given):
        self.given = list(given)
        self.calls = []

    def __call__(self, sweep=False):
        self.calls.append(sweep)
        given = self.given.pop(0) if self.given else 0
        if isinstance(given, Exception):
            raise given
        return given


def scheduler(forget, memory=None, now=LATER):
    memory = memory or FakeMemory()
    log = FakeLog()
    made = Scheduler(lambda session: None, lambda kind: 0,
                     open_session=memory.open_session,
                     read_messages=memory.read_messages,
                     day_start_hour=memory.day_start_hour,
                     turn=threading.Lock(), clock=lambda: now, log=log,
                     forget=forget)
    return made, log


def test_the_scheduler_forgets_and_sweeps_at_start_and_forgets_each_day():
    forget = Forgets(3, 0)
    made, log = scheduler(forget)
    made.at_start()
    made.at_day_start()
    assert forget.calls == [True, False]
    assert [(entry.name, entry.fields) for entry in log.entries
            if entry.name == "forgot"] == [("forgot", {"count": 3})]
    assert log.refused == []


def test_a_forgetting_that_fails_is_recorded_and_stops_nothing():
    memory = FakeMemory()
    memory.record_message(Message("s-1", AT, "user", "Good night."))
    forget = Forgets(MemoryUnavailable("closed"))
    made, log = scheduler(forget, memory)
    made.at_start()
    assert [entry.name for entry in log.entries] == [
        "forgetting_failed", "at_start", "rollups_requested"]
    assert log.entries[0].fields == {"error": "MemoryUnavailable"}
    assert log.entries[1].fields == {"wrapped": True}


def test_a_scheduler_given_no_forgetting_forgets_nothing():
    made = Scheduler(lambda session: None, lambda kind: 0,
                     open_session=lambda: None, read_messages=lambda n: (),
                     day_start_hour=lambda: 4, turn=threading.Lock())
    assert made.forget(sweep=True) == 0
    made.at_start()
