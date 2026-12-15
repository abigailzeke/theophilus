"""retrieve by date: a day gives its current summary, its events, then its
episodes of no event; a month its summary, its own rows, then its weeks; a
year its summary, its own rows, then its months; and a week, opened, its
own rows, then its days. A period's row is its heading and its current
summary, with a week's live patterns, or a line that says the summary is out of
date or not written, and how much the period holds. A month is the weeks
that start in it. An event or an episode is given with the finest period
that contains its range, and with no finer one: a weekend with its week, a
month or ten of its days with that month, and what crosses the end of a
month with its year.

The summaries are written by rollups worked through the door, but for a
blank one, which no rollup's output can write."""

from datetime import date

from session_fixtures import USER, Ent, Ep
from consolidation_runner import beside
from retrieval_support import (  # noqa: F401
    AFTER,
    at,
    crowd,
    ids,
    summarised,
    world,
)

from mindpalace import Row

DECEMBER = ("December 2026, the weeks from Monday 7 December 2026 to Sunday "
            "3 January 2027")
FIRST_WEEK = ("The week from Monday 7 December 2026 to Sunday 13 December "
              "2026")
HELD = "3 events and 4 episodes that belong to no event are recorded."


def test_a_day_its_events_then_its_episodes_of_no_event(world):
    assert world.palace.retrieve(date="2026-12-08") == [
        Row(f"event:{world.met_event}", "event", None,
            "(Tuesday 8 December 2026) Jonah Price met his neighbour Marta "
            "Kovač on 8 December 2026."),
        Row(f"event:{world.bakery_event}", "event", at(8, 19, 45),
            "Marta Kovač runs the bakery on Mill Lane."),
        Row(f"episode:{world.ache}", "episode", at(8, 19, 40),
            "Jonah Price has a stomach ache."),
    ]


def test_a_day_with_a_summary_gives_it_first(world):
    summarised(world.palace, "day", {
        "day:20261208": "Jonah Price met Marta Kovač, and in the evening he "
                        "had a stomach ache."})
    found = world.palace.retrieve(date="2026-12-08")
    assert found[0] == Row("day:20261208", "day", None,
                           "Tuesday 8 December 2026\n\nJonah Price met Marta "
                           "Kovač, and in the evening he had a stomach "
                           "ache.")
    assert ids(found[1:]) == [f"event:{world.met_event}",
                              f"event:{world.bakery_event}",
                              f"episode:{world.ache}"]
    # Opened, a day gives what its summary summarises, and not the summary.
    assert world.palace.retrieve(of="day:20261208") == found[1:]


def test_a_stale_summary_is_not_given_but_said(world):
    summarised(world.palace, "day", {"day:20261208": "Out of date."})
    # A later session records a row of that day, which marks its summary
    # out of date.
    [later], _ = crowd(world.palace, ["Jonah Price fixed the gate."],
                       start=at(8, 21, 0))
    assert ids(world.palace.retrieve(date="2026-12-08")) == [
        f"event:{world.met_event}", f"event:{world.bakery_event}",
        f"episode:{world.ache}", f"episode:{later}"]
    [tuesday] = [row for row in world.palace.retrieve(of="week:20261207")
                 if row.id == "day:20261208"]
    assert tuesday.text == ("Tuesday 8 December 2026: its summary is out of "
                            "date; 2 events and 2 episodes that belong to no "
                            "event are recorded.")


def test_an_empty_summary_is_not_given_but_said(world):
    # A blank summary, which no rollup's output can write: round the door.
    [task, *_] = world.palace.tasks()
    with beside(world.palace, world.key) as unit:
        unit.put_summary("day", date(2026, 12, 8), " ", AFTER, task["id"])
    assert ids(world.palace.retrieve(date="2026-12-08")) == [
        f"event:{world.met_event}", f"event:{world.bakery_event}",
        f"episode:{world.ache}"]
    [tuesday] = [row for row in world.palace.retrieve(of="week:20261207")
                 if row.id == "day:20261208"]
    assert tuesday.text == ("Tuesday 8 December 2026: no summary yet; 2 "
                            "events and 1 episode that belongs to no event "
                            "are recorded.")


