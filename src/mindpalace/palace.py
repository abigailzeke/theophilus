"""MindPalace, the memory's door: opening and closing, the lock, the
checks of every argument, and one unit of work for each operation, which
it hands to logic.

    with MindPalace(directory, key) as palace:
        palace.record_message(...)

One store serves every thread of the process, with one connection behind
one lock. At one user's scale the lock is never the bottleneck, it keeps
two threads of one process from contending for the database's write lock,
and the key is used once, at opening, and not kept. A call that re-enters
from the thread that holds the lock, as when a task's code calls the
memory, raises ReentryError at once, since waiting would never end.

Every argument is checked before anything is written: a TypeError or a
ValueError. A string the memory keeps or looks up holds no half of a
surrogate pair, which is no character and cannot be written as UTF-8. A
statement the store could not run is a fault of code, and
comes out of the door as a StorageError."""

import re
import threading
import unicodedata
from collections.abc import Sequence
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from . import store as _stores
from .errors import ClosedError, ReentryError, StorageError
from .interface import Attachment, Message, Part, Recorded, Row, Task
from .keys import check_key
from .logic import consolidation, context, conversation, kinds, parties, \
    record, retrieval, rollups, settings, tasks
from .logic.decide import Decide
from .logic.decide_day import DecideDay
from .logic.extract import Extract
from .logic.output import checked_usage
from .logic.pattern import Pattern
from .logic.selection import Select
from .logic.times import checked_time
from .logic.update import Update
from .store.port import INTEGERS, StatementError

# The kinds of consolidation, each registered once, when the door is
# loaded.
kinds.register(Extract())
kinds.register(Select())
kinds.register(Decide())
kinds.register(Update())

# The kinds of rollup, one for each kind of period, the day's pass, which
# comes before a day's, and the week's pattern step, which comes before a
# week's, registered likewise.
for _period in rollups.KINDS:
    kinds.register(rollups.Rollup(_period))
kinds.register(DecideDay())
kinds.register(Pattern())

SENDERS = ("user", "agent")

# Who may request a consolidation, or None for not known.
REQUESTERS = ("user", "schedule", None)

# A session's ID and a message's conversation ID, both made by the
# caller.
ID_LENGTH = 200

# A party's name and a message job's name, each at most this long.
NAME_LENGTH = 200

# A file's name and a media type, each at most this long, and the
# characters that part a path, which a file's name never holds.
FILE_TEXT_LENGTH = 255
SEPARATORS = "/\\"

# Half of a surrogate pair: a code point that is no character.
_HALF_PAIR = re.compile("[\ud800-\udfff]")


def _local_now():
    return datetime.now().astimezone()


