"""The Memory port: the interface that reaches the memory, with Mind
Palace behind it (docs/theophilus.md, 4 and 5.3).

Its operations are the ones of Mind Palace's interface that Theophilus
uses, under the memory's own names (docs/mind-palace.md, 5.2). Opening is
the adapter's job: at first use it reads the Memory key through the
Secret store port and opens the memory with it.

Theophilus names each session, and the memory tells sessions apart by
that name alone. A session's ID is a string of 1 to 200 characters with
no NUL, the same on every message of the session and on its wrap-up. A
session whose wrap-up has begun takes no more messages, so an ID is never
given to a second session. After a restart, open_session returns the
session still open, if any.

A message may carry a conversation ID, the ID its sender gave it, so a
message sent twice is recorded once (docs/mind-palace.md, 8.1). An
agent's message that no user's message asked for carries a job: the name
of what made it, which the memory keeps with the message.

A session's consolidation has failed when no task of it is pending or
running and at least one has failed; its successors then wait
(docs/mind-palace.md, 8.4 and 8.5). The memory lists such sessions, and
retries one at the user's press; nothing retries it automatically. It
also returns, for one session, its consolidation state in the memory's
own words, so the App says what the memory says; when that consolidation
began, so the App can say when the session ended; and who requested it,
the user or the schedule, which the memory keeps with the session.

The memory refuses some calls, each with an error of its own:

  SessionClosed        a message to a session whose wrap-up has begun
  ConversationIdTaken  a message whose conversation ID another message
                       holds
  NameTaken            a name another entity holds
  SearchRefused        a search it will not run
  TaskNotRunning       an answer, failure or release for a task that is
                       not running

An argument of the wrong type or form, which no caller should send,
raises TypeError or ValueError, and nothing is written. Every operation
raises MemoryUnavailable when the memory cannot be opened or used."""

from dataclasses import dataclass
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
class Message:
    """One message of a conversation.

    session: the ID of the session it belongs to. time: when it was sent,
    an aware datetime, which the memory keeps to the millisecond at its own
    UTC offset. sender: who sent it. text: exactly as written.
    conversation_id: the ID its sender gave it, or None; a string of 1 to
    200 characters with no NUL, like a session's ID. job: the name of what
    made an agent's message that no user's message asked for, such as
    "first_words", or None. A job has more than white space, at most 200
    characters and no NUL, and only the agent's messages carry one.

    Design: mind-palace.md 8.1."""
    session: str
    time: datetime
    sender: Literal["user", "agent"]
    text: str
    conversation_id: str | None = None
    job: str | None = None


