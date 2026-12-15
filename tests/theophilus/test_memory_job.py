"""A message's job through the Memory port: one body of tests, run twice,
against the fake memory and against the adapter for Mind Palace over a real
memory, as test_memory_contract.py runs the rest of the port's contract. A
job is recorded with the agent's message and read back with it, takes part
in recording a message once, and is refused on a user's message and in a
form the memory does not take (docs/mind-palace.md, 8.1)."""

from datetime import timedelta

import pytest

from test_memory_contract import AT, memory, subject  # noqa: F401
from theophilus.ports.memory import ConversationIdTaken, Message

JOB = "first_words"
WORDS = "Good evening, Ana. I am Lark. How would you like me to be?"


def first(text=WORDS, job=JOB, conversation_id=JOB, session="s-1",
          sender="agent"):
    return Message(session, AT, sender, text, conversation_id, job)


def test_a_job_is_recorded_with_the_agents_message_and_read_back(memory):
    recorded = memory.record_message(first())
    assert recorded.created is True
    assert recorded.message.job == JOB
    assert memory.read_messages() == (first(),)


def test_a_message_with_no_job_is_read_back_with_none(memory):
    reply = Message("s-1", AT, "agent", "The 08:12 is booked.")
    memory.record_message(reply)
    assert memory.read_messages()[0].job is None


def test_the_same_message_with_its_job_is_recorded_once(memory):
    memory.record_message(first())
    again = memory.record_message(first(session="s-2"))
    assert again.created is False
    assert again.message == first()
    assert memory.read_messages() == (first(),)


@pytest.mark.parametrize("other", [
    first(text="Hello, Ana."),
    first(job=None),
    first(job="another_job"),
], ids=["another text", "no job", "another job"])
def test_the_same_conversation_id_with_another_text_or_job_is_refused(
        memory, other):
    memory.record_message(first())
    with pytest.raises(ConversationIdTaken):
        memory.record_message(other)
    assert memory.read_messages() == (first(),)


def test_two_messages_of_one_job_in_two_sessions_are_held_once(memory):
    memory.record_message(first(session="s-1"))
    with pytest.raises(ConversationIdTaken):
        memory.record_message(first(text="Hello, Ana. I am Lark.",
                                    session="s-2"))
    assert [message.session for message in memory.read_messages()] == ["s-1"]
    assert memory.open_session() == "s-1"


@pytest.mark.parametrize("message", [
    first(sender="user"),
    first(job=""),
    first(job="   "),
    first(job="j" * 201),
    first(job="first\x00words"),
    first(job="\ud800"),
], ids=["on a user's message", "empty", "white space", "too long", "NUL",
        "half a pair"])
def test_a_job_the_memory_refuses_is_a_value_error(memory, message):
    with pytest.raises(ValueError):
        memory.record_message(message)
    assert memory.read_messages() == ()


def test_a_job_of_two_hundred_characters_is_taken(memory):
    memory.record_message(first(job="j" * 200, conversation_id="m-1"))
    assert memory.read_messages()[0].job == "j" * 200


def test_a_job_that_is_not_a_string_is_a_type_error(memory):
    with pytest.raises(TypeError):
        memory.record_message(first(job=7))


def test_the_job_of_each_message_is_read_back_in_order(memory):
    memory.record_message(first())
    later = Message("s-1", AT + timedelta(seconds=5), "user", "Calm, please.",
                    "m-1")
    memory.record_message(later)
    assert [message.job for message in memory.read_messages()] == [None, JOB]
