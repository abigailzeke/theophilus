"""The Memory port's sessions whose consolidation has failed, and their
retry at the user's press: one body of tests, run against the fake memory
and against the adapter for Mind Palace over a real memory in a temporary
directory, with each task driven to failure through the port's own
fail_task; then what only the adapter has to get right over a real memory:
every failed task of a session, two retries at once, a session older than
a page of the conversation, and the listings' limit (docs/mind-palace.md,
5.2, 6.1.1, 8.4 and 8.5)."""

import json
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone

import pytest

import theophilus.adapters.outbound.mind_palace as adapter
from fakes import WRAPPED_UP_AT, FakeMemory, FakeSecretStore
from theophilus.adapters.outbound.mind_palace import MindPalaceMemory
from theophilus.ports.memory import FailedConsolidation, Message, Parties
from theophilus.ports.secret_store import MemoryKey

AT = datetime(2026, 12, 10, 9, 30, tzinfo=timezone(timedelta(hours=8)))
LARK_AND_ANA = Parties("Lark", "Ana Lima")
FAILED = "the provider's call failed: exit code 1"

# An answer to a wrap-up's first task that finds nothing, after which the
# consolidation is done.
NOTHING_FOUND = json.dumps({"new_entities": [], "episodes": []})


def real(directory):
    return MindPalaceMemory(directory, FakeSecretStore(
        MemoryKey(secrets.token_hex(32))))


@pytest.fixture(params=["fake", "mind palace"])
def memory(request, tmp_path):
    made = FakeMemory() if request.param == "fake" else \
        real(tmp_path / "memory")
    yield made
    made.close()


@pytest.fixture
def palace_memory(tmp_path):
    made = real(tmp_path / "memory")
    yield made
    made.close()


def said(session, text, conversation_id=None, sender="user", time=AT):
    return Message(session, time, sender, text, conversation_id)


def wrapped_up(memory, session="s-1", named=True):
    """A session of a message and its reply, recorded and wrapped up, with
    the parties named first unless named is False."""
    if named:
        memory.set_parties(LARK_AND_ANA)
    memory.record_message(said(session, "Book the train to Florence.",
                               f"{session}/m-1"))
    memory.record_message(said(session, "The 08:12 from Pisa is booked.",
                               sender="agent"))
    memory.begin_consolidation(session)


def fails_for_good(memory, task):
    """Fails a running task twice, through the port's own fail_task, so
    that its attempts are used up."""
    memory.fail_task(task.id, FAILED)
    again = memory.next_task()
    assert again.id == task.id and again.attempt == 2
    memory.fail_task(again.id, FAILED)


def failed(memory, session="s-1"):
    """A session wrapped up whose first task has failed for good."""
    wrapped_up(memory, session)
    fails_for_good(memory, memory.next_task())


def sessions(memory):
    return [found.session for found in memory.failed_consolidations()]


# Both memories.


def test_a_memory_with_no_session_wrapped_up_gives_none(memory):
    memory.record_message(said("s-1", "Good morning.", "m-1"))
    assert memory.failed_consolidations() == ()


def test_a_session_whose_task_failed_for_good_is_given(memory):
    failed(memory)
    [found] = memory.failed_consolidations()
    assert isinstance(found, FailedConsolidation)
    assert found.session == "s-1"
    assert isinstance(found.begun, datetime) and found.begun.utcoffset() \
        is not None


def test_a_session_whose_task_failed_once_is_not_given(memory):
    wrapped_up(memory)
    memory.fail_task(memory.next_task().id, FAILED)
    assert memory.failed_consolidations() == ()
    assert memory.retry_consolidation("s-1") is False


def test_a_session_whose_task_is_running_or_pending_is_not_given(memory):
    wrapped_up(memory)
    assert memory.failed_consolidations() == ()
    memory.next_task()
    assert memory.failed_consolidations() == ()
    assert memory.retry_consolidation("s-1") is False


