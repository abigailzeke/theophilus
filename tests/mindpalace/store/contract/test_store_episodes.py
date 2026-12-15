"""Episodes, for every adapter: an episode written is read back as it was,
its range and its period with it, its message and its entities ascending;
the episodes of tasks come by id, live and replaced; an event is joined
once, and a correction replaces an older episode once; the candidates of
a correction, by its entities and by the range they overlap, are live and
below its id, by id; and each write the rules of the record forbid, a
period other than the finest that contains the range and a range that
starts after its message among them, or that names a row which does not
exist, is refused."""

from datetime import date, datetime, timedelta, timezone

import pytest

from mindpalace.errors import WriteRefusedError
from mindpalace.store.port import Episode

SGT = timezone(timedelta(hours=8))
UTC = timezone.utc
NOON = datetime(2026, 12, 7, 12, 0, tzinfo=SGT)
TODAY = ("day", date(2026, 12, 7))
DAY = timedelta(days=1)

# When the messages here were said: after every range an episode here
# starts, since no range starts after its message.
SAID = datetime(2026, 12, 31, 12, 0, tzinfo=SGT)

# The week of Monday 30 November 2026, and December as its summary is
# kept.
WEEK = ("week", date(2026, 11, 30))
MONTH = ("month", date(2026, 12, 7))


def at(day, hour=12, minute=0, zone=SGT):
    """A time in December 2026, at an hour after a day starts."""
    return datetime(2026, 12, day, hour, minute, tzinfo=zone)


@pytest.fixture
def held(store):
    """Three entities, two messages and three tasks; gives their ids by
    name."""
    with store.write() as unit:
        ids = {name: unit.add_entity(name, name.lower(), (), "", None)
               for name in ("Ada", "Theo", "Moss")}
        ids["said"] = unit.add_message("s", SAID, "user", "Ada charted it.",
                                       None, None)
        ids["answered"] = unit.add_message("s", SAID, "agent", "Noted.",
                                           None, None)
        ids["extract"] = unit.add_task("extract", {}, NOON)
        ids["later"] = unit.add_task("extract", {}, NOON)
        ids["decide"] = unit.add_task("decide", {}, NOON)
    return ids


def day_of(when):
    """The day a time belongs to, a day starting at four, as it does until
    the settings say otherwise."""
    return (when - timedelta(hours=4)).date()


def days(first, last, zone=SGT):
    """The range of the days of December 2026 from first to last, a day
    starting at four: it ends as the day after last starts."""
    return at(first, 4, 0, zone), at(last, 4, 0, zone) + DAY


def add(unit, held, when=NOON, entities=("Ada",), kind="happening",
        task="extract", sentence="Ada charted the Quillback reef.",
        message="said", until=None, period=None):
    """An episode at a moment, or with until, over a range, which belongs
    to the period given, or to the day its start belongs to."""
    return unit.add_episode(when, until or when,
                            period or ("day", day_of(when)), sentence, kind,
                            held[message], held[task],
                            [held[name] for name in entities])


def an_event(unit, held, text="Ada charted.", replaces=None):
    """An event at noon on the day of the tests."""
    return unit.add_event(NOON, NOON, TODAY, text, held["decide"], replaces)


def episodes(store):
    """Every episode, as the episodes of every task the store holds."""
    with store.read() as unit:
        return unit.episodes_of_tasks(
            [task.id for task in unit.list_tasks(100)])


def refused(store, write, *values):
    before = episodes(store)
    with pytest.raises(WriteRefusedError) as error:
        with store.write() as unit:
            write(unit)
    assert str(error.value)
    for value in values:
        assert str(value) not in str(error.value)
    assert episodes(store) == before


