"""The week's pattern step in the chain of rollups, through the door: a
request queues it in its week's place, and it queues an UPDATE for each
entity whose patterns of the week changed and then the week's summary;
how each of its three ends leaves the week, stored, with nothing to rest a
pattern on and failed; a week summarised again, whose patterns are found
again first, and the profiles rewritten from them; and a summary never
written from a row its step did not read. Every row is written by a
consolidation the runner works; no model is called.

    request ─▶ PATTERN ─┬▶ UPDATE …
                        └▶ the week's summary ─▶ month"""

import json
import re

from session_fixtures import USER, Ent, Ep, profile
from session_fixtures import at as cet
from shared_support import at
from consolidation_runner import listed, resolve, section, task_input
from pattern_support import (
    ADA_RAN,
    FOUND,
    KNEE,
    RAN,
    SUMMARY,
    UPDATES,
    WEEK,
    pattern_running,
    the_week,
)
from pattern_support import summarised as week_summarised
from rollup_support import (
    Dated,
    Said,
    begun,
    clock,
    held_back,
    inputs,
    joined,
    output,
    patterns_of,
    pending,
    period_of,
    rollup_tasks,
    run,
    summaries,
    written,
)

from mindpalace.logic import pattern as step

NONE_FOUND = '{"patterns": []}'

SANG = ("Jonah Price sang, as told of two days of the week: Monday 7 and "
        "Wednesday 9 December 2026.")
SANG_THRICE = ("Jonah Price sang, as told of three days of the week: Monday "
               "7, Wednesday 9 and Friday 11 December 2026.")


# The user's profile as an UPDATE a pattern step queued rewrites it.
SANG_PROFILE = {USER: profile(
    state=["In the week from 7 to 13 December 2026, Jonah Price sang, as "
           "told of two days: 7 and 9 December 2026."],
    index_line="Jonah Price.")}


def sent(palace, value):
    return json.dumps(resolve(palace, None, value), ensure_ascii=False)


def sang(*words):
    """A pattern of the user's, resting on the episodes that hold the
    words, with its text by the number of them."""
    return {"patterns": [{"entity": Ent(USER),
                          "text": SANG if len(words) == 2 else SANG_THRICE,
                          "episodes": [Ep(word) for word in words]}]}


def days_written(palace):
    """Monday 7 and Wednesday 9 December 2026 each hold a row, and are
    summarised; the clock is on the Monday after their week."""
    written(palace, Said("Jonah Price sang at the depot.", at(2026, 12, 7, 9)),
            Said("Jonah Price sang at the market.", at(2026, 12, 9, 9)))
    clock(palace, 2026, 12, 14, 12)
    assert palace.request_rollup("day") == 4
    run(palace)


def week_found(palace, patterns):
    """The week of Monday 7 December 2026 requested, its pattern step
    answered with patterns, the user's profile rewritten and the week's
    summary written. Gives the step's task."""
    assert palace.request_rollup("week") == 2
    task = palace.next_task()
    assert task.kind == "pattern"
    assert palace.complete_task(task.id, sent(palace, patterns))
    assert run(palace, updates=SANG_PROFILE) == ["update Jonah Price",
                                                 "week:20261207"]
    return task


# Queued, and what it queues.

def test_a_due_week_is_queued_as_its_pattern_step_which_queues_its_summary(
        palace):
    days_written(palace)
    assert palace.request_rollup("week") == 2
    assert pending(palace) == ["week:20261207"]
    assert inputs(palace)[-1] == ("pattern", {"period": "week:20261207",
                                              "up_to": "week"})
    assert rollup_tasks(palace, "rollup_week") == []
    task = palace.next_task()
    assert task.kind == "pattern"
    assert palace._query("SELECT consolidation FROM tasks WHERE id = ?",
                         (task.id,)) == [(None,)]
    assert palace.complete_task(task.id, sent(palace, sang("depot",
                                                           "market")))
    [summary] = rollup_tasks(palace, "rollup_week")
    assert task_input(palace, summary["id"]) == (
        "rollup_week", {"period": "week:20261207", "up_to": "week", "read": {
            "episodes": [1, 2], "events": []}})
    assert palace._query("SELECT parent FROM tasks WHERE id = ?",
                         (summary["id"],)) == [(task.id,)]
    prompts = {}
    assert run(palace, prompts=prompts, updates=SANG_PROFILE) == [
        "update Jonah Price", "week:20261207"]
    # The week's summary is given the patterns the step wrote.
    assert section(prompts["week:20261207"], "patterns") == (
        f'<pattern entity="Jonah Price [2]">\n{SANG}\n</pattern>')


