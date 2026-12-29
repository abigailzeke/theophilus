"""Fakes of the ports, for testing a use case against: in memory, and the
same on every run. Each keeps what it is given, for a test to read back,
and answers from what the test arranged. Task IDs count from 1, and
nothing depends on the clock."""

import io
import json
import re
import unicodedata
from collections.abc import Callable, Iterable
from copy import deepcopy
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta, timezone
from typing import Any, Literal

from theophilus.ports.files import (
    GONE,
    NOT_A_FILE,
    NOT_READ,
    OUTPUTS,
    REMOVED,
    UPLOADS,
    Opened,
    Output,
)
from theophilus.ports.files import is_id as is_file_id
from theophilus.ports.files import is_output
from theophilus.ports.log import LEVELS, Entry, Kept, Page, refused
from theophilus.ports.memory import (
    Attachment,
    AttachmentRefused,
    ConversationIdTaken,
    FailedConsolidation,
    MemoryUnavailable,
    Message,
    NameTaken,
    Parties,
    Recorded,
    REQUESTERS,
    Row,
    Search,
    SearchRefused,
    SearchTool,
    SessionClosed,
    SessionContext,
    Task,
    TaskNotRunning,
)
from theophilus.ports.provider import (
    Answer,
    ModelChoice,
    Reply,
    Submission,
    Usage,
)
from theophilus.ports.secret_store import ClientKey, ConversationKey, MemoryKey

# A refused answer or a failed call counts an attempt, and the second
# fails the task, as the memory's task queue does.
ATTEMPTS = 2

# The most messages one read gives, and the kinds of period a rollup is
# requested for, as the memory takes them.
READ_LIMIT = 1000
PERIODS = ("day", "week", "month", "year")

# The hour a day starts, as the memory sets it by default.
DAY_START = 4

# The time a wrap-up begins its consolidation at, unless a test sets
# another clock.
WRAPPED_UP_AT = datetime(2026, 12, 10, 21, 40, 3,
                         tzinfo=timezone(timedelta(hours=8)))

# The time a fake file is kept at, unless a test sets another clock.
CHANGED_AT = WRAPPED_UP_AT

# What the memory takes: a session's ID and a party's name of at most so
# many characters, a message from either sender, and a search's words of
# at most so many characters.
ID_LENGTH = 200
NAME_LENGTH = 200
SENDERS = ("user", "agent")
WORDS_LENGTH = 1000

# What it takes of an attachment: its direction, by the sender of the
# message that names it; a file's name and a media type of at most so many
# characters, a name with no character that parts a path; and a count of
# at most the largest whole number it keeps.
DIRECTIONS = {"user": "sent", "agent": "presented"}
FILE_TEXT_LENGTH = 255
SEPARATORS = "/\\"
LARGEST = 2 ** 63 - 1

# The keys of a search, and the kinds of row an ID names: rows of the
# record, which the fake holds only when a test arranged them, the periods,
# which always exist, by the digits of their first day, and the more row
# that ends a page.
KEYS = ("entity", "date", "words", "of")
RECORDS = ("entity", "relationship", "event", "episode", "message")
PERIOD_DIGITS = {"day": 8, "week": 8, "month": 6, "year": 4}
MORE = "more"

# Every line break a name may not hold, as the memory reads them.
LINE_BREAKS = frozenset("\n\r\v\f\x1c\x1d\x1e\x85  ")

# The characters that show nothing besides white space, the separators,
# the controls and the marks with no width of their own: the empty cell of
# Braille and the code points Unicode ignores by default, as the memory
# lists them, both ends of each range included.
BRAILLE_BLANK = "⠀"
IGNORABLE = (
    (0x00AD, 0x00AD), (0x034F, 0x034F), (0x061C, 0x061C), (0x115F, 0x1160),
    (0x17B4, 0x17B5), (0x180B, 0x180F), (0x200B, 0x200F), (0x202A, 0x202E),
    (0x2060, 0x206F), (0x3164, 0x3164), (0xFE00, 0xFE0F), (0xFEFF, 0xFEFF),
    (0xFFA0, 0xFFA0), (0xFFF0, 0xFFF8), (0x1BCA0, 0x1BCA3),
    (0x1D173, 0x1D17A), (0xE0000, 0xE0FFF),
)
SHOWING_NOTHING = frozenset({"Zs", "Zl", "Zp", "Cc", "Mn", "Me"})

# The task a wrap-up queues: its prompt opens with this line and holds the
# session's messages, and its answer is a JSON object. It cannot be built
# until the parties are named, and then it fails with this error.
CONSOLIDATION_PROMPT = "Read these messages of one session into the memory."
CONSOLIDATION_SCHEMA = {"type": "object"}
NOT_NAMED = "the agent and the user are not both named yet"

# The kind of the task a wrap-up queues, as the memory names its first step,
# and of a task a test queues, unless it names another.
CONSOLIDATION_KIND = "extract"
TASK_KIND = "task"

FENCES = ("```", "~~~")

SEARCH_TOOL = SearchTool(
    description="Reads more of the memory than this session started with. "
                "Give exactly one of entity, date, words or of.",
    schema={"type": "object",
            "properties": {key: {"type": "string"} for key in
                           ("entity", "date", "words", "of", "before")},
            "additionalProperties": False})

KEY = MemoryKey("0123456789abcdef" * 4)
CONVERSATION_KEY = ConversationKey("fedcba9876543210" * 4)
CLIENT_KEY = ClientKey("7e" * 32)

