"""The log of First words: its wrapper records that it began and how it
ended, and ties every entry of its run, the calls across the ports among
them, to the conversation ID of the agent's first words; nothing of the
instruction or of the words reaches an entry (docs/theophilus.md, 8.2)."""

from datetime import datetime, timedelta, timezone
from functools import partial

import pytest

from fakes import FakeLog, FakeMemory, FakeProvider
from theophilus.ports.log import COMPONENTS
from theophilus.ports.memory import Parties
from theophilus.ports.provider import CallFailed, Reply, Unavailable
from theophilus.recording import Recorder
from theophilus.use_cases.first_words import (
    FIRST_WORDS,
    NothingSaid,
    first_words,
    instruction_for,
)

AT = datetime(2026, 12, 12, 18, 5, tzinfo=timezone(timedelta(hours=8)))
LARK_AND_ANA = Parties("Lark", "Ana Lima")
WORDS = "Good evening, Ana Lima. I am Lark. How would you like me to be?"


def wrapped(log, replies, names=LARK_AND_ANA, memory=None):
    recorder = Recorder(log, clock=lambda: AT)
    memory = memory or FakeMemory()
    return recorder.first_words(partial(
        first_words,
        memory=recorder.proxy(memory, "first_words", "memory"),
        provider=recorder.proxy(FakeProvider(replies), "first_words",
                                "provider"),
        names=lambda: names, new_session=lambda: "s-1",
        clock=lambda: AT)), memory


def test_first_words_is_a_part_of_the_log():
    assert "first_words" in COMPONENTS


def test_its_run_is_recorded_from_began_to_ended_with_its_words_recorded():
    log = FakeLog()
    run, _ = wrapped(log, [Reply(WORDS, 9000, 200000)])
    assert run() is not None
    assert log.names() == [
        ("first_words", "began"), ("first_words", "memory.read_messages"),
        ("first_words", "memory.build_context"),
        ("first_words", "provider.submit"),
        ("first_words", "memory.record_message"), ("first_words", "ended")]
    [ended] = log.named("first_words", "ended")
    assert (ended.level, ended.outcome, ended.fields["created"]) == \
        ("info", "ok", True)
    assert ended.duration_ms is not None


def test_every_entry_of_its_run_is_tied_to_the_first_words_message():
    log = FakeLog()
    run, _ = wrapped(log, [Reply(WORDS, 9000, 200000)])
    run()
    assert {entry.message_id for entry in log.entries} == {FIRST_WORDS}
    # Each entry from the context's build on knows its session.
    assert [entry.session for entry in log.entries][2:] == ["s-1"] * 4


def test_nothing_of_the_instruction_or_the_words_reaches_an_entry():
    log = FakeLog()
    run, _ = wrapped(log, [Reply(WORDS, 9000, 200000)])
    run()
    instruction = instruction_for(LARK_AND_ANA, AT)
    for entry in log.entries:
        for value in entry.fields.values():
            if isinstance(value, str):
                assert value not in (WORDS, instruction)
                assert "Ana Lima" not in value and "Lark" not in value


def test_with_nothing_to_say_its_end_records_nothing_created():
    log = FakeLog()
    run, _ = wrapped(log, [], names=None)
    assert run() is None
    [ended] = log.named("first_words", "ended")
    assert (ended.level, ended.outcome, ended.fields["created"]) == \
        ("debug", "ok", False)


@pytest.mark.parametrize("error, level", [
    (Unavailable("not started", reason="not_started"), "warning"),
    (Reply("  "), "warning"),
    (CallFailed("failed", reason="failed"), "error"),
], ids=["unavailable", "nothing said", "call failed"])
def test_a_failure_is_recorded_by_its_class_and_raised(error, level):
    log = FakeLog()
    run, memory = wrapped(log, [error])
    raised = NothingSaid if isinstance(error, Reply) else type(error)
    with pytest.raises(raised):
        run()
    [ended] = log.named("first_words", "ended")
    assert (ended.level, ended.outcome) == (level, raised.__name__)
    assert ended.message_id == FIRST_WORDS
    assert memory.messages == []


def test_its_message_is_no_longer_the_one_being_answered_once_it_ends():
    log = FakeLog()
    recorder = Recorder(log, clock=lambda: AT)
    run = recorder.first_words(lambda: None)
    run()
    assert recorder._held("current") is None
