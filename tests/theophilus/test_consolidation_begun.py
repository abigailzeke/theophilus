"""The Memory port's consolidation_begun: when one session's wrap-up began,
the time its consolidation began, which the API server gives with each
session on a page so that the App says when the session ended
(docs/theophilus.md, 5.1 and 5.3; docs/mind-palace.md, 5.2 and 6.1.1). One
body of tests, run against the fake memory and against the adapter for
Mind Palace over a real memory in a temporary directory, each task driven
through the port's own next_task, complete_task and fail_task; then what
only Mind Palace's chain of tasks and its listing can show; then its log
entry."""

import json
from datetime import datetime, timedelta, timezone

import pytest

import theophilus.adapters.outbound.mind_palace as adapter
from fakes import WRAPPED_UP_AT, FakeLog, FakeMemory
from test_failed_consolidations import (
    FAILED,
    NOTHING_FOUND,
    failed,
    fails_for_good,
    real,
    said,
    updates_failed,
    wrapped_up,
)
from theophilus.ports.memory import MemoryUnavailable
from theophilus.recording import Recorder

# A wrap-up at the hour a day starts, on 13 Dec 2026.
AT_FOUR = datetime(2026, 12, 13, 4, 0, 0, 250000,
                   tzinfo=timezone(timedelta(hours=8)))


@pytest.fixture(params=["fake", "mind palace"])
def memory(request, tmp_path):
    made = FakeMemory() if request.param == "fake" else \
        real(tmp_path / "memory")
    yield made
    made.close()


@pytest.fixture
def palace_memory(tmp_path):
    made = real(tmp_path / "memory")
    yield made
    made.close()


def clocked(memory, at):
    """Sets the memory's own clock, which stamps a wrap-up and each task,
    to give at, or each time at gives when it is a function."""
    clock = at if callable(at) else (lambda: at)
    if isinstance(memory, FakeMemory):
        memory.clock = clock
    else:
        memory._memory()._clock = clock


# Both memories.


def test_a_session_never_seen_has_no_time(memory):
    assert memory.consolidation_begun("s-1") is None


def test_a_session_not_wrapped_up_has_no_time(memory):
    memory.record_message(said("s-1", "Good morning.", "m-1"))
    assert memory.consolidation_begun("s-1") is None


def test_a_session_with_no_message_has_none_at_its_wrap_up(memory):
    memory.begin_consolidation("s-1")
    assert memory.consolidation_begun("s-1") is None


def test_a_session_wrapped_up_has_the_time_its_wrap_up_began(memory):
    clocked(memory, AT_FOUR)
    wrapped_up(memory)
    begun = memory.consolidation_begun("s-1")
    assert isinstance(begun, datetime) and begun.utcoffset() is not None
    # Kept to the millisecond, at its own offset.
    assert begun == AT_FOUR
    assert begun.utcoffset() == timedelta(hours=8)


def test_the_time_stays_while_pending_running_done(memory):
    clocked(memory, AT_FOUR)
    wrapped_up(memory)
    clocked(memory, AT_FOUR + timedelta(hours=3))
    seen = [memory.consolidation_begun("s-1")]
    task = memory.next_task()
    seen.append(memory.consolidation_begun("s-1"))
    memory.fail_task(task.id, FAILED)
    seen.append(memory.consolidation_begun("s-1"))
    assert memory.complete_task(memory.next_task().id, NOTHING_FOUND)
    assert memory.consolidation_state("s-1") == "done"
    seen.append(memory.consolidation_begun("s-1"))
    assert seen == [AT_FOUR] * 4


def test_a_failed_session_has_the_time_the_unsaved_sessions_give(memory):
    clocked(memory, AT_FOUR)
    failed(memory)
    [found] = memory.failed_consolidations()
    assert memory.consolidation_begun("s-1") == found.begun == AT_FOUR


def test_a_session_retried_keeps_its_time(memory):
    clocked(memory, AT_FOUR)
    failed(memory)
    clocked(memory, AT_FOUR + timedelta(days=1))
    assert memory.retry_consolidation("s-1") is True
    assert memory.consolidation_state("s-1") == "pending"
    assert memory.consolidation_begun("s-1") == AT_FOUR