_ID = re.compile(r"([a-z]+):([0-9]+)", re.ASCII)
_DATE = re.compile(r"([0-9]{4})(?:-([0-9]{2})(?:-([0-9]{2}))?)?", re.ASCII)
_HALF_PAIR = re.compile("[\ud800-\udfff]")


@dataclass
class Queued:
    """A task as the fake memory holds it: its kind, its state, "pending",
    "running", "done" or "failed", the attempts counted, each error given,
    each usage given with an answer or a failure, the answer stored,
    whether it is a consolidation's, which puts it before any other and
    needs the parties named, and the session of that consolidation."""
    id: int
    prompt: str
    schema: dict[str, Any]
    kind: str = TASK_KIND
    state: str = "pending"
    attempts: int = 0
    errors: list[str] = field(default_factory=list)
    usages: list[dict[str, Any] | None] = field(default_factory=list)
    answer: str | None = None
    consolidation: bool = False
    session: str | None = None


class FakeMemory:
    """The Memory port, in memory, held to what the memory does wherever a
    use case could tell the difference.

    set_parties refuses, with NameTaken, a name that one of entities holds
    once the parties are named; before then, a party takes the entity that
    holds its name. build_context gives context to each session, kept at
    its first call. record_message records a message once: a message whose
    conversation ID it holds, with the same sender, text and job, comes
    back as it was held, with created False, in whatever session; with
    another sender, text or job, it is refused with ConversationIdTaken. It
    refuses, with SessionClosed, any other message to a session whose
    wrap-up has begun, a job on a user's message and one not of a job's
    form, and keeps a time to the millisecond. A message carries its
    attachments: record_attachment records one, unattached, and gives it
    back, or for a path presented twice in one turn the one held;
    record_message attaches those a message carries, by their IDs, each
    unattached and of its sender's direction, or the ones a message sent
    again holds, in the same order, and refuses any other with
    AttachmentRefused; it keeps a text of only white space with
    attachments as the empty text. attachment, turn_attachments and
    unattached_attachments read them as the memory does, and
    forget_attachment forgets one not yet attached. read_messages gives
    the messages recorded, newest first by their time and then by the
    order they were recorded, and with before, those older than the
    message that holds it, each with its attachments and its number in that
    order of recording, and open_session the session of the one recorded
    last while it is not wrapped up, and, given older_than, where that one
    is from before it. retrieve refuses what the memory refuses, as far as
    the rows arranged let it tell, and gives those rows to every other
    search. begin_consolidation closes a session that holds a
    message and queues one task, of the kind "extract", whose prompt holds
    the session's messages; taken before the parties are named, it fails.
    request_rollup gives rollup_tasks, as the number of tasks it queued,
    and queues none. day_start_hour gives day_start, 4 unless a test sets
    it. A wrap-up's consolidation begins at the time clock gives, a fixed
    time unless a test sets another; failed_consolidations gives each
    session whose consolidation's tasks are none pending or running and
    one at least failed, in the order they began, consolidation_state gives
    a session's consolidation's state, or None before its wrap-up,
    consolidation_begun when it began, or None before its wrap-up,
    consolidation_requested_by who begin_consolidation was given, "user"
    or "schedule", or None before its wrap-up and when it was given none,
    and
    retry_consolidation makes each failed session's failed tasks pending
    again, its attempts cleared. A test queues a task with add_task, of the kind "task" unless
    it names another, in a session's consolidation when it names one, and
    sets refusing to have
    complete_task refuse each answer; an answer that is not JSON is
    refused anyway. Every argument of the wrong type or form is a
    TypeError or a ValueError, as the memory raises them. Once closed,
    every operation but close raises MemoryUnavailable, the one error the
    memory raises for a key, a database or a memory that cannot be used:
    a test of a memory that cannot be used closes the fake.

    Where it still differs from the memory, a test must not rest on it:

    - An answer is checked only as JSON. The memory checks it against the
      task's schema, and refuses one that does not fit, counting an
      attempt. A test of an answer the memory would refuse sets refusing.
    - An answer stored queues nothing after it. The memory queues the work
      that follows it: SELECT, DECIDE and UPDATE after a wrap-up's first
      task. A test that needs a following task queues it with add_task.
    - request_rollup queues nothing, and gives rollup_tasks as its count.
      The memory queues the tasks it counts, and next_task then gives
      them. A test sets rollup_tasks for the count, and queues each task
      it needs with add_task.

    Kept for a test to read: the parties, the messages recorded as they
    were given, the attachments recorded and not forgotten, as held, the
    sessions whose context was requested and whose wrap-up was requested,
    and the kinds of rollup requested, in order, the searches, the tasks,
    and whether the memory was closed."""

    def __init__(self, context: SessionContext = SessionContext(()),
                 rows: Iterable[Row] = (),
                 search_tool: SearchTool = SEARCH_TOOL,
                 entities: Iterable[str] = ()) -> None:
        self.context = context
        self.rows = tuple(rows)
        self.tool = search_tool
        self.entities = list(entities)
        self.refusing = False
        self.rollup_tasks = 0
        self.day_start = DAY_START
        self.parties: Parties | None = None
        self.messages: list[Message] = []
        self.attachments: list[Attachment] = []
        self.contexts: list[str] = []
        self.wrap_ups: list[str] = []
        self.rollups: list[str] = []
        self.searches: list[Search] = []
        self.tasks: list[Queued] = []
        self.closed = False
        self.clock: Callable[[], datetime] = lambda: WRAPPED_UP_AT
        self._built: dict[str, SessionContext] = {}
        self._closed_sessions: set[str] = set()
        # When each session's consolidation began, in the order they began.
        self._begun: dict[str, datetime] = {}
        self._requested_by: dict[str, str] = {}
        # The attachments attached, by their IDs, each with the place in
        # messages of the message it is attached to.
        self._attached: dict[str, int] = {}

    def add_task(self, prompt: str, schema: dict[str, Any] | None = None,
                 kind: str = TASK_KIND, session: str | None = None) -> int:
        """Queues a task of the kind given, pending, and gives its ID. With
        session, the task is one of that session's consolidation, which
        must have begun: it comes before any other, and needs the parties
        named."""
        if session is not None and session not in self._begun:
            raise ValueError("that session's consolidation has not begun")
        return self._queue(prompt, dict(schema or {}),
                           consolidation=session is not None, kind=kind,
                           session=session)

    def set_parties(self, parties: Parties) -> None:
        self._check_open()
        keys = _party_keys(parties.agent, parties.user)
        held = [name for name in self.entities if _key(name) in keys]
        if held and self.parties is not None:
            raise NameTaken(f"that name is held by another entity, "
                            f"{held[0]!r}")
        # A party with no entity yet takes the one that holds its name.
        self.entities[:] = [name for name in self.entities
                            if _key(name) not in keys]
        self.parties = parties

    def build_context(self, session: str) -> SessionContext:
        self._check_open()
        _check_session(session)
        self.contexts.append(session)
        return self._built.setdefault(session, self.context)

    def record_message(self, message: Message) -> Recorded:
        self._check_open()
        _check_session(message.session)
        _kept_time(message.time)
        if not isinstance(message.sender, str):
            raise TypeError("a sender is a string")
        if message.sender not in SENDERS:
            raise ValueError('a sender is "user" or "agent"')
        if not isinstance(message.text, str):
            raise TypeError("a message's text is a string")
        named = _named(message.attachments)
        if not message.text.strip() and not named:
            raise ValueError("a message's text holds more than white space, "
                             "unless the message has an attachment")
        _check_whole(message.text, "a message's text")
        _check_job(message.job, message.sender)
        if message.conversation_id is not None:
            _check_id(message.conversation_id, "a conversation ID")
            for held in self.messages:
                if held.conversation_id != message.conversation_id:
                    continue
                if (held.sender, _words(held.text), held.job,
                        _named(held.attachments)) != \
                        (message.sender, _words(message.text), message.job,
                         named):
                    raise ConversationIdTaken(
                        "a message holds this conversation ID, with another "
                        "sender, text, job or attachments")
                return Recorded(self._held(held), created=False,
                                last=held is self.messages[-1])
        if message.session in self._closed_sessions:
            raise SessionClosed("a session whose consolidation has begun "
                                "takes no more messages")
        for id in named:
            held = self.attachment(id)
            if held is None or id in self._attached or \
                    held.direction != DIRECTIONS[message.sender]:
                raise AttachmentRefused(
                    "a message names only attachments not yet attached, "
                    "of its sender's direction")
        for id in named:
            self._attached[id] = len(self.messages)
        message = replace(message, number=len(self.messages) + 1)
        self.messages.append(message)
        return Recorded(self._held(message), created=True)

    def record_attachment(self, attachment: Attachment) -> Attachment:
        self._check_open()
        held = _checked_attachment(attachment)
        if held.direction == "presented":
            for waiting in self.turn_attachments(held.turn):
                if waiting.path == held.path:
                    return waiting
        if self.attachment(held.id) is not None:
            raise AttachmentRefused("an attachment holds this ID")
        self.attachments.append(held)
        return held

    def attachment(self, id: str) -> Attachment | None:
        self._check_open()
        _check_id(id, "an attachment's ID")
        return next((held for held in self.attachments if held.id == id),
                    None)

    def turn_attachments(self, turn: str) -> tuple[Attachment, ...]:
        self._check_open()
        _check_id(turn, "a turn")
        return tuple(held for held in self.attachments
                     if held.turn == turn and held.id not in self._attached)

    def unattached_attachments(
            self, older_than: datetime) -> tuple[Attachment, ...]:
        self._check_open()
        older_than = _kept_time(older_than)
        return tuple(sorted(
            (held for held in self.attachments
             if held.id not in self._attached and held.time < older_than),
            key=lambda held: held.time))

    def forget_attachment(self, id: str) -> bool:
        held = self.attachment(id)
        if held is None or id in self._attached:
            return False
        self.attachments.remove(held)
        return True

    def read_messages(self, limit: int = 100,
                      before: str | None = None) -> tuple[Message, ...]:
        self._check_open()
        if not isinstance(limit, int) or isinstance(limit, bool):
            raise TypeError("a limit is an int")
        if not 1 <= limit <= READ_LIMIT:
            raise ValueError(f"a limit is from 1 to {READ_LIMIT:,}")
        if before is not None:
            _check_id(before, "a conversation ID")
        kept = [self._held(message) for message in self.messages]
        newest = sorted(range(len(kept)), key=lambda at: (kept[at].time, at),
                        reverse=True)
        if before is not None:
            # Older than the message that holds it, by its time and then
            # by the order in which it was recorded, as the memory reads.
            held = next((at for at in range(len(kept))
                         if kept[at].conversation_id == before), None)
            if held is None:
                raise KeyError("no message holds that conversation ID")
            mark = (kept[held].time, held)
            newest = [at for at in newest if (kept[at].time, at) < mark]
        return tuple(kept[at] for at in newest[:limit])

    def open_session(self, older_than: datetime | None = None) -> str | None:
        self._check_open()
        if not self.messages:
            return None
        last = self._held(self.messages[-1])
        if last.session in self._closed_sessions:
            return None
        if older_than is not None and last.time >= older_than:
            return None
        return last.session

    def search_tool(self) -> SearchTool:
        self._check_open()
        return SearchTool(self.tool.description, deepcopy(self.tool.schema))

    def retrieve(self, search: Search) -> tuple[Row, ...]:
        self._check_open()
        self.searches.append(search)
        try:
            self._check_search(search)
        except (TypeError, ValueError) as refused:
            raise SearchRefused(str(refused)) from None
        return self.rows

    def begin_consolidation(
            self, session: str,
            requested_by: Literal["user", "schedule"] | None = None) -> None:
        self._check_open()
        _check_session(session)
        if requested_by not in (*REQUESTERS, None):
            raise ValueError('requested_by is "user", "schedule" or None')
        self.wrap_ups.append(session)
        if session in self._closed_sessions:
            return
        said = [message for message in self.messages
                if message.session == session]
        if not said:
            return
        self._closed_sessions.add(session)
        self._begun[session] = _kept_time(self.clock())
        if requested_by is not None:
            self._requested_by[session] = requested_by
        self._queue("\n\n".join([CONSOLIDATION_PROMPT] + [
            f"{message.sender}: {message.text}" for message in said]),
            dict(CONSOLIDATION_SCHEMA), consolidation=True,
            kind=CONSOLIDATION_KIND, session=session)

    def request_rollup(self,
                       kind: Literal["day", "week", "month", "year"]) -> int:
        self._check_open()
        if not isinstance(kind, str):
            raise TypeError("a rollup's kind is a string")
        if kind not in PERIODS:
            raise ValueError(f"a rollup's kind is one of {', '.join(PERIODS)}")
        self.rollups.append(kind)
        return self.rollup_tasks

    def day_start_hour(self) -> int:
        self._check_open()
        return self.day_start

    def recover_tasks(self) -> int:
        self._check_open()
        running = [queued for queued in self.tasks
                   if queued.state == "running"]
        for queued in running:
            queued.state = "pending"
        return len(running)

    def next_task(self) -> Task | None:
        self._check_open()
        if any(queued.state == "running" for queued in self.tasks):
            return None
        for queued in sorted(self.tasks,
                             key=lambda queued: (not queued.consolidation,
                                                 queued.id)):
            if queued.state != "pending":
                continue
            if queued.consolidation and self.parties is None:
                # Its prompt cannot be built: it fails, counting no
                # attempt.
                queued.errors.append(NOT_NAMED)
                queued.state = "failed"
                continue
            queued.state = "running"
            return Task(queued.id, queued.kind, queued.prompt,
                        deepcopy(queued.schema),
                        queued.attempts + 1)
        return None

    def complete_task(self, task: int, text: str,
                      usage: dict[str, Any] | None = None) -> bool:
        self._check_open()
        _check_task_id(task)
        if not isinstance(text, str):
            raise TypeError("an output is a string")
        _check_usage(usage)
        queued = self._running(task)
        queued.usages.append(usage)
        if self.refusing or not _is_json(text):
            self._counted(queued, "the answer was refused")
            return False
        queued.state = "done"
        queued.answer = text
        return True

    def fail_task(self, task: int, error: str,
                  usage: dict[str, Any] | None = None) -> None:
        self._check_open()
        _check_task_id(task)
        _check_error(error)
        _check_usage(usage)
        queued = self._running(task)
        queued.usages.append(usage)
        self._counted(queued, error)

    def release_task(self, task: int, error: str) -> None:
        self._check_open()
        _check_task_id(task)
        _check_error(error)
        queued = self._running(task)
        queued.errors.append(error)
        queued.state = "pending"

    def failed_consolidations(self) -> tuple[FailedConsolidation, ...]:
        self._check_open()
        return tuple(FailedConsolidation(session, begun)
                     for session, begun in self._begun.items()
                     if self._consolidation_state(session) == "failed")

    def consolidation_state(
            self, session: str) -> Literal["pending", "done", "failed"] | None:
        self._check_open()
        _check_session(session)
        if session not in self._begun:
            return None
        return self._consolidation_state(session)

    def consolidation_begun(self, session: str) -> datetime | None:
        self._check_open()
        _check_session(session)
        return self._begun.get(session)

    def consolidation_requested_by(
            self, session: str) -> Literal["user", "schedule"] | None:
        self._check_open()
        _check_session(session)
        return self._requested_by.get(session)

    def retry_consolidation(self, session: str) -> bool:
        self._check_open()
        _check_session(session)
        if session not in self._begun or \
                self._consolidation_state(session) != "failed":
            return False
        for queued in self.tasks:
            if queued.session == session and queued.state == "failed":
                queued.state = "pending"
                queued.attempts = 0
        return True

    def close(self) -> None:
        self.closed = True

    def _check_open(self):
        if self.closed:
            raise MemoryUnavailable("the memory is closed")

    def _held(self, message):
        """A message as the memory holds it: its time to the millisecond,
        its text of only white space the empty text, and its attachments
        as recorded, in its order."""
        return replace(_kept(message), text=_words(message.text),
                       attachments=tuple(
                           self.attachment(attachment.id)
                           for attachment in message.attachments))

    def _consolidation_state(self, session):
        """A session's consolidation's state, as the memory reads it from
        its tasks: pending while any is pending or running, then failed if
        any failed, and done otherwise."""
        states = {queued.state for queued in self.tasks
                  if queued.session == session}
        if states & {"pending", "running"}:
            return "pending"
        return "failed" if "failed" in states else "done"

    def _queue(self, prompt, schema, consolidation, kind, session=None):
        queued = Queued(len(self.tasks) + 1, prompt, schema, kind=kind,
                        consolidation=consolidation, session=session)
        self.tasks.append(queued)
        return queued.id

    def _running(self, task):
        for queued in self.tasks:
            if queued.id == task:
                if queued.state != "running":
                    raise TaskNotRunning(f"task {task} is {queued.state}, "
                                         "not running")
                return queued
        raise TaskNotRunning(f"no task has the id {task}")

    @staticmethod
    def _counted(queued, error):
        queued.attempts += 1
        queued.errors.append(error)
        queued.state = "failed" if queued.attempts >= ATTEMPTS else "pending"

    def _check_search(self, search):
        """Refuses, with a TypeError or a ValueError, what the memory
        refuses of a search: a value that is not a string, no key or more
        than one, a blank name, a date that is not one, words that hold no
        word, an ID that names no row the fake holds or no period, and, by
        words, a before that is not the ID of a more row."""
        given = {"entity": search.entity, "date": search.date,
                 "words": search.words, "of": search.of,
                 "before": search.before}
        for name, value in given.items():
            if value is not None:
                if not isinstance(value, str):
                    raise TypeError(f"{name} is a string")
                _check_whole(value, name)
        keys = [key for key in KEYS if given[key] is not None]
        if len(keys) != 1:
            raise ValueError("give exactly one of entity, date, words and of")
        [key] = keys
        if key == "entity" and not _key(search.entity):
            raise ValueError("entity is a name, and must hold more than white "
                             "space")
        if key == "date":
            _check_date(search.date)
        if key == "words":
            if len(search.words) > WORDS_LENGTH:
                raise ValueError(f"words may be at most {WORDS_LENGTH:,} "
                                 "characters long")
            if not any(character.isalnum() for character in search.words):
                raise ValueError("words holds no word to search for")
        if key == "of":
            self._check_id(search.of, "of")
        if search.before is None:
            return
        if search.before.startswith(f"{MORE}:"):
            if not any(row.id == search.before and row.kind == MORE
                       for row in self.rows):
                raise ValueError("before is not the ID of a more row this "
                                 "memory gave")
        elif key == "words":
            raise ValueError("by words, before is the ID of the more row "
                             "that ended the earlier call")
        else:
            self._check_id(search.before, "before")

    def _check_id(self, text, name):
        match = _ID.fullmatch(text)
        if not match:
            raise ValueError(f"{name} is {text!r}, which is not an ID")
        kind, digits = match.groups()
        if kind in PERIOD_DIGITS:
            _check_period(kind, digits, name)
            return
        if kind not in RECORDS:
            raise ValueError(f"{name} is {text}, and {kind} is not a kind of "
                             "row")
        if not any(row.id == text for row in self.rows):
            raise ValueError(f"no row has the ID {text}")


