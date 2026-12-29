"""A host's time checked, the day a time belongs to, and a range of time.

A time is an aware datetime. The memory keeps it to the millisecond, with
the UTC offset that was local at that moment: the offset names the instant
exactly, and the local clock decides the day the time belongs to. Times
are compared by the instant they name, as aware datetimes are.

A range is two times: its start, which it holds, and its end, which it
does not. A moment is a range whose start and end are one instant. Every
other range starts as a day starts and ends as a day ends, so that when a
day starts at 04:00:

  a moment   Mon 18:15 … Mon 18:15
  a day      Mon 04:00 … Tue 04:00
  two days   Sat 04:00 … Mon 04:00"""

from datetime import date, datetime, timedelta, timezone

MINUTE = timedelta(minutes=1)
MILLISECOND = timedelta(milliseconds=1)


def checked_time(moment) -> datetime:
    """The time as the memory keeps it: cut to the millisecond, at a fixed
    offset equal to its own, which has its zone's name. A value that is not
    a datetime is a TypeError; one with no UTC offset, which names no
    instant, or an offset that is not a whole number of minutes, is a
    ValueError."""
    if not isinstance(moment, datetime):
        raise TypeError("a time is a datetime")
    offset = moment.utcoffset()
    if offset is None:
        raise ValueError("a time carries its UTC offset")
    if offset % MINUTE:
        raise ValueError("a UTC offset is a whole number of minutes")
    return datetime(moment.year, moment.month, moment.day, moment.hour,
                    moment.minute, moment.second,
                    moment.microsecond // 1000 * 1000,
                    timezone(offset, moment.tzname() or ""))


def day_of(moment: datetime, day_start_hour: int) -> date:
    """The day a time belongs to: the date its own clock shows, where a
    day starts at day_start_hour, so that 02:30 belongs to the day before
    when a day starts at 04:00."""
    local = moment.replace(tzinfo=None)
    return (local - timedelta(hours=day_start_hour)).date()


def start_of(day: date, day_start_hour: int, offset: timedelta) -> datetime:
    """The instant a day starts: the hour a day starts, on its date, at a
    UTC offset. A day ends at the start of the day after it."""
    return datetime(day.year, day.month, day.day, day_start_hour,
                    tzinfo=timezone(offset))


def is_moment(start: datetime, end: datetime) -> bool:
    """Whether a range is a moment: its start and its end are one
    instant."""
    return start == end


def days_of(start: datetime, end: datetime,
            day_start_hour: int) -> tuple[date, date]:
    """The first and the last of the days a range falls in: the day its
    start belongs to, and the day its last millisecond belongs to, since
    it does not hold its end. A moment falls in one day."""
    first = day_of(start, day_start_hour)
    if is_moment(start, end):
        return first, first
    return first, day_of(end - MILLISECOND, day_start_hour)