def test_each_session_has_its_own_time(memory):
    clocked(memory, AT_FOUR)
    wrapped_up(memory, "s-1")
    later = AT_FOUR + timedelta(days=1, minutes=7)
    clocked(memory, later)
    memory.record_message(said("s-2", "And the hotel?", "s-2/m-1"))
    memory.begin_consolidation("s-2")
    memory.record_message(said("s-3", "Thank you.", "s-3/m-1"))
    assert [memory.consolidation_begun(session)
            for session in ("s-1", "s-2", "s-3")] == [AT_FOUR, later, None]


def test_reading_the_time_writes_nothing(memory):
    wrapped_up(memory)
    for _ in range(3):
        assert memory.consolidation_begun("s-1") is not None
    task = memory.next_task()
    assert task is not None and task.attempt == 1
    assert memory.consolidation_state("s-1") == "pending"


def test_a_session_id_not_of_the_form_is_refused(memory):
    for session in ("", "s" * 201, "s-\x00"):
        with pytest.raises(ValueError):
            memory.consolidation_begun(session)
    with pytest.raises(TypeError):
        memory.consolidation_begun(1)


def test_once_closed_it_is_unavailable(memory):
    wrapped_up(memory)
    memory.close()
    with pytest.raises(MemoryUnavailable):
        memory.consolidation_begun("s-1")


# Mind Palace alone: the time is the consolidation's own, read from its
# first task, and never a later task's.


def test_it_is_the_consolidations_own_begun(palace_memory):
    palace = palace_memory._memory()
    clocked(palace_memory, AT_FOUR)
    wrapped_up(palace_memory)
    [(held,)] = palace._query("SELECT begun FROM consolidations")
    assert palace_memory.consolidation_begun("s-1") == \
        datetime.fromisoformat(held) == AT_FOUR


def test_a_chain_part_way_through_gives_when_it_began(palace_memory):
    # Each step stamped a minute after the one before, so that every task
    # after the first was created later than the wrap-up.
    minutes = iter(AT_FOUR + timedelta(minutes=minute)
                   for minute in range(99))
    clocked(palace_memory, lambda: next(minutes))
    updates = updates_failed(palace_memory)
    palace = palace_memory._memory()
    [(held,)] = palace._query("SELECT begun FROM consolidations")
    began = datetime.fromisoformat(held)
    created = sorted(task["created"] for task in palace.tasks())
    assert len(created) == 4 and created[0] == began < created[1]
    assert palace_memory.consolidation_state("s-1") == "failed"
    assert palace_memory.consolidation_begun("s-1") == began
    assert palace_memory.retry_consolidation("s-1") is True
    assert palace_memory.consolidation_begun("s-1") == began
    assert len(updates) == 2


def test_with_another_wrap_up_between_its_tasks_the_time_is_its_own(
        palace_memory):
    # A second session wrapped up while the first one's chain is still
    # queued, so that the listing holds their tasks in turn.
    minutes = iter(AT_FOUR + timedelta(minutes=minute)
                   for minute in range(99))
    clocked(palace_memory, lambda: next(minutes))
    wrapped_up(palace_memory, "s-1")
    palace_memory.record_message(said("s-2", "And the hotel?", "s-2/m-1"))
    palace_memory.begin_consolidation("s-2")
    assert palace_memory.complete_task(palace_memory.next_task().id,
                                       NOTHING_FOUND)
    palace = palace_memory._memory()
    began = {session: datetime.fromisoformat(held) for session, held in
             palace._query("SELECT session, begun FROM consolidations")}
    assert began["s-1"] < began["s-2"]
    assert palace_memory.consolidation_begun("s-1") == began["s-1"]
    assert palace_memory.consolidation_begun("s-2") == began["s-2"]


