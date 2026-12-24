"""The db port: what the core asks of the database, and what it is given.

Database gives a unit of work, a transaction that writes or one that only
reads, and every operation on what is stored is a unit's. A write is on disk
once its unit has ended. The core counts and names records and knows what a
day is, and the adapter knows how records are stored, searched and
encrypted."""

from collections.abc import (
    Callable,
    Collection,
    Iterator,
    Mapping,
    Sequence,
)
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import date, datetime
from typing import NamedTuple, Protocol

# Why the database could not be read or written, each in one word that a
# host can act on.
OPENING = "opening"
STOPPING = "stopping"
KEY_MISSING = "key_missing"
KEY_REFUSED = "key_refused"
# The key does not open the file, or the file is damaged: which of the two
# cannot be told.
KEY_OR_FILE = "key_or_file"
OTHER_VERSION = "other_version"
OTHER_PROGRAM = "other_program"
IN_USE = "in_use"
NO_ACCESS = "no_access"
DISK_FULL = "disk_full"
FAILED = "failed"

REASONS = (OPENING, STOPPING, KEY_MISSING, KEY_REFUSED, KEY_OR_FILE,
           OTHER_VERSION, OTHER_PROGRAM, IN_USE, NO_ACCESS, DISK_FULL,
           FAILED)


class StorageUnavailable(Exception):
    """The database could not be read or written. reason is one of REASONS,
    and the message says it as the end of a sentence, with no path, no key
    and nothing that is stored."""

    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message)
        self.reason = reason


class OutOfTime(Exception):
    """A read was ended before it was done: the time it was given had
    passed, or its caller had gone. waited is true when the wait for its
    turn is what took the time: it had not begun, or had waited for longer
    than it read."""

    def __init__(self, waited: bool = False) -> None:
        super().__init__()
        self.waited = waited


# Whether the caller of a read has gone, so that nobody waits for it.
Gone = Callable[[], bool]


@dataclass(frozen=True)
class Attachment:
    """A file a message came with, by its name and its type alone."""

    name: str
    media_type: str


@dataclass(frozen=True)
class NewMessage:
    """A message to append. key is the host's own ID of it, and time an
    aware datetime, to the millisecond."""

    key: str
    time: datetime
    sender: str
    name: str
    text: str
    attachments: tuple[Attachment, ...]


@dataclass(frozen=True)
class Message(NewMessage):
    """A message of the log, with its number, by which the log is
    ordered."""

    number: int


@dataclass(frozen=True)
class Making:
    """How a version of a record was made: when, an aware datetime, to the
    millisecond; by which tool or command, in one word; and from which
    version of the same record, None for the first."""

    time: datetime
    by: str
    source: int | None


@dataclass(frozen=True)
class NewMoment:
    """What a version of a moment holds: the agent's words, when they were
    kept, as Making has its time, and the number of the newest message then,
    None in an empty log."""

    what: str
    note: str
    kept: datetime
    last_message: int | None


@dataclass(frozen=True)
class Moment(NewMoment):
    """A version of the moment of this number."""

    number: int
    version: int


@dataclass(frozen=True)
class Edit:
    """An edit of a text: replace in the place of find."""

    find: str
    replace: str


@dataclass(frozen=True)
class Instructions:
    """A version of the instructions: their whole text, and the edits that
    made it of the version source, or none for one that no edit made."""

    version: int
    text: str
    edits: tuple[Edit, ...]
    source: int | None


@dataclass(frozen=True)
class Profile:
    """What a version of the profile of an entity, which is a person, holds:
    the name; the other names; the line that says who it is; and its three
    parts, each prose, and empty while nothing is known. A name is one line
    of 1 to 200 characters, and so is the line."""

    name: str
    other_names: tuple[str, ...]
    line: str
    facts: str = ""
    state: str = ""
    essence: str = ""


@dataclass(frozen=True)
class Entity:
    """An entity, with the version of its profile that is the current one.
    role is user or agent for the two parties, and None for anyone else."""

    number: int
    role: str | None
    version: int
    profile: Profile


class Place(NamedTuple):
    """Where an episode stands in the order of the log: by the number of its
    first message, and then by its own."""

    message: int
    episode: int


@dataclass(frozen=True)
class Person:
    """An entity, and the last episode that names it by the order of the log,
    or None when none does."""

    entity: Entity
    last: Place | None


@dataclass(frozen=True)
class Mentioned:
    """A name that episodes mention, as the last of them by the order of the
    log has it, with that episode and its text."""

    name: str
    last: Place
    text: str