def test_an_episode_is_read_back_as_it_was_written(store, held):
    when = at(7, 18, 2, timezone(timedelta(hours=-5)))
    with store.write() as unit:
        id = unit.add_episode(when, when, TODAY, "Ada sang at Corinth.",
                              "happening", held["answered"],
                              held["extract"], [held["Moss"], held["Ada"]])
    with store.read() as unit:
        found = unit.episode(id)
    assert found == Episode(
        id=id, start=when, end=when, period=TODAY,
        sentence="Ada sang at Corinth.", kind="happening",
        message=held["answered"], event=None,
        replaces=None, replaced_by=None, task=held["extract"],
        entities=(held["Ada"], held["Moss"]))
    assert found.start.utcoffset() == timedelta(hours=-5)
    assert found.end.utcoffset() == timedelta(hours=-5)


def test_each_episode_keeps_the_message_it_was_given(store, held):
    with store.write() as unit:
        first = add(unit, held, message="answered")
        second = add(unit, held)
        event = an_event(unit, held, "Ada charted.")
        unit.join_event([first], event)
        correction = add(unit, held, kind="correction", message="answered")
        unit.replace_episode(correction, second)
    with store.read() as unit:
        assert [unit.episode(id).message for id in
                (first, second, correction)] == [
            held["answered"], held["said"], held["answered"]]
        assert [episode.message for episode in unit.episodes_of_tasks(
            [held["extract"]])] == [held["answered"], held["said"],
                                    held["answered"]]
        assert [episode.message for episode in
                unit.episodes_of_events([event])] == [held["answered"]]
        assert [episode.message for episode, _ in unit.episodes_concerning(
            correction + 1, [held["Ada"]])] == [held["answered"]] * 2
        assert [episode.message for episode in unit.episodes_overlapping(
            correction + 1, *days(7, 7))] == [held["answered"]] * 2


@pytest.mark.parametrize("start, end, period", [
    (at(7, 4), at(8, 4), TODAY),
    (at(5, 4), at(7, 4), WEEK),
    (at(1, 4), datetime(2027, 1, 1, 4, tzinfo=SGT), MONTH),
    (at(10, 4), at(21, 4), MONTH),
    (datetime(2026, 1, 1, 4, tzinfo=SGT),
     datetime(2027, 1, 1, 4, tzinfo=SGT), ("year", date(2026, 1, 5))),
    (at(24, 4), datetime(2027, 1, 4, 4, tzinfo=SGT),
     ("year", date(2026, 1, 5))),
], ids=["day", "weekend", "month", "days-of-a-month", "year",
        "across-a-year"])
def test_an_episode_over_a_range_is_read_back_with_the_period_it_was_given(
        store, held, start, end, period):
    with store.write() as unit:
        id = unit.add_episode(start, end, period, "Ada moved to Lyon.",
                              "happening", held["said"], held["extract"],
                              [held["Ada"]])
    with store.read() as unit:
        found = unit.episode(id)
    assert (found.start, found.end, found.period) == (start, end, period)


def test_an_episode_may_concern_no_entity(store, held):
    with store.write() as unit:
        id = add(unit, held, entities=())
    with store.read() as unit:
        assert unit.episode(id).entities == ()


def test_an_episode_no_row_holds_is_none(store, held):
    with store.read() as unit:
        assert unit.episode(1) is None
    with store.write() as unit:
        id = add(unit, held)
    with store.read() as unit:
        assert unit.episode(id + 1) is None


def test_the_episodes_of_tasks_come_by_id_live_and_replaced(store, held):
    with store.write() as unit:
        first = add(unit, held, task="later")
        second = add(unit, held)
        third = add(unit, held, kind="correction", task="later")
        unit.replace_episode(third, first)
    with store.read() as unit:
        assert [e.id for e in unit.episodes_of_tasks([held["later"]])] == \
            [first, third]
        assert [e.id for e in unit.episodes_of_tasks(
            [held["later"], held["extract"], 999_999])] == \
            [first, second, third]
        assert unit.episodes_of_tasks([held["decide"]]) == ()
        assert unit.episodes_of_tasks([]) == ()
        assert unit.episodes_of_tasks([held["later"]])[0].replaced_by == \
            third


