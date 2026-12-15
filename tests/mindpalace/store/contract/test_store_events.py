"""Events and the profiles they changed, for every adapter: an event
written is read back as it was, and one that replaces another marks it
replaced; the events of tasks come by id; the owners an event changed
come in the order they were recorded; the events that changed an owner,
live and replaced, by start, then by end, then by id; the live episodes of
events in that order too; and each write the rules of the record forbid,
or that names a row which does not exist, is refused."""

from datetime import date, datetime, timedelta, timezone

import pytest

from mindpalace.errors import WriteRefusedError
from mindpalace.store.port import Event, Owner

SGT = timezone(timedelta(hours=8))
NOON = datetime(2026, 12, 7, 12, 0, tzinfo=SGT)
# The evening the episodes here were told, after each of them starts.
EVENING = datetime(2026, 12, 7, 21, 0, tzinfo=SGT)
# Seven in the morning in London, which is three in the afternoon in
# Singapore: later than noon there, though its clock reads earlier.
LONDON = datetime(2026, 12, 7, 7, 0, tzinfo=timezone.utc)
# Eleven in the morning in New York, which is midnight in Singapore.
NEW_YORK = datetime(2026, 12, 7, 11, 0, tzinfo=timezone(timedelta(hours=-5)))
DAY = ("day", date(2026, 12, 7))
MORNING = datetime(2026, 12, 7, 4, 0, tzinfo=SGT)


@pytest.fixture
def held(store):
    """Two entities, their relationship, a message and two tasks; gives
    them by name."""
    with store.write() as unit:
        ada = unit.add_entity("Ada", "ada", (), "", None)
        theo = unit.add_entity("Theo", "theo", (), "", None)
        return {"ada": ada, "theo": theo,
                "message": unit.add_message("s", EVENING, "user",
                                            "Ada charted.", None, None),
                "pair": unit.add_relationship(ada, theo, None),
                "decide": unit.add_task("decide", {}, NOON),
                "later": unit.add_task("decide", {}, NOON)}


def add(unit, held, when=NOON, text="Ada charted the reef.", task="decide",
        replaces=None, until=None, period=None):
    """An event at a moment, or with until, over a range, which belongs
    to the period given, or to the day its start belongs to, a day
    starting at four."""
    return unit.add_event(
        when, until or when,
        period or ("day", (when - timedelta(hours=4)).date()), text,
        held[task], replaces)


def everything(store, held):
    with store.read() as unit:
        events = unit.events_of_tasks([held["decide"], held["later"]])
        return events, tuple(unit.changes_of(event.id) for event in events)


def refused(store, held, write, *values):
    before = everything(store, held)
    with pytest.raises(WriteRefusedError) as error:
        with store.write() as unit:
            write(unit)
    assert str(error.value)
    for value in values:
        assert str(value) not in str(error.value)
    assert everything(store, held) == before


def test_an_event_is_read_back_as_it_was_written(store, held):
    with store.write() as unit:
        id = unit.add_event(NEW_YORK, NEW_YORK, DAY,
                            "Ada sailed to Corinth.", held["decide"])
    with store.read() as unit:
        found = unit.event(id)
    assert found == Event(id=id, start=NEW_YORK, end=NEW_YORK, period=DAY,
                          text="Ada sailed to Corinth.", replaces=None,
                          replaced_by=None, task=held["decide"])
    assert found.start.utcoffset() == timedelta(hours=-5)
    assert found.end.utcoffset() == timedelta(hours=-5)


@pytest.mark.parametrize("start, end, period", [
    (MORNING, MORNING + timedelta(days=1), DAY),
    (MORNING - timedelta(days=2), MORNING, ("week", date(2026, 11, 30))),
    (MORNING, MORNING + timedelta(days=10), ("month", date(2026, 12, 7))),
    (datetime(2026, 1, 1, 4, tzinfo=SGT), datetime(2027, 1, 1, 4, tzinfo=SGT),
     ("year", date(2026, 1, 5))),
], ids=["day", "weekend", "days-of-a-month", "year"])
def test_an_event_over_a_range_is_read_back_with_the_period_it_was_given(
        store, held, start, end, period):
    with store.write() as unit:
        id = unit.add_event(start, end, period, "Ada sailed to Corinth.",
                            held["decide"])
    with store.read() as unit:
        found = unit.event(id)
    assert (found.start, found.end, found.period) == (start, end, period)


