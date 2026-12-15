"""The task queue through the door, with kinds of the tests' own: every
state and transition of a task, attempts and their reasons, usage added
up, an output read bare or in one fence, a write refused while an output
is stored, a fault in a kind's own code, a task unneeded or overtaken,
the listing of the tasks and a consolidation's state."""

import json

import pytest
from door_support import (  # noqa: F401
    NAMING_SCHEMA,
    NOW,
    begun,
    kinds,
    naming_prompt,
    queued,
)

from mindpalace import NotFoundError, StorageError, Task, WriteRefusedError
from mindpalace.logic import kinds as registry
from mindpalace.logic.tasks import Kind

AGAIN = "Return the whole output again, corrected."


def listed(palace, id):
    [task] = [task for task in palace.tasks() if task["id"] == id]
    return task


def stored(palace, id):
    """What the tests read beyond the listing: a task's output and
    reasons."""
    [(output, reasons)] = palace._query(
        "SELECT output, reasons FROM tasks WHERE id = ?", (id,))
    return (None if output is None else json.loads(output),
            None if reasons is None else json.loads(reasons))


def entities(palace):
    return [row[0] for row in palace._query(
        "SELECT name FROM entities ORDER BY id")]


def everything(palace):
    return [palace._query(f"SELECT * FROM {table}")
            for table in ("tasks", "entities", "messages", "settings")]


def a_city(queued):
    return queued("test-naming", {"about": "a city"})


# Taking the next task.

def test_the_oldest_pending_task_is_marked_running_and_given(
        palace, queued):
    first, second = a_city(queued), queued("test-naming",
                                           {"about": "a river"})
    assert palace.next_task() == Task(first, "test-naming",
                                      naming_prompt("a city"),
                                      NAMING_SCHEMA, 1)
    assert listed(palace, first) | {"usage": None} == {
        "id": first, "kind": "test-naming", "state": "running",
        "attempts": 0, "error": None, "consolidation": None,
        "created": NOW, "started": NOW, "finished": None, "usage": None}
    # One task at a time runs: the next is given once the first is done.
    assert palace.next_task() is None
    assert palace.complete_task(first, '{"name": "York"}') is True
    assert palace.next_task().id == second
    assert palace.complete_task(second, '{"name": "Ouse"}') is True
    assert palace.next_task() is None


def test_a_consolidations_task_is_taken_before_an_older_one_of_none(
        palace, queued, begun):
    palace.record_message("s-1", NOW, "user", "Hello.")
    alone = a_city(queued)
    consolidation = begun("s-1")
    its = queued("test-naming", {"about": "a river"}, consolidation)
    assert palace.next_task().id == its
    palace.release_task(its, "stopping")
    palace.complete_task(palace.next_task().id, '{"name": "Ouse"}')
    assert palace.next_task().id == alone
    assert listed(palace, its)["consolidation"] == consolidation


def test_the_schema_given_is_a_copy_of_its_own(palace, queued):
    first = a_city(queued)
    palace.next_task().schema["properties"].clear()
    palace.release_task(first, "stopping")
    assert palace.next_task().schema == NAMING_SCHEMA
    assert NAMING_SCHEMA["properties"]


# Completing a task.

def test_a_valid_output_is_stored_what_follows_is_queued_and_the_task_done(
        palace, queued):
    task = queued("test-naming", {"about": "a city", "then": [
        {"kind": "test-naming", "input": {"about": "a river"}}]})
    palace.next_task()
    assert palace.complete_task(task, '{"name": "York"}',
                                {"input_tokens": 9}) is True
    assert listed(palace, task) | {"started": None} == {
        "id": task, "kind": "test-naming", "state": "done", "attempts": 0,
        "error": None, "consolidation": None, "created": NOW,
        "started": None, "finished": NOW, "usage": {"input_tokens": 9}}
    assert stored(palace, task) == ({"name": "York"}, None)
    assert entities(palace) == ["York"]
    [follower] = palace.tasks("pending")
    assert follower["kind"] == "test-naming"
    assert palace._query("SELECT parent, input FROM tasks WHERE id = ?",
                         (follower["id"],)) == [
        (task, '{"about":"a river"}')]


