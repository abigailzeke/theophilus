"""Messages and consolidations, for every adapter: what is written is what
the reads give back, in conversation order, by instant and then by id; and
each write a rule of the record forbids is refused, with a reason that
holds none of the values written."""

from datetime import datetime, timedelta, timezone

import pytest

from mindpalace.errors import WriteRefusedError
from mindpalace.interface import Message

SGT = timezone(timedelta(hours=8))
UTC = timezone.utc
NEW_YORK = timezone(timedelta(hours=-5))


def at(hour, minute=0, second=0, millisecond=0, zone=SGT, day=7):
    return datetime(2026, 12, day, hour, minute, second,
                    millisecond * 1000, zone)


def written(store, *messages):
    """Writes each message, a dict of add_message's arguments, in one unit,
    and gives their ids."""
    with store.write() as unit:
        return [unit.add_message(**{"job": None, "conversation_id": None,
                                    "sender": "user"} | message)
                for message in messages]


def refused(store, write, *values):
    """The reason a write is refused with, checked to hold none of the
    values written."""
    with pytest.raises(WriteRefusedError) as error:
        with store.write() as unit:
            write(unit)
    reason = str(error.value)
    assert reason
    for value in values:
        assert str(value) not in reason
    return reason


def test_a_message_is_read_back_exactly_as_it_was_written(store):
    text = "  Lantern\x00 at Tanjong Rhu\r\n\ttwice.  "
    time = at(18, 2, 9, 345)
    [first] = written(store, {
        "session": "session-lantern", "time": time, "sender": "agent",
        "text": text, "job": "job-quince-4", "conversation_id": "c-41"})
    expected = Message(id=first, conversation_id="c-41",
                       session="session-lantern", time=time, sender="agent",
                       text=text, job="job-quince-4")
    with store.read() as unit:
        assert unit.message_by_conversation_id("c-41") == expected
        assert unit.messages([first]) == (expected,)
        assert unit.session_messages("session-lantern") == (expected,)
        held = unit.messages([first])[0]
    assert held.time.utcoffset() == timedelta(hours=8)
    assert held.time.microsecond == 345_000


def test_a_message_with_no_words_is_kept_with_the_empty_text(store, reopened):
    # Its attachments are attached in the same unit; the text alone is
    # the store's to keep, and it comes back empty from every read.
    [id] = written(store, {"session": "s", "time": at(9), "text": "",
                           "conversation_id": "c-1"})
    expected = Message(id=id, conversation_id="c-1", session="s",
                       time=at(9), sender="user", text="", job=None)

    def read(opened):
        with opened.read() as unit:
            return (unit.message_by_conversation_id("c-1"),
                    *unit.messages([id]), *unit.session_messages("s"),
                    *unit.latest_messages(1))

    assert read(store) == (expected,) * 4
    assert read(reopened()) == (expected,) * 4


def test_a_time_comes_back_with_the_offset_it_was_written_with(store):
    times = [at(9, zone=UTC), at(9, zone=NEW_YORK), at(9, zone=SGT)]
    ids = written(store, *({"session": "s", "time": time, "text": "Hi."}
                           for time in times))
    with store.read() as unit:
        held = {message.id: message.time for message in unit.messages(ids)}
    assert [held[id].utcoffset() for id in ids] == \
        [time.utcoffset() for time in times]
    assert [held[id] for id in ids] == times


def test_each_id_is_larger_than_every_id_before_it(store):
    ids = written(store, *({"session": "s", "time": at(9), "text": f"{n}."}
                           for n in range(5)))
    assert ids == sorted(ids) and len(set(ids)) == 5


def test_a_message_with_no_conversation_id_is_read_like_any_other(store):
    [id] = written(store, {"session": "s", "time": at(9), "text": "Bare."})
    with store.read() as unit:
        [message] = unit.session_messages("s")
        assert message.id == id and message.conversation_id is None
        assert unit.messages([id]) == (message,)
        assert unit.latest_messages(10) == (message,)


def test_an_unknown_conversation_id_is_none(store):
    written(store, {"session": "s", "time": at(9), "text": "Hi.",
                    "conversation_id": "c-1"})
    with store.read() as unit:
        assert unit.message_by_conversation_id("c-2") is None


