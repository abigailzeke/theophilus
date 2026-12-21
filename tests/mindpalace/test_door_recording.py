"""Recording and reading the conversation through the door: what a message
is, the same conversation ID given again, a session whose consolidation
has begun, and a read that writes nothing."""

from datetime import datetime, timedelta, timezone

import pytest
from door_support import calls_to

from mindpalace import MindPalace, Recorded, WriteRefusedError

SGT = timezone(timedelta(hours=8))
NEW_YORK = timezone(timedelta(hours=-5))


def at(hour, minute=0, tz=SGT):
    return datetime(2026, 12, 4, hour, minute, tzinfo=tz)


def everything(palace):
    return [palace._query(f"SELECT * FROM {table}")
            for table in ("messages", "consolidations", "tasks", "settings")]


def test_a_message_is_recorded_with_its_id_session_and_time(palace):
    assert palace.record_message("s-1", at(9), "user", "Good morning.") == \
        Recorded(1, True, "s-1", at(9), "Good morning.", ())
    assert palace.record_message("s-1", at(9, 1), "agent", "Morning.",
                                 job="wake-up", conversation_id="m-2") == \
        Recorded(2, True, "s-1", at(9, 1), "Morning.", ())
    [first, second] = reversed(palace.read_messages())
    assert (second.sender, second.job, second.conversation_id) == (
        "agent", "wake-up", "m-2")
    assert (first.job, first.conversation_id) == (None, None)


def test_a_time_is_kept_to_the_millisecond_with_its_own_offset(palace):
    moment = datetime(2026, 12, 4, 9, 0, 5, 123_456, tzinfo=NEW_YORK)
    recorded = palace.record_message("s-1", moment, "user", "Hello.")
    kept = moment.replace(microsecond=123_000)
    assert recorded.time == kept
    assert recorded.time.utcoffset() == timedelta(hours=-5)
    [message] = palace.read_messages()
    assert (message.time, message.time.utcoffset()) == (
        kept, timedelta(hours=-5))


@pytest.mark.parametrize("text", [
    "Hello.\x00", "  Hello.  ", "Line one.\nLine two.\r\n", "\x00",
    "é" * 5_000])
def test_the_text_is_kept_exactly(palace, text):
    palace.record_message("s-1", at(9), "user", text)
    assert palace.read_messages()[0].text == text


def test_times_are_ordered_by_the_instant_they_name_never_by_their_text(
        palace):
    # 09:30 in Singapore is 01:30 UTC; 21:00 in New York the day before is
    # 02:00 UTC. By text the first is later, by instant the second.
    palace.record_message("s-1", at(9, 30), "user", "Singapore.")
    palace.record_message("s-1", datetime(2026, 12, 3, 21, 0,
                                          tzinfo=NEW_YORK),
                          "user", "New York.")
    assert [m.text for m in palace.read_messages()] == [
        "New York.", "Singapore."]


@pytest.mark.parametrize("arguments, error", [
    ({"session": 7}, TypeError),
    ({"session": ""}, ValueError),
    ({"session": "s" * 201}, ValueError),
    ({"session": "s-\x001"}, ValueError),
    ({"time": "2026-12-04T09:00:00+08:00"}, TypeError),
    ({"time": datetime(2026, 12, 4, 9)}, ValueError),
    ({"time": datetime(2026, 12, 4, 9, tzinfo=timezone(
        timedelta(seconds=30)))}, ValueError),
    ({"sender": "system"}, ValueError),
    ({"sender": "User"}, ValueError),
    ({"sender": None}, TypeError),
    ({"text": b"Hello."}, TypeError),
    ({"text": ""}, ValueError),
    ({"text": " \n\t"}, ValueError),
    ({"job": 7, "sender": "agent"}, TypeError),
    ({"job": " ", "sender": "agent"}, ValueError),
    ({"job": "wake-up"}, ValueError),
    ({"conversation_id": ""}, ValueError),
    ({"conversation_id": 7}, TypeError),
], ids=["session not a string", "empty session", "long session",
        "session with a nul", "time as text", "naive time",
        "offset of seconds", "unknown sender", "sender in capitals",
        "no sender", "text as bytes", "empty text", "blank text",
        "job not a string", "blank job", "the user's job",
        "empty conversation id", "conversation id not a string"])
