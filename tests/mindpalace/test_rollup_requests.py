"""request_rollup through the door: which periods are due, the order and
the cap of what is queued, what a request leaves alone, and the dates that
are easy to get wrong: the hour a day starts, a week across two months and
two years, the first Monday of a month and of January, a leap day, and the
clocks changing. Every row is written by a consolidation the runner works,
and every rollup is worked through next_task and complete_task, with the
outputs the tests give; no model is called."""

import re
from collections import Counter
from datetime import date, datetime, timedelta, timezone

import pytest
from shared_support import at
from consolidation_runner import beside
from door_support import calls_to
from rollup_support import (
    AFTER_2026,
    Dated,
    Said,
    begun,
    clock,
    held_back,
    inputs,
    joined,
    next_summary,
    output,
    passes,
    pending,
    rollup_tasks,
    run,
    stale,
    summaries,
    written,
)

from mindpalace import ClosedError, MindPalaceError, StorageError
from mindpalace.store.sqlite import SqliteUnit

LONDON_SUMMER = timezone(timedelta(hours=1))
LONDON_WINTER = timezone.utc

KINDS = ("day", "week", "month", "year")


def sing(palace, *days, month=12, year=2026, hour=12):
    """A row of no event on each day, at the hour, written by one
    consolidation."""
    return written(palace, *(Said(
        f"Jonah Price sang on {year}-{month:02d}-{day:02d}.",
        at(year, month, day, hour)) for day in days))


def once_each(palace):
    """Whether no period has had a second task of one kind: one pass for
    a day, one pattern step for a week, and one summary."""
    return set(Counter((kind, input["period"]) for kind, input in
                       inputs(palace)).values()) == {1}


# What a request is, and the day it tells.

def test_a_request_queues_the_rollups_of_its_kind_and_says_how_many(palace):
    sing(palace, 7, 8, 9)
    clock(palace, 2026, 12, 10, 12)
    # A day counts two: its pass, which the request queues in the day's
    # place, and its summary, which the pass queues.
    assert palace.request_rollup("day") == 6
    assert pending(palace) == ["day:20261207", "day:20261208",
                               "day:20261209"]
    assert rollup_tasks(palace) == []
    assert {task["consolidation"] for task in passes(palace)} == {None}
    # Each task's input is its period and the kind its chain reaches.
    assert inputs(palace) == [("decide_day", {"period": period,
                                              "up_to": "day"})
                              for period in pending(palace)]
    # A request queues; it never writes a summary itself.
    assert summaries(palace) == {}
    # Each pass, of a day with one row, has nothing to act on, and queues
    # its day's summary with its own input and the one row it read.
    assert run(palace) == ["day:20261207", "day:20261208", "day:20261209"]
    assert inputs(palace)[3:] == [
        ("rollup_day", {"period": period, "up_to": "day",
                        "read": {"episodes": [episode], "events": []}})
        for period, episode in (("day:20261207", 1), ("day:20261208", 2),
                                ("day:20261209", 3))]


@pytest.mark.parametrize("kind, error", [
    ("days", ValueError), ("Week", ValueError), ("", ValueError),
    ("event", ValueError), (7, TypeError), (None, TypeError)])
def test_any_other_kind_is_refused_with_a_reason(palace, kind, error):
    sing(palace, 7)
    clock(palace, 2026, 12, 10, 12)
    with pytest.raises(error, match="day, week, month (and|or) year"):
        palace.request_rollup(kind)
    assert inputs(palace) == []


def test_today_is_the_palace_clocks_day_as_the_hour_a_day_starts_makes_it(
        palace):
    sing(palace, 7, hour=22)
    # Monday 7 December ends at 04:00 on Tuesday, when the day starts.
    clock(palace, 2026, 12, 8, 3, 59)
    assert palace.request_rollup("day") == 0
    clock(palace, 2026, 12, 8, 4, 0)
    assert palace.request_rollup("day") == 2


@pytest.mark.parametrize("hour, due", [(0, []), (6, ["day:20261207"])])
def test_the_hour_a_day_starts_decides_when_a_day_has_ended(palace, hour,
                                                            due):
    palace.set_settings({"day_start_hour": hour})
    written(palace, Said("Jonah Price woke.", at(2026, 12, 8, 5)))
    clock(palace, 2026, 12, 8, 23)
    # 05:00 on Tuesday is Tuesday from midnight, which has not ended, and
    # Monday from 06:00, which has.
    assert palace.request_rollup("day") == 2 * len(due)
    assert pending(palace) == due