def test_a_second_request_while_the_step_holds_its_week_queues_nothing(
        palace):
    days_written(palace)
    assert palace.request_rollup("week") == 2
    assert palace.request_rollup("week") == 0
    task = palace.next_task()
    assert palace.request_rollup("week") == 0
    palace.fail_task(task.id, "the provider timed out")
    assert palace.request_rollup("week") == 0
    assert palace.next_task().id == task.id
    palace.fail_task(task.id, "the provider timed out again")
    assert listed(palace, task.id)["state"] == "failed"
    assert palace.request_rollup("week") == 0
    assert rollup_tasks(palace, "rollup_week") == []


def test_the_cap_never_cuts_between_a_weeks_step_and_its_summary(palace):
    written(palace, *(Said(f"Jonah Price sang on 2026-12-{day:02d}.",
                           at(2026, 12, day, 9)) for day in (7, 9, 14, 16)))
    clock(palace, 2026, 12, 21, 12)
    assert palace.request_rollup("day") == 8
    run(palace)
    # Three fit one week, its step and its summary, and not a second.
    palace.set_settings({"rollup_max_tasks": 3})
    assert palace.request_rollup("week") == 2
    assert pending(palace) == ["week:20261207"]
    assert run(palace) == ["pattern week:20261207", "week:20261207"]
    assert palace.request_rollup("week") == 2
    assert run(palace) == ["pattern week:20261214", "week:20261214"]
    assert palace.request_rollup("week") == 0


# Its three ends.

def test_a_step_refused_twice_holds_its_week_and_what_waits_on_it(palace):
    days_written(palace)
    clock(palace, 2027, 1, 5, 12)
    assert palace.request_rollup("month") == 3
    task = palace.next_task()
    assert task.kind == "pattern"
    for _ in range(2):
        assert palace.complete_task(task.id, '{"patterns": "none"}') is False
        if listed(palace, task.id)["state"] == "pending":
            assert palace.next_task().id == task.id
    row = listed(palace, task.id)
    assert (row["state"], row["attempts"]) == ("failed", 2)
    # No summary is queued, and the week and its month are held: a request
    # queues nothing until retry_task, which resumes the chain from it.
    assert palace.next_task() is None
    assert rollup_tasks(palace, "rollup_week") == []
    for kind in ("week", "month"):
        assert palace.request_rollup(kind) == 0
    palace.retry_task(task.id)
    assert run(palace) == ["pattern week:20261207", "week:20261207",
                           "month:202612"]


def test_a_fault_in_the_steps_own_code_fails_it_and_holds_its_week(
        palace, monkeypatch):
    days_written(palace)
    assert palace.request_rollup("week") == 2

    def fails(*arguments):
        raise RuntimeError("Jonah Price's week")

    monkeypatch.setattr(step, "period_in_words", fails)
    assert palace.next_task() is None
    [failed] = palace.tasks(state="failed")
    assert (failed["kind"], failed["error"], failed["attempts"]) == (
        "pattern", "the prompt could not be built: RuntimeError", 0)
    assert palace.request_rollup("week") == 0
    monkeypatch.undo()
    palace.retry_task(failed["id"])
    assert run(palace) == ["pattern week:20261207", "week:20261207"]


def test_a_week_whose_episodes_start_on_one_day_is_passed_with_no_call(
        palace):
    # A weekend told once and a row of its Saturday: one day.
    written(palace,
            Dated("Jonah Price walked in the Peak District.",
                  {"from": "2026-12-12", "to": "2026-12-13"},
                  told=at(2026, 12, 14, 9)),
            Said("Jonah Price walked to the shop.", at(2026, 12, 12, 18)))
    clock(palace, 2026, 12, 15, 12)
    assert palace.request_rollup("week") == 4
    assert run(palace) == ["day:20261212", "week:20261207"]
    [passed] = [task for task in palace.tasks(limit=1000)
                if task["kind"] == "pattern"]
    assert (passed["state"], passed["attempts"], passed["started"],
            passed["error"]) == ("done", 0, None, None)
    assert palace._query("SELECT output FROM tasks WHERE id = ?",
                         (passed["id"],)) == [(None,)]
    [summary] = rollup_tasks(palace, "rollup_week")
    assert task_input(palace, summary["id"])[1]["read"] == {
        "episodes": [1, 2], "events": []}
    assert patterns_of(palace, replaced=True) == []


