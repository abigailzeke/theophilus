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
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, NamedTuple, Protocol

from palace.ports.provider import Usage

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
    """A version of the moment of this number, with the numbers of the
    episodes that it belongs to, in the order of the log, once a run has found
    them."""

    number: int
    version: int
    episodes: tuple[int, ...] = ()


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
    the line that says who it is; and its three parts, each prose, and empty
    while nothing is known. The line is one of 1 to 200 characters."""

    line: str
    facts: str = ""
    state: str = ""
    essence: str = ""


@dataclass(frozen=True)
class Entity:
    """An entity, by the name that it has now, and its other names, with a
    version of its profile, the current one where no other was asked for. No
    version holds a name. role is user or agent for the two parties, and None
    for anyone else. A name is one line of 1 to 200 characters."""

    number: int
    role: str | None
    name: str
    other_names: tuple[str, ...]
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
class Relationship:
    """The relationship of two entities, by their numbers, the lower first,
    with the line of its current profile, which says what the two are to each
    other, and the last episode that names both by the order of the log, or
    None when none does."""

    number: int
    first: int
    second: int
    line: str
    last: Place | None


@dataclass(frozen=True)
class RelationshipProfile:
    """What a version of the profile of a relationship holds: the line that
    says what the two are to each other; the three parts that an entity's has
    too; and what each of the two does for the other. Each is as Profile has
    its own."""

    line: str
    facts: str = ""
    state: str = ""
    essence: str = ""
    for_each_other: str = ""


@dataclass(frozen=True)
class Pair:
    """A relationship whole, as Entity is a person: its two entities, by their
    numbers, the lower first, with the version of its profile that is the
    current one."""

    number: int
    first: int
    second: int
    version: int
    profile: RelationshipProfile


# Whose a profile is: the number of the one person that it is of, or those of
# the two whose relationship it is of, the lower first. A pair is named so
# before it has a relationship too.
Whose = tuple[int, ...]


class Source(NamedTuple):
    """A record that a version of a profile says something by, or that marks
    one: an event, by its number and by that of its version, or an episode, by
    its number."""

    event: int | None = None
    version: int | None = None
    episode: int | None = None


@dataclass(frozen=True)
class Mentioned:
    """A name that episodes mention, as the last of them by the order of the
    log has it, with that episode and its text. what says what the thing is,
    as the last of them to say so has it, or is None while none does."""

    name: str
    last: Place
    text: str
    what: str | None = None


class SaidToBe(NamedTuple):
    """What a thing is, in the words of the episode that gave them, and where
    that stands."""

    what: str
    by: Place


@dataclass(frozen=True)
class DayStart:
    """The hour a day starts, and what gave it: default, file or
    variable."""

    hour: int
    set_by: str


@dataclass(frozen=True)
class At:
    """A step of a run, by where it is: the function; the first of the
    messages it is given, None for one that is given none; of a message that
    is read in parts the number of the part, from 1; where several calls
    of the function may begin at that message, the number of this one, from
    1; and whose profile it is about, or nobody's."""

    function: str
    message: int | None = None
    part: int | None = None
    call: int | None = None
    whose: Whose = ()


@dataclass(frozen=True)
class NewRun:
    """A run as it starts. task is its ID to the host, 32 hexadecimal digits.
    requested_by is user, share, clock or full, and requested the time of the
    request. It takes in the messages up to through, and none up to after,
    where that is given. at is the step that it takes up, and count how often
    that step has ended the service, or failed as it would again: both are
    those of the failed run that it finishes, and None and 0 for any other.
    release is the one of the service that counted it. provider and model are
    what it is to call, the first by the name that the settings have it by,
    and the second None for the provider's own. day_start is the hour a day
    starts as the run does. Every time is an aware one, as Making has it."""

    task: str
    requested_by: str
    requested: datetime
    through: int
    after: int | None
    started: datetime
    provider: str
    model: str | None
    at: At | None
    count: int
    release: str
    day_start: DayStart


