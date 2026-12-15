"""The conversation ID through the Memory port: one body of tests, run twice,
against the fake memory and against the adapter for Mind Palace over a real
memory, in a temporary directory, with a key made for the test. A message
sent twice is recorded once, and record_message gives back what the memory
holds (docs/mind-palace.md, 8.1)."""

import secrets
from datetime import datetime, timedelta, timezone

import pytest

from fakes import FakeMemory, FakeSecretStore
from theophilus.adapters.outbound.mind_palace import MindPalaceMemory
from theophilus.ports.memory import (
    ConversationIdTaken,
    Message,
    Recorded,
    SessionClosed,
)
from theophilus.ports.secret_store import MemoryKey

AT = datetime(2026, 12, 10, 9, 30, 0, 123456,
              tzinfo=timezone(timedelta(hours=8)))
KEPT = AT.replace(microsecond=123000)
LATER = AT + timedelta(minutes=5)


@pytest.fixture(params=["fake", "mind palace"])
def memory(request, tmp_path):
    made = FakeMemory() if request.param == "fake" else MindPalaceMemory(
        tmp_path / "memory", FakeSecretStore(MemoryKey(secrets.token_hex(32))))
    yield made
    made.close()


def said(session, text, conversation_id, sender="user", time=AT):
    return Message(session, time, sender, text, conversation_id)


def test_a_message_recorded_is_given_back_as_the_memory_holds_it(memory):
    recorded = memory.record_message(said("s-1", "Good morning.", "m-1"))
    assert recorded == Recorded(Message("s-1", KEPT, "user", "Good morning.",
                                        "m-1"), created=True)
    assert memory.read_messages() == (recorded.message,)


def test_a_message_with_no_conversation_id_is_recorded_each_time(memory):
    first = memory.record_message(said("s-1", "Good morning.", None))
    second = memory.record_message(said("s-1", "Good morning.", None))
    assert first.created and second.created
    assert first.message.conversation_id is None
    assert len(memory.read_messages()) == 2


def test_a_message_sent_twice_is_recorded_once(memory):
    first = memory.record_message(said("s-1", "Good morning.", "m-1"))
    again = memory.record_message(
        said("s-2", "Good morning.", "m-1", time=LATER))
    assert again == Recorded(first.message, created=False)
    assert again.message.session == "s-1" and again.message.time == KEPT
    assert memory.read_messages() == (first.message,)


def test_a_message_sent_twice_comes_back_even_from_a_closed_session(memory):
    first = memory.record_message(said("s-1", "Good morning.", "m-1"))
    memory.begin_consolidation("s-1")
    again = memory.record_message(said("s-1", "Good morning.", "m-1"))
    assert again == Recorded(first.message, created=False)


@pytest.mark.parametrize("sender, text", [
    ("user", "Good evening."), ("agent", "Good morning.")],
    ids=["another text", "another sender"])
def test_a_conversation_id_another_message_holds_is_refused(memory, sender,
                                                             text):
    memory.record_message(said("s-1", "Good morning.", "m-1"))
    with pytest.raises(ConversationIdTaken):
        memory.record_message(said("s-1", text, "m-1", sender))
    assert len(memory.read_messages()) == 1


def test_a_held_conversation_id_is_taken_even_in_a_closed_session(memory):
    memory.record_message(said("s-1", "Good morning.", "m-1"))
    memory.begin_consolidation("s-1")
    with pytest.raises(ConversationIdTaken):
        memory.record_message(said("s-1", "Good evening.", "m-1"))


@pytest.mark.parametrize("conversation_id", [None, "m-2"],
                         ids=["no conversation id", "a new one"])
def test_a_closed_session_refuses_a_new_message_as_closed(memory,
                                                          conversation_id):
    memory.record_message(said("s-1", "Good morning.", "m-1"))
    memory.begin_consolidation("s-1")
    with pytest.raises(SessionClosed) as refused:
        memory.record_message(said("s-1", "One more thing.",
                                   conversation_id))
    assert not isinstance(refused.value, ConversationIdTaken)


def test_the_two_refusals_are_two_kinds():
    assert not issubclass(ConversationIdTaken, SessionClosed)
    assert not issubclass(SessionClosed, ConversationIdTaken)


def test_each_message_read_carries_its_conversation_id(memory):
    memory.record_message(said("s-1", "Good morning.", "m-1"))
    memory.record_message(said("s-1", "Good morning, Ana.", None, "agent",
                               LATER))
    assert [message.conversation_id
            for message in memory.read_messages()] == [None, "m-1"]


@pytest.mark.parametrize("conversation_id, error", [
    ("", ValueError), ("m" * 201, ValueError), ("m-\x001", ValueError),
    ("m-\ud800", ValueError), (7, TypeError)],
    ids=["empty", "too long", "nul", "half a pair", "not a string"])
def test_a_conversation_id_the_memory_refuses(memory, conversation_id,
                                              error):
    with pytest.raises(error):
        memory.record_message(said("s-1", "Good morning.", conversation_id))
    assert memory.read_messages() == ()


def test_a_conversation_id_of_200_characters_is_taken(memory):
    assert memory.record_message(
        said("s-1", "Good morning.", "m" * 200)).created
