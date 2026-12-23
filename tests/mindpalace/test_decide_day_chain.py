"""The day's pass in the chain of rollups, through the door: a request
queues it in its day's place, and it queues the UPDATEs of the profiles
its further events changed and then the day's summary; how each of its
three ends leaves the day, stored, with nothing to act on and failed; and
what follows. The day is day_pass_support.py's, or rows written by a
consolidation; no model is called.

    request ─▶ pass ─┬▶ UPDATE …
                     └▶ the day's summary ─▶ week"""

import json

import pytest
from session_fixtures import at as cet
from shared_support import at
from consolidation_runner import listed, resolve, section, task_input
from day_pass_support import (
    DAY,
    FOUND,
    NEXT_WEEK,
    SUMMARY,
    UPDATES,
    pass_running,
    the_day,
)
from rollup_support import (
    Dated,
    Said,
    begun,
    clock,
    held_back,
    joined,
    passes,
    pending,
    rollup_tasks,
    run,
    summaries,
    written,
)

from mindpalace import MindPalace
from mindpalace.logic import decide_day

NOTHING = '{"events": [], "joins": []}'


def sent(palace, value):
    return json.dumps(resolve(palace, None, value), ensure_ascii=False)


def rows_of(prompt):
    """The rows a day's summary is given, each by its kind and its
    text."""
    given = section(prompt, "rows")
    return [(block.split('"')[1], block.split("\n")[1])
            for block in given.split("\n\n")]


# Queued, and what it queues.

def test_a_due_day_is_queued_as_its_pass_which_queues_its_summary(palace):
    the_day(palace)
    assert palace.request_rollup("day") == 2
    [day_pass] = passes(palace)
    assert (day_pass["state"], day_pass["consolidation"]) == ("pending",
                                                               None)
    assert task_input(palace, day_pass["id"])[1] == {"period": DAY,
                                                     "up_to": "day"}
    assert rollup_tasks(palace) == []
    task = palace.next_task()
    assert task.id == day_pass["id"] and task.kind == "decide_day"
    assert palace.complete_task(task.id, NOTHING)
    [summary] = rollup_tasks(palace)
    assert summary["state"] == "pending"
    # Its input is the pass's, with the rows the pass read.
    assert task_input(palace, summary["id"]) == (
        "rollup_day", {"period": DAY, "up_to": "day", "read": {
            "episodes": [1, 3, 4, 5, 6, 7], "events": [1]}})
    assert palace._query("SELECT parent FROM tasks WHERE id = ?",
                         (summary["id"],)) == [(task.id,)]
    assert run(palace, {DAY: SUMMARY}) == [DAY]


def test_a_second_request_while_the_pass_holds_its_day_queues_nothing(
        palace):
    the_day(palace)
    assert palace.request_rollup("day") == 2
    assert palace.request_rollup("day") == 0
    task = palace.next_task()
    assert palace.request_rollup("day") == 0
    palace.fail_task(task.id, "the provider timed out")
    assert palace.request_rollup("day") == 0
    assert palace.next_task().id == task.id
    palace.fail_task(task.id, "the provider timed out again")
    assert listed(palace, task.id)["state"] == "failed"
    assert palace.request_rollup("day") == 0
    assert len(passes(palace)) == 1 and rollup_tasks(palace) == []