def test_a_follower_belongs_to_its_parents_consolidation(
        palace, queued, begun):
    palace.record_message("s-1", NOW, "user", "Hello.")
    consolidation = begun("s-1")
    task = queued("test-naming", {"about": "a city", "then": [
        {"kind": "test-naming", "input": {"about": "a river"}}]},
        consolidation)
    palace.next_task()
    palace.complete_task(task, '{"name": "York"}')
    assert [listed["consolidation"] for listed in palace.tasks()] == [
        consolidation, consolidation]


@pytest.mark.parametrize("output", [
    '{"name": "York"}',
    '  \n{"name": "York"}\n ',
    '```json\n{"name": "York"}\n```',
    '```\n{"name": "York"}\n```',
    '~~~json\n{"name": "York"}\n~~~',
    '````\n{"name": "York"}\n````',
], ids=["bare", "white space", "fenced json", "fenced", "tildes",
        "four backticks"])
def test_an_output_is_json_alone_or_inside_one_fence(palace, queued, output):
    task = a_city(queued)
    palace.next_task()
    assert palace.complete_task(task, output) is True
    assert entities(palace) == ["York"]


@pytest.mark.parametrize("output, reason", [
    ('The name is {"name": "York"}', "not valid JSON"),
    ('```json\n{"name": "York"}\n```\nThere.', "one JSON value"),
    ('```\n{"name": "York"}\n```\n```\n{}\n```', "one JSON value"),
    ('{"name": NaN}', "NaN, which is not JSON"),
    ('{"name": Infinity}', "Infinity, which is not JSON"),
    ('{"name": "York", "name": "Hull"}', "twice"),
    ("[" * 1_001 + "]" * 1_001, "nested more than 1,000 deep"),
    ('{"name": "\\ud800"}', "half of a surrogate pair"),
    ('{"name": 1e400}', "beyond the range of a double"),
    ('{"name": 1' + "0" * 400 + "}", "beyond the range of a double"),
], ids=["text around", "text after a fence", "two fences", "nan",
        "infinity", "a key twice", "too deep", "a lone surrogate",
        "a number too large", "an integer too large"])
def test_an_output_that_cannot_be_read_is_refused_with_its_reason(
        palace, queued, output, reason):
    task = a_city(queued)
    palace.next_task()
    assert palace.complete_task(task, output) is False
    _, [given] = stored(palace, task)
    assert reason in given
    assert listed(palace, task)["state"] == "pending"
    assert entities(palace) == []


def test_a_refused_output_counts_an_attempt_and_its_reasons_go_to_the_next(
        palace, queued):
    task = a_city(queued)
    palace.next_task()
    assert palace.complete_task(task, '{"place": "York"}',
                                {"input_tokens": 3}) is False
    task_now = listed(palace, task)
    assert (task_now["state"], task_now["attempts"], task_now["error"],
            task_now["finished"]) == (
        "pending", 1, "the output was refused: the output must be an "
        "object with one key, name", None)
    again = palace.next_task()
    assert again.attempt == 2
    assert again.prompt == (
        naming_prompt("a city") + "\n\nThe previous output was refused, "
        "for these reasons:\n- the output must be an object with one key, "
        f"name\n{AGAIN}")
    assert palace.complete_task(task, '{"name": "York"}',
                                {"input_tokens": 4}) is True
    done = listed(palace, task)
    assert (done["state"], done["error"], done["usage"]) == (
        "done", None, {"input_tokens": 7})
    assert stored(palace, task) == ({"name": "York"}, None)


def test_a_second_refusal_fails_the_task_and_nothing_follows(palace, queued):
    task = queued("test-naming", {"about": "a city", "then": [
        {"kind": "test-naming", "input": {"about": "a river"}}]})
    for _ in range(2):
        palace.next_task()
        assert palace.complete_task(task, "[]") is False
    failed = listed(palace, task)
    assert (failed["state"], failed["attempts"], failed["finished"]) == (
        "failed", 2, NOW)
    assert palace.next_task() is None
    assert [listed["id"] for listed in palace.tasks()] == [task]


def test_a_reason_quotes_no_value_in_the_tasks_error(palace, queued):
    task = a_city(queued)
    palace.next_task()
    palace.complete_task(task, '{"Ana Lima": 1, "Ana Lima": 2}')
    error = listed(palace, task)["error"]
    assert error == ("the output was refused: an object in the output "
                     "holds the key … twice; give each key once")
    _, [reason] = stored(palace, task)
    assert '"Ana Lima"' in reason