def test_an_event_is_joined_by_these_episodes_alone(store, held):
    with store.write() as unit:
        first, second, third = (add(unit, held) for _ in range(3))
        event = an_event(unit, held, "Ada charted.")
        unit.join_event([third, first], event)
    with store.read() as unit:
        assert [unit.episode(id).event for id in (first, second, third)] == \
            [event, None, event]


def test_joining_no_episode_writes_nothing(store, held):
    with store.write() as unit:
        id = add(unit, held)
        event = an_event(unit, held, "Ada charted.")
        unit.join_event([], event)
    with store.read() as unit:
        assert unit.episode(id).event is None


def test_an_episodes_event_is_set_once(store, held):
    with store.write() as unit:
        id = add(unit, held)
        first = an_event(unit, held, "One.")
        second = an_event(unit, held, "Two.")
        unit.join_event([id], first)
    refused(store, lambda unit: unit.join_event([id], second))
    refused(store, lambda unit: unit.join_event([id], first))


def test_a_replaced_episode_takes_no_event(store, held):
    with store.write() as unit:
        older = add(unit, held)
        correction = add(unit, held, kind="correction")
        unit.replace_episode(correction, older)
        event = an_event(unit, held, "One.")
    refused(store, lambda unit: unit.join_event([older], event))


def test_an_episode_joins_only_a_live_event(store, held):
    with store.write() as unit:
        id = add(unit, held)
        older = an_event(unit, held, "Quillback.")
        current = an_event(unit, held, "Two.", older)
    refused(store, lambda unit: unit.join_event([id], older), "Quillback")
    with store.write() as unit:
        unit.join_event([id], current)
    with store.read() as unit:
        assert unit.episode(id).event == current


def test_an_event_is_joined_only_by_episodes_that_exist(store, held):
    with store.write() as unit:
        id = add(unit, held)
        event = an_event(unit, held, "One.")
    refused(store, lambda unit: unit.join_event([id, 313_131], event),
            "313131")
    with store.read() as unit:
        assert unit.episode(id).event is None


def test_an_episode_joins_an_event_that_exists(store, held):
    with store.write() as unit:
        id = add(unit, held)
    refused(store, lambda unit: unit.join_event([id], 646_464), "646464")
    refused(store, lambda unit: unit.join_event([], 646_464), "646464")


def test_a_correction_replaces_an_older_episode_which_is_marked_replaced(
        store, held):
    with store.write() as unit:
        older = add(unit, held)
        correction = add(unit, held, kind="correction",
                         sentence="Ada never charted it.")
        unit.replace_episode(correction, older)
    with store.read() as unit:
        assert (unit.episode(correction).replaces,
                unit.episode(correction).replaced_by) == (older, None)
        assert (unit.episode(older).replaces,
                unit.episode(older).replaced_by) == (None, correction)


def test_a_correction_of_a_correction_replaces_it_in_turn(store, held):
    with store.write() as unit:
        first = add(unit, held)
        second = add(unit, held, kind="correction")
        third = add(unit, held, kind="correction")
        unit.replace_episode(second, first)
    with store.write() as unit:
        unit.replace_episode(third, second)
    with store.read() as unit:
        assert [(unit.episode(id).replaces, unit.episode(id).replaced_by)
                for id in (first, second, third)] == \
            [(None, second), (first, third), (second, None)]


def test_only_a_correction_replaces_an_episode(store, held):
    with store.write() as unit:
        older, newer = add(unit, held), add(unit, held)
    refused(store, lambda unit: unit.replace_episode(newer, older))


def test_a_correction_replaces_only_an_older_episode(store, held):
    with store.write() as unit:
        correction = add(unit, held, kind="correction")
        newer = add(unit, held)
    refused(store, lambda unit: unit.replace_episode(correction, newer))
    refused(store, lambda unit: unit.replace_episode(correction, correction))