def test_a_row_after_midnight_belongs_to_the_day_before(palace):
    written(palace, Said("Jonah Price came home.", at(2026, 12, 8, 2, 30)))
    clock(palace, 2026, 12, 8, 12)
    assert palace.request_rollup("day") == 2
    assert pending(palace) == ["day:20261207"]
    prompt = palace.next_task().prompt
    assert ("Monday 7 December 2026, from 04:00 that day until 04:00 on "
            "Tuesday 8 December 2026") in prompt
    assert ('<row kind="episode" time="Tuesday 8 December 2026, 02:30">\n'
            "Jonah Price came home.\n</row>") in prompt


def test_the_database_failing_in_a_request_queues_nothing(palace,
                                                          monkeypatch):
    sing(palace, 7)
    clock(palace, 2026, 12, 10, 12)

    def full(self):
        raise StorageError("the database or disk is full")

    with monkeypatch.context() as patched:
        patched.setattr(SqliteUnit, "held_periods", full)
        with pytest.raises(StorageError, match="full") as raised:
            palace.request_rollup("day")
    assert isinstance(raised.value, MindPalaceError)
    assert inputs(palace) == []
    assert palace.request_rollup("day") == 2
    palace.close()
    with pytest.raises(ClosedError, match="closed"):
        palace.request_rollup("day")


# When a period is due.

def test_a_period_with_nothing_under_it_gets_no_task(palace):
    clock(palace, 2030, 1, 1, 12)
    for kind in KINDS:
        assert palace.request_rollup(kind) == 0
    assert palace.tasks() == []


def test_a_period_that_has_not_ended_is_not_due(palace):
    sing(palace, 7)
    clock(palace, 2026, 12, 14, 3, 59)
    assert palace.request_rollup("week") == 0
    clock(palace, 2026, 12, 14, 4, 0)
    assert palace.request_rollup("week") == 4


def test_a_current_summary_is_not_due_and_a_stale_one_is(palace):
    sing(palace, 7, 8)
    clock(palace, 2026, 12, 10, 12)
    assert palace.request_rollup("day") == 4
    run(palace)
    assert palace.request_rollup("day") == 0
    # A late row reaches Tuesday, and its summary is stale.
    written(palace, Dated("Jonah Price swam in the sea.", "2026-12-08",
                          told=at(2026, 12, 10, 9)))
    assert stale(palace) == {("day", "2026-12-08")}
    assert palace.request_rollup("day") == 2
    assert pending(palace) == ["day:20261208"]


def test_a_blank_summary_is_not_current(palace, key):
    sing(palace, 7)
    clock(palace, 2026, 12, 10, 12)
    assert palace.request_rollup("day") == 2
    run(palace)
    [task] = rollup_tasks(palace)
    # Written round the door: no output that holds only white space is
    # stored.
    with beside(palace, key) as unit:
        unit.put_summary("day", date(2026, 12, 7), " ", at(2026, 12, 10),
                         task["id"])
    assert palace.request_rollup("day") == 2


def test_a_day_holds_its_live_events_and_its_episodes_of_no_event(palace):
    written(
        palace,
        Said("Jonah Price packed the van.", at(2026, 12, 7, 8)),
        Said("Jonah Price drove to York.", at(2026, 12, 7, 9)),
        Said("Jonah Price waved to Marta.", at(2026, 12, 7, 9)),
        Said("Jonah Price sang at the station.", at(2026, 12, 7, 18)),
        # Known only to December: no day's row.
        Dated("Jonah Price read four books.", "2026-12",
              told=at(2026, 12, 7, 19)),
        events=[joined("Jonah Price moved to York.",
                       "Jonah Price packed the van.",
                       "Jonah Price drove to York.")])
    clock(palace, 2026, 12, 8, 12)
    assert palace.request_rollup("day") == 2
    rows = next_summary(palace).prompt.split("# Its rows")[1]
    # The event at the time of its last episode, before the episode of no
    # event at the same instant; the episodes it joined are its own.
    assert re.findall(r'<row kind="(\w+)" time="([^"]+)">\n(.*)\n</row>',
                      rows) == [
        ("event", "Monday 7 December 2026, 09:00",
         "Jonah Price moved to York."),
        ("episode", "Monday 7 December 2026, 09:00",
         "Jonah Price waved to Marta."),
        ("episode", "Monday 7 December 2026, 18:00",
         "Jonah Price sang at the station.")]