class MindPalace:
    """The memory, opened on a directory with a key.

    The directory is made, for its owner alone, when it is absent, and its
    parent must exist. The key, 64 hexadecimal digits, opens the database
    and is not kept. store names the adapter, "sqlite" by default. Every
    operation is safe to call from several threads."""

    def __init__(self, directory, key, *, store: str = "sqlite"):
        key = check_key(key)
        self.directory = Path(directory)
        with _at_the_door():
            self._store = _stores.open_store(store, self.directory, key)
        self._lock = threading.Lock()
        self._holder = None
        # The time a task is stamped with: a seam for tests.
        self._clock = _local_now

    def __repr__(self):
        state = "closed" if self._store is None else "open"
        return f"<MindPalace {str(self.directory)!r} {state}>"

    def __enter__(self):
        return self

    def __exit__(self, *exception):
        self.close()

    @property
    def schema_version(self) -> int:
        """The version of the schema the database is at, as the store
        reads it."""
        with self._locked():
            with _at_the_door():
                return self._opened().schema_version

    def close(self) -> None:
        """Closes the memory. It is final, and closing twice does
        nothing."""
        with self._locked():
            store, self._store = self._store, None
            if store is not None:
                with _at_the_door():
                    store.close()

    def set_parties(self, agent_name: str, user_name: str) -> None:
        """Makes or adopts the agent's entity and the user's, and their
        relationship, and names the two in the settings. A changed name
        renames the entity, which keeps its earlier name as another name
        unless the two differ only in case or white space. The two may
        exchange their names. A name another entity holds is refused with
        WriteRefusedError, and nothing is written; so is a name of the
        other party's entity, for a party with no entity yet. A name that
        is not a string is a TypeError; a name with a line break, a name
        that shows nothing, a name that holds a NUL or half of a surrogate
        pair, a name longer than 200 characters, and two names with one key
        are each a ValueError."""
        parties.checked(agent_name, user_name)
        for name in (agent_name, user_name):
            _check_name(name, "a party's name")
            _check_whole(name, "a party's name")
        with self._writing() as unit:
            parties.set_parties(unit, agent_name, user_name)

    def record_message(self, session: str, time: datetime, sender: str,
                       text: str, job: str | None = None,
                       conversation_id: str | None = None,
                       attachments: Sequence[str] = ()) -> Recorded:
        """Appends one message of the conversation, with the attachments
        it names, and gives its id, its session, its time, its text as
        kept and its attachments, with created true. The message is on disk
        when this returns.

        session names the conversation's session; time is an aware
        datetime, kept to the millisecond with its UTC offset; sender is
        "user" or "agent"; text is the message exactly as written, holding
        more than white space, or, for a message with attachments, white
        space alone or nothing, which is kept as the empty text. job is
        the message job whose delivered words these are, at most 200
        characters with no NUL, and only the agent's words carry one.
        conversation_id is the conversation's own ID of the message: when
        the record holds it with the same sender, text, job and
        attachments, in whatever session, nothing is written and the
        message held comes back, with created false; with another, the
        write is refused. A session whose consolidation has begun takes no
        more messages.

        attachments are the ids of the attachments it names, each once,
        attached in this order in the same transaction: the user's message
        names sent attachments and the agent's presented ones, each
        unattached, or, sent again, the ones it holds already, in the same
        order. One attached elsewhere, or of the other direction, is
        refused with WriteRefusedError, and one no attachment has is
        NotFoundError; nothing is written."""
        _check_id(session, "a session")
        time = checked_time(time)
        if not isinstance(sender, str):
            raise TypeError("a sender is a string")
        if sender not in SENDERS:
            raise ValueError('a sender is "user" or "agent"')
        if not isinstance(text, str):
            raise TypeError("a message's text is a string")
        attachments = _checked_ids(attachments)
        if not text.strip() and not attachments:
            raise ValueError("a message's text holds more than white space, "
                             "unless the message has an attachment")
        _check_whole(text, "a message's text")
        if job is not None:
            if not isinstance(job, str):
                raise TypeError("a job is a string")
            if not job.strip():
                raise ValueError("a job holds more than white space")
            _check_name(job, "a job")
            _check_whole(job, "a job")
            if sender != "agent":
                raise ValueError("only the agent's words carry a job")
        if conversation_id is not None:
            _check_id(conversation_id, "a conversation ID")
        with self._writing() as unit:
            return conversation.record_message(
                unit, session, time, sender, text, job, conversation_id,
                attachments)

    def record_attachment(self, id: str, direction: str, path: str,
                          name: str, media_type: str, bytes: int,
                          time: datetime, turn: str | None = None,
                          width: int | None = None,
                          height: int | None = None) -> Attachment:
        """Records an attachment before its message, unattached, and gives
        it as the memory holds it. It is on disk when this returns.

        id is the caller's, checked as a conversation ID is. direction is
        "sent", for a file the user sent, which waits for the message that
        names it, or "presented", for one the agent presented, which
        carries its turn, the conversation ID of the user's message being
        answered, and waits for that turn's reply; a sent one carries no
        turn. path is where its bytes lie, a string that is not empty and
        holds no NUL, which the memory never reads; name, 1 to 255
        characters with no control character, "/" or "\\"; media_type, 1
        to 255 characters with no control character; bytes, its size, from
        0; width and height, a picture's, each from 1, or neither; time,
        an aware datetime, kept as a message's is.

        A presented attachment whose turn already holds an unattached one
        at the same path is that one: nothing is written, and it comes
        back with its own id. An id another attachment holds is refused
        with WriteRefusedError."""
        _check_id(id, "an attachment's id")
        if not isinstance(direction, str):
            raise TypeError("a direction is a string")
        if direction not in conversation.DIRECTIONS.values():
            raise ValueError('a direction is "sent" or "presented"')
        if direction == "presented":
            if turn is None:
                raise ValueError("a presented attachment carries its turn")
            _check_id(turn, "a turn")
        elif turn is not None:
            raise ValueError("a sent attachment carries no turn")
        if not isinstance(path, str):
            raise TypeError("a path is a string")
        if not path or "\x00" in path:
            raise ValueError("a path is not empty, and holds no NUL")
        _check_whole(path, "a path")
        _check_text(name, "a file's name", FILE_TEXT_LENGTH, SEPARATORS)
        _check_text(media_type, "a media type", FILE_TEXT_LENGTH)
        _check_count(bytes, "a size", 0)
        if (width is None) != (height is None):
            raise ValueError("a width and a height are given together")
        if width is not None:
            _check_count(width, "a width", 1)
            _check_count(height, "a height", 1)
        time = checked_time(time)
        with self._writing() as unit:
            return conversation.record_attachment(
                unit, id, direction, turn, path, name, media_type, bytes,
                width, height, time)

    def attachment(self, id: str) -> Attachment | None:
        """The attachment with this id, attached or not, or None. Nothing
        is written. id is checked as record_attachment checks it."""
        _check_id(id, "an attachment's id")
        with self._reading() as unit:
            return unit.attachment(id)

    def turn_attachments(self, turn: str) -> list[Attachment]:
        """The unattached presented attachments of a turn, by the
        conversation ID of its user's message, in the order they were
        recorded: those its reply will name. Nothing is written. turn is
        checked as a conversation ID is."""
        _check_id(turn, "a turn")
        with self._reading() as unit:
            return list(unit.turn_attachments(turn))

    def unattached_attachments(self,
                               older_than: datetime) -> list[Attachment]:
        """The unattached attachments, sent and presented, recorded before
        the instant older_than names, oldest first: those no message has
        named in time. Nothing is written. older_than is an aware datetime,
        checked as a message's time is."""
        older_than = checked_time(older_than)
        with self._reading() as unit:
            return list(unit.unattached_attachments(older_than))

    def forget_attachment(self, id: str) -> bool:
        """Forgets an unattached attachment, and gives True. Gives False,
        and writes nothing, when no attachment has this id or it is
        attached, since an attached one is kept with its message. The
        memory removes no file. id is checked as record_attachment checks
        it."""
        _check_id(id, "an attachment's id")
        with self._writing() as unit:
            return conversation.forget_attachment(unit, id)

    def begin_consolidation(self, session: str,
                            requested_by: str | None = None) -> int | None:
        """Begins the consolidation of one session, whose messages are
        already recorded, and gives its id: the session is closed to new
        messages, cut into segments, and its first task queued, in one
        transaction. requested_by is who requested it, "user" or
        "schedule", kept with it, or None when that is not known. A
        session whose consolidation has begun gives the same id, queues
        nothing and keeps who requested it first; a session with no
        message gives None. session is checked as record_message checks
        it; requested_by of any other value is a ValueError, and nothing is
        written."""
        _check_id(session, "a session")
        if requested_by not in REQUESTERS:
            raise ValueError('requested_by is "user", "schedule" or None')
        with self._writing() as unit:
            return consolidation.begin(unit, kinds.KINDS, session,
                                       self._now(), requested_by)

    def consolidation(self, id: int) -> dict:
        """{"state": "pending" | "failed" | "done", "failed_task": int |
        None, "tasks_done": int, "tasks_pending": int}, read from the
        consolidation's tasks: pending while any is pending or running,
        which tasks_pending counts together; then failed if any failed, the
        oldest of which is failed_task; done otherwise. An unknown id is
        NotFoundError."""
        _check_row_id(id)
        with self._reading() as unit:
            return consolidation.state(unit, id)

    def consolidation_of(self, session: str) -> int | None:
        """The id of the consolidation that wrapped one session up, or None
        while the session's consolidation has not begun, for a session that
        holds messages and for one the memory has never seen alike. Nothing
        is written. session is checked as record_message checks it."""
        _check_id(session, "a session")
        with self._reading() as unit:
            return unit.consolidation_of(session)

    def consolidation_requested_by(self, session: str) -> str | None:
        """Who requested the consolidation that wrapped one session up,
        "user" or "schedule"; or None while it has not begun, and for one
        begun with no one given, as every one begun before version 4 of
        the schema was. Nothing is written. session is checked as
        record_message checks it."""
        _check_id(session, "a session")
        with self._reading() as unit:
            return unit.consolidation_requested_by(session)

    def recover_tasks(self) -> int:
        """Makes every running task pending again, counting no attempt, and
        gives how many. For the task runner alone, when it starts: nothing
        else, opening the memory included, touches a running task."""
        with self._writing() as unit:
            return tasks.recover(unit)

    def next_task(self) -> Task | None:
        """Marks the next pending task running and gives it, or None: a
        consolidation's task before any other, whatever their ages. Its
        prompt is the whole text to send to the model, its schema the JSON
        Schema of the expected output, a copy of its own, and its attempt
        the number of this attempt, from 1."""
        with self._writing() as unit:
            return tasks.next_task(unit, kinds.KINDS, self._now())

    def complete_task(self, id: int, output: str,
                      usage: dict | None = None) -> bool:
        """The call gave output. Valid: it is stored and the work that
        follows is queued, in one transaction, and True. Invalid: an
        attempt is counted, its reasons kept for the next prompt, and
        False. usage, the call's cost, is added to the task's. A task that
        is not running is refused with WriteRefusedError."""
        _check_row_id(id)
        if not isinstance(output, str):
            raise TypeError("an output is a string")
        usage = checked_usage(usage)
        with self._writing() as unit:
            return tasks.complete(unit, kinds.KINDS, id, output, usage,
                                  self._now())

    def fail_task(self, id: int, error: str,
                  usage: dict | None = None) -> None:
        """The call was made and failed: an attempt is counted, with the
        error. A task that is not running is refused with
        WriteRefusedError."""
        _check_row_id(id)
        _check_error(error)
        usage = checked_usage(usage)
        with self._writing() as unit:
            tasks.fail(unit, id, error, usage, self._now())

    def release_task(self, id: int, error: str) -> None:
        """The call was never made: the task is pending again, and no
        attempt is counted. A task that is not running is refused with
        WriteRefusedError."""
        _check_row_id(id)
        _check_error(error)
        with self._writing() as unit:
            tasks.release(unit, id, error)

    def retry_task(self, id: int) -> None:
        """Makes a failed task pending again with its attempts cleared, so
        its chain resumes from it. A task that has not failed is refused
        with WriteRefusedError."""
        _check_row_id(id)
        with self._writing() as unit:
            tasks.retry(unit, id)

    def request_rollup(self, kind: str) -> int:
        """Queues the rollups of one kind that are due, and returns how
        many tasks it counted.

        kind is "day", "week", "month" or "year"; any other value is a
        TypeError or a ValueError. A period is due when it has ended,
        holds a row and has no current summary; today is the current day,
        by the hour a day starts. Due periods are queued oldest first,
        each after the finer periods it waits for, at most
        rollup_max_tasks tasks in all. The count includes the tasks that
        follow those queued. A task that failed on another day than today
        is made pending again, as retry_task makes it, and counted with
        every task its chain may queue after it, up to the kind it was
        queued up to. A period whose task is pending or running, or failed
        today, gets no second task, so a request made twice queues nothing
        more. No summary is written, and a stale summary whose period
        holds nothing now is removed. The rules are in logic/rollups.py."""
        rollups.check_kind(kind)
        with self._writing() as unit:
            return rollups.request(unit, kinds.KINDS, kind, self._now())

    def build_context(self, session: str,
                      now: datetime | None = None) -> list[Part]:
        """Returns the parts a session starts from, a list of Part in this
        order: "the agent's profile", "the relationship of the agent and
        the user", "the user's profile" and "the entity index", whose group
        is "stable"; then "day summaries", of the five days before
        yesterday, "yesterday and today" and "recent messages", whose group
        is "changing".

        session is checked as record_message checks it. now is an aware
        datetime, the current time when None, and sets which days are
        today and yesterday. The first call for a session builds the parts
        and stores them; every later call returns them unchanged. The
        session's own messages are not among the recent messages. Nothing
        is queued. A time that is not a datetime is a TypeError; one with
        no UTC offset, or too early for the days the parts cover, is a
        ValueError. The parts are built in logic/context.py."""
        _check_id(session, "a session")
        now = self._now() if now is None else checked_time(now)
        with self._writing() as unit:
            return context.build(unit, session, now)

    def agent_profile(self) -> str | None:
        """The agent's own profile as it is kept: Markdown, a heading of
        the second level for each of its parts, Facts, State and Essence,
        and under each a list of its statements, or "Nothing recorded."
        None while it holds nothing: before set_parties names the agent;
        until an UPDATE first writes it, which only what the user has
        stated of the agent queues, so that a memory updated many times
        may have none; and after an UPDATE that leaves nothing in it
        standing. The user's own profile, and the one of the agent and the
        user together, are not in it. Nothing is written."""
        with self._reading() as unit:
            return record.profile_of(unit, unit.settings().agent) or None

    def read_messages(self, before: str | None = None,
                      limit: int = 100) -> list[Message]:
        """The conversation's messages across every session, newest first,
        at most limit of them, from 1 to 1,000. With before, only those
        older than the message whose conversation ID it is, for the page
        after an earlier one; an unknown one is NotFoundError. A message
        recorded with no conversation ID is given too."""
        if before is not None:
            _check_id(before, "a conversation ID")
        _check_limit(limit, conversation.LIMIT, "messages")
        with self._reading() as unit:
            return conversation.read_messages(unit, before, limit)

    def retrieve(self, entity: str | None = None, date: str | None = None,
                 words: str | None = None, of: str | None = None,
                 before: str | None = None, limit: int = 30) -> list[Row]:
        """Returns rows of the memory for the agent, by exactly one key,
        coarse before fine.

        entity is a name or another name of an entity; date is
        YYYY-MM-DD, YYYY-MM or YYYY; words is any text; of is the ID of a
        row returned earlier, and returns that row one level finer. At
        most limit rows are returned, from 2 to 30. When more remain, the
        last row is of kind "more", and its ID, passed as before with the
        same key, returns the rows after it. By entity, date or of, before
        may also be the ID of any row returned with the same key. A
        superseded row is never returned, and a name the memory does not
        hold returns no rows. A refused argument is a TypeError or a
        ValueError, with a message the agent can act on, and an ID no row
        has is NotFoundError. Nothing is written. What each key returns is
        in logic/retrieval.py."""
        request = retrieval.checked(entity, date, words, of, before, limit)
        with self._reading() as unit:
            return retrieval.retrieve(unit, request)

    def tasks(self, state: str | None = None,
              limit: int = 100) -> list[dict]:
        """The memory's tasks, newest first, all of them or those in one
        state, "pending", "running", "done" or "failed", at most limit of
        them, from 1 to 1,000. Each is a dict of its id, kind, state,
        attempts, error, consolidation, the times it was created, started
        and finished, each an aware datetime or None, and its usage, a dict
        or None; never its input, prompt or output, which hold the user's
        words."""
        if state is not None:
            if not isinstance(state, str):
                raise TypeError("a state is a string")
            if state not in tasks.STATES:
                raise ValueError(f"a task's state is one of "
                                 f"{', '.join(tasks.STATES)}")
        _check_limit(limit, tasks.LIST_LIMIT, "tasks")
        with self._reading() as unit:
            return tasks.listed(unit, state, limit)

    def settings(self) -> dict:
        """The memory's settings, by name, in a fixed order, each at its
        default until it is set: day_start_hour, the hour a day starts;
        segment_tokens, the size of a segment of a session, and
        overlap_tokens, how much of the segment before each one after the
        first is given, a tenth of the segment's by default; the limits of
        profiles; the limits of a session's starting context; and
        rollup_max_tasks, the most tasks one request for rollups queues.
        Each limit is in tokens, estimated at four characters a token."""
        with self._reading() as unit:
            return settings.read(unit)

    def set_settings(self, changes: dict) -> None:
        """Changes the settings named, in one transaction: each a whole
        number, the hour from 0 to 23, a limit from 1 to 1,000,000 tokens
        and rollup_max_tasks from 2 to 1,000, or None for its default. A
        change refused leaves every setting as it was. The hour a day
        starts is refused with WriteRefusedError once the memory holds an
        episode, an event or a summary, and while a task is running."""
        columns = settings.checked(changes)
        with self._writing() as unit:
            settings.change(unit, columns)

    def _query(self, sql, parameters=()):
        """The rows of one statement that only reads, through the store's
        own inspection: for tests and the evaluation set alone."""
        with self._locked():
            store = self._opened()
            inspect = getattr(store, "inspect", None)
            if inspect is None:
                raise NotImplementedError("this store serves no inspection")
            with _at_the_door():
                return inspect(sql, parameters)

    def _now(self):
        return checked_time(self._clock())

    @contextmanager
    def _writing(self):
        """One unit that writes, under the lock."""
        with self._locked():
            store = self._opened()
            with _at_the_door():
                with store.write() as unit:
                    yield unit

    @contextmanager
    def _reading(self):
        """One unit that reads, under the lock."""
        with self._locked():
            store = self._opened()
            with _at_the_door():
                with store.read() as unit:
                    yield unit

    @contextmanager
    def _locked(self):
        """The lock, held by one thread at a time. Only the holder sets and
        clears the holder, so no other thread finds its own id there."""
        if self._holder == threading.get_ident():
            raise ReentryError(
                "a call entered Mind Palace from the thread that holds its "
                "lock")
        with self._lock:
            self._holder = threading.get_ident()
            try:
                yield
            finally:
                self._holder = None

    def _opened(self):
        if self._store is None:
            raise ClosedError("the palace is closed")
        return self._store


