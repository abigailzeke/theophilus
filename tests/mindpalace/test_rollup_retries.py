"""A rollup's task that has failed is made pending again by a request for
rollups on a later day than the one it failed on, by the hour a day
starts, and its chain goes on from it once it is stored. On the day it
failed it holds its period, so the requests the task runner makes each
time the queue runs empty do not try it again. A retried task counts
towards rollup_max_tasks as the tasks its chain still has for its period.
Everything runs through the door; no model is called."""

import json

from shared_support import at
from consolidation_runner import listed
from rollup_support import Said, clock, rollup_tasks, run, summaries, written

KINDS = ("day", "week", "month", "year")

# A day's summary over its limit of 1,000 characters, which its check
# refuses.
TOO_LONG = json.dumps({"summary": "Jonah Price sang at the depot. " * 40})


def sing(palace, *days, hour=12):
    """A row of no event on each day of December 2026, at the hour, written
    by one consolidation."""
    written(palace, *(Said(f"Jonah Price sang on 2026-12-{day:02d}.",
                           at(2026, 12, day, hour)) for day in days))


def refused_twice(palace, task):
    """A running task's output refused twice, so that it fails."""
    assert palace.complete_task(task.id, TOO_LONG) is False
    assert palace.next_task().id == task.id
    assert palace.complete_task(task.id, TOO_LONG) is False
    assert listed(palace, task.id)["state"] == "failed"


def failed_summary_of_the_7th(palace):
    """Monday 7 December's summary, requested on the 8th and refused twice.
    Gives its task."""
    sing(palace, 7)
    clock(palace, 2026, 12, 8, 12)
    assert palace.request_rollup("day") == 2
    task = palace.next_task()
    assert task.kind == "rollup_day"
    refused_twice(palace, task)
    return task


def test_a_failed_summary_is_tried_again_by_a_request_on_a_later_day(palace):
    task = failed_summary_of_the_7th(palace)
    clock(palace, 2026, 12, 9, 12)
    assert palace.request_rollup("day") == 1
    row = listed(palace, task.id)
    assert (row["state"], row["attempts"], row["finished"]) == (
        "pending", 0, None)
    # The same task, as retry_task leaves it: the reasons of the day it
    # failed are not in its prompt.
    again = palace.next_task()
    assert (again.id, again.attempt) == (task.id, 1)
    assert "over its limit" not in again.prompt
    assert palace._query("SELECT reasons FROM tasks WHERE id = ?",
                         (task.id,)) == [(None,)]
    assert palace.complete_task(again.id, json.dumps(
        {"summary": "Jonah Price sang."}))
    assert summaries(palace)[("day", "2026-12-07")] == (
        "Jonah Price sang.", False)
    # What waited on the day is queued again.
    clock(palace, 2027, 1, 5, 12)
    assert palace.request_rollup("month") == 3
    assert run(palace) == ["week:20261207", "month:202612"]


def test_a_failed_task_holds_its_period_for_the_rest_of_the_day(palace):
    task = failed_summary_of_the_7th(palace)
    clock(palace, 2026, 12, 9, 3, 59)
    for kind in KINDS:
        assert palace.request_rollup(kind) == 0
    assert listed(palace, task.id)["state"] == "failed"
    # The 9th starts at 04:00.
    clock(palace, 2026, 12, 9, 4, 0)
    assert palace.request_rollup("day") == 1


def test_a_task_that_fails_every_day_is_tried_once_each_day(palace):
    task = failed_summary_of_the_7th(palace)
    for day in (9, 10, 11):
        clock(palace, 2026, 12, day, 12)
        assert palace.request_rollup("day") == 1
        assert palace.next_task().id == task.id
        refused_twice(palace, task)
        # Failed again today: the next request leaves it alone.
        for kind in KINDS:
            assert palace.request_rollup(kind) == 0
        assert palace.next_task() is None
    assert len(rollup_tasks(palace)) == 1