def test_a_replaced_episode_is_no_row_of_its_day(palace):
    written(palace, Said("Jonah Price ate soup.", at(2026, 12, 7, 12)),
            Said("Jonah Price ate stew, not soup.", at(2026, 12, 7, 12, 1),
                 kind="correction"),
            replacing={"Jonah Price ate stew, not soup.":
                       "Jonah Price ate soup."})
    clock(palace, 2026, 12, 8, 12)
    assert palace.request_rollup("day") == 2
    rows = palace.next_task().prompt.split("# Its rows")[1]
    assert rows.count("<row kind=") == 1
    assert "Jonah Price ate stew, not soup." in rows
    assert "Jonah Price ate soup." not in rows


def test_a_row_of_a_month_and_of_no_week_is_the_months_alone(palace):
    written(palace, Dated("Jonah Price moved to York.", "2026-03",
                          told=at(2026, 3, 20)))
    clock(palace, 2026, 6, 1, 12)
    for kind in ("day", "week"):
        assert palace.request_rollup(kind) == 0
    assert palace.request_rollup("month") == 1
    assert pending(palace) == ["month:202603"]
    prompts = {}
    run(palace, prompts=prompts)
    prompt = prompts["month:202603"]
    assert ("March 2026: the weeks from Monday 2 March 2026 to Sunday 5 "
            "April 2026") in prompt
    assert ('<row kind="episode" time="March 2026">\nJonah Price moved to '
            "York.\n</row>") in prompt.split(
                "# What belongs to the month and to no week")[1]
    assert prompt.split("# Its weeks")[1].count(
        "(Nothing is recorded in this week.)") == 5
    # The year waits for nothing more.
    clock(palace, 2027, 1, 5, 12)
    assert palace.request_rollup("year") == 1


def test_a_row_known_only_to_a_year_is_the_years_alone(palace):
    written(palace, Dated("Jonah Price learned to sail.", "2026",
                          told=at(2026, 6, 1)))
    clock(palace, 2027, 1, 5, 12)
    for kind in ("day", "week", "month"):
        assert palace.request_rollup(kind) == 0
    assert palace.request_rollup("year") == 1
    prompt = palace.next_task().prompt
    assert ('<row kind="episode" time="2026">\nJonah Price learned to sail.'
            "\n</row>") in prompt
    assert prompt.split("# Its months")[1].count(
        "(Nothing is recorded in this month.)") == 12


# The order of what is queued, and the cap.

def test_a_request_queues_at_most_the_cap_oldest_first(palace):
    sing(palace, *range(1, 21))
    clock(palace, 2026, 12, 22, 12)
    # Thirty by default: fifteen days, each its pass and its summary.
    assert palace.request_rollup("day") == 30
    assert pending(palace) == [f"day:202612{day:02d}" for day in range(1, 16)]
    run(palace)
    assert palace.request_rollup("day") == 10
    assert pending(palace) == [f"day:202612{day:02d}"
                               for day in range(16, 21)]


def test_more_due_than_the_cap_is_drained_and_each_written_once(palace):
    # Five fit two days: a third would need six, and the cap never cuts
    # between a day's pass and its summary.
    palace.set_settings({"rollup_max_tasks": 5})
    sing(palace, *range(1, 9))
    clock(palace, 2026, 12, 20, 12)
    counts, trace = [], []
    while True:
        counts.append(palace.request_rollup("day"))
        if not counts[-1]:
            break
        trace += run(palace)
    assert counts == [4, 4, 4, 4, 0]
    assert trace == [f"day:202612{day:02d}" for day in range(1, 9)]
    assert len(summaries(palace)) == 8
    assert once_each(palace)