def test_a_week_left_with_one_day_supersedes_its_patterns_with_none(palace):
    days_written(palace)
    first = week_found(palace, sang("depot", "market"))
    assert [pattern[5:] for pattern in patterns_of(palace)] == [
        (first.id, None)]
    # Told the week after, a correction supersedes Wednesday's row, so the
    # week holds Monday's alone.
    written(palace, Said("Jonah Price did not sing at the market; Jonah "
                         "Price hummed there.", at(2026, 12, 15, 9),
                         kind="correction"),
            replacing={"Jonah Price did not sing at the market; Jonah Price "
                       "hummed there.": "Jonah Price sang at the market."})
    assert ("week", "2026-12-07") in {key for key, (_, marked) in
                                      summaries(palace).items() if marked}
    clock(palace, 2026, 12, 16, 12)
    assert palace.request_rollup("week") == 2
    update = palace.next_task()
    [again] = [task for task in palace.tasks(limit=1000)
               if task["kind"] == "pattern" and task["id"] != first.id]
    assert (again["state"], again["started"]) == ("done", None)
    # The earlier pattern stays, marked by the step that found none.
    assert [pattern[5:] for pattern in patterns_of(palace, replaced=True)] \
        == [(first.id, again["id"])]
    assert patterns_of(palace) == []
    # The user's patterns of the week changed, to none: its UPDATE is shown
    # the one superseded, and its profile may be left with nothing.
    assert task_input(palace, update.id)[1] == {
        "entity": 2, "through": None, "patterns": again["id"]}
    assert section(update.prompt, "patterns") == (
        '<superseded_pattern id="1" week="Monday 7 December 2026 to Sunday '
        f'13 December 2026">\n{SANG}\n</superseded_pattern>')
    assert palace.complete_task(update.id, json.dumps(
        {"facts": [], "state": [], "essence": [],
         "index_line": "Jonah Price."}))
    prompts = {}
    assert run(palace, prompts=prompts) == ["week:20261207"]
    assert section(prompts["week:20261207"], "patterns") == "(None.)"


# A week summarised again.

def test_a_week_summarised_again_finds_its_patterns_again_first(palace):
    days_written(palace)
    first = week_found(palace, sang("depot", "market"))
    # A late row reaches the week's Friday, which held nothing.
    written(palace, Dated("Jonah Price sang in the choir.", "2026-12-11",
                          told=at(2026, 12, 14, 18)))
    assert summaries(palace)[("week", "2026-12-07")][1] is True
    assert palace.request_rollup("week") == 4
    prompts = {}
    assert run(palace, prompts=prompts, updates=SANG_PROFILE, patterns={
        "week:20261207": sang("depot", "market", "choir")}) == [
        "day:20261211", "pattern week:20261207", "update Jonah Price",
        "week:20261207"]
    [_, second] = [task for task in palace.tasks(limit=1000)
                   if task["kind"] == "pattern"][::-1]
    # The step is given the week as it stands, the late row among it.
    assert "sang in the choir" in section(
        prompts["pattern week:20261207"], "episodes")
    # The earlier pattern stays, its words untouched, marked by the step
    # that found the week's patterns again; the one found is live.
    assert patterns_of(palace, replaced=True) == [
        (1, 2, "2026-12-07", SANG, (1, 2), first.id, second["id"]),
        (2, 2, "2026-12-07", SANG_THRICE, (1, 2, 3), second["id"], None)]
    # The week's summary and retrieval are given the live one alone.
    assert section(prompts["week:20261207"], "patterns") == (
        f'<pattern entity="Jonah Price [2]">\n{SANG_THRICE}\n</pattern>')
    [week_row] = [row for row in palace.retrieve(date="2026-12")
                  if row.id == "week:20261207"]
    assert week_row.text.endswith(f"\n\nPatterns:\n- {SANG_THRICE}")
    assert SANG not in week_row.text


def test_the_store_takes_the_earlier_patterns_marked_before_the_new_ones(
        palace, monkeypatch):
    # The step reads the week's live patterns, marks them, and only then
    # writes its own, which the store refuses in the other order. Found
    # again on the same episodes, the user's patterns are the same, and
    # its profile is not rewritten.
    days_written(palace)
    week_found(palace, sang("depot", "market"))
    written(palace, Dated("Jonah Price sang in the choir.", "2026-12-11",
                          told=at(2026, 12, 14, 18)))
    assert palace.request_rollup("week") == 4
    assert run(palace, patterns={"week:20261207": sang("depot", "market")}) \
        == ["day:20261211", "pattern week:20261207", "week:20261207"]
    [first, second] = patterns_of(palace, replaced=True)
    assert first[6] == second[5] and second[6] is None


# A row its pattern step did not read.

def step_stored(palace):
    """The week's pattern step stored, finding no pattern, so that its
    summary is queued and waits. Gives the summary's task."""
    days_written(palace)
    assert palace.request_rollup("week") == 2
    task = palace.next_task()
    assert palace.complete_task(task.id, NONE_FOUND)
    [summary] = rollup_tasks(palace, "rollup_week")
    return summary["id"]


WEEKEND = Dated("Jonah Price walked in the Peak District.",
                {"from": "2026-12-12", "to": "2026-12-13"},
                told=at(2026, 12, 15, 9))


