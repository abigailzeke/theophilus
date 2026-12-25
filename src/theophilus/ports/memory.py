"""The Memory port: the interface that reaches the memory, with Mind
Palace behind it.

Its operations are the ones of Mind Palace's interface that Theophilus
uses, under the memory's own names. Opening is the adapter's job: at
first use it reads the Memory key through the Secret store port and
opens the memory with it.

Theophilus names each session, and the memory tells sessions apart by
that name alone. A session's ID is a string of 1 to 200 characters with
no NUL, the same on every message of the session and on its wrap-up. A
session whose wrap-up has begun takes no more messages, so an ID is never
given to a second session. After a restart, open_session returns the
session still open, if any.

A message may carry a conversation ID, the ID its sender gave it, so a
message sent twice is recorded once. An agent's message that no user's
message asked for carries a job: the name of what made it, which the
memory keeps with the message.

A message carries its attachments: files, each recorded in the memory
before its message, with an ID the caller gives it. A sent attachment,
from the user, waits for the user's message that names it; a presented
one, from the agent, carries its turn, the conversation ID of the user's
message being answered, and waits for that turn's reply. Recording a
message attaches the attachments it carries, by their IDs, in order, in
the message's own write. The memory keeps where each file's bytes lie as
a path, and never reads one: an attachment no message has named is
forgotten by whoever removes its file.

A session's consolidation has failed when no task of it is pending or
running and at least one has failed; its successors then wait. The
memory lists such sessions, and retries one at the user's press; nothing
retries it automatically. It also returns, for one session, its
consolidation state in the memory's own words, so the App says what the
memory says; when that consolidation began, so the App can say when the
session ended; and who requested it, the user or the schedule, which the
memory keeps with the session.

The memory refuses some calls, each with an error of its own:

  SessionClosed        a message to a session whose wrap-up has begun
  ConversationIdTaken  a message whose conversation ID another message
                       holds
  AttachmentRefused    a message that names an attachment it cannot,
                       and an attachment whose ID another holds
  NameTaken            a name another entity holds
  SearchRefused        a search it will not run
  TaskNotRunning       an answer, failure or release for a task that is
                       not running

An argument of the wrong type or form, which no caller should send,
raises TypeError or ValueError, and nothing is written. Every operation
raises MemoryUnavailable when the memory cannot be opened or used."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Protocol, runtime_checkable

# Who requests a session's wrap-up: the user ("Update now"), or the
# schedule, at the start of a day.
REQUESTERS = ("user", "schedule")


@dataclass(frozen=True)
class Parties:
    """The agent and the user, by the names the user confirmed."""
    agent: str
    user: str


@dataclass(frozen=True)
class Attachment:
    """A file that belongs to one message, or waits for it.

    id: the ID its caller gave it, a string of 1 to 200 characters with
    no NUL, like a conversation ID. direction: "sent", by the user, or
    "presented", by the agent. path: where its bytes lie, a string that is
    not empty and holds no NUL; the memory keeps it, and never reads it.
    name: 1 to 255 characters with no control character, "/" or "\\": the
    original name of a sent file, or the base name of a presented one.
    media_type: 1 to 255 characters with no control character. bytes: its
    size, from 0. time: when it was recorded, an aware datetime, kept as a
    message's time is. turn: for a presented one, the conversation ID of
    the user's message being answered; None for a sent one. width and
    height: a picture's, each from 1; None for any other file."""
    id: str
    direction: Literal["sent", "presented"]
    path: str
    name: str
    media_type: str
    bytes: int
    time: datetime
    turn: str | None = None
    width: int | None = None
    height: int | None = None


@dataclass(frozen=True)
class Message:
    """One message of a conversation.

    session: the ID of the session it belongs to. time: when it was sent,
    an aware datetime, which the memory keeps to the millisecond at its own
    UTC offset. sender: who sent it. text: exactly as written; the empty
    text of a message with no words, which has attachments.
    conversation_id: the ID its sender gave it, or None; a string of 1 to
    200 characters with no NUL, like a session's ID. job: the name of what
    made an agent's message that no user's message asked for, such as
    "first_words", or None. A job has more than white space, at most 200
    characters and no NUL, and only the agent's messages carry one.
    attachments: its files, in their order, none unless given. number: its
    number in the order in which the store that gave it recorded its
    messages, whatever the time of any: each of the memory's is one more than
    that of the message recorded before it, from 1. It is that store's to
    give, None for a message that none has recorded, and no part of what a
    message is, so two are compared without it, and one store's is never
    held against another's."""
    session: str
    time: datetime
    sender: Literal["user", "agent"]
    text: str
    conversation_id: str | None = None
    job: str | None = None
    attachments: tuple[Attachment, ...] = ()
    number: int | None = field(default=None, compare=False)