class FakeProvider:
    """The Provider port, in memory.

    submit gives replies, and background gives answers, in order: each a
    Reply or an Answer, or an exception, such as Unavailable or
    CallFailed, raised in its turn. With none left, a call raises
    LookupError. A reply streams to on_text, when it is given, word by
    word with the spaces kept, so that the pieces joined are its text.
    Kept for a test to read: every submission, and every prompt with its
    schema. models gives the choices it is given, "Default" first unless
    a test gives others. It reports no usage."""

    reports_usage = False

    def __init__(self, replies: Iterable[Reply | Exception] = (),
                 answers: Iterable[Answer | Exception] = (),
                 choices: Iterable[ModelChoice] = (
                     ModelChoice(None, "Default"),
                     ModelChoice("small", "Small"),
                     ModelChoice("large", "Large"))) -> None:
        self.replies = list(replies)
        self.answers = list(answers)
        self.choices = tuple(choices)
        self.submissions: list[Submission] = []
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def submit(self, submission: Submission,
               on_text: Callable[[str], None] | None = None) -> Reply:
        self.submissions.append(submission)
        reply = _next(self.replies, "reply")
        if on_text is not None:
            for piece in re.findall(r"\S+\s*|\s+", reply.text):
                on_text(piece)
        return reply

    def background(self, prompt: str, schema: dict[str, Any]) -> Answer:
        self.calls.append((prompt, schema))
        return _next(self.answers, "answer")

    def models(self) -> tuple[ModelChoice, ...]:
        return self.choices