def test_a_week_alone_queues_its_days_first_and_then_follows_them(palace):
    sing(palace, 7, 8, 9)
    clock(palace, 2026, 12, 14, 12)
    # The week is counted, its pattern step and its summary, and queued by
    # the last of its days.
    assert palace.request_rollup("week") == 8
    assert pending(palace) == ["day:20261207", "day:20261208",
                               "day:20261209"]
    assert {input["up_to"] for _, input in inputs(palace)} == {"week"}
    prompts = {}
    outputs = {f"day:202612{day:02d}": output("day", f"Day {day}.")
               for day in (7, 8, 9)}
    assert run(palace, outputs, prompts) == [
        "day:20261207", "day:20261208", "day:20261209",
        "pattern week:20261207", "week:20261207"]
    days = prompts["week:20261207"].split("# Its days")[1]
    assert [block.split("\n")[:2] for block in days.split("<day ")[1:]] == [
        ['date="Monday 7 December 2026">', "Day 7."],
        ['date="Tuesday 8 December 2026">', "Day 8."],
        ['date="Wednesday 9 December 2026">', "Day 9."],
        ['date="Thursday 10 December 2026">',
         "(Nothing is recorded on this day.)"],
        ['date="Friday 11 December 2026">',
         "(Nothing is recorded on this day.)"],
        ['date="Saturday 12 December 2026">',
         "(Nothing is recorded on this day.)"],
        ['date="Sunday 13 December 2026">',
         "(Nothing is recorded on this day.)"]]


def test_a_week_whose_days_are_written_is_queued_alone(palace):
    sing(palace, 7, 8)
    clock(palace, 2026, 12, 10, 12)
    assert palace.request_rollup("day") == 4
    run(palace)
    clock(palace, 2026, 12, 14, 12)
    # A week counts two, its pattern step, which the request queues in the
    # week's place, and its summary, which the pattern step queues.
    assert palace.request_rollup("week") == 2
    assert pending(palace) == ["week:20261207"]
    assert inputs(palace)[-1] == ("pattern", {"period": "week:20261207",
                                              "up_to": "week"})


def test_a_cap_stored_below_the_floor_is_read_as_the_floor(palace, key):
    # A cap of 1, set before the floor of 2 and kept by the store, which
    # takes any count from 1: read as 1, no day would ever fit.
    sing(palace, 7, 8)
    with beside(palace, key) as unit:
        unit.change_settings({"rollup_max_tasks": 1})
    assert palace._query("SELECT rollup_max_tasks FROM settings") == [(1,)]
    assert palace.settings()["rollup_max_tasks"] == 2
    clock(palace, 2026, 12, 10, 12)
    assert palace.request_rollup("day") == 2
    assert run(palace) == ["day:20261207"]
    assert palace.request_rollup("day") == 2
    assert run(palace) == ["day:20261208"]


def test_finer_tasks_for_a_coarser_kind_count_towards_the_cap(palace):
    palace.set_settings({"rollup_max_tasks": 10})
    sing(palace, 7, 8, 9, 14, 15, 16)
    clock(palace, 2026, 12, 21, 12)
    # Eight for the first week, its days and its own two; one of the
    # second's days fits, its pass and its summary, and the second week
    # waits.
    assert palace.request_rollup("week") == 10
    assert run(palace) == ["day:20261207", "day:20261208", "day:20261209",
                           "day:20261214", "pattern week:20261207",
                           "week:20261207"]
    assert palace.request_rollup("week") == 6
    assert run(palace) == ["day:20261215", "day:20261216",
                           "pattern week:20261214", "week:20261214"]


def test_a_chain_the_cap_cuts_is_drained_and_each_written_once(palace):
    palace.set_settings({"rollup_max_tasks": 9})
    sing(palace, *range(7, 14))
    clock(palace, 2026, 12, 15, 12)
    # A week of seven days needs sixteen tasks, a pass and a summary for
    # each day and the week's pattern step and summary; nine fit four days
    # and no more, since the cap never cuts between a day's pass and its
    # summary, and the week waits for the next request, so the days'
    # chains end with them.
    assert palace.request_rollup("week") == 8
    assert [input["up_to"] for _, input in inputs(palace)] == ["day"] * 4
    assert run(palace) == [f"day:202612{day:02d}" for day in range(7, 11)]
    assert palace.request_rollup("week") == 8
    assert run(palace) == ["day:20261211", "day:20261212", "day:20261213",
                           "pattern week:20261207", "week:20261207"]
    assert palace.request_rollup("week") == 0
    assert len(summaries(palace)) == 8
    assert once_each(palace)


# A period whose task holds it.

def test_a_period_whose_task_is_pending_running_or_failed_gets_no_second(
        palace):
    sing(palace, 7)
    clock(palace, 2026, 12, 10, 12)
    assert palace.request_rollup("day") == 2
    # The day's pass holds it as its summary does.
    assert palace.request_rollup("day") == 0
    task = palace.next_task()
    assert task.kind == "rollup_day"
    assert palace.request_rollup("day") == 0
    palace.fail_task(task.id, "failed")
    assert palace.next_task().id == task.id
    palace.fail_task(task.id, "failed again")
    # A failed task holds its period until retry_task.
    assert palace.request_rollup("day") == 0
    palace.retry_task(task.id)
    assert palace.request_rollup("day") == 0
    assert run(palace) == ["day:20261207"]
    assert once_each(palace)