@dataclass(frozen=True)
class RunFailure:
    """Why a run failed: the kind, in one word; the sentence that says it;
    and when a limit ends, where that was told."""

    kind: str
    message: str
    until: datetime | None = None


@dataclass(frozen=True)
class Run(NewRun):
    """A run as it stands. state is working, completed or failed. begins_after
    is the last message that it need not take in: the last one that the last
    completed run before it took in, or where none has completed the one that
    after names, or 0. done is how many calls it has stored, and total how
    many it is known to need. answered has the functions of which the model
    that it calls now answered a call, whatever became of that answer.
    unanswered is how many
    messages in a row, each asked about by itself, have come to no answer
    since one was, of which not_valid were in a request that the provider took
    for one that is not valid. leaves_aside is whether it asks no more about
    what a run before it set aside, and leaves that for the next, and waited
    whether a request that was not valid has been waited for, and made again.
    last_model and usage are what its last call that told of each told.
    left_stale is how many profiles were out of date as it ended, as end_run
    has them, and 0 until then."""

    number: int
    state: str
    begins_after: int
    done: int
    total: int
    answered: frozenset[str]
    unanswered: int
    not_valid: int
    leaves_aside: bool
    waited: bool
    last_model: str | None
    usage: Usage | None
    ended: datetime | None
    failure: RunFailure | None
    left_stale: int = 0

    @property
    def messages(self) -> int:
        """How many messages, up to through, no completed run had taken
        in."""
        return max(0, self.through - self.begins_after)


@dataclass(frozen=True)
class NewStep:
    """What a run has stored of one step: the first and the last of the
    messages it was given, each None for one that was given none, and of a
    message that is read in parts the number of the part, with cut_by, the
    most tokens of a part that the message was cut by. answer is a JSON value:
    of a step that reads messages the model's own, and None where they could
    not be read and were set aside; and of any other what its function keeps
    of the step. call is the number of one of several that begin at one
    message, and whose whose profile it is about, as At has the two."""

    function: str
    first: int | None
    last: int | None
    part: int | None
    cut_by: int | None
    answer: Any
    call: int | None = None
    whose: Whose = ()


class Stored(NamedTuple):
    """A step as the run of this number has stored it, with its own number, as
    Covered has it."""

    run: int
    step: NewStep
    number: int


class Covered(NamedTuple):
    """The messages of a step that a run has stored, as NewStep has them;
    whether they were read, and not set aside; whether what is set aside is
    late, as Aside has it; and the step's number, which is above that of every
    step that was stored before it."""

    run: int
    first: int
    last: int
    part: int | None
    cut_by: int | None
    read: bool
    late: bool = False
    number: int = 0


@dataclass(frozen=True)
class Aside:
    """A message that could not be read, or the part of it, as NewStep has
    one; how often the model answered about it, and nothing of that could be
    kept; the provider and the model of the last such time, or of the first
    time it was asked about, as a run has them; whether it is late, which is
    that the last call about it came to no answer; and whether it was not
    taken, which is that nothing came of it since the provider took the
    request for one that is not valid, or since the model declined: what is so
    would be refused again beside anything else. tried is the number
    of the last step that was about it, as Covered has a step's, by which that
    which was tried longest ago is known. It is the memory's own, and is not
    looked at in what is written."""

    message: int
    part: int | None
    cut_by: int | None
    tries: int
    provider: str
    model: str | None
    late: bool
    not_taken: bool = False
    tried: int = 0


@dataclass(frozen=True)
class Refusal:
    """What was to be decided about, and was refused to the end: by which run
    last; how often by now; and what that run called then, the provider and
    the model, as a run has them. late is of what a profile is to be told
    alone: whether the last run asked about it by itself, and no answer came
    in time, which says nothing of it. Once there is an answer about such a
    one, how often it was refused is counted anew."""

    run: int
    tries: int
    provider: str
    model: str | None
    late: bool = False