def test_a_write_refused_while_an_output_is_stored_refuses_the_output(
        palace, queued):
    first, second = a_city(queued), queued("test-naming", {
        "about": "a city", "then": [
            {"kind": "test-naming", "input": {"about": "a river"}}]})
    palace.next_task()
    palace.complete_task(first, '{"name": "York"}')
    palace.next_task()
    assert palace.complete_task(second, '{"name": "york"}') is False
    refused = listed(palace, second)
    assert (refused["state"], refused["attempts"]) == ("pending", 1)
    _, [reason] = stored(palace, second)
    assert reason.startswith("the output could not be stored: ")
    assert "(entities_name_key_once)" in reason
    # What its store queued before the refusal was rolled back with it.
    assert [listed["id"] for listed in palace.tasks()] == [second, first]
    assert entities(palace) == ["York"]


@pytest.mark.parametrize("state", ["pending", "done", "failed"])
def test_a_task_that_is_not_running_is_refused_and_nothing_written(
        palace, queued, state):
    task = a_city(queued)
    if state == "done":
        palace.next_task()
        palace.complete_task(task, '{"name": "York"}')
    if state == "failed":
        for _ in range(2):
            palace.next_task()
            palace.fail_task(task, "late")
    before = everything(palace)
    for call in (lambda: palace.complete_task(task, '{"name": "Hull"}',
                                              {"input_tokens": 1}),
                 lambda: palace.fail_task(task, "late", {"input_tokens": 1}),
                 lambda: palace.release_task(task, "late")):
        with pytest.raises(WriteRefusedError,
                           match=f"^task {task} is {state}, not running$"):
            call()
    assert everything(palace) == before


# Failing, releasing, retrying and recovering.

def test_a_failed_call_counts_an_attempt_and_the_second_fails_the_task(
        palace, queued):
    task = a_city(queued)
    palace.next_task()
    palace.fail_task(task, "the provider timed out", {"input_tokens": 100})
    first = listed(palace, task)
    assert (first["state"], first["attempts"], first["error"],
            first["finished"]) == ("pending", 1, "the provider timed out",
                                   None)
    assert palace.next_task().attempt == 2
    palace.fail_task(task, "the provider timed out again",
                     {"input_tokens": 50, "model": "m-2"})
    second = listed(palace, task)
    assert (second["state"], second["attempts"], second["error"],
            second["finished"], second["usage"]) == (
        "failed", 2, "the provider timed out again", NOW,
        {"input_tokens": 150, "model": "m-2"})


def test_a_released_task_is_pending_with_its_attempts_and_reasons(
        palace, queued):
    task = a_city(queued)
    palace.next_task()
    palace.complete_task(task, "[]")
    palace.next_task()
    palace.release_task(task, "the provider is not signed in")
    released = listed(palace, task)
    assert (released["state"], released["attempts"], released["error"]) == (
        "pending", 1, "the provider is not signed in")
    assert stored(palace, task)[1] == [
        "the output must be an object with one key, name"]
    again = palace.next_task()
    assert again.attempt == 2 and AGAIN in again.prompt
    # Done, the error a release left is cleared.
    palace.complete_task(task, '{"name": "York"}')
    assert listed(palace, task)["error"] is None


def test_a_failed_task_is_retried_with_its_attempts_and_reasons_cleared(
        palace, queued):
    task = a_city(queued)
    for _ in range(2):
        palace.next_task()
        palace.complete_task(task, "[]")
    palace.retry_task(task)
    retried = listed(palace, task)
    assert (retried["state"], retried["attempts"], retried["finished"]) == (
        "pending", 0, None)
    assert stored(palace, task)[1] is None
    taken = palace.next_task()
    assert (taken.attempt, taken.prompt) == (1, naming_prompt("a city"))


@pytest.mark.parametrize("state", ["pending", "running", "done"])
def test_only_a_failed_task_is_retried(palace, queued, state):
    task = a_city(queued)
    if state != "pending":
        palace.next_task()
    if state == "done":
        palace.complete_task(task, '{"name": "York"}')
    before = everything(palace)
    with pytest.raises(WriteRefusedError, match=f"is {state}, and only a "
                       "failed task is retried"):
        palace.retry_task(task)
    assert everything(palace) == before


