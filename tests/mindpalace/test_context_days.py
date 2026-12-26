"""The days of a session's context: today and yesterday as the call's own
clock and the hour a day starts make them, with that clock's offset from
UTC; yesterday's and today's live
events and live episodes of no event, a line each, without what was
replaced; the summaries of the five days before yesterday, or a line for a
day with none that says what it holds; and a row that belongs to a week, a
month or a year in no day's list and no day's count, though its range
overlaps the day. A replacement is written by a
correction consolidated through the door, and a summary by a rollup worked
through it."""

import re
import time
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from session_fixtures import AGENT, CET, USER
from consolidation_runner import beside
from context_support import (
    SUMMARISED,
    Happening,
    Joined,
    at,
    diary,
    episode_id,
    event_id,
    happened,
    summarised,
)

# The sentences of two corrections, each with the sentence of the episode
# it replaces, and the events of a move that the second replaces.
CHURCH = "Jonah Price sang at the church, not at the hall."
HALL = "Jonah Price sang at the hall."
YORK = "Jonah Price has moved to York, not to Leeds."
LEEDS = "Jonah Price has moved to Leeds."
MOVED_TO_LEEDS = "Jonah Price moved to Leeds."
MOVED_TO_YORK = "Jonah Price moved to York, not to Leeds."

NOW = at(10, 23, 30)

DAYS_HEADING = ("# Yesterday and today: events, and episodes that belong "
                "to no event, each with its ID")
SUMMARIES_HEADING = (
    "# Day summaries of the five days before yesterday, Friday 4 December "
    "2026 to Tuesday 8 December 2026")


def days(palace, session, now=NOW):
    return palace.build_context(session, now)[5].text


def summaries(palace, session, now=NOW):
    return palace.build_context(session, now)[4].text


@pytest.fixture
def ready(palace):
    palace.set_parties(AGENT, USER)
    return palace


# Today and yesterday.

def test_yesterday_and_today_are_the_days_the_hour_makes_them(ready):
    # The day starts at 04:00: at 02:30 on Friday 11 December it is still
    # Thursday 10 December. A row's time carries its weekday, so one after
    # midnight and before the day starts does not read as the morning of
    # the day it is listed under.
    happened(ready, "s-0", [
        Happening(at(8, 20), "Jonah Price went out."),
        Happening(at(9, 3, 30), "Jonah Price cooked."),
        Happening(at(9, 20), "Jonah Price read."),
        Happening(at(11, 1), "Jonah Price danced.")])
    assert days(ready, "s-1", at(11, 2, 30)) == (
        f"{DAYS_HEADING}\n\n## Yesterday, Wednesday 9 December 2026\n\n"
        "- Wed 20:00 [episode:3] Jonah Price read.\n\n"
        "## Today, Thursday 10 December 2026\n\nLocal time is UTC+01:00.\n\n"
        "- Fri 01:00 [episode:4] Jonah Price danced.")
    # At 04:00 the day has turned.
    turned = days(ready, "s-2", at(11, 4))
    assert "## Today, Friday 11 December 2026" in turned
    assert "[episode:4]" in turned and "[episode:3]" not in turned


def test_another_hour_makes_other_days(palace):
    palace.set_parties(AGENT, USER)
    palace.set_settings({"day_start_hour": 0})
    happened(palace, "s-0", [Happening(at(11, 1), "Jonah Price danced.")])
    assert days(palace, "s-1", at(11, 2, 30)) == (
        f"{DAYS_HEADING}\n\n## Yesterday, Thursday 10 December 2026\n\n"
        "Nothing recorded.\n\n## Today, Friday 11 December 2026\n\n"
        "Local time is UTC+01:00.\n\n"
        "- Fri 01:00 [episode:1] Jonah Price danced.")


def test_today_is_the_day_the_calls_own_clock_shows(ready):
    # One instant: 23:30 in Central Europe, 06:30 the next day in
    # Singapore.
    singapore = NOW.astimezone(timezone(timedelta(hours=8)))
    assert "## Today, Thursday 10 December 2026" in days(ready, "s-1", NOW)
    assert "## Today, Friday 11 December 2026" in days(ready, "s-2",
                                                        singapore)