@dataclass(frozen=True)
class NewRun:
    """A run as it starts. task is its ID to the host, 32 hexadecimal digits.
    requested_by is user, share, clock or full, and requested the time of the
    request. It takes in the messages up to through, and none up to after,
    where that is given. count is how often the step that it takes up has
    ended the service or failed by a fault of the service's own, which a run
    that finishes a failed one has from that one, and release the one of the
    service that counted it. provider and model are what it is to call, the
    first by the name that the settings have it by, and the second None for
    the provider's own. day_start_hour is the hour a day starts as the
    run does. Every time is an aware one, as Making has it."""

    task: str
    requested_by: str
    requested: datetime
    through: int
    after: int | None
    started: datetime
    provider: str
    model: str | None
    count: int
    release: str
    day_start_hour: int


@dataclass(frozen=True)
class DayStart:
    """The hour a day starts, and what gave it: default, file or
    variable."""

    hour: int
    set_by: str


@dataclass(frozen=True)
class NewEpisode:
    """An episode to write, of the run of this number. kind is happened, said
    or asked, and said_by user or agent. text is one line of 1 to 500
    characters. told_from and told_to are the time it tells of, each as it was
    told, as YYYY, YYYY-MM, YYYY-MM-DD or YYYY-MM-DDTHH:MM.

    messages are the numbers of those it came from, at least one. entities
    are those it names, by their numbers, and mentions the names of whatever
    else it names, each a line as a profile's name is. Each has whether the
    episode is about it, as at least one is, and there are at most twelve of
    the two together, so that a result always holds an episode's row beside
    the largest message."""

    run: int
    kind: str
    lasting: bool
    said_by: str
    text: str
    told_from: str | None
    told_to: str | None
    messages: tuple[int, ...]
    entities: Mapping[int, bool]
    mentions: Mapping[str, bool]


@dataclass(frozen=True)
class Episode(NewEpisode):
    """An episode of the memory, with its number. time is that of its first
    message, the first in the log, and day the one it was said on. messages
    are in the order of the log, and names has the name that each of its
    entities has now, by its number."""

    number: int
    time: datetime
    day: date
    names: Mapping[int, str]