@dataclass(frozen=True)
class Recorded:
    """What record_message did.

    message is the message as the memory holds it. created is False when
    the memory already held its conversation ID and wrote nothing. A
    message already held comes back as first recorded, with its own
    session and time. last is whether it is the message recorded last, by
    its number and whatever the time of any: always so for one just created,
    and for one already held only where nothing was recorded after it."""
    message: Message
    created: bool
    last: bool = True


@dataclass(frozen=True)
class ContextPart:
    """One part of a session context: its name, its group, and its text,
    which opens with a heading of its own."""
    name: str
    group: Literal["stable", "changing"]
    text: str


@dataclass(frozen=True)
class SessionContext:
    """The parts a session starts from, in order, the stable parts
    first."""
    parts: tuple[ContextPart, ...]


@dataclass(frozen=True)
class SearchTool:
    """What the agent is told of the search tool: its description, and the
    JSON Schema of its arguments."""
    description: str
    schema: dict[str, Any]


@dataclass(frozen=True)
class Search:
    """One search of the memory: exactly one of entity, date, words and
    of, and before for the page after an earlier one."""
    entity: str | None = None
    date: str | None = None
    words: str | None = None
    of: str | None = None
    before: str | None = None


@dataclass(frozen=True)
class Row:
    """One row a search returns: its ID, its kind, its time (None for a row
    that is not a moment), and its text.

    A row of kind "more" ends a page when more rows remain; its ID, passed
    as before, returns the next page."""
    id: str
    kind: str
    time: datetime | None
    text: str


@dataclass(frozen=True)
class Task:
    """One task of the memory's task queue, as the memory hands it over.

    id; kind, the memory's own name for the step it runs, such as
    "extract", "decide", "update" or "rollup_day"; prompt, the whole
    prompt to send; schema, the JSON Schema of the expected answer; and
    attempt, from 1."""
    id: int
    kind: str
    prompt: str
    schema: dict[str, Any]
    attempt: int


@dataclass(frozen=True)
class FailedConsolidation:
    """A session whose consolidation has failed: the session's ID, and when
    its consolidation began, which is when it was wrapped up, an aware
    datetime at the memory's own UTC offset."""
    session: str
    begun: datetime


class SessionClosed(Exception):
    """The memory refused a message to a session whose wrap-up has begun.
    The session takes no more messages, and nothing is written."""


class ConversationIdTaken(Exception):
    """The memory refused a message whose conversation ID it holds on a
    message with another sender, text, job or attachments. A conversation
    ID names one message only, and nothing is written."""


class AttachmentRefused(Exception):
    """The memory refused an attachment: a message that names one no
    attachment is, one attached to another message, or one of the other
    sender's direction; or an attachment recorded with an ID another
    holds. Nothing is written."""


class NameTaken(Exception):
    """The memory refused the parties' names: another entity, neither the
    agent nor the user, holds one of them. Nothing is written, and the
    message gives the reason."""


class SearchRefused(Exception):
    """The memory refused a search: its arguments, or the ID of a row that
    does not exist. The message is worded for the Model."""


class TaskNotRunning(Exception):
    """The memory refused an answer, a failure or a release for a task that
    is not running: one that is pending, done, failed, or does not exist.
    Nothing is written."""


class MemoryUnavailable(Exception):
    """The memory cannot be opened or used.

    Its key is malformed or does not open it, its database is of another
    version, has failed or is gone, or it has been closed. Any operation
    may raise it, with the memory's own error as its cause, where it has
    one. The message says which, and never holds the key. reason says it in
    a word, which the log keeps instead of the message: "key_malformed",
    "wrong_key", "other_version", "database_failed", "missing" or "closed";
    None when not given."""

    def __init__(self, message: str = "", *,
                 reason: str | None = None) -> None:
        super().__init__(message)
        self.reason = reason


