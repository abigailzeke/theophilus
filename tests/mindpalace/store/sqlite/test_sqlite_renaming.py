"""A renaming's working key: each entity a renaming writes first takes a
key of its own that no name's key can be, so that no other entity's name
stands in the way of a renaming."""

import pytest

from mindpalace.logic.names import name_key
from mindpalace.store.port import Naming
from mindpalace.store.sqlite import record


def test_no_entitys_name_stands_in_the_way_of_a_renaming(store):
    # A name the rules accept, a control character and words, whose key
    # was the key the renamed entity worked under.
    name = "\x01Renaming 2"
    with store.write() as unit:
        holder = unit.add_entity(name, name_key(name), (), "", None)
        renamed = unit.add_entity("Ada", "ada", (), "", None)
    with store.write() as unit:
        unit.rename_entities([Naming(renamed, "Ada Byron", "ada byron",
                                     ("Ada",))])
    with store.read() as unit:
        assert unit.entity_by_key("ada byron").id == renamed
        assert unit.entity_by_key(name_key(name)).id == holder


@pytest.mark.parametrize("id", [1, 2, 10**18])
def test_a_working_key_is_no_names_key(id):
    key = record._working_key(id)
    assert name_key(key) != key
