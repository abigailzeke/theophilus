"""The door itself: opening and closing, the store it opens, a closed
palace, the inspection for tests, a call that re-enters, two threads at
once, and every error as the host sees it."""

import json
import subprocess
import sys
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from door_support import NOW, kinds, queued  # noqa: F401

import mindpalace
from mindpalace import (
    ClosedError,
    MindPalace,
    MindPalaceError,
    NotFoundError,
    ReentryError,
    SchemaVersionError,
    StorageError,
    WriteRefusedError,
    WrongKeyError,
    generate_key,
)
from mindpalace.logic import kinds as registry
from mindpalace.logic import tasks
from mindpalace.store.sqlite import SqliteStore, driver

SGT = timezone(timedelta(hours=8))


def at(hour, minute=0):
    return datetime(2026, 12, 4, hour, minute, tzinfo=SGT)


# Opening and closing.

def test_the_palace_names_its_directory_and_state_and_never_its_key(
        directory, key):
    palace = MindPalace(str(directory), key)
    assert palace.directory == directory and isinstance(
        palace.directory, Path)
    assert repr(palace) == f"<MindPalace {str(directory)!r} open>"
    palace.close()
    assert repr(palace) == f"<MindPalace {str(directory)!r} closed>"
    assert key not in repr(palace)


def test_the_schema_version_is_the_stores(palace):
    assert palace.schema_version == 5
    assert palace._query("PRAGMA user_version") == [(5,)]


def test_the_store_is_sqlite_by_default_and_named_by_keyword(directory, key):
    with MindPalace(directory, key, store="sqlite") as palace:
        palace.record_message("s-1", at(9), "user", "Hello.")
    with MindPalace(directory, key) as palace:
        assert [m.text for m in palace.read_messages()] == ["Hello."]
    with pytest.raises(TypeError):
        MindPalace(directory, key, "sqlite")


@pytest.mark.parametrize("store, error", [
    ("postgres", ValueError), ("", ValueError), (None, TypeError),
    (7, TypeError)])
def test_a_store_of_no_adapter_is_refused_before_anything_is_made(
        directory, key, store, error):
    with pytest.raises(error):
        MindPalace(directory, key, store=store)
    assert not directory.exists()


def test_an_upper_case_key_is_the_same_key(directory, key):
    with MindPalace(directory, key.upper()) as palace:
        palace.record_message("s-1", at(9), "user", "In capitals.")
    with MindPalace(directory, key) as palace:
        assert [m.text for m in palace.read_messages()] == ["In capitals."]


def test_close_is_final_and_closing_twice_does_nothing(directory, key):
    palace = MindPalace(directory, key)
    palace.close()
    palace.close()
    with pytest.raises(ClosedError):
        palace.settings()
    with MindPalace(directory, key) as again:
        assert again.settings()["day_start_hour"] == 4


CALLS = {
    "set_parties": lambda palace: palace.set_parties("Orrin", "Ana"),
    "record_message": lambda palace: palace.record_message(
        "s-1", at(9), "user", "Too late."),
    "record_attachment": lambda palace: palace.record_attachment(
        "f-1", "sent", "uploads/f-1.jpg", "Quay.jpg", "image/jpeg", 10,
        at(9)),
    "attachment": lambda palace: palace.attachment("f-1"),
    "turn_attachments": lambda palace: palace.turn_attachments("c-1"),
    "unattached_attachments": lambda palace: palace.unattached_attachments(
        at(9)),
    "forget_attachment": lambda palace: palace.forget_attachment("f-1"),
    "begin_consolidation": lambda palace: palace.begin_consolidation("s-1"),
    "consolidation": lambda palace: palace.consolidation(1),
    "recover_tasks": lambda palace: palace.recover_tasks(),
    "next_task": lambda palace: palace.next_task(),
    "complete_task": lambda palace: palace.complete_task(1, "{}"),
    "fail_task": lambda palace: palace.fail_task(1, "late"),
    "release_task": lambda palace: palace.release_task(1, "late"),
    "retry_task": lambda palace: palace.retry_task(1),
    "request_rollup": lambda palace: palace.request_rollup("day"),
    "build_context": lambda palace: palace.build_context("s-1", at(9)),
    "read_messages": lambda palace: palace.read_messages(),
    "retrieve": lambda palace: palace.retrieve(entity="Ana"),
    "tasks": lambda palace: palace.tasks(),
    "settings": lambda palace: palace.settings(),
    "set_settings": lambda palace: palace.set_settings({}),
    "schema_version": lambda palace: palace.schema_version,
    "_query": lambda palace: palace._query("SELECT 1"),
}