def test_a_sessions_messages_come_by_instant_then_by_id(store):
    # 12:00 in Singapore and 04:00 in London are one instant; 03:30 in
    # London is earlier than both, though written later.
    ids = written(
        store,
        {"session": "s", "time": at(12), "text": "Noon in Singapore."},
        {"session": "s", "time": at(3, 30, zone=UTC), "text": "Earlier."},
        {"session": "s", "time": at(4, zone=UTC), "text": "Same instant."},
        {"session": "other", "time": at(1), "text": "Another session."})
    with store.read() as unit:
        assert [m.id for m in unit.session_messages("s")] == \
            [ids[1], ids[0], ids[2]]
        assert unit.session_messages("nobody") == ()


def test_times_at_any_offset_are_ordered_by_the_instant_they_name(store):
    # Offsets as far as an aware datetime takes them, and an instant after
    # the last day of the year 9999 by its own clock, each written before
    # the earlier instant beside it.
    def zone(hours, minutes=0):
        return timezone(timedelta(hours=hours, minutes=minutes))

    times = [
        datetime(2026, 12, 7, 7, 0, tzinfo=UTC),               # 07:00Z
        datetime(2026, 12, 6, 6, 1, tzinfo=zone(-23, -59)),   # 06:00Z
        datetime(2026, 12, 7, 20, 0, tzinfo=zone(15)),        # 05:00Z
        datetime(2026, 12, 7, 12, 0, tzinfo=SGT),              # 04:00Z
        datetime(9999, 12, 31, 23, 0, tzinfo=NEW_YORK),
        datetime(9999, 12, 31, 23, 30, tzinfo=UTC),
    ]
    ids = written(store, *({"session": "s", "time": time, "text": "Hi."}
                           for time in times))
    order = [ids[3], ids[2], ids[1], ids[0], ids[5], ids[4]]
    with store.read() as unit:
        held = unit.session_messages("s")
        assert [m.id for m in held] == order
        assert [m.id for m in unit.messages(ids)] == order
        assert [m.id for m in unit.latest_messages(10)] == order[::-1]
        assert [m.id for m in unit.latest_messages(10, before=ids[2])] == \
            [ids[3]]
    assert {m.id: m.time for m in held} == dict(zip(ids, times))
    assert [m.time.utcoffset() for m in held] == \
        [times[ids.index(id)].utcoffset() for id in order]


def test_messages_by_id_come_in_conversation_order_and_pass_over_unknown_ids(
        store):
    ids = written(
        store,
        {"session": "a", "time": at(10), "text": "Later."},
        {"session": "b", "time": at(9), "text": "Earlier."},
        {"session": "a", "time": at(10), "text": "Same instant, newer id."})
    with store.read() as unit:
        found = unit.messages([ids[2], 999_999, ids[0], ids[1], ids[0]])
        assert [m.id for m in found] == [ids[1], ids[0], ids[2]]
        assert unit.messages([]) == ()
        assert unit.messages([999_999]) == ()


def _latest(store, ids, limit, before=None, except_session=None):
    with store.read() as unit:
        found = unit.latest_messages(limit, before, except_session)
    return [ids.index(message.id) for message in found]


def _conversation(store):
    return written(
        store,
        {"session": "a", "time": at(9), "text": "One."},
        {"session": "b", "time": at(11), "text": "Two."},
        {"session": "a", "time": at(10), "text": "Three."},
        {"session": "b", "time": at(10), "text": "Four, at Three's instant."},
        {"session": "a", "time": at(2, zone=UTC), "text": "Five, at 10:00."},
        {"session": "a", "time": at(12), "text": "Six."})


def test_the_latest_messages_come_newest_first_by_instant_then_by_id(store):
    ids = _conversation(store)
    assert _latest(store, ids, 100) == [5, 1, 4, 3, 2, 0]


def test_the_latest_messages_are_at_most_the_limit(store):
    ids = _conversation(store)
    assert _latest(store, ids, 2) == [5, 1]
    assert _latest(store, ids, 1) == [5]
    assert _latest(store, ids, 0) == []


