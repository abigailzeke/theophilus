"""begin_consolidation through the door: a session's consolidation recorded
and its first segment's EXTRACT queued, in one transaction; the same id,
queuing nothing, on every later call; None for a session with no
message; and a session's own consolidation, apart from every other."""

import json

import pytest
from shared_support import at
from consolidation_runner import listed, task_input

from mindpalace import WriteRefusedError
from mindpalace.logic import kinds as registry

NOW = at(2026, 12, 7, 23, 30)

NOTHING = '{"new_entities": [], "episodes": []}'


def everything(palace):
    return [palace._query(f"SELECT * FROM {table}")
            for table in ("messages", "consolidations", "tasks", "settings")]


@pytest.fixture
def session(palace):
    palace._clock = lambda: NOW
    palace.set_parties("Quill", "Jonah Price")
    palace.record_message("s-1", at(2026, 12, 7, 18), "user", "Hello.")
    palace.record_message("s-1", at(2026, 12, 7, 18, 1), "agent", "Hi.")
    return "s-1"


def test_a_session_with_messages_begins_its_consolidation_at_the_clock(
        palace, session):
    consolidation = palace.begin_consolidation(session)
    assert isinstance(consolidation, int)
    assert palace._query("SELECT id, session, begun FROM consolidations") == [
        (consolidation, "s-1", "2026-12-07T23:30:00.000+08:00")]


def test_its_first_task_is_its_first_segments_extract(palace, session):
    consolidation = palace.begin_consolidation(session)
    [task] = palace.tasks()
    assert (task["kind"], task["state"], task["consolidation"],
            task["created"], task["attempts"]) == (
        "extract", "pending", consolidation, NOW, 0)
    assert task_input(palace, task["id"]) == (
        "extract", {"segment": 1, "segments": [[1, 2]]})
    assert palace._query("SELECT parent FROM tasks") == [(None,)]
    assert palace.consolidation(consolidation) == {
        "state": "pending", "failed_task": None, "tasks_done": 0,
        "tasks_pending": 1}


def test_a_second_call_gives_the_same_id_and_queues_nothing(
        palace, session):
    first = palace.begin_consolidation(session)
    before = everything(palace)
    for _ in range(2):
        assert palace.begin_consolidation(session) == first
    assert everything(palace) == before
    # Nor once its task has run, and the consolidation is done.
    task = palace.next_task()
    palace.complete_task(task.id, NOTHING)
    before = everything(palace)
    assert palace.begin_consolidation(session) == first
    assert everything(palace) == before
    assert palace.consolidation(first)["state"] == "done"


def test_a_session_with_no_message_has_no_consolidation(palace, session):
    before = everything(palace)
    assert palace.begin_consolidation("s-2") is None
    assert everything(palace) == before
    # It still takes messages, and is begun once it holds one.
    assert palace.record_message("s-2", at(2026, 12, 8), "user",
                                 "Hi.").created
    assert palace.begin_consolidation("s-2") is not None


def test_a_message_of_another_session_begins_nothing_of_its_own(
        palace, session):
    palace.record_message("s-2", at(2026, 12, 8), "user", "Next.")
    first = palace.begin_consolidation("s-1")
    assert palace.record_message("s-2", at(2026, 12, 8, 13), "user",
                                 "Still here.").created
    second = palace.begin_consolidation("s-2")
    assert second != first
    inputs = [task_input(palace, task["id"])[1]["segments"]
              for task in reversed(palace.tasks())]
    assert inputs == [[[1, 2]], [[3, 4]]]
    assert [listed(palace, task["id"])["consolidation"]
            for task in reversed(palace.tasks())] == [first, second]


def test_a_consolidation_and_its_first_task_are_one_transaction(
        palace, session, monkeypatch):
    # With no kind to queue its first task, the consolidation is refused
    # whole: no row says it has begun, and the session takes messages.
    monkeypatch.setattr(registry, "KINDS", {})
    before = everything(palace)
    with pytest.raises(ValueError, match="no kind of task is registered as "
                       "'extract'"):
        palace.begin_consolidation(session)
    assert everything(palace) == before
    assert palace.record_message(session, at(2026, 12, 7, 18, 2), "user",
                                 "One more.").created
    monkeypatch.undo()
    consolidation = palace.begin_consolidation(session)
    assert task_input(palace, palace.tasks()[0]["id"])[1] == {
        "segment": 1, "segments": [[1, 2, 3]]}
    assert palace.consolidation(consolidation)["tasks_pending"] == 1


def test_a_begun_session_takes_no_more_messages_but_one_sent_again(
        palace, session):
    palace.record_message(session, at(2026, 12, 7, 18, 2), "user", "Bye.",
                          conversation_id="m-3")
    palace.begin_consolidation(session)
    with pytest.raises(WriteRefusedError, match="takes no more messages"):
        palace.record_message(session, at(2026, 12, 7, 18, 3), "user",
                              "Wait.")
    assert palace.record_message(session, at(2026, 12, 7, 18, 2), "user",
                                 "Bye.", conversation_id="m-3"
                                 ).created is False
    assert [json.loads(input)["segments"] for (input,) in palace._query(
        "SELECT input FROM tasks")] == [[[1, 2, 3]]]
