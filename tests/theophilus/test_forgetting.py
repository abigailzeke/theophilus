"""The Forgetting, against the fakes of the Memory and Files ports: an
attachment no message named within a day is forgotten, and a sent one's
file removed once its forgetting took, unless it is not known to wait for
its message still; and no other file under uploads/ is touched. And the
Scheduler, which calls it at start and at the start of each day, and
records it."""

import threading
from datetime import date, datetime, timedelta, timezone

import pytest

from fakes import FakeFiles, FakeLog, FakeMemory
from theophilus.adapters.inbound.scheduler import Scheduler
from theophilus.ports.memory import Attachment, MemoryUnavailable, Message
from theophilus.use_cases.forgetting import KEPT_FOR, forgetting

AT = datetime(2026, 12, 12, 9, 0, tzinfo=timezone(timedelta(hours=8)))
LATER = AT + KEPT_FOR + timedelta(seconds=1)


def sent(memory, files, id, time=AT, extension="txt"):
    """A sent file, stored and recorded at time, no message naming it."""
    path = files.store([b"Hi."], id, extension, date(2026, 12, 12))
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


def forget(memory, files, now=LATER, **given):
    return forgetting(memory=memory, files=files, clock=lambda: now, **given)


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
    assert forget(memory, files, now=AT + timedelta(days=90)) == 0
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


def test_only_what_is_known_to_wait_beyond_the_memorys_word_is_forgotten(
        memory, files):
    """An older memory holds as waiting what was sent since."""
    waits = sent(memory, files, "0123456789abcdef")
    unsure = sent(memory, files, "1123456789abcdef")
    unsure_too = presented(memory, files, "2123456789abcdef")
    asked = []
    assert forget(memory, files, waits=lambda id: asked.append(id) or
                  id == waits.id) == 1
    assert sorted(asked) == [waits.id, unsure.id, unsure_too.id]
    assert files.removed == [waits.path]
    for left in (unsure, unsure_too):
        assert memory.attachment(left.id) == left
        assert left.path in files.files


def test_a_file_that_a_message_was_to_carry_stays_whatever_the_memory_says(
        memory, files):
    old = sent(memory, files, "0123456789abcdef")
    files.keep(old.path)
    assert forget(memory, files) == 1
    assert files.removed == [] and old.path in files.files


def test_a_file_that_no_attachment_names_is_left(memory, files):
    # Left by a stop between a forgetting and its removal, put by hand, sent
    # in a conversation this memory knows nothing of, or being stored now.
    left = files.store([b"x"], "1123456789abcdef", "jpg", date(2026, 12, 11))
    loose = files.put("uploads/notes.txt", b"x", AT)
    files.unfinished.append("uploads/2026-12-11/.1123.part")
    assert forget(memory, files, now=AT + timedelta(days=90)) == 0
    assert files.removed == [] and {left, loose} <= set(files.files)
    assert files.unfinished


def test_what_a_port_raises_is_raised(memory, files):
    memory.close()
    with pytest.raises(MemoryUnavailable):
        forget(memory, files)


# The Scheduler.


class Forgets:
    """A forgetting that counts its calls, and gives counts in turn or
    raises."""

    def __init__(self, *given):
        self.given = list(given)
        self.calls = 0

    def __call__(self):
        self.calls += 1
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


def test_the_scheduler_forgets_at_start_and_each_day():
    forget = Forgets(3, 0)
    made, log = scheduler(forget)
    made.at_start()
    assert forget.calls == 1
    made.at_day_start()
    assert forget.calls == 2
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
    assert made.forget() == 0
    made.at_start()