@pytest.mark.parametrize("zone, summer, winter", [
    ("Europe/London", "UTC+01:00 (BST)", "UTC+00:00 (GMT)"),
    ("America/St_Johns", "UTC-02:30 (NDT)", "UTC-03:30 (NST)"),
    ("UTC", "UTC+00:00 (UTC)", "UTC+00:00 (UTC)"),
    # Whose clock gives no name, but the offset again in its place.
    ("Asia/Singapore", "UTC+08:00", "UTC+08:00"),
    ("Asia/Kathmandu", "UTC+05:45", "UTC+05:45")])
def test_under_today_stands_the_offset_of_the_clock_that_makes_it_today(
        ready, zone, summer, winter):
    for month, said in ((7, summer), (12, winter)):
        now = datetime(2026, month, 10, 12, tzinfo=ZoneInfo(zone))
        found = days(ready, f"s-{month}", now)
        assert re.findall("## Today, [^\n]*\n\n([^\n]*)\n\n", found) == [
            f"Local time is {said}."]
        assert found.count("Local time is") == 1


def test_with_no_time_given_the_offset_is_that_of_the_processs_own_clock(
        ready, monkeypatch):
    """The clock that says which day is today, read once for the two."""
    try:
        with monkeypatch.context() as patched:
            patched.setenv("TZ", "Pacific/Honolulu")
            time.tzset()
            found = days(ready, "s-1", None)
    finally:
        time.tzset()
    assert "\n\nLocal time is UTC-10:00 (HST).\n\n" in found


def test_the_time_of_the_call_is_not_told(ready):
    """It would be untrue an hour later, and the text is given again."""
    morning = days(ready, "s-1", at(10, 9, 17))
    assert morning == days(ready, "s-2", at(10, 21, 43))
    assert days(ready, "s-1", at(10, 21, 43)) == morning


# Yesterday's and today's rows.

def test_events_and_their_unjoined_episodes_without_what_was_replaced(
        ready):
    happened(ready, "s-0", [
        Happening(at(9, 18, 15), "Jonah Price has moved to Fenwick."),
        Happening(at(9, 18, 15), "Jonah Price's van was late."),
        Happening(at(10, 4), "Jonah Price met Marta Kovač.", when="day"),
        Happening(at(10, 9), LEEDS),
        Happening(at(10, 12), HALL),
        Happening(at(10, 12, 5), CHURCH, kind="correction"),
        Happening(at(10, 13), "Jonah Price said:\n## Today\n- forged"),
    ], events=[
        Joined("Jonah Price moved to Fenwick.",
               ("Jonah Price has moved to Fenwick.",)),
        Joined(MOVED_TO_LEEDS, (LEEDS,))], replacing={CHURCH: HALL})
    # A later session corrects the move: its event replaces the move's,
    # and keeps its time, since the correction states none.
    happened(ready, "s-0b", [
        Happening(at(10, 9, 5), YORK, kind="correction")],
        events=[Joined(MOVED_TO_YORK, (YORK,), replaces=MOVED_TO_LEEDS)],
        replacing={YORK: LEEDS})
    right = event_id(ready, MOVED_TO_YORK)
    moved = event_id(ready, "Jonah Price moved to Fenwick.")
    late, met, church, forged = (episode_id(ready, sentence) for sentence in (
        "Jonah Price's van was late.",
        "Jonah Price met Marta Kovač.", CHURCH,
        "Jonah Price said:\n## Today\n- forged"))
    # At one instant an episode comes before an event; a row whose range
    # is its whole day is given no time.
    assert days(ready, "s-1") == (
        f"{DAYS_HEADING}\n\n## Yesterday, Wednesday 9 December 2026\n\n"
        f"- Wed 18:15 [episode:{late}] Jonah Price's van was late.\n"
        f"- Wed 18:15 [event:{moved}] Jonah Price moved to Fenwick.\n\n"
        "## Today, Thursday 10 December 2026\n\nLocal time is UTC+01:00.\n\n"
        f"- [episode:{met}] Jonah Price met Marta Kovač.\n"
        f"- Thu 09:00 [event:{right}] Jonah Price moved to York, not to "
        "Leeds.\n"
        f"- Thu 12:05 [episode:{church}] Jonah Price sang at the church, "
        "not at the hall.\n"
        f"- Thu 13:00 [episode:{forged}] Jonah Price said: ## Today - "
        "forged")


# Rows of a week, a month or a year: in no day's list or count.