def test_a_correction_replaces_once_and_an_episode_is_replaced_once(
        store, held):
    with store.write() as unit:
        first, second = add(unit, held), add(unit, held)
        correction = add(unit, held, kind="correction")
        other = add(unit, held, kind="correction")
        unit.replace_episode(correction, first)
    refused(store, lambda unit: unit.replace_episode(correction, second))
    refused(store, lambda unit: unit.replace_episode(other, first))


def test_a_replacement_names_episodes_that_exist(store, held):
    with store.write() as unit:
        older = add(unit, held)
        correction = add(unit, held, kind="correction")
    refused(store, lambda unit: unit.replace_episode(919_191, older),
            "919191")
    refused(store, lambda unit: unit.replace_episode(correction, 828_282),
            "828282")


def test_an_episode_concerns_entities_that_exist_each_once(store, held):
    refused(store, lambda unit: unit.add_episode(
        NOON, NOON, TODAY, "Quillback.", "happening", held["said"], held["extract"], [held["Ada"], 737_373]),
        "Quillback", "737373")
    refused(store, lambda unit: unit.add_episode(
        NOON, NOON, TODAY, "Quillback.", "happening", held["said"], held["extract"], [held["Ada"], held["Ada"]]),
        "Quillback")


def test_an_episode_names_a_task_that_exists(store, held):
    refused(store, lambda unit: unit.add_episode(
        NOON, NOON, TODAY, "Quillback.", "happening", held["said"], 565_656, [held["Ada"]]), "Quillback", "565656")


def test_an_episode_names_a_message_that_exists(store, held):
    refused(store, lambda unit: unit.add_episode(
        NOON, NOON, TODAY, "Quillback.", "happening", 474_747,
        held["extract"], [held["Ada"]]), "Quillback", "474747")


@pytest.mark.parametrize("start, end, period, kind", [
    (at(8, 4), at(7, 4), TODAY, "happening"),
    (at(7, 12), at(8, 12), TODAY, "happening"),
    (at(7, 4), at(8, 12), TODAY, "happening"),
    (at(7, 2), at(7, 2), TODAY, "happening"),
    (at(7, 12), at(7, 12), ("week", date(2026, 12, 14)), "happening"),
    (at(7, 12), at(7, 12), ("month", date(2026, 11, 2)), "happening"),
    (at(7, 12), at(7, 12), ("year", date(2027, 1, 4)), "happening"),
    (at(7, 12), at(7, 12), ("week", date(2026, 12, 8)), "happening"),
    (at(7, 12), at(7, 12), ("month", date(2026, 12, 1)), "happening"),
    (at(7, 12), at(7, 12), ("year", date(2026, 2, 2)), "happening"),
    (at(7, 12), at(7, 12), ("fortnight", date(2026, 12, 7)), "happening"),
    (at(7, 12), at(7, 12), ("week", date(2026, 12, 7)), "happening"),
    (at(7, 12), at(7, 12), MONTH, "happening"),
    (at(7, 12), at(7, 12), ("year", date(2026, 1, 5)), "happening"),
    (at(5, 4), at(7, 4), ("day", date(2026, 12, 5)), "happening"),
    (at(5, 4), at(7, 4), MONTH, "happening"),
    (at(10, 4), at(21, 4), ("week", date(2026, 12, 7)), "happening"),
    (at(10, 4), at(21, 4), ("year", date(2026, 1, 5)), "happening"),
    (at(29, 4), datetime(2027, 1, 3, 4, tzinfo=SGT), ("month", date(
        2026, 12, 7)), "happening"),
    (at(7, 12), at(7, 12), TODAY, "rumour"),
], ids=["ends-before-it-starts", "not-on-the-starts-of-days",
        "ends-inside-a-day", "day-not-holding-its-start",
        "week-not-holding-its-start", "month-not-holding-its-start",
        "year-not-holding-its-start", "week-by-no-monday",
        "month-by-no-first-monday", "year-by-no-monday-of-january",
        "period-kind", "moment-in-its-week", "moment-in-its-month",
        "moment-in-its-year", "weekend-on-its-saturday",
        "weekend-in-its-month", "days-of-a-month-in-their-first-week",
        "days-of-a-month-in-their-year", "week-across-a-year-in-its-month",
        "kind"])
