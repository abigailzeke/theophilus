"""What the agent is told of the time of a message: its one sentence, by the
time's own clock, whatever the zone and however near midnight."""

from datetime import datetime, timedelta, timezone

import pytest

from theophilus.message_time import told


def at(hours, *when, name=None):
    offset = timedelta(hours=hours)
    return datetime(*when, tzinfo=timezone(offset, name) if name else
                    timezone(offset))


@pytest.mark.parametrize("taken, words", [
    (at(8, 2026, 12, 7, 9, 5, 59), "Monday 7 December 2026, 09:05, "
                                   "UTC+08:00"),
    # The zone's name is lost once a store has kept the time, so it is said
    # of none, and a message sent again is told of in the same words.
    (at(1, 2026, 12, 7, 18, 2, name="CET"), "Monday 7 December 2026, 18:02, "
                                            "UTC+01:00"),
    (at(-3.5, 2027, 2, 28, 0, 0), "Sunday 28 February 2027, 00:00, "
                                  "UTC-03:30"),
    (at(0, 2026, 12, 31, 23, 59, 59, 999_999), "Thursday 31 December 2026, "
                                               "23:59, UTC+00:00")])
def test_the_time_is_told_to_the_minute_with_its_weekday_and_offset(
        taken, words):
    assert told(taken) == ("Added by Theophilus, not written by the user. The "
                           f"local time of this message is {words}.")