class Unit(Protocol):
    """One transaction."""

    def add_message(self, message: NewMessage) -> int:
        """Append a message to the log, and return its number, which is
        above every other's. No message holds its key."""
        ...

    def message_of_key(self, key: str) -> Message | None:
        """The message the host gave this key."""
        ...

    def message(self, number: int) -> Message | None:
        """The message of this number."""
        ...

    def newest_message(self) -> int:
        """The number of the newest message, or 0 for an empty log."""
        ...

    def search_messages(self, words: Sequence[str], *, newest: int,
                        skip: int, most: int,
                        since: datetime | None = None,
                        before: datetime | None = None) -> list[Message]:
        """The messages that hold any of the words, the best match by BM25
        first and the newest first among equals, of those numbered up to
        newest. Skips the first skip of them, and gives at most `most`. What
        a word is, ports.words says, and in a script written without spaces
        one is found inside another.

        since and before bound each message's own local time, and are given
        without an offset: a message is at or after the one, and before the
        other. A word may hold punctuation, and its parts are then found
        side by side."""
        ...

    def newest_moment(self) -> int:
        """The number of the newest moment, or 0 when there is none."""
        ...

    def search_moments(self, words: Sequence[str], *, newest: int,
                       skip: int, most: int,
                       since: datetime | None = None,
                       before: datetime | None = None) -> list[Moment]:
        """The moments whose current version holds any of the words, as
        search_messages has it, each by the time it was kept."""
        ...

    def add_moment(self, number: int, version: int, moment: NewMoment,
                   making: Making) -> None:
        """Write a version of a moment, which is its current one from then
        on. Its number is one more than that of the version before it, and
        1 for a moment there was not."""
        ...

    def ready_for_moments(self) -> None:
        """Raises StorageUnavailable when a moment written now would not be
        found as the others are, because what a search finds them by was made
        by other rules than those it would be written by."""
        ...

    def moments(self) -> list[Moment]:
        """The current version of every moment, in the order of their
        numbers. The core lets there be only so many."""
        ...

    def moment(self, number: int,
               version: int | None = None) -> Moment | None:
        """That version of a moment, or its current one. None when there is
        none."""
        ...

    def moment_versions(self, number: int, *, newest: int, skip: int,
                        most: int) -> list[Moment]:
        """The versions of a moment, the newest first, of those numbered up
        to newest. Skips the first skip of them, and gives at most
        `most`."""
        ...

    def add_instructions(self, version: int, text: str,
                         edits: Sequence[Edit], making: Making) -> None:
        """Write a version of the instructions, which is the current one
        from then on. Its number is one more than the last, and 1 for the
        first."""
        ...

    def instructions(self, version: int | None = None
                     ) -> Instructions | None:
        """That version of the instructions, or the current one. None when
        there is none."""
        ...

    def add_entity(self, role: str | None, profile: Profile,
                   making: Making) -> int:
        """Add an entity with the first version of its profile, and return
        its number, which is above every other's. There is one of each
        role."""
        ...

    def add_profile(self, entity: int, version: int, profile: Profile,
                    making: Making) -> None:
        """Write the next version of the profile of an entity, which is the
        current one from then on. Its number is one more than the last."""
        ...

    def party(self, role: str) -> Entity | None:
        """The entity of this role."""
        ...

    def entities(self) -> list[Entity]:
        """Every entity, in the order of their numbers."""
        ...

    def people(self) -> list[Person]:
        """Every entity, in the order of their numbers, each with the last
        episode that names it."""
        ...

    def add_relationship(self, one: int, other: int, line: str,
                         making: Making) -> int:
        """Add the relationship of two entities, with the first version of
        its profile, which holds this line and nothing else, and return its
        number. The two have none yet."""
        ...

    def add_run(self, run: NewRun) -> int:
        """Add a run, which is working from then on, and return its number.
        No other is working."""
        ...

    def run_is_working(self) -> bool:
        """Whether a run is working, one that a stop cut off among them."""
        ...

    def day_start(self) -> DayStart | None:
        """The hour a day starts, as it was kept with the first episode, or
        None while there is no episode."""
        ...

    def keep_day_start(self, start: DayStart) -> None:
        """Keep the hour a day starts, for good. It is kept once, before the
        first episode is added."""
        ...

    def add_episode(self, episode: NewEpisode, day: date,
                    told: tuple[date, date] | None) -> int:
        """Add an episode, said on this day, and return its number, which is
        above every other's. told is the first day and the last of the time
        that it tells of, or None when it tells of none. No two of its
        mentions are of one name."""
        ...

    def newest_episode(self) -> int:
        """The number of the newest episode, or 0 when there is none."""
        ...

    def episode(self, number: int) -> Episode | None:
        """The episode of this number."""
        ...

    def episodes(self, *, newest: int, most: int, after: int | None = None,
                 about: Sequence[Collection[int]] = (),
                 first: date | None = None, last: date | None = None,
                 kind: str | None = None, lasting: bool | None = None
                 ) -> list[Episode]:
        """At most `most` episodes of those numbered up to newest, the last
        in the order of the log first, and only those that come after the one
        of the number after in that.

        about has, for each of those that an episode is to name, the numbers
        of the entities any one of which will do. first and last bound an
        episode's days, both included: it is one of them when the day it was
        said on is, or a day of the time it tells of."""
        ...

    def search_episodes(self, words: Sequence[str], *, newest: int,
                        skip: int, most: int, first: date | None = None,
                        last: date | None = None) -> list[Episode]:
        """The episodes whose text or whose mentions hold any of the words,
        as search_messages has it, of the days that episodes has. No word is
        found that begins in one name and ends in the next."""
        ...

    def mentioned(self, before: int) -> list[Mentioned]:
        """Every name that is mentioned by the episodes whose first message
        stands before the one of this number in the log, each once. They are
        the same whenever they are asked for, once all that stands before
        that message was read."""
        ...


class Database(Protocol):
    """The memory's database."""

    def writing(self) -> AbstractContextManager[Unit]:
        """A unit that may write. It waits for the unit under way, and goes
        before the reads that wait. It is committed as it ends, and rolled
        back when it raises. Raises StorageUnavailable."""
        ...

    def reading(self, seconds: float,
                gone: Gone) -> AbstractContextManager[Unit]:
        """A unit that only reads, and sees one state of the database. It is
        given so many seconds from when it is asked for, in which its wait
        for its turn is counted, and ends with OutOfTime once they have
        passed or, when it has begun, soon after gone says that nobody waits.
        Raises StorageUnavailable."""
        ...

    def places(self, texts: Sequence[str], words: Sequence[str], most: int,
               seconds: float, gone: Gone) -> Iterator[list[tuple[int, int]]]:
        """For each text, where the words stand in the part of it, of at
        most `most` characters, that a search for them ranks first: the
        start and the end of each, in order, or none when no part holds one.
        It needs no unit and holds nothing up, and has so many seconds for
        all the texts, as reading has: each text's places are given as they
        are found, and OutOfTime ends those that are left."""
        ...
