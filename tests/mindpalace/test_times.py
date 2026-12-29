"""A host's time checked, the day it belongs to, and a range of time."""

from datetime import date, datetime, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo

import pytest

from mindpalace.logic.times import (
    checked_time,
    day_of,
    days_of,
    is_moment,
    start_of,
)

SGT = timezone(timedelta(hours=8))


class Nameless(tzinfo):
    """A zone that a host made, with an offset alone."""

    def utcoffset(self, moment):
        return timedelta(hours=8)

    def tzname(self, moment):
        return None


def test_a_time_is_kept_to_the_millisecond_with_its_own_offset():
    kept = checked_time(datetime(2026, 12, 4, 23, 30, 5, 120999, SGT))
    assert kept == datetime(2026, 12, 4, 23, 30, 5, 120000, SGT)
    assert kept.utcoffset() == timedelta(hours=8)
    assert kept.tzinfo == timezone(timedelta(hours=8))


def test_a_named_zone_is_kept_as_its_offset_at_that_moment():
    winter = checked_time(datetime(2026, 1, 15, 9, 0,
                                   tzinfo=ZoneInfo("Europe/London")))
    summer = checked_time(datetime(2026, 7, 15, 9, 0,
                                   tzinfo=ZoneInfo("Europe/London")))
    assert winter.tzinfo == timezone.utc
    assert summer.tzinfo == timezone(timedelta(hours=1))
    assert (summer.hour, summer.minute) == (9, 0)


def test_a_time_is_kept_with_its_zones_name_where_it_has_one():
    noon = datetime(2026, 7, 15, 12, 0)
    for zone, name in ((ZoneInfo("Europe/London"), "BST"),
                       (timezone.utc, "UTC"), (SGT, "UTC+08:00"),
                       (Nameless(), "")):
        assert checked_time(noon.replace(tzinfo=zone)).tzname() == name


def test_times_are_compared_by_the_instant_they_name():
    here = checked_time(datetime(2026, 12, 4, 23, 30, tzinfo=SGT))
    there = checked_time(datetime(2026, 12, 4, 15, 30, tzinfo=timezone.utc))
    assert here == there
    assert checked_time(datetime(2026, 12, 4, 23, 0, tzinfo=SGT)) < there


@pytest.mark.parametrize("value", [
    "2026-12-04T23:30:05.120+08:00", date(2026, 12, 4), 1_765_000_000, None])
def test_a_value_that_is_not_a_datetime_is_refused(value):
    with pytest.raises(TypeError):
        checked_time(value)


def test_a_time_with_no_offset_is_refused():
    with pytest.raises(ValueError, match="UTC offset"):
        checked_time(datetime(2026, 12, 4, 23, 30))


def test_an_offset_of_part_of_a_minute_is_refused():
    odd = timezone(timedelta(hours=8, seconds=30))
    with pytest.raises(ValueError, match="whole number of minutes"):
        checked_time(datetime(2026, 12, 4, 23, 30, tzinfo=odd))
    assert checked_time(datetime(2026, 12, 4, 23, 30, tzinfo=timezone(
        timedelta(hours=5, minutes=45)))).utcoffset() == timedelta(
            hours=5, minutes=45)


def test_the_first_and_last_years_are_kept():
    assert checked_time(datetime(1, 1, 1, tzinfo=timezone.utc)).year == 1
    assert checked_time(datetime(9999, 12, 31, 23, 59, 59, 999999,
                                 timezone.utc)).microsecond == 999000


@pytest.mark.parametrize("moment, hour, day", [
    (datetime(2026, 12, 5, 2, 30, tzinfo=SGT), 4, date(2026, 12, 4)),
    (datetime(2026, 12, 5, 4, 0, tzinfo=SGT), 4, date(2026, 12, 5)),
    (datetime(2026, 12, 5, 3, 59, 59, 999000, SGT), 4, date(2026, 12, 4)),
    (datetime(2026, 12, 5, 0, 0, tzinfo=SGT), 0, date(2026, 12, 5)),
    (datetime(2026, 12, 5, 22, 59, tzinfo=SGT), 23, date(2026, 12, 4)),
    (datetime(2026, 12, 5, 23, 0, tzinfo=SGT), 23, date(2026, 12, 5)),
])
def test_a_time_belongs_to_the_day_its_own_clock_shows_from_the_hour_a_day_starts(
        moment, hour, day):
    assert day_of(moment, hour) == day


def test_the_day_is_the_local_one_and_not_the_utc_one():
    late = datetime(2026, 12, 4, 23, 30, tzinfo=SGT)
    assert day_of(late, 4) == date(2026, 12, 4)
    assert day_of(late.astimezone(timezone.utc), 4) == date(2026, 12, 4)
    # 03:30 on 4 December at UTC-12: before the day starts.
    assert day_of(late.astimezone(timezone(timedelta(hours=-12))), 4) == \
        date(2026, 12, 3)


# A range.

def test_a_day_starts_at_the_hour_on_its_date_at_the_offset_given():
    assert start_of(date(2026, 12, 7), 4, timedelta(hours=8)) == \
        datetime(2026, 12, 7, 4, tzinfo=SGT)
    assert start_of(date(2026, 12, 7), 0, timedelta(hours=-5)) == \
        datetime(2026, 12, 7, 0, tzinfo=timezone(timedelta(hours=-5)))
    started = start_of(date(2026, 12, 7), 4, timedelta(hours=8))
    assert started.utcoffset() == timedelta(hours=8)
    assert day_of(started, 4) == date(2026, 12, 7)
    assert day_of(started - timedelta(milliseconds=1), 4) == \
        date(2026, 12, 6)


def test_a_moment_is_a_range_whose_start_and_end_are_one_instant():
    evening = datetime(2026, 12, 7, 18, 15, tzinfo=SGT)
    assert is_moment(evening, evening)
    assert is_moment(evening, evening.astimezone(timezone.utc))
    assert not is_moment(evening, evening + timedelta(milliseconds=1))


@pytest.mark.parametrize("start, end, hour, first, last", [
    # A moment falls in the one day that holds it.
    ((2026, 12, 7, 18, 15), (2026, 12, 7, 18, 15), 4, 7, 7),
    ((2026, 12, 8, 1, 30), (2026, 12, 8, 1, 30), 4, 7, 7),
    ((2026, 12, 8, 4, 0), (2026, 12, 8, 4, 0), 4, 8, 8),
    # A range holds its start and not its end.
    ((2026, 12, 7, 4, 0), (2026, 12, 8, 4, 0), 4, 7, 7),
    ((2026, 12, 5, 4, 0), (2026, 12, 7, 4, 0), 4, 5, 6),
    ((2026, 12, 5, 0, 0), (2026, 12, 7, 0, 0), 0, 5, 6),
    ((2026, 12, 5, 23, 0), (2026, 12, 7, 23, 0), 23, 5, 6),
    # The same instants are other days when a day starts at another hour.
    ((2026, 12, 5, 4, 0), (2026, 12, 7, 4, 0), 6, 4, 6),
])
def test_a_range_falls_in_the_days_from_its_start_to_its_last_millisecond(
        start, end, hour, first, last):
    assert days_of(datetime(*start, tzinfo=SGT), datetime(*end, tzinfo=SGT),
                   hour) == (date(2026, 12, first), date(2026, 12, last))
