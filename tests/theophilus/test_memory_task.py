"""The Memory task against the fakes: each path, and the order of the calls
(docs/theophilus.md, 5.3 and 6.2.3, steps 71 to 80; docs/mind-palace.md,
8.4)."""

import pytest

from fakes import FakeMemory, FakeProvider
from test_wrap_up import Logged
from theophilus.ports.memory import MemoryUnavailable
from theophilus.ports.provider import Answer, CallFailed, Unavailable
from theophilus.use_cases.memory_task import memory_task

PROMPT = "Read these messages of one session into the memory."
SCHEMA = {"type": "object", "required": ["episodes"]}
ANSWER = Answer('{"new_entities": [], "episodes": []}',
                {"input_tokens": 1200, "output_tokens": 30})


class Failures:
    """What failed is told, kept in order: each task's ID, kind and
    attempt, and the error."""

    def __init__(self):
        self.told = []

    def __call__(self, task, error):
        assert task.kind == "task"
        self.told.append((task.id, task.attempt, error))


class Dropped:
    """What dropped is told, kept in order: each task's ID, and what was
    dropped."""

    def __init__(self):
        self.told = []

    def __call__(self, task, what):
        self.told.append((task.id, what))


def queued(*answers):
    """A fake memory with one task queued, and a fake provider with the
    answers given."""
    memory = FakeMemory()
    task = memory.add_task(PROMPT, SCHEMA)
    return memory, FakeProvider(answers=answers), task


def test_with_no_task_pending_it_gives_false_and_calls_no_model():
    memory, provider = FakeMemory(), FakeProvider()
    assert memory_task(memory=memory, provider=provider) is False
    assert provider.calls == []


def test_the_prompt_is_sent_and_the_answer_recorded_with_its_usage():
    memory, provider, task = queued(ANSWER)
    logged = Logged(memory)
    failed = Failures()
    assert memory_task(memory=logged, provider=provider, failed=failed) \
        is True
    assert provider.calls == [(PROMPT, SCHEMA)]
    assert logged.log == [("next_task",),
                          ("complete_task", task, ANSWER.text, ANSWER.usage)]
    [held] = memory.tasks
    assert (held.state, held.answer, held.usages) == \
        ("done", ANSWER.text, [ANSWER.usage])
    assert failed.told == []


def test_an_answer_with_no_usage_is_recorded_with_none():
    memory, provider, task = queued(Answer('{"episodes": []}'))
    memory_task(memory=memory, provider=provider)
    assert memory.tasks[0].usages == [None]


def test_an_answer_the_memory_refuses_is_the_memorys_to_count():
    memory, provider, task = queued(ANSWER)
    memory.refusing = True
    failed = Failures()
    assert memory_task(memory=memory, provider=provider, failed=failed) \
        is True
    [held] = memory.tasks
    assert (held.state, held.attempts) == ("pending", 1)
    assert failed.told == [(task, 1, None)]


def test_a_call_that_failed_fails_the_task_with_its_usage():
    error = CallFailed("Claude Code's call failed: error_during_execution, "
                       "exit code 1", {"input_tokens": 900})
    memory, provider, task = queued(error)
    logged = Logged(memory)
    failed = Failures()
    assert memory_task(memory=logged, provider=provider, failed=failed) \
        is True
    assert logged.log == [("next_task",),
                          ("fail_task", task, str(error),
                           {"input_tokens": 900})]
    [held] = memory.tasks
    assert (held.state, held.attempts, held.errors, held.usages) == \
        ("pending", 1, [str(error)], [{"input_tokens": 900}])
    assert failed.told == [(task, 1, error)]


def test_a_call_that_failed_with_no_usage_fails_the_task_with_none():
    memory, provider, task = queued(CallFailed("Claude Code was stopped "
                                               "after 300 seconds"))
    memory_task(memory=memory, provider=provider)
    assert memory.tasks[0].usages == [None]
    assert memory.tasks[0].errors == ["Claude Code was stopped after 300 "
                                      "seconds"]


