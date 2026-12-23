"""A time as it is given and returned: RFC 3339 with its UTC offset, which
decides the local day. It is kept to the millisecond."""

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


def given_day(text: str, name: str) -> date:
    """The day a text gives, as 2026-12-07, of a day that exists."""
    try:
        if not _DAY.fullmatch(text):
            raise ValueError
        return date.fromisoformat(text)
    except ValueError:
        raise invalid(f"{name} is a day, such as 2026-12-07.") from None
