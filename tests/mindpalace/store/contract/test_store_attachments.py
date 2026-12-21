"""Attachments, for every adapter: an attachment is written unattached and
read back exactly; attached to its message once, in the order given, it
comes back with every read of that message, a page of messages with its
attachments; the unattached are read by their turn and by their age; an
unattached one may be removed and an attached one never; and each write a
rule of attachments forbids is refused, with a reason that holds none of
the values written."""

from datetime import datetime, timedelta, timezone

import pytest

from mindpalace.errors import WriteRefusedError
from mindpalace.interface import Attachment

SGT = timezone(timedelta(hours=8))
UTC = timezone.utc
NOON = datetime(2026, 12, 7, 12, 0, 0, 345_000, SGT)


def sent(id, time=NOON, **changes):
    """add_attachment's arguments for a sent file, with changes."""
    return {"id": id, "direction": "sent", "turn": None,
            "path": f"uploads/2026-12-07/{id}.jpg", "name": "Quay at dusk.jpg",
            "media_type": "image/jpeg", "bytes": 48_213, "width": 1600,
            "height": 1200, "time": time} | changes


def presented(id, turn="c-1", time=NOON, **changes):
    """add_attachment's arguments for a file the agent presented in a
    turn, with changes."""
    return {"id": id, "direction": "presented", "turn": turn,
            "path": f"outputs/{id}.md", "name": f"{id}.md",
            "media_type": "text/markdown", "bytes": 912, "width": None,
            "height": None, "time": time} | changes


def held(arguments, message=None, position=None):
    """The attachment a read gives for these arguments."""
    return Attachment(message=message, position=position, **arguments)


def written(store, *attachments):
    with store.write() as unit:
        for attachment in attachments:
            unit.add_attachment(**attachment)


def said(unit, sender="user", text="Look.", session="s",
         conversation_id=None, time=NOON):
    return unit.add_message(session, time, sender, text, None,
                            conversation_id)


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


# Written and read back.


def test_an_attachment_is_read_back_exactly_as_it_was_written(store,
                                                               reopened):
    picture = sent("f-quay")
    document = presented("f-notes", name="  Notes, über alles.md ",
                         path="outputs/Notes, über alles.md",
                         media_type="text/markdown; charset=utf-8",
                         bytes=0, time=datetime(2026, 12, 7, 4, 0, tzinfo=UTC))
    written(store, picture, document)

    def read(opened):
        with opened.read() as unit:
            return unit.attachment("f-quay"), unit.attachment("f-notes")

    for kept in (read(store), read(reopened())):
        assert kept == (held(picture), held(document))
        assert kept[0].time.microsecond == 345_000
        assert kept[1].time.utcoffset() == timedelta(0)


def test_an_unknown_id_is_none(store):
    written(store, sent("f-1"))
    with store.read() as unit:
        assert unit.attachment("f-2") is None
        assert unit.attachment("") is None


def test_a_messages_attachments_come_with_every_read_of_it_in_order(
        store, reopened):
    written(store, sent("f-c"), sent("f-a"), sent("f-b"), sent("f-other"))
    with store.write() as unit:
        id = said(unit, conversation_id="c-1")
        unit.join_message(["f-b", "f-c", "f-a"], id)
        bare = said(unit, text="And this.", time=NOON + timedelta(minutes=1))
    expected = tuple(held(sent(name), id, position)
                     for position, name in enumerate(("f-b", "f-c", "f-a"),
                                                     start=1))

    def check(opened):
        with opened.read() as unit:
            [message] = unit.messages([id])
            assert message.attachments == expected
            assert unit.message_by_conversation_id("c-1") == message
            assert unit.session_messages("s") == (
                message, *unit.messages([bare]))
            assert unit.messages([bare])[0].attachments == ()
            assert [m.attachments for m in unit.latest_messages(10)] == \
                [(), expected]
            assert unit.attachment("f-a") == expected[2]
            assert unit.attachment("f-other") == held(sent("f-other"))

    check(store)
    check(reopened())


def test_attaching_nothing_writes_nothing(store):
    with store.write() as unit:
        id = said(unit)
        unit.join_message([], id)
    with store.read() as unit:
        assert unit.messages([id])[0].attachments == ()