def test_a_failed_task_holds_its_period_and_what_waits_on_it(palace):
    # A period whose output is always refused costs its calls once, and
    # not at every request, and its week waits for it.
    sing(palace, 7, 8)
    clock(palace, 2026, 12, 14, 12)
    assert palace.request_rollup("day") == 4
    first = palace.next_task()
    palace.fail_task(first.id, "failed")
    assert palace.next_task().id == first.id
    palace.fail_task(first.id, "failed again")
    assert run(palace) == ["day:20261208"]
    for kind in KINDS:
        assert palace.request_rollup(kind) == 0
    assert palace.next_task() is None
    [failed] = palace.tasks(state="failed")
    assert failed["id"] == first.id
    palace.retry_task(first.id)
    assert run(palace) == ["day:20261207"]
    assert palace.request_rollup("week") == 2
    assert run(palace) == ["pattern week:20261207", "week:20261207"]


def test_a_request_made_twice_is_harmless(palace):
    sing(palace, 7, 8)
    clock(palace, 2026, 12, 14, 12)
    assert palace.request_rollup("week") == 6
    assert palace.request_rollup("week") == 0
    assert run(palace) == ["day:20261207", "day:20261208",
                           "pattern week:20261207", "week:20261207"]
    assert palace.request_rollup("week") == 0
    assert once_each(palace)


def test_a_week_waits_for_days_another_request_queued(palace):
    sing(palace, 7, 8)
    clock(palace, 2026, 12, 14, 12)
    assert palace.request_rollup("day") == 4
    # Its days are in flight for a request that goes no further, so the
    # week waits for a request of its own.
    assert palace.request_rollup("week") == 0
    assert run(palace) == ["day:20261207", "day:20261208"]
    assert palace.request_rollup("week") == 2


def test_a_consolidations_task_is_taken_before_a_rollups(palace):
    sing(palace, 1, 2)
    clock(palace, 2026, 12, 10, 23)
    assert palace.request_rollup("week") == 6
    first = palace.next_task()
    assert first.kind == "rollup_day"
    # A wrap-up begins while a rollup's call is out, and the rollups
    # queued before it wait for the whole of its consolidation, the
    # week's pattern step its finished day queues included.
    consolidation = begun(palace, Said("Jonah Price sang on the bus.",
                                       at(2026, 12, 10, 20)))
    assert palace.complete_task(first.id, '{"summary": "Day 1."}')
    assert run(palace) == ["extract 1", "decide 1", "day:20261202",
                           "pattern week:20261130", "week:20261130"]
    assert palace.consolidation(consolidation)["state"] == "done"


# Stale summaries whose periods hold nothing now.

@pytest.fixture
def emptied(palace, monkeypatch):
    """Sunday 13 December's one row and Monday 14 December's, summarised
    to their month, and then joined into one event of Monday's: Sunday,
    and its week, hold nothing now, and their summaries are stale. Gives
    the calls made to remove a summary from then on."""
    decide = held_back(
        palace, Said("Jonah Price packed the van.", at(2026, 12, 13, 20)),
        Said("Jonah Price drove to York.", at(2026, 12, 14, 9)),
        events=[joined("Jonah Price moved to York.",
                       "Jonah Price packed the van.",
                       "Jonah Price drove to York.")])
    palace._clock = lambda: AFTER_2026
    assert palace.request_rollup("month") == 9
    run(palace)
    palace.retry_task(decide)
    assert run(palace) == ["decide 1", "update Jonah Price"]
    assert stale(palace) == {
        ("day", "2026-12-13"), ("week", "2026-12-07"),
        ("day", "2026-12-14"), ("week", "2026-12-14"),
        ("month", "2026-12-07")}
    return calls_to(monkeypatch, "remove_summary")


def test_a_request_removes_the_stale_summaries_of_emptied_periods_finer_first(
        palace, emptied):
    assert palace.request_rollup("month") == 5
    # Removed in code, with no call: the day, then its week.
    assert emptied == [("day", date(2026, 12, 13)),
                       ("week", date(2026, 12, 7))]
    assert set(summaries(palace)) == {
        ("day", "2026-12-14"), ("week", "2026-12-14"),
        ("month", "2026-12-07")}
    assert pending(palace) == ["day:20261214"]
    assert run(palace) == ["day:20261214", "week:20261214", "month:202612"]
    assert stale(palace) == set()


