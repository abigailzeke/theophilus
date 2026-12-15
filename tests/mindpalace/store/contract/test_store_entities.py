"""Entities and relationships, for every adapter: what is written is what
the reads give back, by id; a renaming writes the name, key and other names
alone, all at once; and each write a rule of the record forbids is
refused."""

from datetime import datetime, timedelta, timezone

import pytest

from mindpalace.errors import WriteRefusedError
from mindpalace.store.port import Entity, Naming, Relationship

NOON = datetime(2026, 12, 7, 12, 0, tzinfo=timezone(timedelta(hours=8)))


def entity(id, name, key, other_names=(), index_line="", task=None):
    return Entity(id=id, name=name, key=key, other_names=other_names,
                  index_line=index_line, profile="", profile_time=None,
                  last_event=None, task=task, profile_task=None)


def relationship(id, first, second, task=None):
    return Relationship(id=id, first=first, second=second, index_line="",
                        profile="", profile_time=None, last_event=None,
                        task=task, profile_task=None)


def added(store, *entities):
    with store.write() as unit:
        return [unit.add_entity(**{"other_names": (), "index_line": "",
                                   "task": None} | values)
                for values in entities]


def everything(store):
    with store.read() as unit:
        return unit.entities(), unit.relationships()


def refused(store, write, *values):
    before = everything(store)
    with pytest.raises(WriteRefusedError) as error:
        with store.write() as unit:
            write(unit)
    assert str(error.value)
    for value in values:
        assert str(value) not in str(error.value)
    assert everything(store) == before


def test_an_entity_is_read_back_as_it_was_written(store):
    with store.write() as unit:
        task = unit.add_task("extract", {}, NOON)
        id = unit.add_entity("Élodie Roux", "élodie roux",
                             ["Lodie", "E. Roux"],
                             "Ada's cousin, a glassblower in Lyon.", task)
    expected = entity(id, "Élodie Roux", "élodie roux",
                      ("Lodie", "E. Roux"),
                      "Ada's cousin, a glassblower in Lyon.", task)
    with store.read() as unit:
        assert unit.entities() == (expected,)
        assert unit.entities([id]) == (expected,)
        assert unit.entity_by_key("élodie roux") == expected


def test_an_entity_the_host_named_names_no_task(store):
    [id] = added(store, {"name": "Theo", "key": "theo"})
    with store.read() as unit:
        [found] = unit.entities()
    assert found.task is None and found.profile_task is None


def test_entities_come_by_id_and_an_unknown_id_is_passed_over(store):
    ids = added(store, {"name": "Zed", "key": "zed"},
                {"name": "Ada", "key": "ada"},
                {"name": "Moss", "key": "moss"})
    with store.read() as unit:
        assert [e.id for e in unit.entities()] == ids
        assert [e.id for e in unit.entities([ids[2], 999_999, ids[0]])] == \
            [ids[0], ids[2]]
        assert unit.entities([]) == ()
        assert unit.entities([999_999]) == ()


def test_a_key_no_entity_holds_is_none(store):
    added(store, {"name": "Ada", "key": "ada"})
    with store.read() as unit:
        assert unit.entity_by_key("ada lovelace") is None


def test_a_renaming_writes_the_name_key_and_other_names_alone(store):
    with store.write() as unit:
        task = unit.add_task("extract", {}, NOON)
        id = unit.add_entity("Ada", "ada", ["A."], "The user.", task)
        unit.rename_entities([Naming(id, "Ada Lovelace", "ada lovelace",
                                     ("Ada", "A."))])
    with store.read() as unit:
        assert unit.entities() == (entity(
            id, "Ada Lovelace", "ada lovelace", ("Ada", "A."), "The user.",
            task),)
        assert unit.entity_by_key("ada") is None


def test_two_entities_exchange_their_names(store):
    first, second = added(store, {"name": "Theo", "key": "theo"},
                          {"name": "Ada", "key": "ada"})
    with store.write() as unit:
        unit.rename_entities([Naming(first, "Ada", "ada", ("Theo",)),
                              Naming(second, "Theo", "theo", ("Ada",))])
    with store.read() as unit:
        assert unit.entity_by_key("ada").id == first
        assert unit.entity_by_key("theo").id == second
        assert unit.entities([first])[0].other_names == ("Theo",)


