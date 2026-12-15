"""The task queue, for every adapter: a task is queued pending with no
attempt and read back with its input parsed; the pending task taken next is
a consolidation's before any other; save_task writes the fields that change
and nothing else; and the lists, counts and refusals of the queue."""

from datetime import datetime, timedelta, timezone

import pytest

from mindpalace.errors import WriteRefusedError
from mindpalace.store.port import Counts, TaskRow

SGT = timezone(timedelta(hours=8))


def at(minute, second=0, millisecond=0):
    return datetime(2026, 12, 7, 12, minute, second, millisecond * 1000,
                    SGT)


def consolidation(unit, session):
    unit.add_message(session, at(0), "user", "Hello.", None, None)
    return unit.add_consolidation(session, at(1))


def saved(unit, id, **changes):
    task = unit.task(id)
    fields = {"state": task.state, "attempts": task.attempts,
              "output": task.output, "error": task.error,
              "reasons": task.reasons, "usage": task.usage,
              "started": task.started, "finished": task.finished} | changes
    unit.save_task(id, **fields)


def everything(store):
    with store.read() as unit:
        return unit.list_tasks(1000)


def refused(store, write, *values):
    before = everything(store)
    with pytest.raises(WriteRefusedError) as error:
        with store.write() as unit:
            write(unit)
    assert str(error.value)
    for value in values:
        assert str(value) not in str(error.value)
    assert everything(store) == before


def test_a_task_is_queued_pending_with_no_attempt_and_its_input_parsed(store):
    input = {"segment": [3, 4, 5], "note": "café ", "nested": {"a": None},
             "flag": True, "ratio": 0.25}
    with store.write() as unit:
        session = consolidation(unit, "s")
        parent = unit.add_task("extract", {}, at(2), None, session)
        id = unit.add_task("decide", input, at(3, 4, 567), parent, session)
    with store.read() as unit:
        assert unit.task(id) == TaskRow(
            id=id, kind="decide", state="pending", input=input, output=None,
            parent=parent, consolidation=session, attempts=0, error=None,
            reasons=None, usage=None, created=at(3, 4, 567), started=None,
            finished=None)


@pytest.mark.parametrize("input", [[], [1, "two"], "text", 7, None])
def test_any_json_value_is_an_input(store, input):
    with store.write() as unit:
        id = unit.add_task("rollup_day", input, at(0))
    with store.read() as unit:
        assert unit.task(id).input == input


def test_an_unknown_task_is_none(store):
    with store.read() as unit:
        assert unit.task(1) is None
        assert unit.task(999_999) is None


def test_ids_grow(store):
    with store.write() as unit:
        ids = [unit.add_task("rollup_day", {}, at(0)) for _ in range(4)]
    assert ids == sorted(ids) and len(set(ids)) == 4


def test_the_fields_that_change_are_written_and_read_back(store):
    with store.write() as unit:
        id = unit.add_task("extract", {"segment": [1]}, at(0))
        unit.save_task(
            id, state="failed", attempts=2,
            output={"episodes": [{"sentence": "Ada sang."}]},
            error="the output could not be stored: a rule (a_rule)",
            reasons=["episodes[0].time is missing", "say é \ud800"],
            usage={"input_tokens": 120, "output_tokens": 30},
            started=at(1, 2, 3), finished=at(4, 5, 6))
    with store.read() as unit:
        assert unit.task(id) == TaskRow(
            id=id, kind="extract", state="failed", input={"segment": [1]},
            output={"episodes": [{"sentence": "Ada sang."}]}, parent=None,
            consolidation=None, attempts=2,
            error="the output could not be stored: a rule (a_rule)",
            reasons=["episodes[0].time is missing", "say é \ud800"],
            usage={"input_tokens": 120, "output_tokens": 30},
            created=at(0), started=at(1, 2, 3), finished=at(4, 5, 6))


def test_saving_a_task_again_clears_what_it_is_given_as_none(store):
    with store.write() as unit:
        id = unit.add_task("extract", {}, at(0))
        saved(unit, id, state="pending", attempts=1, error="the host failed",
              reasons=["again"], usage={"n": 1}, started=at(1))
        saved(unit, id, attempts=0, error=None, reasons=None)
    with store.read() as unit:
        task = unit.task(id)
    assert (task.attempts, task.error, task.reasons, task.usage,
            task.started) == (0, None, None, {"n": 1}, at(1))


def test_saving_a_task_that_does_not_exist_is_refused(store):
    with store.write() as unit:
        unit.add_task("extract", {}, at(0))
    refused(store, lambda unit: unit.save_task(
        424_242, state="running", attempts=0, output=None, error=None,
        reasons=None, usage=None, started=at(1), finished=None), "424242")


def test_the_pending_task_taken_next_is_a_consolidations_before_any_other(
        store):
    with store.write() as unit:
        rollup = unit.add_task("rollup_day", {}, at(0))
        assert unit.next_pending().id == rollup
        session = consolidation(unit, "s")
        first = unit.add_task("extract", {}, at(1), None, session)
        second = unit.add_task("extract", {}, at(2), None, session)
        assert unit.next_pending().id == first
        saved(unit, first, state="running")
        assert unit.next_pending().id == second
        saved(unit, second, state="done")
        assert unit.next_pending().id == rollup
        saved(unit, rollup, state="failed")
        assert unit.next_pending() is None


