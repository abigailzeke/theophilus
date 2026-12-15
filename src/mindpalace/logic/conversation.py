"""The conversation: a message recorded, and the messages read back.

A message is recorded once. When the caller gives the conversation's own
ID of a message, and the record already holds that ID with the same
sender, text and job, nothing is written and the message held comes back,
in whatever session, its session's consolidation begun or not, since a
client sends a message again when it never saw the answer. The same ID
with another sender, text or job is refused.

A session whose consolidation has begun takes no more messages: its
messages are being read into the record.

The messages are read back across every session, newest first by the
instant each names, then by id, a page at a time, as a client shows them.

Runs inside a unit the caller opened, with the arguments checked."""

from datetime import datetime

from ..errors import NotFoundError, WriteRefusedError
from ..interface import Message, Recorded
from ..store.port import Unit

# The most messages one page gives.
LIMIT = 1_000


def record_message(unit: Unit, session: str, time: datetime, sender: str,
                   text: str, job: str | None,
                   conversation_id: str | None) -> Recorded:
    """Records one message and gives its id, created true, its session and
    its time; or the message the record holds under conversation_id, with
    created false. The same conversation ID with another sender, text or
    job, and a message for a session whose consolidation has begun, are
    refused with WriteRefusedError."""
    if conversation_id is not None:
        held = unit.message_by_conversation_id(conversation_id)
        if held is not None:
            if (held.sender, held.text, held.job) == (sender, text, job):
                return Recorded(held.id, False, held.session, held.time)
            raise WriteRefusedError(
                f"message {held.id} holds this conversation ID, with "
                "another sender, text or job")
    if unit.consolidation_of(session) is not None:
        raise WriteRefusedError(
            "a session whose consolidation has begun takes no more "
            "messages")
    id = unit.add_message(session, time, sender, text, job, conversation_id)
    return Recorded(id, True, session, time)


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
