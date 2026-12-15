"""Each list of a session's context cut when it is read: the day
summaries, yesterday and today, and the recent messages, each within its
limit, its rows taken newest first and whole until the next does not fit,
then shown oldest first after a line that says earlier rows were left out.
A list that fits is given whole. A row too long for its part even alone is
a line in its place, which says what it is and when it was, and the rows
before it follow; a row whose part alone is at the limit is shown. The
summaries are written by rollups worked through the door."""

from datetime import date, timedelta
from typing import NamedTuple

import pytest
from session_fixtures import AGENT, USER
from context_support import Happening, at, happened, summarised

from mindpalace.logic.settings import tokens

NOW = at(10, 23, 30)


def text(parts, name):
    [found] = [part.text for part in parts if part.name == name]
    return found


@pytest.fixture
def ready(palace):
    palace.set_parties(AGENT, USER)
    return palace


def fill_messages(palace, texts):
    for number, words in enumerate(texts):
        palace.record_message("s-0", at(5 + number), "user", words)


def fill_rows(palace, texts):
    happened(palace, "s-0", [Happening(at(9, 10 + number), words)
                             for number, words in enumerate(texts)])


def fill_summaries(palace, texts):
    summarised(palace, {date(2026, 12, 4 + number): words
                        for number, words in enumerate(texts)})


class Sizes(NamedTuple):
    """The sizes of a list's rows in the tests of a row too long for its
    part: how many times an ordinary row, a row too long and an older row
    beside one too long repeat their words; the part's limit, in tokens;
    and the room above a row too long, in tokens, that holds it alone with
    the part's heading and note."""
    row: int
    long: int
    older: int
    limit: int
    room: int


# A summary is at most 1,000 characters long, so the day summaries are
# written smaller than the messages and the rows, and held to a smaller
# limit.
LARGE = Sizes(row=6, long=400, older=33, limit=1000, room=150)
SMALL = Sizes(row=1, long=50, older=4, limit=200, room=60)

LISTS = {
    "recent messages": ("recent_messages_tokens", fill_messages,
                        "Earlier messages are left out here for length.",
                        LARGE),
    "yesterday and today": ("yesterday_and_today_tokens", fill_rows,
                            "Earlier rows of these two days are left out "
                            "here for length; retrieve them by date.",
                            LARGE),
    "day summaries": ("day_summaries_tokens", fill_summaries,
                      "Earlier days are left out here for length; "
                      "retrieve them by date.", SMALL),
}


def walked(number, times):
    return f"Row {number}: " + "Jonah Price walked along the canal. " * times


ROWS = [walked(number, LARGE.row) for number in range(1, 6)]


def shown(part):
    return [number for number in range(1, 6) if f"Row {number}:" in part]


@pytest.mark.parametrize("name", LISTS)
def test_a_list_that_fits_exactly_is_given_whole(ready, name):
    setting, fill, note, _ = LISTS[name]
    fill(ready, ROWS)
    whole = text(ready.build_context("s-1", NOW), name)
    ready.set_settings({setting: tokens(whole)})
    assert text(ready.build_context("s-2", NOW), name) == whole
    assert shown(whole) == [1, 2, 3, 4, 5] and note not in whole


@pytest.mark.parametrize("name", LISTS)
def test_a_list_one_row_over_leaves_out_its_oldest_row(ready, name):
    setting, fill, note, _ = LISTS[name]
    fill(ready, ROWS)
    whole = text(ready.build_context("s-1", NOW), name)
    limit = tokens(whole) - 1
    ready.set_settings({setting: limit})
    part = text(ready.build_context("s-2", NOW), name)
    assert shown(part) == [2, 3, 4, 5]
    assert tokens(part) <= limit
    # The note comes before the rows it stands for, and the rows oldest
    # first.
    assert part.index(note) < part.index("Row 2:") < part.index("Row 5:")


# A row too long for its part: a line in its place, and the rows before it.

def too_long(number, sizes):
    """A row too long for its part even alone: about 1,700 tokens, over a
    limit of 1,000, or 215, over a limit of 200."""
    return f"Row {number}: " + "Jonah Price ran. " * sizes.long


def rows(sizes, *numbers):
    return [walked(number, sizes.row) for number in numbers]


# What stands in each list for its row of that number, 1 the oldest: a
# message by who sent it and when, a row of yesterday by its time, ID and
# day, and a summary by its day.
WEEKDAYS = {4: "Friday", 5: "Saturday", 6: "Sunday", 7: "Monday",
            8: "Tuesday", 9: "Wednesday"}
