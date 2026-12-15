"""Kinds of task of the tests' own, and what queues a task for them.

No public operation queues a task of a kind of the tests' own, so a test
queues its first task through a second store opened on the palace's
directory, with the queue's own function, as logic does; the palace then
takes it through the door. Every task after the first is queued by a
kind, as the memory's own kinds queue theirs."""

from datetime import datetime, timedelta, timezone

import pytest

from mindpalace.errors import StorageError
from mindpalace.logic import kinds as registry
from mindpalace.logic import tasks
from mindpalace.logic.names import name_key
from mindpalace.store import open_store

CET = timezone(timedelta(hours=1))

NOW = datetime(2026, 12, 10, 23, 0, tzinfo=CET)

NAMING_SCHEMA = {
    "type": "object",
    "properties": {"name": {"type": "string", "minLength": 1}},
    "required": ["name"],
    "additionalProperties": False,
}


def naming_prompt(about):
    return f'Name {about}. Return JSON: {{"name": "..."}}.'


class Naming(tasks.Kind):
    """Asks for a name and stores it as an entity. The tasks its input
    lists under "then" are queued before the entity is written, so that a
    refused entity shows they were rolled back with it."""

    name = "test-naming"

    def build(self, step):
        return naming_prompt(step.input["about"]), NAMING_SCHEMA

    def check(self, step, output):
        if not isinstance(output, dict) or set(output) != {"name"}:
            return ["the output must be an object with one key, name"]
        if not isinstance(output["name"], str) or \
                not output["name"].strip():
            return ["the name must be a string that holds more than white "
                    "space"]
        return []

    def store(self, step, output):
        for follow in step.input.get("then", []):
            step.queue(follow["kind"], follow["input"])
        step.unit.add_entity(output["name"], name_key(output["name"]), (),
                             "", step.id)


class Broken(tasks.Kind):
    """A kind whose own code fails where its input says, after writing an
    entity where it stores. Any other input takes any output."""

    name = "test-broken"

    def build(self, step):
        if step.input == "build":
            raise RuntimeError("no prompt for Ana Lima today")
        if step.input == "build writes":
            step.unit.add_entity("Built", "built", (), "", step.id)
            step.unit.add_entity("Built", "built", (), "", step.id)
        return "Say anything.", {}

    def check(self, step, output):
        if step.input == "check":
            raise RuntimeError("cannot check Ana Lima")
        if step.input == "reasons":
            return "no reasons"
        return []

    def store(self, step, output):
        step.unit.add_entity("Written", "written", (), "", step.id)
        if step.input == "store":
            raise RuntimeError("cannot store Ana Lima")
        if step.input == "statement":
            # An id that is not an int: a statement that cannot run.
            step.unit.task("seven")
        if step.input == "swallowed":
            # A refusal the kind's own code catches and goes on from.
            try:
                step.unit.add_entity("Written", "written", (), "", step.id)
            except Exception:
                pass
        if step.input == "kind error":
            raise tasks.KindError("the entity it needs is gone")
        if step.input == "storage":
            raise StorageError("the database is full")
        if step.input == "unregistered follower":
            step.queue("test-nowhere", {})


class Lazy(tasks.Kind):
    """A kind that finds every task of its own unneeded. Its input names
    what follows: a task, by kind and input; "broken", a follower whose
    code fails; or nothing."""

    name = "test-unneeded"

    def build(self, step):
        follows = step.input.get("then")
        if follows is None:
            raise tasks.Unneeded()
        if follows == "broken":
            def then(step):
                step.unit.add_entity("Followed", "followed", (), "",
                                     step.id)
                raise RuntimeError("cannot follow Ana Lima")
            raise tasks.Unneeded(then)
        raise tasks.Unneeded(
            lambda step: step.queue(follows["kind"], follows["input"]))

    def check(self, step, output):
        return []

    def store(self, step, output):
        pass


class Late(tasks.Kind):
    """A kind whose task a later write overtakes where its input says,
    "build" or "store", after writing an entity where it stores."""

    name = "test-overtaken"

    def build(self, step):
        if step.input == "build":
            raise tasks.Overtaken("a later summary overtook this task")
        return "Summarise the day.", {"type": "object"}

    def check(self, step, output):
        return []

    def store(self, step, output):
        step.unit.add_entity("Stale", "stale", (), "", step.id)
        if step.input == "store":
            raise tasks.Overtaken("a later summary overtook this task")


KINDS = (Naming(), Broken(), Lazy(), Late())


@pytest.fixture
def kinds(monkeypatch):
    """The test kinds, registered for one test in a registry of its own."""
    monkeypatch.setattr(registry, "KINDS", {})
    for kind in KINDS:
        registry.register(kind)
    return registry.KINDS


@pytest.fixture
def queued(palace, key, kinds):
    """The palace with its clock at NOW, and a function that queues a
    task of a test kind and gives its id."""
    palace._clock = lambda: NOW

    def queue(kind, input, consolidation=None):
        with _second_store(palace, key) as unit:
            return tasks.queue(unit, registry.KINDS, kind, input, NOW,
                               consolidation=consolidation)

    return queue


@pytest.fixture
def begun(palace, key):
    """A function that records that a session's consolidation has begun
    and gives its id, through a second store: a consolidation that holds
    no task of its own, for the tasks of the tests' own kinds, which
    begin_consolidation, queuing its first EXTRACT, never makes. The
    session holds a message."""
    def begin(session):
        with _second_store(palace, key) as unit:
            return unit.add_consolidation(session, NOW)

    return begin


def calls_to(monkeypatch, operation):
    """The calls logic makes to one operation of the SQLite adapter's unit,
    each by its arguments, so that a test shows whether logic refused a
    write before the store was asked for it."""
    from mindpalace.store.sqlite import SqliteUnit
    calls = []
    original = getattr(SqliteUnit, operation)

    def counted(self, *args, **kwargs):
        calls.append(args)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(SqliteUnit, operation, counted)
    return calls


class _second_store:
    def __init__(self, palace, key):
        self.store = open_store("sqlite", palace.directory, key)

    def __enter__(self):
        self.writing = self.store.write()
        return self.writing.__enter__()

    def __exit__(self, *exception):
        try:
            return self.writing.__exit__(*exception)
        finally:
            self.store.close()