def test_a_page_of_messages_carries_each_ones_attachments(store):
    written(store, *(sent(f"f-{n}") for n in range(6)),
            *(presented(f"p-{n}", turn=f"c-{n}") for n in range(3)))
    with store.write() as unit:
        ids = []
        for n in range(3):
            asked = said(unit, conversation_id=f"c-{n}",
                         time=NOON + timedelta(minutes=2 * n))
            unit.join_message([f"f-{2 * n}", f"f-{2 * n + 1}"], asked)
            answered = said(unit, "agent", "Here.",
                            time=NOON + timedelta(minutes=2 * n + 1))
            unit.join_message([f"p-{n}"], answered)
            ids += [asked, answered]
    with store.read() as unit:
        page = unit.latest_messages(4, before=ids[-1])
    assert [message.id for message in page] == ids[-2:-6:-1]
    assert [[a.id for a in message.attachments] for message in page] == [
        ["f-4", "f-5"], ["p-1"], ["f-2", "f-3"], ["p-0"]]


# The unattached, by their turn and by their age.


def test_a_turns_unattached_presented_attachments_come_in_the_order_written(
        store):
    written(store, presented("p-z"), presented("p-a"), sent("f-1"),
            presented("p-other", turn="c-2"), presented("p-m"))
    with store.read() as unit:
        assert [a.id for a in unit.turn_attachments("c-1")] == [
            "p-z", "p-a", "p-m"]
        assert unit.turn_attachments("c-3") == ()
    with store.write() as unit:
        unit.join_message(["p-a"], said(unit, "agent", "Here."))
    with store.read() as unit:
        assert [a.id for a in unit.turn_attachments("c-1")] == ["p-z", "p-m"]
        assert unit.turn_attachments("c-2") == (held(presented(
            "p-other", turn="c-2")),)


def test_the_unattached_older_than_a_time_come_oldest_first(store):
    # 04:00 in London is noon in Singapore: one instant, so not older.
    written(
        store,
        sent("f-late", time=NOON + timedelta(hours=1)),
        sent("f-early", time=NOON - timedelta(hours=2)),
        presented("p-same", time=NOON - timedelta(hours=1)),
        sent("f-same", time=NOON - timedelta(hours=1)),
        sent("f-attached", time=NOON - timedelta(hours=3)),
        sent("f-at", time=datetime(2026, 12, 7, 4, 0, 0, 345_000, UTC)))
    with store.write() as unit:
        unit.join_message(["f-attached"], said(unit))
    with store.read() as unit:
        assert [a.id for a in unit.unattached_attachments(NOON)] == [
            "f-early", "p-same", "f-same"]
        assert [a.id for a in unit.unattached_attachments(
            NOON + timedelta(milliseconds=1))] == [
            "f-early", "p-same", "f-same", "f-at"]
        assert unit.unattached_attachments(NOON - timedelta(days=1)) == ()


# Removed while unattached, and kept once attached.


def test_an_unattached_attachment_is_removed_and_an_attached_one_kept(
        store):
    written(store, sent("f-1"), sent("f-2"))
    with store.write() as unit:
        unit.remove_attachment("f-1")
        message = said(unit)
        unit.join_message(["f-2"], message)
    with store.read() as unit:
        assert unit.attachment("f-1") is None
    refused(store, lambda unit: unit.remove_attachment("f-2"), "f-2")
    refused(store, lambda unit: unit.remove_attachment("f-1"), "f-1")
    with store.read() as unit:
        assert unit.messages([message])[0].attachments == (
            held(sent("f-2"), message, 1),)


def test_an_id_removed_may_be_written_again(store):
    written(store, sent("f-1"))
    with store.write() as unit:
        unit.remove_attachment("f-1")
        unit.add_attachment(**sent("f-1", name="Again.jpg"))
    with store.read() as unit:
        assert unit.attachment("f-1").name == "Again.jpg"


# Refused.


def test_an_id_another_attachment_holds_is_refused(store):
    written(store, sent("f-twin"))
    refused(store, lambda unit: unit.add_attachment(**presented("f-twin")),
            "f-twin")
    with store.read() as unit:
        assert unit.attachment("f-twin") == held(sent("f-twin"))


def test_an_attachment_is_attached_once(store):
    written(store, sent("f-1"), sent("f-2"))
    with store.write() as unit:
        first = said(unit, conversation_id="c-1")
        unit.join_message(["f-1"], first)
        second = said(unit, conversation_id="c-2")
    refused(store, lambda unit: unit.join_message(["f-1"], second), "f-1")
    refused(store, lambda unit: unit.join_message(["f-1"], first), "f-1")
    refused(store, lambda unit: unit.join_message(["f-2", "f-2"], second),
            "f-2")
    with store.read() as unit:
        assert unit.attachment("f-1") == held(sent("f-1"), first, 1)
        assert unit.attachment("f-2") == held(sent("f-2"))


