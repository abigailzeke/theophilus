"""The rows of periods, for every adapter: the live events, and the live
episodes that joined no event, that belong to the periods asked for, by
start, then by end, then events before episodes, then by id; the live
episodes of the periods whether or not they joined an event, by start,
then by end, then by id; each period they hold; and each entity with the
start of its latest live episode.

The store works out no period: each row is written with its range and the
period logic gave it, and is given back with both. It takes that period
and refuses every other, so that its verdict and logic's are one over a
spread of ranges, at three hours a day may start."""

from datetime import date, datetime, time, timedelta, timezone

import pytest

from mindpalace.errors import WriteRefusedError
from mindpalace.logic.periods import Period, lineage, monday_of, of_range
from mindpalace.store.port import Episode, Event

SGT = timezone(timedelta(hours=8))
UTC = timezone.utc

DAY = timedelta(days=1)


def at(day, hour=12, zone=SGT):
    return datetime(2026, 12, day, hour, 0, tzinfo=zone)


def day_of(when):
    """The day a time belongs to, a day starting at four."""
    return (when - timedelta(hours=4)).date()


def days(first, last, zone=SGT):
    """The range of the days of December 2026 from first to last, a day
    starting at four: it ends as the day after last starts."""
    return at(first, 4, zone), at(last, 4, zone) + DAY


# The week of Monday 7 December 2026, and December as its summary is kept.
WEEK = ("week", date(2026, 12, 7))
MONTH = ("month", date(2026, 12, 7))


# A message said after every range an episode here starts, since no
# range starts after its message.
SAID = datetime(2038, 12, 31, 12, 0, tzinfo=SGT)


@pytest.fixture
def held(store):
    with store.write() as unit:
        return {"task": unit.add_task("extract", {}, at(1)),
                "message": unit.add_message("s", SAID, "user", "Ada sang.",
                                            None, None),
                "ada": unit.add_entity("Ada", "ada", (), "", None),
                "theo": unit.add_entity("Theo", "theo", (), "", None),
                "moss": unit.add_entity("Moss", "moss", (), "", None)}


def episode(unit, held, when, entities=("ada",), kind="happening",
            until=None, period=None):
    """An episode at a moment, or with until, over a range, which belongs
    to the period given, or to the day its start belongs to."""
    return unit.add_episode(
        when, until or when, period or ("day", day_of(when)), "Ada sang.",
        kind, held["message"], held["task"],
        [held[name] for name in entities])


def event(unit, held, when, replaces=None, until=None, period=None):
    return unit.add_event(
        when, until or when, period or ("day", day_of(when)), "Ada sang.",
        held["task"], replaces)


def seventh(unit):
    return unit.period_rows([("day", date(2026, 12, 7))])


def test_no_period_holds_a_row_in_an_empty_record(store):
    with store.read() as unit:
        assert unit.period_rows([("day", date(2026, 12, 7)), WEEK]) == ()
        assert unit.held_periods() == frozenset()
        assert unit.last_seen() == {}


def test_a_periods_rows_are_live_events_and_live_episodes_of_no_event(
        store, held):
    with store.write() as unit:
        joined = episode(unit, held, at(7))
        alone = episode(unit, held, at(7, 13))
        kept = event(unit, held, at(7, 14))
        unit.join_event([joined], kept)
        replaced_event = event(unit, held, at(7, 15))
        replacing = event(unit, held, at(7, 16), replaces=replaced_event)
        replaced = episode(unit, held, at(7, 17))
        correction = episode(unit, held, at(7, 18), kind="correction")
        unit.replace_episode(correction, replaced)
    with store.read() as unit:
        found = seventh(unit)
        assert [(type(row), row.id) for row in found] == [
            (Episode, alone), (Event, kept), (Event, replacing),
            (Episode, correction)]
        assert found[0] == unit.episode(alone)
        assert found[1] == unit.event(kept)