def overtaken_and_found_again(palace, summary):
    """The week's summary was overtaken, done with nothing stored, and the
    next request finds the week's patterns again, its three episodes read,
    before its summary is written."""
    row = listed(palace, summary)
    assert (row["state"], row["attempts"], row["error"]) == (
        "done", 0, "week:20261207 was overtaken by a later write: its rows "
        "are no longer those its pattern step read; a later request finds "
        "its patterns again first, and summarises it after")
    assert ("week", "2026-12-07") not in summaries(palace)
    assert palace.request_rollup("week") == 2
    prompts = {}
    assert run(palace, prompts=prompts) == ["pattern week:20261207",
                                            "week:20261207"]
    given = section(prompts["pattern week:20261207"], "episodes")
    assert given.count("<episode id=") == 3
    assert "Peak District" in given
    assert "Peak District" in prompts["week:20261207"]
    assert summaries(palace)[("week", "2026-12-07")][1] is False


def test_a_row_added_between_a_step_and_its_summary_overtakes_the_summary(
        palace):
    # A wrap-up on Tuesday, begun after the week's step and before its
    # summary, tells of the weekend, a row of the week and of no day; a
    # consolidation's tasks run first.
    summary = step_stored(palace)
    begun(palace, WEEKEND)
    assert run(palace) == ["extract 1", "decide 1"]
    overtaken_and_found_again(palace, summary)


def test_a_summary_retried_after_a_row_was_added_is_overtaken(palace):
    summary = step_stored(palace)
    task = palace.next_task()
    assert task.id == summary
    palace.fail_task(task.id, "the provider timed out")
    assert palace.next_task().id == summary
    palace.fail_task(summary, "the provider timed out again")
    begun(palace, WEEKEND)
    assert run(palace) == ["extract 1", "decide 1"]
    palace.retry_task(summary)
    assert palace.next_task() is None
    overtaken_and_found_again(palace, summary)


def test_a_row_of_a_task_queued_before_the_step_and_written_after_it_counts(
        palace):
    # Tuesday's wrap-up begins before the week's step, and its EXTRACT
    # fails twice; retried after the step, it writes a row of the week
    # with a task older than the step and the summary, which the summary
    # still finds its step did not read.
    days_written(palace)
    clock(palace, 2026, 12, 15, 12)
    begun(palace, WEEKEND)
    extract = palace.next_task()
    assert extract.kind == "extract"
    palace.fail_task(extract.id, "the provider timed out")
    assert palace.next_task().id == extract.id
    palace.fail_task(extract.id, "the provider timed out again")
    assert palace.request_rollup("week") == 2
    pattern_step = palace.next_task()
    assert pattern_step.kind == "pattern" and pattern_step.id > extract.id
    assert palace.complete_task(pattern_step.id, NONE_FOUND)
    [summary] = rollup_tasks(palace, "rollup_week")
    palace.retry_task(extract.id)
    assert run(palace) == ["extract 1", "decide 1"]
    overtaken_and_found_again(palace, summary["id"])


# A row its pattern step read, superseded before its summary.

PEAK = "Jonah Price walked in the Peak District."

WALKS = (Said("Jonah Price walked to work.", at(2026, 12, 16, 8)),
         Dated(PEAK, {"from": "2026-12-19", "to": "2026-12-20"},
               told=at(2026, 12, 21, 9)))

WALKED = ("Jonah Price walked, as told of two days of the week: Wednesday 16 "
          "and Saturday 19 December 2026.")

# The user's profile as the UPDATE the step queues rewrites it.
WALKED_PROFILE = {USER: profile(
    state=["In the week from 14 to 20 December 2026, Jonah Price walked, as "
           "told of two days: 16 and 19 December 2026."],
    index_line="Jonah Price.")}

# A correction told on the Tuesday after the week, a moment outside it.
NO_PEAK = ("Jonah Price did not walk in the Peak District on 19 and 20 "
           "December 2026.")

EMPTIED = '{"facts": [], "state": [], "essence": [], "index_line": "Jonah ' \
          'Price."}'

OVERTAKEN = ("week:20261214 was overtaken by a later write: its rows are no "
             "longer those its pattern step read; a later request finds its "
             "patterns again first, and summarises it after")


def walked_found(palace):
    """Jonah Price's walk to work on Wednesday 16 December 2026, and his
    walk in the Peak District over the weekend after, told on the Monday
    after: the week requested on the Tuesday after, its Wednesday
    summarised, and its pattern step answered with one pattern resting on
    both, so that its UPDATE and its summary are queued and wait. Gives
    the step's task."""
    written(palace, *WALKS)
    clock(palace, 2026, 12, 22, 8)
    assert palace.request_rollup("week") == 4
    wednesday = palace.next_task()
    assert period_of(palace, wednesday.id) == "day:20261216"
    assert palace.complete_task(wednesday.id, json.dumps(output("day")))
    task = palace.next_task()
    assert task.kind == "pattern"
    assert palace.complete_task(task.id, sent(palace, {"patterns": [
        {"entity": Ent(USER), "text": WALKED,
         "episodes": [Ep("walked to work"), Ep("Peak District")]}]}))
    return task