def test_the_chain_above_a_retried_task_goes_on_once_it_is_stored(palace):
    sing(palace, 7, 8)
    clock(palace, 2026, 12, 14, 12)
    assert palace.request_rollup("week") == 6
    first = palace.next_task()
    assert palace.complete_task(first.id, json.dumps(
        {"summary": "Jonah Price sang."}))
    second = palace.next_task()
    assert second.kind == "rollup_day" and second.id != first.id
    refused_twice(palace, second)
    assert run(palace) == []
    assert palace.request_rollup("week") == 0
    clock(palace, 2026, 12, 15, 12)
    # The week waits on its day, which the request for the days made
    # pending again; the day's chain reaches the week, and the request
    # counts the week's pattern step and summary with the day's.
    assert palace.request_rollup("day") == 3
    assert palace.request_rollup("week") == 0
    assert run(palace) == ["day:20261208", "pattern week:20261207",
                           "week:20261207"]


def test_a_week_waits_on_a_day_its_own_request_tries_again(palace):
    sing(palace, 7, 8)
    clock(palace, 2026, 12, 14, 12)
    assert palace.request_rollup("day") == 4
    first = palace.next_task()
    refused_twice(palace, first)
    assert run(palace) == ["day:20261208"]
    clock(palace, 2026, 12, 15, 12)
    # The day's chain went up to the day alone, so the week is queued by a
    # later request, once the day is stored.
    assert palace.request_rollup("week") == 1
    assert run(palace) == ["day:20261207"]
    assert palace.request_rollup("week") == 2
    assert run(palace) == ["pattern week:20261207", "week:20261207"]


def test_a_failed_pass_counts_two_and_its_summary_follows_it(palace):
    written(palace, Said("Jonah Price sang at the depot.", at(2026, 12, 7, 9)),
            Said("Jonah Price sang at the market.", at(2026, 12, 7, 18)))
    clock(palace, 2026, 12, 8, 12)
    assert palace.request_rollup("day") == 2
    task = palace.next_task()
    assert task.kind == "decide_day"
    palace.fail_task(task.id, "the call timed out")
    assert palace.next_task().id == task.id
    palace.fail_task(task.id, "the call timed out again")
    assert palace.request_rollup("day") == 0
    clock(palace, 2026, 12, 9, 12)
    assert palace.request_rollup("day") == 2
    assert run(palace) == ["decide day:20261207", "day:20261207"]


def test_a_failed_pattern_step_is_tried_again_by_a_request_for_the_week(
        palace):
    sing(palace, 7, 9)
    clock(palace, 2026, 12, 14, 12)
    assert palace.request_rollup("day") == 4
    run(palace)
    assert palace.request_rollup("week") == 2
    task = palace.next_task()
    assert task.kind == "pattern"
    palace.fail_task(task.id, "the call timed out")
    assert palace.next_task().id == task.id
    palace.fail_task(task.id, "the call timed out again")
    clock(palace, 2026, 12, 15, 12)
    assert palace.request_rollup("day") == 0
    assert palace.request_rollup("week") == 2
    assert listed(palace, task.id)["state"] == "pending"
    assert run(palace) == ["pattern week:20261207", "week:20261207"]


def test_retried_tasks_count_towards_the_cap(palace):
    sing(palace, 7, 8, 9)
    clock(palace, 2026, 12, 10, 12)
    assert palace.request_rollup("day") == 6
    failed = []
    while (task := palace.next_task()) is not None:
        refused_twice(palace, task)
        failed.append(task.id)
    assert len(failed) == 3
    palace.set_settings({"rollup_max_tasks": 2})
    clock(palace, 2026, 12, 11, 12)
    # The oldest periods first, as the cap cuts any request.
    assert palace.request_rollup("day") == 2
    assert [listed(palace, id)["state"] for id in failed] == [
        "pending", "pending", "failed"]
    assert palace.request_rollup("day") == 1
    assert run(palace) == ["day:20261207", "day:20261208", "day:20261209"]
