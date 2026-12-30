"""The Chat turn: the function that answers a message.

It requests the session context from the Memory port and records the
message, submits the message with the context to the Provider port, and
records the reply when it returns.

  names first  No message is taken until both names are confirmed;
               NoNames is raised before any port is called.
  the session  The memory's to say: the open session or, when there is
               none, a new one, whose random, never-used ID new_session
               makes.
  the time     Each message's, from the clock, an aware datetime.
  the ID       The conversation ID the caller gives the user's message,
               so a message sent twice is recorded once.

Once the message is recorded, and before it is submitted, recorded is
told it, as the memory holds it, whatever then becomes of the reply. It is
told too of a message sent again that is submitted again, which keeps the
time it was first recorded with, and never of one that is refused or was
answered already. The reply is told the same way, once it is recorded.

The reply streams: on_text is passed on to the provider, and the reply is
returned with what the context bar needs. When the provider
fails, its error is raised as is: the user's message stays recorded, no
reply is recorded, and the pieces already passed to on_text are void. A
wrap-up may begin between two steps; if the session is closed as a
message is recorded, the message is recorded once, in a new session.

A message may carry files: the IDs of attachments the memory holds, each
recorded before the message and named once, in order. Its text may then
be empty or white space alone, and is recorded as the empty text. The
message is recorded with its attachments, which the memory attaches in
the same write, and submitted with them: their paths, names, media types
and sizes. A file the memory holds no attachment for, one whose ID is not
of a file's ID's form, or one it will not attach to this message, raises
the memory's AttachmentRefused before anything is submitted. Each file is
kept, by keep, before the message is recorded, so that from then on nothing
removes it, whatever becomes of the record. Where one cannot be, FileNotKept
is raised, and nothing is recorded or submitted. A turn begins by forgetting
the presented attachments of its own conversation ID that no reply holds,
left by a turn of the same message that failed, so a turn sent again starts
clean.
Once the reply is written, written is told the message's conversation
ID, before the presented attachments of its turn are read: what is
presented from then on reaches the App through the record alone. The
reply is recorded with the presented attachments of its turn, with or
without words; a reply with neither is not recorded.

A message may quote things, which quotes holds as whoever calls has them:
the Chat turn reads nothing of them, and passes them on. Once the message is
recorded, and before the rest of the submission is made, hear is given them,
with the message's conversation ID and its time as the memory holds it, and
returns what the agent is told of them. So whatever is quoted has been heard
as opening is read. A message that is refused or was answered already is
never heard, and one submitted again is heard again, and one that quotes
nothing is heard too, with no quotes. Where a message that was heard ends
with no reply recorded, whatever ended it, unanswered is told, before the
Chat turn returns or raises. Neither hear nor unanswered raises.

A message is handed down with stop, the word to end its run, which the Chat
turn never reads: a message whose stop was set before it was recorded is
recorded all the same, and what becomes of its run is the provider's to say.
What is left of a run that was ended is a reply, whose ended says how it was:
it is recorded as any other is, but by record_ended, which is given the
message's conversation ID and the ending too. Where it has neither words nor
files, as where no run was ever begun, record_ended is given the ending alone,
and the message has no reply. So it can be sent again.

The provider is given, with each message, what taken returns, which is what
the agent is told of the time that the message was taken at, as the memory
holds it; what hear returned; what endings returned, which is what the agent is
told of how its replies, and the messages to it, before this one were ended;
and what opening returns: what the agent is told when the message begins the
provider's conversation for its session. The user wrote none of the four, and
the message is recorded without them. endings is asked before anything is
written, so that it tells what was so before this message, which may be one
sent again whose own run was ended; and what it raises refuses the message.

A message sent again, whose conversation ID the memory holds with the
same text, is never recorded again. It is submitted again when the
provider failed it and nothing has come after it. The Chat turn knows
that from the memory alone: it is the message recorded last, whatever the
time of any, so no reply was recorded, and its session is still open.
Otherwise AlreadySent is raised: its reply was recorded, a later message
was, or its session has since been wrapped up. The same conversation ID
with another text raises the memory's ConversationIdTaken.

What the provider's own conversation then holds:

- after Unavailable, nothing reached the Model, so it holds the message
  once, from the second submission;
- after ModelUnavailable, the refused message stays in the provider's
  saved conversation, so the next reply answers it too, and after the
  second submission the provider holds it twice while the memory holds
  it once;
- after CallFailed part way through, and after a run that was ended with
  nothing to keep, the provider may already have written the message, with
  part of an answer or of its tool calls, so after the second submission it
  may hold it twice while the memory holds it once.

MessageRefused is raised before any port is called for a message refused
for its form: a text of only white space with no files, files that are
not IDs each given once, a conversation ID the memory would not take, or
the conversation ID FIRST_WORDS, which the agent's first words hold.

Each change is announced through the Notices port once made: the user's
message and the reply, each once recorded, as a message; and, as the
message is submitted, that a reply has begun. A message sent again and
not recorded again announces no message.

The context submitted opens with the self-description, SELF_DESCRIPTION
beside this module, which says what the agent can do and how it writes, as
in a messenger. It ships with the package and is only read. It comes ahead
of the memory's parts in every session, whatever the provider, so the
agent knows itself in each."""

