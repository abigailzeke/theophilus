"""The Memory port's adapter for Mind Palace, the library that keeps the
memory in the Memory database.

At first use it reads the Memory key through the Secret store port and
opens Mind Palace with the directory, the key and the store adapter's
name; close closes it. Each operation is Mind Palace's of the same name.
The adapter translates the port's values to Mind Palace's and back, and
each Mind Palace refusal the port names into the port's error. It holds
nothing of its own but the open memory, and which message that recorded
last. Besides the composition root, it is the only module of the package
that imports mindpalace.

Refused messages. Mind Palace raises one error, WriteRefusedError, for a
conversation ID held by another message, for a session whose
consolidation has begun, and for an attachment the message cannot name,
attached already or of the other direction; and NotFoundError for an
attachment it does not hold. It checks the ID first: a message whose ID it
holds with the same sender, text, job and attachments comes back, even in
a closed session. Then the session, and then the attachments. So a
refused message whose ID the memory holds was refused for its ID
(ConversationIdTaken); any other, for its session when that session's
consolidation has begun (SessionClosed), and otherwise for an attachment
(AttachmentRefused). After the refusal, reads tell the cases apart: one
that refuses an unknown ID asks whether the memory holds it, and the
session's consolidation is read; never the refusal's words. A message's
job is passed to Mind Palace and read back as is, and Mind Palace checks
its form; so are its text and its attachments, which come back as the
memory keeps them.

Failed consolidations. Mind Palace has no read that returns a
consolidation's session or start time, so they are pieced together from
its public reads:

  which    the failed tasks, from its task listing, each with its
           consolidation, kept where consolidation returns "failed"
  session  the conversation's messages, read back a page at a time,
           newest first, until consolidation_of finds each such
           consolidation for a session named on a message
  begun    when the consolidation's first task was created; its wrap-up
           stamps that task with the same instant as the consolidation

The task listing returns at most TASK_LIMIT tasks, newest first, with no
later page. So a failed task older than the newest TASK_LIMIT failed
tasks is not seen. A start time is exact while the consolidation's first
task is among the newest TASK_LIMIT; for an older one, it is the time of
its oldest task the listing returns. Messages are paged by conversation
ID, which every user's message carries.

One session's state is Mind Palace's own: its consolidation, by
consolidation_of, and that consolidation's state, "pending", "failed" or
"done", by consolidation.

One session's start time comes from the same listing, since
consolidation returns the state and its counts but no time. It is the
creation time of its own task with the lowest ID, once the listing holds
every task of it. The listing is whole for a consolidation when it holds
as many done tasks, and as many pending or running, as consolidation
counts, and the oldest failed one, if any. Since the listing is the
newest TASK_LIMIT tasks by ID, every later failed task is in it too.
Otherwise no time is returned, rather than a later task's. The listing is
read between two readings of the counts, and again, at most BEGUN_TRIES
times, while the counts differ, as when the Worker moves the chain on.

A retry holds a lock of the adapter's own. Under it, it reads the
consolidation's state again and calls retry_task for each failed task:
the oldest, which consolidation names, and the others the listing
returns. So of two retries at once, each task is made pending once, and
the second finds the consolidation pending.

A memory that cannot be opened or used raises MemoryUnavailable from
every operation, with Mind Palace's error as its cause: a malformed or
wrong key, a database of another version or one that fails, or a closed
memory. Mind Palace makes a memory where it finds none, so whether it may
is asked before each opening, and one that may not be is unavailable, with
no cause. What the Secret store port raises when it cannot return the key
passes through unchanged, as do the TypeErrors and ValueErrors of an
argument Mind Palace refuses."""

import copy
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Literal, NamedTuple

from mindpalace import (
    RETRIEVE_DESCRIPTION,
    RETRIEVE_SCHEMA,
    ClosedError,
    InvalidKeyError,
    MindPalace,
    NotFoundError,
    SchemaVersionError,
    StorageError,
    WriteRefusedError,
    WrongKeyError,
)
from theophilus.ports.memory import (
    Attachment,
    AttachmentRefused,
    ContextPart,
    ConversationIdTaken,
    FailedConsolidation,
    MemoryUnavailable,
    Message,
    NameTaken,
    Parties,
    Recorded,
    Row,
    Search,
    SearchRefused,
    SearchTool,
    SessionClosed,
    SessionContext,
    Task,
    TaskNotRunning,
)
from theophilus.ports.secret_store import SecretStore