WEEK_OF_THE_WALKS = "Monday 14 December 2026 to Sunday 20 December 2026"


def found_again_with_none(palace, first, text=WALKED,
                          week=WEEK_OF_THE_WALKS):
    """The week's patterns found again by a step done with no call, which
    marks the earlier one, of text, and deletes none, and queues the
    user's UPDATE, shown the pattern it superseded. Gives the second
    step's task, as the door lists it, and the UPDATE's, running."""
    update = palace.next_task()
    [again] = [task for task in palace.tasks(limit=1000)
               if task["kind"] == "pattern" and task["id"] != first.id]
    assert (again["state"], again["started"]) == ("done", None)
    assert [pattern[5:] for pattern in patterns_of(palace, replaced=True)] \
        == [(first.id, again["id"])]
    assert patterns_of(palace) == []
    assert task_input(palace, update.id)[1] == {
        "entity": 2, "through": None, "patterns": again["id"]}
    assert section(update.prompt, "patterns") == (
        f'<superseded_pattern id="1" week="{week}">\n{text}\n'
        '</superseded_pattern>')
    return again, update


def test_a_row_superseded_between_a_step_and_its_summary_overtakes_it(
        palace):
    # Before the week's summary, a wrap-up on the Tuesday after corrects
    # the weekend: the correction is a moment of that Tuesday, outside the
    # week, and supersedes a row the step read. The week had no summary to
    # mark stale, and holds no row the step did not read.
    first = walked_found(palace)
    [summary] = rollup_tasks(palace, "rollup_week")
    begun(palace, Said(NO_PEAK, at(2026, 12, 22, 9), kind="correction"),
          replacing={NO_PEAK: PEAK})
    assert run(palace, updates=WALKED_PROFILE) == [
        "extract 1", "select 1", "decide 1", "update Jonah Price",
        "update Jonah Price"]
    row = listed(palace, summary["id"])
    assert (row["state"], row["attempts"], row["error"]) == (
        "done", 0, OVERTAKEN)
    assert ("week", "2026-12-14") not in summaries(palace)
    # The next request finds the week's patterns again: it holds
    # Wednesday's walk alone, one day, so the step is done with no call
    # and supersedes the pattern with none in its place.
    assert palace.request_rollup("week") == 2
    _, update = found_again_with_none(palace, first)
    assert palace.complete_task(update.id, EMPTIED)
    prompts = {}
    assert run(palace, prompts=prompts) == ["week:20261214"]
    assert section(prompts["week:20261214"], "patterns") == "(None.)"
    assert section(prompts["week:20261214"], "own_rows") == "(None.)"
    assert summaries(palace)[("week", "2026-12-14")][1] is False


# A week that comes to hold nothing, whose patterns are superseded.

SANG_AT_THE_DEPOT = "Jonah Price sang at the depot."
SANG_AT_THE_MARKET = "Jonah Price sang at the market."
NOT_AT_THE_DEPOT = "Jonah Price did not sing at the depot on 7 December 2026."
NOT_AT_THE_MARKET = ("Jonah Price did not sing at the market on 9 December "
                     "2026.")

WEEK_OF_THE_SONGS = "Monday 7 December 2026 to Sunday 13 December 2026"


def emptied_and_found_again(palace, first, profiles):
    """The week of Monday 7 December 2026, which holds nothing now and
    still has its pattern, requested on its own: no summary is due, and
    its pattern step is queued all the same, counting two, which is done
    with no call and supersedes the pattern with none in its place; the
    user's UPDATE runs, with the profile profiles gives, and the week's
    summary ends with no call."""
    assert palace.request_rollup("week") == 2
    assert inputs(palace)[-1] == ("pattern", {"period": "week:20261207",
                                              "up_to": "week"})
    _, update = found_again_with_none(palace, first, SANG, WEEK_OF_THE_SONGS)
    palace.release_task(update.id, "taken again by run()")
    assert run(palace, updates=profiles) == ["update Jonah Price"]
    [_, summary] = rollup_tasks(palace, "rollup_week")
    assert (summary["state"], summary["started"], summary["error"]) == (
        "done", None, None)
    assert {key for key in summaries(palace) if key[1] < "2026-12-14"} \
        == set()
    assert palace.request_rollup("week") == 0