def test_an_episode_against_the_rules_of_the_record_is_refused(
        store, held, start, end, period, kind):
    refused(store, lambda unit: unit.add_episode(
        start, end, period, "Quillback.", kind, held["said"],
        held["extract"], [held["Ada"]]), "Quillback")


def test_an_episode_starts_no_later_than_the_instant_of_its_message(
        store, held):
    # A moment at its message, in another offset; a day that holds the
    # message and ends after it; and a month kept whole though it ends
    # after its message.
    at_message = SAID.astimezone(UTC)
    with store.write() as unit:
        moment = add(unit, held, when=at_message)
        today = add(unit, held, when=days(31, 31)[0], until=days(31, 31)[1])
        month = add(unit, held, when=days(1, 31)[0], until=days(1, 31)[1],
                    period=MONTH)
    with store.read() as unit:
        assert unit.episode(moment).start == SAID
        assert [unit.episode(id).end > SAID for id in (today, month)] == \
            [True, True]
    # A millisecond after the message, and the day after the message's.
    refused(store, lambda unit: add(
        unit, held, when=SAID + timedelta(milliseconds=1)))
    after = datetime(2027, 1, 1, 4, tzinfo=SGT)
    refused(store, lambda unit: add(unit, held, when=after,
                                    until=after + DAY))


def test_the_episodes_concerning_entities_are_live_below_an_id_by_id(
        store, held):
    with store.write() as unit:
        both = add(unit, held, entities=("Theo", "Ada"))
        replaced = add(unit, held, entities=("Ada",))
        moss = add(unit, held, entities=("Moss",))
        theo = add(unit, held, entities=("Theo", "Moss"))
        correction = add(unit, held, kind="correction", entities=("Ada",))
        unit.replace_episode(correction, replaced)
        after = add(unit, held, entities=("Ada",))
    with store.read() as unit:
        found = unit.episodes_concerning(after, [held["Ada"], held["Theo"]])
        assert [(episode.id, shared) for episode, shared in found] == \
            [(both, 2), (theo, 1), (correction, 1)]
        assert found[0][0].entities == (held["Ada"], held["Theo"])
        assert [e.id for e, _ in unit.episodes_concerning(
            correction, [held["Moss"]])] == [moss, theo]
        assert [e.id for e, _ in unit.episodes_concerning(
            after + 1, [held["Ada"]])] == [both, correction, after]
        assert unit.episodes_concerning(both, [held["Ada"]]) == ()
        assert unit.episodes_concerning(after, []) == ()
        assert unit.episodes_concerning(after, [999_999]) == ()


# The episodes whose range overlaps a range.

def test_the_episodes_overlapping_a_range_are_live_below_an_id_by_id(
        store, held):
    with store.write() as unit:
        eighth = add(unit, held, when=at(8))
        sixth = add(unit, held, when=at(6))
        seventh = add(unit, held, when=at(7, 23, 59))
        ninth = add(unit, held, when=at(9))
        early = add(unit, held, when=at(8, 3))  # before the day starts
        replaced = add(unit, held, when=at(7))
        correction = add(unit, held, when=at(7), kind="correction")
        unit.replace_episode(correction, replaced)
        last = add(unit, held, when=at(8))
    with store.read() as unit:
        def ids(before, first, final):
            return [found.id for found in unit.episodes_overlapping(
                before, *days(first, final))]

        assert ids(last, 7, 8) == [eighth, seventh, early, correction]
        assert ids(last + 1, 8, 8) == [eighth, last]
        assert ids(ninth, 1, 31) == [eighth, sixth, seventh]
        assert ids(eighth, 1, 31) == []
        assert unit.episodes_overlapping(999_999, at(9, 4), at(8, 4)) == ()
        assert unit.episode(early).period == TODAY


