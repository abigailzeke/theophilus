"""Rollups over the invented sessions of session_fixtures.py,
consolidated by the runner, with the outputs of rollup_period_fixtures.py
standing in for the model: a year requested first, which writes every
summary under it finest first and then itself; a late addition to a day
already summarised, which marks it stale with what is above it, so that
neither retrieve nor a session's context gives them, and the requests that
write them again, finer first; and what the prompt of the week that holds
the apple at lunch and, a day later, the stomach ache gives of the week,
its days, its own rows, its patterns and the user and the agent, which
rollup_week_blocks.txt holds and the last test makes again.

The sessions are consolidated with their own outputs, s-3's correction
resolved, so that March holds nothing once the move of s-1 is replaced.
Each day's pass, which comes before its summary, finds nothing to add."""

import re
from datetime import datetime
from pathlib import Path

import pytest
from session_fixtures import CET, SESSIONS
from rollup_period_fixtures import (
    AFTER_THE_YEAR,
    BUS,
    D7,
    D8,
    D10,
    DECEMBER,
    REBUILT,
    S4,
    SUMMARIES,
    W7,
    YEAR,
)
from consolidation_runner import consolidate, section
from rollup_support import (
    next_summary,
    passes,
    pending,
    rollup_tasks,
    run,
    stale,
    summaries,
)

SAMPLE = Path(__file__).with_name("rollup_week_blocks.txt")

SAMPLE_HEADER = """\
What the prompt of a week's rollup task gives the model, for the week from
Monday 7 December 2026, after the three invented sessions of
session_fixtures.py were consolidated and their days
summarised with the outputs of rollup_period_fixtures.py. Monday holds the
apple at lunch, and Tuesday, a day later, the stomach ache: two things that
nothing joins. test_rollups_of_the_fixtures.py makes them again and
compares. The blocks follow the line of equals signs as the prompt gives
them, the week, its days, the rows that belong to the week and to no day,
of which it has none, its patterns, of which it has none either, since the
stomach ache and its end are one condition, and the user and the agent,
without the template's own words.

========================================

"""

# The blocks of the prompt that code lays out.
GIVEN = ("period", "days", "own_rows", "patterns", "user")

# The periods a request for the year queues at once, oldest first: the
# finest of each chain, a day as its pass.
QUEUED = ["month:202602", "day:20261207", "day:20261208", "day:20261210"]

# Every task of the sessions' rollups that is answered, in the order it is
# taken: the finest first, oldest first, and each coarser one after the
# last of what it waits for. Each day's pass comes before its summary, and
# every day has something for its pass to read: two episodes of no event
# or more, or one and an event; and the week's pattern step comes before
# its summary, its episodes starting on three days.
ORDER = ["month:202602", "decide day:20261207", "decide day:20261208",
         "decide day:20261210", "day:20261207", "day:20261208",
         "day:20261210", "pattern week:20261207", "week:20261207",
         "month:202612", "year:2026"]

FIRST_DAYS = {"day:20261207": ("day", "2026-12-07"),
              "day:20261208": ("day", "2026-12-08"),
              "day:20261210": ("day", "2026-12-10"),
              "week:20261207": ("week", "2026-12-07"),
              "month:202602": ("month", "2026-02-02"),
              "month:202612": ("month", "2026-12-07"),
              "year:2026": ("year", "2026-01-05")}

# The periods S4's late row reaches, each by its kind and first day.
REACHED = {("day", "2026-12-08"), ("week", "2026-12-07"),
           ("month", "2026-12-07"), ("year", "2026-01-05")}


@pytest.fixture
def consolidated(palace):
    palace._clock = lambda: datetime(2026, 12, 10, 23, 0, tzinfo=CET)
    for session in SESSIONS:
        consolidation, _, _ = consolidate(palace, session)
        assert palace.consolidation(consolidation)["state"] == "done"
    palace._clock = lambda: AFTER_THE_YEAR
    return palace


@pytest.fixture
def rolled_up(consolidated):
    assert consolidated.request_rollup("year") == 11
    assert run(consolidated, SUMMARIES) == ORDER
    return consolidated


def late(palace):
    """S4, told on 6 January 2027, consolidated whole."""
    palace._clock = lambda: datetime(2027, 1, 6, 20, 0, tzinfo=CET)
    consolidation, _, _ = consolidate(palace, S4)
    assert palace.consolidation(consolidation)["state"] == "done"


def test_a_year_requested_first_writes_what_is_under_it_finest_first(
        consolidated):
    # The year waits for its months, December for its week, and the week
    # for its days: the finest are queued at once, oldest first, and each
    # coarser task follows the last of what it waits for. A day counts
    # two, its pass and its summary, and the week two, its pattern step and
    # its summary.
    assert consolidated.request_rollup("year") == 11
    assert pending(consolidated) == QUEUED
    assert run(consolidated, SUMMARIES) == ORDER
    # One summary for each period, each one task, done.
    stored = summaries(consolidated)
    assert set(stored) == set(FIRST_DAYS.values())
    for period, key in FIRST_DAYS.items():
        assert stored[key] == (SUMMARIES[period]["summary"], False), \
            period
    tasks = rollup_tasks(consolidated)
    assert len(tasks) == 7
    assert {task["state"] for task in tasks} == {"done"}
    assert [task["state"] for task in passes(consolidated)] == ["done"] * 3
    # Then every kind, requested in turn, finds nothing left to do.
    for kind in ("month", "week", "day", "year"):
        assert consolidated.request_rollup(kind) == 0


