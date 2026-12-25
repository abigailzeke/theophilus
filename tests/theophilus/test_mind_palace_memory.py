"""The Memory port's adapter for Mind Palace, beyond the port's contract:
when it opens the memory and with what, that what it passes reaches the
memory, that the memory it reopens holds what was recorded, that a memory
that cannot be opened or used is unavailable from every operation, and
that closing is final."""

import json
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone

import pytest

import mindpalace
from fakes import FakeSecretStore
from theophilus.adapters.outbound.mind_palace import MindPalaceMemory
from theophilus.ports.memory import (
    MemoryUnavailable,
    Message,
    Parties,
    Row,
    Search,
    SearchRefused,
    SessionClosed,
)
from theophilus.ports.secret_store import MemoryKey

AT = datetime(2026, 12, 10, 9, 30, tzinfo=timezone(timedelta(hours=8)))


@pytest.fixture
def key():
    return MemoryKey(secrets.token_hex(32))


@pytest.fixture
def directory(tmp_path):
    return tmp_path / "memory"


class SlowSecretStore(FakeSecretStore):
    """A secret store that takes a while to read the key, so that threads
    that use the memory first all at once overlap."""

    def read_memory_key(self):
        time.sleep(0.05)
        return super().read_memory_key()


def test_the_memory_is_opened_at_its_first_use_with_the_key_read_once(
        directory, key):
    store = FakeSecretStore(key)
    memory = MindPalaceMemory(directory, store)
    assert store.reads == 0
    assert not directory.exists()
    memory.record_message(Message("s-1", AT, "user", "Good morning."))
    assert store.reads == 1
    assert directory.is_dir()
    memory.read_messages()
    memory.build_context("s-1")
    assert store.reads == 1
    memory.close()