LINES = {
    "recent messages": lambda number: (
        f"A message from Jonah Price, {WEEKDAYS[4 + number]} {4 + number} "
        "December 2026, 12:00, is too long to show here."),
    "yesterday and today": lambda number: (
        f"- Wed {9 + number}:00 [episode:{number}] Too long to show here; "
        "retrieve it by the date 2026-12-09."),
    "day summaries": lambda number: (
        f"{WEEKDAYS[3 + number]} {3 + number} December 2026: its summary is "
        f"too long to show here; retrieve it by the date 2026-12-0"
        f"{3 + number}."),
}


@pytest.mark.parametrize("name", LISTS)
def test_a_newest_row_too_long_is_a_line_and_the_rows_before_it_follow(
        ready, name):
    setting, fill, note, sizes = LISTS[name]
    fill(ready, rows(sizes, 1, 2, 3, 4) + [too_long(5, sizes)])
    ready.set_settings({setting: sizes.limit})
    part = text(ready.build_context("s-1", NOW), name)
    assert shown(part) == [1, 2, 3, 4] and note not in part
    assert part.index("Row 4:") < part.index(LINES[name](5))
    assert tokens(part) <= sizes.limit


@pytest.mark.parametrize("name", LISTS)
def test_a_row_too_long_in_the_middle_is_a_line_between_its_neighbours(
        ready, name):
    setting, fill, note, sizes = LISTS[name]
    fill(ready, rows(sizes, 1, 2) + [too_long(3, sizes)]
         + rows(sizes, 4, 5))
    ready.set_settings({setting: sizes.limit})
    part = text(ready.build_context("s-1", NOW), name)
    assert shown(part) == [1, 2, 4, 5] and note not in part
    assert part.index("Row 2:") < part.index(LINES[name](3)) < \
        part.index("Row 4:")
    assert tokens(part) <= sizes.limit


@pytest.mark.parametrize("name", LISTS)
def test_when_every_row_is_too_long_each_is_a_line(ready, name):
    setting, fill, note, sizes = LISTS[name]
    fill(ready, [too_long(number, sizes) for number in range(1, 6)])
    ready.set_settings({setting: sizes.limit})
    part = text(ready.build_context("s-1", NOW), name)
    lines = [part.index(LINES[name](number)) for number in range(1, 6)]
    assert shown(part) == [] and lines == sorted(lines)
    assert note not in part and tokens(part) <= sizes.limit


@pytest.mark.parametrize("name", LISTS)
def test_a_row_exactly_at_the_limit_is_shown(ready, name):
    # Each older row is too long to go beside the newest: so the part that
    # holds the newest alone, and says earlier rows are left out, is at
    # its limit when its limit is its own length, and over it below.
    setting, fill, note, sizes = LISTS[name]
    older = [walked(number, sizes.older) for number in range(1, 5)]
    fill(ready, older + [too_long(5, sizes)])
    ready.set_settings({setting: tokens(too_long(5, sizes)) + sizes.room})
    alone = text(ready.build_context("s-1", NOW), name)
    assert shown(alone) == [5] and note in alone
    ready.set_settings({setting: tokens(alone)})
    assert text(ready.build_context("s-2", NOW), name) == alone
    ready.set_settings({setting: tokens(alone) - 1})
    under = text(ready.build_context("s-3", NOW), name)
    assert shown(under) == [1, 2, 3, 4] and LINES[name](5) in under
    assert tokens(under) < tokens(alone)


def test_a_day_whose_rows_are_all_left_out_says_so(ready):
    # Yesterday's row fits a part alone, but not beside today's.
    happened(ready, "s-0", [
        Happening(at(9, 20), "Jonah Price read. " * 15),
        Happening(at(10, 20), "Jonah Price wrote. " * 15)])
    ready.set_settings({"yesterday_and_today_tokens": 160})
    days = text(ready.build_context("s-1", NOW), "yesterday and today")
    assert "## Yesterday, Wednesday 9 December 2026\n\nLeft out here for " \
        "length; retrieve it by date." in days
    assert "Jonah Price wrote." in days
    assert tokens(days) <= 160


def test_of_many_messages_only_the_newest_that_fit_are_given(ready):
    # Far more messages than the limit holds, so only the newest are read.
    for number in range(1, 61):
        ready.record_message("s-0", at(9, 8) + timedelta(minutes=number),
                             "user", f"Message {number}.")
    ready.set_settings({"recent_messages_tokens": 100})
    messages = text(ready.build_context("s-1", NOW), "recent messages")
    given = [number for number in range(1, 61)
             if f"\nMessage {number}.\n" in messages]
    assert given == list(range(61 - len(given), 61)) and given
    assert messages.index("Earlier messages are left out") < messages.index(
        f"Message {given[0]}.")
    assert tokens(messages) <= 100

