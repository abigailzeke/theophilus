"""Attachments at the door: a file recorded before its message, read by
its id, by its turn and by its age, and forgotten while no message names
it; a message that names its attachments, by the rule for naming a file,
attaches them in order in its own transaction; a message with no words is
one with attachments, kept with the empty text; a message sent again names
the same attachments in the same order; and every argument is checked
before anything is written."""

from datetime import datetime, timedelta, timezone

import pytest
from shared_support import at

from mindpalace import Attachment, Message, NotFoundError, WriteRefusedError

SGT = timezone(timedelta(hours=8))
NOON = datetime(2026, 12, 7, 12, 0, 0, 345_678, SGT)
KEPT = NOON.replace(microsecond=345_000)


def picture(id, time=NOON):
    """What record_attachment is given for a sent picture."""
    return {"id": id, "direction": "sent", "path": f"uploads/{id}.jpg",
            "name": "Quay at dusk.jpg", "media_type": "image/jpeg",
            "bytes": 48_213, "time": time, "width": 1600, "height": 1200}


def send(palace, id, time=NOON, **given):
    """A sent picture recorded, with changes to what it is given."""
    return palace.record_attachment(**picture(id, time) | given)


def present(palace, id, turn="c-1", path=None, time=NOON):
    """A document the agent presented in a turn, recorded."""
    return palace.record_attachment(
        id, "presented", path or f"outputs/{id}.md", f"{id}.md",
        "text/markdown", 912, time, turn=turn)


def sent(id, message=None, position=None, time=KEPT):
    """The sent picture as the memory holds it."""
    return Attachment(id, "sent", None, message, position, f"uploads/{id}.jpg",
                      "Quay at dusk.jpg", "image/jpeg", 48_213, 1600, 1200,
                      time)


def ask(palace, text="Look at these.", attachments=(), conversation_id="c-1",
        session="s-1", time=NOON):
    return palace.record_message(session, time, "user", text,
                                 conversation_id=conversation_id,
                                 attachments=attachments)


def written(palace):
    """Every message and every attachment the memory holds."""
    return (palace._query("SELECT id FROM messages ORDER BY id"),
            palace._query("SELECT id, message, position FROM attachments "
                          "ORDER BY id"))


# Recorded, and read by its id.


def test_a_sent_file_is_recorded_unattached_and_read_by_its_id(palace):
    assert send(palace, "f-1") == sent("f-1")
    assert palace.attachment("f-1") == sent("f-1")
    assert palace.attachment("f-1").time.utcoffset() == timedelta(hours=8)
    assert palace.attachment("f-2") is None


def test_a_file_that_is_no_picture_carries_no_size_in_pixels(palace):
    held = palace.record_attachment("f-1", "sent", "uploads/f-1.pdf",
                                    "Lease.pdf", "application/pdf", 0, NOON)
    assert (held.width, held.height, held.bytes, held.turn) == (
        None, None, 0, None)


def test_an_id_another_attachment_holds_is_refused(palace):
    send(palace, "f-1")
    with pytest.raises(WriteRefusedError):
        present(palace, "f-1")
    assert palace.attachment("f-1") == sent("f-1")


# A message that names its attachments.


def test_a_message_attaches_the_attachments_it_names_in_order(palace):
    for id in ("f-a", "f-b", "f-c"):
        send(palace, id)
    recorded = ask(palace, attachments=["f-c", "f-a", "f-b"])
    expected = (sent("f-c", recorded.id, 1), sent("f-a", recorded.id, 2),
                sent("f-b", recorded.id, 3))
    assert (recorded.created, recorded.text, recorded.attachments) == (
        True, "Look at these.", expected)
    [message] = palace.read_messages()
    assert message == Message(recorded.id, "c-1", "s-1", KEPT, "user",
                              "Look at these.", None, expected)
    assert palace.attachment("f-a") == expected[1]


def test_a_message_that_names_none_has_none(palace):
    recorded = ask(palace)
    assert recorded.attachments == ()
    assert palace.read_messages()[0].attachments == ()


@pytest.mark.parametrize("text", ["", "   ", "\n\t", "\u3000"],
                         ids=["empty", "spaces", "breaks", "ideographic"])
def test_a_message_with_no_words_has_attachments_and_the_empty_text(
        palace, text):
    send(palace, "f-1")
    recorded = ask(palace, text, ["f-1"])
    assert (recorded.text, recorded.attachments) == (
        "", (sent("f-1", recorded.id, 1),))
    assert palace.read_messages()[0].text == ""


@pytest.mark.parametrize("text", ["", "  ", "\n"])
def test_a_message_with_no_words_and_no_attachment_is_refused(palace, text):
    with pytest.raises(ValueError, match="unless the message has an "
                                         "attachment"):
        ask(palace, text)
    assert written(palace) == ([], [])


