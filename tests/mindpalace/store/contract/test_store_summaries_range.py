"""Summaries read by a range of days, for every adapter: with a first day,
a last day or both, only the summaries kept under a day from the first to
the last, both included, come back, all kinds or one, in the order every
read of summaries gives them; and a day that is not a date is a statement
the adapter cannot run."""

from datetime import date, datetime, timedelta, timezone

import pytest

from mindpalace.store.port import StatementError

SGT = timezone(timedelta(hours=8))
NOON = datetime(2026, 12, 7, 12, 0, tzinfo=SGT)

# Mondays of 2026 and 2027, each a week's first day; the seventh of
# December 2026 is also its month's first Monday, and the fifth of January
# 2026 and the fourth of January 2027 are their years'.
NOVEMBER = date(2026, 11, 2)
MONDAY = date(2026, 12, 7)
NEXT_MONDAY = date(2026, 12, 14)
YEAR = date(2026, 1, 5)
NEXT_YEAR = date(2027, 1, 4)

HELD = (("year", YEAR), ("month", NOVEMBER), ("day", date(2026, 12, 6)),
        ("day", MONDAY), ("week", MONDAY), ("month", MONDAY),
        ("day", date(2026, 12, 8)), ("day", date(2026, 12, 13)),
        ("day", NEXT_MONDAY), ("week", NEXT_MONDAY), ("year", NEXT_YEAR))


@pytest.fixture
def held(store):
    with store.write() as unit:
        task = unit.add_task("rollup_day", {}, NOON)
        for kind, first_day in HELD:
            unit.put_summary(kind, first_day, "Kept.", NOON, task)
    return store


def read(store, *arguments, **keywords):
    with store.read() as unit:
        return [(summary.kind, summary.first_day)
                for summary in unit.summaries(*arguments, **keywords)]


def test_with_no_day_every_summary_comes_back(held):
    assert read(held) == list(HELD)
    assert read(held, None, None, None) == list(HELD)


def test_only_the_summaries_from_the_first_day_to_the_last_come_back(held):
    assert read(held, first=MONDAY, last=date(2026, 12, 13)) == [
        ("day", MONDAY), ("week", MONDAY), ("month", MONDAY),
        ("day", date(2026, 12, 8)), ("day", date(2026, 12, 13))]


def test_a_range_of_one_kind_holds_that_kind_alone(held):
    assert read(held, "day", MONDAY, NEXT_MONDAY) == [
        ("day", MONDAY), ("day", date(2026, 12, 8)),
        ("day", date(2026, 12, 13)), ("day", NEXT_MONDAY)]
    assert read(held, "week", first=MONDAY, last=MONDAY) == [
        ("week", MONDAY)]
    assert read(held, "year", NOVEMBER, NEXT_MONDAY) == []


def test_a_first_day_alone_reads_on_to_the_last_summary(held):
    assert read(held, first=NEXT_MONDAY) == [
        ("day", NEXT_MONDAY), ("week", NEXT_MONDAY), ("year", NEXT_YEAR)]


def test_a_last_day_alone_reads_from_the_first_summary(held):
    assert read(held, last=date(2026, 12, 6)) == [
        ("year", YEAR), ("month", NOVEMBER), ("day", date(2026, 12, 6))]


def test_a_first_day_after_the_last_gives_none(held):
    assert read(held, first=NEXT_MONDAY, last=MONDAY) == []


def test_a_range_that_holds_no_summary_gives_none(held):
    assert read(held, first=date(2026, 12, 9), last=date(2026, 12, 12)) \
        == []
    assert read(held, "day", date(1999, 1, 1), date(1999, 12, 31)) == []


@pytest.mark.parametrize("day", [
    "2026-12-07", NOON, 20261207,
], ids=["text", "a datetime", "a number"])
def test_a_day_that_is_not_a_date_cannot_run(held, day):
    for bound in ("first", "last"):
        with pytest.raises(StatementError):
            with held.read() as unit:
                unit.summaries(**{bound: day})