def test_recovering_makes_the_running_task_pending_and_changes_nothing_else(
        store):
    with store.write() as unit:
        ids = [unit.add_task("extract", {}, at(0)) for _ in range(4)]
        for id, state in zip(ids, ("pending", "running", "failed", "done")):
            saved(unit, id, state=state, attempts=1, error="was here",
                  started=at(5))
        before = [unit.task(id) for id in ids]
        assert unit.recover_running() == 1
        after = [unit.task(id) for id in ids]
        assert unit.recover_running() == 0
    assert [task.state for task in after] == \
        ["pending", "pending", "failed", "done"]
    for old, new in zip(before, after):
        assert (old.attempts, old.error, old.started, old.input) == \
            (new.attempts, new.error, new.started, new.input)


def test_a_second_running_task_is_refused(store):
    with store.write() as unit:
        first = unit.add_task("extract", {}, at(0))
        second = unit.add_task("extract", {}, at(0))
        saved(unit, first, state="running", started=at(1))
    refused(store, lambda unit: saved(unit, second, state="running"))
    # The running task itself is saved again as it runs, and once it ends
    # another may run.
    with store.write() as unit:
        saved(unit, first, state="running", attempts=1)
        saved(unit, first, state="done", finished=at(2))
        saved(unit, second, state="running", started=at(3))
    with store.read() as unit:
        assert [task.id for task in unit.tasks_in(["running"])] == [second]


def test_the_list_of_tasks_is_newest_first_at_most_the_limit_of_one_state(
        store):
    with store.write() as unit:
        ids = [unit.add_task("extract", {}, at(0)) for _ in range(5)]
        saved(unit, ids[1], state="failed")
        saved(unit, ids[3], state="failed")
        assert [t.id for t in unit.list_tasks(10)] == ids[::-1]
        assert [t.id for t in unit.list_tasks(2)] == [ids[4], ids[3]]
        assert [t.id for t in unit.list_tasks(10, "failed")] == \
            [ids[3], ids[1]]
        assert [t.id for t in unit.list_tasks(1, "failed")] == [ids[3]]
        assert unit.list_tasks(10, "running") == ()
        assert unit.list_tasks(0) == ()


def test_the_tasks_in_states_and_of_kinds_come_by_id(store):
    with store.write() as unit:
        day = unit.add_task("rollup_day", {}, at(0))
        week = unit.add_task("rollup_week", {}, at(0))
        extract = unit.add_task("extract", {}, at(0))
        saved(unit, week, state="running")
        saved(unit, extract, state="failed")
        assert [t.id for t in unit.tasks_in(["pending", "running"])] == \
            [day, week]
        assert [t.id for t in unit.tasks_in(
            ("pending", "running", "failed"),
            ["rollup_week", "extract"])] == [week, extract]
        assert unit.tasks_in(["pending"], []) == ()
        assert unit.tasks_in([]) == ()
        assert unit.tasks_in(["done"]) == ()


def test_a_consolidations_task_ids_ascend(store):
    with store.write() as unit:
        first = consolidation(unit, "a")
        second = consolidation(unit, "b")
        a1 = unit.add_task("extract", {}, at(0), None, first)
        unit.add_task("extract", {}, at(0), None, second)
        a2 = unit.add_task("decide", {}, at(0), a1, first)
        unit.add_task("rollup_day", {}, at(0))
        assert unit.task_ids(first) == (a1, a2)
        assert unit.task_ids(999_999) == ()


def test_a_consolidations_counts(store):
    with store.write() as unit:
        session = consolidation(unit, "s")
        empty = consolidation(unit, "t")
        ids = [unit.add_task("extract", {}, at(0), None, session)
               for _ in range(6)]
        unit.add_task("rollup_day", {}, at(0))
        for id, state in zip(ids, ("done", "running", "failed", "pending",
                                   "failed", "done")):
            saved(unit, id, state=state)
        assert unit.consolidation_counts(session) == Counts(
            done=2, open=2, oldest_failed=ids[2])
        assert unit.consolidation_counts(empty) == Counts(0, 0, None)
        assert unit.consolidation_counts(999_999) is None


def test_a_task_belongs_to_its_parents_consolidation(store):
    with store.write() as unit:
        session = consolidation(unit, "s")
        other = consolidation(unit, "t")
        parent = unit.add_task("extract", {}, at(0), None, session)
        rollup = unit.add_task("rollup_week", {}, at(0))
        unit.add_task("rollup_month", {}, at(0), rollup)
    refused(store, lambda unit: unit.add_task(
        "decide", {}, at(1), parent, other))
    refused(store, lambda unit: unit.add_task("decide", {}, at(1), parent))
    refused(store, lambda unit: unit.add_task(
        "rollup_month", {}, at(1), rollup, session))


def test_a_task_names_a_parent_and_a_consolidation_that_exist(store):
    refused(store, lambda unit: unit.add_task(
        "decide", {}, at(1), None, 505_050), "505050")
    refused(store, lambda unit: unit.add_task(
        "decide", {}, at(1), 606_060), "606060")


def test_a_tasks_kind_is_not_empty(store):
    refused(store, lambda unit: unit.add_task("", {}, at(0)))


@pytest.mark.parametrize("changes, values", [
    ({"state": "waiting"}, ["waiting"]),
    ({"attempts": -3}, ["-3"]),
    ({"reasons": {"why": "Quillback"}}, ["Quillback"]),
    ({"usage": ["Ottoline"]}, ["Ottoline"]),
    ({"usage": 7}, []),
], ids=["state", "attempts", "reasons-not-a-list", "usage-a-list",
        "usage-a-number"])
def test_a_task_saved_out_of_its_rules_is_refused(store, changes, values):
    with store.write() as unit:
        id = unit.add_task("extract", {}, at(0))
    refused(store, lambda unit: saved(unit, id, **changes), *values)