def test_the_database_failing_at_a_requests_second_removal_undoes_the_first(
        palace, emptied, monkeypatch):
    before = summaries(palace)
    remove = SqliteUnit.remove_summary

    def second_fails(self, *arguments):
        # The first removal is made and counted; the second fails.
        if len(emptied) == 1:
            raise StorageError("the database or disk is full")
        return remove(self, *arguments)

    with monkeypatch.context() as patched:
        patched.setattr(SqliteUnit, "remove_summary", second_fails)
        with pytest.raises(StorageError, match="full"):
            palace.request_rollup("month")
    assert len(emptied) == 1
    assert summaries(palace) == before
    assert pending(palace) == []
    assert palace.request_rollup("month") == 5
    assert run(palace) == ["day:20261214", "week:20261214", "month:202612"]
    assert set(summaries(palace)) == {
        ("day", "2026-12-14"), ("week", "2026-12-14"),
        ("month", "2026-12-07")}


def test_the_database_failing_at_a_requests_second_task_queues_none(
        palace, monkeypatch):
    sing(palace, 7, 8)
    clock(palace, 2026, 12, 14, 12)
    queued = calls_to(monkeypatch, "add_task")
    add = SqliteUnit.add_task

    def second_fails(self, *arguments, **keywords):
        # The first task is queued and counted; the second fails.
        if len(queued) == 1:
            raise StorageError("the database or disk is full")
        return add(self, *arguments, **keywords)

    with monkeypatch.context() as patched:
        patched.setattr(SqliteUnit, "add_task", second_fails)
        with pytest.raises(StorageError, match="full"):
            palace.request_rollup("week")
    assert len(queued) == 1
    assert inputs(palace) == []
    assert palace.request_rollup("week") == 6
    assert run(palace) == ["day:20261207", "day:20261208",
                           "pattern week:20261207", "week:20261207"]


def test_a_request_removes_those_of_its_kind_and_finer_alone(palace,
                                                             emptied):
    assert palace.request_rollup("day") == 2
    assert emptied == [("day", date(2026, 12, 13))]
    assert ("week", "2026-12-07") in stale(palace)
    # The week's day is in flight, so the week is queued no task.
    assert palace.request_rollup("week") == 0
    assert emptied[1:] == [("week", date(2026, 12, 7))]
    assert ("week", "2026-12-07") not in summaries(palace)


# What a request leaves alone.

def test_a_request_writes_no_summary_and_no_read_marks_one_stale(palace):
    written(palace, Said("Jonah Price sang.", at(2026, 12, 7)),
            Said("Jonah Price swam.", at(2026, 12, 14)),
            Dated("Jonah Price read four books.", "2026-12",
                  told=at(2026, 12, 14, 13)))
    palace._clock = lambda: AFTER_2026
    assert palace.request_rollup("year") == 10
    run(palace)
    before = summaries(palace)
    assert len(before) == 6 and stale(palace) == set()
    palace.read_messages()
    palace.tasks()
    palace.tasks(state="done")
    palace.settings()
    palace.consolidation(1)
    assert palace.next_task() is None
    for kind in KINDS:
        assert palace.request_rollup(kind) == 0
    assert summaries(palace) == before
    written(palace, Dated("Jonah Price ran.", "2026-12-07",
                          told=at(2027, 1, 5, 9)))
    marked = summaries(palace)
    assert palace.request_rollup("year") == 6
    assert summaries(palace) == marked


# The dates that are easy to get wrong.

def test_a_week_across_two_months_and_two_years_is_its_mondays(palace):
    written(palace, Said("Jonah Price saw the year out.",
                         at(2026, 12, 31, 23)),
            Said("Jonah Price swam in the sea.", at(2027, 1, 2, 11)))
    clock(palace, 2027, 1, 4, 12)
    assert palace.request_rollup("week") == 6
    prompts = {}
    assert run(palace, prompts=prompts) == [
        "day:20261231", "day:20270102", "pattern week:20261228",
        "week:20261228"]
    assert ("The week from Monday 28 December 2026 to Sunday 3 January "
            "2027") in prompts["week:20261228"]
    # It belongs to December 2026, and so to 2026, which have both ended.
    assert palace.request_rollup("month") == 1
    assert pending(palace) == ["month:202612"]
    run(palace)
    assert palace.request_rollup("year") == 1
    run(palace)
    assert set(summaries(palace)) == {
        ("day", "2026-12-31"), ("day", "2027-01-02"), ("week", "2026-12-28"),
        ("month", "2026-12-07"), ("year", "2026-01-05")}