def test_a_row_is_given_back_with_its_range_and_its_period(store, held):
    start, end = days(5, 6)
    with store.write() as unit:
        weekend = episode(unit, held, start, until=end,
                          period=("week", date(2026, 11, 30)))
        moment = event(unit, held, at(7, 18))
    with store.read() as unit:
        found = unit.episode(weekend)
        assert (found.start, found.end) == (start, end)
        assert found.start.utcoffset() == timedelta(hours=8)
        assert found.period == ("week", date(2026, 11, 30))
        found = unit.event(moment)
        assert found.start == found.end == at(7, 18)
        assert found.period == ("day", date(2026, 12, 7))


def test_the_rows_come_by_start_then_events_then_id(store, held):
    with store.write() as unit:
        # Ten at night in Singapore is two in the afternoon in London.
        late_episode = episode(unit, held, at(7, 22))
        london_event = event(unit, held, at(7, 14, UTC))
        first_episode = episode(unit, held, at(7, 9))
        early_event = event(unit, held, at(7, 9))
        london_episode = episode(unit, held, at(7, 14, UTC))
        second_episode = episode(unit, held, at(7, 9))
    with store.read() as unit:
        assert [row.id for row in seventh(unit)] == [
            early_event, first_episode, second_episode, london_event,
            late_episode, london_episode]


def test_of_two_rows_with_one_start_the_one_that_ends_first_comes_first(
        store, held):
    start, end = days(7, 7)
    with store.write() as unit:
        # Each starts as Monday 7 December starts: the whole day, written
        # first, and a moment at that instant; then an event of each.
        whole_episode = episode(unit, held, start, until=end)
        moment_episode = episode(unit, held, start)
        whole_event = event(unit, held, start, until=end)
        moment_event = event(unit, held, start)
        two_days = episode(unit, held, start, until=end + DAY, period=WEEK)
    with store.read() as unit:
        assert [row.id for row in seventh(unit)] == [
            moment_event, moment_episode, whole_event, whole_episode]
        assert [row.id for row in unit.period_rows(
            [("day", date(2026, 12, 7)), WEEK])] == [
            moment_event, moment_episode, whole_event, whole_episode,
            two_days]


def test_one_instant_in_two_offsets_is_one_instant_to_the_millisecond(
        store, held):
    # The seconds before and after 03:14:08 on 19 January 2038 in London:
    # at each instant an event and an episode written in London, and an
    # event and an episode fourteen hours east. Each belongs to the day
    # its own clock shows, so two periods hold them.
    east = timezone(timedelta(hours=14))
    start = datetime(2038, 1, 19, 3, 14, 7, tzinfo=UTC)
    expected = []
    with store.write() as unit:
        for n in range(80):
            when = start + timedelta(milliseconds=25 * n)
            events = [event(unit, held, when.astimezone(zone))
                      for zone in (UTC, east)]
            expected += events + [episode(unit, held, when.astimezone(zone))
                                  for zone in (east, UTC)]
    with store.read() as unit:
        assert [row.id for row in unit.period_rows([
            ("day", date(2038, 1, 18)), ("day", date(2038, 1, 19))])] == \
            expected