@dataclass(frozen=True)
class Recorded:
    """What record_message did.

    message is the message as the memory holds it. created is False when
    the memory already held its conversation ID and wrote nothing. A
    message already held comes back as first recorded, with its own
    session and time.

    Design: mind-palace.md 5.2, 8.1."""
    message: Message
    created: bool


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
    attempt, from 1.

    Design: mind-palace.md 6.1, 8.4."""
    id: int
    kind: str
    prompt: str
    schema: dict[str, Any]
    attempt: int


@dataclass(frozen=True)
class FailedConsolidation:
    """A session whose consolidation has failed: the session's ID, and when
    its consolidation began, which is when it was wrapped up, an aware
    datetime at the memory's own UTC offset.

    Design: mind-palace.md 6.1.1, 8.4, 8.5."""
    session: str
    begun: datetime


class SessionClosed(Exception):
    """The memory refused a message to a session whose wrap-up has begun.
    The session takes no more messages, and nothing is written.

    Design: mind-palace.md 8.1."""


class ConversationIdTaken(Exception):
    """The memory refused a message whose conversation ID it holds on a
    message with another sender or text. A conversation ID names one
    message only, and nothing is written.

    Design: mind-palace.md 8.1."""


class NameTaken(Exception):
    """The memory refused the parties' names: another entity, neither the
    agent nor the user, holds one of them. Nothing is written, and the
    message gives the reason.

    Design: mind-palace.md 5.2, 8.1."""


class SearchRefused(Exception):
    """The memory refused a search: its arguments, or the ID of a row that
    does not exist. The message is worded for the Model.

    Design: mind-palace.md 5.2, 5.4."""


class TaskNotRunning(Exception):
    """The memory refused an answer, a failure or a release for a task that
    is not running: one that is pending, done, failed, or does not exist.
    Nothing is written.

    Design: mind-palace.md 8.4."""


class MemoryUnavailable(Exception):
    """The memory cannot be opened or used.

    Its key is malformed or does not open it, its database is of another
    version or has failed, or it has been closed. Any operation may raise
    it, with the memory's own error as its cause. The message says which,
    and never holds the key. reason says it in a word, which the log keeps
    instead of the message: "key_malformed", "wrong_key", "other_version",
    "database_failed" or "closed"; None when not given.

    Design: mind-palace.md 5.2, 8.7; theophilus.md 8.2."""

    def __init__(self, message: str = "", *,
                 reason: str | None = None) -> None:
        super().__init__(message)
        self.reason = reason


@runtime_checkable
class Memory(Protocol):
    """The Memory port.

    Design: theophilus.md 4, 5.3; mind-palace.md 5.2."""

    def set_parties(self, parties: Parties) -> None:
        """Name the agent and the user, once the user confirms the names.

        The memory writes their entities and their relationship. A party
        already named is renamed and keeps its earlier name as another
        name. Raises NameTaken for a name another entity holds. Raises
        ValueError for a name that is not one line with something to show,
        or longer than 200 characters, and for two names that differ only
        in case or white space.

        Design: theophilus.md 5.3; mind-palace.md 5.2, 8.1."""
        ...

    def build_context(self, session: str) -> SessionContext:
        """Return the session context: the parts the session starts from.

        The first call for a session builds them, and every later call
        returns them unchanged.

        Design: theophilus.md 5.3, 6.1; mind-palace.md 5.2, 5.3."""
        ...

    def record_message(self, message: Message) -> Recorded:
        """Record one message, the user's or the agent's, and return what
        was recorded.

        A message is recorded once. When the memory already holds its
        conversation ID on a message with the same sender, text and job, in
        any session, nothing is written and the held message comes back
        with created False. The same conversation ID with another sender,
        text or job raises ConversationIdTaken. A message to a session whose
        wrap-up has begun raises SessionClosed. Raises ValueError for: a
        text of only white space; a time without a UTC offset; a
        conversation ID that is not 1 to 200 characters with no NUL; a job
        not of a job's form; and a job on a user's message.

        Design: theophilus.md 5.3, 6.1; mind-palace.md 5.2, 8.1."""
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
        conversation ID and its job.

        Design: theophilus.md 5.1; mind-palace.md 5.2."""
        ...

    def open_session(self) -> str | None:
        """Return the open session: the newest message's session, unless it
        has been wrapped up.

        Returns None when the memory holds no message, or the newest
        message's session has been wrapped up. After a restart, this is how
        Theophilus learns the open session, from the memory alone: None
        means the next message starts a session with a new ID.

        Design: theophilus.md 5.1, 5.3; mind-palace.md 5.2, 8.1."""
        ...

    def search_tool(self) -> SearchTool:
        """Return the search tool's description and the JSON Schema of its
        arguments, which the memory supplies.

        Design: theophilus.md 5.2; mind-palace.md 3."""
        ...

    def retrieve(self, search: Search) -> tuple[Row, ...]:
        """Run the search tool's search; return at most one page of rows,
        coarse before fine.

        Only reads. Raises SearchRefused for refused arguments or an ID no
        row has: among them, a search by no key or by more than one, and,
        by words, a before that is not the ID of a "more" row.

        Design: theophilus.md 5.2, 6.2.1; mind-palace.md 5.2, 5.4."""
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
        written.

        Design: theophilus.md 5.3, 6.2.3; mind-palace.md 5.2, 6.1.1."""
        ...

    def request_rollup(self,
                       kind: Literal["day", "week", "month", "year"]) -> int:
        """Queue the due rollups of one kind of period, oldest first, and
        return how many tasks were queued.

        Each is queued after the finer summaries it waits for. A period is
        due when it has ended, holds something, and has no current summary.
        One request queues at most a set number of tasks, and a repeated
        request is harmless. The Scheduler requests them.

        Design: theophilus.md 1; mind-palace.md 5.2, 5.5."""
        ...

    def day_start_hour(self) -> int:
        """Return the hour a day starts, 0 to 23, in the process's time
        zone.

        It is the memory's own setting, 4 unless set. A day runs from that
        hour to the same hour the next morning, and the rollups and the
        session context count days that way. Nothing is written.

        Design: theophilus.md 5.3; mind-palace.md 8.3, 8.6."""
        ...

    def recover_tasks(self) -> int:
        """Make every task left running pending again, counting no attempt,
        and return how many. The task runner calls it as it starts.

        Design: theophilus.md 5.3; mind-palace.md 8.4."""
        ...

    def next_task(self) -> Task | None:
        """Mark the next pending task running and return it.

        Returns None when none is pending or one is already running. A
        consolidation's task comes before any other.

        Design: theophilus.md 5.3, 6.2.3; mind-palace.md 5.2, 8.4."""
        ...

    def complete_task(self, task: int, text: str,
                      usage: dict[str, Any] | None = None) -> bool:
        """Record the answer to a running task: the model's text, and the
        call's usage as the provider reported it.

        A valid answer is stored, the work that follows it is queued, and
        returns True. A refused answer counts an attempt, and returns False.
        Raises TaskNotRunning for a task that is not running.

        Design: theophilus.md 6.2.3; mind-palace.md 5.2, 8.4, 8.5."""
        ...

    def fail_task(self, task: int, error: str,
                  usage: dict[str, Any] | None = None) -> None:
        """Record that the call for a running task was made and failed.

        Counts an attempt, with the error, and the call's usage as the
        provider reported it, if any. Raises TaskNotRunning for a task that
        is not running.

        Design: theophilus.md 5.3; mind-palace.md 5.2, 8.4."""
        ...

    def release_task(self, task: int, error: str) -> None:
        """Record that the call for a running task was never made.

        The task is pending again, and no attempt is counted. Raises
        TaskNotRunning for a task that is not running.

        Design: theophilus.md 5.3; mind-palace.md 5.2, 8.4."""
        ...

    def failed_consolidations(self) -> tuple[FailedConsolidation, ...]:
        """Return the sessions whose consolidation has failed, oldest first
        by when each began.

        That is every wrapped-up session whose consolidation has no task
        pending or running and at least one task failed, whether its
        attempts were used up or its prompt could not be built. Nothing is
        written.

        Design: mind-palace.md 5.2, 6.1.1, 8.4, 8.5."""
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
        for a session ID that is not 1 to 200 characters with no NUL.

        Design: mind-palace.md 5.2, 6.1.1, 8.4."""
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
        1 to 200 characters with no NUL.

        Design: theophilus.md 5.1, 5.3; mind-palace.md 5.2, 6.1.1."""
        ...

    def consolidation_requested_by(
            self, session: str) -> Literal["user", "schedule"] | None:
        """Return who requested a session's wrap-up, "user" or "schedule",
        as begin_consolidation kept it.

        Returns None before the wrap-up has begun, for a session the memory
        has never seen, and for one wrapped up with no one kept (as every
        session wrapped up before the memory kept this was), so it is never
        a guess. Nothing is written. Raises ValueError for a session ID that
        is not 1 to 200 characters with no NUL.

        Design: theophilus.md 5.1, 5.3; mind-palace.md 5.2, 6.1.1."""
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
        200 characters with no NUL. Whoever retries wakes the task runner.

        Design: mind-palace.md 5.2, 8.4, 8.5."""
        ...

    def close(self) -> None:
        """Close the memory. It is final: every other operation then raises
        MemoryUnavailable, and closing twice does nothing.

        Design: mind-palace.md 5.2."""
        ...
