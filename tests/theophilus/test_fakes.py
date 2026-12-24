"""Each fake satisfies its port: it is an instance of the port's protocol,
and declares every operation of the port with the port's own parameters,
defaults and types. Each outbound adapter declares them the same way.
Then the fakes behave as a use case's tests will rely on: in memory, and
the same on every run."""

import inspect
import typing
from datetime import datetime, timedelta, timezone

import pytest

from fakes import (
    FakeMemory,
    FakeProvider,
    FakeSecretStore,
    FakeUsageStore,
)
from theophilus.adapters.outbound.claude_code import ClaudeCodeProvider
from theophilus.adapters.outbound.key_file import KeyFileSecretStore
from theophilus.adapters.outbound.mind_palace import MindPalaceMemory
from theophilus.adapters.outbound.sqlite_conversation import (
    SqliteConversation,
)
from theophilus.adapters.outbound.usage_file import UsageFile
from theophilus.conversation_record import ShownConversation
from theophilus.ports.conversation import Conversation, ConversationReads
from theophilus.ports.memory import (
    ContextPart,
    Memory,
    Message,
    Parties,
    Row,
    Search,
    SearchRefused,
    SessionContext,
    TaskNotRunning,
)
from theophilus.ports.provider import (
    Answer,
    CallFailed,
    Provider,
    Reply,
    Submission,
    Unavailable,
    Usage,
)
from theophilus.ports.secret_store import SecretStore
from theophilus.ports.usage_store import UsageStore, UsageUnavailable

FAKES = [(Memory, FakeMemory), (Provider, FakeProvider),
         (SecretStore, FakeSecretStore), (UsageStore, FakeUsageStore)]

ADAPTERS = [(Memory, MindPalaceMemory), (Provider, ClaudeCodeProvider),
            (SecretStore, KeyFileSecretStore), (UsageStore, UsageFile),
            (Conversation, SqliteConversation),
            (ConversationReads, SqliteConversation),
            (ConversationReads, ShownConversation)]

AT = datetime(2026, 12, 10, 9, 30, tzinfo=timezone(timedelta(hours=8)))


def operations(port):
    """The operations a port declares, by name."""
    return sorted(name for name, value in vars(port).items()
                  if inspect.isfunction(value) and not name.startswith("_"))


def shape(cls, name):
    """An operation's parameters, each with its kind, its default and its
    type, then its return type; None when the class does not declare
    it."""
    function = inspect.getattr_static(cls, name, None)
    if not inspect.isfunction(function):
        return None
    hints = typing.get_type_hints(function)
    return ([(parameter.name, parameter.kind, parameter.default,
              hints.get(parameter.name))
             for parameter in inspect.signature(function).parameters.values()],
            hints.get("return"))


def named(pair):
    return pair.__name__ if isinstance(pair, type) else None


@pytest.mark.parametrize("port", [port for port, _ in FAKES], ids=named)
def test_every_port_declares_its_operations(port):
    assert operations(port)
    for name in operations(port):
        assert shape(port, name) is not None


@pytest.mark.parametrize("port, fake", FAKES, ids=named)
def test_each_fake_is_an_instance_of_its_port(port, fake):
    assert isinstance(fake(), port)


@pytest.mark.parametrize("port, cls", FAKES + ADAPTERS, ids=named)
def test_each_operation_has_its_ports_shape(port, cls):
    for name in operations(port):
        assert shape(cls, name) == shape(port, name), f"{cls.__name__}.{name}"


def test_a_shape_that_differs_is_found():
    class Widened:
        def fail_task(self, task: int, error: str,
                      usage: dict | None = None) -> None: ...

        def release_task(self, task, error): ...

    assert shape(Widened, "fail_task") != shape(Memory, "fail_task")
    assert shape(Widened, "release_task") != shape(Memory, "release_task")
    assert shape(Widened, "close") is None


def test_a_class_without_every_operation_is_not_a_port():
    class Partial:
        def submit(self, submission: Submission) -> Reply: ...

    assert not isinstance(Partial(), Provider)


def test_a_provider_that_does_not_say_whether_it_reports_usage_is_none():
    class Unsaid:
        def submit(self, submission: Submission, on_text=None) -> Reply: ...

        def background(self, prompt: str, schema: dict) -> Answer: ...

        def models(self) -> tuple: ...

    assert not isinstance(Unsaid(), Provider)
    Unsaid.reports_usage = False
    assert isinstance(Unsaid(), Provider)


def test_claude_code_says_it_reports_usage_and_the_fake_that_it_does_not():
    assert ClaudeCodeProvider.reports_usage is True
    assert FakeProvider().reports_usage is False


