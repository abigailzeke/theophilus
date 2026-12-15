"""Profiles and their history, for every adapter: a profile written is
read back on its owner with its index line, time, last event and task; the
profile it replaces is kept as history, oldest first, naming the task that
wrote it; the task that created the owner never changes; and a write that
names a row which does not exist is refused, with a reason that holds no
stored value."""

from datetime import date, datetime, timedelta, timezone

import pytest

from mindpalace.errors import WriteRefusedError
from mindpalace.store.port import History, Owner

SGT = timezone(timedelta(hours=8))
NOON = datetime(2026, 12, 7, 12, 0, tzinfo=SGT)
LATER = datetime(2026, 12, 8, 9, 30, tzinfo=SGT)
EVENING = datetime(2026, 12, 9, 21, 15, tzinfo=timezone.utc)


@pytest.fixture
def held(store):
    """Two entities, made by a task, their relationship, made by the host,
    three tasks more and two events; gives them by name."""
    with store.write() as unit:
        found = unit.add_task("extract", {}, NOON)
        ada = unit.add_entity("Ada Quillfeather", "ada quillfeather", (),
                              "A cartographer.", found)
        theo = unit.add_entity("Theo", "theo", (), "", None)
        pair = unit.add_relationship(ada, theo, None)
        tasks = [unit.add_task("update", {}, NOON) for _ in range(3)]
        events = [unit.add_event(NOON, NOON, ("day", date(2026, 12, 7)),
                                 f"Ada mapped harbour {n}.", found)
                  for n in (1, 2)]
    return {"found": found, "ada": ada, "theo": theo, "pair": pair,
            "tasks": tasks, "events": events}


def owners(store):
    with store.read() as unit:
        return unit.entities(), unit.relationships()


def histories(store, held):
    with store.read() as unit:
        return tuple(unit.profile_history(owner) for owner in (
            Owner("entity", held["ada"]), Owner("entity", held["theo"]),
            Owner("relationship", held["pair"])))


def refused(store, held, write, *values):
    before = owners(store), histories(store, held)
    with pytest.raises(WriteRefusedError) as error:
        with store.write() as unit:
            write(unit)
    assert str(error.value)
    for value in values:
        assert str(value) not in str(error.value)
    assert (owners(store), histories(store, held)) == before


def test_an_entitys_profile_is_read_back_as_it_was_written(store, held):
    ada, [first, *_], [event, _] = held["ada"], held["tasks"], held["events"]
    with store.write() as unit:
        unit.write_profile(Owner("entity", ada), "Facts\nMaps harbours.",
                           "A cartographer of harbours.", LATER, event, first)
    with store.read() as unit:
        [found] = unit.entities([ada])
    assert (found.profile, found.index_line, found.profile_time,
            found.last_event, found.profile_task) == (
        "Facts\nMaps harbours.", "A cartographer of harbours.", LATER, event,
        first)
    assert found.profile_time.utcoffset() == timedelta(hours=8)


def test_a_relationships_profile_is_written_as_an_entitys_is(store, held):
    pair, [first, *_], [event, _] = held["pair"], held["tasks"], held["events"]
    with store.write() as unit:
        unit.write_profile(Owner("relationship", pair), "Old friends.",
                           "Ada and Theo, friends.", EVENING, event, first)
    with store.read() as unit:
        found = unit.relationship(pair)
    assert (found.profile, found.index_line, found.profile_time,
            found.last_event, found.profile_task) == (
        "Old friends.", "Ada and Theo, friends.", EVENING, event, first)


def test_the_task_that_created_the_owner_never_changes(store, held):
    ada, pair = held["ada"], held["pair"]
    [first, *_], [event, _] = held["tasks"], held["events"]
    with store.write() as unit:
        unit.write_profile(Owner("entity", ada), "Maps.", "Line.", LATER,
                           event, first)
        unit.write_profile(Owner("relationship", pair), "Friends.", "Line.",
                           LATER, event, first)
    with store.read() as unit:
        assert unit.entities([ada])[0].task == held["found"]
        assert unit.relationship(pair).task is None


def test_an_owner_with_no_profile_written_has_no_history(store, held):
    assert histories(store, held) == ((), (), ())