def test_a_row_belongs_to_the_one_period_it_was_written_with(store, held):
    with store.write() as unit:
        sixth = episode(unit, held, at(6))
        seventh_event = event(unit, held, at(7))
        early = episode(unit, held, at(8, 3))  # before the eighth starts
        eighth = episode(unit, held, at(8, 5))
        ninth = event(unit, held, at(9))
        weekend = episode(unit, held, *days(12, 13)[:1],
                          until=days(12, 13)[1], period=WEEK)
        spell = event(unit, held, *days(10, 20)[:1], until=days(10, 20)[1],
                      period=MONTH)
        year = episode(unit, held, datetime(2026, 1, 1, 4, tzinfo=SGT),
                       until=datetime(2027, 1, 1, 4, tzinfo=SGT),
                       period=("year", date(2026, 1, 5)))
    with store.read() as unit:
        def ids(*periods):
            return [row.id for row in unit.period_rows(periods)]

        def day(number):
            return ("day", date(2026, 12, number))

        assert ids(day(7), day(8)) == [seventh_event, early, eighth]
        assert ids(day(8)) == [eighth]
        assert ids(day(8), day(7), day(8)) == [seventh_event, early, eighth]
        # A week gives its own rows, and none of its days'.
        assert ids(WEEK) == [weekend]
        assert ids(MONTH) == [spell]
        assert ids(("year", date(2026, 1, 5))) == [year]
        assert ids(day(12), day(13)) == []
        assert ids(day(6), day(9), WEEK, MONTH) == [
            sixth, ninth, spell, weekend]
        # A period is its kind and its first day together.
        assert ids(("week", date(2026, 12, 8)), ("day", date(2026, 12, 14)),
                   ("month", date(2026, 12, 1))) == []
        assert ids() == []


# A period's episodes, joined or not.

def test_a_periods_episodes_are_its_live_ones_joined_or_not(store, held):
    with store.write() as unit:
        alone = episode(unit, held, at(7, 13))
        joined = episode(unit, held, at(7, 9))
        kept = event(unit, held, at(7, 14))
        unit.join_event([joined], kept)
        # An episode joined to an event of another period is still its
        # own period's.
        elsewhere = event(unit, held, at(9))
        far = episode(unit, held, at(7, 20))
        unit.join_event([far], elsewhere)
        # A replaced episode is given no more, and its correction is.
        replaced = episode(unit, held, at(7, 17))
        correction = episode(unit, held, at(7, 18), kind="correction")
        unit.replace_episode(correction, replaced)
        weekend = episode(unit, held, days(12, 13)[0],
                          until=days(12, 13)[1], period=WEEK)
        ninth = episode(unit, held, at(9, 10))
    with store.read() as unit:
        found = unit.episodes_of_periods([("day", date(2026, 12, 7))])
        assert [row.id for row in found] == [joined, alone, correction, far]
        assert all(isinstance(row, Episode) for row in found)
        assert found[0] == unit.episode(joined)
        assert found[0].event == kept and found[3].event == elsewhere
        # A week gives its own episodes, and none of its days'.
        assert [row.id for row in unit.episodes_of_periods([WEEK])] == [
            weekend]
        assert [row.id for row in unit.episodes_of_periods([
            WEEK, ("day", date(2026, 12, 9)), ("day", date(2026, 12, 7)),
            ("day", date(2026, 12, 9))])] == [
            joined, alone, correction, far, ninth, weekend]
        assert unit.episodes_of_periods([("day", date(2026, 12, 8))]) == ()
        assert unit.episodes_of_periods([]) == ()


def test_a_periods_episodes_come_by_start_then_end_then_id(store, held):
    start, end = days(7, 7)
    with store.write() as unit:
        # Ten at night in Singapore is two in the afternoon in London.
        late = episode(unit, held, at(7, 22))
        whole = episode(unit, held, start, until=end)
        london = episode(unit, held, at(7, 14, UTC))
        first = episode(unit, held, start)
        second = episode(unit, held, start)
    with store.read() as unit:
        assert [row.id for row in unit.episodes_of_periods(
            [("day", date(2026, 12, 7))])] == [
            first, second, whole, late, london]


def test_each_period_held_is_given_once(store, held):
    with store.write() as unit:
        episode(unit, held, at(7))
        episode(unit, held, at(7, 13))
        joined = episode(unit, held, at(9))
        kept = event(unit, held, at(8))
        unit.join_event([joined], kept)
        event(unit, held, at(7, 15))
        episode(unit, held, days(12, 13)[0], until=days(12, 13)[1],
                period=WEEK)
        event(unit, held, days(12, 13)[0], until=days(12, 13)[1],
              period=WEEK)
        event(unit, held, days(10, 20)[0], until=days(10, 20)[1],
              period=MONTH)
        event(unit, held, days(10, 10)[0], until=days(10, 10)[1])
        replaced = event(unit, held, at(11))
        event(unit, held, at(12), replaces=replaced)
        older = episode(unit, held, at(13))
        unit.replace_episode(episode(unit, held, at(14), kind="correction"),
                             older)
    with store.read() as unit:
        assert unit.held_periods() == {
            ("day", date(2026, 12, 7)), ("day", date(2026, 12, 8)), WEEK,
            MONTH, ("day", date(2026, 12, 10)), ("day", date(2026, 12, 12)),
            ("day", date(2026, 12, 14))}