def test_no_sentence_of_any_summary_joins_the_apple_to_the_stomach_ache(
        rolled_up):
    for text, _ in summaries(rolled_up).values():
        for sentence in re.split(r"(?<=\.) ", text):
            assert not ("apple" in sentence and "stomach" in sentence), \
                sentence


def test_a_late_addition_marks_its_day_and_what_is_above_it_stale(
        rolled_up):
    before = summaries(rolled_up)
    late(rolled_up)
    assert stale(rolled_up) == REACHED
    # Marked, not changed: the old text stays until it is written again,
    # and neither retrieve nor a new session's context gives it meanwhile.
    assert {key: text for key, (text, _) in
            summaries(rolled_up).items()} == {
        key: text for key, (text, _) in before.items()}
    assert "day" not in {row.kind for row in rolled_up.retrieve(
        date="2026-12-08")}
    assert "out of date" in rolled_up.retrieve(of="week:20261207")[1].text
    assert "Tuesday 8 December 2026: its summary is out of date" in \
        rolled_up.build_context("s-9", datetime(
            2026, 12, 13, 20, 0, tzinfo=CET))[4].text


def test_the_next_requests_write_them_again_finer_first(rolled_up):
    late(rolled_up)
    rolled_up._clock = lambda: datetime(2027, 1, 7, 10, 0, tzinfo=CET)
    outputs = SUMMARIES | REBUILT
    # A week alone writes its stale day first, its pass before it, finds
    # its patterns again, and leaves December and the year stale for their
    # own requests.
    assert rolled_up.request_rollup("week") == 4
    assert run(rolled_up, outputs) == ["decide day:20261208", "day:20261208",
                                       "pattern week:20261207",
                                       "week:20261207"]
    assert stale(rolled_up) == {("month", "2026-12-07"),
                                ("year", "2026-01-05")}
    assert rolled_up.request_rollup("month") == 1
    assert run(rolled_up, outputs) == ["month:202612"]
    assert rolled_up.request_rollup("year") == 1
    assert run(rolled_up, outputs) == ["year:2026"]
    after = summaries(rolled_up)
    assert stale(rolled_up) == set()
    assert after[("day", "2026-12-08")][0] == f"{BUS} {D8}"
    for key in REACHED - {("day", "2026-12-08")}:
        assert "took the bus to the depot" in after[key][0]
    # Written in place: still one summary for each period.
    assert len(after) == 7


def test_a_year_requested_after_a_late_addition_writes_all_four_again(
        rolled_up):
    late(rolled_up)
    assert rolled_up.request_rollup("year") == 6
    prompts = {}
    assert run(rolled_up, SUMMARIES | REBUILT, prompts) == [
        "decide day:20261208", "day:20261208", "pattern week:20261207",
        "week:20261207", "month:202612", "year:2026"]
    # The day's prompt held the bus, the late row, among the day's own.
    assert BUS in prompts["day:20261208"].split("# Its rows")[1]
    assert stale(rolled_up) == set()


def week_prompt(consolidated):
    """The prompt the week's task sends, once its days are written."""
    assert consolidated.request_rollup("day") == 6
    assert run(consolidated, SUMMARIES) == ORDER[1:7]
    assert consolidated.request_rollup("week") == 2
    return next_summary(consolidated).prompt


def test_the_week_prompt_gives_the_apple_and_the_stomach_ache_apart(
        consolidated):
    prompt = week_prompt(consolidated)
    days = prompt.split("# Its days")[1]
    monday = days.split('<day date="Monday 7 December 2026">')[1].split(
        "</day>")[0]
    tuesday = days.split('<day date="Tuesday 8 December 2026">')[1].split(
        "</day>")[0]
    assert "apple" in monday and "stomach" not in monday
    assert "stomach ache" in tuesday and "apple" not in tuesday
    assert D7 in monday and D8 in tuesday and D10 in days
    # Seven days, those with nothing recorded said to have nothing.
    assert days.count("<day date=") == 7
    assert days.count("(Nothing is recorded on this day.)") == 4
    assert "never that one followed from the other" in prompt
    assert W7 not in prompt and DECEMBER not in prompt and YEAR not in prompt


def given(prompt):
    """What a prompt gives in each of its blocks, as the sample holds
    them: what code lays out, and none of the template's own words."""
    return "\n\n".join(f"<{tag}>\n{section(prompt, tag)}\n</{tag}>"
                       for tag in GIVEN)


def test_what_the_week_prompt_gives_is_the_sample(consolidated):
    assert f"{SAMPLE_HEADER}{given(week_prompt(consolidated))}\n" == \
        SAMPLE.read_text(encoding="utf-8")
