"""Summaries, for every adapter: a summary written is read back as it was,
not stale; a second one for its period takes its place; they come by first
day and then by kind from day to year, all or of one kind; only those that
exist and are current are marked stale, and counted; only a stale one is
removed; and each write the rules of the record forbid, or that names a
task which does not exist, is refused."""

from datetime import date, datetime, timedelta, timezone

import pytest

from mindpalace.errors import WriteRefusedError
from mindpalace.store.port import Summary

SGT = timezone(timedelta(hours=8))
NOON = datetime(2026, 12, 7, 12, 0, tzinfo=SGT)
LATER = datetime(2026, 12, 8, 9, 0, tzinfo=timezone.utc)

# The seventh of December 2026 is a Monday, the first in its month, so a
# day, a week and a month are all kept under it; the year 2026 is kept
# under the fifth of January, its first Monday.
MONDAY = date(2026, 12, 7)
NOVEMBER = date(2026, 11, 2)
YEAR = date(2026, 1, 5)


@pytest.fixture
def tasks(store):
    with store.write() as unit:
        return [unit.add_task("rollup_day", {}, NOON) for _ in range(2)]


def put(store, kind, first_day, task, text="A quiet day.", written=NOON):
    with store.write() as unit:
        unit.put_summary(kind, first_day, text, written, task)


def everything(store):
    with store.read() as unit:
        return unit.summaries()


def refused(store, write, *values):
    before = everything(store)
    with pytest.raises(WriteRefusedError) as error:
        with store.write() as unit:
            write(unit)
    assert str(error.value)
    for value in values:
        assert str(value) not in str(error.value)
    assert everything(store) == before


def test_an_empty_record_has_no_summary(store):
    with store.read() as unit:
        assert unit.summaries() == ()
        assert unit.summaries("week") == ()


def test_a_summary_is_read_back_as_it_was_written_and_not_stale(
        store, tasks):
    put(store, "week", MONDAY, tasks[0], "Ada sailed all week.", LATER)
    with store.read() as unit:
        assert unit.summaries() == (Summary(
            kind="week", first_day=MONDAY, text="Ada sailed all week.",
            stale=False, written=LATER, task=tasks[0]),)
        assert unit.summaries()[0].written.utcoffset() == timedelta(0)


def test_a_second_summary_of_a_period_takes_the_place_of_the_first(
        store, tasks):
    put(store, "week", MONDAY, tasks[0], "First.")
    with store.write() as unit:
        assert unit.mark_stale([("week", MONDAY)]) == 1
    put(store, "week", MONDAY, tasks[1], "Second.", LATER)
    with store.read() as unit:
        assert unit.summaries() == (Summary(
            kind="week", first_day=MONDAY, text="Second.", stale=False,
            written=LATER, task=tasks[1]),)


def test_summaries_come_by_first_day_then_from_day_to_year(store, tasks):
    for kind, first_day in (("month", MONDAY), ("year", YEAR),
                            ("day", date(2026, 12, 8)), ("day", MONDAY),
                            ("month", NOVEMBER), ("week", MONDAY)):
        put(store, kind, first_day, tasks[0])
    with store.read() as unit:
        assert [(s.kind, s.first_day) for s in unit.summaries()] == [
            ("year", YEAR), ("month", NOVEMBER), ("day", MONDAY),
            ("week", MONDAY), ("month", MONDAY), ("day", date(2026, 12, 8))]
        assert [s.first_day for s in unit.summaries("month")] == \
            [NOVEMBER, MONDAY]
        assert [s.first_day for s in unit.summaries("day")] == \
            [MONDAY, date(2026, 12, 8)]
        assert unit.summaries("fortnight") == ()


def test_only_summaries_that_exist_and_are_current_are_marked_stale(
        store, tasks):
    put(store, "day", MONDAY, tasks[0])
    put(store, "week", MONDAY, tasks[0])
    put(store, "month", NOVEMBER, tasks[0])
    with store.write() as unit:
        assert unit.mark_stale([("day", MONDAY), ("week", MONDAY),
                                ("year", YEAR), ("day", date(2026, 12, 9)),
                                ("day", MONDAY)]) == 2
        assert unit.mark_stale([("day", MONDAY), ("month", NOVEMBER)]) == 1
        assert unit.mark_stale([]) == 0
    with store.read() as unit:
        assert [(s.kind, s.stale) for s in unit.summaries()] == [
            ("month", True), ("day", True), ("week", True)]


def test_marking_a_summary_stale_changes_nothing_else_of_it(store, tasks):
    put(store, "week", MONDAY, tasks[1], "Kept.", LATER)
    with store.write() as unit:
        unit.mark_stale([("week", MONDAY)])
    with store.read() as unit:
        [found] = unit.summaries()
    assert (found.text, found.written, found.task, found.stale) == (
        "Kept.", LATER, tasks[1], True)


def test_only_a_stale_summary_is_removed(store, tasks):
    put(store, "day", MONDAY, tasks[0])
    put(store, "week", MONDAY, tasks[0])
    with store.write() as unit:
        unit.mark_stale([("week", MONDAY)])
        unit.remove_summary("day", MONDAY)
        unit.remove_summary("week", MONDAY)
        unit.remove_summary("month", MONDAY)
    with store.read() as unit:
        assert [(s.kind, s.first_day) for s in unit.summaries()] == \
            [("day", MONDAY)]


def test_a_removed_period_may_be_summarised_again(store, tasks):
    put(store, "day", MONDAY, tasks[0], "First.")
    with store.write() as unit:
        unit.mark_stale([("day", MONDAY)])
        unit.remove_summary("day", MONDAY)
        unit.put_summary("day", MONDAY, "Again.", LATER, tasks[1])
    with store.read() as unit:
        assert [(s.text, s.stale) for s in unit.summaries()] == \
            [("Again.", False)]


@pytest.mark.parametrize("kind, first_day", [
    ("week", date(2026, 12, 8)),
    ("month", date(2026, 12, 14)),
    ("year", date(2026, 2, 2)),
    ("fortnight", MONDAY),
], ids=["week-start", "month-start", "year-start", "kind"])
def test_a_summary_against_the_rules_of_the_record_is_refused(
        store, tasks, kind, first_day):
    refused(store, lambda unit: unit.put_summary(
        kind, first_day, "Quillback text.", NOON, tasks[0]), "Quillback")


def test_a_summary_names_a_task_that_exists(store, tasks):
    refused(store, lambda unit: unit.put_summary(
        "day", MONDAY, "Quillback.", NOON, 989_898), "Quillback",
        "989898")