@pytest.mark.parametrize("limit", [1, 2])
def test_a_consolidation_the_listing_does_not_reach_whole_has_no_time(
        palace_memory, monkeypatch, limit):
    # Its first task older than the newest the listing gives: no time,
    # rather than a later task's.
    minutes = iter(AT_FOUR + timedelta(minutes=minute)
                   for minute in range(99))
    clocked(palace_memory, lambda: next(minutes))
    updates_failed(palace_memory)
    [(held,)] = palace_memory._memory()._query(
        "SELECT begun FROM consolidations")
    monkeypatch.setattr(adapter, "TASK_LIMIT", limit)
    assert palace_memory.consolidation_begun("s-1") is None
    # The unsaved sessions' own time, by contrast, is a later task's here.
    [found] = palace_memory.failed_consolidations()
    assert found.begun > datetime.fromisoformat(held)


def test_a_consolidation_the_listing_reaches_whole_has_its_time(
        palace_memory, monkeypatch):
    clocked(palace_memory, AT_FOUR)
    wrapped_up(palace_memory, "s-1")
    assert palace_memory.complete_task(palace_memory.next_task().id,
                                       NOTHING_FOUND)
    later = AT_FOUR + timedelta(hours=1)
    clocked(palace_memory, later)
    palace_memory.record_message(said("s-2", "And the hotel?", "s-2/m-1"))
    palace_memory.begin_consolidation("s-2")
    # The newest task alone: the second session's whole, the first's not.
    monkeypatch.setattr(adapter, "TASK_LIMIT", 1)
    assert palace_memory.consolidation_begun("s-2") == later
    assert palace_memory.consolidation_begun("s-1") is None


def test_a_chain_moved_on_between_its_readings_is_read_again(palace_memory):
    clocked(palace_memory, AT_FOUR)
    wrapped_up(palace_memory)
    palace = palace_memory._memory()
    listing = palace.tasks
    listed = []

    def moved_on(*arguments, **keywords):
        # The Worker takes the task and its answer is stored between the
        # first reading of the counts and the second.
        found = listing(*arguments, **keywords)
        if not listed:
            assert palace_memory.complete_task(palace_memory.next_task().id,
                                               NOTHING_FOUND)
        listed.append(len(found))
        return found

    palace.tasks = moved_on
    assert palace_memory.consolidation_begun("s-1") == AT_FOUR
    assert len(listed) == 2


def test_a_chain_that_never_holds_still_gives_no_time(palace_memory,
                                                      monkeypatch):
    clocked(palace_memory, AT_FOUR)
    wrapped_up(palace_memory)
    palace = palace_memory._memory()
    counts = iter(range(99))
    reading = palace.consolidation

    def changing(id):
        found = dict(reading(id))
        found["tasks_done"] += next(counts)
        return found

    palace.consolidation = changing
    assert palace_memory.consolidation_begun("s-1") is None
    assert next(counts) == 2 * adapter.BEGUN_TRIES


def test_the_same_session_read_twice_writes_nothing_over_mind_palace(
        palace_memory):
    wrapped_up(palace_memory)
    palace = palace_memory._memory()
    before = palace.tasks()
    palace_memory.consolidation_begun("s-1")
    palace_memory.consolidation_begun("s-1")
    assert palace.tasks() == before


# Its log entry.


@pytest.mark.parametrize("arrange, fields", [
    (lambda memory: None, {"present": False}),
    (wrapped_up, {"present": True}),
    (failed, {"present": True}),
])
def test_its_entry_says_whether_a_time_was_found(arrange, fields):
    memory = FakeMemory()
    arrange(memory)
    log = FakeLog()
    proxy = Recorder(log).proxy(memory, "api_server", "memory")
    assert proxy.consolidation_begun("s-1") == \
        (None if fields == {"present": False} else WRAPPED_UP_AT)
    [entry] = log.entries
    assert (entry.component, entry.name, entry.level) == \
        ("api_server", "memory.consolidation_begun", "debug")
    assert dict(entry.fields) == fields
    assert entry.session == "s-1"


def test_its_entry_holds_no_time_and_no_name():
    memory = FakeMemory()
    wrapped_up(memory)
    log = FakeLog()
    Recorder(log).proxy(memory, "api_server", "memory").consolidation_begun(
        "s-1")
    [entry] = log.entries
    held = json.dumps([list(entry.fields), entry.name, entry.session])
    assert "2026" not in held and "Lark" not in held and "Ana" not in held