def test_recovering_makes_the_running_task_pending_counting_none(
        palace, queued):
    first, second = a_city(queued), a_city(queued)
    palace.next_task()
    assert palace.recover_tasks() == 1
    assert [(task["id"], task["state"], task["attempts"])
            for task in palace.tasks()] == [
        (second, "pending", 0), (first, "pending", 0)]
    assert palace.recover_tasks() == 0
    assert palace.next_task().attempt == 1


def test_an_error_holding_half_a_surrogate_pair_is_kept_escaped(
        palace, queued):
    task = a_city(queued)
    palace.next_task()
    palace.release_task(task, "cannot read caf\udce9")
    assert listed(palace, task)["error"] == "cannot read caf\\udce9"


# Usage.

def test_usage_is_added_numbers_summed_objects_added_and_the_rest_the_later(
        palace, queued):
    task = a_city(queued)
    palace.next_task()
    palace.fail_task(task, "late", {"input_tokens": 10, "cost": 0.5,
                                    "cache": {"read": 2}, "model": "m-1"})
    palace.next_task()
    palace.complete_task(task, '{"name": "York"}',
                         {"input_tokens": 5, "cost": 0.25,
                          "cache": {"read": 3, "write": 1},
                          "model": "m-2"})
    assert listed(palace, task)["usage"] == {
        "input_tokens": 15, "cost": 0.75, "cache": {"read": 5, "write": 1},
        "model": "m-2"}


@pytest.mark.parametrize("usage, error", [
    ([1], TypeError),
    ({"x": float("nan")}, ValueError),
    ({"x": {1, 2}}, ValueError),
    ({"x": "caf\udce9"}, ValueError),
    ({"x": 10 ** 400}, ValueError),
], ids=["not a dict", "nan", "a set", "a lone surrogate", "too large"])
def test_a_usage_that_is_not_plain_json_is_refused_before_anything_is_written(
        palace, queued, usage, error):
    task = a_city(queued)
    palace.next_task()
    before = everything(palace)
    with pytest.raises(error):
        palace.complete_task(task, '{"name": "York"}', usage)
    with pytest.raises(error):
        palace.fail_task(task, "late", usage)
    assert everything(palace) == before


def test_a_usage_whose_sum_is_beyond_a_double_is_refused_and_nothing_written(
        palace, queued):
    task = a_city(queued)
    palace.next_task()
    palace.release_task(task, "late")
    palace.next_task()
    palace.fail_task(task, "late", {"cost": 1.5e308})
    palace.next_task()
    before = everything(palace)
    with pytest.raises(ValueError, match="beyond the range of a double"):
        palace.complete_task(task, '{"name": "York"}', {"cost": 1.5e308})
    assert everything(palace) == before


# A fault in a kind's own code.

@pytest.mark.parametrize("input, error", [
    ("build", "the prompt could not be built: RuntimeError"),
    ("build writes", "the prompt could not be built: WriteRefusedError: "
     "an entity's name key is held by no other entity "
     "(entities_name_key_once)"),
])
def test_a_task_whose_prompt_cannot_be_built_fails_and_the_next_is_taken(
        palace, queued, input, error):
    broken = queued("test-broken", input)
    after = a_city(queued)
    assert palace.next_task().id == after
    failed = listed(palace, broken)
    assert (failed["state"], failed["attempts"], failed["error"],
            failed["finished"]) == ("failed", 0, error, NOW)
    assert entities(palace) == []


@pytest.mark.parametrize("input, error", [
    ("check", "the output could not be checked: RuntimeError"),
    ("reasons", "the output could not be checked: check() gives a list of "
     "reasons, each a string"),
    ("store", "the output could not be stored: RuntimeError"),
    ("statement", "the output could not be stored: StatementError: task "
     "could not run: TypeError"),
    ("swallowed", "the output could not be stored: StatementError: a "
     "savepoint ended with no error after an operation inside it raised"),
    ("kind error", "the output could not be stored: KindError: the entity "
     "it needs is gone"),
    ("unregistered follower", "the output could not be stored: ValueError"),
], ids=["check", "no list of reasons", "store", "a statement",
        "a refusal swallowed", "its own wording", "a follower of no kind"])