def test_a_summary_a_later_row_puts_out_of_date_is_no_longer_given(world):
    summarised(world.palace, "day", {
        "day:20261208": "Jonah Price met Marta Kovač."})
    assert world.palace.retrieve(date="2026-12-08")[0].id == "day:20261208"
    # A later session records a row of that day, which marks its summary
    # out of date through the door.
    [later], _ = crowd(world.palace, ["Jonah Price fixed the gate."],
                       start=at(8, 21, 0))
    found = world.palace.retrieve(date="2026-12-08")
    assert ids(found) == [f"event:{world.met_event}",
                          f"event:{world.bakery_event}",
                          f"episode:{world.ache}", f"episode:{later}"]


def test_a_row_belongs_to_the_day_the_hour_makes_it(world):
    # 01:00 on Friday 11 December belongs to Thursday 10 December.
    found = world.palace.retrieve(date="2026-12-10")
    assert ids(found) == [f"event:{world.pottery_event}",
                          f"episode:{world.late}"]
    assert found[1].time == at(11, 1)
    assert world.palace.retrieve(date="2026-12-11") == []


def walked_twice(world, week, first, second):
    """A walk by the canal on each of two days, told on the day after the
    second, and the pattern its week's pattern step finds of them."""
    crowd(world.palace, ["Jonah Price walked by the canal.",
                         "Jonah Price walked by the canal again."],
          start=at(int(second[-2:]) + 1, 19), dates=[first, second])
    return {week: {"patterns": [
        {"entity": Ent(USER), "text": WALKED,
         "episodes": [Ep("walked by the canal."), Ep("canal again")]}]}}


WALKED = "Jonah Price walked by the canal, as told of two days of the week."


def test_a_month_its_summary_then_its_weeks(world):
    patterns = walked_twice(world, "week:20261214", "2026-12-15",
                            "2026-12-16")
    summarised(world.palace, "month", {
        "month:202612": "A month of settling in.",
        "week:20261207": "A busy week.", "week:20261214": "A quiet week."},
        patterns=patterns)
    assert world.palace.retrieve(date="2026-12") == [
        Row("month:202612", "month", None,
            f"{DECEMBER}\n\nA month of settling in."),
        Row("week:20261207", "week", None, f"{FIRST_WEEK}\n\nA busy week."),
        # A week's row gives its live patterns, a line each, read from
        # their own rows.
        Row("week:20261214", "week", None,
            "The week from Monday 14 December 2026 to Sunday 20 December "
            f"2026\n\nA quiet week.\n\nPatterns:\n- {WALKED}"),
    ]


def test_a_period_with_no_summary_still_gives_what_is_under_it(world):
    assert ids(world.palace.retrieve(date="2026-12")) == ["week:20261207"]
    assert ids(world.palace.retrieve(date="2026")) == [
        "month:202603", "month:202612"]
    assert ids(world.palace.retrieve(of="week:20261207")) == [
        "day:20261207", "day:20261208", "day:20261210"]


def test_a_month_is_the_weeks_that_start_in_it(world):
    # The week from Monday 30 November 2026 starts in November, so its rows
    # are November's, though most of its days are December's.
    [sunday], _ = crowd(world.palace, ["Jonah Price walked to Fenwick."],
                        start=at(6, 10))
    assert ids(world.palace.retrieve(date="2026-11")) == ["week:20261130"]
    assert ids(world.palace.retrieve(of="week:20261130")) == [
        "day:20261206"]
    assert ids(world.palace.retrieve(date="2026-12-06")) == [
        f"episode:{sunday}"]
    assert ids(world.palace.retrieve(date="2026-12")) == ["week:20261207"]


def test_a_row_of_a_month_belongs_to_that_month(world):
    # The move is March 2026 as a whole, which starts on Sunday 1 March,
    # in the week from Monday 23 February, which starts in February.
    moved = Row(f"event:{world.moved_event}", "event", None,
                "(March 2026) Jonah Price moved to Fenwick in March 2026.")
    assert world.palace.retrieve(date="2026-03") == [moved]
    assert world.palace.retrieve(of="month:202603") == [moved]
    for arguments in [{"date": "2026-02"}, {"of": "month:202602"},
                      {"date": "2026-03-01"}, {"of": "week:20260223"}]:
        assert world.palace.retrieve(**arguments) == [], arguments