def test_an_episode_over_several_days_overlaps_each_of_them(store, held):
    with store.write() as unit:
        friday = add(unit, held, when=at(4, 18))
        saturday = add(unit, held, when=days(5, 5)[0], until=days(5, 5)[1])
        weekend = add(unit, held, when=days(5, 6)[0], until=days(5, 6)[1],
                      period=WEEK)
        sunday_noon = add(unit, held, when=at(6))
        month = add(unit, held, when=days(1, 31)[0], until=days(1, 31)[1],
                    period=MONTH)
        monday = add(unit, held, when=at(7, 9))
    with store.read() as unit:
        def ids(first, final, before=monday + 1):
            return [found.id for found in unit.episodes_overlapping(
                before, *days(first, final))]

        # Sunday 6 December: the weekend holds it, and so does the month.
        assert ids(6, 6) == [weekend, sunday_noon, month]
        assert ids(5, 5) == [saturday, weekend, month]
        assert ids(5, 6) == [saturday, weekend, sunday_noon, month]
        assert ids(4, 4) == [friday, month]
        assert ids(7, 9) == [month, monday]
        assert ids(5, 6, before=weekend) == [saturday]
        assert ids(5, 6, before=friday) == []
        assert unit.episodes_overlapping(
            sunday_noon, *days(6, 6))[0] == unit.episode(weekend)


def test_a_range_holds_its_start_and_not_its_end(store, held):
    start, end = days(5, 6)
    with store.write() as unit:
        add(unit, held, when=start - timedelta(milliseconds=1))
        at_start = add(unit, held, when=start)
        last = add(unit, held, when=end - timedelta(milliseconds=1))
        add(unit, held, when=end)
        # Friday ends as the weekend starts, and Monday starts as it ends:
        # neither shares an instant with it.
        add(unit, held, when=days(4, 4)[0], until=days(4, 4)[1])
        monday = add(unit, held, when=days(7, 7)[0], until=days(7, 7)[1])
    with store.read() as unit:
        assert [found.id for found in unit.episodes_overlapping(
            monday + 1, start, end)] == [at_start, last]


def test_a_moment_overlaps_what_holds_its_instant(store, held):
    # The instant Monday 7 December starts: Sunday ends then and does not
    # hold it, and Monday starts then and does.
    dawn = at(7, 4)
    with store.write() as unit:
        same = add(unit, held, when=dawn)
        london = add(unit, held, when=dawn.astimezone(UTC))
        add(unit, held, when=dawn + timedelta(milliseconds=1))
        sunday = add(unit, held, when=days(6, 6)[0], until=days(6, 6)[1])
        monday = add(unit, held, when=days(7, 7)[0], until=days(7, 7)[1])
        weekend = add(unit, held, when=days(5, 6)[0], until=days(5, 6)[1],
                      period=WEEK)
        month = add(unit, held, when=days(1, 31)[0], until=days(1, 31)[1],
                    period=MONTH)
    with store.read() as unit:
        assert [found.id for found in unit.episodes_overlapping(
            month + 1, dawn, dawn)] == [same, london, monday, month]
        # A moment inside a day is held by that day, and by no moment
        # beside it.
        assert [found.id for found in unit.episodes_overlapping(
            month + 1, at(6), at(6))] == [sunday, weekend, month]


def test_an_episode_of_an_event_overlaps_and_a_replaced_one_does_not(
        store, held):
    with store.write() as unit:
        joined = add(unit, held, when=at(7))
        unit.join_event([joined], an_event(unit, held))
        replaced = add(unit, held, when=at(7, 13))
        correction = add(unit, held, when=at(7, 14), kind="correction")
        unit.replace_episode(correction, replaced)
    with store.read() as unit:
        assert [found.id for found in unit.episodes_overlapping(
            correction + 1, *days(7, 7))] == [joined, correction]