# The latest episode of each entity.

def test_each_entity_is_last_seen_at_its_latest_live_episode(store, held):
    with store.write() as unit:
        episode(unit, held, at(7), ("ada", "theo"))
        episode(unit, held, at(9, 9), ("ada",))
        # The ninth at four in the afternoon in London is midnight in
        # Singapore, which is later than nine in the morning there.
        episode(unit, held, at(9, 16, UTC), ("theo",))
        episode(unit, held, at(8), ("theo",))
        replaced = episode(unit, held, at(20), ("ada", "moss"))
        unit.replace_episode(
            episode(unit, held, at(10), ("moss",), kind="correction"),
            replaced)
    with store.read() as unit:
        seen = unit.last_seen()
    assert seen == {held["ada"]: at(9, 9), held["theo"]: at(9, 16, UTC),
                    held["moss"]: at(10)}
    assert seen[held["theo"]].utcoffset() == timedelta(0)


def test_of_two_latest_episodes_at_one_instant_the_later_written_is_seen(
        store, held):
    with store.write() as unit:
        episode(unit, held, at(7, 12, UTC))
        episode(unit, held, at(7, 20))
    with store.read() as unit:
        [(entity, time)] = unit.last_seen().items()
    assert time == at(7, 20) and time.utcoffset() == timedelta(hours=8)


def test_of_two_latest_episodes_with_one_start_the_one_that_ends_later_is(
        store, held):
    start, end = days(7, 8)
    with store.write() as unit:
        episode(unit, held, start, ("ada",), until=end, period=WEEK)
        episode(unit, held, start, ("ada",))
        episode(unit, held, start.astimezone(UTC), ("theo",))
        episode(unit, held, start, ("theo",), until=days(7, 7)[1])
    with store.read() as unit:
        seen = unit.last_seen()
    assert seen == {held["ada"]: start, held["theo"]: start}
    assert seen[held["theo"]].utcoffset() == timedelta(hours=8)


# The period a row is written with: the finest that contains its range, as
# logic works it out, and no other.

def whole_days(first, last, hour, zone=SGT):
    """The range of the days from first to last, a day starting at
    hour: it ends as the day after last starts."""
    return (datetime.combine(first, time(hour), zone),
            datetime.combine(last + DAY, time(hour), zone))


def moment(day, hour, minute=0, zone=SGT, millisecond=0):
    when = datetime.combine(day, time(hour, minute), zone) + timedelta(
        milliseconds=millisecond)
    return when, when


LONDON_SUMMER = timezone(timedelta(hours=1))