class FakeSecretStore:
    """The Secret store port, in memory: it gives key, and counts its
    reads; it gives conversation_key, or raises it when it is an
    error; and it gives client_key, whichever module is asked for, and
    whichever of its clients."""

    def __init__(self, key: MemoryKey = KEY,
                 conversation_key: ConversationKey | Exception =
                 CONVERSATION_KEY,
                 client_key: ClientKey = CLIENT_KEY) -> None:
        self.key = key
        self.conversation_key = conversation_key
        self.client_key = client_key
        self.reads = 0

    def read_memory_key(self) -> MemoryKey:
        self.reads += 1
        return self.key

    def read_conversation_key(self) -> ConversationKey:
        if isinstance(self.conversation_key, Exception):
            raise self.conversation_key
        return self.conversation_key

    def read_client_key(self, id: str) -> ClientKey:
        return self.client_key

    def read_host_key(self, id: str) -> ClientKey:
        return self.client_key


class FakeUsageStore:
    """The Usage store port, in memory: it keeps usage, the last saved,
    and counts its reads. With failing set, an exception such as
    UsageUnavailable, each read and save raises it."""

    def __init__(self, usage: Usage | None = None,
                 failing: Exception | None = None) -> None:
        self.usage = usage
        self.failing = failing
        self.reads = 0

    def read(self) -> Usage | None:
        self.reads += 1
        if self.failing is not None:
            raise self.failing
        return self.usage

    def save(self, usage: Usage) -> None:
        if self.failing is not None:
            raise self.failing
        self.usage = usage


