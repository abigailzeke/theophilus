"""Patterns, for every adapter: a pattern written is read back as it was,
its episodes ascending; it rests on live episodes that start on at least
two different days of its week, by the day each one's range starts in,
which is logic's day over a spread of episodes at two hours a day may
start; the patterns of weeks come by week, then by id, live alone or with
the replaced ones too; a week's live patterns are marked replaced by a
later task, once, and kept with every field as it was written; and each
write the rules forbid, or that names a row which does not exist, is
refused, with a reason that holds no value it was given."""

import dataclasses
from datetime import date, datetime, time, timedelta, timezone
from itertools import combinations

import pytest

from mindpalace.errors import WriteRefusedError
from mindpalace.logic.periods import monday_of, of_range
from mindpalace.logic.times import day_of
from mindpalace.store.port import Pattern

SGT = timezone(timedelta(hours=8))
UTC = timezone.utc
DAY = timedelta(days=1)

# The week of Monday 7 December 2026, the one before it and the one after.
WEEK = date(2026, 12, 7)
EARLIER = date(2026, 11, 30)
LATER = date(2026, 12, 14)

# When the message the episodes here were said in was said: after every
# range they start, since no range starts after its message.
SAID = datetime(2026, 12, 31, 12, 0, tzinfo=SGT)


def at(day, hour=12, minute=0, zone=SGT):
    """A time in December 2026."""
    return datetime(2026, 12, day, hour, minute, tzinfo=zone)


@pytest.fixture
def held(store):
    """Two entities, a message, the task that found the episodes, three
    tasks of patterns in the order they were queued, and the episodes of
    the week of 7 December, of the weeks either side of it and across its
    end; gives their ids by name."""
    with store.write() as unit:
        ids = {"ada": unit.add_entity("Ada", "ada", (), "", None),
               "theo": unit.add_entity("Theo", "theo", (), "", None),
               "message": unit.add_message("s", SAID, "user", "Ada swam.",
                                           None, None),
               "extract": unit.add_task("extract", {}, at(7))}
        for name in ("first", "second", "third"):
            ids[name] = unit.add_task("pattern", {}, at(14))

        def episode(name, start, end=None, kind="happening"):
            end = end or start
            ids[name] = unit.add_episode(
                start, end, of_range(start, end, 4).key, "Ada swam.", kind,
                ids["message"], ids["extract"], [ids["ada"]])

        episode("sunday_before", at(6))
        episode("monday", at(7))
        episode("monday_evening", at(7, 20))
        episode("tuesday", at(8))
        # Three in the morning on Monday 14 December belongs to Sunday 13.
        episode("sunday_small_hours", at(14, 3))
        episode("weekend", at(12, 4), at(14, 4))
        episode("monday_after", at(14))
        episode("tuesday_after", at(15))
        episode("across", at(6, 4), at(8, 4))
        episode("replaced", at(9))
        episode("correction", at(10), kind="correction")
        unit.replace_episode(ids["correction"], ids["replaced"])
    return ids


def patterns(store, weeks=None, entities=None, replaced=False):
    with store.read() as unit:
        return unit.patterns(weeks, entities, replaced=replaced)


def refused(store, write, *values):
    """Refuses the write, leaving every pattern as it was, with a reason
    that holds none of the values given."""
    before = patterns(store, replaced=True)
    with pytest.raises(WriteRefusedError) as error:
        with store.write() as unit:
            write(unit)
    assert str(error.value)
    for value in values:
        assert str(value) not in str(error.value)
    assert patterns(store, replaced=True) == before


def add(unit, held, *names, entity="ada", week=WEEK, task="first",
        text="Ada swam on two days.", written=None):
    return unit.add_pattern(held[entity], week, text,
                            [held[name] for name in names],
                            written or at(14), held[task])


def test_a_pattern_is_read_back_as_it_was_written(store, held):
    written = datetime(2026, 12, 14, 9, 30, 15, 250000,
                       tzinfo=timezone(timedelta(hours=-5)))
    with store.write() as unit:
        id = unit.add_pattern(held["ada"], WEEK, "Ada swam on two days.",
                              [held["tuesday"], held["monday"]], written,
                              held["first"])
    assert patterns(store) == (Pattern(
        id=id, entity=held["ada"], week=WEEK, text="Ada swam on two days.",
        episodes=(held["monday"], held["tuesday"]), written=written,
        task=held["first"], replaced_by=None),)
    assert patterns(store)[0].written.utcoffset() == timedelta(hours=-5)