def test_a_task_whose_call_fails_twice_is_failed():
    memory, provider, task = queued(CallFailed("exit code 1"),
                                    CallFailed("exit code 1"))
    failed = Failures()
    for _ in range(2):
        memory_task(memory=memory, provider=provider, failed=failed)
    assert (memory.tasks[0].state, memory.tasks[0].attempts) == ("failed", 2)
    assert [(number, attempt) for number, attempt, _ in failed.told] == \
        [(task, 1), (task, 2)]
    assert memory_task(memory=memory, provider=provider) is False


def test_a_call_never_made_releases_the_task_and_is_raised_again():
    error = Unavailable("Claude Code could not be started: No such file")
    memory, provider, task = queued(error)
    logged = Logged(memory)
    failed = Failures()
    with pytest.raises(Unavailable) as raised:
        memory_task(memory=logged, provider=provider, failed=failed)
    assert raised.value is error
    assert logged.log == [("next_task",), ("release_task", task, str(error))]
    [held] = memory.tasks
    assert (held.state, held.attempts, held.errors) == \
        ("pending", 0, [str(error)])
    assert failed.told == []


def test_anything_else_the_provider_raises_fails_the_task_by_its_type():
    memory, provider, task = queued(LookupError("the prompt was: Ana's "
                                                "sister"))
    failed = Failures()
    assert memory_task(memory=memory, provider=provider, failed=failed) \
        is True
    [held] = memory.tasks
    assert (held.state, held.attempts, held.errors) == \
        ("pending", 1, ["the call failed: LookupError"])
    assert [(number, attempt, type(error)) for number, attempt, error
            in failed.told] == [(task, 1, LookupError)]


class Recovering(FakeProvider):
    """A provider that, while it answers, has the memory's running task
    made pending again, as only recover_tasks would."""

    def __init__(self, memory, answers):
        super().__init__(answers=answers)
        self.memory = memory

    def background(self, prompt, schema):
        self.memory.recover_tasks()
        return super().background(prompt, schema)


@pytest.mark.parametrize("given, what", [
    (ANSWER, "answer"), (CallFailed("exit code 1", {"input_tokens": 3}),
                         "failure")], ids=["an answer", "a failure"])
def test_an_outcome_for_a_task_no_longer_running_is_dropped(given, what):
    memory = FakeMemory()
    task = memory.add_task(PROMPT, SCHEMA)
    failed, dropped = Failures(), Dropped()
    assert memory_task(memory=memory, provider=Recovering(memory, [given]),
                       failed=failed, dropped=dropped) is True
    [held] = memory.tasks
    assert (held.state, held.attempts, held.answer, held.usages) == \
        ("pending", 0, None, [])
    assert failed.told == []
    assert dropped.told == [(task, what)]


def test_a_release_for_a_task_no_longer_running_is_dropped_and_raised():
    memory = FakeMemory()
    task = memory.add_task(PROMPT, SCHEMA)
    dropped = Dropped()
    with pytest.raises(Unavailable):
        memory_task(memory=memory, provider=Recovering(
            memory, [Unavailable("signed out")]), dropped=dropped)
    assert memory.tasks[0].errors == []
    assert dropped.told == [(task, "release")]


@pytest.mark.parametrize("error", [
    CallFailed("Claude Code ended with exit code 143 and no result"),
    Unavailable("Claude Code could not be started: Theophilus is stopping"),
    OSError("a pipe broke")], ids=["failed", "unavailable", "other"])
def test_a_call_that_fails_while_stopping_leaves_its_task_running(error):
    memory, provider, task = queued(error)
    failed = Failures()
    assert memory_task(memory=memory, provider=provider,
                       stopped=lambda: True, failed=failed) is True
    [held] = memory.tasks
    assert (held.state, held.attempts, held.errors) == ("running", 0, [])
    assert failed.told == []
    assert memory.recover_tasks() == 1
    assert memory.next_task().attempt == 1


