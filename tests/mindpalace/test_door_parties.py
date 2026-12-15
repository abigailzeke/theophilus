"""The two parties through the door: their entities made, adopted and
renamed, every earlier name kept, an exchange of names, a name held by
another entity, and the names refused."""

import json

import pytest
from door_support import kinds, queued  # noqa: F401

from mindpalace import WriteRefusedError


def entities(palace):
    """Each entity: its id, name, other names, and the task that made it."""
    return [(id, name, json.loads(others), task) for id, name, others, task
            in palace._query("SELECT id, name, aliases, task FROM entities "
                             "ORDER BY id")]


def parties(palace):
    return palace._query("SELECT agent_entity, user_entity FROM settings")[0]


def relationships(palace):
    return palace._query(
        "SELECT entity_a, entity_b, task FROM relationships ORDER BY id")


def everything(palace):
    return entities(palace), parties(palace), relationships(palace)


@pytest.fixture
def found(palace, queued):
    """A function that has a task find an entity, as consolidation will,
    and gives its id."""
    def find(name):
        task = queued("test-naming", {"about": "someone"})
        palace.next_task()
        assert palace.complete_task(task, json.dumps({"name": name}))
        return entities(palace)[-1][0]
    return find


def test_the_first_naming_makes_both_entities_and_their_relationship(
        palace):
    palace.set_parties("Orrin", "Ana Lima")
    assert entities(palace) == [(1, "Orrin", [], None),
                                (2, "Ana Lima", [], None)]
    assert parties(palace) == (1, 2)
    assert relationships(palace) == [(1, 2, None)]


def test_a_name_is_kept_as_written_and_its_entity_found_by_its_key(
        palace, found):
    ana = found("ANA  LIMA")
    palace.set_parties("Orrin", "ana lima")
    assert parties(palace) == (2, ana)
    # The key matched: the entity takes the name as written, and keeps no
    # other name for one that differs only in case and white space.
    assert entities(palace)[0] == (ana, "ana lima", [], 1)
    assert relationships(palace) == [(ana, 2, None)]


def test_a_changed_name_keeps_every_earlier_name_as_another_name(palace):
    palace.set_parties("Agent", "User")
    palace.set_parties("Orrin", "Ana Lima")
    palace.set_parties("Orrin", "Ana Lima-Reyes")
    assert entities(palace) == [
        (1, "Orrin", ["Agent"], None),
        (2, "Ana Lima-Reyes", ["User", "Ana Lima"], None)]
    assert relationships(palace) == [(1, 2, None)]


def test_a_name_that_differs_only_in_case_keeps_no_other_name(palace):
    palace.set_parties("Orrin", "ana lima")
    palace.set_parties("Orrin", "Ana Lima")
    assert entities(palace)[1] == (2, "Ana Lima", [], None)


def test_another_name_the_new_name_holds_is_dropped(palace):
    palace.set_parties("Orrin", "Ana")
    palace.set_parties("Orrin", "Ana Lima")
    palace.set_parties("Orrin", "ANA")
    assert entities(palace)[1] == (2, "ANA", ["Ana Lima"], None)


def test_the_parties_may_exchange_their_names(palace):
    palace.set_parties("Orrin", "Ana Lima")
    palace.set_parties("Ana Lima", "Orrin")
    # No name is one party's name and the other's other name.
    assert entities(palace) == [(1, "Ana Lima", [], None),
                                (2, "Orrin", [], None)]
    assert parties(palace) == (1, 2)


def test_one_party_may_take_the_others_name_while_the_other_takes_a_third(
        palace):
    palace.set_parties("Orrin", "Ana Lima")
    palace.set_parties("Ana Lima", "Bea Cole")
    assert entities(palace) == [(1, "Ana Lima", ["Orrin"], None),
                                (2, "Bea Cole", [], None)]


def test_a_partys_name_is_dropped_from_the_others_other_names(palace):
    palace.set_parties("Orrin", "Ana Lima")
    palace.set_parties("Theo", "Ana Lima")
    palace.set_parties("Theo", "Orrin")
    assert entities(palace) == [(1, "Theo", [], None),
                                (2, "Orrin", ["Ana Lima"], None)]


def test_a_name_another_entity_holds_is_refused_and_nothing_written(
        palace, found):
    palace.set_parties("Orrin", "Ana Lima")
    found("York")
    before = everything(palace)
    for agent, user in (("york", "Ana Lima"), ("Orrin", "YORK"),
                        ("Ana Lima", "York")):
        with pytest.raises(WriteRefusedError, match="held by another "
                           "entity, 3$"):
            palace.set_parties(agent, user)
        assert everything(palace) == before


def test_the_same_names_given_again_change_nothing(palace):
    palace.set_parties("Agent", "User")
    palace.set_parties("Orrin", "Ana Lima")
    before = everything(palace)
    palace.set_parties("Orrin", "Ana Lima")
    assert everything(palace) == before


@pytest.mark.parametrize("agent, user, error, reason", [
    (None, "Ana", TypeError, "a string"),
    ("Orrin", b"Ana", TypeError, "a string"),
    ("Orrin", "Ana\nLima", ValueError, "one line"),
    ("Orrin ", "Ana", ValueError, "one line"),
    ("Orrin", "Ana\x85", ValueError, "one line"),
    ("", "Ana", ValueError, "something to show"),
    ("Orrin", " \t", ValueError, "something to show"),
    ("Orrin", "​⠀", ValueError, "something to show"),
    ("Ana Lima", "ana  LIMA", ValueError, "two entities"),
    ("Ｏｒｒｉｎ", "orrin", ValueError, "two entities"),
], ids=["no agent", "user as bytes", "a line break", "a line separator",
        "a next line", "empty", "white space", "nothing shows",
        "one key", "full width"])
def test_names_of_another_form_are_refused_and_nothing_written(
        palace, agent, user, error, reason):
    palace.set_parties("Orrin", "Ana")
    before = everything(palace)
    with pytest.raises(error, match=reason):
        palace.set_parties(agent, user)
    assert everything(palace) == before