import functools
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import datetime
from importlib import resources
from typing import Any

from theophilus.ports.files import is_id
from theophilus.ports.memory import (
    Attachment,
    AttachmentRefused,
    Memory,
    Message,
    Parties,
    Recorded,
    SessionClosed,
    SessionContext,
)
from theophilus.ports.notices import (
    MESSAGE,
    REPLY_BEGUN,
    UNHEARD,
    Notices,
)
from theophilus.ports.provider import (
    Attached,
    Ending,
    Provider,
    Reply,
    Stop,
    Submission,
)

# The most characters a conversation ID may hold, as the memory takes it.
ID_LENGTH = 200

# Joins two parts of the session context in the one text submitted.
BETWEEN_PARTS = "\n\n"

# The file of the self-description, beside this module.
SELF_DESCRIPTION = "self_description.txt"

# The conversation ID reserved for the agent's first words. First words
# holds the same name, since a use case may not import another.
FIRST_WORDS = "first_words"


class NoNames(Exception):
    """The Chat turn refused a message: the user's and the agent's names are
    not both confirmed yet. Nothing was recorded or submitted."""


class MessageRefused(ValueError):
    """The Chat turn refused a message for its form, before any port was
    called. The message says which rule, and holds nothing of the text.
    kind is "invalid_character" for a text or ID that holds half of a
    surrogate pair, and "message_refused" for any other rule."""

    def __init__(self, message: str, kind: str = "message_refused") -> None:
        super().__init__(message)
        self.kind = kind


class AlreadySent(Exception):
    """The memory already holds the message, sent before with the same
    conversation ID and text, and something has come after it: its reply,
    a later message, or its session's wrap-up.

    It was recorded then, and is not submitted again. session is the
    session it is recorded in."""

    def __init__(self, session: str) -> None:
        super().__init__("this message was sent before, and is recorded "
                         "already")
        self.session = session


class FileNotKept(Exception):
    """A file of the message's could not be kept, since the folder it lies in
    cannot be written to. Nothing was recorded or submitted."""


