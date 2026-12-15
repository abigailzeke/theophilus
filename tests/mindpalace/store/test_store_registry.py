"""The adapters by name, and opening one."""

import pytest

from mindpalace.store import ADAPTERS, open_store
from mindpalace.store.port import Store


def test_the_adapters_are_named():
    assert ADAPTERS == ("sqlite",)


@pytest.mark.parametrize("name", ADAPTERS)
def test_each_adapter_named_opens_a_store(name, directory, key):
    store = open_store(name, directory, key)
    try:
        assert isinstance(store, Store)
        with store.read() as unit:
            assert unit.settings().day_start_hour == 4
    finally:
        store.close()


def test_a_name_no_adapter_has_is_refused_before_anything_is_made(
        directory, key):
    with pytest.raises(ValueError, match="sqlite"):
        open_store("postgres", directory, key)
    assert not directory.exists()


@pytest.mark.parametrize("name", [None, 1, b"sqlite"])
def test_a_name_that_is_not_a_string_is_a_type_error(name, directory, key):
    with pytest.raises(TypeError):
        open_store(name, directory, key)
    assert not directory.exists()
