"""The Memory port's consolidation_state: the state of one session's
consolidation, in the memory's own words, which the API server gives with
the session before so that what the App says of it is what the memory says
(docs/mind-palace.md, 5.2, 6.1.1 and 8.4). One body of tests, run against
the fake memory and against the adapter for Mind Palace over a real memory
in a temporary directory, each task driven through the port's own
next_task, complete_task and fail_task; then what only Mind Palace's chain
of tasks can show; then its log entry."""

import json

import pytest

from fakes import FakeLog, FakeMemory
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


# Both memories.


def test_a_session_never_seen_has_no_consolidation(memory):
    assert memory.consolidation_state("s-1") is None


def test_a_session_not_wrapped_up_has_no_consolidation(memory):
    memory.record_message(said("s-1", "Good morning.", "m-1"))
    assert memory.consolidation_state("s-1") is None


def test_a_session_with_no_message_stays_without_one_at_its_wrap_up(memory):
    memory.begin_consolidation("s-1")
    assert memory.consolidation_state("s-1") is None


def test_a_session_wrapped_up_is_pending_while_its_task_waits_or_runs(
        memory):
    wrapped_up(memory)
    assert memory.consolidation_state("s-1") == "pending"
    task = memory.next_task()
    assert memory.consolidation_state("s-1") == "pending"
    # An attempt failed, with one left: pending again, and not failed.
    memory.fail_task(task.id, FAILED)
    assert memory.consolidation_state("s-1") == "pending"


def test_a_session_whose_task_failed_for_good_has_failed(memory):
    failed(memory)
    assert memory.consolidation_state("s-1") == "failed"
    assert [found.session for found in memory.failed_consolidations()] == \
        ["s-1"]


def test_a_session_whose_work_is_done_is_done(memory):
    wrapped_up(memory)
    assert memory.complete_task(memory.next_task().id, NOTHING_FOUND)
    assert memory.next_task() is None
    assert memory.consolidation_state("s-1") == "done"


def test_a_session_retried_is_pending_again(memory):
    failed(memory)
    assert memory.retry_consolidation("s-1") is True
    assert memory.consolidation_state("s-1") == "pending"


def test_each_session_has_its_own_state(memory):
    failed(memory, "s-1")
    memory.record_message(said("s-2", "And the hotel?", "s-2/m-1"))
    memory.begin_consolidation("s-2")
    assert memory.consolidation_state("s-1") == "failed"
    assert memory.consolidation_state("s-2") == "pending"
    memory.record_message(said("s-3", "Thank you.", "s-3/m-1"))
    assert memory.consolidation_state("s-3") is None


def test_reading_the_state_writes_nothing(memory):
    wrapped_up(memory)
    for _ in range(3):
        assert memory.consolidation_state("s-1") == "pending"
    task = memory.next_task()
    assert task is not None and task.attempt == 1


def test_a_session_id_not_of_the_form_is_refused(memory):
    for session in ("", "s" * 201, "s-\x00"):
        with pytest.raises(ValueError):
            memory.consolidation_state(session)
    with pytest.raises(TypeError):
        memory.consolidation_state(1)


def test_once_closed_it_is_unavailable(memory):
    wrapped_up(memory)
    memory.close()
    with pytest.raises(MemoryUnavailable):
        memory.consolidation_state("s-1")


# Mind Palace alone: a consolidation is a chain of tasks, and it is done
# only once every task of the chain is.


def test_a_chain_part_way_through_is_pending_and_not_done(palace_memory):
    wrapped_up(palace_memory)
    extract = palace_memory.next_task()
    episode = extract.schema["properties"]["episodes"]["items"]
    message = min(episode["properties"]["message"]["enum"])
    assert palace_memory.complete_task(extract.id, json.dumps({
        "new_entities": [{"name": "Wren", "aliases": [],
                          "index_line": "Ana's sister"}],
        "episodes": [{"sentence": "Wren is coming to Florence.",
                      "kind": "happening", "entities": ["Wren"],
                      "message": message, "when": None}]}))
    # Its first task is done, and the work that follows it is queued.
    assert palace_memory.consolidation_state("s-1") == "pending"
    assert palace_memory.next_task() is not None
    assert palace_memory.consolidation_state("s-1") == "pending"


def test_one_task_failed_and_another_pending_is_pending(palace_memory):
    seen = []
    updates_failed(palace_memory, between=lambda: seen.append(
        palace_memory.consolidation_state("s-1")))
    assert seen == ["pending"]
    assert palace_memory.consolidation_state("s-1") == "failed"


# Its log entry.


@pytest.mark.parametrize("arrange, fields", [
    (lambda memory: None, {"wrapped": False}),
    (wrapped_up, {"wrapped": True, "result": "pending"}),
    (failed, {"wrapped": True, "result": "failed"}),
])
def test_its_entry_says_whether_the_session_was_wrapped_up_and_its_state(
        arrange, fields):
    memory = FakeMemory()
    arrange(memory)
    log = FakeLog()
    proxy = Recorder(log).proxy(memory, "api_server", "memory")
    proxy.consolidation_state("s-1")
    [entry] = log.entries
    assert (entry.component, entry.name, entry.level) == \
        ("api_server", "memory.consolidation_state", "debug")
    assert dict(entry.fields) == fields
    assert entry.session == "s-1"
