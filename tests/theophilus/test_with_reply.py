"""Which messages of the user's have a reply, by the memory's record alone
(theophilus.conversation.with_reply): the message recorded next after one is
its reply, or another of the user's where it failed, was stopped or was cut
off, whatever the clock said of either. Against the fake memory and a real
one, a read at a time."""

import secrets
from datetime import datetime, timedelta, timezone

import pytest

from fakes import FakeMemory, FakeSecretStore
from theophilus import conversation
from theophilus.adapters.outbound.mind_palace import MindPalaceMemory
from theophilus.conversation import with_reply
from theophilus.ports.memory import Message
from theophilus.ports.secret_store import MemoryKey

AT = datetime(2026, 12, 25, 9, 30, tzinfo=timezone(timedelta(hours=8)))

# A conversation in the order it was recorded: a message of the user's by its
# conversation ID, and the agent's by what it is.
REPLY, FIRST_WORDS = "a reply", "first_words"
SAID = [FIRST_WORDS, "m-1", REPLY, "m-2", "m-3", REPLY, "m-4", REPLY, "m-5"]


def record(memory, said, session="s-1", minutes=None):
    """Record a conversation, a message a minute, or each at its own of
    minutes, in a session."""
    if minutes is None:
        minutes = range(len(memory.read_messages(1000)), 1000)
    for minute, each in zip(minutes, said):
        memory.record_message(Message(
            session, AT + timedelta(minutes=minute),
            "agent" if each in (REPLY, FIRST_WORDS) else "user", each,
            None if each == REPLY else each,
            each if each == FIRST_WORDS else None))


@pytest.fixture(params=["fake", "real"])
def memory(request, tmp_path):
    made = FakeMemory() if request.param == "fake" else MindPalaceMemory(
        tmp_path / "memory", FakeSecretStore(MemoryKey(secrets.token_hex(32))))
    yield made
    made.close()


@pytest.mark.parametrize("read", [1000, 2, 3], ids=lambda n: f"{n} a read")
def test_a_message_has_a_reply_where_the_agents_comes_next(memory, read,
                                                           monkeypatch):
    monkeypatch.setattr(conversation, "READ_LIMIT", read)
    record(memory, SAID)
    ids = {"m-1", "m-2", "m-3", "m-4", "m-5"}
    assert with_reply(memory, ids) == {"m-1", "m-3", "m-4"}
    for id in ids:
        assert with_reply(memory, {id}) == {id} - {"m-2", "m-5"}


@pytest.mark.parametrize("read", [1000, 3], ids=lambda n: f"{n} a read")
@pytest.mark.parametrize("minutes", [
    # The clock is set back before m-1's reply, so it sorts before m-1; and
    # by more than the whole conversation.
    [0, 1, 2, -8, -7, -6, -5, -4], [0, 1, 2, -9999, -7, -6, -5, -4],
    # It is fast for that reply alone, so m-2, and all after it, sort before
    # it; and then set right, and back again.
    [0, 1, 2, 60, 3, 4, 5, 6], [0, 1, 2, 60, 3, 90, 4, -5],
    # It stands still.
    [0] * 8], ids=["back", "far back", "forward and right", "each way",
                   "still"])
def test_the_next_message_is_the_one_recorded_next_whatever_the_clock_said(
        memory, minutes, read, monkeypatch):
    monkeypatch.setattr(conversation, "READ_LIMIT", read)
    record(memory, [FIRST_WORDS, "m-0", "m-1", REPLY, "m-2", "m-3", REPLY,
                    "m-4"], minutes=minutes)
    ids = {"m-0", "m-1", "m-2", "m-3", "m-4"}
    assert with_reply(memory, ids) == {"m-1", "m-3"}
    for id in ids:
        assert with_reply(memory, {id}) == {id} & {"m-1", "m-3"}


def test_a_message_of_the_agents_that_no_message_asked_for_is_no_reply(
        memory):
    record(memory, ["m-1", FIRST_WORDS])
    assert with_reply(memory, {"m-1"}) == set()


def test_a_wrap_up_after_a_message_changes_nothing_of_it(memory):
    record(memory, ["m-1", REPLY, "m-2"])
    memory.begin_consolidation("s-1")
    assert with_reply(memory, {"m-1", "m-2"}) == {"m-1"}
    # A reply whose session was closed meanwhile is in the next.
    record(memory, [REPLY], "s-2")
    assert with_reply(memory, {"m-1", "m-2"}) == {"m-1", "m-2"}


def test_one_that_the_memory_does_not_hold_has_none(memory):
    assert with_reply(memory, {"m-1"}) == set()
    record(memory, SAID)
    assert with_reply(memory, {"m-9", "m-4"}) == {"m-4"}


def test_no_more_is_read_than_it_takes(monkeypatch):
    monkeypatch.setattr(conversation, "READ_LIMIT", 4)
    memory, reads = FakeMemory(), []
    record(memory, SAID)
    read = memory.read_messages
    memory.read_messages = lambda *given, **named: \
        reads.append(1) or read(*given, **named)
    assert with_reply(memory, {"m-4"}) == {"m-4"}
    assert len(reads) == 1