def test_a_week_whose_rows_are_all_superseded_supersedes_its_patterns(
        palace):
    # Summarised with its pattern, the week then has both its rows
    # superseded by corrections told the week after: it holds nothing, and
    # is never due again. A request for the days removes their stale
    # summaries and queues nothing; a request for the week finds the
    # week's patterns again, though its own stale summary is removed too.
    days_written(palace)
    first = week_found(palace, sang("depot", "market"))
    written(palace,
            Said(NOT_AT_THE_DEPOT, at(2026, 12, 15, 9), kind="correction"),
            Said(NOT_AT_THE_MARKET, at(2026, 12, 15, 9, 1),
                 kind="correction"),
            replacing={NOT_AT_THE_DEPOT: SANG_AT_THE_DEPOT,
                       NOT_AT_THE_MARKET: SANG_AT_THE_MARKET})
    clock(palace, 2026, 12, 15, 12)
    assert ("week", "2026-12-07") in {key for key, (_, marked) in
                                      summaries(palace).items() if marked}
    assert palace.request_rollup("day") == 0
    assert ("week", "2026-12-07") in summaries(palace)
    emptied_and_found_again(palace, first, {USER: profile(
        facts=["Jonah Price is in the record."], index_line="Jonah Price.")})


def test_an_emptied_weeks_step_that_failed_is_tried_again_the_next_day(
        palace, monkeypatch):
    days_written(palace)
    first = week_found(palace, sang("depot", "market"))
    written(palace,
            Said(NOT_AT_THE_DEPOT, at(2026, 12, 15, 9), kind="correction"),
            Said(NOT_AT_THE_MARKET, at(2026, 12, 15, 9, 1),
                 kind="correction"),
            replacing={NOT_AT_THE_DEPOT: SANG_AT_THE_DEPOT,
                       NOT_AT_THE_MARKET: SANG_AT_THE_MARKET})
    clock(palace, 2026, 12, 15, 12)

    def fails(*arguments):
        raise RuntimeError("Jonah Price's week")

    monkeypatch.setattr(step, "_found_none", fails)
    assert palace.request_rollup("week") == 2
    assert palace.next_task() is None
    [failed] = palace.tasks(state="failed")
    assert (failed["kind"], failed["error"]) == (
        "pattern", "what follows could not be queued: RuntimeError")
    assert palace.request_rollup("week") == 0
    monkeypatch.undo()
    clock(palace, 2026, 12, 16, 12)
    assert palace.request_rollup("week") == 2
    _, update = found_again_with_none(palace, first, SANG, WEEK_OF_THE_SONGS)
    assert listed(palace, failed["id"])["state"] == "done"
    palace.release_task(update.id, "taken again by run()")
    assert run(palace, updates={USER: profile(
        facts=["Jonah Price is in the record."], index_line="Jonah Price.")}
               ) == ["update Jonah Price"]
    assert palace.request_rollup("week") == 0


def test_a_week_emptied_between_a_step_and_its_summary_supersedes_them(
        palace):
    # Before the week's summary, a wrap-up on the Tuesday after corrects
    # both walks the step read: the week holds nothing, so its summary
    # ends with no call, and no summary of the week was ever written.
    first = walked_found(palace)
    no_walk = "Jonah Price did not walk to work on 16 December 2026."
    begun(palace, Said(no_walk, at(2026, 12, 22, 9), kind="correction"),
          Said(NO_PEAK, at(2026, 12, 22, 9, 1), kind="correction"),
          replacing={no_walk: "Jonah Price walked to work.", NO_PEAK: PEAK})
    assert run(palace, updates=WALKED_PROFILE) == [
        "extract 1", "select 1", "select 1", "decide 1",
        "update Jonah Price", "update Jonah Price"]
    [summary] = rollup_tasks(palace, "rollup_week")
    assert (summary["state"], summary["started"]) == ("done", None)
    assert ("week", "2026-12-14") not in summaries(palace)
    # The pattern stands on two superseded rows until the next request.
    assert [pattern[5:] for pattern in patterns_of(palace)] == [
        (first.id, None)]
    assert palace.request_rollup("week") == 2
    _, update = found_again_with_none(palace, first)
    assert palace.complete_task(update.id, EMPTIED)
    assert run(palace) == []
    assert {key for key in summaries(palace) if key[1] < "2026-12-21"} \
        == set()
    assert palace.request_rollup("week") == 0


