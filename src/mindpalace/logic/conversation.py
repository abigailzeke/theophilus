"""The conversation: a message recorded with its attachments, the
messages read back, and an attachment recorded before its message and
forgotten when no message names it.

A message is recorded once. When the caller gives the conversation's own
ID of a message, and the record already holds that ID with the same
sender, text, job and attachments, by their ids in their order, nothing
is written and the message held comes back, in whatever session, its
session's consolidation begun or not, since a client sends a message
again when it never saw the answer. The same ID with another sender,
text, job or attachments is refused.

A session whose consolidation has begun takes no more messages: its
messages are being read into the record.

A message with no words is kept with the empty text: its text, of white
space alone, is the empty text, and so a message sent again is compared.

An attachment is recorded before its message: a sent one, which the
user's message names, or a presented one, which waits for the reply of
its turn. A new message names attachments that are unattached and of its
sender's direction, sent for the user's and presented for the agent's,
and attaches them in the order named, in its own unit. A path presented
twice in one turn is one attachment. An unattached attachment may be
forgotten; an attached one is kept with its message.

The messages are read back across every session, newest first by the
instant each names, then by id, a page at a time, as a client shows them,
each with its attachments.

Runs inside a unit the caller opened, with the arguments checked."""

from collections.abc import Sequence
from datetime import datetime

from ..errors import NotFoundError, WriteRefusedError
from ..interface import Attachment, Message, Recorded
from ..store.port import Unit

# The most messages one page gives.
LIMIT = 1_000

# The direction of the attachments a message of each sender names: the
# user's sent and the agent's presented.
DIRECTIONS = {"user": "sent", "agent": "presented"}


def record_message(unit: Unit, session: str, time: datetime, sender: str,
                   text: str, job: str | None, conversation_id: str | None,
                   attachments: Sequence[str]) -> Recorded:
    """Records one message, with the attachments it names, and gives its
    id, created true, its session, its time, its text as kept and its
    attachments; or the message the record holds under conversation_id,
    with created false. The same conversation ID with another sender,
    text, job or attachments, a message for a session whose consolidation
    has begun, and an attachment attached already or of the other sender's
    direction, are refused with WriteRefusedError; an attachment no row
    holds is NotFoundError."""
    text = kept_text(text)
    attachments = tuple(attachments)
    if conversation_id is not None:
        held = unit.message_by_conversation_id(conversation_id)
        if held is not None:
            if (held.sender, held.text, held.job, _ids(held)) == \
                    (sender, text, job, attachments):
                return _recorded(held, created=False)
            raise WriteRefusedError(
                f"message {held.id} holds this conversation ID, with "
                "another sender, text, job or attachments")
    if unit.consolidation_of(session) is not None:
        raise WriteRefusedError(
            "a session whose consolidation has begun takes no more "
            "messages")
    for id in attachments:
        _check_named(unit, id, DIRECTIONS[sender])
    id = unit.add_message(session, time, sender, text, job, conversation_id)
    if attachments:
        unit.join_message(attachments, id)
    return Recorded(id, True, session, time, text,
                    tuple(unit.attachment(each) for each in attachments))


def kept_text(text: str) -> str:
    """The text a message is kept with: as written when it holds more than
    white space, and otherwise the empty text, of a message with no
    words."""
    return text if text.strip() else ""


def read_messages(unit: Unit, before: str | None,
                  limit: int) -> list[Message]:
    """At most limit messages, newest first. With before, a conversation
    ID, only those older than the message that holds it, by instant and
    then by id; an unknown one is NotFoundError. A message recorded with no
    conversation ID is read like any other."""
    mark = None
    if before is not None:
        held = unit.message_by_conversation_id(before)
        if held is None:
            raise NotFoundError(
                f"no message has the conversation ID {before!r}")
        mark = held.id
    return list(unit.latest_messages(limit, before=mark))


def record_attachment(unit: Unit, id: str, direction: str, turn: str | None,
                      path: str, name: str, media_type: str, size: int,
                      width: int | None, height: int | None,
                      time: datetime) -> Attachment:
    """Records an attachment, unattached, and gives it as held. A
    presented one whose turn holds an unattached one at the same path is
    that one, and nothing is written. An id another attachment holds is
    refused with WriteRefusedError."""
    if direction == "presented":
        for held in unit.turn_attachments(turn):
            if held.path == path:
                return held
    if unit.attachment(id) is not None:
        raise WriteRefusedError("an attachment holds this id")
    unit.add_attachment(id, direction, turn, path, name, media_type, size,
                        width, height, time)
    return unit.attachment(id)


def forget_attachment(unit: Unit, id: str) -> bool:
    """Forgets an unattached attachment, and gives True; gives False, and
    writes nothing, when no attachment has this id or it is attached."""
    held = unit.attachment(id)
    if held is None or held.message is not None:
        return False
    unit.remove_attachment(id)
    return True


def _check_named(unit, id, direction):
    """Refuses an attachment that a new message cannot name: one no row
    holds, one already attached, or one of the other direction."""
    held = unit.attachment(id)
    if held is None:
        raise NotFoundError(f"no attachment has the id {id!r}")
    if held.message is not None:
        raise WriteRefusedError(
            f"the attachment {id!r} is attached to message {held.message}")
    if held.direction != direction:
        raise WriteRefusedError(
            f"the attachment {id!r} is {held.direction}, and a message of "
            f"this sender names {direction} attachments alone")


def _ids(message):
    return tuple(attachment.id for attachment in message.attachments)


def _recorded(message, created):
    return Recorded(message.id, created, message.session, message.time,
                    message.text, message.attachments)