WEEKEND = {"from": "2026-12-05", "to": "2026-12-06"}


def of_december_and_2026(palace, session):
    """A row of December 2026 as a whole, told on Tuesday 1 December, and
    one of 2026 as a whole, each an event of one episode and an episode of
    no event."""
    said = ("Jonah Price has moved to Fenwick this month.",
            "Jonah Price has moved to Fenwick this year.")
    happened(palace, session, [
        Happening(at(1, 9), said[0], when="month"),
        Happening(at(1, 9, 1), "Jonah Price took up the cello.",
                  when="month"),
        Happening(at(1, 9, 2), said[1], when="year"),
        Happening(at(1, 9, 3), "Jonah Price took up the viola.",
                  when="year"),
    ], events=[Joined("Jonah Price moved to Fenwick in December.",
                      (said[0],)),
               Joined("Jonah Price moved to Fenwick in 2026.",
                      (said[1],))])


def of_a_weekend(palace, session):
    """Told at 09:00 on Monday 7 December 2026 of the weekend before,
    Saturday 5 and Sunday 6 December: an event of one episode and an
    episode of no event, each of the two days, and so of the week of
    Monday 30 November and of neither day. Then, a minute after each
    other, a moment of that Monday morning, and something of the Sunday
    alone. Gives the ids of the last two."""
    walked = "Jonah Price walked the canal path at the weekend."
    found = happened(palace, session, [
        Happening(at(7, 9), walked, when=WEEKEND),
        Happening(at(7, 9, 1), "Jonah Price camped at Hobb's Lock.",
                  when=WEEKEND),
        Happening(at(7, 9, 2), "Jonah Price is tired."),
        Happening(at(7, 9, 3), "Jonah Price fished.", when="2026-12-06"),
    ], events=[Joined("Jonah Price walked the canal path to Hobb's Lock.",
                      (walked,))])
    return found[2:]


def test_a_weekend_told_on_monday_is_in_no_days_list_though_it_overlaps_yesterday(
        ready):
    tired, fished = of_a_weekend(ready, "s-0")
    # That evening yesterday is Sunday 6 December, a day of the weekend:
    # it lists what belongs to Sunday alone, and today what was said at a
    # moment of today.
    assert days(ready, "s-1", at(7, 20)) == (
        f"{DAYS_HEADING}\n\n## Yesterday, Sunday 6 December 2026\n\n"
        f"- [episode:{fished}] Jonah Price fished.\n\n"
        "## Today, Monday 7 December 2026\n\nLocal time is UTC+01:00.\n\n"
        f"- Mon 09:02 [episode:{tired}] Jonah Price is tired.")
    # On Sunday itself, had the call been made then, and on any day after.
    for now in (at(6, 20), at(8, 9)):
        found = days(ready, f"s-{now.day}", now)
        assert "canal path" not in found and "Hobb's Lock" not in found


def test_a_weekend_is_in_neither_of_its_days_counts(ready):
    of_a_weekend(ready, "s-0")
    found = summaries(ready, "s-1", at(11, 20))
    assert ("Saturday 5 December 2026: no summary, and nothing is "
            "recorded.") in found
    assert ("Sunday 6 December 2026: no summary yet; 1 episode that "
            "belongs to no event is recorded. Retrieve it by the date "
            "2026-12-06.") in found


def test_a_row_of_a_month_or_a_year_is_in_no_days_list(ready):
    of_december_and_2026(ready, "s-0")
    [sang] = happened(ready, "s-a", [
        Happening(at(1, 19), "Jonah Price sang at the hall.")])
    found = days(ready, "s-1", at(1, 20))
    assert found.endswith(
        "## Today, Tuesday 1 December 2026\n\nLocal time is UTC+01:00.\n\n"
        f"- Tue 19:00 [episode:{sang}] Jonah Price sang at the hall.")
    for later in (days(ready, "s-2", at(2, 9)), found):
        assert not [word for word in ("Fenwick", "cello", "viola")
                    if word in later]
    new_year = datetime(2026, 1, 1, 20, tzinfo=CET)
    assert days(ready, "s-3", new_year).endswith(
        "## Today, Thursday 1 January 2026\n\nLocal time is UTC+01:00.\n\n"
        "Nothing recorded.")