class FakeLog:
    """The Log port, in memory: every entry recorded is kept, in order,
    and read back as the port reads it, the newest first, with IDs from 1.
    An entry the port would refuse is kept in refused, with why, and not
    among entries, so that a test can assert that none was; with full set,
    every entry is dropped and counted, as a log that cannot keep them is.
    It folds no repeat, so that a test counts calls: folding is the
    adapter's alone."""

    def __init__(self) -> None:
        self.entries: list[Entry] = []
        self.refused: list[tuple[Entry, str]] = []
        self.full = False
        self.closed = False
        self._dropped = 0

    def record(self, entry: Entry) -> None:
        if self.full or self.closed:
            self._dropped += 1
            return
        why = refused(entry)
        if why is not None:
            self.refused.append((entry, why))
            self._dropped += 1
            return
        self.entries.append(entry)

    def named(self, component: str, name: str) -> list[Entry]:
        """The entries recorded under that component and name, in
        order."""
        return [entry for entry in self.entries
                if (entry.component, entry.name) == (component, name)]

    def names(self) -> list[tuple[str, str]]:
        """Each entry's component and name, in order."""
        return [(entry.component, entry.name) for entry in self.entries]

    def read(self, *, before=None, after=None, level="info",
             components=frozenset(), limit=100) -> Page:
        if not 1 <= limit <= 200:
            raise ValueError("a limit is from 1 to 200")
        least = LEVELS.index(level)
        found = [Kept(number, entry)
                 for number, entry in enumerate(self.entries, 1)
                 if LEVELS.index(entry.level) >= least
                 and (not components or entry.component in components)
                 and (before is None or number < before)
                 and (after is None or number > after)]
        found.reverse()
        page = tuple(found[:limit])
        return Page(page, page[-1].id if len(found) > limit else None,
                    min((entry.time for entry in self.entries),
                        default=None))

    def read_message(self, message_id, limit=1000):
        if not 1 <= limit <= 1001:
            raise ValueError("a limit is from 1 to 1,001")
        return tuple(Kept(number, entry)
                     for number, entry in enumerate(self.entries, 1)
                     if entry.message_id == message_id)[-limit:]

    def dropped(self) -> int:
        return self._dropped

    def close(self, timeout: float) -> None:
        self.closed = True


