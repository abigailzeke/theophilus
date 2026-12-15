"""Carried. read_messages: the conversation's messages across every
session, newest first by the instant each names, a page at a time after
the message a conversation ID names, with those recorded with no
conversation ID among them."""

from datetime import datetime, timedelta, timezone

import pytest

from mindpalace import Message, MindPalaceError, NotFoundError

LONDON, SINGAPORE = timezone(timedelta(0)), timezone(timedelta(hours=8))

# (session, time, sender, text, job, conversation ID), in the order of the
# conversation. The fourth message's text sorts before the third's, and its
# instant after it; the fifth and sixth share an instant.
CONVERSATION = (
    ("s-1", datetime(2026, 12, 4, 9, 0, tzinfo=SINGAPORE), "user",
     "Good morning.", None, "m-1"),
    ("s-1", datetime(2026, 12, 4, 9, 1, tzinfo=SINGAPORE), "agent",
     "Good morning, Ana.", None, None),
    ("s-1", datetime(2026, 12, 4, 10, 0, tzinfo=SINGAPORE), "agent",
     "Time for the bus.", "bus-reminder", "m-3"),
    ("s-2", datetime(2026, 12, 4, 3, 0, tzinfo=LONDON), "user",
     "Landed in London.", None, "m-4"),
    ("s-2", datetime(2026, 12, 4, 3, 5, tzinfo=LONDON), "user",
     "Two things at once.", None, "m-5"),
    ("s-2", datetime(2026, 12, 4, 3, 5, tzinfo=LONDON), "agent",
     "Welcome back.", None, "m-6"),
)


@pytest.fixture
def conversation(palace):
    for session, time, sender, text, job, conversation_id in CONVERSATION:
        palace.record_message(session, time, sender, text, job=job,
                              conversation_id=conversation_id)
    return palace


def texts(messages):
    return [message.text for message in messages]


NEWEST_FIRST = ["Welcome back.", "Two things at once.", "Landed in London.",
                "Time for the bus.", "Good morning, Ana.", "Good morning."]


def test_the_messages_of_every_session_come_newest_first(conversation):
    assert texts(conversation.read_messages()) == NEWEST_FIRST


def test_each_message_comes_whole(conversation):
    newest, *_, bus, _, first = conversation.read_messages()
    assert first == Message(1, "m-1", "s-1", CONVERSATION[0][1], "user",
                            "Good morning.", None)
    assert bus == Message(3, "m-3", "s-1", CONVERSATION[2][1], "agent",
                          "Time for the bus.", "bus-reminder")
    # The local clock it was recorded with is kept.
    assert first.time.utcoffset() == timedelta(hours=8)
    assert newest.time.utcoffset() == timedelta(0)
    assert isinstance(newest, Message)


def test_a_message_with_no_conversation_id_is_returned(conversation):
    [unnamed] = [message for message in conversation.read_messages()
                 if message.conversation_id is None]
    assert (unnamed.id, unnamed.text) == (2, "Good morning, Ana.")


@pytest.mark.parametrize("before, expected", [
    ("m-6", NEWEST_FIRST[1:]),
    ("m-5", NEWEST_FIRST[2:]),
    ("m-4", NEWEST_FIRST[3:]),
    ("m-3", NEWEST_FIRST[4:]),
    ("m-1", []),
])
def test_before_gives_the_messages_older_than_it(
        conversation, before, expected):
    assert texts(conversation.read_messages(before=before)) == expected


def test_pages_cover_the_conversation_once_in_order(conversation):
    seen, before = [], None
    while page := conversation.read_messages(before=before, limit=2):
        assert len(page) <= 2
        seen += page
        # A message with no conversation ID cannot mark a page; the
        # client takes the oldest that has one.
        before = [message for message in page
                  if message.conversation_id is not None][-1].conversation_id
        if page[-1].conversation_id is None:
            seen.pop()
    assert texts(seen) == NEWEST_FIRST


def test_the_limit_counts_the_newest(conversation):
    assert texts(conversation.read_messages(limit=1)) == NEWEST_FIRST[:1]
    assert texts(conversation.read_messages(before="m-6", limit=3)) == \
        NEWEST_FIRST[1:4]
    assert len(conversation.read_messages(limit=1000)) == 6


def test_an_empty_conversation_has_no_messages(palace):
    assert palace.read_messages() == []


def test_an_unknown_before_is_not_found(conversation):
    with pytest.raises(NotFoundError, match="'m-99'") as raised:
        conversation.read_messages(before="m-99")
    assert isinstance(raised.value, KeyError)
    assert isinstance(raised.value, MindPalaceError)


@pytest.mark.parametrize("arguments, error", [
    ({"before": 6}, TypeError),
    ({"before": ""}, ValueError),
    ({"before": "m\x00"}, ValueError),
    ({"before": "m" * 201}, ValueError),
    ({"limit": 0}, ValueError),
    ({"limit": 1001}, ValueError),
    ({"limit": True}, TypeError),
    ({"limit": 2.0}, TypeError),
    ({"limit": "5"}, TypeError),
])
def test_arguments_of_another_form_are_refused(conversation, arguments,
                                               error):
    with pytest.raises(error):
        conversation.read_messages(**arguments)