class RefusedEpisode(NamedTuple):
    """An episode that waits to be decided about since its batch was refused:
    where it stands; the number of the first episode of that batch, by which
    those of one batch are known; whether it was not taken, as Aside has it;
    whether its batch was not taken, though it is by itself, for no one thing
    of what stood beside it, each of which was looked at; whether an event
    holds it by now, as one that a later batch was given it beside may; and
    the refusal."""

    place: Place
    batch: int
    not_taken: bool
    looked_through: bool
    held: bool
    refusal: Refusal


class RefusedJoin(NamedTuple):
    """A join that waits for its event to be written since that was refused:
    the step that says it; its number among the joins there, from 1; and the
    refusal."""

    step: Stored
    number: int
    refusal: Refusal


class Waiting(NamedTuple):
    """What a profile has still to take in: an event, which stands at the last
    of its episodes, or where event is None the episode of the place, which no
    event holds. refusal is the last there was since it is as it is now, or
    None while nobody has asked about it."""

    place: Place
    event: int | None
    refusal: Refusal | None


class BesideNone(NamedTuple):
    """What is given beside nothing else, by the numbers of the episodes and of
    the events."""

    episodes: frozenset[int]
    events: frozenset[int]


@dataclass(frozen=True)
class NewEpisode:
    """An episode to write, of the run of this number. kind is happened, said
    or asked, and said_by user or agent. text is one line of 1 to 500
    characters. told_from and told_to are the time it tells of, each as it was
    told, as YYYY, YYYY-MM, YYYY-MM-DD or YYYY-MM-DDTHH:MM.

    messages are the numbers of those it came from, at least one. entities
    are those it names, by their numbers, and mentions the names of whatever
    else it names, each a line as an entity's name is. Each has whether the
    episode is about it, as at least one is, and there are at most twelve of
    the two together. things has what some of these mentions are, by their
    names in mentions, where the episode is the one to say so: each a line of
    1 to 100 characters with no control character."""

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
    things: Mapping[str, str] = field(default_factory=dict, kw_only=True)


@dataclass(frozen=True)
class Episode(NewEpisode):
    """An episode of the memory, with its number. time is that of its first
    message, the first in the log, and day the one it was said on. messages
    are in the order of the log, and names has the name that each of its
    entities has now, by its number. event is the number of the event that
    holds it now, and None for a loose one. what has what each of its mentions
    is, by its name, in the words that stand for it now, whichever episode gave
    them, and has none for one of which nothing says it."""

    number: int
    time: datetime
    day: date
    names: Mapping[int, str]
    event: int | None = None
    what: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class NewEvent:
    """What a version of an event holds. text says what is now known of one
    thing, in one line of 1 to 1,000 characters. told_from and told_to are the
    time it tells of, as NewEpisode has them, and told_days the first day and
    the last of that, or None when it tells of none. episodes are the numbers
    of those that are the one thing, two at the least, each once."""

    text: str
    told_from: str | None
    told_to: str | None
    told_days: tuple[date, date] | None
    episodes: tuple[int, ...]


@dataclass(frozen=True)
class Event(NewEvent):
    """A version of the event of this number, with what its episodes make it.
    They are in the order of the log. lasting is whether one of them is. days
    are those on which one was said, names the people that they name, as
    Episode has them, and mentions the names of whatever else they do. Each of
    these is there once, in the order in which an episode last had it, and as
    that one has it: the last is the newest, and the last day is that of the
    last episode. what has what each of the mentions is, as Episode has it,
    though the episode that gave it be in no event. asks is whether one of its
    episodes is a lasting request, and happened whether one is a happening.

    about has the numbers of the people whom its first telling that lasts is
    about, in their order: of the episodes of its first version that last, the
    one which the memory was told first, whomever one that has joined them
    since is about. Where none of these is about a person, it is the first of
    the others that last which is. One that does not last gives nobody."""

    number: int
    version: int
    lasting: bool
    days: tuple[date, ...]
    names: Mapping[int, str]
    mentions: tuple[str, ...]
    what: Mapping[str, str] = field(default_factory=dict)
    about: tuple[int, ...] = ()
    asks: bool = False
    happened: bool = False