def _next(script, what):
    if not script:
        raise LookupError(f"the fake provider has no {what} left")
    given = script.pop(0)
    if isinstance(given, Exception):
        raise given
    return given


def _key(name):
    """A name's key, as the memory makes it: NFKC, case folded and NFKC
    again, each run of white space one space, and the ends trimmed."""
    folded = unicodedata.normalize(
        "NFKC", unicodedata.normalize("NFKC", name).casefold())
    return " ".join(folded.split())


def _shows_nothing(text):
    return all(character.isspace() or character == BRAILLE_BLANK
               or unicodedata.category(character) in SHOWING_NOTHING
               or any(low <= ord(character) <= high
                      for low, high in IGNORABLE)
               for character in text)


def _party_keys(agent, user):
    """The keys of the parties' names, or the TypeError or the ValueError
    with which the memory refuses them."""
    for name in (agent, user):
        if not isinstance(name, str):
            raise TypeError("a party's name is a string")
    for name in (agent, user):
        if not LINE_BREAKS.isdisjoint(name):
            raise ValueError("a party's name is one line, with no line "
                             "break")
        if _shows_nothing(name):
            raise ValueError("a party's name has something to show")
        if len(name) > NAME_LENGTH:
            raise ValueError(f"a party's name is at most {NAME_LENGTH} "
                             "characters long")
        if "\x00" in name:
            raise ValueError("a party's name holds no NUL character")
        _check_whole(name, "a party's name")
    keys = {_key(agent), _key(user)}
    if len(keys) == 1:
        raise ValueError("the agent and the user are two entities, whose "
                         "names differ by more than case and white space")
    return keys


def _check_session(session):
    _check_id(session, "a session")


def _check_id(value, name):
    """An ID made by the caller, a session's or a conversation ID: a
    string of 1 to ID_LENGTH characters with no NUL, and whole."""
    if not isinstance(value, str):
        raise TypeError(f"{name} is a string")
    if not 1 <= len(value) <= ID_LENGTH:
        raise ValueError(f"{name} is 1 to {ID_LENGTH} characters long")
    if "\x00" in value:
        raise ValueError(f"{name} holds no NUL character")
    _check_whole(value, name)