def test_an_event_no_row_holds_is_none(store, held):
    with store.read() as unit:
        assert unit.event(1) is None
    with store.write() as unit:
        id = add(unit, held)
    with store.read() as unit:
        assert unit.event(id + 1) is None


def test_an_event_that_replaces_another_marks_it_replaced(store, held):
    with store.write() as unit:
        older = add(unit, held)
        newer = add(unit, held, text="Ada never charted it.", replaces=older)
    with store.read() as unit:
        assert (unit.event(older).replaces, unit.event(older).replaced_by) \
            == (None, newer)
        assert (unit.event(newer).replaces, unit.event(newer).replaced_by) \
            == (older, None)


def test_the_events_of_tasks_come_by_id_live_and_replaced(store, held):
    with store.write() as unit:
        first = add(unit, held, task="later", when=LONDON)
        second = add(unit, held)
        third = add(unit, held, task="later", replaces=first, when=NOON)
    with store.read() as unit:
        assert [e.id for e in unit.events_of_tasks([held["later"]])] == \
            [first, third]
        assert [e.id for e in unit.events_of_tasks(
            [held["later"], held["decide"], 999_999])] == \
            [first, second, third]
        assert unit.events_of_tasks([]) == ()
        assert unit.events_of_tasks([999_999]) == ()


def test_an_event_replaces_only_an_event_that_exists(store, held):
    refused(store, held, lambda unit: add(unit, held, replaces=878_787),
            "878787")


def test_an_event_is_replaced_once(store, held):
    with store.write() as unit:
        older = add(unit, held)
        add(unit, held, replaces=older)
    refused(store, held, lambda unit: add(unit, held, replaces=older,
                                          text="Quillback."), "Quillback")


@pytest.mark.parametrize("start, end, period, text", [
    (MORNING + timedelta(days=1), MORNING, DAY, "Quillback."),
    (NOON, NOON + timedelta(days=1), DAY, "Quillback."),
    (NOON, NOON, ("day", date(2026, 12, 8)), "Quillback."),
    (NOON, NOON, ("week", date(2026, 12, 14)), "Quillback."),
    (NOON, NOON, ("month", date(2026, 12, 1)), "Quillback."),
    (NOON, NOON, ("fortnight", date(2026, 12, 7)), "Quillback."),
    (NOON, NOON, ("week", date(2026, 12, 7)), "Quillback."),
    (MORNING - timedelta(days=2), MORNING, ("day", date(2026, 12, 5)),
     "Quillback."),
    (MORNING, MORNING + timedelta(days=10), ("year", date(2026, 1, 5)),
     "Quillback."),
    (NOON, NOON, DAY, " \t"),
], ids=["ends-before-it-starts", "not-on-the-starts-of-days",
        "day-not-holding-its-start", "week-not-holding-its-start",
        "month-by-no-first-monday", "period-kind", "moment-in-its-week",
        "weekend-on-its-saturday", "days-of-a-month-in-their-year",
        "blank"])
def test_an_event_against_the_rules_of_the_record_is_refused(
        store, held, start, end, period, text):
    refused(store, held, lambda unit: unit.add_event(
        start, end, period, text, held["decide"]), "Quillback")


def test_an_event_names_a_task_that_exists(store, held):
    refused(store, held, lambda unit: unit.add_event(
        NOON, NOON, DAY, "Quillback.", 696_969), "Quillback", "696969")


def test_the_owners_an_event_changed_come_in_the_order_recorded(
        store, held):
    with store.write() as unit:
        event, other = add(unit, held), add(unit, held)
        unit.add_change(event, Owner("relationship", held["pair"]))
        unit.add_change(event, Owner("entity", held["theo"]))
        unit.add_change(other, Owner("entity", held["ada"]))
        unit.add_change(event, Owner("entity", held["ada"]))
    with store.read() as unit:
        assert unit.changes_of(event) == (
            Owner("relationship", held["pair"]),
            Owner("entity", held["theo"]), Owner("entity", held["ada"]))
        assert unit.changes_of(other) == (Owner("entity", held["ada"]),)
        assert unit.changes_of(999_999) == ()