def test_a_fault_in_a_kinds_code_fails_the_task_and_rolls_back_its_writes(
        palace, queued, input, error):
    task = queued("test-broken", input)
    after = a_city(queued)
    palace.next_task()
    assert palace.complete_task(task, "{}", {"input_tokens": 2}) is False
    failed = listed(palace, task)
    assert (failed["state"], failed["attempts"], failed["error"],
            failed["usage"]) == ("failed", 0, error, {"input_tokens": 2})
    assert "Ana Lima" not in failed["error"]
    assert stored(palace, task) == (None, None)
    assert entities(palace) == []
    # The queue goes on.
    assert palace.next_task().id == after


def test_the_database_failing_in_a_kinds_code_leaves_the_task_running(
        palace, queued):
    task = queued("test-broken", "storage")
    palace.next_task()
    before = everything(palace)
    with pytest.raises(StorageError, match="the database is full"):
        palace.complete_task(task, "{}", {"input_tokens": 2})
    assert everything(palace) == before
    assert listed(palace, task)["state"] == "running"


def test_a_task_whose_kind_is_no_longer_registered_fails(
        palace, queued, monkeypatch):
    task = a_city(queued)
    palace.next_task()
    monkeypatch.delitem(registry.KINDS, "test-naming")
    assert palace.complete_task(task, '{"name": "York"}',
                                {"input_tokens": 1}) is False
    failed = listed(palace, task)
    assert (failed["state"], failed["attempts"], failed["error"],
            failed["usage"]) == (
        "failed", 0, "no kind of task is registered as 'test-naming'",
        {"input_tokens": 1})
    assert entities(palace) == []


def test_a_pending_task_of_no_registered_kind_fails_when_taken(
        palace, queued, monkeypatch):
    task, after = a_city(queued), queued("test-broken", "fine")
    monkeypatch.delitem(registry.KINDS, "test-naming")
    assert palace.next_task().id == after
    assert listed(palace, task)["error"] == \
        "no kind of task is registered as 'test-naming'"


# Unneeded and overtaken.

def test_an_unneeded_task_is_done_with_no_call_and_its_follower_queued(
        palace, queued):
    lazy = queued("test-unneeded", {"then": {
        "kind": "test-naming", "input": {"about": "a city"}}})
    alone = queued("test-unneeded", {})
    taken = palace.next_task()
    assert taken.kind == "test-naming"
    assert [(task["id"], task["state"], task["error"], task["attempts"])
            for task in palace.tasks()][1:] == [
        (alone, "done", None, 0), (lazy, "done", None, 0)]
    assert palace._query("SELECT parent FROM tasks WHERE id = ?",
                         (taken.id,)) == [(lazy,)]
    assert stored(palace, lazy) == (None, None)


def test_an_unneeded_task_whose_follower_fails_fails_and_its_writes_go(
        palace, queued):
    lazy = queued("test-unneeded", {"then": "broken"})
    assert palace.next_task() is None
    failed = listed(palace, lazy)
    assert (failed["state"], failed["attempts"], failed["error"]) == (
        "failed", 0, "what follows could not be queued: RuntimeError")
    assert entities(palace) == []


def test_a_task_overtaken_when_built_is_done_with_its_reason(palace, queued):
    late, after = queued("test-overtaken", "build"), a_city(queued)
    assert palace.next_task().id == after
    done = listed(palace, late)
    assert (done["state"], done["attempts"], done["error"],
            done["finished"]) == (
        "done", 0, "a later summary overtook this task", NOW)


def test_a_task_overtaken_when_stored_is_done_with_nothing_stored(
        palace, queued):
    late = queued("test-overtaken", "store")
    palace.next_task()
    assert palace.complete_task(late, "{}", {"input_tokens": 8}) is False
    done = listed(palace, late)
    assert (done["state"], done["attempts"], done["error"],
            done["usage"]) == (
        "done", 0, "a later summary overtook this task", {"input_tokens": 8})
    assert stored(palace, late) == (None, None)
    assert entities(palace) == []


# The kinds' registry.

def test_a_kind_is_registered_once_by_name(kinds):
    class Other(Kind):
        name = "test-naming"

        def build(self, step):
            return "", {}

        def check(self, step, output):
            return []

        def store(self, step, output):
            pass

    naming = kinds["test-naming"]
    assert registry.register(naming) is naming
    with pytest.raises(ValueError, match="'test-naming' is registered"):
        registry.register(Other())
    with pytest.raises(TypeError, match="a Kind"):
        registry.register(object())
    Other.name = " "
    with pytest.raises(ValueError, match="has a name"):
        registry.register(Other())