def test_an_answer_that_arrives_while_stopping_is_recorded():
    memory, provider, task = queued(ANSWER)
    assert memory_task(memory=memory, provider=provider,
                       stopped=lambda: True) is True
    assert memory.tasks[0].state == "done"


def test_a_memory_unavailable_is_raised_as_it_is():
    memory, provider, task = queued(ANSWER)
    memory.close()
    with pytest.raises(MemoryUnavailable):
        memory_task(memory=memory, provider=provider)
    assert provider.calls == []


# The memory raising as the outcome is recorded.


class Faulty:
    """The memory given, with each operation named raising the errors
    given, one at each call, before it is called; then as it is."""

    def __init__(self, memory, **raising):
        self.memory = memory
        self.raising = {name: list(errors) for name, errors in
                        raising.items()}

    def __getattr__(self, name):
        operation = getattr(self.memory, name)

        def faulty(*arguments, **keywords):
            if self.raising.get(name):
                raise self.raising[name].pop(0)
            return operation(*arguments, **keywords)
        return faulty


def test_a_memory_unavailable_as_the_answer_is_recorded_releases_the_task():
    memory, provider, task = queued(ANSWER)
    broken = MemoryUnavailable("the memory's database failed")
    with pytest.raises(MemoryUnavailable) as raised:
        memory_task(memory=Faulty(memory, complete_task=[broken]),
                    provider=provider)
    assert raised.value is broken
    [held] = memory.tasks
    assert (held.state, held.attempts, held.errors) == \
        ("pending", 0, ["the outcome could not be recorded: "
                        "MemoryUnavailable"])
    assert memory.next_task().id == task


def test_a_usage_the_memory_refuses_fails_the_task_so_it_is_not_tried_for_ever(
        ):
    memory, provider, task = queued(
        Answer('{"episodes": []}', {"output_tokens": float("nan")}),
        Answer('{"episodes": []}', {"output_tokens": float("nan")}))
    for attempt in (1, 2):
        with pytest.raises(ValueError):
            memory_task(memory=memory, provider=provider)
        assert memory.tasks[0].attempts == attempt
    [held] = memory.tasks
    assert (held.state, held.errors) == \
        ("failed", ["the outcome could not be recorded: ValueError"] * 2)
    later = memory.add_task("the next one")
    assert memory.next_task().id == later


def test_a_failure_the_memory_refuses_fails_the_task_without_it():
    memory, provider, task = queued(CallFailed("exit code 1", {"bad": 1}))
    refused = TypeError("a usage is plain JSON")
    with pytest.raises(TypeError) as raised:
        memory_task(memory=Faulty(memory, fail_task=[refused]),
                    provider=provider)
    assert raised.value is refused
    [held] = memory.tasks
    assert (held.state, held.attempts, held.errors, held.usages) == \
        ("pending", 1, ["the outcome could not be recorded: TypeError"],
         [None])
    assert memory.next_task().id == task


def test_a_release_the_memory_cannot_record_is_tried_again_as_a_release():
    memory, provider, task = queued(Unavailable("signed out"))
    broken = MemoryUnavailable("the memory's database failed")
    with pytest.raises(MemoryUnavailable) as raised:
        memory_task(memory=Faulty(memory, release_task=[broken]),
                    provider=provider)
    assert raised.value is broken
    [held] = memory.tasks
    assert (held.state, held.attempts) == ("pending", 0)
    assert memory.next_task().id == task


def test_when_letting_the_task_go_fails_too_the_first_error_is_raised():
    memory, provider, task = queued(ANSWER)
    first = MemoryUnavailable("the memory's database failed")
    with pytest.raises(MemoryUnavailable) as raised:
        memory_task(memory=Faulty(memory, complete_task=[first],
                                  release_task=[OSError("and again")]),
                    provider=provider)
    assert raised.value is first
    assert memory.tasks[0].state == "running"