def _check_job(job, sender):
    """A message's job, as the memory takes it: None, or a string with
    more than white space, of at most NAME_LENGTH characters, with no NUL,
    and whole, on a message of the agent's alone."""
    if job is None:
        return
    if not isinstance(job, str):
        raise TypeError("a job is a string")
    if not job.strip():
        raise ValueError("a job holds more than white space")
    if len(job) > NAME_LENGTH:
        raise ValueError(f"a job is at most {NAME_LENGTH} characters long")
    if "\x00" in job:
        raise ValueError("a job holds no NUL character")
    _check_whole(job, "a job")
    if sender != "agent":
        raise ValueError("only the agent's words carry a job")


def _kept(message):
    """A message as the memory keeps it: its time to the millisecond."""
    return Message(message.session, _kept_time(message.time), message.sender,
                   message.text, message.conversation_id, message.job,
                   number=message.number)


def _words(text):
    """A message's text as the memory keeps it: the empty text when it
    holds only white space."""
    return text if text.strip() else ""


def _named(attachments):
    """The IDs of the attachments a message carries, in order, each of an
    ID's form and none twice."""
    named = tuple(attachment.id for attachment in attachments)
    for id in named:
        _check_id(id, "an attachment's ID")
    if len(set(named)) < len(named):
        raise ValueError("a message names each attachment once")
    return named


def _checked_attachment(attachment):
    """An attachment as the memory keeps it, its time to the millisecond,
    or the TypeError or the ValueError with which the memory refuses
    it."""
    _check_id(attachment.id, "an attachment's ID")
    if not isinstance(attachment.direction, str):
        raise TypeError("a direction is a string")
    if attachment.direction not in DIRECTIONS.values():
        raise ValueError('a direction is "sent" or "presented"')
    if attachment.direction == "presented":
        if attachment.turn is None:
            raise ValueError("a presented attachment carries its turn")
        _check_id(attachment.turn, "a turn")
    elif attachment.turn is not None:
        raise ValueError("a sent attachment carries no turn")
    if not isinstance(attachment.path, str):
        raise TypeError("a path is a string")
    if not attachment.path or "\x00" in attachment.path:
        raise ValueError("a path is not empty, and holds no NUL")
    _check_whole(attachment.path, "a path")
    _check_file_text(attachment.name, "a file's name", SEPARATORS)
    _check_file_text(attachment.media_type, "a media type")
    _check_count(attachment.bytes, "a size", 0)
    if (attachment.width is None) != (attachment.height is None):
        raise ValueError("a width and a height are given together")
    if attachment.width is not None:
        _check_count(attachment.width, "a width", 1)
        _check_count(attachment.height, "a height", 1)
    return replace(attachment, time=_kept_time(attachment.time))


def _check_file_text(value, name, also=""):
    if not isinstance(value, str):
        raise TypeError(f"{name} is a string")
    if not 1 <= len(value) <= FILE_TEXT_LENGTH:
        raise ValueError(f"{name} is 1 to {FILE_TEXT_LENGTH} characters "
                         "long")
    if any(unicodedata.category(character) == "Cc" or character in also
           for character in value):
        raise ValueError(f"{name} holds no control character, and no "
                         f"character of {also!r}")
    _check_whole(value, name)


def _check_count(value, name, least):
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{name} is an int")
    if not least <= value <= LARGEST:
        raise ValueError(f"{name} is from {least} to {LARGEST:,}")


def _check_whole(text, name):
    if _HALF_PAIR.search(text):
        raise ValueError(f"{name} holds half of a surrogate pair, which is "
                         "not text")


def _kept_time(time):
    """A time as the memory keeps it: to the millisecond, at a fixed UTC
    offset equal to its own."""
    if not isinstance(time, datetime):
        raise TypeError("a time is a datetime")
    offset = time.utcoffset()
    if offset is None:
        raise ValueError("a time carries its UTC offset")
    if offset % timedelta(minutes=1):
        raise ValueError("a UTC offset is a whole number of minutes")
    return datetime(time.year, time.month, time.day, time.hour, time.minute,
                    time.second, time.microsecond // 1000 * 1000,
                    timezone(offset))


def _check_date(text):
    match = _DATE.fullmatch(text)
    if not match:
        raise ValueError(f"date is {text!r}; a date is a day, YYYY-MM-DD, a "
                         "month, YYYY-MM, or a year, YYYY")
    year, month, day = match.groups()
    try:
        date(int(year), int(month or 1), int(day or 1))
    except ValueError:
        raise ValueError(f"date is {text}, which is not a date that "
                         "exists") from None


def _check_period(kind, digits, name):
    if len(digits) != PERIOD_DIGITS[kind]:
        raise ValueError(f"{name} names a {kind} by "
                         f"{PERIOD_DIGITS[kind]} digits")
    try:
        start = date(int(digits[:4]), int(digits[4:6] or 1),
                     int(digits[6:8] or 1))
    except ValueError:
        raise ValueError(f"{name} names a {kind} that does not "
                         "exist") from None
    if kind == "week" and start.weekday():
        raise ValueError(f"{name} names a week by a day that is not its "
                         "Monday")


def _check_task_id(task):
    if not isinstance(task, int) or isinstance(task, bool):
        raise TypeError("an id is an int")


def _check_error(error):
    if not isinstance(error, str):
        raise TypeError("an error is a string")


def _check_usage(usage):
    if usage is None:
        return
    if not isinstance(usage, dict):
        raise TypeError("a usage is a dict")
    try:
        json.dumps(usage, allow_nan=False)
    except (TypeError, ValueError) as error:
        raise ValueError(f"a usage is plain JSON: {error}") from None