def test_the_updates_it_queues_run_before_the_summary_in_no_consolidation(
        palace):
    the_day(palace)
    task = pass_running(palace)
    assert palace.complete_task(task.id, sent(palace, FOUND))
    prompts = {}
    assert run(palace, {DAY: SUMMARY}, prompts, updates=UPDATES) == [
        "update Jonah Price", "update Jonah Price & Ada Lind", DAY]
    assert {(row["kind"], row["consolidation"]) for row in
            palace.tasks(limit=1000) if row["id"] >= task.id} == {
        ("decide_day", None), ("update", None), ("rollup_day", None)}
    assert palace._query("SELECT profile_through, profile_task FROM entities "
                         "WHERE id = 2") == [(2, task.id + 1)]
    assert palace._query("SELECT profile_through FROM relationships "
                         "WHERE id = 2") == [(3,)]
    # The day's summary is given the further events, and not the episodes
    # they joined, nor the fee, which joined the entry.
    assert rows_of(prompts[DAY]) == [
        ("event", "Jonah Price has entered the Fenwick 10k on 7 March 2027."),
        ("episode", "Quill told Jonah Price that a knee that hurts on a run "
                    "should be rested."),
        ("event", "Jonah Price's left knee hurt on his morning run, and "
                  "again on the stairs at the depot."),
        ("event", "Ada Lind ran with Jonah Price on his morning run, and "
                  "again after work.")]
    assert summaries(palace)[("day", "2026-12-14")] == (
        SUMMARY["summary"], False)


def test_an_update_that_fails_holds_the_summary_and_the_week_back_from_nothing(
        palace):
    the_day(palace)
    palace._clock = lambda: NEXT_WEEK
    assert palace.request_rollup("week") == 4
    task = palace.next_task()
    assert palace.complete_task(task.id, sent(palace, FOUND))
    user = palace.next_task()
    assert task_input(palace, user.id)[1] == {"entity": 2, "through": 2}
    for _ in range(2):
        assert palace.complete_task(user.id, '{"facts": []}') is False
        if listed(palace, user.id)["state"] == "pending":
            assert palace.next_task().id == user.id
    assert listed(palace, user.id)["state"] == "failed"
    assert run(palace, {DAY: SUMMARY}, updates=UPDATES) == [
        "update Jonah Price & Ada Lind", DAY, "week:20261214"]
    # Retried, it takes in its event.
    palace.retry_task(user.id)
    assert run(palace, updates=UPDATES) == ["update Jonah Price"]
    assert palace._query("SELECT profile_through FROM entities "
                         "WHERE id = 2") == [(2,)]


# Its three ends.

def test_a_day_with_one_episode_and_no_event_is_passed_with_no_call(palace):
    written(palace, Said("Jonah Price sang.", at(2026, 12, 14, 9)))
    clock(palace, 2026, 12, 15, 12)
    assert palace.request_rollup("day") == 2
    task = palace.next_task()
    assert task.kind == "rollup_day"
    [day_pass] = passes(palace)
    assert (day_pass["state"], day_pass["attempts"], day_pass["started"],
            day_pass["error"]) == ("done", 0, None, None)
    assert palace._query("SELECT output FROM tasks WHERE id = ?",
                         (day_pass["id"],)) == [(None,)]
    assert task_input(palace, task.id)[1] == {
        "period": "day:20261214", "up_to": "day",
        "read": {"episodes": [1], "events": []}}


def test_a_day_whose_episodes_all_joined_an_event_is_passed_with_no_call(
        palace):
    written(palace,
            Said("Jonah Price packed the van.", at(2026, 12, 14, 8)),
            Said("Jonah Price drove to York.", at(2026, 12, 14, 9)),
            Said("Jonah Price signed the lease.", at(2026, 12, 14, 10)),
            events=[joined("Jonah Price moved to York.",
                           "Jonah Price packed the van.",
                           "Jonah Price drove to York."),
                    joined("Jonah Price signed a lease in York.",
                           "Jonah Price signed the lease.")])
    clock(palace, 2026, 12, 15, 12)
    assert palace.request_rollup("day") == 2
    assert palace.next_task().kind == "rollup_day"
    assert [row["state"] for row in passes(palace)] == ["done"]


def test_a_day_with_one_episode_and_an_event_is_read(palace):
    written(palace,
            Said("Jonah Price packed the van.", at(2026, 12, 14, 8)),
            Said("Jonah Price drove to York.", at(2026, 12, 14, 9)),
            Said("Jonah Price waved to Marta.", at(2026, 12, 14, 10)),
            events=[joined("Jonah Price moved to York.",
                           "Jonah Price packed the van.",
                           "Jonah Price drove to York.")])
    clock(palace, 2026, 12, 15, 12)
    assert palace.request_rollup("day") == 2
    assert palace.next_task().kind == "decide_day"


