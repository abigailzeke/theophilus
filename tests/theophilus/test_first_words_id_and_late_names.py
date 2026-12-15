"""The agent's first words: the conversation ID that is theirs, and a name
confirmed again while they are being written.

- The conversation ID "first_words" is the first words' own, and a message
  of the user's that carries it is refused for its form before any port is
  called.
- A name confirmed again while the first words are being written is taken,
  and the words recorded greet the user with the names as they were before
  it: the conversation then opens with an agent's name the user has just
  replaced."""

from datetime import datetime, timedelta, timezone

import pytest

from fakes import FakeMemory, FakeProvider
from test_api_server_first_words import (  # noqa: F401  (the fixture)
    ANSWER,
    FIRST,
    Gate,
    made,
)
from theophilus.ports.memory import Parties
from theophilus.ports.provider import Reply
from theophilus.use_cases.chat_turn import MessageRefused, chat_turn
from theophilus.use_cases.first_words import FIRST_WORDS

AT = datetime(2026, 12, 12, 18, 5, tzinfo=timezone(timedelta(hours=8)))
LARK_AND_ANA = Parties("Lark", "Ana Lima")


# The conversation ID "first_words" is reserved.


def test_a_users_message_with_the_first_words_id_is_refused_by_the_chat_turn():
    memory = FakeMemory()
    provider = FakeProvider([Reply("Hello, Ana Lima.")])
    with pytest.raises(MessageRefused):
        chat_turn("Hello?", FIRST_WORDS, memory=memory, provider=provider,
                  names=lambda: LARK_AND_ANA, new_session=lambda: "s-1",
                  clock=lambda: AT)
    assert memory.messages == []
    assert provider.submissions == []


def test_a_users_message_with_the_first_words_id_is_refused_and_they_still_run(
        made):
    world = made(ANSWER, FIRST)
    status, answer = world.request("POST", "/api/messages",
                                   {"id": FIRST_WORDS, "text": "Hello?"})
    assert status == 400
    assert answer["error"] == "message_refused"
    assert world.memory.messages == []
    # The first words are still due, and are written.
    world.provider.steps = [FIRST]
    assert world.messages()["first_words"] is True
    assert world.ended()
    assert [(message.sender, message.job)
            for message in world.memory.messages] == \
        [("agent", FIRST_WORDS)]


# A name confirmed again while the first words are being written.


def test_the_words_recorded_greet_by_the_names_as_they_stand(made):
    gate = Gate()
    world = made(gate, FIRST, names=None)
    assert world.names()[0] == 200
    assert gate.waiting.wait(10)
    # A second phone, still on the names screen, confirms another agent's
    # name a moment later.
    status, _ = world.names(agent="Quill")
    gate.open()
    assert world.ended()
    if status != 200:
        return  # refused while the words are written: one way it holds
    assert world.saved.names == Parties("Quill", "Ana Lima")
    recorded = [message for message in world.memory.messages
                if message.job == FIRST_WORDS]
    if not recorded:
        return  # dropped, to be written again: the other way it holds
    # The words recorded came from the last instruction submitted, which
    # must name the agent as it is now named.
    words = [each for each in world.provider.submissions
             if each.tools is False]
    assert "Quill" in words[-1].text and "Lark" not in words[-1].text