def _is_json(text):
    """Whether an answer is one JSON value, alone or inside one code
    fence."""
    text = text.strip()
    if text.startswith(FENCES):
        lines = text.splitlines()
        if len(lines) < 2 or lines[-1].strip()[:3] not in FENCES:
            return False
        text = "\n".join(lines[1:-1])
    try:
        json.loads(text)
    except ValueError:
        return False
    return True


def _nanoseconds(time):
    """An aware datetime in nanoseconds since 1970, with none lost."""
    since = time - datetime(1970, 1, 1, tzinfo=timezone.utc)
    return since // timedelta(microseconds=1) * 1000


class FakeFiles:
    """The Files port, in memory: each file by its path, relative to the
    Workspace, with its bytes and when it was changed, the time clock
    gives as it is kept, a fixed time unless a test sets another.

    store keeps a sent file under uploads/ as the port names it, or
    nothing when reading its pieces raises or a file holds its name; put
    keeps any other file a test arranges, under uploads/ or not. A path
    names a file the fake holds, as it was given; resolve gives it back,
    and open gives its bytes. waiting holds the paths of the files that wait
    for their messages, as each that store keeps does until keep; remove
    removes one of those alone;
    outputs lists each under outputs/, by the same spelling, or the newest
    of them, with those of the last one's instant, open_output
    opens one there, but those of unreadable, and remove_output removes one,
    a path some file lies under being a folder.
    Whether a file lies under uploads/ is decided by its path's spelling,
    sent's alone: the one place the port's rule is a spelling, since the
    fake has no file system to ask what a folder is, and its paths are the
    ones it gave.
    unfinished holds the temporary files a test says a store cut off
    left, which clear_unfinished removes. Kept for a test to read: the
    files, those that wait, and each path removed, in order."""

    def __init__(self) -> None:
        self.files: dict[str, tuple[bytes, datetime]] = {}
        self.waiting: set[str] = set()
        self.unfinished: list[str] = []
        self.removed: list[str] = []
        self.unreadable: set[str] = set()
        self.clock: Callable[[], datetime] = lambda: CHANGED_AT

    def put(self, path: str, data: bytes = b"",
            changed: datetime | None = None) -> str:
        """Keep a file a test arranges, and give its path."""
        self.files[path] = (data, self.clock() if changed is None
                            else changed)
        return path

    def store(self, pieces: Iterable[bytes], id: str, extension: str,
              day: date) -> str:
        if not is_file_id(id):
            raise ValueError("a file's ID is of new_id's form")
        if not re.fullmatch(r"[a-z0-9]{1,10}", extension):
            raise ValueError("an extension is 1 to 10 lower-case letters "
                             "and digits")
        data = b"".join(pieces)
        path = f"{UPLOADS}/{day.isoformat()}/{id}.{extension}"
        if path in self.files:
            raise FileExistsError("a file holds that name")
        self.waiting.add(path)
        return self.put(path, data)

    def resolve(self, path: str) -> str | None:
        return path if path in self.files else None

    def open(self, path: str) -> Opened | None:
        if path not in self.files:
            return None
        data, changed = self.files[path]
        return Opened(io.BytesIO(data), len(data), _nanoseconds(changed))

    def sent(self, path: str) -> bool:
        return path in self.files and path.startswith(f"{UPLOADS}/")

    def keep(self, path: str) -> bool:
        waited = path in self.waiting
        self.waiting.discard(path)
        return waited

    def remove(self, path: str) -> bool:
        if not self.sent(path) or not self.keep(path):
            return False
        del self.files[path]
        self.removed.append(path)
        return True

    def outputs(self, newest: int | None = None) -> tuple[Output, ...]:
        listed = tuple(Output(path, len(data), _nanoseconds(changed))
                       for path, (data, changed) in sorted(self.files.items())
                       if is_output(path))
        if newest is None or len(listed) <= newest:
            wanted = listed
        else:
            last = sorted((each.changed for each in listed),
                          reverse=True)[newest - 1]
            wanted = tuple(each for each in listed if each.changed >= last)
        return wanted if newest is None else tuple(sorted(
            wanted, key=lambda each: each.changed, reverse=True))

    def open_output(self, path: str) -> Opened | str:
        return self._no_output(path) or (
            NOT_READ if path in self.unreadable else self.open(path))

    def remove_output(self, path: str) -> str:
        why = self._no_output(path)
        if why is None:
            del self.files[path]
            self.removed.append(path)
        return why or REMOVED

    def _no_output(self, path: str) -> str | None:
        """Why no file under outputs/ is at path, or None when one is: a
        folder of the fake is a path some file lies under."""
        if not is_output(path) or any(each.startswith(f"{path}/")
                                      for each in self.files):
            return NOT_A_FILE
        return None if path in self.files else GONE

    def clear_unfinished(self) -> int:
        cleared = len(self.unfinished)
        self.unfinished.clear()
        return cleared


class FakeNotices:
    """The Notice port: keeps each kind announced, in order, and numbers
    each from 1; never raises, as the port has it. watch has a test called
    at each announcement, to see what the fakes hold as it is made."""

    def __init__(self) -> None:
        self.kinds: list[str] = []
        self.watchers: list[Callable[[str], None]] = []

    def announce(self, kind: str) -> int:
        self.kinds.append(kind)
        for watcher in self.watchers:
            watcher(kind)
        return len(self.kinds)

    def watch(self, watcher: Callable[[str], None]) -> None:
        self.watchers.append(watcher)