@runtime_checkable
class Memory(Protocol):
    """The Memory port."""

    def set_parties(self, parties: Parties) -> None:
        """Name the agent and the user, once the user confirms the names.

        The memory writes their entities and their relationship. A party
        already named is renamed and keeps its earlier name as another
        name. Raises NameTaken for a name another entity holds. Raises
        ValueError for a name that is not one line with something to show,
        or longer than 200 characters, and for two names that differ only
        in case or white space."""
        ...

    def build_context(self, session: str) -> SessionContext:
        """Return the session context: the parts the session starts from.

        The first call for a session builds them, and every later call
        returns them unchanged."""
        ...

    def record_message(self, message: Message) -> Recorded:
        """Record one message, the user's or the agent's, and return what
        was recorded.

        A message is recorded once. When the memory already holds its
        conversation ID on a message with the same sender, text, job and
        attachments, by their IDs in their order, in any session, nothing
        is written and the held message comes back with created False. The
        same conversation ID with another sender, text, job or attachments
        raises ConversationIdTaken. A message to a session whose wrap-up
        has begun raises SessionClosed.

        Its attachments are attached by their IDs alone, in their order,
        in the same write, and come back as the memory holds them. Each is
        one recorded and not yet attached: a sent one for the user's
        message, and a presented one for the agent's; or, for a message
        sent again, the ones it holds already, in the same order. Any other
        raises AttachmentRefused. A text of only white space is allowed
        with attachments, and kept as the empty text.

        Raises ValueError for: a text of only white space with no
        attachment; a time without a UTC offset; a conversation ID that is
        not 1 to 200 characters with no NUL; a job not of a job's form; a
        job on a user's message; and an attachment's ID not of an ID's
        form, or carried twice."""
        ...

    def record_attachment(self, attachment: Attachment) -> Attachment:
        """Record an attachment before its message, and return it as the
        memory holds it.

        A sent one carries no turn, and a presented one its turn. A
        presented one whose turn already holds one not yet attached at the
        same path is that one: nothing is written, and it comes back with
        its own ID, so a path presented twice in one turn is one
        attachment. An ID another attachment holds raises
        AttachmentRefused. Raises TypeError or ValueError for a field not
        of its form, as Attachment gives it."""
        ...

    def attachment(self, id: str) -> Attachment | None:
        """Return the attachment with this ID, attached or not, or None.

        Nothing is written. Raises ValueError for an ID not of an ID's
        form."""
        ...

    def turn_attachments(self, turn: str) -> tuple[Attachment, ...]:
        """Return the presented attachments of a turn not yet attached, in
        the order they were recorded: those its reply will carry.

        turn is the conversation ID of the user's message being answered.
        Nothing is written. Raises ValueError for one not of a
        conversation ID's form."""
        ...

    def unattached_attachments(
            self, older_than: datetime) -> tuple[Attachment, ...]:
        """Return the attachments, sent and presented, not yet attached and
        recorded before older_than, oldest first.

        older_than is an aware datetime, compared by the instant it names.
        Nothing is written. Raises ValueError for a time without a UTC
        offset."""
        ...

    def forget_attachment(self, id: str) -> bool:
        """Forget an attachment not yet attached, and return True.

        Returns False, writing nothing, when no attachment has this ID or
        it is attached, since an attached one is kept with its message.
        The memory removes no file. Raises ValueError for an ID not of an
        ID's form."""
        ...

    def read_messages(self, limit: int = 100,
                      before: str | None = None) -> tuple[Message, ...]:
        """Return at most limit messages (1 to 1,000) across every session.

        Newest first by sending time, then by recording order. With before,
        a conversation ID, returns only those older than the message that
        holds it, in the same order, for the page after an earlier one.
        Raises KeyError for a conversation ID no message holds, and
        ValueError for one not of a conversation ID's form. Messages
        recorded without a conversation ID are returned too. Each carries
        its session, so the App can show the open session's, its
        conversation ID, its job and its attachments, read with it."""
        ...

    def open_session(self, older_than: datetime | None = None) -> str | None:
        """Return the open session: the session of the message recorded last,
        by its number and whatever the time of any, unless it has been wrapped
        up.

        Returns None when the memory holds no message, or that message's
        session has been wrapped up. After a restart, this is how
        Theophilus learns the open session, from the memory alone: None
        means the next message starts a session with a new ID. With
        older_than, an aware datetime compared by the instant it names,
        returns the open session only where that same message is from before
        it."""
        ...

    def search_tool(self) -> SearchTool:
        """Return the search tool's description and the JSON Schema of its
        arguments, which the memory supplies."""
        ...

    def retrieve(self, search: Search) -> tuple[Row, ...]:
        """Run the search tool's search; return at most one page of rows,
        coarse before fine.

        Only reads. Raises SearchRefused for refused arguments or an ID no
        row has: among them, a search by no key or by more than one, and,
        by words, a before that is not the ID of a "more" row."""
        ...

    def begin_consolidation(
            self, session: str,
            requested_by: Literal["user", "schedule"] | None = None) -> None:
        """Request a session's wrap-up.

        The session is closed to new messages, and its consolidation's
        first task is queued. requested_by, "user" or "schedule", is kept
        with the session; with None, nothing is kept. Requested twice, it
        queues nothing more and keeps the first requester. For a session
        with no message, it does nothing, and the session stays open. The
        task cannot run until the parties are named: taken before then, it
        fails. Any other requested_by raises ValueError, and nothing is
        written."""
        ...

    def request_rollup(self,
                       kind: Literal["day", "week", "month", "year"]) -> int:
        """Queue the due rollups of one kind of period, oldest first, and
        return how many tasks were queued.

        Each is queued after the finer summaries it waits for. A period is
        due when it has ended, holds something, and has no current summary.
        One request queues at most a set number of tasks, and a repeated
        request is harmless. The Scheduler requests them."""
        ...

    def day_start_hour(self) -> int:
        """Return the hour a day starts, 0 to 23, in the process's time
        zone.

        It is the memory's own setting, 4 unless set. A day runs from that
        hour to the same hour the next morning, and the rollups and the
        session context count days that way. Nothing is written."""
        ...

    def recover_tasks(self) -> int:
        """Make every task left running pending again, counting no attempt,
        and return how many. The task runner calls it as it starts."""
        ...

    def next_task(self) -> Task | None:
        """Mark the next pending task running and return it.

        Returns None when none is pending or one is already running. A
        consolidation's task comes before any other."""
        ...

    def complete_task(self, task: int, text: str,
                      usage: dict[str, Any] | None = None) -> bool:
        """Record the answer to a running task: the model's text, and the
        call's usage as the provider reported it.

        A valid answer is stored, the work that follows it is queued, and
        returns True. A refused answer counts an attempt, and returns False.
        Raises TaskNotRunning for a task that is not running."""
        ...

    def fail_task(self, task: int, error: str,
                  usage: dict[str, Any] | None = None) -> None:
        """Record that the call for a running task was made and failed.

        Counts an attempt, with the error, and the call's usage as the
        provider reported it, if any. Raises TaskNotRunning for a task that
        is not running."""
        ...

    def release_task(self, task: int, error: str) -> None:
        """Record that the call for a running task was never made.

        The task is pending again, and no attempt is counted. Raises
        TaskNotRunning for a task that is not running."""
        ...

    def failed_consolidations(self) -> tuple[FailedConsolidation, ...]:
        """Return the sessions whose consolidation has failed, oldest first
        by when each began.

        That is every wrapped-up session whose consolidation has no task
        pending or running and at least one task failed, whether its
        attempts were used up or its prompt could not be built. Nothing is
        written."""
        ...

    def consolidation_state(
            self, session: str) -> Literal["pending", "done", "failed"] | None:
        """Return the state of a session's consolidation, read from its
        tasks.

        "pending" while any task is pending or running; otherwise "failed"
        when at least one has failed, as failed_consolidations would list
        the session; otherwise "done". Returns None before the session's
        wrap-up has begun, both for a session that holds messages and for
        one the memory has never seen. Nothing is written. Raises ValueError
        for a session ID that is not 1 to 200 characters with no NUL."""
        ...

    def consolidation_begun(self, session: str) -> datetime | None:
        """Return when a session's wrap-up began, or None.

        That is when its consolidation began, an aware datetime at the
        memory's own UTC offset. It is the same while pending, once done
        and once failed, and the same as failed_consolidations returns for a
        failed session. Returns None before the wrap-up has begun, both for
        a session that holds messages and for one the memory has never
        seen. Also None for a wrapped-up session whose time the memory's
        reads cannot reach exactly, so a time returned is never a guess.
        Nothing is written. Raises ValueError for a session ID that is not
        1 to 200 characters with no NUL."""
        ...

    def consolidation_requested_by(
            self, session: str) -> Literal["user", "schedule"] | None:
        """Return who requested a session's wrap-up, "user" or "schedule",
        as begin_consolidation kept it.

        Returns None before the wrap-up has begun, for a session the memory
        has never seen, and for one wrapped up with no one kept (as every
        session wrapped up before the memory kept this was), so it is never
        a guess. Nothing is written. Raises ValueError for a session ID that
        is not 1 to 200 characters with no NUL."""
        ...

    def retry_consolidation(self, session: str) -> bool:
        """Retry a session whose consolidation has failed.

        Makes every failed task of it pending again, its attempts cleared,
        so its chain resumes, and returns True. Returns False, changing
        nothing, for a session failed_consolidations would not list at that
        moment: not wrapped up, done, or with a task pending or running. Of
        two retries at once, each task is made pending once, so the second
        returns False unless the tasks failed again in between. A retry
        finds its session itself, not through failed_consolidations, so it
        can return True for a failed session that a list too short to show
        it leaves out. Raises ValueError for a session ID that is not 1 to
        200 characters with no NUL. Whoever retries wakes the task
        runner."""
        ...

    def close(self) -> None:
        """Close the memory. It is final: every other operation then raises
        MemoryUnavailable, and closing twice does nothing."""
        ...
