"""The store's port: every operation the memory's logic needs of a
database, in the record's terms, and the values that cross it. An adapter
implements it for one database; logic knows the port alone.

    store = <an adapter, opened>
    with store.write() as unit:
        id = unit.add_message(...)
        with unit.savepoint():
            ...

The operations are methods of a unit of work, Unit, which a Store opens,
in two groups: those of the record, and those of the task queue.

What crosses the port:

- An id is an int. A row's id is given by the adapter when the row is
  written, and is larger than every id of its kind before it. An
  attachment's id alone is a string, which the caller gives.
- A whole number a store keeps, an id or a count, is one of INTEGERS: 64
  bits, signed. An id beyond them names no row.
- A time is an aware datetime, to the millisecond, given back with the UTC
  offset it was written with. Times are ordered by the instant they name.
- A day is a date.
- A range is two times, its start and its end: it holds its start and not
  its end, and a moment is a range whose two times are one instant. Two
  ranges overlap when they share an instant. Rows with a range are ordered
  by start, then by end, then by id.
- A period is a tuple of its kind, "day", "week", "month" or "year", and
  the first day its summary is kept under: the day itself, a week's Monday,
  a month's first Monday, and the first Monday of a year's January.
- A row with a range belongs to the finest period that contains the days
  the range falls in, a day starting at the hour the settings give: the
  day its start belongs to, and the day of its last instant, since a
  range does not hold its end; a moment falls in one day. That period is
  their day when they are one day, their week from Monday to Sunday when
  one Monday starts both, their calendar month when one holds both, and
  otherwise the calendar year the first is in. Logic works the period
  out, and a write that names any other is refused.
- A task's input, output, reasons and usage are parsed JSON.
- Words for search are a tuple of strings, as logic/words.py cuts them,
  and what a search finds comes back ranked, with no score.

How a time, a date or a JSON value is stored is the adapter's own.

Errors inside a unit: a write the adapter's constraints refuse raises
WriteRefusedError, whose reason names the rule that was broken and holds
no stored value, since the reason reaches a model's next prompt and a
task's error, where no word of the user's may appear; a failure of the
database itself, busy, full, unreadable or corrupt, raises StorageError;
and a statement the adapter cannot run raises StatementError, a fault of
code.
Logic enforces every rule of the record before it writes, and an adapter
adds the constraints its database supports behind it, so a defect in
logic is refused where the data is."""

from abc import ABC, abstractmethod
from collections.abc import Collection, Iterable, Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from ..interface import Attachment, Message, Part

# What crosses the port.

# The whole numbers a store keeps.
INTEGERS = range(-2**63, 2**63)


@dataclass(frozen=True)
class Owner:
    """Whose profile: an entity's or a relationship's. kind is "entity" or
    "relationship"."""
    kind: str
    id: int


@dataclass(frozen=True)
class Entity:
    """A person, place or thing. Its key is its name's, by which it is
    unique; other_names are kept as written, in order. Its profile is ""
    until an UPDATE writes one, and profile_time and last_event, the last
    event its profile takes in, are None until then; last_event stays None
    while a profile is written when no event changed it. It names two tasks:
    task, which created it and never changes, and profile_task, which
    wrote its current profile and is None until one is written. Either is
    None on a row the host wrote."""
    id: int
    name: str
    key: str
    other_names: tuple[str, ...]
    index_line: str
    profile: str
    profile_time: datetime | None
    last_event: int | None
    task: int | None
    profile_task: int | None


@dataclass(frozen=True)
class Naming:
    """What a renaming writes of one entity, by its id: its name, its key
    and its other names, kept as written, in order. Nothing else of the
    entity can be passed."""
    id: int
    name: str
    key: str
    other_names: tuple[str, ...]


@dataclass(frozen=True)
class Relationship:
    """A pair of entities, the lower id first, with a profile of its own
    and its two tasks, task and profile_task, as an entity has."""
    id: int
    first: int
    second: int
    index_line: str
    profile: str
    profile_time: datetime | None
    last_event: int | None
    task: int | None
    profile_task: int | None


