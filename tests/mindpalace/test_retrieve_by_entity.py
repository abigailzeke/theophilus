"""retrieve by entity: a name or another name matched by its key, exactly,
never stemmed; the entity with its profile, its relationships as index
lines, then its live events, newest first; nothing for a name the memory
does not hold; and another name of several entities refused, naming
each."""

import pytest
from session_fixtures import USER
from retrieval_support import (  # noqa: F401
    JONAH_TEXT,
    MARTA_TEXT,
    at,
    ids,
    meet,
    world,
)

from mindpalace import Row


def test_the_entity_then_its_relationships_then_its_events_newest_first(
        world):
    assert world.palace.retrieve(entity=USER) == [
        Row("entity:2", "entity", None,
            "[2] Jonah Price, the user — A van driver at the depot in "
            f"Fenwick.\n\n{JONAH_TEXT}"),
        # Each relationship as its index line, coarse.
        Row("relationship:1", "relationship", None,
            "Quill [1] and Jonah Price [2]"),
        Row("relationship:2", "relationship", None,
            "Jonah Price [2] and Marta Kovač [3] — Neighbours on Orchard "
            "Row."),
        Row("relationship:3", "relationship", None,
            "Jonah Price [2] and Fenwick [4] — Jonah Price's home town."),
        # The events that changed its profile, newest first.
        Row(f"event:{world.pottery_event}", "event", at(10, 20, 40),
            "Jonah Price starts a pottery course on 9 January 2027."),
        Row(f"event:{world.moved_event}", "event", None,
            "(March 2026) Jonah Price moved to Fenwick in March 2026."),
    ]


def test_an_entity_of_another_name_is_given_with_it(world):
    assert world.palace.retrieve(entity="Marta") == [
        Row("entity:3", "entity", None,
            "[3] Marta Kovač (also: Marta) — Jonah Price's neighbour, who "
            f"runs the bakery on Mill Lane.\n\n{MARTA_TEXT}"),
        Row("relationship:2", "relationship", None,
            "Jonah Price [2] and Marta Kovač [3] — Neighbours on Orchard "
            "Row."),
        Row(f"event:{world.bakery_event}", "event", at(8, 19, 45),
            "Marta Kovač runs the bakery on Mill Lane."),
        Row(f"event:{world.met_event}", "event", None,
            "(Tuesday 8 December 2026) Jonah Price met his neighbour Marta "
            "Kovač on 8 December 2026."),
    ]


def test_an_entity_with_no_profile_and_no_event_says_so(world):
    assert world.palace.retrieve(entity="Quill") == [
        Row("entity:1", "entity", None,
            "[1] Quill, the agent\n\n(Empty: nothing has been recorded in "
            "this profile yet.)"),
        Row("relationship:1", "relationship", None,
            "Quill [1] and Jonah Price [2]")]


def test_an_entity_of_no_relationship_is_given_alone(world):
    # Fenwick's one pair is with Jonah Price; an entity met with no event
    # has none.
    [lark] = meet(world.palace, [("Lark", [], "A heron by the canal.")])
    assert ids(world.palace.retrieve(entity="Lark")) == [f"entity:{lark}"]
    assert ids(world.palace.retrieve(entity="Fenwick")) == [
        "entity:4", "relationship:3"]


NAMES = [
    ("Jonah Price", 2), ("jonah  PRICE", 2), (" Jonah Price ", 2),
    ("Jonah Price", 2), ("Ｊｏｎａｈ Ｐｒｉｃｅ", 2), ("Marta Kovač", 3),
    ("MARTA KOVAČ", 3), ("Marta Kovač", 3), ("marta", 3), ("MARTA", 3),
    ("Fenwick", 4), ("quill", 1),
    # Never through the stemmed index: no part of a name, no stem, no
    # accent folded away, and no word of a profile or an index line.
    ("Jonah", None), ("Price", None), ("Marta Kovac", None),
    ("Fenwicks", None), ("van", None), ("bakery", None), ("Mart", None),
    ("Jonah Price's", None), ("Jonah Price Marta", None),
]


def test_a_name_is_matched_exactly_by_its_key_or_another_name(world):
    for name, entity in NAMES:
        found = world.palace.retrieve(entity=name)
        assert ids(found[:1]) == ([f"entity:{entity}"] if entity else []), \
            name


def test_a_name_the_memory_does_not_hold_gives_no_rows(world):
    assert world.palace.retrieve(entity="Ivo Sand") == []


def test_another_name_of_two_entities_is_refused_naming_both(world):
    [nina] = meet(world.palace, [("Nina Kovač", ["marta", "Fenwick"],
                                  "Marta Kovač's sister.")])
    with pytest.raises(ValueError) as raised:
        world.palace.retrieve(entity="MARTA")
    assert str(raised.value) == (
        f"'MARTA' is another name of 2 entities: entity:3, Marta Kovač; "
        f"entity:{nina}, Nina Kovač; retrieve one of them by its full name")
    # A full name is never another's other name first.
    assert ids(world.palace.retrieve(entity="Fenwick"))[0] == "entity:4"
    assert ids(world.palace.retrieve(entity="Nina Kovač"))[0] == \
        f"entity:{nina}"


def test_a_renamed_entity_is_found_by_its_new_name_and_its_old(world):
    world.palace.set_parties("Quill", "Jonah Price-Ito")
    renamed = world.palace.retrieve(entity="Jonah Price-Ito")
    assert renamed == world.palace.retrieve(entity=USER)
    assert renamed[0].text.startswith(
        "[2] Jonah Price-Ito (also: Jonah Price), the user — ")


def test_names_in_other_scripts_are_matched_by_their_keys(world):
    [natalya] = meet(world.palace, [("Наталья Орлова", ["Наташа"],
                                     "Marta Kovač's friend from Kyiv.")])
    for name in ("Наталья Орлова", "наталья орлова", "НАТАЛЬЯ  ОРЛОВА",
                 "Наташа", "наташа"):
        assert ids(world.palace.retrieve(entity=name)) == [
            f"entity:{natalya}"], name
    assert world.palace.retrieve(entity="Наталья") == []
