"""A read of the Memory port: the hour a day starts, the
memory's own setting (docs/mind-palace.md, 8.6). It is read against the
fake and against the adapter for Mind Palace over a real memory, with a
key made for the test."""

import secrets

import pytest

import mindpalace
from fakes import FakeMemory, FakeSecretStore
from theophilus.adapters.outbound.mind_palace import MindPalaceMemory
from theophilus.ports.memory import MemoryUnavailable
from theophilus.ports.secret_store import MemoryKey


def test_the_fake_gives_four_unless_a_test_sets_it():
    memory = FakeMemory()
    assert memory.day_start_hour() == 4
    memory.day_start = 6
    assert memory.day_start_hour() == 6
    memory.close()
    with pytest.raises(MemoryUnavailable):
        memory.day_start_hour()


@pytest.fixture
def key():
    return MemoryKey(secrets.token_hex(32))


def test_mind_palace_gives_its_default_of_four(tmp_path, key):
    memory = MindPalaceMemory(tmp_path / "memory", FakeSecretStore(key))
    assert memory.day_start_hour() == 4
    memory.close()


def test_mind_palace_gives_the_hour_it_was_set_to(tmp_path, key):
    with mindpalace.MindPalace(tmp_path / "memory", key.value) as palace:
        palace.set_settings({"day_start_hour": 6})
    memory = MindPalaceMemory(tmp_path / "memory", FakeSecretStore(key))
    assert memory.day_start_hour() == 6
    memory.close()
    with pytest.raises(MemoryUnavailable):
        memory.day_start_hour()


def test_a_failure_of_the_memory_is_unavailable(tmp_path, key):
    memory = MindPalaceMemory(tmp_path / "memory", FakeSecretStore(key))
    palace = memory._memory()
    raised = mindpalace.StorageError("the database is locked")

    def failing():
        raise raised

    palace.settings = failing
    with pytest.raises(MemoryUnavailable) as unavailable:
        memory.day_start_hour()
    assert unavailable.value.__cause__ is raised
    memory.close()