@pytest.mark.parametrize("names", [
    ("monday", "tuesday"),
    ("monday", "monday_evening", "tuesday"),
    ("weekend", "monday"),
    ("sunday_small_hours", "monday"),
    ("weekend", "sunday_small_hours"),
], ids=["two-days", "three-tellings-on-two-days", "a-week-of-its-own",
        "by-the-hour-a-day-starts", "a-weekend-from-its-saturday"])
def test_a_pattern_rests_on_episodes_on_two_days_of_its_week(
        store, held, names):
    with store.write() as unit:
        id = add(unit, held, *names)
    assert [pattern.id for pattern in patterns(store, [WEEK])] == [id]


@pytest.mark.parametrize("names", [
    (),
    ("monday",),
    ("monday", "monday_evening"),
    ("sunday_before", "monday"),
    ("tuesday", "monday_after"),
    ("across", "tuesday"),
    ("monday", "tuesday", "tuesday_after"),
], ids=["none", "one", "one-day", "a-day-before-the-week",
        "a-day-after-the-week", "a-range-that-starts-before-the-week",
        "one-of-three-after-the-week"])
def test_a_pattern_not_on_two_days_of_its_week_is_refused(store, held, names):
    refused(store, lambda unit: add(unit, held, *names,
                                    text="Quillback swam."), "Quillback")


def test_a_pattern_rests_on_live_episodes_that_exist_each_once(store, held):
    refused(store, lambda unit: add(unit, held, "monday", "monday",
                                    "tuesday"))
    refused(store, lambda unit: add(unit, held, "monday", "replaced"))
    refused(store, lambda unit: unit.add_pattern(
        held["ada"], WEEK, "Ada swam.", [held["monday"], 515_151],
        at(14), held["first"]), "515151")
    # The correction that replaced it is live.
    with store.write() as unit:
        add(unit, held, "monday", "correction")


@pytest.mark.parametrize("entity, week, text, task", [
    (727_272, WEEK, "Ada swam.", None),
    (None, WEEK, "Ada swam.", 838_383),
    (None, date(2026, 12, 8), "Ada swam.", None),
    (None, WEEK, " \t\n", None),
], ids=["entity", "task", "week-by-no-monday", "blank"])
def test_a_pattern_against_the_rules_is_refused(store, held, entity, week,
                                                text, task):
    refused(store, lambda unit: unit.add_pattern(
        entity or held["ada"], week, text,
        [held["monday"], held["tuesday"]], at(14), task or held["first"]),
        727272, 838383)


def test_the_patterns_of_weeks_come_by_week_then_id(store, held):
    with store.write() as unit:
        later = add(unit, held, "monday_after", "tuesday_after", week=LATER,
                    entity="theo")
        ada = add(unit, held, "monday", "tuesday")
        theo = add(unit, held, "weekend", "monday", entity="theo")
        earlier = add(unit, held, "monday", "sunday_small_hours")
    with store.read() as unit:
        def ids(*args, **kwargs):
            return [pattern.id for pattern in unit.patterns(*args, **kwargs)]

        assert ids([LATER, WEEK]) == [ada, theo, earlier, later]
        assert ids([WEEK]) == [ada, theo, earlier]
        assert ids() == [ada, theo, earlier, later]
        assert ids([WEEK], [held["theo"]]) == [theo]
        assert ids(None, [held["theo"]]) == [theo, later]
        assert ids(None, [held["ada"], held["theo"]]) == ids()
        assert ids([EARLIER]) == []
        assert ids([]) == []
        assert ids([WEEK], []) == []
        assert ids([WEEK], [999_999]) == []


def test_a_weeks_live_patterns_are_replaced_by_a_later_task_and_kept(
        store, held):
    with store.write() as unit:
        first = add(unit, held, "monday", "tuesday")
        other = add(unit, held, "weekend", "monday", entity="theo")
        elsewhere = add(unit, held, "monday_after", "tuesday_after",
                        week=LATER)
    written = patterns(store, replaced=True)
    with store.write() as unit:
        assert unit.replace_patterns(WEEK, held["second"]) == 2
        found_again = add(unit, held, "monday", "tuesday", task="second")
    with store.read() as unit:
        assert [p.id for p in unit.patterns([WEEK])] == [found_again]
        assert [(p.id, p.replaced_by) for p in unit.patterns(
            [WEEK], replaced=True)] == [
            (first, held["second"]), (other, held["second"]),
            (found_again, None)]
        assert [p.id for p in unit.patterns([LATER])] == [elsewhere]
        # Nothing of a replaced pattern changed but its mark.
        kept = {p.id: p for p in unit.patterns(replaced=True)}
        for before in written:
            assert dataclasses.replace(
                kept[before.id], replaced_by=before.replaced_by) == before
    with store.write() as unit:
        # A later run marks the live ones alone, and the earlier marks stay.
        assert unit.replace_patterns(WEEK, held["third"]) == 1
        assert unit.replace_patterns(WEEK, held["third"]) == 0
        assert unit.replace_patterns(EARLIER, held["third"]) == 0
    assert [(p.id, p.replaced_by) for p in patterns(
        store, [WEEK], replaced=True)] == [
        (first, held["second"]), (other, held["second"]),
        (found_again, held["third"])]
    assert patterns(store, [WEEK]) == ()


