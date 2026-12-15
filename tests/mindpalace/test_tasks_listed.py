"""Carried. tasks: the memory's tasks, for the orchestrator to show and to
offer for retry."""

import pytest


def test_an_empty_memory_has_no_tasks(palace):
    assert palace.tasks() == []


@pytest.mark.parametrize("arguments, error", [
    ({"state": "finished"}, ValueError), ({"state": "Done"}, ValueError),
    ({"state": ""}, ValueError), ({"state": 1}, TypeError),
    ({"limit": 0}, ValueError), ({"limit": 1001}, ValueError),
    ({"limit": True}, TypeError), ({"limit": "5"}, TypeError),
])
def test_arguments_of_another_form_are_refused(palace, arguments, error):
    with pytest.raises(error):
        palace.tasks(**arguments)