@contextmanager
def _at_the_door():
    """A statement the store could not run, a fault of code, as the
    caller sees it: a StorageError."""
    try:
        yield
    except StatementError as error:
        raise StorageError(f"the memory could not run a statement: "
                           f"{error}") from error


def _check_id(value, name):
    """An ID made by the caller: a string of 1 to ID_LENGTH characters
    with no NUL, and whole."""
    if not isinstance(value, str):
        raise TypeError(f"{name} is a string")
    if not 1 <= len(value) <= ID_LENGTH:
        raise ValueError(f"{name} is 1 to {ID_LENGTH} characters long")
    if "\x00" in value:
        raise ValueError(f"{name} holds no NUL character")
    _check_whole(value, name)


def _check_name(value, name):
    """A party's name or a job: at most NAME_LENGTH characters, with no
    NUL."""
    if len(value) > NAME_LENGTH:
        raise ValueError(f"{name} is at most {NAME_LENGTH} characters long")
    if "\x00" in value:
        raise ValueError(f"{name} holds no NUL character")


def _check_whole(value, name):
    """A string with no half of a surrogate pair, which the store could not
    write and would refuse as a fault of its own."""
    if _HALF_PAIR.search(value):
        raise ValueError(f"{name} holds half of a surrogate pair, which is "
                         "not text")