def test_a_message_holds_one_attachment_at_each_position(store):
    written(store, sent("f-1"), sent("f-2"))
    with store.write() as unit:
        message = said(unit)
        unit.join_message(["f-1"], message)
    refused(store, lambda unit: unit.join_message(["f-2"], message), "f-2")


@pytest.mark.parametrize("ids", [["f-ghost"], ["f-1", "f-ghost"]],
                         ids=["alone", "after-one-held"])
def test_an_id_that_names_no_attachment_is_refused(store, ids):
    written(store, sent("f-1"))
    with store.write() as unit:
        message = said(unit)
    refused(store, lambda unit: unit.join_message(ids, message), "f-ghost")
    with store.read() as unit:
        assert unit.attachment("f-1") == held(sent("f-1"))


def test_a_message_that_does_not_exist_takes_no_attachment(store):
    written(store, sent("f-1"))
    refused(store, lambda unit: unit.join_message(["f-1"], 404), "f-1", 404)
    refused(store, lambda unit: unit.join_message([], 404), 404)


@pytest.mark.parametrize("attachment, sender", [
    (sent("f-1"), "agent"), (presented("p-1"), "user")],
    ids=["sent-to-the-agent", "presented-to-the-user"])
def test_an_attachment_attaches_to_its_own_senders_message_alone(
        store, attachment, sender):
    written(store, attachment)
    with store.write() as unit:
        message = said(unit, sender)
    refused(store, lambda unit: unit.join_message([attachment["id"]],
                                                  message),
            attachment["id"])


def test_nothing_attaches_to_a_message_of_a_session_whose_consolidation_began(
        store):
    written(store, sent("f-1"))
    with store.write() as unit:
        message = said(unit, session="s-closed")
        unit.add_consolidation("s-closed", NOON)
    refused(store, lambda unit: unit.join_message(["f-1"], message), "f-1",
            "s-closed")
    with store.read() as unit:
        assert unit.attachment("f-1").message is None


@pytest.mark.parametrize("changes, values", [
    ({"id": ""}, []),
    ({"id": "f" * 201}, ["f" * 201]),
    ({"direction": "lost"}, ["lost"]),
    ({"turn": "c-1"}, ["c-1"]),
    ({"direction": "presented"}, []),
    ({"direction": "presented", "turn": ""}, []),
    ({"direction": "presented", "turn": "c" * 201}, ["c" * 201]),
    ({"path": ""}, []),
    ({"path": "uploads/f\x00.jpg"}, ["uploads/f"]),
    ({"name": ""}, []),
    ({"name": "N" * 256}, ["N" * 256]),
    ({"name": "quay/dusk.jpg"}, ["quay/dusk"]),
    ({"name": "quay\\dusk.jpg"}, ["quay\\dusk"]),
    ({"name": "quay\tdusk.jpg"}, ["quay"]),
    ({"name": "quay\x85dusk.jpg"}, ["quay"]),
    ({"name": "quay\x00dusk.jpg"}, ["quay"]),
    ({"media_type": ""}, []),
    ({"media_type": "image/" + "j" * 250}, ["j" * 250]),
    ({"media_type": "image/jpeg\r\n"}, ["image/jpeg"]),
    ({"bytes": -1}, []),
    ({"width": None}, []),
    ({"height": None}, []),
    ({"width": 0}, []),
    ({"height": -3}, []),
    ({"time": datetime(2026, 12, 7, 12, 0)}, ["2026-12-07"]),
], ids=["empty-id", "long-id", "direction", "sent-with-a-turn",
        "presented-with-no-turn", "empty-turn", "long-turn", "empty-path",
        "nul-in-path", "empty-name", "long-name", "slash", "backslash",
        "tab", "c1-control", "nul-in-name", "empty-media-type",
        "long-media-type", "line-break-in-media-type", "negative-size",
        "height-alone", "width-alone", "no-width", "negative-height",
        "time-with-no-offset"])
def test_an_attachment_that_is_not_well_formed_is_refused(store, changes,
                                                          values):
    refused(store, lambda unit: unit.add_attachment(**sent("f-1") | changes),
            *values)
    with store.read() as unit:
        assert unit.attachment(changes.get("id", "f-1")) is None


def test_a_name_and_a_media_type_of_255_characters_are_taken(store):
    written(store, sent("f-1", name="N" * 255, media_type="m" * 255,
                        bytes=0, width=None, height=None))
    with store.read() as unit:
        assert len(unit.attachment("f-1").name) == 255