def test_each_profile_replaced_is_kept_as_history_oldest_first(store, held):
    ada = Owner("entity", held["ada"])
    first, second, third = held["tasks"]
    one, two = held["events"]
    with store.write() as unit:
        unit.write_profile(ada, "Maps harbours.", "Line one.", NOON, one,
                           first)
        unit.write_profile(ada, "Maps rivers.", "Line two.", LATER, one,
                           second)
    with store.write() as unit:
        unit.write_profile(ada, "Maps coasts.", "Line three.", EVENING, two,
                           third)
    with store.read() as unit:
        assert unit.profile_history(ada) == (
            History(ada, NOON, "", one, None),
            History(ada, LATER, "Maps harbours.", one, first),
            History(ada, EVENING, "Maps rivers.", two, second))
        [found] = unit.entities([ada.id])
    assert (found.profile, found.profile_task) == ("Maps coasts.", third)


def test_a_profile_may_be_written_empty_and_is_kept_as_history_too(
        store, held):
    ada = Owner("entity", held["ada"])
    first, second, _ = held["tasks"]
    one, two = held["events"]
    with store.write() as unit:
        unit.write_profile(ada, "Maps harbours.", "Line.", NOON, one, first)
        unit.write_profile(ada, "", "Line.", LATER, two, second)
        unit.write_profile(ada, "Maps again.", "Line.", EVENING, two, first)
    with store.read() as unit:
        assert [h.text for h in unit.profile_history(ada)] == \
            ["", "Maps harbours.", ""]
        assert unit.profile_history(ada)[2].task == second


def test_a_profile_written_with_no_last_event_reads_it_back_as_none(
        store, held):
    ada, pair = Owner("entity", held["ada"]), Owner("relationship",
                                                    held["pair"])
    first, second, _ = held["tasks"]
    [event, _] = held["events"]
    with store.write() as unit:
        for owner in (ada, pair):
            unit.write_profile(owner, "", "Line.", NOON, None, first)
    with store.read() as unit:
        [found] = unit.entities([ada.id])
        assert (found.last_event, found.profile_time, found.profile_task) \
            == (None, NOON, first)
        assert unit.relationship(pair.id).last_event is None
        assert unit.profile_history(ada) == (History(ada, NOON, "", None,
                                                     None),)
    with store.write() as unit:
        unit.write_profile(ada, "Maps.", "Line.", LATER, event, second)
        unit.write_profile(pair, "Friends.", "Line.", LATER, None, second)
    with store.read() as unit:
        assert unit.profile_history(ada)[-1] == History(ada, LATER, "",
                                                        event, first)
        assert unit.profile_history(pair)[-1] == History(pair, LATER, "",
                                                         None, first)
        assert unit.entities([ada.id])[0].last_event == event
        assert unit.relationship(pair.id).last_event is None


def test_each_owners_history_is_its_own(store, held):
    # The relationship and an entity may share an id; their histories do
    # not mix.
    [first, *_], [event, _] = held["tasks"], held["events"]
    ada, theo = Owner("entity", held["ada"]), Owner("entity", held["theo"])
    pair = Owner("relationship", held["pair"])
    with store.write() as unit:
        unit.write_profile(ada, "Ada's.", "Line.", NOON, event, first)
        unit.write_profile(pair, "The pair's.", "Line.", NOON, event, first)
        unit.write_profile(pair, "The pair's, later.", "Line.", LATER, event,
                           first)
    with store.read() as unit:
        assert [h.text for h in unit.profile_history(ada)] == [""]
        assert unit.profile_history(theo) == ()
        assert [h.text for h in unit.profile_history(pair)] == \
            ["", "The pair's."]
        assert unit.profile_history(Owner("entity", 999_999)) == ()
        assert unit.entities([held["theo"]])[0].profile == ""


@pytest.mark.parametrize("kind", ["entity", "relationship"])
def test_a_profile_is_written_only_to_an_owner_that_exists(store, held, kind):
    [first, *_], [event, _] = held["tasks"], held["events"]
    refused(store, held, lambda unit: unit.write_profile(
        Owner(kind, 424_242), "Quillback.", "Quillback line.", NOON, event,
        first), "Quillback", "424242")


def test_a_profile_names_a_last_event_that_exists(store, held):
    [first, *_] = held["tasks"]
    refused(store, held, lambda unit: unit.write_profile(
        Owner("entity", held["ada"]), "Quillback.", "Line.", NOON, 777_777,
        first), "Quillback", "777777")


def test_a_profile_names_a_task_that_exists(store, held):
    [event, _] = held["events"]
    refused(store, held, lambda unit: unit.write_profile(
        Owner("entity", held["ada"]), "Quillback.", "Line.", NOON, event,
        555_555), "Quillback", "555555")