def test_a_week_left_holding_nothing_is_not_read_though_its_episodes_are(
        palace):
    # The week's two songs are found a pattern while their wrap-up's
    # DECIDE is held back; retried, it joins both to an event of the
    # Monday after, in the next week. The week holds nothing now, though
    # its two episodes are live and start on two days: its step is done
    # with no call, and supersedes the pattern with none in its place.
    event = "Jonah Price sang at the depot, at the market and in the choir."
    decide = held_back(
        palace, Said(SANG_AT_THE_DEPOT, at(2026, 12, 7, 9)),
        Said(SANG_AT_THE_MARKET, at(2026, 12, 9, 9)),
        Said("Jonah Price sang in the choir.", at(2026, 12, 14, 9)),
        events=[joined(event, SANG_AT_THE_DEPOT, SANG_AT_THE_MARKET,
                       "Jonah Price sang in the choir.")])
    clock(palace, 2026, 12, 14, 12)
    assert palace.request_rollup("week") == 6
    assert run(palace, updates=SANG_PROFILE, patterns={
        "week:20261207": sang("depot", "market")}) == [
        "day:20261207", "day:20261209", "pattern week:20261207",
        "update Jonah Price", "week:20261207"]
    [first] = [task for task in palace.tasks(limit=1000)
               if task["kind"] == "pattern"]
    palace.retry_task(decide)
    assert run(palace) == ["decide 1", "update Jonah Price"]
    clock(palace, 2026, 12, 22, 12)
    # The week emptied counts two, and the Monday after's week four, its
    # day's pass and summary and its own step and summary.
    assert palace.request_rollup("week") == 6
    assert run(palace, updates={USER: profile(
        facts=[event], index_line="Jonah Price.")}) == [
        "update Jonah Price", "day:20261214", "week:20261214"]
    steps = [task for task in palace.tasks(limit=1000)
             if task["kind"] == "pattern"][::-1]
    assert [(task["state"], task["started"] is None) for task in steps] == [
        ("done", False), ("done", True), ("done", True)]
    assert [pattern[5:] for pattern in patterns_of(palace, replaced=True)] \
        == [(first["id"], steps[1]["id"])]
    assert patterns_of(palace) == []


# The fixture week whole.

def test_the_fixture_week_is_summarised_from_its_days_its_row_and_patterns(
        palace):
    the_week(palace)
    prompts = {}
    assert week_summarised(palace, prompts) == [
        "pattern week:20261214", "update Jonah Price", "update Ada Lind",
        WEEK]
    assert [text for _, _, _, text, *_ in patterns_of(palace)] == [
        RAN, KNEE, ADA_RAN]
    given = prompts[WEEK]
    assert section(given, "own_rows") == (
        '<row kind="episode" time="19 to 20 December 2026">\n'
        "Jonah Price and Ada Lind walked in the Peak District.\n</row>")
    assert re.findall(r'<pattern entity="([^"]+)">\n(.*)\n</pattern>',
                      section(given, "patterns")) == [
        ("Jonah Price [2]", RAN), ("Jonah Price [2]", KNEE),
        ("Ada Lind [3]", ADA_RAN)]
    assert summaries(palace)[("week", "2026-12-14")] == (SUMMARY["summary"],
                                                          False)


# The profiles a pattern step rewrites.

def queued_after(palace, task):
    """The tasks queued after a task, each by its kind, its input and its
    parent and its consolidation."""
    return [(kind, json.loads(input), parent, consolidation)
            for kind, input, parent, consolidation in palace._query(
                "SELECT kind, input, parent, consolidation FROM tasks "
                "WHERE id > ? ORDER BY id", (task,))]


def test_it_queues_an_update_for_each_entity_whose_patterns_changed(palace):
    the_week(palace)
    task = pattern_running(palace)
    assert palace.complete_task(task.id, sent(palace, FOUND))
    # Entities by id, each naming the step, in no consolidation, and the
    # week's summary after them; none for Quill, whose patterns of the
    # week are as they were, none.
    assert queued_after(palace, task.id) == [
        ("update", {"entity": 2, "through": None, "patterns": task.id},
         task.id, None),
        ("update", {"entity": 3, "through": None, "patterns": task.id},
         task.id, None),
        ("rollup_week", {"period": WEEK, "up_to": "week", "read": {
            "episodes": list(range(1, 12)), "events": [1, 2]}},
         task.id, None)]


def test_an_update_is_given_its_entitys_patterns_and_runs_with_no_event(
        palace):
    the_week(palace)
    task = pattern_running(palace)
    assert palace.complete_task(task.id, sent(palace, FOUND))
    update = palace.next_task()
    assert task_input(palace, update.id)[1] == {
        "entity": 2, "through": None, "patterns": task.id}
    prompt = update.prompt
    assert section(prompt, "events") == "(None.)"
    # The section's instructions come before the profile to rewrite, and
    # its input after the events, before the closing line.
    assert prompt.index("# The week's patterns\n\nThis entity has "
                        "patterns") < prompt.index("# The profile to "
                                                   "rewrite")
    week = "Monday 14 December 2026 to Sunday 20 December 2026"
    assert section(prompt, "patterns") == (
        f'<pattern id="1" week="{week}">\n{RAN}\n</pattern>\n\n'
        f'<pattern id="2" week="{week}">\n{KNEE}\n</pattern>')
    assert prompt.index("<patterns>\n<pattern id=") > prompt.index(
        "<events>\n(None.)")
    assert prompt.rstrip().endswith("that no event states.")
    assert ADA_RAN not in prompt
    held = palace._query("SELECT profile_through FROM entities WHERE id = 2")
    assert palace.complete_task(update.id, sent(palace, UPDATES[USER]))
    # The profile takes in no event: it includes the last it included,
    # and its history keeps the one before.
    assert palace._query("SELECT profile_through, profile_task FROM "
                         "entities WHERE id = 2") == [(held[0][0],
                                                       update.id)]
    assert palace._query(
        "SELECT event, task FROM profile_history WHERE entity = 2 "
        "ORDER BY id DESC LIMIT 1")[0][0] == held[0][0]