@dataclass(frozen=True)
class Episode:
    """One thing that happened or was stated. start and end are the range
    of its valid time, and period the finest period that contains it, each
    as it was written: the store works out neither, and refuses a period
    that is not the one the range gives. kind is
    "happening" or "correction". message is the message it was said in.
    None of these changes. event is the event it joined, replaces the
    episode a correction replaced, and replaced_by the correction that
    replaced it: each None until it is set. entities are the ids of the
    entities it concerns, ascending."""
    id: int
    start: datetime
    end: datetime
    period: tuple[str, date]
    sentence: str
    kind: str
    message: int
    event: int | None
    replaces: int | None
    replaced_by: int | None
    task: int
    entities: tuple[int, ...]


@dataclass(frozen=True)
class Event:
    """Episodes that changed an entity or a relationship, as one line of
    text. start and end are the range of its valid time, and period the
    finest period that contains it, each as it was written and fixed
    then. replaces is the event it replaced, and replaced_by the event
    that replaced it."""
    id: int
    start: datetime
    end: datetime
    period: tuple[str, date]
    text: str
    replaces: int | None
    replaced_by: int | None
    task: int


@dataclass(frozen=True)
class Pattern:
    """What was told of one entity on two or more days of one week, as one
    line of text. week is the week's Monday. episodes are the ids of the
    episodes it rests on, ascending: at least two, which start on at least
    two different days of the week, by the day each one's range starts
    in. written is when it was written, and task the task that wrote it.
    None of these changes. replaced_by is the task that found the week's
    patterns again, and so replaced it: None while it is live, and set
    once."""
    id: int
    entity: int
    week: date
    text: str
    episodes: tuple[int, ...]
    written: datetime
    task: int
    replaced_by: int | None


@dataclass(frozen=True)
class History:
    """A profile as it stood before a change: the owner and the text it
    held; when the change that ended it was made, and the last event that
    change took in, None when it was made with no event; and task, the
    task that wrote the text it holds, None for the empty profile an owner
    has before any task writes one."""
    owner: Owner
    time: datetime
    text: str
    last_event: int | None
    task: int | None


@dataclass(frozen=True)
class Match:
    """A row that a search found: its id, and its rank among the rows
    found, 1 for the best."""
    id: int
    rank: int


@dataclass(frozen=True)
class Summary:
    """The summary of a day, week, month or year, kept under its period's
    first day. A stale summary is out of date with the record. A week's
    patterns are rows of their own, never a summary's."""
    kind: str
    first_day: date
    text: str
    stale: bool
    written: datetime
    task: int


@dataclass(frozen=True)
class SettingsRow:
    """The settings row: the agent's and the user's entities, None until
    named; the hour a day starts; and each limit and count, None while it
    is unset."""
    agent: int | None
    user: int | None
    day_start_hour: int
    segment_tokens: int | None
    overlap_tokens: int | None
    agent_profile_tokens: int | None
    user_profile_tokens: int | None
    parties_profile_tokens: int | None
    profile_tokens: int | None
    entity_index_tokens: int | None
    day_summaries_tokens: int | None
    yesterday_and_today_tokens: int | None
    recent_messages_tokens: int | None
    rollup_max_tasks: int | None


@dataclass(frozen=True)
class TaskRow:
    """A task as the queue keeps it. state is "pending", "running", "done"
    or "failed". Its kind, input, parent, consolidation and created are
    fixed when it is queued; output is None until it is done with one;
    reasons, a list of strings, and error are None when there are none;
    usage is a JSON object or None; started and finished are None until
    they happen."""
    id: int
    kind: str
    state: str
    input: Any
    output: Any
    parent: int | None
    consolidation: int | None
    attempts: int
    error: str | None
    reasons: list[str] | None
    usage: dict | None
    created: datetime
    started: datetime | None
    finished: datetime | None


@dataclass(frozen=True)
class Counts:
    """A consolidation's tasks: how many are done, how many are open,
    pending or running, and the oldest that failed, or None."""
    done: int
    open: int
    oldest_failed: int | None