def test_a_row_of_a_month_or_a_year_is_in_no_day_or_week(world):
    palace = world.palace
    # Monday 1 June 2026 starts a week of June, and Thursday 1 January 2026
    # lies in the week from Monday 29 December 2025.
    [june, swim], _ = crowd(palace, ["Jonah Price painted the shed.",
                                     "Jonah Price learned to swim."],
                            dates=["2026-06", "2026"])
    for arguments in [{"date": "2026-06-01"}, {"of": "day:20260601"},
                      {"of": "week:20260601"}, {"date": "2026-01-01"},
                      {"of": "week:20251229"}, {"date": "2026-01"},
                      {"date": "2025-12"}, {"date": "2025"}]:
        assert palace.retrieve(**arguments) == [], arguments
    assert ids(palace.retrieve(date="2026-06")) == [f"episode:{june}"]
    assert ids(palace.retrieve(date="2026")) == [
        f"episode:{swim}", "month:202603", "month:202606", "month:202612"]


WEEKEND = {"from": "2026-12-05", "to": "2026-12-06"}

LAST_WEEK_OF_NOVEMBER = ("The week from Monday 30 November 2026 to Sunday 6 "
                         "December 2026")


def test_a_week_opened_gives_its_own_rows_then_its_days(world):
    # Told on Wednesday 9 December of the week before: its weekend; two
    # days of it, made an event; and its Sunday alone, which is that
    # day's.
    palace = world.palace
    [walked, fair, fished], [at_the_fair] = crowd(palace, [
        "Jonah Price walked the canal path.", "Jonah Price was at a fair.",
        "Jonah Price fished."], dates=[
        WEEKEND, {"from": "2026-12-03", "to": "2026-12-04"}, "2026-12-06"],
        events=[("Jonah Price was at the Fenwick fair.",
                 ["Jonah Price was at a fair."])])
    found = palace.retrieve(of="week:20261130")
    assert found == [
        Row(f"event:{at_the_fair}", "event", None,
            "(3 to 4 December 2026) Jonah Price was at the Fenwick fair."),
        Row(f"episode:{walked}", "episode", None,
            "(5 to 6 December 2026) Jonah Price walked the canal path."),
        Row("day:20261206", "day", None,
            "Sunday 6 December 2026: no summary yet; 1 episode that belongs "
            "to no event is recorded."),
    ]
    # The row of several days is under none of them, and the day's own
    # row is under no week.
    assert ids(palace.retrieve(date="2026-12-06")) == [f"episode:{fished}"]
    for day in ("2026-12-03", "2026-12-04", "2026-12-05"):
        assert palace.retrieve(date=day) == [], day
    # The week is November's, since it starts there, and counts its own
    # rows with its day's.
    assert palace.retrieve(date="2026-11") == [
        Row("week:20261130", "week", None,
            f"{LAST_WEEK_OF_NOVEMBER}: no summary yet; 1 event and 2 "
            "episodes that belong to no event are recorded.")]
    assert ids(palace.retrieve(date="2026-12")) == ["week:20261207"]
    assert fair not in [walked, fished]


def test_a_week_that_holds_only_a_row_of_its_own_is_listed_and_opened(
        world):
    palace = world.palace
    [walked], _ = crowd(palace, ["Jonah Price walked the canal path."],
                        dates=[WEEKEND])
    assert palace.retrieve(date="2026-11") == [
        Row("week:20261130", "week", None,
            f"{LAST_WEEK_OF_NOVEMBER}: no summary yet; 1 episode that "
            "belongs to no event is recorded.")]
    assert ids(palace.retrieve(of="week:20261130")) == [f"episode:{walked}"]


def test_a_weeks_row_gives_its_summary_and_patterns_and_opens_to_its_own_rows(
        world):
    # A walk over the weekend, told once, which is the week's own row and
    # counts for the Saturday, and a walk on the Thursday before it.
    palace = world.palace
    [walked, _], _ = crowd(
        palace, ["Jonah Price walked the canal path.",
                 "Jonah Price walked the towpath."],
        dates=[WEEKEND, "2026-12-03"])
    told = ("Jonah Price walked by the canal, as told of two days of the "
            "week: Thursday 3 and Saturday 5 December 2026.")
    summarised(palace, "week", {"week:20261130": "A week with two walks."},
               patterns={"week:20261130": {"patterns": [
                   {"entity": Ent(USER), "text": told,
                    "episodes": [Ep("canal path"), Ep("towpath")]}]}})
    assert palace.retrieve(date="2026-11") == [
        Row("week:20261130", "week", None,
            f"{LAST_WEEK_OF_NOVEMBER}\n\nA week with two walks.\n\n"
            f"Patterns:\n- {told}")]
    assert ids(palace.retrieve(of="week:20261130")) == [
        f"episode:{walked}", "day:20261203"]