def test_the_agents_reply_attaches_what_was_presented_in_its_turn(palace):
    send(palace, "f-1")
    ask(palace, attachments=["f-1"])
    present(palace, "p-chart", path="outputs/chart.png")
    present(palace, "p-notes")
    present(palace, "p-other", turn="c-2")
    named = [each.id for each in palace.turn_attachments("c-1")]
    assert named == ["p-chart", "p-notes"]
    reply = palace.record_message("s-1", NOON, "agent", "", attachments=named)
    assert [(each.id, each.message, each.position, each.turn)
            for each in reply.attachments] == [
        ("p-chart", reply.id, 1, "c-1"), ("p-notes", reply.id, 2, "c-1")]
    assert palace.turn_attachments("c-1") == []
    assert [each.id for each in palace.turn_attachments("c-2")] == [
        "p-other"]


# The rule for naming a file.


def test_a_message_sent_again_names_the_same_attachments_in_order(palace):
    send(palace, "f-1")
    send(palace, "f-2")
    first = ask(palace, " ", ["f-1", "f-2"])
    for text in (" ", "", "\t"):
        again = ask(palace, text, ["f-1", "f-2"], session="s-2",
                    time=NOON + timedelta(hours=1))
        assert (again.created, again.id, again.session, again.time,
                again.text, again.attachments) == (
            False, first.id, "s-1", KEPT, "", first.attachments)
    send(palace, "f-3")
    before = written(palace)
    for named in (["f-2", "f-1"], ["f-1"], ["f-1", "f-2", "f-3"]):
        with pytest.raises(WriteRefusedError):
            ask(palace, " ", named)
    for text in ("Words now.", "Look at these."):
        with pytest.raises(WriteRefusedError):
            ask(palace, text, ["f-1", "f-2"])
        with pytest.raises(WriteRefusedError):
            ask(palace, text)
    assert written(palace) == before


def test_an_attachment_attached_to_another_message_cannot_be_named(palace):
    send(palace, "f-1")
    ask(palace, attachments=["f-1"])
    before = written(palace)
    with pytest.raises(WriteRefusedError):
        ask(palace, "And again.", ["f-1"], conversation_id="c-2")
    with pytest.raises(WriteRefusedError):
        ask(palace, "And again.", ["f-1"], conversation_id=None)
    assert written(palace) == before


def test_an_attachment_no_row_holds_is_not_found(palace):
    send(palace, "f-1")
    with pytest.raises(NotFoundError, match="f-ghost"):
        ask(palace, attachments=["f-1", "f-ghost"])
    assert written(palace) == ([], [("f-1", None, None)])


def test_each_sender_names_attachments_of_its_own_direction(palace):
    send(palace, "f-1")
    present(palace, "p-1")
    with pytest.raises(WriteRefusedError):
        ask(palace, attachments=["p-1"])
    with pytest.raises(WriteRefusedError):
        palace.record_message("s-1", NOON, "agent", "Here.",
                              attachments=["f-1"])
    assert written(palace) == ([], [("f-1", None, None),
                                    ("p-1", None, None)])


def test_a_closed_sessions_message_attaches_nothing(palace):
    ask(palace, conversation_id="c-0")
    palace.begin_consolidation("s-1")
    send(palace, "f-1")
    with pytest.raises(WriteRefusedError):
        ask(palace, attachments=["f-1"])
    assert palace.attachment("f-1").message is None


# Presented twice, by turn, by age, and forgotten.


def test_a_path_presented_twice_in_a_turn_is_one_attachment(palace):
    first = present(palace, "p-1", path="outputs/report.md")
    assert present(palace, "p-2", path="outputs/report.md") == first
    assert palace.attachment("p-2") is None
    other = present(palace, "p-3", path="outputs/report.md", turn="c-2")
    assert other.id == "p-3"
    # Once the turn's reply has it, a new presentation is a new one.
    ask(palace)
    palace.record_message("s-1", NOON, "agent", "Done.", attachments=["p-1"])
    assert present(palace, "p-4", path="outputs/report.md").id == "p-4"


def test_the_unattached_older_than_a_time_come_oldest_first(palace):
    send(palace, "f-new", time=NOON)
    send(palace, "f-old", time=NOON - timedelta(days=2))
    present(palace, "p-old", time=NOON - timedelta(days=1))
    send(palace, "f-named", time=NOON - timedelta(days=3))
    ask(palace, attachments=["f-named"])
    assert [each.id for each in palace.unattached_attachments(
        NOON - timedelta(hours=1))] == ["f-old", "p-old"]
    # The same instant at another offset is no older.
    assert [each.id for each in palace.unattached_attachments(
        KEPT.astimezone(timezone.utc))] == ["f-old", "p-old"]