class StatementError(Exception):
    """A statement the adapter could not run: a defect in code, not in the
    database or the data. Internal to the package: the task queue treats
    it as a fault of a kind's code, and the public interface reports it as
    a StorageError."""


# The unit of work.


class Unit(ABC):
    """One unit of work: a database transaction, opened by Store.write() or
    Store.read(), inside which logic calls the operations. In a unit opened
    by read(), every write operation raises WriteRefusedError. A row asked
    for by an id that no row holds, however large, is None. Where an
    operation takes a collection of ids, states, kinds or periods, an empty
    collection selects no row; where it takes None in place of one, None
    selects every row.

    An operation takes exactly what it writes, so that a field it does not
    write cannot be passed to it. Every operation that changes a row by its
    id refuses, with WriteRefusedError, an id that names no row.

    After an operation raises, the unit is good only for rolling back: an
    operation of several statements may have written some of them. Logic
    that means to carry on after a refusal does the write inside a
    savepoint and lets the savepoint roll back, which restores the unit.

    An order an operation states is a base order: every adapter gives its
    rows in it, and a caller that lists them otherwise sorts them by its
    own rule, from the fields the rows carry."""

    @abstractmethod
    def savepoint(self) -> AbstractContextManager[None]:
        """A savepoint, as a context manager: when its block raises, the
        writes made inside it are rolled back and the exception goes on;
        otherwise they are kept, within the unit. Savepoints nest. A
        savepoint rolled back after an operation inside it raised restores
        the unit, which then goes on as before the savepoint. When the
        database has rolled the whole transaction back by itself, its exit
        raises StorageError."""

    # The record: messages and consolidations.

    @abstractmethod
    def add_message(self, session: str, time: datetime, sender: str,
                    text: str, job: str | None,
                    conversation_id: str | None) -> int:
        """Appends a message to the record and gives its id. sender is
        "user" or "agent", and only the agent's words carry a job; a
        conversation ID, when given, is held by no other message. The text
        is kept exactly: one that holds more than white space, or the empty
        text of a message with no words, whose attachments are attached in
        the same unit; a text of white space alone is refused. A message is
        never changed or deleted, and a session whose consolidation has
        begun takes no more."""

    @abstractmethod
    def message_by_conversation_id(
            self, conversation_id: str) -> Message | None:
        """The message holding this conversation ID, or None. Every read
        of messages gives each with its attachments, in their order."""

    @abstractmethod
    def session_messages(self, session: str) -> tuple[Message, ...]:
        """Every message of a session, in conversation order: by
        instant, then by id."""

    @abstractmethod
    def messages(self, ids: Collection[int]) -> tuple[Message, ...]:
        """The messages with these ids, in conversation order: by
        instant, then by id. An id no message holds is passed over."""

    @abstractmethod
    def latest_messages(self, limit: int, before: int | None = None,
                        except_session: str | None = None
                        ) -> tuple[Message, ...]:
        """At most limit messages, newest first: by instant, then by id,
        both descending. With before, the id of a message, only those
        older than that message, by instant and then by id; with
        except_session, none of that session's. A page is read with its
        attachments at once."""

    @abstractmethod
    def consolidation_of(self, session: str) -> int | None:
        """The id of a session's consolidation, or None when it has not
        begun."""

    @abstractmethod
    def consolidation_requested_by(self, session: str) -> str | None:
        """Who requested a session's consolidation, "user" or "schedule",
        or None when it has not begun or who is not known."""

    @abstractmethod
    def add_consolidation(self, session: str, begun: datetime,
                          requested_by: str | None = None) -> int:
        """Records that a session's consolidation began at a time, at the
        request of requested_by, "user", "schedule" or None for not known,
        and gives its id. A consolidation is never changed or deleted."""

    # The record: attachments.

    @abstractmethod
    def add_attachment(self, id: str, direction: str, turn: str | None,
                       path: str, name: str, media_type: str, bytes: int,
                       width: int | None, height: int | None,
                       time: datetime) -> None:
        """Writes an attachment, unattached, under the id given, which no
        other attachment holds: "sent", with no turn, or "presented", with
        the conversation ID of its turn. Its texts are kept exactly, and
        width and height are given together, for a picture, or neither
        is. Nothing of it changes after but its message and its position,
        which join_message sets."""

    @abstractmethod
    def attachment(self, id: str) -> Attachment | None:
        """The attachment with this id, attached or not, or None."""

    @abstractmethod
    def join_message(self, attachments: Sequence[str], message: int) -> None:
        """Sets the message of these attachments, by their ids, and their
        positions in it, from 1 in the order given. An attachment's
        message is set once, a sent one's to the user's message and a
        presented one's to the agent's, and none to a message of a session
        whose consolidation has begun; an id that names no attachment is
        refused."""

    @abstractmethod
    def turn_attachments(self, turn: str) -> tuple[Attachment, ...]:
        """The unattached presented attachments of a turn, by the
        conversation ID of its user's message, in the order they were
        written."""

    @abstractmethod
    def unattached_attachments(self, older_than: datetime
                               ) -> tuple[Attachment, ...]:
        """The unattached attachments, sent and presented, whose time is
        an instant before older_than's, oldest first: by instant, then in
        the order they were written."""

    @abstractmethod
    def remove_attachment(self, id: str) -> None:
        """Removes an unattached attachment. An attached one is never
        removed, and an id that names no attachment is refused."""

    # The record: settings.

    @abstractmethod
    def settings(self) -> SettingsRow:
        """The one settings row, each limit and count None while it is
        unset."""

    @abstractmethod
    def change_settings(self, values: Mapping[str, int | None]) -> None:
        """Sets the values named, each by the name of its field of
        SettingsRow, the parties' entities among them; None unsets a limit
        or a count, or a party. The others are left as they are."""

    @abstractmethod
    def has_dated_rows(self) -> bool:
        """Whether the record holds any episode, event or summary."""

    # The record: entities and relationships.

    @abstractmethod
    def entities(self, ids: Collection[int] | None = None
                 ) -> tuple[Entity, ...]:
        """Every entity, or those with these ids, by id. An id no
        entity holds is passed over. By id is a base order: a caller that
        lists entities otherwise, as by when an episode last concerned
        them, sorts them by its own rule."""

    @abstractmethod
    def entity_by_key(self, key: str) -> Entity | None:
        """The entity whose name has this key, or None."""

    @abstractmethod
    def add_entity(self, name: str, key: str, other_names: Sequence[str],
                   index_line: str, task: int | None) -> int:
        """Writes an entity, with an empty profile and no profile_task, and
        gives its id. task is the task that found it, or None when the host
        named it. A key another entity holds is refused."""

    @abstractmethod
    def rename_entities(self, namings: Sequence[Naming]) -> None:
        """Writes each naming to the entity whose id it names, all at once:
        a key need be unique only once every one is written, so that two
        entities may exchange names. Nothing else of an entity is written.
        A naming whose id names no entity, or an entity named twice, is
        refused."""

    @abstractmethod
    def relationships(self, among: Collection[int] | None = None
                      ) -> tuple[Relationship, ...]:
        """Every relationship, or those whose two entities are both
        among these, by id."""

    @abstractmethod
    def relationship(self, id: int) -> Relationship | None:
        """The relationship with this id, or None."""

    @abstractmethod
    def add_relationship(self, first: int, second: int,
                         task: int | None) -> int:
        """Writes the relationship of two entities, with an empty
        profile and no profile_task, and gives its id. first is the lower
        id; a pair in the
        other order, or one already held, is refused. task is the task
        that found it, or None when the host made it."""

    # The record: profiles.

    @abstractmethod
    def write_profile(self, owner: Owner, profile: str, index_line: str,
                      time: datetime, last_event: int | None,
                      task: int) -> None:
        """Keeps the owner's current profile as history, with the time and
        last event of this change and the task that wrote that profile, the
        owner's profile_task; then sets the owner's profile, index line,
        profile time and last event to those given, and its profile_task
        to task. last_event is None for a profile written when no event
        changed the owner, and is kept as None. The owner's own task, which
        created it, is not changed."""

    @abstractmethod
    def profile_history(self, owner: Owner) -> tuple[History, ...]:
        """The owner's earlier profiles, oldest first."""

    # The record: episodes.

    @abstractmethod
    def add_episode(self, start: datetime, end: datetime,
                    period: tuple[str, date], sentence: str, kind: str,
                    message: int, task: int,
                    entities: Collection[int]) -> int:
        """Writes an episode with this range, which belongs to this
        period, said in this message and concerning these entities, with
        no event and replacing nothing, and gives its id. A range that
        ends before it starts is refused, and so is one that starts after
        the instant of its message, and a period other than the finest
        that contains the range."""

    @abstractmethod
    def episode(self, id: int) -> Episode | None:
        """The episode with this id, live or replaced, or None."""

    @abstractmethod
    def episodes_of_tasks(self, tasks: Collection[int]
                          ) -> tuple[Episode, ...]:
        """The episodes these tasks wrote, live and replaced, by id."""

    @abstractmethod
    def join_event(self, episodes: Collection[int], event: int) -> None:
        """Sets the event of these episodes. An episode's event is set
        once."""

    @abstractmethod
    def replace_episode(self, correction: int, older: int) -> None:
        """Records that a correction replaces an older episode: sets the
        correction's replaces, and marks the older one replaced by it. Each
        is set once."""

    @abstractmethod
    def episodes_concerning(self, before: int, entities: Collection[int]
                            ) -> tuple[tuple[Episode, int], ...]:
        """The live episodes with ids below before that concern any of
        these entities, by id, each with how many of them it concerns. By
        id is a base order: a caller that ranks them sorts them by its own
        rule."""

    @abstractmethod
    def episodes_overlapping(self, before: int, start: datetime,
                             end: datetime) -> tuple[Episode, ...]:
        """The live episodes with ids below before whose range overlaps
        the range from start to end, by id: those that share an instant
        with it, where a range holds its start and not its end, and a
        moment its one instant. By id is a base order: a caller that
        ranks them sorts them by its own rule."""

    # The record: events.

    @abstractmethod
    def add_event(self, start: datetime, end: datetime,
                  period: tuple[str, date], text: str, task: int,
                  replaces: int | None = None) -> int:
        """Writes an event with this range, which belongs to this period,
        and gives its id. A range that ends before it starts is refused,
        and so is a period other than the finest that contains the range.
        An event that replaces another names it here, and the older event
        is marked replaced by it, in the same operation."""

    @abstractmethod
    def event(self, id: int) -> Event | None:
        """The event with this id, live or replaced, or None."""

    @abstractmethod
    def events_of_tasks(self, tasks: Collection[int]) -> tuple[Event, ...]:
        """The events these tasks wrote, live and replaced, by id. By id
        is a base order: a caller that lists them in the order they
        happened sorts them by its own rule."""

    @abstractmethod
    def add_change(self, event: int, owner: Owner) -> None:
        """Records that an event changed an owner's profile, once per
        owner and event."""

    @abstractmethod
    def changes_of(self, event: int) -> tuple[Owner, ...]:
        """The owners an event changed, in the order they were
        recorded."""

    @abstractmethod
    def events_changing(self, owner: Owner) -> tuple[Event, ...]:
        """Every event that changed an owner, live and replaced, by
        start, then by end, then by id. That is a base order: a caller
        that lists them otherwise, as newest first, sorts them by its own
        rule."""

    @abstractmethod
    def episodes_of_events(self, events: Collection[int]
                           ) -> tuple[Episode, ...]:
        """The live episodes joined to any of these events, by start,
        then by end, then by id."""

    # The record: patterns.

    @abstractmethod
    def add_pattern(self, entity: int, week: date, text: str,
                    episodes: Collection[int], written: datetime,
                    task: int) -> int:
        """Writes a pattern of an entity in a week, named by its Monday,
        resting on these episodes, written at this time by this task, and
        live, and gives its id. Its episodes are written with it, and it
        takes none after. It rests on at least two episodes, each live and
        named once, that start in its week and on at least two different
        days of it, by the day each one's range starts in, a day starting
        at the hour the settings give; a pattern that does not is
        refused."""

    @abstractmethod
    def patterns(self, weeks: Collection[date] | None = None,
                 entities: Collection[int] | None = None, *,
                 replaced: bool = False) -> tuple[Pattern, ...]:
        """The patterns of these weeks, each named by its Monday, and of
        these entities: with no weeks, those of every week, and with no
        entities, those of every entity; the live ones alone, or with
        replaced, the replaced ones too. They come by week, then by id.
        That is a base order: a caller that lists them otherwise, as by
        entity, sorts them by its own rule."""

    @abstractmethod
    def replace_patterns(self, week: date, task: int) -> int:
        """Marks every live pattern of a week, named by its Monday,
        replaced by this task, which found the week's patterns again, and
        gives how many it marked. Nothing else of a pattern is written. A
        pattern is replaced once, and only by a task queued after the one
        that wrote it. A week named by a day that is not a Monday is
        refused, as it is when a pattern is written."""

    # The record: periods and search.

    @abstractmethod
    def period_rows(self, periods: Collection[tuple[str, date]]
                    ) -> tuple[Event | Episode, ...]:
        """The live events, and the live episodes that joined no event,
        that belong to any of these periods: by start, then by end, then
        events before episodes, then by id. A row belongs to the one
        period it was written with, so a week gives none of its days'
        rows. That is a base order: a caller that lists them otherwise, as
        newest first or every event before any episode, sorts them by its
        own rule, from each row's kind, range and id."""

    @abstractmethod
    def episodes_of_periods(self, periods: Collection[tuple[str, date]]
                            ) -> tuple[Episode, ...]:
        """The live episodes that belong to any of these periods, whether
        or not they joined an event: by start, then by end, then by id. An
        episode belongs to the one period it was written with, so a week
        gives none of its days' episodes. That is a base order: a caller
        that lists them otherwise, as under the events they joined, sorts
        them by its own rule."""

    @abstractmethod
    def held_periods(self) -> frozenset[tuple[str, date]]:
        """Each distinct period of a live event, or of a live episode
        that joined no event."""

    @abstractmethod
    def last_seen(self) -> dict[int, datetime]:
        """Each entity that a live episode concerns, by id, with the
        start of the latest such episode: by start, then by end, then by
        id."""

    @abstractmethod
    def search(self, source: str, words: tuple[str, ...],
               before: int | None = None) -> tuple[Match, ...]:
        """The rows of one source that hold any of the words, each as a
        Match with its rank: source is "episode", "event", "entity" or
        "relationship"; an entity is found by its names, index line and
        profile, a relationship by its index line and profile. Episodes and
        events are live alone. A word matches stemmed and with its accents
        folded, and each word is matched whole, as a phrase of the parts
        the index divides it into. With before, only ids below it. No word
        gives none.

        The rank is 1 for the best match, and each lower score takes the
        rank after the one above it; rows of equal score share a rank. The
        matches come by rank, then by id: a base order, within which a
        caller breaks a tie by its own rule. How the adapter scores a match
        is its own, and the score never crosses the port."""

    # The record: summaries.

    @abstractmethod
    def summaries(self, kind: str | None = None, first: date | None = None,
                  last: date | None = None) -> tuple[Summary, ...]:
        """Every summary, or those of one kind, by first day, then by
        kind from day to year. With first, only those kept under that day
        or a later one; with last, only those kept under that day or an
        earlier one; so that a caller that wants a few days reads only
        theirs."""

    @abstractmethod
    def put_summary(self, kind: str, first_day: date, text: str,
                    written: datetime, task: int) -> None:
        """Writes a period's summary in place of any it had, not
        stale."""

    @abstractmethod
    def mark_stale(self, periods: Iterable[tuple[str, date]]) -> int:
        """Marks stale the summaries of these periods, each a kind and a
        first day, that exist and are not stale already, and gives how
        many it marked."""

    @abstractmethod
    def remove_summary(self, kind: str, first_day: date) -> None:
        """Removes a period's summary if it is stale. A current one is
        left as it is."""

    # The record: a session's context.

    @abstractmethod
    def context(self, session: str) -> tuple[Part, ...] | None:
        """A session's stored parts, in order, or None when none are
        stored."""

    @abstractmethod
    def save_context(self, session: str, parts: Sequence[Part],
                     built: datetime) -> None:
        """Stores a session's parts, in order, with the time they were
        built. They are stored once, and never changed or deleted."""

    # The task queue.

    @abstractmethod
    def add_task(self, kind: str, input: Any, created: datetime,
                 parent: int | None = None,
                 consolidation: int | None = None) -> int:
        """Queues a task, pending, with no attempt, and gives its id. A
        task with a parent belongs to its parent's consolidation."""

    @abstractmethod
    def task(self, id: int) -> TaskRow | None:
        """The task with this id, or None."""

    @abstractmethod
    def next_pending(self) -> TaskRow | None:
        """The pending task to take next, or None: the oldest pending
        task of any consolidation, by id, and only when there is none the
        oldest other."""

    @abstractmethod
    def save_task(self, id: int, *, state: str, attempts: int, output: Any,
                  error: str | None, reasons: list[str] | None,
                  usage: dict | None, started: datetime | None,
                  finished: datetime | None) -> None:
        """Writes the fields of a task that change, by its id: its state,
        attempts, output, error, reasons, usage, started and finished, each
        as given. Its fixed fields, kind, input, parent, consolidation and
        created, cannot be passed. An id that names no task is refused, and
        so is a task made running while another is: one task at a time
        runs."""

    @abstractmethod
    def recover_running(self) -> int:
        """Makes every running task pending, changing nothing else of
        it, and gives how many there were."""

    @abstractmethod
    def list_tasks(self, limit: int, state: str | None = None
                   ) -> tuple[TaskRow, ...]:
        """At most limit tasks, newest first, by id; with state, only
        those in it."""

    @abstractmethod
    def tasks_in(self, states: Collection[str],
                 kinds: Collection[str] | None = None
                 ) -> tuple[TaskRow, ...]:
        """The tasks in any of these states, and with kinds, only those
        of these kinds, by id."""

    @abstractmethod
    def task_ids(self, consolidation: int) -> tuple[int, ...]:
        """The ids of a consolidation's tasks, ascending."""

    @abstractmethod
    def consolidation_counts(self, consolidation: int) -> Counts | None:
        """A consolidation's counts of tasks, or None when no
        consolidation has this id."""


class Store(ABC):
    """An open database, behind an adapter. Each public operation of the
    memory runs in exactly one unit of work, which logic is handed. Units
    do not nest: write() or read() while a unit is open is a defect, and
    raises."""

    @abstractmethod
    def write(self) -> AbstractContextManager[Unit]:
        """A unit that writes, as a context manager: a transaction that holds
        the database's write lock from its start, so that a check in logic
        followed by a write cannot race another writer. It commits when its
        block ends, and rolls back when its block raises. When the database
        has already ended the transaction by itself, after a failure inside
        the block, the exit rolls back nothing more, and the block's error
        goes on as it was raised."""

    @abstractmethod
    def read(self) -> AbstractContextManager[Unit]:
        """A unit that reads, as a context manager: one snapshot of the
        database, in which every write is refused with WriteRefusedError.
        It ends without a commit. When the database has already ended the
        transaction by itself, after a failure inside the block, the exit
        ends nothing more, and the block's error goes on as it was
        raised."""

    @property
    @abstractmethod
    def schema_version(self) -> int:
        """The version of the schema the database is at, as the database
        itself records it. It is read, and never set."""

    @abstractmethod
    def close(self) -> None:
        """Closes the database. Closing twice does nothing."""