def test_a_row_of_several_days_is_given_with_the_finest_period_that_holds_them(
        world):
    palace = world.palace
    [cold, leeds, sea, new_year], _ = crowd(palace, [
        "Jonah Price had a cold.", "Jonah Price was in Leeds.",
        "Jonah Price was at sea.", "Jonah Price stayed at Hobb's Lock."],
        dates=[{"from": "2026-11-10", "to": "2026-11-20"},
               {"from": "2026-11-28", "to": "2026-12-03"},
               {"from": "2025-12-24", "to": "2026-01-03"},
               {"from": "2025-12-31", "to": "2026-01-01"}])
    # Ten days of two weeks of November: the month's own.
    assert palace.retrieve(of="month:202611") == [
        Row(f"episode:{cold}", "episode", None,
            "(10 to 20 November 2026) Jonah Price had a cold.")]
    # Across the end of November: the year's own, before its months.
    assert palace.retrieve(of="year:2026")[:2] == [
        Row(f"episode:{leeds}", "episode", None,
            "(28 November to 3 December 2026) Jonah Price was in Leeds."),
        Row("month:202603", "month", None,
            "March 2026, the weeks from Monday 2 March 2026 to Sunday 5 "
            "April 2026: no summary yet; 1 event is recorded.")]
    # Across the end of 2025, which no calendar year contains: the year it
    # starts in. Within the week of Monday 29 December 2025: that week,
    # and so December 2025.
    assert palace.retrieve(date="2025") == [
        Row(f"episode:{sea}", "episode", None,
            "(24 December 2025 to 3 January 2026) Jonah Price was at sea."),
        Row("month:202512", "month", None,
            "December 2025, the weeks from Monday 1 December 2025 to Sunday "
            "4 January 2026: no summary yet; 1 episode that belongs to no "
            "event is recorded.")]
    assert ids(palace.retrieve(date="2025-12")) == ["week:20251229"]
    assert palace.retrieve(of="week:20251229") == [
        Row(f"episode:{new_year}", "episode", None,
            "(31 December 2025 to 1 January 2026) Jonah Price stayed at "
            "Hobb's Lock.")]
    assert palace.retrieve(date="2026-01") == []


def test_a_stated_time_of_day_is_a_rows_time_on_the_day_that_holds_it(world):
    [alarm, storm], _ = crowd(world.palace, [
        "Jonah Price's alarm went off.", "A storm woke Jonah Price."],
        dates=["2026-12-09T05:40", "2026-12-09T02:10"])
    # Ten past two belongs to Tuesday 8 December, a day starting at four.
    assert world.palace.retrieve(date="2026-12-09")[0] == Row(
        f"episode:{alarm}", "episode", at(9, 5, 40),
        "Jonah Price's alarm went off.")
    assert world.palace.retrieve(date="2026-12-08")[-1] == Row(
        f"episode:{storm}", "episode", at(9, 2, 10),
        "A storm woke Jonah Price.")


def test_a_month_gives_its_own_rows_after_its_summary_before_its_weeks(
        world):
    palace = world.palace
    [boxes], _ = crowd(palace, ["Jonah Price packed boxes."],
                       dates=["2026-03"])
    [keys], _ = crowd(palace, ["Jonah Price collected the keys."],
                      start=at(9, 10, month=3))
    # Written last, since each row written marks its periods' summaries
    # out of date.
    summarised(palace, "month", {"month:202603": "A month of moving.",
                                 "week:20260309": "A week of keys."})
    found = palace.retrieve(date="2026-03")
    assert found == [
        Row("month:202603", "month", None,
            "March 2026, the weeks from Monday 2 March 2026 to Sunday 5 "
            "April 2026\n\nA month of moving."),
        Row(f"event:{world.moved_event}", "event", None,
            "(March 2026) Jonah Price moved to Fenwick in March 2026."),
        Row(f"episode:{boxes}", "episode", None,
            "(March 2026) Jonah Price packed boxes."),
        Row("week:20260309", "week", None,
            "The week from Monday 9 March 2026 to Sunday 15 March 2026\n\n"
            "A week of keys."),
    ]
    assert palace.retrieve(of="month:202603") == found[1:]
    assert ids(palace.retrieve(of="week:20260309")) == ["day:20260309"]
    assert ids(palace.retrieve(date="2026-03-09")) == [
        "day:20260309", f"episode:{keys}"]


