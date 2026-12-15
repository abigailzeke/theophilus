"""Summaries marked stale: the periods a row belongs to, and, through the
door, each write of EXTRACT and DECIDE that adds a row to a summarised
period marking that period's summary and every summary above it, in the
unit that stores the output. The summaries are written through the door
too: an earlier session's rows rolled up to their years before S1 is
consolidated, and written again while S1's DECIDE is held back."""

import json
from datetime import date

import pytest
from session_fixtures import (
    S1,
    USER,
    Ent,
    Ep,
    Msg,
    episode,
)
from shared_support import at
from consolidation_runner import as_output, record
from rollup_support import AFTER_2026, Dated, Said, counted, run, written

from mindpalace.logic.staleness import periods_of

YEAR = ("year", date(2026, 1, 5))


# The periods a row belongs to.

@pytest.mark.parametrize("row, periods", [
    (("day", date(2026, 12, 8)),
     [("day", date(2026, 12, 8)), ("week", date(2026, 12, 7)),
      ("month", date(2026, 12, 7)), YEAR]),
    # A week belongs to the month of its Monday.
    (("day", date(2026, 12, 1)),
     [("day", date(2026, 12, 1)), ("week", date(2026, 11, 30)),
      ("month", date(2026, 11, 2)), YEAR]),
    # A row of a week belongs to no day, and one of a month or a year to
    # no day or week: that period alone, and those above it.
    (("week", date(2026, 11, 30)),
     [("week", date(2026, 11, 30)), ("month", date(2026, 11, 2)), YEAR]),
    (("month", date(2026, 3, 2)), [("month", date(2026, 3, 2)), YEAR]),
    (YEAR, [YEAR]),
], ids=["day", "a week of the month before", "week", "month", "year"])
def test_a_row_belongs_to_its_period_and_every_period_above_it(
        row, periods):
    assert periods_of([row]) == periods


def test_several_rows_give_each_period_once():
    assert periods_of([("day", date(2026, 12, 8)),
                       ("day", date(2026, 12, 9)),
                       ("month", date(2026, 3, 2))]) == [
        ("day", date(2026, 12, 8)), ("week", date(2026, 12, 7)),
        ("month", date(2026, 12, 7)), YEAR, ("day", date(2026, 12, 9)),
        ("month", date(2026, 3, 2))]
    assert periods_of([]) == []


# Through the door.

# S1's EXTRACT stores rows of Monday 7 December 2026 and of March 2026. The
# earlier session's rows fall in those periods, and in periods of their
# own that nothing of S1 reaches: Sunday 6 December, with its week and
# November, and 2025.
SUMMARISED = (
    ("day", date(2026, 12, 7)), ("week", date(2026, 12, 7)),
    ("month", date(2026, 12, 7)), YEAR, ("month", date(2026, 3, 2)),
    ("day", date(2026, 12, 6)), ("week", date(2026, 11, 30)),
    ("month", date(2026, 11, 2)), ("year", date(2025, 1, 6)),
)

EARLIER = (
    Said("Jonah Price sang at the depot.", at(2026, 12, 7, 9)),
    Dated("Jonah Price read in March.", "2026-03", told=at(2026, 12, 7, 10)),
    Said("Jonah Price baked bread.", at(2026, 12, 6, 10)),
    Dated("Jonah Price learned to sail.", "2025", told=at(2026, 12, 7, 11)),
)


def summaries(palace):
    return {(kind, date.fromisoformat(first_day))
            for kind, first_day in palace._query(
                "SELECT kind, first_day FROM summaries")}


def stale(palace):
    return {(kind, date.fromisoformat(first_day))
            for kind, first_day in palace._query(
                "SELECT kind, first_day FROM summaries WHERE stale = 1")}


def written_again(palace, decide):
    """Every summary S1's EXTRACT made stale written again through the
    door while its DECIDE is held back: failed twice, the rollups worked,
    then retried and taken again, so that only the DECIDE's writes mark
    them."""
    palace.fail_task(decide.id, "held back")
    assert palace.next_task().id == decide.id
    palace.fail_task(decide.id, "held back again")
    # Five summaries, the pass of the one day among them and the pattern
    # step of the one week.
    assert palace.request_rollup("year") == 7
    run(palace)
    assert stale(palace) == set()
    palace.retry_task(decide.id)
    again = palace.next_task()
    assert again.id == decide.id
    return again


@pytest.fixture
def extract(palace):
    """The earlier session's rows written and rolled up to their years,
    every period of SUMMARISED summarised; then S1 recorded and begun, and
    its EXTRACT running."""
    written(palace, *EARLIER)
    palace._clock = lambda: AFTER_2026
    assert palace.request_rollup("year") == counted(SUMMARISED)
    run(palace)
    assert summaries(palace) == set(SUMMARISED)
    assert stale(palace) == set()
    record(palace, S1)
    palace.begin_consolidation(S1.id)
    task = palace.next_task()
    assert task.kind == "extract"
    return task