def chat_turn(text: str, conversation_id: str, files: Sequence[str] = (),
              quotes: Sequence[Any] = (), *,
              on_text: Callable[[str], None] | None = None,
              memory: Memory, provider: Provider,
              names: Callable[[], Parties | None],
              new_session: Callable[[], str],
              clock: Callable[[], datetime],
              notices: Notices = UNHEARD,
              keep: Callable[[str], object] = lambda path: None,
              recorded: Callable[[Message], None] = lambda message: None,
              written: Callable[[str], None] = lambda turn: None,
              taken: Callable[[datetime], str] = lambda time: "",
              hear: Callable[[Sequence[Any], str, datetime], str] =
              lambda quotes, message, at: "",
              unanswered: Callable[[], None] = lambda: None,
              opening: Callable[[], str] = lambda: "",
              endings: Callable[[], str] = lambda: "",
              record_ended: Callable[
                  [str, Ending, Message | None], Recorded | None] | None =
              None,
              stop: Stop | None = None) -> Reply:
    """Answer the user's message in the open session or a new one, and
    return the reply.

    conversation_id is the message's conversation ID, files the IDs of the
    attachments it carries, in order, and quotes the things it quotes, which
    hear understands. names returns the confirmed names, or None;
    new_session returns a new session's ID; clock returns the time, an aware
    datetime; notices is the Notices port, which hears each change; keep is
    told the path of each file the message is about to carry, and raises
    OSError where it cannot be kept; recorded is told each message of the
    turn once it is recorded, as the memory holds it: the user's, before it
    is submitted, and then the reply; written is told the conversation ID
    once the reply is written, before the files presented in its turn are
    read; taken is given the message's time, and returns what the agent is
    told of it, or the empty text; hear is given quotes, and the message's
    conversation ID and time, and returns what the agent is told of them, or
    the empty text;
    unanswered is told where the message, once heard, ends with no reply
    recorded; opening returns what the agent is told as the provider's
    conversation begins, or the empty text; endings returns what it is told of
    how its replies before this one were ended, or the empty text, and is
    asked before anything is written; record_ended records how a message's
    run was ended, by its conversation ID, with the reply that is left of it
    or None, and returns that reply as the memory holds it: None where nobody
    keeps how one was ended, and what is left of it is then recorded as any
    reply; and stop is the word to end the message's run, None where nobody
    has one."""
    if names() is None:
        raise NoNames("the user's name and the agent's are not both "
                      "confirmed yet")
    files = _check(text, conversation_id, files)
    if not text.strip():
        text = ""
    ended_before = endings()
    description = self_description()
    attachments = _named(memory, files)
    session = memory.open_session()
    if session is None:
        session = new_session()
    context = memory.build_context(session)
    message = Message(session, clock(), "user", text, conversation_id,
                      attachments=attachments)
    try:
        for attachment in attachments:
            keep(attachment.path)
    except OSError as error:
        raise FileNotKept("a file of the message's was not kept") from error
    try:
        held = memory.record_message(message)
    except SessionClosed:
        session = new_session()
        context = memory.build_context(session)
        held = memory.record_message(replace(message, session=session))
    if held.created:
        notices.announce(MESSAGE)
    elif not _unanswered(memory, held):
        raise AlreadySent(held.message.session)
    recorded(held.message)
    for left in memory.turn_attachments(conversation_id):
        memory.forget_attachment(left.id)
    notices.announce(REPLY_BEGUN)
    replied = False
    try:
        quoting = hear(quotes, conversation_id, held.message.time)
        reply = provider.submit(
            Submission(session, _joined(description, context), text,
                       attachments=_attached(held.message.attachments),
                       taken=taken(held.message.time), quoting=quoting,
                       endings=ended_before, opening=opening(),
                       stop=Stop() if stop is None else stop),
            on_text)
        written(conversation_id)
        presented = memory.turn_attachments(conversation_id)
        record = memory.record_message if reply.ended is None else \
            functools.partial(record_ended or _as_any_other(memory),
                              conversation_id, reply.ended)
        if reply.text.strip() or presented:
            answer = _record_reply(record, Message(
                session, clock(), "agent",
                reply.text if reply.text.strip() else "",
                attachments=presented), new_session)
            replied = True
            notices.announce(MESSAGE)
            recorded(answer)
        elif reply.ended is not None:
            record(None)
        return reply
    finally:
        if not replied:
            unanswered()