def test_the_registry_holds_the_kinds_of_consolidation_each_by_its_name():
    assert {"extract", "decide", "update"} <= set(registry.KINDS)
    assert all(kind.name == name for name, kind in registry.KINDS.items())


# The listing of the tasks.

@pytest.fixture
def four(palace, queued):
    """A task in each state, made in this order: done, failed after two
    failed calls, running, pending."""
    done = queued("test-naming", {"about": "a secret garden"})
    palace.next_task()
    palace.complete_task(done, json.dumps({"name": "Hidden Orchard"}),
                         {"input_tokens": 120, "model": "m-1"})
    failed = queued("test-naming", {"about": "a secret garden"})
    for _ in range(2):
        palace.next_task()
        palace.fail_task(failed, "the provider timed out",
                         {"input_tokens": 100})
    running = queued("test-naming", {"about": "a secret garden"})
    palace.next_task()
    pending = queued("test-naming", {"about": "a secret garden"})
    return done, failed, running, pending


def test_the_tasks_are_listed_newest_first_with_their_fields(palace, four):
    done, failed, running, pending = four
    assert palace.tasks() == [
        {"id": pending, "kind": "test-naming", "state": "pending",
         "attempts": 0, "error": None, "consolidation": None, "created": NOW,
         "started": None, "finished": None, "usage": None},
        {"id": running, "kind": "test-naming", "state": "running",
         "attempts": 0, "error": None, "consolidation": None, "created": NOW,
         "started": NOW, "finished": None, "usage": None},
        {"id": failed, "kind": "test-naming", "state": "failed",
         "attempts": 2, "error": "the provider timed out",
         "consolidation": None, "created": NOW, "started": NOW,
         "finished": NOW, "usage": {"input_tokens": 200}},
        {"id": done, "kind": "test-naming", "state": "done", "attempts": 0,
         "error": None, "consolidation": None, "created": NOW,
         "started": NOW, "finished": NOW,
         "usage": {"input_tokens": 120, "model": "m-1"}},
    ]
    assert palace.tasks()[0]["created"].utcoffset() == NOW.utcoffset()


@pytest.mark.parametrize("state, position", [
    ("done", 0), ("failed", 1), ("running", 2), ("pending", 3)])
def test_the_tasks_of_one_state_and_the_newest_by_the_limit(
        palace, four, state, position):
    assert [task["id"] for task in palace.tasks(state)] == [four[position]]
    assert [task["id"] for task in palace.tasks(limit=2)] == [
        four[3], four[2]]


def test_a_listing_holds_no_input_prompt_or_output(palace, four):
    listing = repr(palace.tasks())
    assert "secret garden" not in listing
    assert "Hidden Orchard" not in listing


# A consolidation's state.

def test_a_consolidation_is_pending_then_failed_then_done(
        palace, queued, begun):
    palace.record_message("s-1", NOW, "user", "Hello.")
    consolidation = begun("s-1")
    assert palace.consolidation(consolidation) == {
        "state": "done", "failed_task": None, "tasks_done": 0,
        "tasks_pending": 0}
    first = queued("test-naming", {"about": "a city"}, consolidation)
    second = queued("test-naming", {"about": "a river"}, consolidation)
    palace.next_task()
    assert palace.consolidation(consolidation) == {
        "state": "pending", "failed_task": None, "tasks_done": 0,
        "tasks_pending": 2}
    palace.complete_task(first, '{"name": "York"}')
    for _ in range(2):
        palace.next_task()
        palace.fail_task(second, "late")
    assert palace.consolidation(consolidation) == {
        "state": "failed", "failed_task": second, "tasks_done": 1,
        "tasks_pending": 0}
    palace.retry_task(second)
    palace.next_task()
    palace.complete_task(second, '{"name": "Ouse"}')
    assert palace.consolidation(consolidation) == {
        "state": "done", "failed_task": None, "tasks_done": 2,
        "tasks_pending": 0}


def test_an_unknown_consolidation_is_not_found(palace):
    with pytest.raises(NotFoundError, match="^no consolidation has the id "
                       "99$"):
        palace.consolidation(99)