def test_a_pass_whose_day_holds_nothing_now_still_queues_its_summary(
        palace):
    # Sunday's one row joins an event of the Monday after once Sunday's
    # pass is queued: the pass finds nothing, its summary is done with no
    # call, and the week follows it as it would a stored summary.
    decide = held_back(
        palace, Said("Jonah Price sang.", at(2026, 12, 7, 12)),
        Said("Jonah Price packed the van.", at(2026, 12, 13, 20)),
        Said("Jonah Price drove to York.", at(2026, 12, 14, 9)),
        events=[joined("Jonah Price moved to York.",
                       "Jonah Price packed the van.",
                       "Jonah Price drove to York.")])
    clock(palace, 2026, 12, 21, 12)
    assert palace.request_rollup("week") == 10
    palace.retry_task(decide)
    assert run(palace) == ["decide 1", "update Jonah Price", "day:20261207",
                           "day:20261214", "pattern week:20261207",
                           "week:20261207", "week:20261214"]
    [_, sunday, _] = passes(palace)
    assert task_input(palace, sunday["id"])[1]["period"] == "day:20261213"
    assert sunday["state"] == "done"
    [_, sunday_summary, _] = rollup_tasks(palace, "rollup_day")
    assert (sunday_summary["state"], sunday_summary["started"]) == ("done",
                                                                    None)
    assert ("day", "2026-12-13") not in summaries(palace)


def test_a_pass_refused_twice_holds_its_day_and_what_waits_on_it(palace):
    the_day(palace)
    palace._clock = lambda: NEXT_WEEK
    assert palace.request_rollup("week") == 4
    task = palace.next_task()
    assert palace.complete_task(task.id, '{"events": []}') is False
    assert palace.next_task().id == task.id
    assert palace.complete_task(task.id, '{"events": []}') is False
    row = listed(palace, task.id)
    assert (row["state"], row["attempts"]) == ("failed", 2)
    # No summary is queued, and the day and its week are held: a request
    # queues nothing until retry_task, which resumes the chain from it.
    assert palace.next_task() is None
    assert rollup_tasks(palace) == []
    for kind in ("day", "week"):
        assert palace.request_rollup(kind) == 0
    palace.retry_task(task.id)
    assert pending(palace) == [DAY]
    assert run(palace, {DAY: SUMMARY}) == [f"decide {DAY}", DAY,
                                           "week:20261214"]


def test_a_fault_in_the_passs_own_code_fails_it_and_holds_its_day(
        palace, monkeypatch):
    the_day(palace)
    assert palace.request_rollup("day") == 2

    def fails(*arguments):
        raise RuntimeError("Jonah Price's day")

    monkeypatch.setattr(decide_day, "period_in_words", fails)
    assert palace.next_task() is None
    [failed] = palace.tasks(state="failed")
    assert (failed["kind"], failed["error"], failed["attempts"]) == (
        "decide_day", "the prompt could not be built: RuntimeError", 0)
    assert palace.request_rollup("day") == 0
    monkeypatch.undo()
    palace.retry_task(failed["id"])
    assert run(palace, {DAY: SUMMARY}) == [f"decide {DAY}", DAY]


# A row its pass did not read.

def two_on_monday(palace):
    """Monday 14 December's two episodes, its day requested, and its pass
    answered with nothing found, so that its summary is queued and waits.
    Gives the summary's task."""
    written(palace,
            Said("Jonah Price's left knee hurt on his morning run.",
                 at(2026, 12, 14, 7, 40)),
            Said("Jonah Price swam in the lido.", at(2026, 12, 14, 18)))
    clock(palace, 2026, 12, 15, 12)
    assert palace.request_rollup("day") == 2
    task = palace.next_task()
    assert task.kind == "decide_day"
    assert palace.complete_task(task.id, NOTHING)
    [summary] = rollup_tasks(palace)
    return summary["id"]


