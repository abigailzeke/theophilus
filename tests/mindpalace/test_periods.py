"""Days, weeks, months and years, and the periods a row belongs to: the
finest that contains its range, and every period above that one."""

from datetime import date, datetime, timedelta, timezone

import pytest

from mindpalace.logic.periods import (
    Period,
    containing,
    finer,
    kept_under,
    lineage,
    monday_of,
    mondays,
    of_range,
    parse,
)

GMT = timezone.utc
SGT = timezone(timedelta(hours=8))

DAY = Period("day", date(2026, 12, 4))
WEEK = Period("week", date(2026, 12, 28))
MONTH = Period("month", date(2026, 12, 1))
YEAR = Period("year", date(2026, 1, 1))


def test_a_day_is_itself():
    assert DAY.span() == (date(2026, 12, 4), date(2026, 12, 4))
    assert DAY.first_day == date(2026, 12, 4)
    assert DAY.children() == []


def test_a_week_is_seven_days_from_monday():
    assert monday_of(date(2027, 1, 3)) == date(2026, 12, 28)
    assert WEEK.span() == (date(2026, 12, 28), date(2027, 1, 3))
    assert [child.start for child in WEEK.children()] == [
        date(2026, 12, 28), date(2026, 12, 29), date(2026, 12, 30),
        date(2026, 12, 31), date(2027, 1, 1), date(2027, 1, 2),
        date(2027, 1, 3)]


def test_a_week_that_runs_into_the_next_year_belongs_to_the_month_of_its_monday():
    assert lineage(Period("day", date(2027, 1, 2))) == [
        Period("day", date(2027, 1, 2)), WEEK, MONTH, YEAR]


def test_a_month_is_the_weeks_that_start_in_it():
    assert mondays(2026, 12) == [date(2026, 12, 7), date(2026, 12, 14),
                                 date(2026, 12, 21), date(2026, 12, 28)]
    assert MONTH.span() == (date(2026, 12, 7), date(2027, 1, 3))
    assert MONTH.first_day == date(2026, 12, 7)
    assert [child.start for child in MONTH.children()] == mondays(2026, 12)
    # 1 to 6 December belong to the week of 30 November, and so to November.
    assert Period("day", date(2026, 12, 4)).parent().parent() == \
        Period("month", date(2026, 11, 1))


def test_a_year_is_its_months():
    assert YEAR.span() == (date(2026, 1, 5), date(2027, 1, 3))
    assert YEAR.first_day == date(2026, 1, 5)
    assert [child.start for child in YEAR.children()] == [
        date(2026, month, 1) for month in range(1, 13)]
    assert YEAR.parent() is None


def day(year, month, number):
    return Period("day", date(year, month, number))


def week(year, month, number):
    return Period("week", date(year, month, number))


def month(year, number):
    return Period("month", date(year, number, 1))


def year(number):
    return Period("year", date(number, 1, 1))


@pytest.mark.parametrize("first, last, period", [
    # One day is that day.
    (date(2026, 12, 7), date(2026, 12, 7), day(2026, 12, 7)),
    # A weekend is in one week from Monday to Sunday.
    (date(2026, 12, 5), date(2026, 12, 6), week(2026, 11, 30)),
    # A whole week, and a week across the end of a month.
    (date(2026, 12, 7), date(2026, 12, 13), week(2026, 12, 7)),
    (date(2026, 11, 30), date(2026, 12, 6), week(2026, 11, 30)),
    # A week across the end of a year is still a week.
    (date(2026, 12, 28), date(2027, 1, 3), week(2026, 12, 28)),
    (date(2027, 1, 2), date(2027, 1, 3), week(2026, 12, 28)),
    # Sunday to Monday is two weeks, and so the calendar month.
    (date(2026, 12, 6), date(2026, 12, 7), month(2026, 12)),
    (date(2026, 3, 10), date(2026, 3, 20), month(2026, 3)),
    # A whole calendar month, whatever weeks its first days are in.
    (date(2026, 3, 1), date(2026, 3, 31), month(2026, 3)),
    # Across the end of a month and of a week: the calendar year.
    (date(2026, 11, 28), date(2026, 12, 3), year(2026)),
    # The week before Easter 2026, Sunday to Saturday, is in two weeks.
    (date(2026, 3, 29), date(2026, 4, 4), year(2026)),
    (date(2026, 3, 1), date(2026, 5, 31), year(2026)),
    (date(2026, 1, 1), date(2026, 12, 31), year(2026)),
    # No calendar year contains it: the year it starts in.
    (date(2026, 12, 24), date(2027, 1, 3), year(2026)),
    (date(2019, 1, 1), date(2021, 12, 31), year(2019)),
])
def test_a_row_belongs_to_the_finest_period_that_contains_its_days(
        first, last, period):
    assert containing(first, last) == period


@pytest.mark.parametrize("period, above", [
    (day(2027, 1, 2), [week(2026, 12, 28), month(2026, 12), year(2026)]),
    (week(2026, 11, 30), [month(2026, 11), year(2026)]),
    (month(2026, 3), [year(2026)]),
    (year(2026), []),
])
def test_a_row_belongs_also_to_every_period_above_as_the_summaries_are_made(
        period, above):
    assert lineage(period) == [period] + above


