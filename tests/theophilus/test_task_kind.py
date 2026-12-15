"""The port's Task carries its kind, the memory's own name for the step it
runs, against the fake and the adapter for Mind Palace over a real memory
(docs/mind-palace.md, 6.1 and 8.4)."""

import json
import secrets
from datetime import datetime, timedelta, timezone

import pytest

from fakes import FakeMemory, FakeSecretStore
from theophilus.adapters.outbound.mind_palace import MindPalaceMemory
from theophilus.ports.memory import Message, Parties
from theophilus.ports.secret_store import MemoryKey

AT = datetime(2026, 12, 10, 9, 30, tzinfo=timezone(timedelta(hours=8)))


@pytest.fixture(params=["fake", "mind palace"])
def memory(request, tmp_path):
    made = FakeMemory() if request.param == "fake" else MindPalaceMemory(
        tmp_path / "memory", FakeSecretStore(MemoryKey(secrets.token_hex(32))))
    yield made
    made.close()


def test_a_wrap_ups_first_task_is_an_extract(memory):
    memory.set_parties(Parties("Lark", "Ana Lima"))
    memory.record_message(Message("s-1", AT, "user", "Book the train."))
    memory.begin_consolidation("s-1")
    assert memory.next_task().kind == "extract"


def test_mind_palace_names_the_step_after_an_extract(tmp_path):
    memory = MindPalaceMemory(
        tmp_path / "memory", FakeSecretStore(MemoryKey(secrets.token_hex(32))))
    memory.set_parties(Parties("Lark", "Ana Lima"))
    memory.record_message(Message("s-1", AT, "user",
                                  "My sister Wren keeps bees."))
    memory.begin_consolidation("s-1")
    task = memory.next_task()
    [said] = task.schema["properties"]["episodes"]["items"]["properties"][
        "message"]["enum"]
    assert memory.complete_task(task.id, json.dumps({
        "new_entities": [{"name": "Wren", "aliases": [],
                          "index_line": "Ana Lima's sister."}],
        "episodes": [{"sentence": "Ana Lima's sister Wren keeps bees.",
                      "kind": "happening", "entities": [2, "Wren"],
                      "message": said, "when": None}]}))
    assert memory.next_task().kind == "decide"
    memory.close()


def test_a_task_a_test_queues_has_the_kind_it_is_given():
    memory = FakeMemory()
    memory.add_task("a summary", kind="rollup_day")
    memory.add_task("anything")
    assert [memory.next_task().kind] == ["rollup_day"]
    memory.complete_task(1, "{}")
    assert memory.next_task().kind == "task"