def test_an_unattached_attachment_is_forgotten_and_an_attached_one_kept(
        palace):
    send(palace, "f-1")
    send(palace, "f-2")
    recorded = ask(palace, attachments=["f-2"])
    assert palace.forget_attachment("f-1") is True
    assert palace.attachment("f-1") is None
    assert palace.forget_attachment("f-1") is False
    assert palace.forget_attachment("f-2") is False
    assert palace.forget_attachment("f-ghost") is False
    assert palace.read_messages()[0].attachments == (
        sent("f-2", recorded.id, 1),)


# Every argument checked before anything is written.


@pytest.mark.parametrize("given, error", [
    ({"id": 7}, TypeError),
    ({"id": ""}, ValueError),
    ({"id": "f" * 201}, ValueError),
    ({"id": "f-\x00"}, ValueError),
    ({"direction": None}, TypeError),
    ({"direction": "received"}, ValueError),
    ({"turn": "c-1"}, ValueError),
    ({"direction": "presented"}, ValueError),
    ({"direction": "presented", "turn": ""}, ValueError),
    ({"direction": "presented", "turn": 3}, TypeError),
    ({"path": None}, TypeError),
    ({"path": ""}, ValueError),
    ({"path": "uploads/\x00.jpg"}, ValueError),
    ({"path": "uploads/\ud800.jpg"}, ValueError),
    ({"name": b"Quay.jpg"}, TypeError),
    ({"name": ""}, ValueError),
    ({"name": "N" * 256}, ValueError),
    ({"name": "quay/dusk.jpg"}, ValueError),
    ({"name": "quay\\dusk.jpg"}, ValueError),
    ({"name": "quay\ndusk.jpg"}, ValueError),
    ({"name": "quay\x9fdusk.jpg"}, ValueError),
    ({"name": "quay\udc00.jpg"}, ValueError),
    ({"media_type": None}, TypeError),
    ({"media_type": ""}, ValueError),
    ({"media_type": "m" * 256}, ValueError),
    ({"media_type": "image/jpeg\x00"}, ValueError),
    ({"bytes": "48213"}, TypeError),
    ({"bytes": True}, TypeError),
    ({"bytes": -1}, ValueError),
    ({"bytes": 2 ** 63}, ValueError),
    ({"width": None}, ValueError),
    ({"height": None}, ValueError),
    ({"width": 0}, ValueError),
    ({"height": 1.5}, TypeError),
    ({"time": "2026-12-07T12:00+08:00"}, TypeError),
    ({"time": datetime(2026, 12, 7, 12, 0)}, ValueError),
], ids=lambda value: value.__name__ if isinstance(value, type) else None)
def test_an_attachment_refused_for_its_arguments_writes_nothing(
        palace, given, error):
    with pytest.raises(error):
        palace.record_attachment(**picture("f-1") | given)
    assert written(palace) == ([], [])


def test_a_name_of_255_characters_with_any_other_character_is_taken(palace):
    name = "Ünïcode, 'quoted' & <marked> " + "é" * 226
    assert len(name) == 255
    assert send(palace, "f-1", name=name).name == name


@pytest.mark.parametrize("attachments, error", [
    ("f-1", TypeError), (b"f-1", TypeError), ({"f-1"}, TypeError),
    ([7], TypeError), ([""], ValueError), (["f-1", "f-1"], ValueError),
    (["f-\x00"], ValueError)],
    ids=["a-string", "bytes", "a-set", "not-a-string", "empty", "twice",
         "nul"])
def test_attachments_refused_for_their_form_write_nothing(
        palace, attachments, error):
    send(palace, "f-1")
    with pytest.raises(error):
        ask(palace, attachments=attachments)
    assert written(palace) == ([], [("f-1", None, None)])


@pytest.mark.parametrize("call", [
    lambda palace: palace.attachment(""),
    lambda palace: palace.attachment(None),
    lambda palace: palace.turn_attachments("c" * 201),
    lambda palace: palace.turn_attachments(1),
    lambda palace: palace.unattached_attachments(datetime(2026, 12, 7)),
    lambda palace: palace.unattached_attachments("2026-12-07"),
    lambda palace: palace.forget_attachment(""),
    lambda palace: palace.forget_attachment(b"f-1")],
    ids=["read-empty", "read-none", "turn-long", "turn-int", "age-naive",
         "age-text", "forget-empty", "forget-bytes"])
def test_each_read_and_forgetting_checks_its_argument(palace, call):
    send(palace, "f-1")
    with pytest.raises((TypeError, ValueError)):
        call(palace)
    assert palace.attachment("f-1") == sent("f-1")


def test_a_time_is_kept_as_a_messages_is(palace):
    held = send(palace, "f-1", time=at(2026, 12, 7, 23, 59))
    assert held.time == at(2026, 12, 7, 23, 59)