@pytest.mark.parametrize("call", CALLS)
def test_every_operation_of_a_closed_palace_raises_closed_error(
        directory, key, call):
    with MindPalace(directory, key) as palace:
        pass
    with pytest.raises(ClosedError, match="the palace is closed"):
        CALLS[call](palace)


# The inspection for tests.

def test_the_inspection_reads_and_writes_nothing(palace):
    palace.record_message("s-1", at(9), "user", "Hello.")
    assert palace._query("SELECT text FROM messages WHERE session = ?",
                         ("s-1",)) == [("Hello.",)]
    with pytest.raises(WriteRefusedError):
        palace._query("DELETE FROM messages")
    assert palace._query("SELECT count(*) FROM messages") == [(1,)]


def test_a_statement_that_cannot_run_is_a_storage_error(palace):
    with pytest.raises(StorageError) as raised:
        palace._query("SELECT * FROM nowhere")
    assert not isinstance(raised.value, driver.Error)
    assert isinstance(raised.value, MindPalaceError)
    # The palace goes on.
    assert palace._query("SELECT 1") == [(1,)]


# A call that re-enters.

def _in_a_thread(work):
    """Runs work in a thread of its own, so that a call that waited for
    the lock its own thread holds fails the test instead of hanging it,
    and gives what it raised."""
    raised = []

    def run():
        try:
            work()
        except BaseException as error:  # checked by the caller
            raised.append(error)

    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    worker.join(10)
    assert not worker.is_alive(), "a call waited for its own lock"
    return raised


REENTERING = {name: CALLS[name] for name in (
    "settings", "record_message", "_query", "schema_version")} | {
    "close": lambda palace: palace.close()}


@pytest.mark.parametrize("call", REENTERING)
def test_a_call_that_reenters_from_the_thread_holding_the_lock_is_refused(
        palace, call):
    palace._clock = lambda: REENTERING[call](palace)
    raised = _in_a_thread(palace.next_task)
    assert [type(error) for error in raised] == [ReentryError]
    assert isinstance(raised[0], MindPalaceError)
    assert isinstance(raised[0], RuntimeError)
    # The lock is free, and the palace open.
    palace._clock = lambda: NOW
    assert palace.next_task() is None
    assert palace.record_message("s-1", at(9), "user", "After.").id == 1


def test_a_kind_whose_code_reenters_fails_its_task_at_once(palace, queued):
    class Reentrant(tasks.Kind):
        name = "test-reentrant"

        def build(self, step):
            palace.settings()

        def check(self, step, output):
            return []

        def store(self, step, output):
            pass

    registry.register(Reentrant())
    task = queued("test-reentrant", {})
    assert _in_a_thread(palace.next_task) == []
    [listed] = palace.tasks()
    assert (listed["id"], listed["state"], listed["error"]) == (
        task, "failed", "the prompt could not be built: ReentryError: a "
        "call entered Mind Palace from the thread that holds its lock")


def test_a_palace_closed_while_another_thread_is_inside_a_call_closes_after(
        palace, queued):
    inside, go_on = threading.Event(), threading.Event()

    class Waiting(tasks.Kind):
        name = "test-waiting"

        def build(self, step):
            inside.set()
            go_on.wait(10)
            return "Say anything.", {}

        def check(self, step, output):
            return []

        def store(self, step, output):
            pass

    registry.register(Waiting())
    task = queued("test-waiting", {})
    taken, closed = [], threading.Event()
    runner = threading.Thread(
        target=lambda: taken.append(palace.next_task()), daemon=True)
    runner.start()
    assert inside.wait(10)

    def close():
        palace.close()
        closed.set()

    closer = threading.Thread(target=close, daemon=True)
    closer.start()
    # The close waits for the call inside, which ends whole.
    assert not closed.wait(0.2)
    go_on.set()
    runner.join(10)
    closer.join(10)
    assert closed.is_set()
    assert [t.id for t in taken] == [task]
    with pytest.raises(ClosedError):
        palace.tasks()