def test_before_gives_only_messages_older_than_it_by_instant_then_by_id(
        store):
    ids = _conversation(store)
    assert _latest(store, ids, 100, before=ids[4]) == [3, 2, 0]
    assert _latest(store, ids, 100, before=ids[3]) == [2, 0]
    assert _latest(store, ids, 2, before=ids[1]) == [4, 3]
    assert _latest(store, ids, 100, before=ids[0]) == []


def test_except_session_leaves_that_sessions_messages_out(store):
    ids = _conversation(store)
    assert _latest(store, ids, 100, except_session="a") == [1, 3]
    assert _latest(store, ids, 100, before=ids[1],
                   except_session="b") == [4, 2, 0]
    assert _latest(store, ids, 100, except_session="nobody") == \
        [5, 1, 4, 3, 2, 0]


def test_a_consolidation_is_recorded_once_for_its_session(store):
    written(store, {"session": "a", "time": at(9), "text": "One."},
            {"session": "b", "time": at(9), "text": "Two."})
    with store.write() as unit:
        assert unit.consolidation_of("a") is None
        first = unit.add_consolidation("a", at(20))
        assert unit.consolidation_of("a") == first
        assert unit.consolidation_of("b") is None
        second = unit.add_consolidation("b", at(21))
    assert second > first
    with store.read() as unit:
        assert (unit.consolidation_of("a"), unit.consolidation_of("b")) == \
            (first, second)


def test_a_session_whose_consolidation_has_begun_takes_no_more_messages(
        store):
    written(store, {"session": "s-closed", "time": at(9), "text": "One."})
    with store.write() as unit:
        unit.add_consolidation("s-closed", at(20))
    refused(store, lambda unit: unit.add_message(
        "s-closed", at(21), "user", "Too late, Quillback.", None, None),
        "Quillback", "s-closed")
    with store.read() as unit:
        assert len(unit.session_messages("s-closed")) == 1


def test_a_conversation_id_is_held_by_one_message(store):
    written(store, {"session": "s", "time": at(9), "text": "One.",
                    "conversation_id": "c-marmalade"})
    refused(store, lambda unit: unit.add_message(
        "s", at(10), "user", "Two.", None, "c-marmalade"), "c-marmalade")


def test_a_sessions_consolidation_is_begun_once(store):
    written(store, {"session": "s-once", "time": at(9), "text": "One."})
    with store.write() as unit:
        unit.add_consolidation("s-once", at(20))
    refused(store, lambda unit: unit.add_consolidation("s-once", at(21)),
            "s-once")


def test_a_consolidation_is_begun_only_for_a_session_that_holds_a_message(
        store):
    refused(store, lambda unit: unit.add_consolidation("s-empty", at(20)),
            "s-empty")
    with store.read() as unit:
        assert unit.consolidation_of("s-empty") is None


@pytest.mark.parametrize("changes, values", [
    ({"sender": "narrator"}, ["narrator"]),
    ({"text": " \t\n"}, []),
    ({"sender": "user", "job": "job-wren"}, ["job-wren"]),
    ({"sender": "agent", "job": ""}, []),
    ({"session": ""}, []),
    ({"session": "s" * 201}, ["s" * 201]),
    ({"conversation_id": ""}, []),
    ({"conversation_id": "c" * 201}, ["c" * 201]),
    ({"time": datetime(2026, 12, 7, 9, 0)}, ["2026-12-07"]),
], ids=["sender", "blank-text", "job-on-user", "blank-job", "empty-session",
        "long-session", "empty-conversation-id", "long-conversation-id",
        "time-with-no-offset"])
def test_a_message_that_is_not_well_formed_is_refused(store, changes, values):
    message = {"session": "s", "time": at(9), "sender": "agent",
               "text": "Well formed.", "job": None,
               "conversation_id": None} | changes
    refused(store, lambda unit: unit.add_message(**message), *values)
    with store.read() as unit:
        assert unit.latest_messages(10) == ()


def test_a_message_of_201_characters_of_session_is_refused_but_200_taken(
        store):
    written(store, {"session": "s" * 200, "time": at(9), "text": "Long.",
                    "conversation_id": "c" * 200})
    with store.read() as unit:
        assert len(unit.session_messages("s" * 200)) == 1