def test_a_row_of_a_month_or_a_year_belongs_to_no_day_or_week():
    # 1 March 2026 is a Sunday, in the week of 23 February.
    period = containing(date(2026, 3, 1), date(2026, 3, 31))
    assert all(found.kind not in ("day", "week")
               for found in lineage(period))


@pytest.mark.parametrize("start, end, hour, period", [
    # A moment belongs to the day that holds it, by its own clock.
    ((2026, 12, 7, 18, 15), (2026, 12, 7, 18, 15), 4, day(2026, 12, 7)),
    ((2026, 12, 8, 1, 30), (2026, 12, 8, 1, 30), 4, day(2026, 12, 7)),
    ((2026, 12, 8, 4, 0), (2026, 12, 8, 4, 0), 4, day(2026, 12, 8)),
    # A day runs from the hour a day starts to the same hour the next.
    ((2026, 12, 7, 4, 0), (2026, 12, 8, 4, 0), 4, day(2026, 12, 7)),
    ((2026, 12, 7, 0, 0), (2026, 12, 8, 0, 0), 0, day(2026, 12, 7)),
    # A weekend, a month, a year, and a range across a year's end.
    ((2026, 12, 5, 4, 0), (2026, 12, 7, 4, 0), 4, week(2026, 11, 30)),
    ((2026, 12, 1, 4, 0), (2027, 1, 1, 4, 0), 4, month(2026, 12)),
    ((2026, 1, 1, 4, 0), (2027, 1, 1, 4, 0), 4, year(2026)),
    ((2026, 12, 31, 4, 0), (2027, 1, 2, 4, 0), 4, week(2026, 12, 28)),
    ((2026, 12, 24, 4, 0), (2027, 1, 4, 4, 0), 4, year(2026)),
])
def test_a_range_belongs_to_the_period_that_contains_its_days(
        start, end, hour, period):
    assert of_range(datetime(*start, tzinfo=SGT), datetime(*end, tzinfo=SGT),
                    hour) == period


def test_a_range_does_not_hold_its_end():
    # It ends as Monday starts, so Monday is not one of its days.
    weekend = (datetime(2026, 12, 5, 4, tzinfo=GMT),
               datetime(2026, 12, 7, 4, tzinfo=GMT))
    assert of_range(*weekend, 4) == week(2026, 11, 30)
    assert of_range(weekend[0], weekend[1] + timedelta(days=1), 4) == \
        month(2026, 12)


def test_the_store_names_a_period_by_its_kind_and_its_summarys_first_day():
    assert day(2026, 12, 4).key == ("day", date(2026, 12, 4))
    assert week(2026, 12, 28).key == ("week", date(2026, 12, 28))
    assert month(2026, 12).key == ("month", date(2026, 12, 7))
    assert year(2026).key == ("year", date(2026, 1, 5))
    for period in (DAY, WEEK, MONTH, YEAR):
        assert kept_under(*period.key) == period


def test_a_period_has_ended_once_its_last_day_is_past():
    assert not DAY.ended(date(2026, 12, 4))
    assert DAY.ended(date(2026, 12, 5))
    assert not WEEK.ended(date(2027, 1, 3))
    assert WEEK.ended(date(2027, 1, 4))
    assert not YEAR.ended(date(2027, 1, 3))
    assert YEAR.ended(date(2027, 1, 4))


def test_the_calendars_first_and_last_days_are_reached_and_not_passed():
    assert mondays(1, 1)[0] == date(1, 1, 1)
    last = Period("week", date(9999, 12, 27))
    assert last.span() == (date(9999, 12, 27), date(9999, 12, 31))
    assert len(last.children()) == 5
    assert not last.ended(date(9999, 12, 31))
    assert Period("year", date(9999, 1, 1)).span()[1] == date(9999, 12, 31)


def test_the_last_month_of_the_calendar_has_only_its_mondays():
    # 31 December 9999, the calendar's last day, is a Friday.
    assert mondays(9999, 12) == [date(9999, 12, 6), date(9999, 12, 13),
                                 date(9999, 12, 20), date(9999, 12, 27)]
    month = Period("month", date(9999, 12, 1))
    assert [parse(week.id) for week in month.children()] == \
        month.children()
    assert month.span() == (date(9999, 12, 6), date(9999, 12, 31))


def test_a_summary_is_kept_under_its_periods_first_day():
    assert kept_under("day", date(2026, 12, 4)) == DAY
    assert kept_under("week", date(2026, 12, 28)) == WEEK
    assert kept_under("month", MONTH.first_day) == MONTH
    assert kept_under("year", YEAR.first_day) == YEAR


@pytest.mark.parametrize("period, id", [
    (DAY, "day:20261204"), (WEEK, "week:20261228"), (MONTH, "month:202612"),
    (YEAR, "year:2026")])
def test_a_periods_id_is_its_kind_and_its_date(period, id):
    assert period.id == id
    assert parse(id) == period


@pytest.mark.parametrize("id", [
    "day:2026124", "month:20261201", "year:26", "week:20261229",
    "day:20260230", "month:202613", "hour:2026", "day:２０２６１２０４",
    "day: 20261204", None])
def test_an_id_that_names_no_period_is_refused(id):
    with pytest.raises(ValueError):
        parse(id)


def test_the_kinds_go_from_day_to_year():
    assert [finer(kind) for kind in ("day", "week", "month", "year")] == [
        None, "day", "week", "month"]