def test_a_day_before_the_first_monday_belongs_to_the_month_before(palace):
    written(palace, Said("Jonah Price baked bread.", at(2026, 12, 6, 10)))
    clock(palace, 2026, 12, 8, 12)
    assert palace.request_rollup("month") == 5
    assert run(palace) == ["day:20261206", "week:20261130", "month:202611"]
    assert ("month", "2026-11-02") in summaries(palace)


def test_a_year_begins_on_the_first_monday_of_january(palace):
    written(palace, Said("Jonah Price made a wish.", at(2027, 1, 1, 0, 30)),
            Said("Jonah Price went back to work.", at(2027, 1, 4, 9)))
    clock(palace, 2028, 1, 3, 12)
    # 1 January 2027, a Friday, after midnight and before 04:00, belongs
    # to 31 December 2026, and so to 2026; 4 January 2027, a Monday,
    # begins 2027.
    assert palace.request_rollup("year") == 12
    trace = run(palace)
    for chain in (["day:20261231", "week:20261228", "month:202612",
                   "year:2026"],
                  ["day:20270104", "week:20270104", "month:202701",
                   "year:2027"]):
        assert [trace.index(period) for period in chain] == sorted(
            trace.index(period) for period in chain)
    assert {key for key in summaries(palace) if key[0] == "year"} == {
        ("year", "2026-01-05"), ("year", "2027-01-04")}


def test_a_leap_day_is_written_into_its_week_and_february(palace):
    written(palace, Said("Jonah Price jumped for joy.", at(2028, 2, 29)))
    # February's last week ends on Sunday 5 March 2028.
    clock(palace, 2028, 3, 6, 3, 59)
    assert palace.request_rollup("month") == 0
    clock(palace, 2028, 3, 6, 4, 0)
    assert palace.request_rollup("month") == 5
    assert run(palace) == ["day:20280229", "week:20280228", "month:202802"]
    assert set(summaries(palace)) == {("day", "2028-02-29"),
                                      ("week", "2028-02-28"),
                                      ("month", "2028-02-07")}


def test_a_clock_going_back_moves_no_day(palace):
    # The clocks go back at 02:00 on 25 October 2026: 01:30 comes twice.
    moments = (datetime(2026, 10, 24, 22, 0, tzinfo=LONDON_SUMMER),
               datetime(2026, 10, 25, 1, 30, tzinfo=LONDON_SUMMER),
               datetime(2026, 10, 25, 1, 30, tzinfo=LONDON_WINTER))
    written(palace, *(Said(f"Jonah Price was awake at {moment.isoformat()}.",
                           moment) for moment in moments))
    clock(palace, 2026, 10, 25, 3, 30, tz=LONDON_WINTER)
    assert palace.request_rollup("day") == 0
    clock(palace, 2026, 10, 25, 4, 0, tz=LONDON_WINTER)
    assert palace.request_rollup("day") == 2
    prompt = next_summary(palace).prompt
    assert prompt.split("# Its rows")[1].count("Jonah Price was awake at") \
        == 3
    assert "Saturday 24 October 2026, from 04:00" in prompt


def test_a_clock_going_forward_moves_no_day(palace):
    # The clocks go forward at 01:00 on 28 March 2027: 01:30 never comes.
    written(palace,
            Said("Jonah Price read late.",
                 datetime(2027, 3, 28, 0, 30, tzinfo=LONDON_WINTER)),
            Said("Jonah Price read later still.",
                 datetime(2027, 3, 28, 3, 30, tzinfo=LONDON_SUMMER)))
    clock(palace, 2027, 3, 28, 3, 59, tz=LONDON_SUMMER)
    assert palace.request_rollup("day") == 0
    clock(palace, 2027, 3, 28, 4, 0, tz=LONDON_SUMMER)
    assert palace.request_rollup("day") == 2
    assert pending(palace) == ["day:20270327"]
    assert next_summary(palace).prompt.split("# Its rows")[1].count(
        "Jonah Price read") == 2