def test_the_fake_memory_keeps_what_it_is_given():
    part = ContextPart("the user's profile", "stable",
                       "# The profile of Ana Lima, the user")
    memory = FakeMemory(context=SessionContext((part,)))
    said = Message("s-1", AT, "user", "Good morning.")
    memory.set_parties(Parties("Lark", "Ana Lima"))
    assert memory.build_context("s-1") == SessionContext((part,))
    memory.record_message(said)
    memory.begin_consolidation("s-1")
    memory.close()
    assert memory.parties == Parties("Lark", "Ana Lima")
    assert memory.contexts == ["s-1"]
    assert memory.messages == [said]
    assert memory.wrap_ups == ["s-1"]
    assert memory.closed


def test_the_fake_memory_reads_its_messages_newest_first():
    memory = FakeMemory()
    said = [Message("s-1", AT, "user", "Good morning."),
            Message("s-1", AT, "agent", "Good morning, Ana."),
            Message("s-2", AT, "user", "Book the train.")]
    for message in said:
        memory.record_message(message)
    assert memory.read_messages() == tuple(reversed(said))
    assert memory.read_messages(limit=2) == (said[2], said[1])
    with pytest.raises(ValueError):
        memory.read_messages(limit=0)


def test_the_fake_memory_keeps_each_rollup_requested():
    memory = FakeMemory()
    assert memory.request_rollup("day") == 0
    memory.rollup_tasks = 3
    assert memory.request_rollup("week") == 3
    with pytest.raises(ValueError):
        memory.request_rollup("fortnight")
    assert memory.rollups == ["day", "week"]


def test_the_fake_memory_searches_by_exactly_one_key():
    row = Row("event:1", "event", AT, "Ana Lima booked a flight to Pisa.")
    memory = FakeMemory(rows=[row])
    assert memory.retrieve(Search(words="Florence")) == (row,)
    with pytest.raises(SearchRefused):
        memory.retrieve(Search())
    with pytest.raises(SearchRefused):
        memory.retrieve(Search(entity="Ana Lima", words="Florence"))
    assert len(memory.searches) == 3
    assert memory.search_tool().schema["type"] == "object"


def test_the_fake_memory_gives_one_task_at_a_time_in_order():
    memory = FakeMemory()
    first = memory.add_task("first", {"type": "object"})
    second = memory.add_task("second")
    task = memory.next_task()
    assert (task.id, task.prompt, task.schema, task.attempt) == \
        (first, "first", {"type": "object"}, 1)
    assert memory.next_task() is None
    assert memory.complete_task(first, "{}", {"output_tokens": 2})
    assert memory.next_task().id == second
    assert memory.tasks[0].answer == "{}"


def test_a_task_fails_at_its_second_attempt():
    memory = FakeMemory()
    task = memory.add_task("prompt")
    memory.next_task()
    memory.fail_task(task, "the call timed out")
    assert memory.next_task().attempt == 2
    memory.refusing = True
    assert memory.complete_task(task, "not JSON") is False
    assert memory.tasks[0].state == "failed"
    assert memory.next_task() is None


def test_a_released_or_recovered_task_counts_no_attempt():
    memory = FakeMemory()
    task = memory.add_task("prompt")
    memory.next_task()
    memory.release_task(task, "the provider is unavailable")
    memory.next_task()
    assert memory.recover_tasks() == 1
    assert memory.next_task().attempt == 1


def test_an_answer_to_a_task_not_running_is_refused():
    memory = FakeMemory()
    task = memory.add_task("prompt")
    with pytest.raises(TaskNotRunning):
        memory.complete_task(task, "{}")


def test_the_fake_provider_answers_from_its_scripts_in_order():
    provider = FakeProvider(
        replies=[Reply("Hello, Ana."), Unavailable("not signed in")],
        answers=[Answer("{}", {"output_tokens": 1}),
                 CallFailed("the call timed out")])
    submission = Submission("s-1", "# The profile of Lark", "Hi.")
    assert provider.submit(submission) == Reply("Hello, Ana.")
    with pytest.raises(Unavailable):
        provider.submit(submission)
    with pytest.raises(LookupError):
        provider.submit(submission)
    assert provider.background("prompt", {"type": "object"}) == \
        Answer("{}", {"output_tokens": 1})
    with pytest.raises(CallFailed):
        provider.background("prompt", {})
    assert provider.submissions == [submission] * 3
    assert provider.calls == [("prompt", {"type": "object"}), ("prompt", {})]


def test_the_fake_secret_store_gives_its_key_and_never_shows_it():
    store = FakeSecretStore()
    key = store.read_memory_key()
    assert store.read_memory_key() == key
    assert store.reads == 2
    assert len(key.value) == 64
    assert key.value not in repr(key)


def test_the_fake_usage_store_keeps_the_last_saved_and_fails_when_told_to():
    first, later = (Usage(604800, used, AT) for used in (0.1, 0.2))
    store = FakeUsageStore()
    assert store.read() is None
    store.save(first)
    store.save(later)
    assert (store.read(), store.reads) == (later, 2)
    store.failing = UsageUnavailable("a usage's file", reason="unreadable")
    for call in (store.read, lambda: store.save(first)):
        with pytest.raises(UsageUnavailable):
            call()
    assert store.usage == later