def test_three_entities_take_each_others_names_in_turn(store):
    ids = added(store, {"name": "One", "key": "one"},
                {"name": "Two", "key": "two"},
                {"name": "Three", "key": "three"})
    names = ["Two", "Three", "One"]
    with store.write() as unit:
        unit.rename_entities([Naming(id, name, name.lower(), ())
                              for id, name in zip(ids, names)])
    with store.read() as unit:
        assert [e.name for e in unit.entities()] == names


def test_a_renaming_of_nothing_writes_nothing(store):
    added(store, {"name": "Ada", "key": "ada"})
    before = everything(store)
    with store.write() as unit:
        unit.rename_entities([])
    assert everything(store) == before


def test_a_renaming_that_names_no_entity_is_refused_and_writes_nothing(store):
    [id] = added(store, {"name": "Ada", "key": "ada"})
    refused(store, lambda unit: unit.rename_entities([
        Naming(id, "Ada Byron", "ada byron", ()),
        Naming(424_242, "Quillback", "quillback", ())]), "Quillback")


def test_a_renaming_that_names_an_entity_twice_is_refused(store):
    [id] = added(store, {"name": "Ada", "key": "ada"})
    refused(store, lambda unit: unit.rename_entities([
        Naming(id, "Ada Byron", "ada byron", ()),
        Naming(id, "Ada King", "ada king", ())]), "Byron", "King")


def test_a_renaming_to_a_key_another_entity_keeps_is_refused(store):
    first, _ = added(store, {"name": "Ada", "key": "ada"},
                     {"name": "Theo", "key": "theo"})
    refused(store, lambda unit: unit.rename_entities([
        Naming(first, "Theo", "theo", ())]), "theo")


def test_a_key_another_entity_holds_is_refused(store):
    added(store, {"name": "Marisol Okafor", "key": "marisol okafor"})
    refused(store, lambda unit: unit.add_entity(
        "MARISOL OKAFOR", "marisol okafor", (), "", None), "marisol",
        "MARISOL")


def test_an_entity_names_a_task_that_exists(store):
    refused(store, lambda unit: unit.add_entity(
        "Ada", "ada", (), "", 31_337), "31337")


def test_a_relationship_is_read_back_as_it_was_written(store):
    with store.write() as unit:
        task = unit.add_task("decide", {}, NOON)
        first = unit.add_entity("Ada", "ada", (), "", None)
        second = unit.add_entity("Theo", "theo", (), "", None)
        id = unit.add_relationship(first, second, task)
    expected = relationship(id, first, second, task)
    with store.read() as unit:
        assert unit.relationship(id) == expected
        assert unit.relationships() == (expected,)
        assert unit.relationship(999_999) is None


def test_relationships_come_by_id_and_among_gives_those_of_both_entities(
        store):
    a, b, c, d = added(store, *({"name": n, "key": n.lower()}
                                for n in ("A", "B", "C", "D")))
    with store.write() as unit:
        cd = unit.add_relationship(c, d, None)
        ab = unit.add_relationship(a, b, None)
        ac = unit.add_relationship(a, c, None)
    with store.read() as unit:
        assert [r.id for r in unit.relationships()] == [cd, ab, ac]
        assert [r.id for r in unit.relationships([a, b, c])] == [ab, ac]
        assert [r.id for r in unit.relationships([c, d, 999_999])] == [cd]
        assert unit.relationships([a]) == ()
        assert unit.relationships([]) == ()


def test_a_relationship_names_the_lower_id_first(store):
    first, second = added(store, {"name": "Ada", "key": "ada"},
                          {"name": "Theo", "key": "theo"})
    refused(store, lambda unit: unit.add_relationship(second, first, None))
    refused(store, lambda unit: unit.add_relationship(first, first, None))


def test_a_pair_has_one_relationship(store):
    first, second = added(store, {"name": "Ada", "key": "ada"},
                          {"name": "Theo", "key": "theo"})
    with store.write() as unit:
        unit.add_relationship(first, second, None)
    refused(store, lambda unit: unit.add_relationship(first, second, None))


def test_a_relationship_names_entities_that_exist(store):
    [first] = added(store, {"name": "Ada", "key": "ada"})
    refused(store, lambda unit: unit.add_relationship(first, 777_777, None),
            "777777")