# The store adapter Mind Palace opens the Memory database with.
STORE = "sqlite"

# The most tasks Mind Palace's listing returns, and the most messages in a
# page of the conversation.
TASK_LIMIT = 1000
PAGE = 1000

# The most readings of a consolidation's tasks for one start-time read,
# while its counts change under them.
BEGUN_TRIES = 3

# The memory once closed. Closing is final, even before first use.
_CLOSED = object()

# Mind Palace's errors for a memory that cannot be opened or used, each
# with MemoryUnavailable's message for it. None of their messages holds
# the key.
_UNAVAILABLE = {
    InvalidKeyError: "the Memory key is malformed",
    WrongKeyError: "the Memory key does not open the memory",
    SchemaVersionError: "the memory's database is of another version",
    StorageError: "the memory's database failed",
    ClosedError: "the memory is closed",
}

# The same errors, each with the word for MemoryUnavailable's reason.
_REASONS = {
    InvalidKeyError: "key_malformed",
    WrongKeyError: "wrong_key",
    SchemaVersionError: "other_version",
    StorageError: "database_failed",
    ClosedError: "closed",
}


class _Last(NamedTuple):
    """The message recorded last: its ID, which grows in the order of
    recording, its session and its time."""
    id: int
    session: str
    time: datetime


class MindPalaceMemory:
    """The Memory port, with Mind Palace opened on directory at first use,
    with the key from secret_store. may_open returns whether it may be,
    which is False where one should be there and would be made anew. Safe to
    call from several threads, as Mind Palace is.

    Mind Palace gives its messages by their times alone, which a clock that
    was set can put in another order than they were recorded in. So the
    message recorded last, which says which session is open, is found by its
    ID, once, in the whole conversation, and known from then on as each is
    recorded, since nothing else records one while this is open."""

    def __init__(self, directory: Path, secret_store: SecretStore, *,
                 store: str = STORE,
                 may_open: Callable[[], bool] = lambda: True) -> None:
        self._directory = Path(directory)
        self._secret_store = secret_store
        self._store = store
        self._may_open = may_open
        self._palace: Any = None
        self._opening = threading.Lock()
        self._retrying = threading.Lock()
        # The message recorded last, None until one is recorded or looked
        # for; the lock is held as it is replaced.
        self._last: _Last | None = None
        self._recording = threading.Lock()

    def set_parties(self, parties: Parties) -> None:
        with self._open() as palace:
            try:
                palace.set_parties(parties.agent, parties.user)
            except WriteRefusedError as refused:
                raise NameTaken(str(refused)) from refused

    def build_context(self, session: str) -> SessionContext:
        with self._open() as palace:
            parts = palace.build_context(session)
        return SessionContext(tuple(ContextPart(part.name, part.group,
                                                part.text)
                                    for part in parts))

    def record_message(self, message: Message) -> Recorded:
        with self._open() as palace:
            try:
                recorded = palace.record_message(
                    message.session, message.time, message.sender,
                    message.text, job=message.job,
                    conversation_id=message.conversation_id,
                    attachments=tuple(attachment.id for attachment
                                      in message.attachments))
            except NotFoundError as unknown:
                raise AttachmentRefused(str(unknown)) from unknown
            except WriteRefusedError as refused:
                # The refusal and the reads are separate calls, so a message
                # with the same ID recorded between them would make a
                # closed session read as a taken ID, and a wrap-up between
                # them a refused attachment as a closed session. Neither can
                # happen while one message is answered at a time, as the API
                # server ensures: nothing else records a message with an ID,
                # and the Chat turn, First words and every wrap-up each hold
                # the turn.
                if message.conversation_id is not None and \
                        _holds(palace, message.conversation_id):
                    raise ConversationIdTaken(str(refused)) from refused
                if palace.consolidation_of(message.session) is not None:
                    raise SessionClosed(str(refused)) from refused
                raise AttachmentRefused(str(refused)) from refused
            if recorded.created:
                self._recorded_last(_Last(recorded.id, recorded.session,
                                          recorded.time))
            last = self._last_recorded(palace)
        # A message held has the given sender and job: the memory refuses
        # any other.
        return Recorded(Message(recorded.session, recorded.time,
                                message.sender, recorded.text,
                                message.conversation_id, message.job,
                                tuple(_attachment(attachment) for attachment
                                      in recorded.attachments),
                                number=recorded.id),
                        recorded.created, last.id == recorded.id)

    def read_messages(self, limit: int = 100,
                      before: str | None = None) -> tuple[Message, ...]:
        with self._open() as palace:
            try:
                messages = palace.read_messages(before=before, limit=limit)
            except NotFoundError as unknown:
                # Mind Palace's own error is a KeyError too. The port raises
                # a KeyError of its own, so none of Mind Palace's types
                # reaches a caller.
                raise KeyError("no message holds that conversation "
                               "ID") from unknown
        return tuple(Message(message.session, message.time, message.sender,
                             message.text, message.conversation_id,
                             message.job,
                             tuple(_attachment(attachment) for attachment
                                   in message.attachments), number=message.id)
                     for message in messages)

    def record_attachment(self, attachment: Attachment) -> Attachment:
        with self._open() as palace:
            try:
                held = palace.record_attachment(
                    attachment.id, attachment.direction, attachment.path,
                    attachment.name, attachment.media_type,
                    attachment.bytes, attachment.time, turn=attachment.turn,
                    width=attachment.width, height=attachment.height)
            except WriteRefusedError as refused:
                raise AttachmentRefused(str(refused)) from refused
        return _attachment(held)

    def attachment(self, id: str) -> Attachment | None:
        with self._open() as palace:
            held = palace.attachment(id)
        return None if held is None else _attachment(held)

    def turn_attachments(self, turn: str) -> tuple[Attachment, ...]:
        with self._open() as palace:
            return tuple(_attachment(attachment) for attachment
                         in palace.turn_attachments(turn))

    def unattached_attachments(
            self, older_than: datetime) -> tuple[Attachment, ...]:
        with self._open() as palace:
            return tuple(_attachment(attachment) for attachment
                         in palace.unattached_attachments(older_than))

    def forget_attachment(self, id: str) -> bool:
        with self._open() as palace:
            return palace.forget_attachment(id)

    def open_session(self, older_than: datetime | None = None) -> str | None:
        with self._open() as palace:
            last = self._last_recorded(palace)
            if last is None or \
                    palace.consolidation_of(last.session) is not None:
                return None
            if older_than is not None and last.time >= older_than:
                return None
            return last.session

    def search_tool(self) -> SearchTool:
        # The tool is the package's and needs no open memory: the caller
        # gets a copy of its own, unless the memory is closed.
        with _unavailable():
            with self._opening:
                if self._palace is _CLOSED:
                    raise ClosedError("the memory is closed")
        return SearchTool(RETRIEVE_DESCRIPTION,
                          copy.deepcopy(RETRIEVE_SCHEMA))

    def retrieve(self, search: Search) -> tuple[Row, ...]:
        # Opened before the try, so a key refused at opening is not taken
        # for a refused search.
        with self._open() as palace:
            try:
                rows = palace.retrieve(entity=search.entity,
                                       date=search.date, words=search.words,
                                       of=search.of, before=search.before)
            except tuple(_UNAVAILABLE):
                # A malformed key is a ValueError too.
                raise
            except (TypeError, ValueError, NotFoundError) as refused:
                raise SearchRefused(str(refused)) from refused
        return tuple(Row(row.id, row.kind, row.time, row.text)
                     for row in rows)

    def begin_consolidation(
            self, session: str,
            requested_by: Literal["user", "schedule"] | None = None) -> None:
        with self._open() as palace:
            palace.begin_consolidation(session, requested_by=requested_by)

    def request_rollup(self,
                       kind: Literal["day", "week", "month", "year"]) -> int:
        with self._open() as palace:
            return palace.request_rollup(kind)

    def day_start_hour(self) -> int:
        with self._open() as palace:
            return palace.settings()["day_start_hour"]

    def recover_tasks(self) -> int:
        with self._open() as palace:
            return palace.recover_tasks()

    def next_task(self) -> Task | None:
        with self._open() as palace:
            task = palace.next_task()
        if task is None:
            return None
        return Task(task.id, task.kind, task.prompt, task.schema,
                    task.attempt)

    def complete_task(self, task: int, text: str,
                      usage: dict[str, Any] | None = None) -> bool:
        with self._open() as palace:
            try:
                return palace.complete_task(task, text, usage)
            except (WriteRefusedError, NotFoundError) as refused:
                raise TaskNotRunning(str(refused)) from refused

    def fail_task(self, task: int, error: str,
                  usage: dict[str, Any] | None = None) -> None:
        with self._open() as palace:
            try:
                palace.fail_task(task, error, usage)
            except (WriteRefusedError, NotFoundError) as refused:
                raise TaskNotRunning(str(refused)) from refused

    def release_task(self, task: int, error: str) -> None:
        with self._open() as palace:
            try:
                palace.release_task(task, error)
            except (WriteRefusedError, NotFoundError) as refused:
                raise TaskNotRunning(str(refused)) from refused

    def failed_consolidations(self) -> tuple[FailedConsolidation, ...]:
        with self._open() as palace:
            failed = _failed(palace)
            if not failed:
                return ()
            sessions = _sessions_of(palace, set(failed))
            begun = _begun(palace, failed)
        # Oldest first: consolidation IDs grow in the order they began.
        return tuple(FailedConsolidation(sessions[consolidation],
                                         begun[consolidation])
                     for consolidation in sorted(failed)
                     if consolidation in sessions)

    def consolidation_state(
            self, session: str) -> Literal["pending", "done", "failed"] | None:
        # Two of Mind Palace's own reads: the session's consolidation, then
        # its state, which Mind Palace reads from its tasks.
        with self._open() as palace:
            consolidation = palace.consolidation_of(session)
            if consolidation is None:
                return None
            return palace.consolidation(consolidation)["state"]

    def consolidation_begun(self, session: str) -> datetime | None:
        with self._open() as palace:
            consolidation = palace.consolidation_of(session)
            if consolidation is None:
                return None
            return _began(palace, consolidation)

    def consolidation_requested_by(
            self, session: str) -> Literal["user", "schedule"] | None:
        with self._open() as palace:
            return palace.consolidation_requested_by(session)

    def retry_consolidation(self, session: str) -> bool:
        with self._open() as palace, self._retrying:
            consolidation = palace.consolidation_of(session)
            if consolidation is None:
                return False
            state = palace.consolidation(consolidation)
            if state["state"] != "failed":
                return False
            tasks = {state["failed_task"]} | {
                task["id"] for task in palace.tasks(state="failed",
                                                    limit=TASK_LIMIT)
                if task["consolidation"] == consolidation}
            for task in sorted(tasks):
                try:
                    palace.retry_task(task)
                except WriteRefusedError:
                    # Made pending meanwhile, which only another process
                    # could do: pending once all the same.
                    pass
            return True

    def close(self) -> None:
        with self._opening:
            palace, self._palace = self._palace, _CLOSED
        if palace is not None and palace is not _CLOSED:
            with _unavailable():
                palace.close()

    def _last_recorded(self, palace: MindPalace) -> _Last | None:
        """Return the message recorded last, or None with no message."""
        if self._last is None:
            self._recorded_last(max(
                (_Last(message.id, message.session, message.time)
                 for message in _newest_first(palace)), default=None))
        return self._last

    def _recorded_last(self, last: _Last | None) -> None:
        """Keep last, unless a later one was recorded meanwhile."""
        with self._recording:
            if last is not None and (self._last is None or
                                     last > self._last):
                self._last = last

    @contextmanager
    def _open(self) -> Iterator[MindPalace]:
        """Return the open memory for one operation, opening it at the first
        call. Raises MemoryUnavailable when it cannot be opened or used, and
        when it is closed, even before first use."""
        with _unavailable():
            yield self._memory()

    def _memory(self) -> MindPalace:
        # Asked with no lock held, since whoever answers may hold its own.
        if self._palace is None and not self._may_open():
            raise MemoryUnavailable(
                f"{self._directory}: the memory's database is missing or "
                f"empty", reason="missing")
        with self._opening:
            if self._palace is _CLOSED:
                raise ClosedError("the memory is closed")
            if self._palace is None:
                key = self._secret_store.read_memory_key()
                self._palace = MindPalace(self._directory, key.value,
                                          store=self._store)
            return self._palace