KNEE_AGAIN = Dated("Jonah Price's left knee hurt on the stairs at the depot.",
                   "2026-12-14", told=at(2026, 12, 15, 9))


def overtaken_and_read_again(palace, summary):
    """The day's summary was overtaken, done with nothing stored, and the
    next request reads the day again, all three of its episodes, before
    its summary is written."""
    row = listed(palace, summary)
    assert (row["state"], row["attempts"], row["error"]) == (
        "done", 0, "day:20261214 was overtaken by a later write: its rows are "
        "no longer those its pass read; a later request reads the day again "
        "first, and summarises it after")
    assert summaries(palace) == {}
    assert palace.request_rollup("day") == 2
    prompts = {}
    assert run(palace, prompts=prompts) == ["decide day:20261214",
                                            "day:20261214"]
    given = section(prompts["decide day:20261214"], "episodes")
    assert given.count("<episode id=") == 3
    assert "stairs at the depot" in given
    assert "stairs at the depot" in prompts["day:20261214"]
    assert summaries(palace)[("day", "2026-12-14")][1] is False


def test_a_row_added_between_a_pass_and_its_summary_overtakes_the_summary(
        palace):
    # A wrap-up on Tuesday, begun after Monday's pass and before its
    # summary, tells of Monday; a consolidation's tasks run first.
    summary = two_on_monday(palace)
    begun(palace, KNEE_AGAIN)
    assert run(palace) == ["extract 1", "decide 1"]
    overtaken_and_read_again(palace, summary)


def test_a_summary_retried_after_a_row_was_added_is_overtaken(palace):
    summary = two_on_monday(palace)
    task = palace.next_task()
    assert task.id == summary
    palace.fail_task(task.id, "the provider timed out")
    assert palace.next_task().id == summary
    palace.fail_task(summary, "the provider timed out again")
    begun(palace, KNEE_AGAIN)
    assert run(palace) == ["extract 1", "decide 1"]
    palace.retry_task(summary)
    assert palace.next_task() is None
    overtaken_and_read_again(palace, summary)


def test_a_row_of_a_task_queued_before_the_pass_and_written_after_it_counts(
        palace):
    # Tuesday's wrap-up begins before Monday's pass, and its EXTRACT fails
    # twice; retried after the pass, it writes a row of Monday with a task
    # older than the pass and the summary, which the summary still finds
    # its pass did not read.
    written(palace,
            Said("Jonah Price's left knee hurt on his morning run.",
                 at(2026, 12, 14, 7, 40)),
            Said("Jonah Price swam in the lido.", at(2026, 12, 14, 18)))
    clock(palace, 2026, 12, 15, 12)
    begun(palace, KNEE_AGAIN)
    extract = palace.next_task()
    assert extract.kind == "extract"
    palace.fail_task(extract.id, "the provider timed out")
    assert palace.next_task().id == extract.id
    palace.fail_task(extract.id, "the provider timed out again")
    assert palace.request_rollup("day") == 2
    day_pass = palace.next_task()
    assert day_pass.kind == "decide_day" and day_pass.id > extract.id
    assert palace.complete_task(day_pass.id, NOTHING)
    [summary] = rollup_tasks(palace)
    palace.retry_task(extract.id)
    assert run(palace) == ["extract 1", "decide 1"]
    overtaken_and_read_again(palace, summary["id"])


SWAM = "Jonah Price swam in the lido."

NO_SWIM = "Jonah Price did not swim in the lido on 14 December 2026."