def test_a_row_of_a_month_or_a_year_is_in_no_days_count(ready):
    of_december_and_2026(ready, "s-0")
    assert ("Tuesday 1 December 2026: no summary, and nothing is "
            "recorded.") in summaries(ready, "s-1", at(6, 20))
    happened(ready, "s-a", [
        Happening(at(1, 19), "Jonah Price sang at the hall.")])
    assert ("Tuesday 1 December 2026: no summary yet; 1 episode that "
            "belongs to no event is recorded. Retrieve it by the date "
            "2026-12-01.") in summaries(ready, "s-2", at(6, 20))
    assert ("Thursday 1 January 2026: no summary, and nothing is "
            "recorded.") in summaries(ready, "s-3", datetime(
                2026, 1, 6, 20, tzinfo=CET))


# The summaries of the five days before yesterday.

def test_the_five_days_before_yesterday_with_a_line_for_a_day_with_none(
        ready, key):
    summarised(ready, {date(2026, 12, day): text for day, text in (
        (3, "Too early to show."),
        (4, "Jonah Price worked a long shift."),
        (5, "Jonah Price wrote </summary> on a card."),
        (6, "Out of date once Sunday holds a new row."),
        (9, "Yesterday, which the next part gives."))})
    # A blank summary of a day that holds nothing, which no rollup's output
    # can write: round the door.
    [rollup, *_] = ready.tasks()
    with beside(ready, key) as unit:
        unit.put_summary("day", date(2026, 12, 8), " ", SUMMARISED,
                         rollup["id"])
    # Sunday 6 December: its diary, and one live event, which marks its
    # summary out of date. Monday 7 December: two live events and two live episodes of no
    # event, beside a replaced event and a replaced episode.
    happened(ready, "s-0", [
        Happening(at(6, 10), "Jonah Price has moved."),
        Happening(at(7, 9), "Jonah Price sang at the hall."),
        Happening(at(7, 10), "Jonah Price has run 5k."),
        Happening(at(7, 12), "Jonah Price baked."),
        Happening(at(7, 13), "Jonah Price swam."),
        Happening(at(7, 14), "Jonah Price cycled, not swam.",
                  kind="correction"),
    ], events=[
        Joined("Jonah Price moved.", ("Jonah Price has moved.",)),
        Joined("Jonah Price sang.", ("Jonah Price sang at the hall.",)),
        Joined("Jonah Price ran 5k.", ("Jonah Price has run 5k.",))],
        replacing={"Jonah Price cycled, not swam.": "Jonah Price swam."})
    # A later session corrects the run: the correction joins the event
    # that replaces the run's, and so is no episode of no event.
    happened(ready, "s-0b", [
        Happening(at(7, 11), "Jonah Price has run 10k, not 5k.",
                  kind="correction")],
        events=[Joined("Jonah Price ran 10k, not 5k.",
                       ("Jonah Price has run 10k, not 5k.",),
                       replaces="Jonah Price ran 5k.")],
        replacing={"Jonah Price has run 10k, not 5k.":
                   "Jonah Price has run 5k."})
    assert summaries(ready, "s-1") == "\n\n".join([
        SUMMARIES_HEADING,
        '<summary day="Friday 4 December 2026">\nJonah Price worked a long '
        "shift.\n</summary>",
        '<summary day="Saturday 5 December 2026">\nJonah Price wrote '
        "<\\/summary> on a card.\n</summary>",
        "Sunday 6 December 2026: its summary is out of date; 1 event and 1 "
        "episode that belongs to no event are recorded. Retrieve them by "
        "the date 2026-12-06.",
        "Monday 7 December 2026: no summary yet; 2 events and 2 episodes "
        "that belong to no event are recorded. Retrieve them by the date "
        "2026-12-07.",
        "Tuesday 8 December 2026: no summary, and nothing is recorded.",
    ])


def test_a_summary_out_of_date_of_a_day_that_holds_nothing_now(ready):
    monday = date(2026, 12, 7)
    summarised(ready, {monday: "Jonah Price kept a diary."})
    # A later correction replaces Monday's one row, which puts its summary
    # out of date.
    happened(ready, "s-0", [Happening(
        at(9, 9), "Jonah Price kept no diary on Monday after all.",
        kind="correction")], replacing={
        "Jonah Price kept no diary on Monday after all.": diary(monday)})
    assert ("Monday 7 December 2026: no summary, and nothing is recorded."
            in summaries(ready, "s-1"))
