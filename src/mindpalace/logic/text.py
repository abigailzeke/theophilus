"""Text as the prompts and the starting context show it: blocks that
nothing inside can end, text kept to one line, and times in words.

A block holds stored text, which is the user's words or a model's, inside
an opening and a closing tag. The text is shown by the rule of
prompts.break_structure, which render shares: every tag that any template
or any part uses, and the block's own, is broken with a backslash, so the
text can neither end its block nor begin another, and a line that begins
with # or a fence, or that underlines the line above with = or -, is shown
with a backslash before it, so it starts no heading and hides nothing in a
block of code. A tag is found whatever characters that show nothing it
holds, as a zero-width space after its <. An attribute's value is kept to one line and
escaped, so a name with a line break cannot begin a line of its own. An
element that code lays out inside a block, as a message's attachment,
follows the text on a line of its own, and is written as a block's own
tag is, each value an attribute."""

import html
from calendar import monthrange
from collections.abc import Sequence
from datetime import date, datetime

from ..prompts import TAGS, break_structure
from .times import days_of, is_moment

_WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
             "Saturday", "Sunday")
_MONTHS = ("January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December")


def one_line(text: str) -> str:
    """A text on one line: each run of white space, a line break of any
    kind included, made one space, and the ends trimmed."""
    return " ".join(text.split())


def attribute(value) -> str:
    """A value as it stands inside an attribute's double quotes: on one
    line, with &, <, > and both quotes escaped."""
    return html.escape(one_line(str(value)), quote=True)


def block(tag: str, attributes, text: str, laid_out: bool = False,
          elements: Sequence[str] = ()) -> str:
    """The text inside <tag name="value" ...> and </tag>, each on a line of
    its own, shown by prompts.break_structure: every tag that any template
    or any part uses, and every tag of the block's own name, broken, and a
    line that begins with # or a fence, or underlines the line above,
    shown with a backslash before it, unless
    laid_out says that code laid the text out under headings of its own,
    as a profile written out. attributes is a sequence of (name, value)
    pairs, in order. elements, each one element() made, follow the text in
    their order, a line each, before the closing tag: code laid them out,
    so nothing of theirs is broken."""
    shown = break_structure(text, TAGS | {tag}, laid_out)
    return "\n".join([f"<{_with_attributes(tag, attributes)}>", shown,
                      *elements, f"</{tag}>"])


def element(tag: str, attributes) -> str:
    """An element with nothing inside it, <tag name="value" .../>, its
    attributes written as a block's are: each value escaped by attribute(),
    so that no value can end its attribute, the element or the block it
    stands in."""
    return f"<{_with_attributes(tag, attributes)}/>"


def _with_attributes(tag: str, attributes) -> str:
    """A tag's name and then each of its attributes, name="value", in
    order."""
    return " ".join([tag] + [f'{name}="{attribute(value)}"'
                             for name, value in attributes])


def day_in_words(day: date) -> str:
    """A day with its weekday: "Monday 7 December 2026"."""
    return (f"{_WEEKDAYS[day.weekday()]} {day.day} "
            f"{_MONTHS[day.month - 1]} {day.year}")


def month_in_words(year: int, month: int) -> str:
    """A month: "March 2026"."""
    return f"{_MONTHS[month - 1]} {year}"


def local_time(moment: datetime) -> str:
    """A time as its own clock shows it, with the weekday: "Monday 7
    December 2026, 18:02"."""
    return f"{day_in_words(moment)}, {moment:%H:%M}"


def short_time(moment: datetime) -> str:
    """A time as its own clock shows it, with the weekday short: "Fri
    01:00". A row listed under the day it belongs to shows it, so that one
    after midnight and before the day starts does not read as the morning
    of that day."""
    return f"{_WEEKDAYS[moment.weekday()][:3]} {moment:%H:%M}"


def local_zone(moment: datetime) -> str:
    """The offset from UTC of a time's own clock, and its zone's name after
    it where the clock gives one: "UTC+01:00 (CET)". Many zones have none,
    and a clock then gives the offset in its place, "+08", which is no
    name."""
    offset = f"UTC{moment.isoformat()[-len('+00:00'):]}"
    name = moment.tzname()
    return f"{offset} ({name})" if name and name.isalpha() else offset


def range_in_words(start: datetime, end: datetime,
                   day_start_hour: int) -> str:
    """A range as every prompt and every row words it, by the days it
    falls in, where a day starts at day_start_hour: a moment as local_time
    gives it, "Monday 7 December 2026, 18:15"; a day as "Monday 7 December
    2026"; a calendar month as "March 2026"; a calendar year as "2026";
    and any other by its first and last days, "28 to 29 November 2026",
    "28 November to 3 December 2026" or "28 December 2026 to 3 January
    2027"."""
    if is_moment(start, end):
        return local_time(start)
    first, last = days_of(start, end, day_start_hour)
    if first == last:
        return day_in_words(first)
    whole_months = first.day == 1 and last.day == monthrange(
        last.year, last.month)[1]
    if whole_months and (first.year, first.month) == (last.year, last.month):
        return month_in_words(first.year, first.month)
    if whole_months and first.year == last.year and \
            (first.month, last.month) == (1, 12):
        return str(first.year)
    ending = f"{last.day} {_MONTHS[last.month - 1]} {last.year}"
    if first.year != last.year:
        return f"{first.day} {_MONTHS[first.month - 1]} {first.year} to " \
               f"{ending}"
    if first.month != last.month:
        return f"{first.day} {_MONTHS[first.month - 1]} to {ending}"
    return f"{first.day} to {ending}"