def test_a_row_its_pass_read_superseded_before_its_summary_overtakes_it(
        palace):
    # A wrap-up on Tuesday, begun after Monday's pass and before its
    # summary, corrects Monday's swim: the correction is a moment of
    # Tuesday, outside the day, and supersedes a row the pass read. The
    # day holds no row the pass did not read.
    summary = two_on_monday(palace)
    begun(palace, Said(NO_SWIM, at(2026, 12, 15, 9), kind="correction"),
          replacing={NO_SWIM: SWAM})
    assert run(palace) == ["extract 1", "select 1", "decide 1",
                           "update Jonah Price"]
    row = listed(palace, summary)
    assert (row["state"], row["attempts"], row["error"]) == (
        "done", 0, "day:20261214 was overtaken by a later write: its rows are "
        "no longer those its pass read; a later request reads the day again "
        "first, and summarises it after")
    assert summaries(palace) == {}
    # The next request reads the day again: it holds the knee alone now,
    # so its pass is done with no call, and its summary is written from
    # the knee alone.
    assert palace.request_rollup("day") == 2
    prompts = {}
    assert run(palace, prompts=prompts) == ["day:20261214"]
    assert rows_of(prompts["day:20261214"]) == [
        ("episode", "Jonah Price's left knee hurt on his morning run.")]
    assert len(passes(palace)) == 2
    assert summaries(palace)[("day", "2026-12-14")][1] is False


# Read again.

def test_its_own_writes_queue_no_second_pass(palace):
    the_day(palace)
    assert palace.request_rollup("day") == 2
    run(palace, {DAY: SUMMARY}, passes={DAY: FOUND}, updates=UPDATES)
    assert summaries(palace)[("day", "2026-12-14")][1] is False
    assert palace.request_rollup("day") == 0
    assert len(passes(palace)) == 1


def test_a_day_summarised_again_is_read_again_first(palace):
    the_day(palace)
    assert palace.request_rollup("day") == 2
    run(palace, {DAY: SUMMARY}, passes={DAY: FOUND}, updates=UPDATES)
    # A late row reaches the day, by a wrap-up two days after it.
    palace._clock = lambda: cet(16, 20, 0)
    begun(palace, Dated("Jonah Price iced his knee.", "2026-12-14",
                        told=cet(16, 19, 0)))
    assert run(palace) == ["extract 1", "decide 1"]
    assert summaries(palace)[("day", "2026-12-14")][1] is True
    assert palace.request_rollup("day") == 2
    prompts = {}
    again = {"summary": f"{SUMMARY['summary']} Jonah Price iced his knee."}
    assert run(palace, {DAY: again}, prompts) == [f"decide {DAY}", DAY]
    # The pass is given the day as it stands: the further events it wrote
    # are among the day's events now, and its episode of no event is the
    # late row. Quill's claim, the other, is not given.
    given = prompts[f"decide {DAY}"]
    assert section(given, "events").count("<event id=") == 3
    assert [line for line in section(given, "episodes").split("\n")
            if line and not line.startswith("<")] == [
        "Jonah Price iced his knee."]
    assert len(passes(palace)) == 2


# The door.

def test_the_door_has_no_operation_of_its_own_for_the_pass():
    assert {name for name in vars(MindPalace) if not name.startswith("_")} \
        == {"schema_version", "close", "set_parties", "record_message",
            "begin_consolidation", "consolidation", "consolidation_of",
            "consolidation_requested_by",
            "recover_tasks", "next_task", "complete_task", "fail_task",
            "release_task", "retry_task", "request_rollup", "build_context",
            "agent_profile", "read_messages", "retrieve", "tasks", "settings",
            "set_settings",
            "record_attachment", "attachment", "turn_attachments",
            "unattached_attachments", "forget_attachment"}


@pytest.mark.parametrize("kind", ["week", "month", "year"])
def test_a_coarser_request_runs_each_days_pass_before_its_summary(palace,
                                                                  kind):
    the_day(palace)
    palace._clock = lambda: at(2027, 1, 5, 12)
    assert palace.request_rollup(kind) == {"week": 4, "month": 5,
                                           "year": 6}[kind]
    trace = run(palace, {DAY: SUMMARY}, passes={DAY: FOUND},
                updates=UPDATES)
    assert trace[:4] == [f"decide {DAY}", "update Jonah Price",
                         "update Jonah Price & Ada Lind", DAY]
    assert trace[4:] == ["week:20261214", "month:202612",
                         "year:2026"][:{"week": 1, "month": 2,
                                        "year": 3}[kind]]
