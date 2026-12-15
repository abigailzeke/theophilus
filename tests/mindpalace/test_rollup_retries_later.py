"""A rollup's task that failed is tried again on another day than the one
it failed on, whatever the clock did, and a request counts what a retried
task's chain queues above it, within the cap. Everything runs through the
door; no model is called."""

import json

from shared_support import at
from consolidation_runner import listed
from rollup_support import Said, clock, run, written


TOO_LONG = json.dumps({"summary": "Jonah Price sang at the depot. " * 40})


def refused_twice(palace, task):
    assert palace.complete_task(task.id, TOO_LONG) is False
    assert palace.next_task().id == task.id
    assert palace.complete_task(task.id, TOO_LONG) is False
    assert listed(palace, task.id)["state"] == "failed"


def test_a_task_failed_under_a_clock_set_ahead_is_tried_again_once_corrected(
        palace):
    written(palace, Said("Jonah Price sang on 2026-12-07.",
                         at(2026, 12, 7, 12)))
    # The clock runs eleven days ahead when the day's summary fails.
    clock(palace, 2026, 12, 20, 12)
    assert palace.request_rollup("day") == 2
    task = palace.next_task()
    assert task.kind == "rollup_day"
    refused_twice(palace, task)
    # It is set right on the 9th: the 20th is not the request's day.
    clock(palace, 2026, 12, 9, 12)
    assert palace.request_rollup("day") == 1
    assert listed(palace, task.id)["state"] == "pending"


def test_a_task_failed_under_a_clock_set_ahead_and_again_once_corrected_waits(
        palace):
    written(palace, Said("Jonah Price sang on 2026-12-07.",
                         at(2026, 12, 7, 12)))
    clock(palace, 2026, 12, 20, 12)
    assert palace.request_rollup("day") == 2
    task = palace.next_task()
    refused_twice(palace, task)
    clock(palace, 2026, 12, 9, 12)
    assert palace.request_rollup("day") == 1
    assert palace.next_task().id == task.id
    refused_twice(palace, task)
    # Failed again, on the 9th: the requests the task runner makes each
    # time the queue runs empty leave it alone for the rest of the day.
    for kind in ("day", "week", "month", "year"):
        assert palace.request_rollup(kind) == 0
    assert palace.next_task() is None
    assert listed(palace, task.id)["state"] == "failed"
    clock(palace, 2026, 12, 10, 12)
    assert palace.request_rollup("day") == 1


def test_a_request_counts_what_a_retried_tasks_chain_queues_above_it(palace):
    written(palace, Said("Jonah Price sang on 2026-12-07.",
                         at(2026, 12, 7, 12)),
            Said("Jonah Price sang on 2026-12-08.",
                 at(2026, 12, 8, 12)))
    clock(palace, 2026, 12, 14, 12)
    assert palace.request_rollup("week") == 6
    first = palace.next_task()
    assert palace.complete_task(first.id, json.dumps(
        {"summary": "Jonah Price sang."}))
    second = palace.next_task()
    assert second.kind == "rollup_day"
    refused_twice(palace, second)
    palace.set_settings({"rollup_max_tasks": 2})
    clock(palace, 2026, 12, 15, 12)
    counted = palace.request_rollup("day")
    trace = run(palace)
    assert len(trace) <= counted, (counted, trace)


def failed_day_up_to_the_week(palace):
    """Monday 7 and Tuesday 8 December, requested up to their week on the
    14th; the 7th's summary is stored and the 8th's fails. Gives the 8th's
    task."""
    written(palace, Said("Jonah Price sang on 2026-12-07.",
                         at(2026, 12, 7, 12)),
            Said("Jonah Price sang on 2026-12-08.",
                 at(2026, 12, 8, 12)))
    clock(palace, 2026, 12, 14, 12)
    assert palace.request_rollup("week") == 6
    first = palace.next_task()
    assert palace.complete_task(first.id, json.dumps(
        {"summary": "Jonah Price sang."}))
    second = palace.next_task()
    refused_twice(palace, second)
    return second


def test_a_retried_chain_that_fits_the_cap_runs_as_it_is_counted(palace):
    failed_day_up_to_the_week(palace)
    palace.set_settings({"rollup_max_tasks": 3})
    clock(palace, 2026, 12, 15, 12)
    assert palace.request_rollup("day") == 3
    assert run(palace) == ["day:20261208", "pattern week:20261207",
                           "week:20261207"]


def test_a_retried_chain_longer_than_the_cap_waits_until_it_is_raised(
        palace):
    task = failed_day_up_to_the_week(palace)
    palace.set_settings({"rollup_max_tasks": 2})
    for day in (15, 16):
        clock(palace, 2026, 12, day, 12)
        assert palace.request_rollup("day") == 0
        assert listed(palace, task.id)["state"] == "failed"
    palace.set_settings({"rollup_max_tasks": None})
    assert palace.request_rollup("day") == 3


def test_two_retried_days_count_the_week_above_them_once(palace):
    written(palace, *(Said(f"Jonah Price sang on 2026-12-{day:02d}.",
                           at(2026, 12, day, 12)) for day in (7, 8)))
    clock(palace, 2026, 12, 14, 12)
    assert palace.request_rollup("week") == 6
    failed = []
    while (task := palace.next_task()) is not None:
        refused_twice(palace, task)
        failed.append(task.id)
    assert len(failed) == 2
    clock(palace, 2026, 12, 15, 12)
    counted = palace.request_rollup("day")
    trace = run(palace)
    assert (counted, trace) == (4, [
        "day:20261207", "day:20261208", "pattern week:20261207",
        "week:20261207"])