def _failed(palace: MindPalace) -> dict[int, list[dict[str, Any]]]:
    """Return the failed consolidations, each with its failed tasks from
    the listing: those of a failed task whose consolidation has no task
    pending or running."""
    failed: dict[int, list[dict[str, Any]]] = {}
    for task in palace.tasks(state="failed", limit=TASK_LIMIT):
        if task["consolidation"] is not None:
            failed.setdefault(task["consolidation"], []).append(task)
    return {consolidation: tasks for consolidation, tasks in failed.items()
            if palace.consolidation(consolidation)["state"] == "failed"}


def _sessions_of(palace: MindPalace, wanted: set[int]) -> dict[int, str]:
    """Return the session of each wanted consolidation, one at least.

    Reads the conversation back until each is found; every consolidation's
    session holds a message."""
    found: dict[int, str] = {}
    looked: set[str] = set()
    for message in _newest_first(palace):
        if message.session not in looked:
            looked.add(message.session)
            consolidation = palace.consolidation_of(message.session)
            if consolidation in wanted:
                found[consolidation] = message.session
                if not wanted - found.keys():
                    break
    return found


def _newest_first(palace: MindPalace) -> Iterator[Any]:
    """Yield the conversation's messages, newest first by their times, read a
    page at a time as they are asked for. Each later page starts before the
    last page's oldest message that carries a conversation ID, since a reply
    carries none, so those after that one are yielded again."""
    before = None
    while True:
        page = palace.read_messages(before=before, limit=PAGE)
        yield from page
        before = next((message.conversation_id for message in reversed(page)
                       if message.conversation_id is not None), None)
        if len(page) < PAGE or before is None:
            return


