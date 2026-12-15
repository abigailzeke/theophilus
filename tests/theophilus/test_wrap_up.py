"""Wrap-up against the fake memory: it requests the session's wrap-up by
begin_consolidation, and does nothing else (docs/theophilus.md, 5.3 and
6.2.3, steps 69 and 70)."""

from datetime import datetime, timedelta, timezone

import pytest

from fakes import CONSOLIDATION_PROMPT, FakeMemory
from theophilus.ports.memory import (
    MemoryUnavailable,
    Message,
    Parties,
    SessionClosed,
)
from theophilus.use_cases.wrap_up import wrap_up

AT = datetime(2026, 12, 10, 9, 30, tzinfo=timezone(timedelta(hours=8)))


class Logged:
    """The memory given, with every call of an operation logged by its
    name and its arguments."""

    def __init__(self, memory):
        self.memory = memory
        self.log = []

    def __getattr__(self, name):
        operation = getattr(self.memory, name)

        def logged(*arguments, **keywords):
            self.log.append((name, *arguments, *keywords.values()))
            return operation(*arguments, **keywords)
        return logged


def test_it_requests_the_sessions_wrap_up_and_nothing_else():
    fake = FakeMemory()
    fake.set_parties(Parties("Lark", "Ana Lima"))
    fake.record_message(Message("s-1", AT, "user", "Book the train."))
    memory = Logged(fake)
    assert wrap_up("s-1", memory=memory) is None
    assert memory.log == [("begin_consolidation", "s-1")]
    [task] = fake.tasks
    assert task.consolidation and task.state == "pending"
    assert task.prompt.startswith(CONSOLIDATION_PROMPT)
    assert "Book the train." in task.prompt
    assert fake.rollups == [] and fake.contexts == []


def test_the_session_wrapped_up_takes_no_more_messages():
    memory = FakeMemory()
    memory.record_message(Message("s-1", AT, "user", "Book the train."))
    wrap_up("s-1", memory=memory)
    assert memory.open_session() is None
    with pytest.raises(SessionClosed):
        memory.record_message(Message("s-1", AT, "user", "And a hotel."))


def test_a_session_with_no_message_stays_open_as_the_memory_has_it():
    memory = FakeMemory()
    wrap_up("s-9", memory=memory)
    assert memory.wrap_ups == ["s-9"] and memory.tasks == []
    memory.record_message(Message("s-9", AT, "user", "Good morning."))
    assert memory.open_session() == "s-9"


def test_a_memory_unavailable_is_raised_as_it_is():
    memory = FakeMemory()
    memory.close()
    with pytest.raises(MemoryUnavailable):
        wrap_up("s-1", memory=memory)