def test_a_year_its_summary_its_own_rows_then_its_months(world):
    palace = world.palace
    [swim], _ = crowd(palace, ["Jonah Price learned to swim."],
                      dates=["2026"])
    summarised(palace, "year", {
        "year:2026": "The year Jonah Price moved to Fenwick.",
        "month:202603": "A month of moving.",
        "month:202612": "A month of settling in."})
    found = palace.retrieve(date="2026")
    assert found == [
        Row("year:2026", "year", None,
            "2026, the weeks from Monday 5 January 2026 to Sunday 3 January "
            "2027\n\nThe year Jonah Price moved to Fenwick."),
        Row(f"episode:{swim}", "episode", None,
            "(2026) Jonah Price learned to swim."),
        Row("month:202603", "month", None,
            "March 2026, the weeks from Monday 2 March 2026 to Sunday 5 "
            "April 2026\n\nA month of moving."),
        Row("month:202612", "month", None,
            f"{DECEMBER}\n\nA month of settling in."),
    ]
    assert palace.retrieve(of="year:2026") == found[1:]
    # The month's own row is under the month, not the year.
    assert f"event:{world.moved_event}" not in ids(found)


def test_a_period_counts_the_rows_that_belong_to_it(world):
    palace = world.palace
    crowd(palace, ["Jonah Price learned to swim.", "Jonah Price saw the sea."],
          dates=["2026", "2026-12"])
    months = {row.id: row.text for row in palace.retrieve(of="year:2026")}
    assert months["month:202603"].endswith(
        ": no summary yet; 1 event is recorded.")
    # The week's three events and four episodes, and the one of December
    # as a whole.
    assert months["month:202612"] == (
        f"{DECEMBER}: no summary yet; 3 events and 5 episodes that belong "
        "to no event are recorded.")
    [sea, week] = palace.retrieve(of="month:202612")
    assert sea.text == "(December 2026) Jonah Price saw the sea."
    assert week.text == f"{FIRST_WEEK}: no summary yet; {HELD}"


def test_a_stale_period_summary_is_said_to_be_out_of_date_and_listed(
        world):
    [gate], _ = crowd(world.palace, ["Jonah Price fixed the gate."],
                      start=at(15, 9))
    summarised(world.palace, "week", {"week:20261214": "Old."})
    # A correction of a later week replaces the week's one row, which puts
    # its summary out of date. A period with a summary is listed, whether
    # or not it holds a row.
    fence = "Jonah Price fixed the fence, not the gate."
    crowd(world.palace, [fence], start=at(22, 9), kind="correction",
          replacing={fence: gate})
    weeks = {row.id: row.text for row in world.palace.retrieve(
        date="2026-12")}
    assert weeks["week:20261214"] == (
        "The week from Monday 14 December 2026 to Sunday 20 December 2026: "
        "its summary is out of date; nothing is recorded.")


def test_a_period_that_holds_one_row_says_so_in_the_singular(world):
    [one], _ = crowd(world.palace, ["Jonah Price fixed the gate."],
                     start=at(15, 9))
    weeks = {row.id: row.text for row in world.palace.retrieve(
        date="2026-12")}
    assert weeks["week:20261214"].endswith(
        "no summary yet; 1 episode that belongs to no event is recorded.")
    assert ids(world.palace.retrieve(of="week:20261214")) == [
        "day:20261215"]
    assert ids(world.palace.retrieve(date="2026-12-15")) == [
        f"episode:{one}"]


def test_the_first_and_last_periods_of_the_calendar_are_read(world):
    for arguments in [{"date": "0001-01-01"}, {"date": "0001-01"},
                      {"date": "0001"}, {"date": "9999-12-31"},
                      {"date": "9999-12"}, {"date": "9999"},
                      {"of": "week:00010101"}, {"of": "week:99991227"},
                      {"of": "month:999912"}, {"of": "year:9999"},
                      {"of": "day:99991231"}, {"of": "year:0001"}]:
        assert world.palace.retrieve(**arguments) == [], arguments