# Two threads at the door.

def test_two_threads_record_and_run_the_queue_at_once(palace, queued):
    for number in range(20):
        queued("test-naming", {"about": f"place {number}"})
    recorded, ran, failures = [], [], []
    start = threading.Barrier(2)

    def record():
        start.wait()
        for count in range(60):
            recorded.append(palace.record_message(
                "s-1", at(9), "user", f"Message {count}.").id)

    def run():
        start.wait()
        while (task := palace.next_task()) is not None:
            palace.complete_task(task.id, json.dumps(
                {"name": f"Place {task.id}"}))
            ran.append(task.id)

    workers = [threading.Thread(target=_caught(work, failures))
               for work in (record, run)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(60)
    assert failures == []
    assert recorded == list(range(1, 61))
    assert ran == list(range(1, 21))
    assert [task["state"] for task in palace.tasks()] == ["done"] * 20
    assert palace._query("SELECT count(*) FROM entities") == [(20,)]


def test_a_hundred_threads_record_at_once_and_each_message_is_kept_once(
        palace):
    start = threading.Barrier(100)
    recorded, failures = [], []

    def record(number):
        def work():
            start.wait()
            for _ in range(2):
                recorded.append(palace.record_message(
                    f"s-{number % 7}", at(9), "user", f"Message {number}.",
                    conversation_id=f"m-{number}"))
        return work

    workers = [threading.Thread(target=_caught(record(number), failures))
               for number in range(100)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(60)
    assert failures == []
    created = sorted(r.id for r in recorded if r.created)
    assert created == list(range(1, 101))
    assert sorted(r.id for r in recorded if not r.created) == created
    assert palace._query("SELECT count(*) FROM messages") == [(100,)]


def _caught(work, failures):
    def run():
        try:
            work()
        except BaseException as error:  # reported by the test
            failures.append(error)
    return run


# One unit of work for each operation.

def _taken(palace, task):
    palace.next_task()


def _failed(palace, task):
    for _ in range(2):
        palace.next_task()
        palace.fail_task(task, "the provider timed out")


UNITS = {
    "set_parties": (None, lambda palace, task: palace.set_parties(
        "Orrin", "Ana"), "write"),
    "record_message": (None, lambda palace, task: palace.record_message(
        "s-1", at(9), "user", "Hello."), "write"),
    "consolidation": (None, lambda palace, task: palace.consolidation(9),
                      "read"),
    "recover_tasks": (_taken, lambda palace, task: palace.recover_tasks(),
                      "write"),
    "next_task": (None, lambda palace, task: palace.next_task(), "write"),
    "complete_task": (_taken, lambda palace, task: palace.complete_task(
        task, '{"name": "York"}'), "write"),
    "fail_task": (_taken, lambda palace, task: palace.fail_task(
        task, "late"), "write"),
    "release_task": (_taken, lambda palace, task: palace.release_task(
        task, "late"), "write"),
    "retry_task": (_failed, lambda palace, task: palace.retry_task(task),
                   "write"),
    "read_messages": (None, lambda palace, task: palace.read_messages(),
                      "read"),
    "tasks": (None, lambda palace, task: palace.tasks(), "read"),
    "settings": (None, lambda palace, task: palace.settings(), "read"),
    "set_settings": (None, lambda palace, task: palace.set_settings(
        {"segment_tokens": 500}), "write"),
}


@pytest.mark.parametrize("operation", UNITS)
def test_each_operation_runs_in_exactly_one_unit(
        palace, queued, monkeypatch, operation):
    prepare, call, kind = UNITS[operation]
    task = queued("test-naming", {"about": "a city"})
    if prepare is not None:
        prepare(palace, task)
    opened = {"write": 0, "read": 0}
    for name in opened:
        unit = getattr(SqliteStore, name)

        def counted(store, unit=unit, name=name):
            opened[name] += 1
            return unit(store)

        monkeypatch.setattr(SqliteStore, name, counted)
    try:
        call(palace, task)
    except NotFoundError:
        pass
    assert opened == {"write": 0, "read": 0} | {kind: 1}


# Every error as the host sees it.

def test_an_unknown_id_is_a_key_error_shown_without_quotes(palace):
    with pytest.raises(KeyError) as raised:
        palace.retry_task(12)
    assert isinstance(raised.value, NotFoundError)
    assert str(raised.value) == "no task has the id 12"


@pytest.mark.parametrize("call, error", [
    (lambda palace: palace.complete_task("1", "{}"), TypeError),
    (lambda palace: palace.complete_task(True, "{}"), TypeError),
    (lambda palace: palace.complete_task(1, b"{}"), TypeError),
    (lambda palace: palace.fail_task(1, None), TypeError),
    (lambda palace: palace.release_task(1.0, "late"), TypeError),
    (lambda palace: palace.release_task(1, 7), TypeError),
    (lambda palace: palace.retry_task(None), TypeError),
    (lambda palace: palace.consolidation("1"), TypeError),
    (lambda palace: palace.set_parties("Orrin", 7), TypeError),
    (lambda palace: palace.set_settings({"segment_tokens": 0}), ValueError),
], ids=["complete an id as text", "complete true", "complete bytes",
        "fail no error", "release a float", "release an error number",
        "retry none", "consolidation as text", "a name number",
        "a setting out of range"])
def test_a_bad_argument_is_a_type_or_value_error_before_anything_is_written(
        palace, queued, call, error):
    task = queued("test-naming", {"about": "a city"})
    palace.next_task()
    assert task == 1
    before = [palace._query(f"SELECT * FROM {table}")
              for table in ("tasks", "entities", "settings")]
    with pytest.raises(error):
        call(palace)
    assert [palace._query(f"SELECT * FROM {table}")
            for table in ("tasks", "entities", "settings")] == before


HALF = "\ud83d"


@pytest.mark.parametrize("call", [
    lambda palace: palace.set_parties(f"Orrin{HALF}", "Ana"),
    lambda palace: palace.set_parties("Orrin", f"{HALF}Ana"),
    lambda palace: palace.record_message(f"s-{HALF}", at(9), "user",
                                         "Hello."),
    lambda palace: palace.record_message("s-1", at(9), "user",
                                         f"Hello {HALF}."),
    lambda palace: palace.record_message("s-1", at(9), "agent", "Hello.",
                                         job=f"wake-up{HALF}"),
    lambda palace: palace.record_message("s-1", at(9), "user", "Hello.",
                                         conversation_id=f"m-{HALF}"),
    lambda palace: palace.read_messages(before=f"m-{HALF}"),
], ids=["the agent's name", "the user's name", "a session", "a text",
        "a job", "a conversation id", "before"])
def test_half_a_surrogate_pair_is_a_value_error_before_anything_is_written(
        palace, call):
    palace.set_parties("Theo", "Ana Lima")
    palace.record_message("s-1", at(8), "user", "Morning.",
                          conversation_id="m-1")
    tables = ("messages", "entities", "relationships", "settings")
    before = [palace._query(f"SELECT * FROM {table}") for table in tables]
    with pytest.raises(ValueError, match="half of a surrogate pair") as \
            raised:
        call(palace)
    assert not isinstance(raised.value, MindPalaceError)
    assert [palace._query(f"SELECT * FROM {table}")
            for table in tables] == before


@pytest.mark.parametrize("call, reason", [
    (lambda palace: palace.set_parties("Orr\x00in", "Ana"), "NUL"),
    (lambda palace: palace.set_parties("Orrin", "Ana\x00"), "NUL"),
    (lambda palace: palace.set_parties("O" * 201, "Ana"), "200"),
    (lambda palace: palace.set_parties("Orrin", "A" * 201), "200"),
    (lambda palace: palace.record_message("s-1", at(9), "agent", "Hello.",
                                          job="wake\x00up"), "NUL"),
    (lambda palace: palace.record_message("s-1", at(9), "agent", "Hello.",
                                          job="j" * 201), "200"),
], ids=["a nul in the agent's name", "a nul in the user's name",
        "a long agent's name", "a long user's name", "a nul in a job",
        "a long job"])
def test_a_name_or_a_job_with_a_nul_or_too_long_is_a_value_error(
        palace, call, reason):
    palace.set_parties("Theo", "Ana Lima")
    tables = ("messages", "entities", "relationships", "settings")
    before = [palace._query(f"SELECT * FROM {table}") for table in tables]
    with pytest.raises(ValueError, match=reason) as raised:
        call(palace)
    assert not isinstance(raised.value, MindPalaceError)
    assert [palace._query(f"SELECT * FROM {table}")
            for table in tables] == before


def test_a_name_and_a_job_of_200_characters_are_taken(palace):
    palace.set_parties("O" * 200, "A" * 200)
    assert palace.record_message("s-1", at(9), "agent", "Hello.",
                                 job="j" * 200).created
    assert palace._query("SELECT length(name) FROM entities") == [
        (200,), (200,)]


def test_an_id_beyond_the_databases_integers_is_not_found(palace):
    with pytest.raises(NotFoundError):
        palace.retry_task(2 ** 70)
    with pytest.raises(NotFoundError):
        palace.consolidation(-(2 ** 70))


def test_a_wrong_key_is_a_wrong_key_error(directory, key):
    with MindPalace(directory, key):
        pass
    wrong = generate_key()
    with pytest.raises(WrongKeyError) as raised:
        MindPalace(directory, wrong)
    assert wrong not in str(raised.value) and key not in str(raised.value)


def test_a_database_that_is_not_this_mind_palaces_is_refused(directory, key):
    directory.mkdir()
    other = driver.connect(directory / "palace.db", key)
    other.execute("CREATE TABLE notes (text TEXT)")
    other.close()
    before = (directory / "palace.db").read_bytes()
    with pytest.raises(SchemaVersionError):
        MindPalace(directory, key)
    assert (directory / "palace.db").read_bytes() == before


def test_every_error_the_package_exports_is_a_mind_palace_error():
    exported = [getattr(mindpalace, name) for name in mindpalace.__all__]
    errors = [value for value in exported
              if isinstance(value, type) and issubclass(value, Exception)]
    assert len(errors) == 9
    assert all(issubclass(error, MindPalaceError) for error in errors)


# The door reaches the store through its registry.

def test_importing_the_package_loads_no_database_driver_until_it_opens(
        tmp_path):
    """Run in a process of its own, so that nothing this run has imported
    counts."""
    package = Path(mindpalace.__file__).resolve().parent
    script = f"""
import json, sys
sys.path.insert(0, {str(package.parent)!r})
import mindpalace
def drivers():
    return sorted(name for name in sys.modules
                  if name.split(".")[0] in ("sqlite3", "_sqlite3",
                                             "sqlcipher3"))
before = drivers()
palace = mindpalace.MindPalace({str(tmp_path / "work")!r},
                               mindpalace.generate_key())
opened = drivers()
import gc
from mindpalace.store.sqlite import SqliteStore
adapter = sum(isinstance(found, SqliteStore) for found in gc.get_objects())
palace.close()
print(json.dumps({{"before": before, "opened": opened,
                   "adapter": adapter,
                   "package": mindpalace.__file__}}))
"""
    run = subprocess.run([sys.executable, "-I", "-c", script],
                         capture_output=True, text=True, timeout=120)
    assert run.returncode == 0, run.stderr
    found = json.loads(run.stdout)
    assert Path(found["package"]).resolve().parent == package
    assert found["before"] == []
    assert "sqlcipher3" in found["opened"]
    assert "sqlite3" not in found["opened"]
    # The palace holds one store, and it is the SQLite adapter's.
    assert found["adapter"] == 1
