"""Times and days.

A time is given and returned in RFC 3339 with its UTC offset, and is kept to
the millisecond. The offset gives its local time, which decides its day: a
day runs from the hour it starts to the same hour of the next, so that
02:30 is of the day before when a day starts at four. That rule is here, in
day_of and day_starts, and nowhere else."""

import re
from datetime import date, datetime, timedelta, timezone

from palace.core.failures import invalid

_TIME = re.compile(
    r"([0-9]{4}-[0-9]{2}-[0-9]{2})"
    r"[Tt]((?:[01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9])(?:\.([0-9]+))?"
    r"(?:[Zz]|([+-])([01][0-9]|2[0-3]):([0-5][0-9]))")
_DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def given_time(text: str, name: str) -> datetime:
    """The time a text gives, cut to the millisecond, at the offset it was
    given with. name is the argument's, for the failure that a text of
    another form is."""
    found = _TIME.fullmatch(text)
    try:
        if found is None:
            raise ValueError
        day, clock, fraction, sign, hours, minutes = found.groups()
        offset = timedelta()
        if sign:
            offset = timedelta(hours=int(hours), minutes=int(minutes))
        moment = datetime.fromisoformat(f"{day}T{clock}").replace(
            microsecond=int(f"{fraction or ''}000"[:3]) * 1000,
            tzinfo=timezone(-offset if sign == "-" else offset))
        # Its UTC time and the day before it both exist, so that every later
        # reckoning of its day does.
        moment.astimezone(timezone.utc)
        moment - timedelta(days=1)
        return moment
    except (ValueError, OverflowError):
        raise invalid(f"{name} is a time in the form of RFC 3339 with its "
                      f"UTC offset, such as "
                      f"2026-12-07T18:15:00+08:00.") from None


def shown_time(moment: datetime) -> str:
    """A time as it is returned: at the offset it was given with, to the
    millisecond."""
    return moment.isoformat(timespec="milliseconds")


def day_of(moment: datetime, start_hour: int) -> date:
    """The day a time belongs to."""
    return (moment.replace(tzinfo=None) - timedelta(hours=start_hour)).date()


def day_starts(day: date, start_hour: int) -> datetime:
    """The local time at which a day starts, with no offset."""
    return datetime(day.year, day.month, day.day, start_hour)


def day_ends(day: date, start_hour: int) -> datetime | None:
    """The local time at which the next day starts, or None after the last
    day there is."""
    return None if day == date.max else \
        day_starts(day + timedelta(days=1), start_hour)


def given_day(text: str, name: str) -> date:
    """The day a text gives, as 2026-12-07, of a day that exists. name is
    what it is called, for the failure that a text of another form is."""
    try:
        if not _DAY.fullmatch(text):
            raise ValueError
        return date.fromisoformat(text)
    except ValueError:
        raise invalid(f"{name} is a day, such as 2026-12-07.") from None