def test_a_session_done_is_not_given_and_not_retried(memory):
    wrapped_up(memory)
    assert memory.complete_task(memory.next_task().id, NOTHING_FOUND)
    assert memory.next_task() is None
    assert memory.failed_consolidations() == ()
    assert memory.retry_consolidation("s-1") is False


def test_a_session_not_wrapped_up_and_one_never_seen_are_not_retried(
        memory):
    memory.record_message(said("s-1", "Good morning.", "m-1"))
    assert memory.retry_consolidation("s-1") is False
    assert memory.retry_consolidation("never seen") is False
    assert memory.open_session() == "s-1"


def test_a_task_that_failed_without_an_attempt_is_failed_too(memory):
    # Wrapped up before the parties are named: its first task cannot be
    # built, and fails with no attempt counted.
    wrapped_up(memory, named=False)
    assert memory.next_task() is None
    assert sessions(memory) == ["s-1"]


def test_a_retry_makes_the_task_pending_with_its_attempts_cleared(memory):
    wrapped_up(memory)
    task = memory.next_task()
    fails_for_good(memory, task)
    assert memory.retry_consolidation("s-1") is True
    assert memory.failed_consolidations() == ()
    again = memory.next_task()
    assert (again.id, again.attempt) == (task.id, 1)


def test_a_retry_leaves_every_other_session_as_it_was(memory):
    failed(memory, "s-1")
    failed(memory, "s-2")
    assert memory.retry_consolidation("s-2") is True
    assert sessions(memory) == ["s-1"]


def test_a_second_retry_finds_the_session_pending_and_changes_nothing(
        memory):
    failed(memory)
    assert memory.retry_consolidation("s-1") is True
    assert memory.retry_consolidation("s-1") is False
    task = memory.next_task()
    assert task.attempt == 1


def test_a_session_that_fails_again_after_its_retry_is_given_again(memory):
    failed(memory)
    assert memory.retry_consolidation("s-1") is True
    fails_for_good(memory, memory.next_task())
    assert sessions(memory) == ["s-1"]


def test_the_sessions_are_given_oldest_first(memory):
    failed(memory, "s-2")
    failed(memory, "s-1")
    failed(memory, "s-3")
    assert sessions(memory) == ["s-2", "s-1", "s-3"]
    begun = [found.begun for found in memory.failed_consolidations()]
    assert begun == sorted(begun)


def test_a_session_id_not_of_the_form_is_refused(memory):
    with pytest.raises(ValueError):
        memory.retry_consolidation("")
    with pytest.raises(ValueError):
        memory.retry_consolidation("s" * 201)
    with pytest.raises(ValueError):
        memory.retry_consolidation("s-\x00")
    with pytest.raises(TypeError):
        memory.retry_consolidation(1)


# The fake alone.


def test_the_fake_begins_a_consolidation_at_its_clock():
    memory = FakeMemory()
    failed(memory)
    assert memory.failed_consolidations() == (
        FailedConsolidation("s-1", WRAPPED_UP_AT),)
    later = WRAPPED_UP_AT + timedelta(hours=1, microseconds=1500)
    memory.clock = lambda: later
    failed(memory, "s-2")
    assert [found.begun for found in memory.failed_consolidations()] == [
        WRAPPED_UP_AT, WRAPPED_UP_AT + timedelta(hours=1, milliseconds=1)]


def test_the_fake_queues_a_task_in_a_consolidation_only_once_begun():
    memory = FakeMemory()
    with pytest.raises(ValueError):
        memory.add_task("Write the profile.", session="s-1")


def test_the_fake_retries_every_failed_task_and_waits_for_the_pending():
    memory = FakeMemory()
    wrapped_up(memory)
    assert memory.complete_task(memory.next_task().id, NOTHING_FOUND)
    first = memory.add_task("Write the profile of Lark.", kind="update",
                            session="s-1")
    second = memory.add_task("Write the profile of Ana.", kind="update",
                             session="s-1")
    fails_for_good(memory, memory.next_task())
    assert memory.failed_consolidations() == ()
    fails_for_good(memory, memory.next_task())
    assert sessions(memory) == ["s-1"]
    assert memory.retry_consolidation("s-1") is True
    assert [(queued.id, queued.state, queued.attempts)
            for queued in memory.tasks[1:]] == [
        (first, "pending", 0), (second, "pending", 0)]


