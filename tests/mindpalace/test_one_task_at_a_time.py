"""One task at a time runs in a memory, through the door: while a task is
running, next_task gives none, from any thread and from a second palace
opened on the same directory, so that nothing is written between a
prompt being built and its answer being checked and stored. The next task
is given once the running one is completed, refused, failed or released,
and again after recover_tasks."""

import json
import threading

import pytest
from session_fixtures import AGENT, USER, episode
from shared_support import at
from consolidation_runner import beside, section
from door_support import calls_to

from mindpalace import MindPalace, WriteRefusedError

# The first session's output, said in its one message.
FENWICK = {"new_entities": [{"name": "Fenwick", "aliases": [],
                             "index_line": "A town."}],
           "episodes": [episode("Jonah Price went to Fenwick.",
                                [2, "Fenwick"], 1)]}


@pytest.fixture
def two_waiting(palace):
    """Two sessions, each with its consolidation begun: two EXTRACTs
    pending, and none running."""
    palace.set_parties(AGENT, USER)
    palace.record_message("s-a", at(2026, 12, 7, 18), "user",
                          "I went to Fenwick.")
    palace.record_message("s-b", at(2026, 12, 8, 18), "user",
                          "Back in Fenwick again.")
    return [palace.begin_consolidation(session) for session in ("s-a", "s-b")]


def taken_at_once(palaces):
    """What next_task gives each palace, each asked from a thread of its
    own at the same moment."""
    start = threading.Barrier(len(palaces))
    given = [None] * len(palaces)

    def take(position, palace):
        start.wait(timeout=30)
        given[position] = palace.next_task()

    threads = [threading.Thread(target=take, args=(position, palace))
               for position, palace in enumerate(palaces)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    return given


def test_two_threads_taking_at_once_get_one_task_and_nothing(
        palace, two_waiting):
    given = taken_at_once([palace, palace])
    assert sorted(task is None for task in given) == [False, True]
    assert [row["state"] for row in palace.tasks()] == ["pending", "running"]


def test_a_second_palace_on_the_directory_gets_nothing_while_a_task_runs(
        palace, key, two_waiting):
    with MindPalace(palace.directory, key) as second:
        given = taken_at_once([palace, second])
        assert sorted(task is None for task in given) == [False, True]
        # Asked again, while the task still runs, neither gives one.
        assert second.next_task() is None
        assert palace.next_task() is None
        [running] = [task for task in given if task is not None]
        assert [row["id"] for row in second.tasks("running")] == [running.id]


def test_while_a_task_runs_the_store_is_not_asked_for_another(
        palace, two_waiting, monkeypatch):
    running = palace.next_task()
    asked = calls_to(monkeypatch, "next_pending")
    saved = calls_to(monkeypatch, "save_task")
    assert palace.next_task() is None
    assert (asked, saved) == ([], [])
    assert running is not None


@pytest.mark.parametrize("end", [
    "completed", "refused", "failed", "released"])
def test_the_next_task_is_given_once_the_running_one_ends(
        palace, two_waiting, end):
    first = palace.next_task()
    assert palace.next_task() is None
    if end == "completed":
        assert palace.complete_task(first.id, json.dumps(FENWICK)) is True
    elif end == "refused":
        assert palace.complete_task(first.id, '{"episodes": []}') is False
    elif end == "failed":
        palace.fail_task(first.id, "the call failed")
    else:
        palace.release_task(first.id, "stopping")
    second = palace.next_task()
    assert second is not None
    assert palace.next_task() is None


def test_after_recover_tasks_the_running_task_is_taken_again(
        palace, two_waiting):
    first = palace.next_task()
    assert palace.next_task() is None
    assert palace.recover_tasks() == 1
    again = palace.next_task()
    assert (again.id, again.attempt) == (first.id, 1)
    assert palace.next_task() is None


def test_while_an_extract_runs_a_second_worker_is_given_nothing(
        palace, two_waiting):
    # So that the entity index an EXTRACT's prompt showed is the one its
    # answer is checked and stored against.
    first = palace.next_task()
    assert first.kind == "extract"
    assert "Fenwick" not in section(first.prompt, "entity_index")
    assert taken_at_once([palace, palace]) == [None, None]
    assert palace.complete_task(first.id, json.dumps(FENWICK)) is True
    second = palace.next_task()
    assert second.kind == "extract"
    assert "[3] Fenwick — A town." in section(second.prompt, "entity_index")


def test_the_store_refuses_a_second_running_task_that_logic_never_asks_for(
        palace, key, two_waiting):
    # Logic gives none while a task runs, asking the store for nothing, as
    # above; the store's own rule stands behind it.
    running = palace.next_task()
    assert palace.next_task() is None
    with beside(palace, key) as unit:
        waiting = unit.next_pending()
        assert waiting.id != running.id
        with pytest.raises(WriteRefusedError,
                           match=r"^one task at a time is running "
                                 r"\(tasks_one_running\)$"):
            with unit.savepoint():
                unit.save_task(waiting.id, state="running", attempts=0,
                               output=None, error=None, reasons=None,
                               usage=None, started=None, finished=None)
    assert [row["id"] for row in palace.tasks("running")] == [running.id]