def test_an_argument_of_another_form_is_refused_and_nothing_written(
        palace, arguments, error):
    call = {"session": "s-1", "time": at(9), "sender": "user",
            "text": "Hello."} | arguments
    before = everything(palace)
    with pytest.raises(error):
        palace.record_message(**call)
    assert everything(palace) == before


@pytest.mark.parametrize("session", ["s-1", "s-2"])
def test_the_same_conversation_id_with_the_same_message_writes_nothing(
        palace, session):
    first = palace.record_message("s-1", at(9), "agent", "Good morning.",
                                  job="wake-up", conversation_id="m-1")
    before = everything(palace)
    again = palace.record_message(session, at(9, 1), "agent",
                                  "Good morning.", job="wake-up",
                                  conversation_id="m-1")
    # The message held comes back: its session and time, not the call's.
    assert again == Recorded(first.id, False, "s-1", at(9), "Good morning.",
                             ())
    assert again.time.utcoffset() == timedelta(hours=8)
    assert everything(palace) == before


@pytest.mark.parametrize("sender, text, job", [
    ("agent", "Good morning.", None),
    ("user", "Good evening.", None),
    ("agent", "Good morning.", "wake-up"),
], ids=["another sender", "another text", "another job"])
def test_the_same_conversation_id_with_another_message_is_refused(
        palace, sender, text, job):
    palace.record_message("s-1", at(9), "user", "Good morning.",
                          conversation_id="m-1")
    before = everything(palace)
    with pytest.raises(WriteRefusedError, match="conversation ID"):
        palace.record_message("s-1", at(9), sender, text, job=job,
                              conversation_id="m-1")
    assert everything(palace) == before


def test_a_session_whose_consolidation_has_begun_takes_no_more_messages(
        palace):
    palace.record_message("s-1", at(9), "user", "Hello.",
                          conversation_id="m-1")
    palace.begin_consolidation("s-1")
    before = everything(palace)
    with pytest.raises(WriteRefusedError, match="^a session whose "
                       "consolidation has begun takes no more messages$"):
        palace.record_message("s-1", at(10), "user", "Still there?",
                              conversation_id="m-2")
    assert everything(palace) == before
    # The message sent again is the one held, and the next session takes
    # the new one.
    assert palace.record_message("s-1", at(10), "user", "Hello.",
                                 conversation_id="m-1").created is False
    assert palace.record_message(
        "s-2", at(10), "user", "Still there?", conversation_id="m-2") == \
        Recorded(2, True, "s-2", at(10), "Still there?", ())


def test_logic_refuses_a_message_for_a_begun_session_before_the_store_is_asked(
        palace, key, monkeypatch):
    palace.record_message("s-1", at(9), "user", "Hello.")
    palace.begin_consolidation("s-1")
    added = calls_to(monkeypatch, "add_message")
    with pytest.raises(WriteRefusedError, match="takes no more messages"):
        palace.record_message("s-1", at(10), "user", "Still there?")
    assert added == []
    # The database's own rule stands behind logic: asked for the write, it
    # refuses it too.
    from mindpalace.store import open_store
    store = open_store("sqlite", palace.directory, key)
    try:
        with pytest.raises(WriteRefusedError,
                           match="takes no more messages"):
            with store.write() as unit:
                unit.add_message("s-1", at(10), "user", "Still there?",
                                 None, None)
    finally:
        store.close()
    assert len(added) == 1
    assert [m.text for m in palace.read_messages()] == ["Hello."]


def test_a_message_is_on_disk_when_the_call_returns(directory, key):
    with MindPalace(directory, key) as writer:
        writer.record_message("s-1", at(9), "user", "Durable.")
        with MindPalace(directory, key) as reader:
            assert [m.text for m in reader.read_messages()] == ["Durable."]


def test_a_read_writes_nothing(palace):
    for minute in range(3):
        palace.record_message("s-1", at(9, minute), "user", "Hello.",
                              conversation_id=f"m-{minute}")
    before = everything(palace)
    palace.read_messages()
    palace.read_messages(before="m-1", limit=1)
    palace.settings()
    palace.tasks()
    assert everything(palace) == before