def _checked_ids(ids):
    """The attachments a message names, as a tuple of their ids: a
    sequence of strings, each an ID as _check_id takes it, and none
    twice."""
    if isinstance(ids, (str, bytes)) or not isinstance(ids, Sequence):
        raise TypeError("attachments are a sequence of attachments' ids")
    ids = tuple(ids)
    for id in ids:
        _check_id(id, "an attachment's id")
    if len(set(ids)) < len(ids):
        raise ValueError("a message names each attachment once")
    return ids


def _check_text(value, name, longest, also=""):
    """A file's name or a media type: a string of 1 to longest
    characters, with no control character, none of also, and whole."""
    if not isinstance(value, str):
        raise TypeError(f"{name} is a string")
    if not 1 <= len(value) <= longest:
        raise ValueError(f"{name} is 1 to {longest} characters long")
    if any(unicodedata.category(character) == "Cc" or character in also
           for character in value):
        raise ValueError(f"{name} holds no control character"
                         + "".join(f", nor {each!r}" for each in also))
    _check_whole(value, name)


def _check_count(value, name, least):
    """A whole number of least or more, as the memory keeps one."""
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{name} is an int")
    if value < least or value not in INTEGERS:
        raise ValueError(f"{name} is from {least} to {INTEGERS[-1]:,}")


def _check_row_id(id):
    if not isinstance(id, int) or isinstance(id, bool):
        raise TypeError("an id is an int")


def _check_error(error):
    if not isinstance(error, str):
        raise TypeError("an error is a string")


def _check_limit(limit, most, what):
    if not isinstance(limit, int) or isinstance(limit, bool):
        raise TypeError("a limit is an int")
    if not 1 <= limit <= most:
        raise ValueError(f"a limit is from 1 to {most:,} {what}")
