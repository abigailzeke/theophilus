"""Carried. The task queue: an empty queue, and an unknown id."""

import pytest

from mindpalace import MindPalaceError, NotFoundError


def test_an_empty_queue_has_no_next_task(palace):
    assert palace.next_task() is None


@pytest.mark.parametrize("call", [
    lambda palace: palace.complete_task(7, "{}"),
    lambda palace: palace.fail_task(7, "x"),
    lambda palace: palace.release_task(7, "x"),
    lambda palace: palace.retry_task(7),
    lambda palace: palace.consolidation(7),
], ids=["complete", "fail", "release", "retry", "consolidation"])
def test_an_unknown_id_is_not_found(palace, call):
    with pytest.raises(NotFoundError, match="^no (task|consolidation) has "
                       "the id 7$") as error:
        call(palace)
    assert isinstance(error.value, KeyError)
    assert isinstance(error.value, MindPalaceError)
