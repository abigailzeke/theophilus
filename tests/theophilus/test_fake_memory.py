"""The fake memory, beyond the port's contract: what a test arranges in it,
the entities, the context and the rows, behaves as the memory's own would,
and what it keeps for a test to read is what it was given."""

from datetime import datetime, timedelta, timezone

import pytest

from fakes import NOT_NAMED, FakeMemory
from theophilus.ports.memory import (
    ContextPart,
    Message,
    NameTaken,
    Parties,
    Row,
    Search,
    SearchRefused,
    SessionContext,
)

AT = datetime(2026, 12, 10, 9, 30, tzinfo=timezone(timedelta(hours=8)))

PROFILE = SessionContext((ContextPart("the user's profile", "stable",
                                      "# The profile of Ana Lima"),))
EMPTY = SessionContext(())


def test_a_sessions_context_is_the_one_arranged_at_its_first_call():
    memory = FakeMemory(context=PROFILE)
    assert memory.build_context("s-1") == PROFILE
    memory.context = EMPTY
    assert memory.build_context("s-1") == PROFILE
    assert memory.build_context("s-2") == EMPTY
    assert memory.contexts == ["s-1", "s-1", "s-2"]


def test_a_party_named_first_takes_the_entity_that_holds_its_name():
    memory = FakeMemory(entities=["Ana Lima", "Nina Moreau"])
    memory.set_parties(Parties("Lark", "ana lima"))
    assert memory.entities == ["Nina Moreau"]
    with pytest.raises(NameTaken):
        memory.set_parties(Parties("Lark", "Nina Moreau"))
    assert memory.parties == Parties("Lark", "ana lima")


def test_a_search_may_go_on_from_a_row_arranged():
    rows = [Row("event:1", "event", AT, "Ana Lima booked a flight to Pisa."),
            Row("more:31", "more", None, "There are more rows.")]
    memory = FakeMemory(rows=rows)
    assert memory.retrieve(Search(words="Pisa", before="more:31")) == \
        tuple(rows)
    assert memory.retrieve(Search(of="event:1")) == tuple(rows)
    assert memory.retrieve(Search(entity="Ana Lima",
                                  before="event:1")) == tuple(rows)
    with pytest.raises(SearchRefused):
        memory.retrieve(Search(words="Pisa", before="more:32"))
    with pytest.raises(SearchRefused):
        memory.retrieve(Search(words="Pisa", before="event:1"))


def test_a_wrap_ups_task_comes_before_any_other():
    memory = FakeMemory()
    memory.set_parties(Parties("Lark", "Ana Lima"))
    earlier = memory.add_task("a rollup")
    memory.record_message(Message("s-1", AT, "user", "Good morning."))
    memory.begin_consolidation("s-1")
    task = memory.next_task()
    assert task.id != earlier
    assert "Good morning." in task.prompt


def test_a_wrap_ups_task_taken_before_the_parties_are_named_fails():
    memory = FakeMemory()
    memory.record_message(Message("s-1", AT, "user", "Good morning."))
    memory.begin_consolidation("s-1")
    assert memory.next_task() is None
    [queued] = memory.tasks
    assert (queued.state, queued.attempts, queued.errors) == \
        ("failed", 0, [NOT_NAMED])


def test_a_message_is_kept_as_given_and_read_as_the_memory_keeps_it():
    sent = Message("s-1", AT.replace(microsecond=123456), "user",
                   "Good morning.")
    memory = FakeMemory()
    memory.record_message(sent)
    assert memory.messages == [sent]
    assert memory.read_messages()[0].time.microsecond == 123000


def test_each_usage_given_with_an_answer_or_a_failure_is_kept():
    memory = FakeMemory()
    task = memory.add_task("prompt")
    memory.next_task()
    memory.fail_task(task, "the call timed out", {"output_tokens": 3})
    memory.next_task()
    memory.fail_task(task, "the call timed out")
    assert memory.tasks[0].usages == [{"output_tokens": 3}, None]
    assert memory.tasks[0].errors == ["the call timed out"] * 2