def spread(hour):
    """Ranges a row may hold, each whole days at the hour given or a
    moment: the boundaries worked by hand for a message at 01:30 on
    Tuesday 8 December 2026 and on Friday 1 January 2027, the two ends of
    November, a month told in summer time and one whose ends take two
    offsets, and runs of days from around a month's end, a year's end and
    the end of a leap February."""
    ranges = [
        # Today, yesterday, this month and this year, for a message in the
        # small hours of Tuesday 8 December 2026.
        whole_days(date(2026, 12, 7), date(2026, 12, 7), hour),
        whole_days(date(2026, 12, 6), date(2026, 12, 6), hour),
        whole_days(date(2026, 12, 1), date(2026, 12, 31), hour),
        whole_days(date(2026, 1, 1), date(2026, 12, 31), hour),
        # Across a month's end in two weeks and in one, and across a
        # year's end in one week and in two.
        whole_days(date(2026, 11, 29), date(2026, 12, 2), hour),
        whole_days(date(2026, 11, 30), date(2026, 12, 2), hour),
        whole_days(date(2025, 12, 29), date(2026, 1, 2), hour),
        whole_days(date(2025, 12, 24), date(2026, 1, 3), hour),
        # The message's own moment, and a time it states.
        moment(date(2026, 12, 8), 1, 30),
        moment(date(2026, 12, 8), 1),
        # For a message in the small hours of 1 January 2027: today, the
        # week's last four days, and November to December.
        whole_days(date(2026, 12, 31), date(2026, 12, 31), hour),
        whole_days(date(2026, 12, 28), date(2026, 12, 31), hour),
        whole_days(date(2026, 11, 1), date(2026, 12, 31), hour),
        moment(date(2027, 1, 1), 1, 30),
        # November, and the moments at either side of its two ends.
        whole_days(date(2026, 11, 1), date(2026, 11, 30), hour),
        moment(date(2026, 12, 1), hour),
        moment(date(2026, 12, 1), hour, millisecond=-1),
        moment(date(2026, 11, 1), hour),
        moment(date(2026, 11, 1), hour, millisecond=-1),
        # March told from London in summer, and with its two ends in two
        # offsets.
        whole_days(date(2026, 3, 1), date(2026, 3, 31), hour, LONDON_SUMMER),
        (datetime.combine(date(2026, 3, 1), time(hour), UTC),
         datetime.combine(date(2026, 4, 1), time(hour), LONDON_SUMMER)),
    ]
    for anchor in (date(2025, 12, 26), date(2026, 11, 26),
                   date(2028, 2, 24)):
        for shift in (0, 2, 4, 6):
            first = anchor + shift * DAY
            for length in (1, 2, 4, 7, 8, 30, 40):
                ranges.append(whole_days(first, first + (length - 1) * DAY,
                                         hour))
    return ranges


def candidates(start, end, hour):
    """Periods a row of this range might be filed under, each named as the
    store names it: for the days about its two ends, each day's own day,
    week, calendar month and calendar year, and the periods above its day
    as the summaries are made."""
    def day(when):
        return (when.replace(tzinfo=None) - timedelta(hours=hour)).date()

    found = set()
    for end_day in (day(start), day(end)):
        for near in (end_day - DAY, end_day, end_day + DAY):
            found.update(period.key for period in (
                *lineage(Period("day", near)),
                Period("week", monday_of(near)),
                Period("month", near.replace(day=1)),
                Period("year", near.replace(month=1, day=1))))
    return found


@pytest.mark.parametrize("hour", [4, 0, 23])
def test_a_row_is_taken_with_the_finest_period_of_its_range_and_no_other(
        store, hour):
    with store.write() as unit:
        unit.change_settings({"day_start_hour": hour})
        task = unit.add_task("extract", {}, at(1))
        # Said after every range here starts.
        message = unit.add_message("s", datetime(2031, 1, 1, tzinfo=SGT),
                                   "user", "Ada sang.", None, None)

    def episode(unit, start, end, period):
        unit.add_episode(start, end, period, "Ada sang.", "happening",
                         message, task, ())

    def event(unit, start, end, period):
        unit.add_event(start, end, period, "Ada sang.", task)

    disagreements = []
    written = 0
    with store.write() as unit:
        for start, end in spread(hour):
            logics = of_range(start, end, hour).key
            periods = candidates(start, end, hour)
            assert logics in periods
            for period in sorted(periods):
                for write in (episode, event):
                    try:
                        with unit.savepoint():
                            write(unit, start, end, period)
                    except WriteRefusedError:
                        taken = False
                    else:
                        taken = True
                    written += 1
                    if taken != (period == logics):
                        disagreements.append(
                            (write.__name__, start, end, period, logics))
    assert written > 2000
    assert disagreements == []