def test_threads_that_use_the_memory_first_open_it_once(directory, key):
    store = SlowSecretStore(key)
    memory = MindPalaceMemory(directory, store)
    threads = [threading.Thread(target=memory.read_messages)
               for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert store.reads == 1
    memory.close()


def test_the_search_tool_is_mind_palaces_and_opens_no_memory(directory, key):
    store = FakeSecretStore(key)
    memory = MindPalaceMemory(directory, store)
    tool = memory.search_tool()
    assert tool.description == mindpalace.RETRIEVE_DESCRIPTION
    assert tool.schema == mindpalace.RETRIEVE_SCHEMA
    assert tool.schema is not mindpalace.RETRIEVE_SCHEMA
    assert store.reads == 0


def test_the_memory_is_opened_with_the_store_named(directory, key):
    memory = MindPalaceMemory(directory, FakeSecretStore(key),
                              store="nothing")
    with pytest.raises(ValueError, match="no adapter is named 'nothing'"):
        memory.read_messages()


def test_a_key_refused_at_opening_is_not_a_search_refused(directory):
    memory = MindPalaceMemory(directory, FakeSecretStore(MemoryKey("0f")))
    with pytest.raises(MemoryUnavailable):
        memory.retrieve(Search(words="Florence"))
    with pytest.raises(MemoryUnavailable):
        memory.retrieve(Search())


def test_a_malformed_key_is_unavailable_and_not_a_name_refused(directory):
    malformed = "this is no key, but a passphrase"
    memory = MindPalaceMemory(directory,
                              FakeSecretStore(MemoryKey(malformed)))
    with pytest.raises(MemoryUnavailable) as unavailable:
        memory.set_parties(Parties("Lark", "Ana Lima"))
    assert isinstance(unavailable.value.__cause__, mindpalace.InvalidKeyError)
    assert not isinstance(unavailable.value, ValueError)
    assert "malformed" in str(unavailable.value)
    assert malformed not in str(unavailable.value)


def test_a_wrong_key_is_unavailable(directory, key):
    memory = MindPalaceMemory(directory, FakeSecretStore(key))
    memory.record_message(Message("s-1", AT, "user", "Good morning."))
    memory.close()
    wrong = MemoryKey(secrets.token_hex(32))
    memory = MindPalaceMemory(directory, FakeSecretStore(wrong))
    with pytest.raises(MemoryUnavailable) as unavailable:
        memory.open_session()
    assert isinstance(unavailable.value.__cause__, mindpalace.WrongKeyError)
    assert "does not open" in str(unavailable.value)
    for value in (key.value, wrong.value):
        assert value not in str(unavailable.value)


class Refusing(Exception):
    """What a secret store raises when it cannot give the key."""


class RefusingSecretStore(FakeSecretStore):
    def read_memory_key(self):
        super().read_memory_key()
        raise Refusing("the key's file cannot be read")


def test_what_the_secret_store_raises_passes_through_unchanged(directory):
    store = RefusingSecretStore()
    memory = MindPalaceMemory(directory, store)
    for _ in range(2):
        with pytest.raises(Refusing):
            memory.read_messages()
    assert store.reads == 2


# Each port operation, with the facade's operations it calls.
CALLS = {
    "set_parties": (lambda memory: memory.set_parties(
        Parties("Lark", "Ana Lima")), ["set_parties"]),
    "build_context": (lambda memory: memory.build_context("s-1"),
                      ["build_context"]),
    "record_message": (lambda memory: memory.record_message(
        Message("s-1", AT, "user", "Good morning.")), ["record_message"]),
    "read_messages": (lambda memory: memory.read_messages(),
                      ["read_messages"]),
    "open_session": (lambda memory: memory.open_session(),
                     ["consolidation_of"]),
    "retrieve": (lambda memory: memory.retrieve(Search(words="Florence")),
                 ["retrieve"]),
    "begin_consolidation": (lambda memory: memory.begin_consolidation("s-1"),
                            ["begin_consolidation"]),
    "request_rollup": (lambda memory: memory.request_rollup("day"),
                       ["request_rollup"]),
    "recover_tasks": (lambda memory: memory.recover_tasks(),
                      ["recover_tasks"]),
    "next_task": (lambda memory: memory.next_task(), ["next_task"]),
    "complete_task": (lambda memory: memory.complete_task(1, "{}"),
                      ["complete_task"]),
    "fail_task": (lambda memory: memory.fail_task(1, "the call timed out"),
                  ["fail_task"]),
    "release_task": (lambda memory: memory.release_task(1, "released"),
                     ["release_task"]),
    "close": (lambda memory: memory.close(), ["close"]),
}

# Each of Mind Palace's failures, with what MemoryUnavailable says of it.
FAILURES = {
    mindpalace.InvalidKeyError: "the Memory key is malformed",
    mindpalace.WrongKeyError: "the Memory key does not open the memory",
    mindpalace.SchemaVersionError: "of another version",
    mindpalace.StorageError: "the memory's database failed",
    mindpalace.ClosedError: "the memory is closed",
}


@pytest.mark.parametrize("failure", FAILURES,
                         ids=lambda failure: failure.__name__)
@pytest.mark.parametrize("operation", CALLS)
def test_the_memorys_failure_is_unavailable_from_every_operation(
        directory, key, operation, failure):
    call, used = CALLS[operation]
    memory = MindPalaceMemory(directory, FakeSecretStore(key))
    memory.record_message(Message("s-0", AT, "user", "Good morning."))
    palace = memory._memory()
    raised = failure("the database is locked")

    def failing(*arguments, **keywords):
        raise raised

    for name in used:
        setattr(palace, name, failing)
    with pytest.raises(MemoryUnavailable) as unavailable:
        call(memory)
    assert unavailable.value.__cause__ is raised
    assert FAILURES[failure] in str(unavailable.value)
    assert "the database is locked" in str(unavailable.value)
    memory.close()
    type(palace).close(palace)


def test_a_search_refused_carries_the_memorys_reason(directory, key):
    memory = MindPalaceMemory(directory, FakeSecretStore(key))
    with pytest.raises(SearchRefused, match="give exactly one of entity"):
        memory.retrieve(Search(entity="Lark", words="Florence"))
    with pytest.raises(SearchRefused, match="no event has the ID event:9"):
        memory.retrieve(Search(of="event:9"))
    memory.close()


def test_the_memory_reopened_holds_what_was_recorded(directory, key):
    memory = MindPalaceMemory(directory, FakeSecretStore(key))
    memory.set_parties(Parties("Lark", "Ana Lima"))
    memory.record_message(Message("s-1", AT, "user", "Good morning."))
    memory.begin_consolidation("s-1")
    memory.close()
    reopened = MindPalaceMemory(directory, FakeSecretStore(key))
    assert reopened.read_messages() == (
        Message("s-1", AT, "user", "Good morning."),)
    with pytest.raises(SessionClosed):
        reopened.record_message(Message("s-1", AT, "user", "Hello again."))
    assert "Good morning." in reopened.next_task().prompt
    reopened.close()


def test_the_open_session_is_found_after_a_restart(directory, key):
    memory = MindPalaceMemory(directory, FakeSecretStore(key))
    memory.record_message(Message("s-1", AT, "user", "Good morning."))
    memory.close()
    reopened = MindPalaceMemory(directory, FakeSecretStore(key))
    assert reopened.open_session() == "s-1"
    reopened.begin_consolidation("s-1")
    reopened.close()
    reopened = MindPalaceMemory(directory, FakeSecretStore(key))
    assert reopened.open_session() is None
    reopened.close()


def test_a_message_recorded_during_the_look_for_the_last_stays_the_last(
        directory, key):
    memory = MindPalaceMemory(directory, FakeSecretStore(key))
    memory.record_message(Message("s-1", AT, "user", "Good morning."))
    memory.close()
    memory = MindPalaceMemory(directory, FakeSecretStore(key))
    palace = memory._memory()
    read = palace.read_messages

    def overtaken(**given):
        # The page is read, and then another thread records a message.
        page = read(**given)
        palace.read_messages = read
        memory.record_message(Message("s-2", AT, "user", "Hello again."))
        return page

    palace.read_messages = overtaken
    assert memory.open_session() == "s-2"
    memory.close()


def test_rows_rollups_and_context_come_back_as_the_memory_gives_them(
        directory, key):
    memory = MindPalaceMemory(directory, FakeSecretStore(key))
    # The memory's clock is held on the day of AT, so that the days that
    # have ended are the same on whatever day the test runs.
    memory._memory()._clock = lambda: AT + timedelta(hours=3)
    memory.set_parties(Parties("Lark", "Ana Lima"))
    memory.record_message(Message(
        "s-1", AT, "user", "I flew to Pisa on 1 December, and I have a cold."))
    memory.begin_consolidation("s-1")
    task = memory.next_task()
    episode = task.schema["properties"]["episodes"]["items"]
    [message] = episode["properties"]["message"]["enum"]
    assert memory.complete_task(task.id, json.dumps({
        "new_entities": [],
        "episodes": [
            {"sentence": "Ana Lima flew to Pisa.", "kind": "happening",
             "entities": [2], "message": message, "when": "2026-12-01"},
            {"sentence": "Ana Lima has a cold.", "kind": "happening",
             "entities": [2], "message": message, "when": None}]}))
    assert memory.retrieve(Search(words="Pisa")) == (Row(
        "episode:1", "episode", None,
        "(Tuesday 1 December 2026) Ana Lima flew to Pisa."),)
    assert memory.retrieve(Search(words="cold")) == (Row(
        "episode:2", "episode", AT, "Ana Lima has a cold."),)
    assert memory.retrieve(Search(entity="Lark"))[0].text.startswith(
        "[1] Lark, the agent")
    # The first of December has ended, and holds an episode: its pass and
    # its summary are due.
    assert memory.request_rollup("day") == 2
    context = memory.build_context("s-2")
    memory.close()
    with mindpalace.MindPalace(directory, key.value) as palace:
        assert [(part.name, part.group, part.text)
                for part in context.parts] == \
            [(part.name, part.group, part.text)
             for part in palace.build_context("s-2")]


def test_what_the_adapter_passes_reaches_the_memory(directory, key):
    memory = MindPalaceMemory(directory, FakeSecretStore(key))
    memory.set_parties(Parties("Lark", "Ana Lima"))
    memory.record_message(Message("s-1", AT, "user", "Good morning."))
    memory.begin_consolidation("s-1")
    task = memory.next_task()
    assert not memory.complete_task(task.id, "not JSON", {"output_tokens": 7})
    memory.next_task()
    memory.release_task(task.id, "the provider is not signed in")
    memory.close()
    with mindpalace.MindPalace(directory, key.value) as palace:
        [listed] = palace.tasks()
        assert (listed["id"], listed["state"], listed["attempts"],
                listed["error"], listed["usage"]) == \
            (task.id, "pending", 1, "the provider is not signed in",
             {"output_tokens": 7})
    memory = MindPalaceMemory(directory, FakeSecretStore(key))
    memory.next_task()
    memory.fail_task(task.id, "the call timed out", {"output_tokens": 3})
    memory.close()
    with mindpalace.MindPalace(directory, key.value) as palace:
        [listed] = palace.tasks()
        assert (listed["state"], listed["attempts"], listed["error"],
                listed["usage"]) == \
            ("failed", 2, "the call timed out", {"output_tokens": 10})


def test_closing_before_the_first_use_reads_no_key_and_is_final(directory,
                                                                key):
    store = FakeSecretStore(key)
    memory = MindPalaceMemory(directory, store)
    memory.close()
    memory.close()
    with pytest.raises(MemoryUnavailable, match="the memory is closed"):
        memory.read_messages()
    with pytest.raises(MemoryUnavailable, match="the memory is closed"):
        memory.search_tool()
    assert store.reads == 0
    assert not directory.exists()


def test_closing_after_use_closes_the_memory_for_good(directory, key):
    store = FakeSecretStore(key)
    memory = MindPalaceMemory(directory, store)
    memory.record_message(Message("s-1", AT, "user", "Good morning."))
    palace = memory._memory()
    memory.close()
    assert repr(palace).endswith("closed>")
    with pytest.raises(MemoryUnavailable) as unavailable:
        memory.read_messages()
    assert isinstance(unavailable.value.__cause__, mindpalace.ClosedError)
    memory.close()
    assert store.reads == 1
