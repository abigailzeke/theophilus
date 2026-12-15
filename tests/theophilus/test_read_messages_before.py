"""The Memory port's read_messages with before, the page after an earlier
one, which the API server's pages of earlier messages rest on: one body of
tests, run against the fake memory and against the adapter for Mind Palace
over a real memory (docs/mind-palace.md, 5.2)."""

from datetime import datetime, timedelta, timezone

import pytest

from fakes import FakeMemory
from test_failed_consolidations import real
from theophilus.ports.memory import Message

AT = datetime(2026, 12, 10, 9, 30, tzinfo=timezone(timedelta(hours=8)))


@pytest.fixture(params=["fake", "mind palace"])
def memory(request, tmp_path):
    made = FakeMemory() if request.param == "fake" else \
        real(tmp_path / "memory")
    yield made
    made.close()


def recorded(memory, said):
    """Records each (session, minute, sender, conversation ID), with a text
    of its own, and gives the texts, oldest first."""
    texts = []
    for number, (session, minute, sender, ident) in enumerate(said):
        text = f"message {number}"
        memory.record_message(Message(session, AT + timedelta(minutes=minute),
                                      sender, text, ident))
        texts.append(text)
    return texts


def texts(messages):
    return [message.text for message in messages]


def test_before_gives_only_the_older_newest_first(memory):
    said = recorded(memory, [("s-1", 0, "user", "m-0"),
                             ("s-1", 1, "agent", None),
                             ("s-1", 2, "user", "m-2"),
                             ("s-1", 3, "agent", None),
                             ("s-2", 60, "user", "m-4")])
    assert texts(memory.read_messages(10, before="m-2")) == \
        [said[1], said[0]]
    assert texts(memory.read_messages(1, before="m-4")) == [said[3]]
    assert memory.read_messages(10, before="m-0") == ()


def test_messages_of_one_time_are_told_apart_by_the_order_recorded(memory):
    said = recorded(memory, [("s-1", 0, "user", "m-0"),
                             ("s-1", 0, "agent", None),
                             ("s-1", 0, "user", "m-2"),
                             ("s-1", 0, "agent", None)])
    assert texts(memory.read_messages(10)) == list(reversed(said))
    assert texts(memory.read_messages(10, before="m-2")) == \
        [said[1], said[0]]


def test_a_conversation_id_no_message_holds_is_a_key_error(memory):
    recorded(memory, [("s-1", 0, "user", "m-0")])
    with pytest.raises(KeyError) as raised:
        memory.read_messages(10, before="m-9")
    # The port's own, and none of Mind Palace's types.
    assert type(raised.value) is KeyError


@pytest.mark.parametrize("before", ["", "m" * 201, "m-\x00"])
def test_a_before_not_of_a_conversation_ids_form_is_refused(memory, before):
    recorded(memory, [("s-1", 0, "user", "m-0")])
    with pytest.raises(ValueError):
        memory.read_messages(10, before=before)