def test_an_event_changes_an_owner_once(store, held):
    with store.write() as unit:
        event = add(unit, held)
        unit.add_change(event, Owner("entity", held["ada"]))
        unit.add_change(event, Owner("relationship", held["pair"]))
    refused(store, held, lambda unit: unit.add_change(
        event, Owner("entity", held["ada"])))
    refused(store, held, lambda unit: unit.add_change(
        event, Owner("relationship", held["pair"])))


def test_a_replaced_event_takes_no_new_change(store, held):
    with store.write() as unit:
        older = add(unit, held)
        add(unit, held, replaces=older)
    refused(store, held, lambda unit: unit.add_change(
        older, Owner("entity", held["ada"])))


@pytest.mark.parametrize("kind", ["entity", "relationship"])
def test_a_change_names_an_event_and_an_owner_that_exist(store, held, kind):
    with store.write() as unit:
        event = add(unit, held)
    refused(store, held, lambda unit: unit.add_change(
        event, Owner(kind, 454_545)), "454545")
    refused(store, held, lambda unit: unit.add_change(
        363_636, Owner("entity", held["ada"])), "363636")


def test_the_events_changing_an_owner_come_by_start_then_id(store, held):
    ada = Owner("entity", held["ada"])
    pair = Owner("relationship", held["pair"])
    with store.write() as unit:
        london = add(unit, held, when=LONDON)
        noon = add(unit, held, when=NOON)
        unit.add_change(london, ada)
        unit.add_change(noon, ada)
        replacing = add(unit, held, when=NOON, replaces=noon)
        new_york = add(unit, held, when=NEW_YORK)
        unrelated = add(unit, held, when=NOON)
        unit.add_change(replacing, ada)
        unit.add_change(new_york, ada)
        unit.add_change(new_york, pair)
        unit.add_change(unrelated, Owner("entity", held["theo"]))
    with store.read() as unit:
        assert [e.id for e in unit.events_changing(ada)] == \
            [noon, replacing, london, new_york]
        assert [e.id for e in unit.events_changing(pair)] == [new_york]
        assert unit.events_changing(Owner("relationship", 999_999)) == ()
        # An entity and the relationship may share an id.
        assert held["ada"] == held["pair"]


def test_of_events_with_one_start_the_one_that_ends_first_comes_first(
        store, held):
    ada = Owner("entity", held["ada"])
    week = ("week", date(2026, 12, 7))
    with store.write() as unit:
        two_days = add(unit, held, when=MORNING,
                       until=MORNING + timedelta(days=2), period=week)
        day = add(unit, held, when=MORNING, until=MORNING + timedelta(days=1))
        moment = add(unit, held, when=MORNING)
        later = add(unit, held, when=NOON)
        for event in (two_days, day, moment, later):
            unit.add_change(event, ada)
    with store.read() as unit:
        assert [e.id for e in unit.events_changing(ada)] == \
            [moment, day, two_days, later]


def test_the_live_episodes_of_events_come_by_start_then_id(store, held):
    def episode(unit, when, kind="happening", until=None):
        return unit.add_episode(when, until or when, DAY, "Ada charted.",
                                kind, held["message"], held["decide"],
                                [held["ada"]])

    with store.write() as unit:
        first, second = add(unit, held), add(unit, held)
        london, noon, alone = (episode(unit, when)
                               for when in (LONDON, NOON, NOON))
        other, replaced = episode(unit, NOON), episode(unit, NOON)
        unit.join_event([london, replaced, noon], first)
        unit.join_event([other], second)
        unit.replace_episode(episode(unit, NOON, "correction"), replaced)
    with store.read() as unit:
        assert [e.id for e in unit.episodes_of_events([first])] == \
            [noon, london]
        assert [e.id for e in unit.episodes_of_events([second, first])] == \
            [noon, other, london]
        assert unit.episodes_of_events([]) == ()
        assert unit.episodes_of_events([999_999]) == ()
        assert alone not in [e.id for e in unit.episodes_of_events(
            [first, second])]
    with store.write() as unit:
        third = add(unit, held)
        whole = episode(unit, MORNING, until=MORNING + timedelta(days=1))
        dawn = episode(unit, MORNING)
        unit.join_event([whole, dawn], third)
    with store.read() as unit:
        # Two that start as the day starts: the moment ends first.
        assert [e.id for e in unit.episodes_of_events([third, first])] == \
            [dawn, whole, noon, london]