# Mind Palace alone.


def updates_failed(memory, session="s-1", between=lambda: None):
    """A session whose first task stored one episode about two new
    entities, whose DECIDE wrote one event that changed both, and whose two
    UPDATEs, one for each profile, have each failed for good; between is
    called once the first has failed and the second is pending. Gives the
    two UPDATEs' IDs."""
    wrapped_up(memory, session)
    extract = memory.next_task()
    episode = extract.schema["properties"]["episodes"]["items"]
    message = min(episode["properties"]["message"]["enum"])
    assert memory.complete_task(extract.id, json.dumps({
        "new_entities": [
            {"name": "Wren", "aliases": [], "index_line": "Ana's sister"},
            {"name": "Harrowgate", "aliases": [],
             "index_line": "a town where Wren keeps bees"}],
        "episodes": [{"sentence": "Wren keeps bees in Harrowgate.",
                      "kind": "happening",
                      "entities": ["Wren", "Harrowgate"],
                      "message": message, "when": None}]}))
    decide = memory.next_task()
    event = decide.schema["properties"]["events"]["items"]["properties"]
    entities = event["entities"]["items"]["enum"]
    assert len(entities) >= 2
    assert memory.complete_task(decide.id, json.dumps({"events": [{
        "text": "Wren keeps bees in Harrowgate.",
        "episodes": event["episodes"]["items"]["enum"],
        "entities": entities[:2], "pairs": []}]}))
    updates = []
    for _ in range(2):
        update = memory.next_task()
        assert update.kind == "update"
        fails_for_good(memory, update)
        updates.append(update.id)
        if len(updates) == 1:
            between()
    return updates


def test_a_session_with_a_task_failed_and_another_pending_is_not_given(
        palace_memory):
    seen = []

    def between():
        seen.append(palace_memory.failed_consolidations())
        seen.append(palace_memory.retry_consolidation("s-1"))

    first, _ = updates_failed(palace_memory, between=between)
    assert seen == [(), False]
    assert states(palace_memory, [first]) == [("failed", 2)]


def states(memory, ids):
    held = {task["id"]: (task["state"], task["attempts"])
            for task in memory._memory().tasks()}
    return [held[id] for id in ids]


def test_every_failed_task_of_a_session_is_retried(palace_memory):
    updates = updates_failed(palace_memory)
    assert states(palace_memory, updates) == [("failed", 2), ("failed", 2)]
    assert sessions(palace_memory) == ["s-1"]
    assert palace_memory.retry_consolidation("s-1") is True
    assert states(palace_memory, updates) == [("pending", 0),
                                              ("pending", 0)]
    assert palace_memory.failed_consolidations() == ()


def test_the_time_given_is_when_the_consolidation_began(palace_memory):
    palace = palace_memory._memory()
    began = datetime(2026, 12, 10, 21, 40, 3, 250000,
                     tzinfo=timezone(timedelta(hours=8)))
    palace._clock = lambda: began
    wrapped_up(palace_memory)
    palace._clock = lambda: began + timedelta(minutes=7)
    fails_for_good(palace_memory, palace_memory.next_task())
    [found] = palace_memory.failed_consolidations()
    [(held,)] = palace._query("SELECT begun FROM consolidations")
    assert found.begun == began == datetime.fromisoformat(held)