def test_an_update_of_a_pattern_step_holds_the_summary_back_from_nothing(
        palace):
    the_week(palace)
    task = pattern_running(palace)
    assert palace.complete_task(task.id, sent(palace, FOUND))
    user = palace.next_task()
    for _ in range(2):
        assert palace.complete_task(user.id, '{"facts": []}') is False
        if listed(palace, user.id)["state"] == "pending":
            assert palace.next_task().id == user.id
    assert listed(palace, user.id)["state"] == "failed"
    assert run(palace, {WEEK: SUMMARY}, updates=UPDATES) == [
        "update Ada Lind", WEEK]
    # Retried, it takes in the week's patterns.
    palace.retry_task(user.id)
    assert run(palace, updates=UPDATES) == ["update Jonah Price"]


LATE_RUN = Dated("Jonah Price ran by the river.", "2026-12-18",
                 told=cet(22, 9, 0))

RAN_THRICE = ("Jonah Price ran, as told of three days of the week: Monday "
              "14, Wednesday 16 and Friday 18 December 2026.")


def found_again(palace, patterns):
    """The fixture week summarised, then a run on its Friday told the
    Tuesday after, which marks it stale, and the week requested again: its
    Friday summarised, and its pattern step taken and answered with
    patterns. Gives the second step's task."""
    the_week(palace)
    week_summarised(palace)
    palace._clock = lambda: cet(22, 10, 0)
    written(palace, LATE_RUN)
    palace._clock = lambda: cet(23, 12, 0)
    assert palace.request_rollup("week") == 4
    while (task := palace.next_task()).kind != "pattern":
        assert palace.complete_task(task.id, '{"summary": "Friday."}')
    assert palace.complete_task(task.id, sent(palace, patterns))
    return task


def test_a_week_found_again_rewrites_only_the_entities_whose_patterns_changed(
        palace):
    # Jonah Price's run is now told of three days, and his knee rests on
    # the same episodes; Ada Lind's run rests on the same episodes, in
    # other words.
    again = found_again(palace, {"patterns": [
        {"entity": Ent(USER), "text": RAN_THRICE,
         "episodes": [Ep("canal before work"), Ep("ran along the canal."),
                      Ep("by the river")]},
        FOUND["patterns"][1],
        FOUND["patterns"][2] | {"text": "Ada Lind ran with Jonah Price, as "
                                        "told of two days of the week."}]})
    [(kind, input, _, _)] = [row for row in queued_after(palace, again.id)
                             if row[0] == "update"]
    assert input == {"entity": 2, "through": None, "patterns": again.id}
    # The earlier three stay, marked by the step that found them again.
    earlier = patterns_of(palace, replaced=True)[:3]
    assert [(id, by) for id, *_, by in earlier] == [
        (1, again.id), (2, again.id), (3, again.id)]
    assert len({task for *_, task, _ in earlier}) == 1
    update = palace.next_task()
    given = section(update.prompt, "patterns")
    # Jonah Price's UPDATE is shown the patterns found again beside those
    # they superseded, by the mark each carries; never Ada Lind's.
    assert re.findall(r"<(\w+) id=\"(\d+)\"", given) == [
        ("pattern", "4"), ("pattern", "5"), ("superseded_pattern", "1"),
        ("superseded_pattern", "2")]
    assert RAN_THRICE in given and RAN in given and "Ada Lind" not in given


def test_an_entity_whose_pattern_is_not_found_again_is_rewritten_from_none(
        palace):
    again = found_again(palace, {"patterns": FOUND["patterns"][:2]})
    updates = [input for kind, input, _, _ in queued_after(palace, again.id)
               if kind == "update"]
    assert updates == [{"entity": 3, "through": None,
                        "patterns": again.id}]
    update = palace.next_task()
    assert re.findall(r"<(\w+) id=\"(\d+)\"",
                      section(update.prompt, "patterns")) == [
        ("superseded_pattern", "3")]
    # Its one statement rested on the pattern no longer found, so the
    # profile may be left with nothing standing.
    assert palace.complete_task(update.id, json.dumps(
        {"facts": [], "state": [], "essence": [],
         "index_line": "A member of Jonah Price's running club."}))
    assert palace._query("SELECT profile FROM entities WHERE id = 3") == [
        ("",)]