def _begun(palace: MindPalace,
           failed: dict[int, list[dict[str, Any]]]) -> dict[int, Any]:
    """Return when each consolidation began: its first task's creation
    time, or, when the listing does not reach that far, that of its oldest
    task the listing returns."""
    oldest = {consolidation: min(tasks, key=lambda task: task["id"])
              for consolidation, tasks in failed.items()}
    for task in palace.tasks(limit=TASK_LIMIT):
        held = oldest.get(task["consolidation"])
        if held is not None and task["id"] < held["id"]:
            oldest[task["consolidation"]] = task
    return {consolidation: task["created"]
            for consolidation, task in oldest.items()}


def _began(palace: MindPalace, consolidation: int) -> datetime | None:
    """Return when one consolidation began, or None.

    It is its first task's creation time, once the listing holds every
    task of it. The listing is read between two readings of the
    consolidation's counts, and again while they differ."""
    for _ in range(BEGUN_TRIES):
        counts = palace.consolidation(consolidation)
        tasks = [task for task in palace.tasks(limit=TASK_LIMIT)
                 if task["consolidation"] == consolidation]
        if palace.consolidation(consolidation) != counts:
            continue
        done = sum(1 for task in tasks if task["state"] == "done")
        waiting = sum(1 for task in tasks
                      if task["state"] in ("pending", "running"))
        failed = counts["failed_task"]
        whole = (done, waiting) == (counts["tasks_done"],
                                    counts["tasks_pending"]) and \
            (failed is None or failed in {task["id"] for task in tasks})
        if not whole or not tasks:
            return None
        return min(tasks, key=lambda task: task["id"])["created"]
    return None


def _attachment(held: Any) -> Attachment:
    """Return Mind Palace's attachment as the port's, which leaves out the
    message it is attached to and its place there: a message carries its
    attachments in their order."""
    return Attachment(held.id, held.direction, held.path, held.name,
                      held.media_type, held.bytes, held.time, held.turn,
                      held.width, held.height)


def _holds(palace: MindPalace, conversation_id: str) -> bool:
    """Whether a message holds the conversation ID. A read of the messages
    before an ID refuses one that no message holds."""
    try:
        palace.read_messages(before=conversation_id, limit=1)
    except NotFoundError:
        return False
    return True


@contextmanager
def _unavailable() -> Iterator[None]:
    """Raise Mind Palace's error for a memory that cannot be opened or used
    as MemoryUnavailable, with the error as its cause."""
    try:
        yield
    except tuple(_UNAVAILABLE) as error:
        said = next(what for kind, what in _UNAVAILABLE.items()
                    if isinstance(error, kind))
        reason = next(word for kind, word in _REASONS.items()
                      if isinstance(error, kind))
        if str(error) not in ("", said):
            said = f"{said}: {error}"
        raise MemoryUnavailable(said, reason=reason) from error