class Unit(Protocol):
    """One transaction."""

    def add_message(self, message: NewMessage) -> int:
        """Append a message to the log, and return its number, which is one
        above the last, and 1 for the first. No message holds its key."""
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

    def messages(self, after: int, through: int, most: int) -> list[Message]:
        """The messages that follow the one of the number after, up to the
        one of the number through, and at most `most` of them."""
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

    def ready_to_index(self) -> None:
        """Raises StorageUnavailable when a record that is searched for would
        not be found as the others are if it were written now, because what a
        search finds them by was made by other rules than those it would be
        written by."""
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

    def open_moments(self, through: int) -> list[Moment]:
        """The moments whose episodes are still to be looked for, in the order
        of the messages that were the newest as they were kept: of those that
        were kept by the message of this number, each that belongs to no
        episode now, and that no run was given. Another version of a moment is
        the same one where its words, its note and that message are."""
        ...

    def give_moment(self, number: int, version: int) -> None:
        """Say that a run was given that version of a moment, to find its
        episodes, and has done so, once and for good. It waits no more, where
        it was refused before."""
        ...

    def refuse_moment(self, run: int, number: int, version: int) -> None:
        """Say that this run asked about that version of a moment by itself,
        and was refused to the end by what it calls now, once more where it was
        before. The moment waits."""
        ...

    def refused_moments(self) -> dict[int, Refusal]:
        """The last refusal of each moment that waits since it was refused as
        it is now, by its number. What is the same moment, open_moments
        says."""
        ...

    def link_moment(self, number: int, version: int,
                    episodes: Collection[int]) -> None:
        """Say which episodes that version of a moment belongs to, each once
        and for good."""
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

    def add_entity(self, role: str | None, name: str,
                   other_names: Sequence[str], profile: Profile,
                   making: Making) -> int:
        """Add an entity of this name and these other names, with the first
        version of its profile, and return its number, which is above every
        other's. There is one of each role."""
        ...

    def rename(self, entity: int, name: str,
               other_names: Sequence[str]) -> None:
        """Have an entity be called this, with these other names, in the
        place of what it was called. Nothing else of the memory changes."""
        ...

    def names(self) -> dict[int, str]:
        """The name that each entity has now, by its number."""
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

    def entity(self, number: int, version: int | None = None
               ) -> Entity | None:
        """The entity of this number, with that version of its profile, or
        with its current one. None when there is none."""
        ...

    def add_relationship(self, one: int, other: int,
                         profile: RelationshipProfile, making: Making) -> int:
        """Add the relationship of two entities, with the first version of
        its profile, and return its number. The two have none yet."""
        ...

    def add_relationship_profile(self, relationship: int, version: int,
                                 profile: RelationshipProfile, making: Making
                                 ) -> None:
        """Write the next version of the profile of a relationship, as
        add_profile does that of an entity's."""
        ...

    def pair(self, number: int, version: int | None = None) -> Pair | None:
        """The relationship of this number, with that version of its profile,
        or with its current one. None when there is none."""
        ...

    def pair_of(self, one: int, other: int) -> Pair | None:
        """The relationship of two entities, whichever of them is given first,
        or None while they have none."""
        ...

    def relationships(self, among: Collection[int]) -> list[Relationship]:
        """The relationships there are between two of these entities, in the
        order of their numbers."""
        ...

    def newest_relationship(self) -> int:
        """The number of the newest relationship, or 0 when there is none."""
        ...

    def pairs_of(self, entity: int, *, newest: int, newest_episode: int,
                 skip: int, most: int) -> list[Pair]:
        """The relationships of an entity, of those numbered up to newest: the
        one first that both are named in by the last episode in the order of
        the log, of the episodes numbered up to newest_episode, and those
        that none names both of last. Among equals the newest comes first.
        Skips the first skip of them, and gives at most `most`."""
        ...

    # What a profile rests on, whether it is stale, and what it has still to
    # take in. What rests on a version of an event rests on the event, and a
    # version rests on what each before it says something by, as far back as
    # one was made from the other. Whoever has sources or a mark has a
    # profile: two without a relationship have none.

    def add_sources(self, whose: Whose, version: int,
                    sources: Collection[Source]) -> None:
        """Say by which records a version of a profile, which was just
        written, says what it does, each of them once and for good."""
        ...

    def rests_on(self, whose: Whose) -> list[tuple[int, Source]]:
        """The records that the current version of a profile rests on, each
        with the version that says something by it, the last version first."""
        ...

    def last_made(self, whose: Whose, by: Collection[str]
                  ) -> datetime | None:
        """When the last of the versions was made that the current one of a
        profile comes from, itself among them, and that one of these functions
        made; or None where none of them made any."""
        ...

    def told_until(self, whose: Whose, first: date,
                   last: date) -> list[Event | Episode]:
        """Of the records that the current version of a profile rests on, each
        once and as it is by now, an episode that an event holds as that
        event: those that tell of a time whose last day is one of these, from
        the first to the last."""
        ...

    def resting_on(self, event: int, version: int) -> list[Whose]:
        """Whose profiles rest, in their current version, on this event,
        whichever version of it, or on an episode that this version of it has:
        the people's by their numbers, and then the pairs'."""
        ...

    def mark(self, whose: Whose, cause: Source, by: int | str) -> None:
        """Mark the current version of a profile as stale, by what has changed
        under it, or by what it is to take in and was refused. by is the
        number of the run that raises the mark, or the name of the command
        that does. One that was marked for the same cause stays as it was."""
        ...

    def is_marked(self, whose: Whose, version: int) -> bool:
        """Whether this version of a profile was marked."""
        ...

    def marks(self, whose: Whose) -> list[Source]:
        """By what the current version of a profile is marked, in the order in
        which the marks were raised."""
        ...

    def marked(self) -> list[Whose]:
        """Whose profiles are marked in their current version: the one first
        that rests on the last episode in the order of the log, of all that
        each rests on, where an event is as it is now. Those that rest on
        nothing come last, and among equals the order is that of
        resting_on."""
        ...

    def name_pair(self, episode: int, one: int, other: int) -> None:
        """Say that an episode changes the relationship of these two, once and
        for good."""
        ...

    def pair_named(self, episodes: Collection[int]) -> Whose | None:
        """The two whose relationship was said to be changed by one of these
        episodes that lasts before that of any other two was, or None where
        that was said of none."""
        ...

    def begin_to_wait(self, *, episodes: Collection[int] = (),
                      events: Collection[int] = ()) -> None:
        """Have these wait to be taken in by a profile, as what nobody has
        asked about, though one waited already and was refused: an event has
        another version then."""
        ...

    def waiting(self) -> list[Waiting]:
        """What waits to be taken in by a profile, in the order of the log."""
        ...

    def wait_no_more(self, *, episodes: Collection[int] = (),
                     events: Collection[int] = ()) -> None:
        """Have those of these that wait to be taken in do so no more."""
        ...

    def refuse_waiting(self, run: int, *, episodes: Collection[int] = (),
                       events: Collection[int] = (), late: bool = False
                       ) -> None:
        """Say that this run was refused to the end, by what it calls now,
        what a profile would have made of these, once more for each that was
        refused before, of those that wait. late is as Refusal has it."""
        ...

    def refuse_profile(self, run: int, whose: Whose,
                       late: bool = False) -> None:
        """Say that this run was refused a marked profile that has nothing to
        take in, by what it calls now, once more where another run was before.
        It waits to be made again. late is as Refusal has it, and so is the
        profile where anything of it was in this run."""
        ...

    def refused_profiles(self) -> dict[Whose, Refusal]:
        """The last refusal of each marked profile that waits to be made
        again, in the order that resting_on has."""
        ...

    def answer_profile(self, whose: Whose) -> None:
        """Say no more that a profile waits to be made again, where it
        does."""
        ...

    def add_run(self, run: NewRun) -> int:
        """Add a run, which is working from then on, and return its number.
        No other is working."""
        ...

    def run_is_working(self) -> bool:
        """Whether a run is working, one that a stop cut off among them."""
        ...

    def last_run(self) -> Run | None:
        """The run that was added last, which is the one that works, where
        one does."""
        ...

    def run(self, task: str) -> Run | None:
        """The run of this ID to the host."""
        ...

    def run_before(self, run: int) -> Run | None:
        """The run that was added before this one, or None before the
        first."""
        ...

    def consolidated(self) -> int | None:
        """The last message that a completed run took in, or None while no run
        has completed."""
        ...

    def choose(self, run: int, provider: str, model: str | None) -> None:
        """Have a run that is working call this provider and this model from
        then on, each as NewRun has it. Where either is another than before,
        no function had an answer of these yet."""
        ...

    def begin_step(self, run: int, at: At | None, count: int, release: str,
                   total: int) -> None:
        """Have a run that is working be at this step, which is counted so
        often, by this release, with so many calls in all known to be
        needed. at is None before its first."""
        ...

    def clear_count(self, run: int, release: str) -> None:
        """Count nothing any more of the step that a run is at, or failed at.
        It is this release that does so."""
        ...

    def tell_answer(self, run: int, function: str, model: str | None,
                    usage: Usage | None) -> None:
        """Keep that the model answered a call of this function of a run, and
        what that told, each but where it is None. No message is unanswered
        from then on."""
        ...

    def tell_unanswered(self, run: int, not_valid: bool) -> int:
        """Count one message more in a row that the run came to no answer
        about, and whether that was since the request was not valid. Returns
        how many in a row there are by now."""
        ...

    def tell_waited(self, run: int) -> None:
        """Say that the run has waited for a request that was not valid, and
        makes it again."""
        ...

    def leave_aside(self, run: int) -> None:
        """Have the run ask no more about what a run before it set aside, for
        good, and count anew what comes to no answer."""
        ...

    def add_step(self, run: int, step: NewStep) -> int:
        """Add what a run has stored of a step, which is done from then on,
        and counted no more, and return its number."""
        ...

    def covered(self, run: int, function: str) -> list[Covered]:
        """The messages of each step of this function that the run has
        stored, and the failed runs that it finishes, in their order."""
        ...

    def stored(self, run: int, function: str) -> list[Stored]:
        """The same steps, each whole, with its answer."""
        ...

    def put_aside(self, run: int, aside: Aside) -> None:
        """Set a message aside, or a part of one, that this run could not
        read, in the place of what is said of it already."""
        ...

    def refused(self, run: int) -> int:
        """How many messages this run, which is working, has set aside since
        nothing that the model answered about them could be kept."""
        ...

    def tried_again(self, aside: Aside) -> None:
        """Say of a message that is set aside, or of the part of one, how
        often it was tried by now, and with what."""
        ...

    def take_back(self, message: int, part: int | None) -> None:
        """Say no more that a message is set aside, or a part of one, where
        it is."""
        ...

    def aside_of(self, message: int) -> list[Aside]:
        """What is set aside of a message, whichever run set it aside: the
        whole of it, or parts, in their order."""
        ...

    def left_aside(self) -> list[Aside]:
        """What is set aside of the messages that completed runs took in, and
        that none has read since, in the order of the log. A failed run may
        have set it aside, where the one that finished it left it as it
        was."""
        ...

    def end_run(self, run: int, ended: datetime, failure: RunFailure | None,
                count: int, not_there: int = 0) -> None:
        """End a run that is working, as one that has completed or for this
        failure, with how many profiles are out of date then: those that are
        marked, and as many more as not_there says, which no mark can be of.
        count is that of the step it failed at, and 0 for one that has
        completed."""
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
        mentions are of one name, and what it says that one is, is given by
        the name that stands there."""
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
                 kind: str | None = None, lasting: bool | None = None,
                 joined: bool = False) -> list[Episode]:
        """At most `most` loose episodes, or with joined of all there are, of
        those numbered up to newest, the last in the order of the log first,
        and only those that come after the one of the number after in that.

        about has, for each of those that an episode is to name, the numbers
        of the entities any one of which will do. first and last bound an
        episode's days, both included: it is one of them when the day it was
        said on is, or a day of the time it tells of."""
        ...

    def episodes_before(self, message: int, *, most: int,
                        without: Collection[int] = ()) -> list[Episode]:
        """At most `most` of all the episodes there are, joined or not, whose
        first message is one up to that of this number, the last in the order
        of the log first, but for those of the numbers without."""
        ...

    def episodes_at(self, message: int) -> list[Episode]:
        """Every episode whose first message is this one, in the order of
        their numbers."""
        ...

    def search_episodes(self, words: Sequence[str], *, newest: int,
                        skip: int, most: int, first: date | None = None,
                        last: date | None = None) -> list[Episode]:
        """The loose episodes whose text or whose mentions hold any of the
        words, or what they themselves say that one of these is, as
        search_messages has it, of the days that episodes has. No word is
        found that begins in one name, or in what it is, and ends in the
        next."""
        ...

    def mentioned(self, before: int) -> list[Mentioned]:
        """Every name that is mentioned by the episodes whose first message
        stands before the one of this number in the log, each once, with what
        said_to_be has for it by then. An episode that waits since it was not
        taken is none of these, though what it says that a thing is stands as
        any other's does. They are the same whenever they are asked for, once
        all that stands before that message was read, and none of it waits
        so."""
        ...

    def said_to_be(self, name: str, through: int) -> SaidToBe | None:
        """What a thing is, as the last to say so has it of the episodes whose
        first message is one up to that of this number, or None where none
        says it."""
        ...

    def newest_event(self) -> int:
        """The number of the newest event, or 0 when there is none."""
        ...

    def add_event(self, number: int, version: int, event: NewEvent,
                  making: Making) -> None:
        """Write a version of an event, which is its current one from then
        on, whole, with its episodes, none of which another event holds. Its
        number is one more than that of the version before it, and 1 for an
        event there was not. An episode that the version before had, and this
        one has not, is loose again."""
        ...

    def event(self, number: int, version: int | None = None) -> Event | None:
        """That version of an event, or its current one. None when there is
        none."""
        ...

    def search_events(self, words: Sequence[str], *, newest: int, skip: int,
                      most: int, first: date | None = None,
                      last: date | None = None) -> list[Event]:
        """The events that hold any of the words, as search_messages has it:
        in the text of their current version, or in an episode that this
        holds, as search_episodes finds one. Each is there once, at the best
        of its places. first and last bound an event's days, both included: it
        is one of them when one of its episodes was said on it, or when it is
        a day of the time that the event tells of."""
        ...

    def what_happened(self, *, newest: int, most: int,
                      after: int | None = None,
                      about: Sequence[Collection[int]] = (),
                      first: date | None = None, last: date | None = None
                      ) -> list[Event | Episode]:
        """At most `most` current events and loose episodes, the last in the
        order of the log first, where an event stands at its last episode. Of
        these places only those that episodes has by newest and by after.

        An event names whomever one of its episodes does, and is of the days
        that search_events has. For the rest about, first and last are as in
        episodes."""
        ...

    def leave_pending(self, episode: int) -> None:
        """Have the request that an episode is wait to be settled. It asks,
        and is lasting. One that was left to wait before stays as it is,
        settled or not."""
        ...

    def requests(self, *, newest: int, most: int, after: int | None = None
                 ) -> list[Episode]:
        """The episodes of the requests that wait, by their places as episodes
        has them. Of those that one event holds it is the last alone, since
        they are one request."""
        ...

    def settle(self, episode: int, version: int | None) -> int | None:
        """Settle the request that an episode is, and every one that waits and
        that the same event holds, by this version of the instructions, or by
        none. Returns how many of them waited, or None when the episode is no
        request."""
        ...

    # What a run asks for that decides which episodes are one thing. to_come
    # has, for each run some of whose episodes are still to be decided about,
    # the place from which on they all are: neither the episode there nor any
    # that stands after it and that the same run made is given.

    def episodes_of_run(self, run: int, *, most: int,
                        after: Place | None = None) -> list[Episode]:
        """At most `most` of the episodes that a run made, or a failed run
        that it finishes, the first in the order of the log first, and only
        those that stand after a place in it."""
        ...

    def unfinished_episodes(self) -> list[int]:
        """The numbers of the episodes that a run made which has not
        completed, and since which none has, but for those that an event holds
        by now."""
        ...

    def refuse_episodes(self, run: int, batch: int, episodes: Collection[int],
                        not_taken: bool, looked_through: bool = False) -> None:
        """Say that this run was refused these episodes to the end, by what it
        calls now, each once more where it was before, and of not_taken and of
        looked_through what RefusedEpisode has. They are of the batch that
        begins with the episode of the number batch, and wait to be decided
        about."""
        ...

    def refused_episodes(self) -> list[RefusedEpisode]:
        """The episodes that wait since they were refused, whichever run it
        was that they were refused to, in the order of the log."""
        ...

    def decided_about(self, episodes: Collection[int]) -> None:
        """Say no more that these episodes wait, those of them that do."""
        ...

    def refuse_join(self, run: int, step: int, number: int) -> None:
        """Say that this run was refused the event of a join to the end, by
        what it calls now, once more where it was before. The join is named as
        RefusedJoin has it, by the number of its step, and waits for its event
        to be written."""
        ...

    def refused_joins(self) -> list[RefusedJoin]:
        """The joins that wait since they were refused, whichever run it was
        that they were refused to, in the order in which they were decided
        on."""
        ...

    def answer_join(self, step: int, number: int) -> None:
        """Say no more that a join waits, named as refuse_join has it, where it
        does."""
        ...

    def leave_out(self, run: int, episodes: Collection[int],
                  events: Collection[int]) -> None:
        """Say that what this run calls now did not take these episodes and
        these events, as they are, beside something else."""
        ...

    def left_out(self, provider: str, model: str | None) -> BesideNone:
        """What this provider and this model did not take beside something
        else, and are the last that did not. An event is none of these any more
        once it has another version."""
        ...

    def episodes_of_days(self, days: Collection[date],
                         before: Place) -> list[Episode]:
        """The episodes that were said on one of these days and that stand
        before a place in the log, in its order."""
        ...

    def events_by_words(self, words: Sequence[str], *, most: int,
                        without: Collection[int] = ()) -> list[Event]:
        """The events whose own text holds any of the words, ranked as
        search_messages has it, but for those of the numbers without."""
        ...

    def episodes_by_words(self, words: Sequence[str], *, most: int,
                          to_come: Mapping[int, Place],
                          without: Collection[int] = ()) -> list[Episode]:
        """The loose episodes that search_episodes finds, ranked as there,
        but for those to come and for those of the numbers without."""
        ...

    def by_name(self, people: Collection[int], names: Collection[str], *,
                most: int, to_come: Mapping[int, Place],
                without_events: Collection[int] = (),
                without_episodes: Collection[int] = ()
                ) -> list[Event | Episode]:
        """The events and the loose episodes that name one of these entities
        or hold a mention that is one with one of these names, the last in the
        order of the log first, as what_happened has it, but for those to come
        and for those of the numbers without."""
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