def _named(memory: Memory, files: tuple[str, ...]
           ) -> tuple[Attachment, ...]:
    """The attachments a message names, read from the memory, in order.
    Raises AttachmentRefused for an ID no attachment the memory holds has,
    or that is not of a file's ID's form, which is never looked up."""
    named = []
    for id in files:
        held = memory.attachment(id) if is_id(id) else None
        if held is None:
            raise AttachmentRefused("a message names a file the memory "
                                    "holds no attachment for")
        named.append(held)
    return tuple(named)


def _attached(attachments: tuple[Attachment, ...]) -> tuple[Attached, ...]:
    """The files a message carries, as it is submitted with them."""
    return tuple(Attached(attachment.path, attachment.name,
                          attachment.media_type, attachment.bytes)
                 for attachment in attachments)


def _unanswered(memory: Memory, held: Recorded) -> bool:
    """Whether a message the memory already held has had nothing after it:
    it is the one recorded last, and its session has not been wrapped up.

    The open session is that of the message recorded last, so when both are
    so, the session is the one the Chat turn chose and built the context
    for."""
    return held.last and memory.open_session() == held.message.session


def _as_any_other(memory: Memory) -> Callable[
        [str, Ending, Message | None], Recorded | None]:
    """What records a reply that was ended where nobody keeps how it was: as
    any other, and nothing where nothing is left of it."""
    return lambda message, ending, reply: \
        None if reply is None else memory.record_message(reply)


def _record_reply(record: Callable[[Message], Recorded], reply: Message,
                  new_session: Callable[[], str]) -> Message:
    """Record the reply, by record, in its message's session, or once in a
    new session when that session was closed while the provider ran. Return
    it as the memory holds it."""
    try:
        return record(reply).message
    except SessionClosed:
        return record(replace(reply, session=new_session())).message


@functools.cache
def self_description() -> str:
    """Return the self-description, read once from the package, without its
    final line ending."""
    return resources.files(__package__).joinpath(SELF_DESCRIPTION) \
        .read_text(encoding="utf-8").rstrip("\n")


def _joined(description: str, context: SessionContext) -> str:
    """Return the session context as one text: the self-description first,
    then the memory's parts in the memory's order, stable parts first."""
    return BETWEEN_PARTS.join([description,
                               *(part.text for part in context.parts)])


def _check(text: object, conversation_id: object,
           files: object) -> tuple[str, ...]:
    """Raise MessageRefused for a message the memory would not take; else
    return its files' IDs."""
    if not isinstance(text, str):
        raise MessageRefused("a message's text is a string")
    if not isinstance(files, (tuple, list)) or \
            not all(isinstance(id, str) for id in files) or \
            len(set(files)) < len(files):
        raise MessageRefused("a message names its files by their IDs, each "
                             "once")
    if not text.strip() and not files:
        raise MessageRefused("a message's text holds more than white space, "
                             "or the message has files")
    if not isinstance(conversation_id, str):
        raise MessageRefused("a message's ID is a string")
    if not 1 <= len(conversation_id) <= ID_LENGTH:
        raise MessageRefused(f"a message's ID is 1 to {ID_LENGTH} "
                             f"characters long")
    if "\x00" in conversation_id:
        raise MessageRefused("a message's ID holds no NUL character")
    if conversation_id == FIRST_WORDS:
        raise MessageRefused(f"a message's ID is not {FIRST_WORDS}, which "
                             f"the agent's first words hold")
    for value, what in ((text, "a message's text"),
                        (conversation_id, "a message's ID")):
        if _half_pair(value):
            raise MessageRefused(f"{what} holds half of a surrogate pair, "
                                 f"which is not text",
                                 kind="invalid_character")
    return tuple(files)


def _half_pair(value: str) -> bool:
    return any("\ud800" <= character <= "\udfff" for character in value)