def test_an_extract_marks_the_periods_its_episodes_fall_in(palace,
                                                         extract):
    assert palace.complete_task(
        extract.id, as_output(palace, S1.id, S1.extract[0])) is True
    assert stale(palace) == {
        ("day", date(2026, 12, 7)), ("week", date(2026, 12, 7)),
        ("month", date(2026, 12, 7)), YEAR, ("month", date(2026, 3, 2))}


def test_an_extract_of_a_month_marks_no_day_or_week(palace, extract):
    output = {"new_entities": [], "episodes": [
        episode("Jonah Price moved.", [Ent(USER)], Msg("moved to Fenwick"),
                "2026-03")]}
    assert palace.complete_task(extract.id,
                                as_output(palace, S1.id, output)) is True
    assert stale(palace) == {("month", date(2026, 3, 2)), YEAR}


def test_an_extract_of_a_weekend_marks_its_week_and_neither_of_its_days(
        palace, extract):
    # Saturday 5 and Sunday 6 December 2026 are in the week of Monday 30
    # November, which belongs to November. Sunday's own summary stands.
    output = {"new_entities": [], "episodes": [
        episode("Jonah Price walked the canal path.", [Ent(USER)],
                Msg("moved to Fenwick"),
                {"from": "2026-12-05", "to": "2026-12-06"})]}
    assert palace.complete_task(extract.id,
                                as_output(palace, S1.id, output)) is True
    assert stale(palace) == {("week", date(2026, 11, 30)),
                             ("month", date(2026, 11, 2)), YEAR}
    assert ("day", date(2026, 12, 6)) in summaries(palace)


def test_an_extract_that_stores_nothing_marks_nothing(palace, extract):
    assert palace.complete_task(
        extract.id, '{"new_entities": [], "episodes": []}') is True
    assert stale(palace) == set()


def test_an_output_refused_marks_nothing(palace, extract):
    output = {"new_entities": [], "episodes": [
        episode("Jonah Price moved.", [99], 1, "2026-03")]}
    assert palace.complete_task(extract.id, json.dumps(output)) is False
    assert stale(palace) == set()


def test_a_decide_marks_its_events_period_and_its_episodes(palace,
                                                          extract):
    palace.complete_task(extract.id,
                         as_output(palace, S1.id, S1.extract[0]))
    decide = written_again(palace, palace.next_task())
    # Each event is a row of its period: the move, in March 2026, and the
    # depot, said on 7 December.
    output = {"events": [
        {"text": "Jonah Price moved to Fenwick in March 2026.",
         "episodes": [Ep("moved to Fenwick")], "entities": [Ent(USER)],
         "pairs": []},
        {"text": "Jonah Price's depot is short-staffed.",
         "episodes": [Ep("short-staffed")], "entities": [Ent(USER)],
         "pairs": []}]}
    assert palace.complete_task(decide.id,
                                as_output(palace, S1.id, output)) is True
    assert stale(palace) == {
        ("month", date(2026, 3, 2)), YEAR, ("day", date(2026, 12, 7)),
        ("week", date(2026, 12, 7)), ("month", date(2026, 12, 7))}


def test_a_decide_with_no_event_marks_nothing(palace, extract):
    palace.complete_task(extract.id,
                         as_output(palace, S1.id, S1.extract[0]))
    decide = written_again(palace, palace.next_task())
    assert palace.complete_task(decide.id, '{"events": []}') is True
    assert stale(palace) == set()


def test_an_episode_of_one_day_joining_an_event_of_another_marks_both(
        palace, extract):
    palace.complete_task(extract.id,
                         as_output(palace, S1.id, S1.extract[0]))
    decide = written_again(palace, palace.next_task())
    # The event takes the range of its latest episode, a moment on 7
    # December; the move, in March, leaves the episodes of no event of
    # March.
    output = {"events": [
        {"text": "Jonah Price moved to Fenwick and works at the depot.",
         "episodes": [Ep("moved to Fenwick"), Ep("short-staffed")],
         "entities": [Ent(USER)], "pairs": []}]}
    assert palace.complete_task(decide.id,
                                as_output(palace, S1.id, output)) is True
    assert palace._query(
        "SELECT period_kind, period_first_day FROM events") == [
        ("day", "2026-12-07")]
    assert stale(palace) == {
        ("day", date(2026, 12, 7)), ("week", date(2026, 12, 7)),
        ("month", date(2026, 12, 7)), YEAR, ("month", date(2026, 3, 2))}
