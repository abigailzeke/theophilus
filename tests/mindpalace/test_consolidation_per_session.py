"""Carried. begin_consolidation and consolidation: each session has a
consolidation of its own, a session of another form is refused, and a
consolidation with no task left to run is done."""

import pytest
from shared_support import at


@pytest.fixture
def session(palace):
    palace.record_message("s-1", at(2026, 12, 4, 9), "user", "Hello.")
    palace.record_message("s-1", at(2026, 12, 4, 9, 1), "agent", "Hi.")
    return "s-1"


def test_each_session_has_its_own_consolidation(palace, session):
    palace.record_message("s-2", at(2026, 12, 5), "user", "Next.")
    first = palace.begin_consolidation("s-1")
    second = palace.begin_consolidation("s-2")
    assert first != second
    assert palace.begin_consolidation("s-1") == first


@pytest.mark.parametrize("session, error", [
    ("", ValueError), ("s" * 201, ValueError), ("s-\x001", ValueError),
    (7, TypeError)])
def test_a_session_of_another_form_is_refused(palace, session, error):
    with pytest.raises(error):
        palace.begin_consolidation(session)


def state(palace, consolidation):
    return palace.consolidation(consolidation)


def test_a_consolidation_with_no_task_left_to_run_is_done(palace, session):
    # Carried with its one task run: begun, a consolidation always queues
    # the EXTRACT of its first segment, which here finds nothing worth an
    # episode, so that nothing follows it.
    palace.set_parties("Quill", "Jonah Price")
    consolidation = palace.begin_consolidation(session)
    task = palace.next_task()
    palace.complete_task(task.id, '{"new_entities": [], "episodes": []}')
    assert state(palace, consolidation) == {
        "state": "done", "failed_task": None, "tasks_done": 1,
        "tasks_pending": 0}
