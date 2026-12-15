"""Days, weeks, months and years: the periods a summary is written for, by
calendar arithmetic alone.

A week is seven days from Monday. A month is the weeks that start in it,
and a year is its months, so a week that runs into the next month or year
belongs to the month and year of its Monday:

  Mon 28 Dec 2026 … Sun 3 Jan 2027
  belongs to December 2026,
  and so to 2026

A summary is kept under its period's first day: the day itself, a week's
Monday, a month's first Monday, and the first Monday of January for a
year.

A row of the record belongs to the finest calendar period that contains
its range: the day, the week from Monday to Sunday, the calendar month or
the calendar year. A range that no calendar year contains belongs to the
calendar year it starts in:

  Mon 7 Dec 2026                 the day
  Sat 5 … Sun 6 Dec 2026         the week of Mon 30 Nov
  Mon 28 Dec 2026 … 3 Jan 2027   the week of Mon 28 Dec
  Tue 10 … Fri 20 Mar 2026       March 2026
  Sat 28 Nov … Thu 3 Dec 2026    2026
  Thu 24 Dec 2026 … 3 Jan 2027   2026

A row belongs also to every period above that one, as the summaries are
made: a row of a day to the day's week, to the month of that week's Monday
and to that month's year; a row of a week to the month of its Monday and
to that month's year; a row of a month to its year; and a row of a year to
that year alone.

The store names a period by its kind and the first day its summary is
kept under, and kept_under gives the period back.

A period's ID is its kind and its date, as a retrieval names it:
day:20261207, week:20261207, month:202612 and year:2026."""

import re
from datetime import date, datetime
from typing import NamedTuple

from .times import days_of

KINDS = ("day", "week", "month", "year")

_DIGITS = {"day": 8, "week": 8, "month": 6, "year": 4}
_ID = re.compile(r"(day|week|month|year):([0-9]+)", re.ASCII)


def finer(kind: str) -> str | None:
    """The kind a period of this kind is made of, or None for a day."""
    position = KINDS.index(kind)
    return KINDS[position - 1] if position else None


def shifted(day: date, days: int) -> date:
    """The day so many days later, kept within the calendar's first and
    last days."""
    ordinal = min(max(day.toordinal() + days, 1), date.max.toordinal())
    return date.fromordinal(ordinal)


def monday_of(day: date) -> date:
    """The Monday of the week a day is in."""
    return shifted(day, -day.weekday())


def mondays(year: int, month: int) -> list[date]:
    """The Mondays of a month, in order: the first days of the weeks that
    start in it. The calendar ends on a Friday, so its last month's
    Mondays end a week before it."""
    found = []
    first = date(year, month, 1)
    monday = shifted(first, -first.weekday() % 7)
    while (monday.year, monday.month) == (year, month):
        found.append(monday)
        if monday.toordinal() + 7 > date.max.toordinal():
            break
        monday = shifted(monday, 7)
    return found


class Period(NamedTuple):
    """A period by its kind and its start: its day, its Monday, the first
    of its month, or the first of January."""
    kind: str
    start: date

    @property
    def id(self) -> str:
        digits = f"{self.start.year:04d}{self.start.month:02d}" \
                 f"{self.start.day:02d}"
        return f"{self.kind}:{digits[:_DIGITS[self.kind]]}"

    def span(self) -> tuple[date, date]:
        """The first and last of the days whose rows belong to it. The
        first is the day its summary is kept under."""
        if self.kind == "day":
            return self.start, self.start
        if self.kind == "week":
            return self.start, shifted(self.start, 6)
        if self.kind == "month":
            weeks = mondays(self.start.year, self.start.month)
        else:
            weeks = mondays(self.start.year, 1) + \
                mondays(self.start.year, 12)
        return weeks[0], shifted(weeks[-1], 6)

    @property
    def first_day(self) -> date:
        """The day its summary is kept under."""
        return self.span()[0]

    @property
    def key(self) -> tuple[str, date]:
        """The period as the store names it: its kind, and the first day
        its summary is kept under."""
        return self.kind, self.first_day

    def ended(self, today: date) -> bool:
        """Whether it has ended by today: its last day is before today. A
        period whose span reaches the calendar's last day never ends."""
        return self.span()[1] < today

    def children(self) -> list["Period"]:
        """The periods of the next finer kind it is made of, in order: a
        week's days, a month's weeks and a year's months. A day has
        none."""
        if self.kind == "week":
            days = dict.fromkeys(shifted(self.start, offset)
                                 for offset in range(7))
            return [Period("day", day) for day in days]
        if self.kind == "month":
            return [Period("week", monday) for monday in
                    mondays(self.start.year, self.start.month)]
        if self.kind == "year":
            return [Period("month", date(self.start.year, month, 1))
                    for month in range(1, 13)]
        return []

    def parent(self) -> "Period | None":
        """The period of the next coarser kind it belongs to, or None for a
        year."""
        if self.kind == "day":
            return Period("week", monday_of(self.start))
        if self.kind == "week":
            return Period("month", self.start.replace(day=1))
        if self.kind == "month":
            return Period("year", self.start.replace(month=1))
        return None


def containing(first: date, last: date) -> Period:
    """The finest period that contains the days from first to last: their
    day when they are one day, their week when one week from Monday to
    Sunday holds both, their calendar month when one holds both, and
    otherwise the calendar year that first is in, whether or not last is
    in it too. The store refuses any other period for a row, by its own
    statement of this rule, and the contract test in
    tests/mindpalace/store/contract/test_store_periods.py holds the two
    statements to each other."""
    if first == last:
        return Period("day", first)
    if monday_of(first) == monday_of(last):
        return Period("week", monday_of(first))
    if (first.year, first.month) == (last.year, last.month):
        return Period("month", first.replace(day=1))
    return Period("year", first.replace(month=1, day=1))


def of_range(start: datetime, end: datetime, day_start_hour: int) -> Period:
    """The finest period a row belongs to, by its range and the hour a day
    starts: the finest that contains every day the range falls in. A
    moment belongs to the day that holds it."""
    return containing(*days_of(start, end, day_start_hour))


def lineage(period: Period) -> list[Period]:
    """The period and every period above it, finest first."""
    found = []
    while period is not None:
        found.append(period)
        period = period.parent()
    return found


def kept_under(kind: str, first_day: date) -> Period:
    """The period whose summary is kept under this first day: a month's and
    a year's first Monday falls in that month and that year."""
    if kind == "month":
        return Period(kind, first_day.replace(day=1))
    if kind == "year":
        return Period(kind, first_day.replace(month=1, day=1))
    if kind in KINDS:
        return Period(kind, first_day)
    raise ValueError(f"no kind of period is named {kind!r}")


def parse(text: str) -> Period:
    """The period an ID names. An ID of another form, a date that does not
    exist, and a week that does not start on a Monday are a ValueError."""
    match = _ID.fullmatch(text) if isinstance(text, str) else None
    if not match or len(match[2]) != _DIGITS[match[1]]:
        raise ValueError(f"{text!r} is not the ID of a period")
    kind, digits = match.groups()
    try:
        start = date(int(digits[:4]), int(digits[4:6] or 1),
                     int(digits[6:8] or 1))
    except ValueError:
        raise ValueError(f"{text!r} names a date that does not exist") \
            from None
    if kind == "week" and start.weekday():
        raise ValueError(f"{text!r} names no Monday")
    return Period(kind, start)