def test_a_pattern_is_replaced_only_by_a_task_after_the_one_that_wrote_it(
        store, held):
    with store.write() as unit:
        add(unit, held, "monday", "tuesday", task="second")
    refused(store, lambda unit: unit.replace_patterns(WEEK, held["first"]))
    refused(store, lambda unit: unit.replace_patterns(WEEK, held["second"]))


@pytest.mark.parametrize("day", [date(2026, 12, 8), date(2026, 12, 13)],
                         ids=["tuesday", "sunday"])
def test_replacing_names_a_week_by_its_monday(store, held, day):
    # A week named by another of its days is refused, and its live
    # patterns stay live, though nothing would be marked.
    with store.write() as unit:
        add(unit, held, "monday", "tuesday")
    refused(store, lambda unit: unit.replace_patterns(day, held["second"]),
            day, day.isoformat())
    assert [p.replaced_by for p in patterns(store, [WEEK])] == [None]


def test_replacing_names_a_task_that_exists(store, held):
    refused(store, lambda unit: unit.replace_patterns(WEEK, 646_464),
            "646464")
    with store.write() as unit:
        add(unit, held, "monday", "tuesday")
    refused(store, lambda unit: unit.replace_patterns(WEEK, 646_464),
            "646464")


# The days a pattern rests on, against logic's: the day each episode's
# range starts in, by the hour a day starts, and the week of that day.

def starts(hour):
    """The starts of episodes about the week of 7 December, each a moment
    or the first instant of whole days, a day starting at hour: either
    side of the hour on the week's first and last days and on the days
    either side of them, and noon of days inside it."""
    found = []
    for day in (6, 7, 13, 14):
        found += [at(day, hour) - timedelta(milliseconds=1), at(day, hour)]
    # Four in the morning of Monday 14 December in Singapore is eight in
    # the evening of Sunday 13 in London, whose clock decides its day.
    return found + [at(9), at(11, 23, 59), at(13, 20, 0, UTC)]


@pytest.mark.parametrize("hour", [4, 0])
def test_the_days_a_pattern_rests_on_are_logics(store, hour):
    with store.write() as unit:
        unit.change_settings({"day_start_hour": hour})
        task = unit.add_task("extract", {}, at(1))
        message = unit.add_message("s", SAID, "user", "Ada swam.", None, None)
        entity = unit.add_entity("Ada", "ada", (), "", None)
        pattern_task = unit.add_task("pattern", {}, at(14))
        episodes = []
        for start in starts(hour):
            end = start
            episodes.append((unit.add_episode(
                start, end, of_range(start, end, hour).key, "Ada swam.",
                "happening", message, task, [entity]), start))
        # A whole day and a weekend, each from the hour a day starts.
        for first, last in ((9, 9), (12, 13), (6, 7)):
            start = datetime.combine(date(2026, 12, first), time(hour), SGT)
            end = start + (last - first + 1) * DAY
            episodes.append((unit.add_episode(
                start, end, of_range(start, end, hour).key, "Ada swam.",
                "happening", message, task, [entity]), start))

    def logics(chosen):
        days = {day_of(start, hour) for _, start in chosen}
        return len(days) >= 2 and all(monday_of(day) == WEEK
                                      for day in days)

    disagreements = []
    verdicts = set()
    with store.write() as unit:
        for size in (1, 2, 3):
            for chosen in combinations(episodes, size):
                try:
                    with unit.savepoint():
                        unit.add_pattern(entity, WEEK, "Ada swam.",
                                         [id for id, _ in chosen], at(14),
                                         pattern_task)
                except WriteRefusedError:
                    taken = False
                else:
                    taken = True
                verdicts.add(taken)
                if taken != logics(chosen):
                    disagreements.append(([start for _, start in chosen],
                                          taken))
    assert verdicts == {True, False}
    assert disagreements == []