def test_a_failed_later_task_is_given_with_when_its_session_began(
        palace_memory):
    palace = palace_memory._memory()
    began = datetime(2026, 12, 10, 21, 40, 3, tzinfo=timezone.utc)
    palace._clock = lambda: began
    wrapped_up(palace_memory)
    palace._clock = lambda: began + timedelta(minutes=9)
    # Its EXTRACT and DECIDE done at the later time, its UPDATEs failed.
    extract = palace_memory.next_task()
    episode = extract.schema["properties"]["episodes"]["items"]
    message = min(episode["properties"]["message"]["enum"])
    assert palace_memory.complete_task(extract.id, json.dumps({
        "new_entities": [{"name": "Wren", "aliases": [],
                          "index_line": "Ana's sister"}],
        "episodes": [{"sentence": "Wren keeps bees.", "kind": "happening",
                      "entities": ["Wren"], "message": message,
                      "when": None}]}))
    decide = palace_memory.next_task()
    event = decide.schema["properties"]["events"]["items"]["properties"]
    assert palace_memory.complete_task(decide.id, json.dumps({"events": [{
        "text": "Wren keeps bees.",
        "episodes": event["episodes"]["items"]["enum"],
        "entities": event["entities"]["items"]["enum"][:1],
        "pairs": []}]}))
    fails_for_good(palace_memory, palace_memory.next_task())
    assert palace_memory.failed_consolidations() == (
        FailedConsolidation("s-1", began),)


def test_two_retries_at_once_make_each_task_pending_once(palace_memory):
    updates_failed(palace_memory)
    palace = palace_memory._memory()
    retried = []
    retry_task = palace.retry_task

    def slow_retry(task):
        retried.append(task)
        time.sleep(0.05)
        retry_task(task)

    palace.retry_task = slow_retry
    start = threading.Barrier(2)
    given = []

    def press():
        start.wait()
        given.append(palace_memory.retry_consolidation("s-1"))

    presses = [threading.Thread(target=press) for _ in range(2)]
    for thread in presses:
        thread.start()
    for thread in presses:
        thread.join(10)
    assert sorted(given) == [False, True]
    assert len(retried) == 2 and len(set(retried)) == 2


def test_a_session_older_than_a_page_of_the_conversation_is_found(
        palace_memory, monkeypatch):
    # Three to a page, so that a page ends on a reply, which carries no
    # conversation ID to start the next page before.
    monkeypatch.setattr(adapter, "PAGE", 3)
    failed(palace_memory, "s-1")
    # Later sessions, each a user's message and a reply with no
    # conversation ID, one of them wrapped up and done.
    for number in range(2, 6):
        session = f"s-{number}"
        palace_memory.record_message(said(session, f"Message {number}.",
                                          f"{session}/m-1"))
        palace_memory.record_message(said(session, f"Reply {number}.",
                                          sender="agent"))
        if number == 3:
            palace_memory.begin_consolidation(session)
            assert palace_memory.complete_task(
                palace_memory.next_task().id, NOTHING_FOUND)
    assert sessions(palace_memory) == ["s-1"]


def test_a_failed_task_beyond_the_listing_is_retried_all_the_same(
        palace_memory, monkeypatch):
    updates = updates_failed(palace_memory)
    monkeypatch.setattr(adapter, "TASK_LIMIT", 1)
    # The listing gives the newest failed task alone; the consolidation
    # names the oldest.
    assert sessions(palace_memory) == ["s-1"]
    assert palace_memory.retry_consolidation("s-1") is True
    assert states(palace_memory, updates) == [("pending", 0),
                                              ("pending", 0)]


def test_beyond_the_listing_the_time_is_its_oldest_task_given(
        palace_memory, monkeypatch):
    palace = palace_memory._memory()
    began = datetime(2026, 12, 10, 21, 40, 3, tzinfo=timezone.utc)
    clock = iter(began + timedelta(minutes=minute) for minute in range(99))
    palace._clock = lambda: next(clock)
    updates = updates_failed(palace_memory)
    monkeypatch.setattr(adapter, "TASK_LIMIT", 1)
    [found] = palace_memory.failed_consolidations()
    newest = palace.tasks(limit=1)[0]
    assert newest["id"] == max(updates)
    assert found.begun == newest["created"] > began
