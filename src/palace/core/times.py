"""Times and days.

A time is given and returned in RFC 3339 with its UTC offset, and is kept to
the millisecond. The offset gives its local time, which decides its day: a
day runs from the hour it starts to the same hour of the next, so that
02:30 is of the day before when a day starts at four. That rule is here, in
day_of and day_starts, and nowhere else.

A time that is told of, as an episode tells of one, is given only as far as it
was told: a year, a month, a day, or a day and its clock."""

import re
from calendar import monthrange
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from palace.core.failures import invalid

_TIME = re.compile(
    r"([0-9]{4}-[0-9]{2}-[0-9]{2})"
    r"[Tt]((?:[01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9])(?:\.([0-9]+))?"
    r"(?:[Zz]|([+-])([01][0-9]|2[0-3]):([0-5][0-9]))")
_DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_TOLD = re.compile(
    r"[0-9]{4}(?:-[0-9]{2}(?:-[0-9]{2}"
    r"(?:T(?:[01][0-9]|2[0-3]):[0-5][0-9])?)?)?")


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


@dataclass(frozen=True)
class Days:
    """The days to look in, from the first to the last, both included, each
    None where there is no such bound, and the hour that they start at."""

    first: date | None
    last: date | None
    start_hour: int

    @property
    def since(self) -> datetime | None:
        """The local time at which the first of them starts."""
        return None if self.first is None else \
            day_starts(self.first, self.start_hour)

    @property
    def before(self) -> datetime | None:
        """The local time by which the last of them has ended."""
        return None if self.last is None else \
            day_ends(self.last, self.start_hour)


def is_told(text: str) -> bool:
    """Whether a text is a time as one is told of, in one of its four forms,
    of a day that exists, and that has a day before it."""
    if not _TOLD.fullmatch(text):
        return False
    try:
        whole = datetime.fromisoformat(
            text + "0001-01-01T00:00"[len(text):])
        whole - timedelta(days=1)
        return True
    except (ValueError, OverflowError):
        return False


def as_told(moment: datetime, start_hour: int, like: str) -> str:
    """The time of a message as finely as like, a time that is told of, has
    its own: with a clock the message's own, and else its day, or that day's
    month or year. Two times that are as fine sort as text."""
    return moment.replace(tzinfo=None).isoformat(timespec="minutes") \
        if "T" in like else \
        day_of(moment, start_hour).isoformat()[:len(like)]


def unless_repeated(told_from: str | None, said: datetime,
                    start_hour: int) -> str | None:
    """The beginning of a time that is told of, or None where it only repeats
    when it was said, as finely as it was told."""
    return None if told_from is not None and told_from == as_told(
        said, start_hour, told_from) else told_from


def days_told_of(told_from: str | None, told_to: str | None, said: date,
                 start_hour: int) -> tuple[date, date] | None:
    """The first day and the last of the time that is told of on the day said:
    from told_from, or where only its end is told from that day, to told_to,
    or where no end is told for as long as told_from is. None when no time is
    told. An end with a clock may be of the day before that of told_from, and
    then adds none to it."""
    if told_from is None and told_to is None:
        return None
    first, last = (said, said) if told_from is None else \
        _days_of(told_from, start_hour)
    if told_to is not None:
        last = max(first, _days_of(told_to, start_hour)[1])
    return first, last


def _days_of(told: str, start_hour: int) -> tuple[date, date]:
    """The first day and the last of a time as it was told: the whole of a
    year or of a month, and of one with a clock the day its hour gives."""
    if "T" in told:
        day = day_of(datetime.fromisoformat(told), start_hour)
        return day, day
    year, month, day = map(int, f"{told}-0-0".split("-")[:3])
    first = date(year, month or 1, day or 1)
    if day:
        return first, first
    month = month or 12
    return first, date(year, month, monthrange(year, month)[1])


def given_days(first: str | None, last: str | None
               ) -> tuple[date | None, date | None]:
    """The first day and the last that a search or a list is to look in, each
    None when it is not given."""
    earliest, latest = (
        None if day is None else given_day(day, f"The {which} day")
        for day, which in ((first, "first"), (last, "last")))
    if earliest and latest and earliest > latest:
        raise invalid("The first day is after the last. Give the earlier of "
                      "the two as the first.")
    return earliest, latest


def given_day(text: str, name: str) -> date:
    """The day a text gives, as 2026-12-07, of a day that exists. name is
    what it is called, for the failure that a text of another form is."""
    try:
        if not _DAY.fullmatch(text):
            raise ValueError
        return date.fromisoformat(text)
    except ValueError:
        raise invalid(f"{name} is a day, such as 2026-12-07.") from None
