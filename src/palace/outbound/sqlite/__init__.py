"""The db port's adapter: one SQLite file, encrypted with SQLCipher.

SqliteDatabase is made unopened, and answers every unit with
StorageUnavailable until open has done its work, so that the service can
answer before its memory does. It is opened once. One connection serves it,
and one unit at a time uses it, by the turns that turns.py gives.

A file of an earlier version is upgraded as it is opened, once a copy of it
lies beside it, memory.before-upgrade.db for memory.db, encrypted with the
same key. One copy is kept, until the next upgrade replaces it. A file whose
second indexes were made by other rules, as another version of Python has
them, has those filled again as it is opened, and no copy is made for that,
since no record is changed."""

import errno
import json
import os
import sys
import time
from collections.abc import (
    Callable,
    Collection,
    Iterable,
    Iterator,
    Mapping,
    Sequence,
)
from contextlib import AbstractContextManager, contextmanager, suppress
from dataclasses import asdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, TypeVar

from palace.outbound.sqlite import characters, driver, schema, search
from palace.outbound.sqlite.turns import Turns
from palace.ports.db import (
    DISK_FULL,
    NO_ACCESS,
    OPENING,
    OTHER_VERSION,
    STOPPING,
    Aside,
    At,
    Attachment,
    BesideNone,
    Covered,
    Database,
    DayStart,
    Edit,
    Entity,
    Episode,
    Event,
    Gone,
    Instructions,
    Making,
    Mentioned,
    Message,
    Moment,
    NewEpisode,
    NewEvent,
    NewMessage,
    NewMoment,
    NewRun,
    NewStep,
    OutOfTime,
    Pair,
    Person,
    Place,
    Profile,
    RefusedEpisode,
    RefusedJoin,
    Refusal,
    Relationship,
    RelationshipProfile,
    Run,
    RunFailure,
    SaidToBe,
    Source,
    StorageUnavailable,
    Stored,
    Unit,
    Waiting,
    Whose,
)
from palace.ports.names import alike, in_turn
from palace.ports.provider import Usage
from palace.whole_file import replaced_whole

_Key = TypeVar("_Key")
_Held = TypeVar("_Held")

_OPENING = (OPENING, "it is still being opened")
_CLOSED = (STOPPING, "the service is stopping")

_COLUMNS = ("messages.id, messages.key, messages.time, messages.utc_offset, "
            "messages.sender, messages.name, messages.text, "
            "messages.attachments")

_MOMENT = "what, note, kept_at, kept_offset, last_message, moment, version"
_CURRENT_MOMENT = "what, note, time, utc_offset, last_message, id, version"

_ENTITY = ("id, role, version, name, other_names, line, facts, state, "
           "essence")
_PAIR = ("relationships.id, first, second, version, line, facts, state, "
         "essence, for_each_other")

# A run, with what is worked out of the others and of its steps, by the names
# that each has in _run.
_BEGINS_AFTER = ("coalesce((SELECT max(through) FROM runs AS other WHERE "
                 "other.state = 'completed' AND other.id < runs.id), "
                 "runs.after, 0)")
_OF_A_RUN = {
    **{name: name for name in (
        "id", "task", "state", "requested_by", "requested_at",
        "requested_offset", "through", "after", "started_at",
        "started_offset", "ended_at", "ended_offset", "provider", "model",
        "last_model", "usage", "total", "unanswered", "not_valid",
        "leaves_aside", "waited", "function", "at_message",
        "at_part", "at_call", "at_entity", "at_other", "left_stale", "count",
        "counted_by", "failure", "failure_message",
        "day_start_hour", "day_start_set_by")},
    "until_at": "failure_until", "until_offset": "failure_until_offset",
    "begins_after": _BEGINS_AFTER,
    "answered": "(SELECT json_group_array(function) FROM functions_answered "
                "WHERE run = runs.id)",
    "done": "(SELECT count(*) FROM steps WHERE run = runs.id)"}
_RUN = f"SELECT {', '.join(_OF_A_RUN.values())} FROM runs"

# A step, whole, by what _stored makes of it.
_STEP = ("steps.run, function, first_message, last_message, part, cut_by, "
         "answer, call, entity, other, steps.id")

# What is set aside, with the last step that was about it.
_ASIDE = """SELECT message, part, cut_by, tries, provider, model, late,
                not_taken, (SELECT max(id) FROM steps
                    WHERE first_message = message
                        AND part IS set_aside.part AND answer = 'null')
            FROM set_aside"""

# That a version of a moment, given, is the moment as it is now: the two are
# one where the words, the note and the message are.
_AS_IT_IS_NOW = """moment = moments.id AND given.what = moments.what
                        AND given.note = moments.note
                        AND given.last_message = moments.last_message"""

# What a record's own clock showed, in the form _local gives.
_LOCAL = "strftime('%Y-%m-%dT%H:%M:%f', time, utc_offset || ' minutes')"

# What bounds a search: the time that a record's own clock showed, or the days
# of an episode, the one it was said on and those of the time it tells of.
_BY_ITS_CLOCK = f"""(:since IS NULL OR {_LOCAL} >= :since)
                AND (:before IS NULL OR {_LOCAL} < :before)"""
_BY_ITS_DAYS = """((:first IS NULL OR day >= :first)
                    AND (:last IS NULL OR day <= :last)
                OR (:first IS NULL OR told_last_day >= :first)
                    AND (:last IS NULL OR told_first_day <= :last))"""

# Where an episode stands in the order of the log, and the last of them first.
_IN_THE_LOG = "first_message, episodes.id"
_LAST_FIRST = "first_message DESC, episodes.id DESC"

# The episodes of a list from where a page of it begins, which is after one of
# them and holds none that was written since its first page.
_FROM_HERE = f"""episodes.id <= :newest AND (:after IS NULL OR
                    ({_IN_THE_LOG}) < (SELECT {_IN_THE_LOG} FROM episodes
                        WHERE id = :after))"""

# The runs whose work a run has: its own, and the failed ones that it
# finishes.
_ITS_RUNS = """run <= :run AND run > (SELECT coalesce(max(id), 0) FROM runs
                WHERE state = 'completed' AND id < :run)"""

# The episodes of events, each beside the version that has it; those of one
# version; and those of the current one, for each of events.
_OF_AN_EVENT = ("event_episodes JOIN episodes "
                "ON episodes.id = event_episodes.episode")
_OF_THIS_VERSION = "event = ? AND event_episodes.version = ?"
_OF_ITS_OWN = ("event = events.id "
               "AND event_episodes.version = events.version")

# The event that holds an episode now, or null for a loose one. It is asked
# for one episode at a time, which the index answers at once.
_HELD_BY = "(SELECT event FROM joined WHERE episode = episodes.id)"
_LOOSE = f"{_HELD_BY} IS NULL"

# What bounds an event by its days: those on which one of its episodes was
# said, and those of the time that it tells of itself.
_BY_ITS_OWN_DAYS = f"""((:first IS NULL OR events.told_last_day >= :first)
                    AND (:last IS NULL OR events.told_first_day <= :last)
                OR EXISTS (SELECT 1 FROM {_OF_AN_EVENT} WHERE {_OF_ITS_OWN}
                    AND (:first IS NULL OR day >= :first)
                    AND (:last IS NULL OR day <= :last)))"""

# The current version of the profile of an entity, and of a relationship, of
# the number given; and those of them that are marked in it.
_CURRENT = "(SELECT max(version) FROM {0}_profile_versions WHERE {0} = {1})"
_IS_MARKED = """EXISTS (SELECT 1 FROM stale_marks WHERE entity IS {0}
                    AND relationship IS {1} AND version = {2})"""
_MARKED = {
    "entity": f"""SELECT id FROM entities
                WHERE {_IS_MARKED.format('entities.id', 'NULL',
                                         _CURRENT.format('entity',
                                                         'entities.id'))}""",
    "relationship": f"""SELECT id FROM relationships
                WHERE {_IS_MARKED.format('NULL', 'relationships.id',
                                         _CURRENT.format(
                                             'relationship',
                                             'relationships.id'))}"""}

# What a mark is of, and what it is marked by.
_CAUSED = "entity, relationship, version, event, event_version, episode"

# The last episode by the order of the log that names both of a relationship,
# of those numbered up to one. It is looked for from the end of what names the
# second of the two, whom the memory has known for less long, and who is named
# by fewer episodes than a party is.
_NAMING_BOTH = """SELECT one.episode FROM episode_entities AS one
                    INDEXED BY episode_entities_in_the_log
                WHERE one.entity = second AND one.episode <= :newest_episode
                    AND EXISTS (SELECT 1 FROM episode_entities AS other
                        WHERE other.episode = one.episode
                            AND other.entity = first)
                ORDER BY one.message DESC, one.episode DESC LIMIT 1"""

# People before pairs, and each of the two by their numbers.
_PEOPLE_FIRST = "other IS NOT NULL, entity, other"

# That an entity is named by an episode, and by one of an event's.
_NAMED = """SELECT 1 FROM episode_entities
                    WHERE episode_entities.episode = episodes.id"""
_NAMED_IN_IT = f"""SELECT 1 FROM event_episodes
                    JOIN episode_entities USING (episode)
                    WHERE {_OF_ITS_OWN}"""


def _line_of(kind: str, begins: str) -> str:
    """The versions that the current one of a profile was made from, each from
    the next, as far back as they go, itself the first; a table line of the
    record and the version, for each record that begins gives. kind is entity
    or relationship."""
    return f"""line (record, version) AS (
                SELECT record, {_CURRENT.format(kind, 'record')}
                    FROM ({begins})
                UNION ALL
                SELECT record, made_from
                    FROM line CROSS JOIN {kind}_profile_versions AS held
                        ON {kind} = record AND held.version = line.version
                    WHERE made_from IS NOT NULL)"""


def _said_to_be(name: str, columns: str = "what",
                within: str = "TRUE") -> str:
    """What the last episode to say it says that the thing of a name is, as
    alike has the name, of those within the bounds. It is looked for among the
    rows that say it alone, in the order of the log."""
    return f"""SELECT {columns} FROM episode_mentions AS said
                WHERE said.alike = {name} AND said.what IS NOT NULL
                    AND {within}
                ORDER BY said.message DESC, said.episode DESC LIMIT 1"""


class SqliteDatabase(Database):
    """The database in the file at path. key gives its key, and is asked
    once, as it opens."""

    def __init__(self, path: Path, key: Callable[[], str]) -> None:
        self._path = Path(path)
        self._key = key
        self._turns = Turns()
        self._connection: driver.Connection | None = None
        self._why = _OPENING

    def open(self) -> None:
        """Open the file, made when it is absent, and brought to this
        release's version, and to its rules, when it has others. Raises
        StorageUnavailable when it cannot, whatever the driver met, which
        every unit then does too, with the file left as it was. It can then
        be opened again."""
        self._open(self._brought_up)

    def open_as_it_is(self, see: Callable[[Unit], None]) -> None:
        """Open the file as open does, but only one that is there and is of
        this release's version, so that nothing is made and nothing upgraded,
        and its indexes are left as they are, whatever rules made them. see is
        first given a unit that cannot write, and when it raises, the file is
        not opened and its log is left where it lies."""
        self._open(lambda: self._as_it_is(see))

    def _open(self, opened: Callable[[], driver.Connection]) -> None:
        try:
            with driver.translated(any_error=True):
                self._connection = opened()
        except StorageUnavailable as error:
            self._why = (error.reason, str(error))
            raise

    def close(self) -> None:
        """Close the file, once the unit under way has ended and before the
        reads that wait, which are then refused."""
        with self._turns.writing():
            connection, self._connection = self._connection, None
            self._why = _CLOSED
            if connection is not None:
                with suppress(driver.Error):
                    connection.close()

    @contextmanager
    def writing(self) -> Iterator[Unit]:
        with self._unit(self._turns.writing(), "BEGIN IMMEDIATE") as unit:
            yield unit

    @contextmanager
    def reading(self, seconds: float, gone: Gone) -> Iterator[Unit]:
        asked = time.monotonic()
        with self._unit(self._turns.reading(seconds),
                        "BEGIN DEFERRED") as unit:
            begun = time.monotonic()
            try:
                with driver.translated(), driver.ended_after(
                        unit.connection, asked + seconds - begun, gone):
                    yield unit
            except OutOfTime as error:
                raise OutOfTime(waited=begun - asked >
                                time.monotonic() - begun) from error

    def places(self, texts: Sequence[str], words: Sequence[str], most: int,
               seconds: float, gone: Gone) -> Iterator[list[tuple[int, int]]]:
        return search.places(texts, words, most, seconds, gone)

    @contextmanager
    def _unit(self, turn: AbstractContextManager[None],
              begin: str) -> Iterator["SqliteUnit"]:
        if self._connection is None:
            raise StorageUnavailable(*self._why)
        with turn, driver.translated():
            connection = self._connection
            if connection is None:
                raise StorageUnavailable(*self._why)
            connection.execute(begin)
            try:
                yield SqliteUnit(connection)
                connection.execute("COMMIT")
            except BaseException:
                with suppress(driver.Error):
                    if connection.in_transaction:
                        connection.execute("ROLLBACK")
                raise

    def _brought_up(self) -> driver.Connection:
        key = self._key()
        _made(self._path)
        # A file that is refused is refused here, and stays as it was.
        driver.looked_at(self._path, key, schema.version_of)
        return self._connected(key, lambda connection: schema.upgrade(
            connection, lambda: self._keep_copy(key)))

    def _as_it_is(self, see: Callable[[Unit], None]) -> driver.Connection:
        if not self._path.exists():
            raise StorageUnavailable(NO_ACCESS, "its file is not there")
        key = self._key()

        def of_this_version(connection: driver.Connection) -> None:
            if schema.version_of(connection) != schema.VERSION:
                raise StorageUnavailable(
                    OTHER_VERSION, "its file is of an earlier version, which "
                                   "the service upgrades as it starts")

        def seen(connection: driver.Connection) -> None:
            connection.execute("BEGIN")
            of_this_version(connection)
            see(SqliteUnit(connection))

        driver.looked_at(self._path, key, seen)
        return self._connected(key, of_this_version)

    def _connected(self, key: str, ready: Callable[[driver.Connection], None]
                   ) -> driver.Connection:
        """A connection to the file, once ready has been given it."""
        connection = driver.connect(self._path, key)
        try:
            _configure(connection)
            ready(connection)
        except BaseException:
            connection.close()
            raise
        return connection

    def _keep_copy(self, key: str) -> None:
        """Copy the file beside it, in place of the copy before. The new one
        is known to open with the key before it is given its name."""
        path = self._path.with_name(
            f"{self._path.stem}.before-upgrade{self._path.suffix}")
        try:
            with replaced_whole(path) as new:
                driver.copied(self._path, key, new)
                driver.looked_at(new, key, schema.version_of)
        except OSError as error:
            raise StorageUnavailable(
                DISK_FULL if error.errno == errno.ENOSPC else NO_ACCESS,
                f"it is of an earlier version, and the copy that is kept of "
                f"it before it is upgraded cannot be made ({error.strerror})"
            ) from error


class SqliteUnit(Unit):
    """One transaction on the connection."""

    def __init__(self, connection: driver.Connection) -> None:
        self.connection = connection
        self._execute = connection.execute

    def add_message(self, message: NewMessage) -> int:
        return self._execute(
            "INSERT INTO messages (key, time, utc_offset, sender, name, "
            "text, attachments) VALUES (?, ?, ?, ?, ?, ?, ?) RETURNING id",
            (message.key, *_columns(message.time), message.sender,
             message.name, message.text,
             _json([asdict(each) for each in message.attachments]))
        ).fetchall()[0][0]

    def message_of_key(self, key: str) -> Message | None:
        return self._message("messages.key = ?", key)

    def message(self, number: int) -> Message | None:
        return self._message("messages.id = ?", number)

    def newest_message(self) -> int:
        return self._execute(
            "SELECT coalesce(max(id), 0) FROM messages").fetchone()[0]

    def messages(self, after: int, through: int, most: int) -> list[Message]:
        return [_read(row) for row in self._execute(
            f"SELECT {_COLUMNS} FROM messages WHERE id > ? AND id <= ? "
            f"ORDER BY id LIMIT ?", (after, through, most))]

    def search_messages(self, words: Sequence[str], *, newest: int,
                        skip: int, most: int,
                        since: datetime | None = None,
                        before: datetime | None = None) -> list[Message]:
        return [self._message("id = ?", number) for number in self._found(
            "messages", words, newest, skip, most, _BY_ITS_CLOCK,
            since=_local(since), before=_local(before))]

    def newest_moment(self) -> int:
        return self._execute(
            "SELECT coalesce(max(id), 0) FROM moments").fetchone()[0]

    def search_moments(self, words: Sequence[str], *, newest: int,
                       skip: int, most: int,
                       since: datetime | None = None,
                       before: datetime | None = None) -> list[Moment]:
        return [self.moment(number) for number in self._found(
            "moments", words, newest, skip, most, _BY_ITS_CLOCK,
            since=_local(since), before=_local(before))]

    def add_moment(self, number: int, version: int, moment: NewMoment,
                   making: Making) -> None:
        self._execute(
            "INSERT INTO moment_versions (moment, version, made_at, "
            "made_offset, made_by, made_from, what, note, kept_at, "
            "kept_offset, last_message) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, "
            "?, ?)",
            (number, version, *_columns(making.time), making.by,
             making.source, moment.what, moment.note, *_columns(moment.kept),
             moment.last_message))

    def ready_to_index(self) -> None:
        made, own = schema.rules_of(self.connection), characters.RULES
        if made != own:
            by = "by rules that its file does not name" if made is None else \
                f"with Unicode {made[1]} (rules {made[0]})"
            raise StorageUnavailable(
                OTHER_VERSION,
                f"its index was made {by}, and this Python has Unicode "
                f"{own[1]} (rules {own[0]}). The service makes its index anew "
                f"when it first starts after an update, which can take a "
                f"while. If it has not started since, stop it if it runs, "
                f"and start it. Then run this again with the service's "
                f"Python")

    def moments(self) -> list[Moment]:
        return self._moments(f"SELECT {_CURRENT_MOMENT} FROM moments "
                             f"ORDER BY id")

    def moment(self, number: int,
               version: int | None = None) -> Moment | None:
        found = self._moments(
            f"SELECT {_CURRENT_MOMENT} FROM moments WHERE id = ?", number
        ) if version is None else self._moments(
            f"SELECT {_MOMENT} FROM moment_versions "
            f"WHERE moment = ? AND version = ?", number, version)
        return found[0] if found else None

    def moment_versions(self, number: int, *, newest: int, skip: int,
                        most: int) -> list[Moment]:
        return self._moments(
            f"SELECT {_MOMENT} FROM moment_versions WHERE moment = ? AND "
            f"version <= ? ORDER BY version DESC LIMIT ? OFFSET ?", number,
            newest, most, skip)

    def open_moments(self, through: int) -> list[Moment]:
        return self._moments(
            f"""SELECT {_CURRENT_MOMENT} FROM moments
            WHERE last_message <= ?
                AND NOT EXISTS (SELECT 1 FROM moment_episodes
                    WHERE moment = moments.id
                        AND version = moments.version)
                AND NOT EXISTS (SELECT 1 FROM moments_given
                    JOIN moment_versions AS given USING (moment, version)
                    WHERE {_AS_IT_IS_NOW})
            ORDER BY last_message, id""", through)

    def give_moment(self, number: int, version: int) -> None:
        self._execute("INSERT INTO moments_given (moment, version) "
                      "VALUES (?, ?)", (number, version))
        self._execute("DELETE FROM refused_moments WHERE moment = ?",
                      (number,))

    def refuse_moment(self, run: int, number: int, version: int) -> None:
        self._refuse("refused_moments", run,
                     {"moment": number, "version": version})

    def refused_moments(self) -> dict[int, Refusal]:
        # Of versions that are one the last that was refused comes last.
        return {number: Refusal(*refusal) for number, *refusal in
                self._execute(f"""SELECT id, run, tries, provider, model
            FROM refused_moments
                JOIN moment_versions AS given USING (moment, version)
                JOIN moments ON {_AS_IT_IS_NOW}
            ORDER BY id, given.version""")}

    def link_moment(self, number: int, version: int,
                    episodes: Collection[int]) -> None:
        for episode in episodes:
            self._execute("INSERT INTO moment_episodes (moment, version, "
                          "episode) VALUES (?, ?, ?)",
                          (number, version, episode))

    def add_instructions(self, version: int, text: str,
                         edits: Sequence[Edit], making: Making) -> None:
        self._execute(
            "INSERT INTO instructions_versions (version, made_at, "
            "made_offset, made_by, made_from, text, edits) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (version, *_columns(making.time), making.by, making.source, text,
             _json([asdict(each) for each in edits])))

    def instructions(self, version: int | None = None
                     ) -> Instructions | None:
        row = self._execute(
            "SELECT version, text, edits, made_from "
            "FROM instructions_versions WHERE version = coalesce(?, "
            "(SELECT max(version) FROM instructions_versions))",
            (version,)).fetchone()
        if row is None:
            return None
        number, text, edits, source = row
        return Instructions(number, text, tuple(
            Edit(**each) for each in json.loads(edits)), source)

    def add_entity(self, role: str | None, profile: Profile,
                   making: Making) -> int:
        [[number]] = self._execute(
            "INSERT INTO entities (role) VALUES (?) RETURNING id",
            (role,)).fetchall()
        self.add_profile(number, 1, profile, making)
        return number

    def add_profile(self, entity: int, version: int, profile: Profile,
                    making: Making) -> None:
        self._execute(
            "INSERT INTO entity_profile_versions (entity, version, made_at, "
            "made_offset, made_by, made_from, name, other_names, line, "
            "facts, state, essence) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (entity, version, *_columns(making.time), making.by,
             making.source, profile.name, _json(profile.other_names),
             profile.line, profile.facts, profile.state, profile.essence))

    def party(self, role: str) -> Entity | None:
        row = self._execute(f"SELECT {_ENTITY} FROM entity_profiles "
                            f"WHERE role = ?", (role,)).fetchone()
        return None if row is None else _entity(row)

    def entities(self) -> list[Entity]:
        return [_entity(row) for row in self._execute(
            f"SELECT {_ENTITY} FROM entity_profiles ORDER BY id")]

    def people(self) -> list[Person]:
        return [Person(_entity(row), None if last is None else
                       Place(message, last))
                for *row, message, last in self._execute(
                    f"""SELECT {_ENTITY}, message, episode
            FROM entity_profiles LEFT JOIN episode_entities AS latest
                ON latest.entity = id AND latest.episode = (
                    SELECT episode FROM episode_entities AS every
                        INDEXED BY episode_entities_in_the_log
                    WHERE every.entity = id
                    ORDER BY every.message DESC, every.episode DESC LIMIT 1)
            ORDER BY id""")]

    def entity(self, number: int, version: int | None = None
               ) -> Entity | None:
        row = self._execute(
            f"SELECT {_ENTITY} FROM entities JOIN entity_profile_versions "
            f"ON entity = id WHERE id = ? AND version = coalesce(?, "
            f"{_CURRENT.format('entity', 'id')})",
            (number, version)).fetchone()
        return None if row is None else _entity(row)

    def add_relationship(self, one: int, other: int,
                         profile: RelationshipProfile, making: Making) -> int:
        [[number]] = self._execute(
            "INSERT INTO relationships (first, second) VALUES (?, ?) "
            "RETURNING id", sorted((one, other))).fetchall()
        self.add_relationship_profile(number, 1, profile, making)
        return number

    def add_relationship_profile(self, relationship: int, version: int,
                                 profile: RelationshipProfile, making: Making
                                 ) -> None:
        self._execute(
            "INSERT INTO relationship_profile_versions (relationship, "
            "version, made_at, made_offset, made_by, made_from, line, facts, "
            "state, essence, for_each_other) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (relationship, version, *_columns(making.time), making.by,
             making.source, profile.line, profile.facts, profile.state,
             profile.essence, profile.for_each_other))

    def pair(self, number: int, version: int | None = None) -> Pair | None:
        return self._pair("relationships.id = ?", version, number)

    def pair_of(self, one: int, other: int) -> Pair | None:
        return self._pair("(first, second) = (?, ?)", None,
                          *sorted((one, other)))

    def newest_relationship(self) -> int:
        return self._execute("SELECT coalesce(max(id), 0) "
                             "FROM relationships").fetchone()[0]

    def pairs_of(self, entity: int, *, newest: int, newest_episode: int,
                 skip: int, most: int) -> list[Pair]:
        return [self.pair(number) for number, in self._execute(
            f"""SELECT relationships.id FROM relationships
            LEFT JOIN episodes AS latest ON latest.id = ({_NAMING_BOTH})
            WHERE (first = :entity OR second = :entity)
                AND relationships.id <= :newest
            ORDER BY latest.first_message DESC, latest.id DESC,
                relationships.id DESC LIMIT :most OFFSET :skip""",
            {"entity": entity, "newest": newest, "most": most, "skip": skip,
             "newest_episode": newest_episode}).fetchall()]

    def relationships(self, among: Collection[int]) -> list[Relationship]:
        return [Relationship(number, first, second, line, None if last is None
                             else Place(message, last))
                for number, first, second, line, message, last
                in self._execute(f"""
            SELECT relationships.id, first, second, line, first_message,
                latest.id
            FROM relationships JOIN relationship_profile_versions AS profile
                ON relationship = relationships.id AND version = (
                    SELECT max(version) FROM relationship_profile_versions
                    WHERE relationship = relationships.id)
            LEFT JOIN episodes AS latest ON latest.id = ({_NAMING_BOTH})
            WHERE first IN {_among(among)} AND second IN {_among(among)}
            ORDER BY relationships.id""", {"newest_episode": sys.maxsize})]

    def add_sources(self, whose: Whose, version: int,
                    sources: Collection[Source]) -> None:
        for source in sources:
            self._execute(
                "INSERT INTO sources (entity, relationship, version, event, "
                "event_version, episode) VALUES (?, ?, ?, ?, ?, ?)",
                (*self._record_of(whose), version, *source))

    def rests_on(self, whose: Whose) -> list[tuple[int, Source]]:
        entity, relationship = self._record_of(whose)
        return [(version, Source(*source)) for version, *source in
                self._execute(f"""
            WITH RECURSIVE {_line_of(_kind(whose), 'SELECT :record AS record')}
            SELECT version, event, event_version, episode
            FROM line CROSS JOIN sources USING (version)
            WHERE entity IS :entity AND relationship IS :relationship
            ORDER BY version DESC, sources.id""", {
                    "record": entity or relationship, "entity": entity,
                    "relationship": relationship})]

    def last_made(self, whose: Whose, by: Collection[str]
                  ) -> datetime | None:
        kind, (entity, relationship) = _kind(whose), self._record_of(whose)
        row = self._execute(f"""
            WITH RECURSIVE {_line_of(kind, 'SELECT ? AS record')}
            SELECT made_at, made_offset
            FROM line CROSS JOIN {kind}_profile_versions AS held
                ON held.{kind} = record AND held.version = line.version
            WHERE made_by IN ({', '.join('?' * len(by))})
            ORDER BY line.version DESC LIMIT 1""",
                            (entity or relationship, *by)).fetchone()
        return None if row is None else _time(*row)

    def told_until(self, whose: Whose, first: date,
                   last: date) -> list[Event | Episode]:
        kind, (entity, relationship) = _kind(whose), self._record_of(whose)
        return [self.episode(episode) if event is None else self.event(event)
                for event, episode in self._execute(f"""
            WITH RECURSIVE {_line_of(kind, 'SELECT :record AS record')},
            rests (event, episode) AS MATERIALIZED (
                SELECT DISTINCT ifnull(event, held_by),
                    iif(held_by IS NULL, episode, NULL)
                FROM (SELECT event, episode, (SELECT event FROM joined
                        WHERE episode = sources.episode) AS held_by
                    FROM line CROSS JOIN sources USING (version)
                    WHERE entity IS :entity AND relationship IS :relationship))
            SELECT event, NULL FROM rests CROSS JOIN events ON id = event
                WHERE told_last_day BETWEEN :first AND :last
            UNION ALL
            SELECT NULL, episode FROM rests CROSS JOIN episodes ON id = episode
                WHERE told_last_day BETWEEN :first AND :last""", {
                    "record": entity or relationship, "entity": entity,
                    "relationship": relationship, "first": _day(first),
                    "last": _day(last)}).fetchall()]

    def resting_on(self, event: int, version: int) -> list[Whose]:
        found: list[Whose] = []
        for kind, whose in (("entity", "record"), (
                "relationship", "first, second")):
            # What rests on the event, and on an episode of this version.
            found += self._execute(f"""
            WITH RECURSIVE found (record, version) AS MATERIALIZED (
                SELECT {kind}, version FROM sources
                    WHERE event = :event AND {kind} IS NOT NULL
                UNION
                SELECT {kind}, sources.version
                    FROM event_episodes CROSS JOIN sources USING (episode)
                    WHERE event_episodes.event = :event
                        AND event_episodes.version = :version
                        AND {kind} IS NOT NULL),
            {_line_of(kind, 'SELECT DISTINCT record FROM found')}
            SELECT DISTINCT {whose}
            FROM line CROSS JOIN found USING (record, version)
                {'CROSS JOIN relationships ON id = record'
                 if kind == 'relationship' else ''}
            ORDER BY {whose}""", {"event": event, "version": version})
        return found

    def mark(self, whose: Whose, cause: Source, by: int | str) -> None:
        entity, relationship = self._record_of(whose)
        [[version]] = self._execute(
            f"SELECT {_CURRENT.format(_kind(whose), '?')}",
            (entity or relationship,)).fetchall()
        mark = entity, relationship, version, *cause
        if self._execute(f"SELECT 1 FROM stale_marks WHERE ({_CAUSED}) IS "
                         f"(?, ?, ?, ?, ?, ?)", mark).fetchone() is None:
            self._execute(
                f"INSERT INTO stale_marks ({_CAUSED}, run, command) "
                f"VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (*mark, *(
                    (by, None) if isinstance(by, int) else (None, by))))

    def keep_marks(self, whose: Whose, version: int) -> None:
        self._execute(
            f"INSERT INTO stale_marks ({_CAUSED}, run, command) "
            f"SELECT entity, relationship, version + 1, event, event_version, "
            f"episode, run, command FROM stale_marks "
            f"WHERE entity IS ? AND relationship IS ? AND version = ? "
            f"ORDER BY id", (*self._record_of(whose), version - 1))

    def is_marked(self, whose: Whose, version: int) -> bool:
        return bool(self._execute(
            f"SELECT {_IS_MARKED.format('?', '?', '?')}",
            (*self._record_of(whose), version)).fetchone()[0])

    def marks(self, whose: Whose) -> list[Source]:
        entity, relationship = self._record_of(whose)
        return [Source(*cause) for cause in self._execute(
            f"SELECT event, event_version, episode FROM stale_marks "
            f"WHERE entity IS :entity AND relationship IS :relationship "
            f"AND version = {_CURRENT.format(_kind(whose), ':record')} "
            f"ORDER BY id", {"entity": entity, "relationship": relationship,
                             "record": entity or relationship})]

    def marked(self) -> list[Whose]:
        last: dict[Whose, Place] = {}
        for kind, other, whose in (
                ("entity", "relationship", "record, NULL"),
                ("relationship", "entity", "first, second")):
            # Each beside the last episode of each thing that it rests on.
            for *people, message, episode in self._execute(f"""
            WITH RECURSIVE {_line_of(kind, f'SELECT id AS record '
                                           f'FROM ({_MARKED[kind]})')},
            rests (record, event, episode) AS MATERIALIZED (
                SELECT DISTINCT record, event, episode
                FROM line LEFT JOIN sources ON {kind} = record
                    AND {other} IS NULL AND sources.version = line.version),
            told (event, last) AS MATERIALIZED (
                SELECT event, (SELECT episodes.id FROM {_OF_AN_EVENT}
                    WHERE event = each.event AND event_episodes.version = (
                        SELECT max(version) FROM event_versions
                        WHERE event_versions.event = each.event)
                    ORDER BY {_LAST_FIRST} LIMIT 1)
                FROM (SELECT DISTINCT event FROM rests
                    WHERE event IS NOT NULL) AS each)
            SELECT {whose}, ifnull(first_message, 0), ifnull(episodes.id, 0)
            FROM rests LEFT JOIN told ON told.event = rests.event
                LEFT JOIN episodes ON episodes.id = ifnull(rests.episode, last)
                {'CROSS JOIN relationships ON relationships.id = record'
                 if kind == 'relationship' else ''}
            ORDER BY {whose}"""):
                of, place = _whose(people), Place(message, episode)
                last[of] = max(last.get(of, place), place)
        # What is alike stays in the order it was found in.
        return sorted(last, key=last.get, reverse=True)

    def name_pair(self, episode: int, one: int, other: int) -> None:
        self._execute("INSERT INTO pairs_named (episode, first, second) "
                      "VALUES (?, ?, ?)", (episode, *sorted((one, other))))

    def pair_named(self, episodes: Collection[int]) -> Whose | None:
        return self._execute(
            f"SELECT first, second FROM pairs_named CROSS JOIN episodes "
            f"ON episodes.id = episode WHERE episode IN {_among(episodes)} "
            f"AND lasting ORDER BY pairs_named.id LIMIT 1").fetchone()

    def begin_to_wait(self, *, episodes: Collection[int] = (),
                      events: Collection[int] = ()) -> None:
        for kind, numbers in (("episode", episodes), ("event", events)):
            for number in numbers:
                self._execute(
                    f"INSERT INTO to_take_in ({kind}) VALUES (?) "
                    f"ON CONFLICT ({kind}) DO UPDATE SET run = NULL, "
                    f"tries = NULL, provider = NULL, model = NULL, late = 0",
                    (number,))

    def waiting(self) -> list[Waiting]:
        return [Waiting(Place(message, episode), event, None
                        if refusal[0] is None else Refusal(*refusal,
                                                           bool(late)))
                for message, episode, event, *refusal, late in self._execute(
                    f"""SELECT first_message, episodes.id, event, waits.run,
                tries, provider, model, late
            FROM (SELECT event, run, tries, provider, model, late,
                ifnull(episode, (
                    SELECT episodes.id FROM {_OF_AN_EVENT}
                    WHERE event_episodes.event = to_take_in.event
                        AND event_episodes.version = (
                            SELECT max(version) FROM event_versions
                            WHERE event = to_take_in.event)
                    ORDER BY {_LAST_FIRST} LIMIT 1)) AS stands
                FROM to_take_in) AS waits
                CROSS JOIN episodes ON episodes.id = stands
            ORDER BY {_IN_THE_LOG}""")]

    def wait_no_more(self, *, episodes: Collection[int] = (),
                     events: Collection[int] = ()) -> None:
        self._execute(f"DELETE FROM to_take_in "
                      f"WHERE {_one_of(episodes, events)}")

    def refuse_waiting(self, run: int, *, episodes: Collection[int] = (),
                       events: Collection[int] = (), late: bool = False
                       ) -> None:
        self._execute(
            f"UPDATE to_take_in SET run = runs.id, "
            f"tries = iif(late > :late, 0, ifnull(tries, 0)) + 1, "
            f"provider = runs.provider, model = runs.model, late = :late "
            f"FROM runs "
            f"WHERE runs.id = :run AND ({_one_of(episodes, events)})",
            {"run": run, "late": late})

    def refuse_profile(self, run: int, whose: Whose,
                       late: bool = False) -> None:
        self._execute(
            "INSERT INTO refused_profiles (entity, other, run, tries, "
            "provider, model, late) SELECT ?, ?, id, 1, provider, model, ? "
            "FROM runs WHERE id = ? "
            "ON CONFLICT (entity, ifnull(other, 0)) DO UPDATE SET "
            "tries = iif(run = excluded.run, tries, "
            "iif(late > excluded.late, 0, tries) + 1), "
            "late = excluded.late OR late AND run = excluded.run, "
            "run = excluded.run, provider = excluded.provider, "
            "model = excluded.model", (*_people(whose), late, run))

    def refused_profiles(self) -> dict[Whose, Refusal]:
        return {_whose((entity, other)): Refusal(*refusal, bool(late))
                for entity, other, *refusal, late in self._execute(
                    f"SELECT entity, other, run, tries, provider, model, late "
                    f"FROM refused_profiles ORDER BY {_PEOPLE_FIRST}")}

    def answer_profile(self, whose: Whose) -> None:
        self._execute("DELETE FROM refused_profiles WHERE entity = ? "
                      "AND ifnull(other, 0) = ifnull(?, 0)", _people(whose))

    def add_run(self, run: NewRun) -> int:
        return self._execute(
            "INSERT INTO runs (task, state, requested_by, requested_at, "
            "requested_offset, through, after, started_at, started_offset, "
            "provider, model, function, at_message, at_part, at_call, "
            "at_entity, at_other, count, counted_by, day_start_hour, "
            "day_start_set_by) "
            "VALUES (?, 'working', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, "
            "?, ?, ?, ?, ?) RETURNING id",
            (run.task, run.requested_by, *_columns(run.requested),
             run.through, run.after, *_columns(run.started), run.provider,
             run.model, *_at(run.at), run.count, run.release,
             run.day_start.hour, run.day_start.set_by)).fetchall()[0][0]

    def run_is_working(self) -> bool:
        return bool(self._execute("SELECT count(*) FROM runs WHERE state = "
                                  "'working'").fetchone()[0])

    def last_run(self) -> Run | None:
        return self._run("id = (SELECT max(id) FROM runs)")

    def run(self, task: str) -> Run | None:
        return self._run("task = ?", task)

    def run_before(self, run: int) -> Run | None:
        return self._run("id = (SELECT max(id) FROM runs WHERE id < ?)", run)

    def consolidated(self) -> int | None:
        return self._execute("SELECT max(through) FROM runs WHERE state = "
                             "'completed'").fetchone()[0]

    def choose(self, run: int, provider: str, model: str | None) -> None:
        self._execute("DELETE FROM functions_answered WHERE run IN (SELECT id "
                      "FROM runs WHERE id = ? AND (provider, model) IS NOT "
                      "(?, ?))", (run, provider, model))
        self._execute("UPDATE runs SET provider = ?, model = ? WHERE id = ?",
                      (provider, model, run))

    def begin_step(self, run: int, at: At | None, count: int, release: str,
                   total: int) -> None:
        self._execute(
            "UPDATE runs SET function = ?, at_message = ?, at_part = ?, "
            "at_call = ?, at_entity = ?, at_other = ?, count = ?, "
            "counted_by = ?, total = ? WHERE id = ?",
            (*_at(at), count, release, total, run))

    def clear_count(self, run: int, release: str) -> None:
        self._execute("UPDATE runs SET count = 0, counted_by = ? "
                      "WHERE id = ?", (release, run))

    def tell_answer(self, run: int, function: str, model: str | None,
                    usage: Usage | None) -> None:
        self._execute("INSERT OR IGNORE INTO functions_answered "
                      "(run, function) VALUES (?, ?)", (run, function))
        self._execute(
            "UPDATE runs SET unanswered = 0, not_valid = 0, "
            "last_model = coalesce(?, last_model), "
            "usage = coalesce(?, usage) WHERE id = ?",
            (model, None if usage is None else _json({
                **asdict(usage), "resets_at": usage.resets_at.isoformat()}),
             run))

    def tell_unanswered(self, run: int, not_valid: bool) -> int:
        return self._execute(
            "UPDATE runs SET unanswered = unanswered + 1, "
            "not_valid = not_valid + ? WHERE id = ? RETURNING unanswered",
            (not_valid, run)).fetchall()[0][0]

    def tell_waited(self, run: int) -> None:
        self._execute("UPDATE runs SET waited = 1 WHERE id = ?", (run,))

    def leave_aside(self, run: int) -> None:
        self._execute("UPDATE runs SET leaves_aside = 1, unanswered = 0, "
                      "not_valid = 0 WHERE id = ?", (run,))

    def add_step(self, run: int, step: NewStep) -> int:
        self._execute("UPDATE runs SET count = 0 WHERE id = ?", (run,))
        return self._execute(
            "INSERT INTO steps (run, function, first_message, last_message, "
            "part, cut_by, answer, call, entity, other) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) RETURNING id",
            (run, step.function, step.first, step.last, step.part,
             step.cut_by, _json(step.answer), step.call, *_people(step.whose))
            ).fetchall()[0][0]

    def covered(self, run: int, function: str) -> list[Covered]:
        return [Covered(*held, read != "null", bool(late), number)
                for *held, read, late, number in self._execute(
                    "SELECT run, first_message, last_message, part, cut_by, "
                    "substr(answer, 1, 4), (SELECT late FROM set_aside "
                    "WHERE message = first_message AND part IS steps.part), "
                    "id "
                    f"FROM steps WHERE {_ITS_RUNS} "
                    f"AND function = :function ORDER BY id",
                    {"run": run, "function": function})]

    def stored(self, run: int, function: str) -> list[Stored]:
        return [_stored(row) for row in self._execute(
            f"SELECT {_STEP} FROM steps WHERE {_ITS_RUNS} "
            f"AND function = :function ORDER BY id",
            {"run": run, "function": function})]

    def put_aside(self, run: int, aside: Aside) -> None:
        self.take_back(aside.message, aside.part)
        self._execute(
            "INSERT INTO set_aside (message, part, cut_by, run, tries, "
            "provider, model, late, not_taken) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (aside.message, aside.part, aside.cut_by, run, aside.tries,
             aside.provider, aside.model, aside.late, aside.not_taken))

    def refused(self, run: int) -> int:
        return self._execute(
            "SELECT count(DISTINCT message) FROM set_aside "
            "WHERE run = ? AND tries > 0", (run,)).fetchone()[0]

    def tried_again(self, aside: Aside) -> None:
        self._execute(
            "UPDATE set_aside SET tries = ?, provider = ?, model = ?, "
            "late = ?, not_taken = ? WHERE message = ? AND part IS ?",
            (aside.tries, aside.provider, aside.model, aside.late,
             aside.not_taken, aside.message, aside.part))

    def take_back(self, message: int, part: int | None) -> None:
        self._execute("DELETE FROM set_aside WHERE message = ? AND part IS ?",
                      (message, part))

    def aside_of(self, message: int) -> list[Aside]:
        return self._aside("message = ?", message)

    def left_aside(self) -> list[Aside]:
        # The last completed run took in all up to there, whichever run set it
        # aside, but for what stands before the after of the first.
        return self._aside(
            """run <= (SELECT max(id) FROM runs WHERE state = 'completed')
                AND message > (SELECT ifnull(after, 0) FROM runs
                    WHERE state = 'completed' ORDER BY id LIMIT 1)""")

    def end_run(self, run: int, ended: datetime, failure: RunFailure | None,
                count: int, not_there: int = 0) -> None:
        until = (None, None) if failure is None or failure.until is None \
            else _columns(failure.until)
        if failure is None:
            # It is at no step any more.
            self._execute("UPDATE runs SET function = NULL, at_message = "
                          "NULL, at_part = NULL, at_call = NULL, at_entity = "
                          "NULL, at_other = NULL WHERE id = ?", (run,))
        self._execute(
            f"UPDATE runs SET state = ?, ended_at = ?, ended_offset = ?, "
            f"failure = ?, failure_message = ?, failure_until = ?, "
            f"failure_until_offset = ?, count = ?, "
            f"left_stale = ? + (SELECT count(*) FROM ("
            f"{' UNION ALL '.join(_MARKED.values())})) WHERE id = ?",
            ("failed" if failure else "completed", *_columns(ended),
             failure and failure.kind, failure and failure.message, *until,
             count, not_there, run))

    def day_start(self) -> DayStart | None:
        row = self._execute("SELECT hour, set_by FROM day_start").fetchone()
        return None if row is None else DayStart(*row)

    def keep_day_start(self, start: DayStart) -> None:
        self._execute("INSERT INTO day_start (one, hour, set_by) "
                      "VALUES (1, ?, ?)", (start.hour, start.set_by))

    def add_episode(self, episode: NewEpisode, day: date,
                    told: tuple[date, date] | None) -> int:
        number = self.newest_episode() + 1
        for message in episode.messages:
            self._execute("INSERT INTO episode_messages (episode, message) "
                          "VALUES (?, ?)", (number, message))
        message = min(episode.messages, default=None)
        for entity, subject in episode.entities.items():
            self._execute("INSERT INTO episode_entities (episode, entity, "
                          "subject, message) VALUES (?, ?, ?, ?)",
                          (number, entity, subject, message))
        for place, (name, subject) in enumerate(episode.mentions.items(), 1):
            self._execute("INSERT INTO episode_mentions (episode, place, "
                          "name, alike, subject, what, message) "
                          "VALUES (?, ?, ?, ?, ?, ?, ?)",
                          (number, place, name, alike(name), subject,
                           episode.things.get(name), message))
        first, last = told or (None, None)
        self._execute(
            "INSERT INTO episodes (id, run, first_message, day, kind, "
            "lasting, said_by, text, told_from, told_to, told_first_day, "
            "told_last_day) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (number, episode.run, message, _day(day), episode.kind,
             episode.lasting, episode.said_by, episode.text,
             episode.told_from, episode.told_to, _day(first), _day(last)))
        return number

    def newest_episode(self) -> int:
        return self._execute(
            "SELECT coalesce(max(id), 0) FROM episodes").fetchone()[0]

    def episode(self, number: int) -> Episode | None:
        row = self._execute(
            "SELECT run, kind, lasting, said_by, episodes.text, told_from, "
            f"told_to, time, utc_offset, day, {_HELD_BY} FROM episodes "
            "JOIN messages ON messages.id = first_message "
            "WHERE episodes.id = ?", (number,)).fetchone()
        if row is None:
            return None
        run, kind, lasting, said_by, text, told_from, told_to, *when = row
        time, offset, day, event = when
        entities = self._execute(
            "SELECT entity, subject, name FROM episode_entities "
            "JOIN entity_profiles ON entity_profiles.id = entity "
            "WHERE episode = ? ORDER BY entity", (number,)).fetchall()
        mentions = self._execute(
            f"SELECT name, subject, what, ({_said_to_be('named.alike')}) "
            f"FROM episode_mentions AS named "
            f"WHERE episode = ? ORDER BY place", (number,)).fetchall()
        return Episode(
            run, kind, bool(lasting), said_by, text, told_from, told_to,
            tuple(message for message, in self._execute(
                "SELECT message FROM episode_messages WHERE episode = ? "
                "ORDER BY message", (number,))),
            {entity: bool(subject) for entity, subject, _ in entities},
            {name: bool(subject) for name, subject, _, _ in mentions},
            number, _time(time, offset), date.fromisoformat(day),
            {entity: name for entity, _, name in entities}, event,
            _said((name, now) for name, _, _, now in mentions),
            things=_said((name, own) for name, _, own, _ in mentions))

    def episodes(self, *, newest: int, most: int, after: int | None = None,
                 about: Sequence[Collection[int]] = (),
                 first: date | None = None, last: date | None = None,
                 kind: str | None = None, lasting: bool | None = None,
                 joined: bool = False) -> list[Episode]:
        return self._episodes(
            f"""SELECT id FROM episodes
            WHERE {_FROM_HERE}
                AND (:kind IS NULL OR kind = :kind)
                AND (:lasting IS NULL OR lasting = :lasting)
                AND (:joined OR {_LOOSE})
                AND {_BY_ITS_DAYS}{_each_of(about, _NAMED)}
            ORDER BY {_LAST_FIRST} LIMIT :most""",
            newest=newest, after=after, kind=kind, lasting=lasting,
            joined=joined, first=_day(first), last=_day(last), most=most)

    def episodes_before(self, message: int, *, most: int,
                        without: Collection[int] = ()) -> list[Episode]:
        return self._episodes(
            f"SELECT id FROM episodes WHERE first_message <= :message "
            f"AND id NOT IN {_among(without)} "
            f"ORDER BY {_LAST_FIRST} LIMIT :most", message=message, most=most)

    def episodes_at(self, message: int) -> list[Episode]:
        return self._episodes("SELECT id FROM episodes "
                              "WHERE first_message = :message ORDER BY id",
                              message=message)

    def search_episodes(self, words: Sequence[str], *, newest: int,
                        skip: int, most: int, first: date | None = None,
                        last: date | None = None) -> list[Episode]:
        return [self.episode(number) for number in self._found(
            "episodes", words, newest, skip, most,
            f"{_LOOSE} AND {_BY_ITS_DAYS}", first=_day(first),
            last=_day(last))]

    def mentioned(self, before: int) -> list[Mentioned]:
        # From each name to the next, and of each to the last that has it, so
        # that no mention is looked at beside. The two are asked of one index,
        # since where the last of a name stands the next one begins, and what
        # is read of the file for the one is there for the other.
        said = _said_to_be("names.alike", within="said.message < :before")
        return [Mentioned(name, Place(message, episode), text, what)
                for name, message, episode, text, what in self._execute(
                    f"""WITH RECURSIVE names (alike) AS (
                SELECT min(alike) FROM episode_mentions
                    INDEXED BY episode_mentions_in_the_log
                UNION ALL
                SELECT (SELECT min(alike) FROM episode_mentions
                    INDEXED BY episode_mentions_in_the_log
                    WHERE alike > names.alike)
                FROM names WHERE alike IS NOT NULL)
            SELECT name, message, episode, text, ({said})
            FROM names CROSS JOIN episode_mentions AS latest
                    ON (latest.episode, latest.place) = (
                        SELECT episode, place FROM episode_mentions AS every
                            INDEXED BY episode_mentions_in_the_log
                        WHERE every.alike = names.alike
                            AND every.message < :before
                            AND NOT EXISTS (SELECT 1
                                FROM refused_episodes AS refused
                                WHERE refused.episode = every.episode
                                    AND refused.not_taken)
                        ORDER BY every.message DESC, every.episode DESC
                        LIMIT 1)
                CROSS JOIN episodes ON episodes.id = latest.episode""",
                    {"before": before})]

    def said_to_be(self, name: str, through: int) -> SaidToBe | None:
        row = self._execute(
            _said_to_be(":name", "what, message, episode",
                        "message <= :through"),
            {"name": alike(name), "through": through}).fetchone()
        return None if row is None else SaidToBe(row[0], Place(*row[1:]))

    def newest_event(self) -> int:
        return self._execute("SELECT coalesce(max(event), 0) "
                             "FROM event_versions").fetchone()[0]

    def add_event(self, number: int, version: int, event: NewEvent,
                  making: Making) -> None:
        for episode in event.episodes:
            self._execute("INSERT INTO event_episodes (event, version, "
                          "episode) VALUES (?, ?, ?)",
                          (number, version, episode))
        first, last = event.told_days or (None, None)
        self._execute(
            "INSERT INTO event_versions (event, version, made_at, "
            "made_offset, made_by, made_from, text, told_from, told_to, "
            "told_first_day, told_last_day) VALUES (?, ?, ?, ?, ?, ?, ?, ?, "
            "?, ?, ?)",
            (number, version, *_columns(making.time), making.by,
             making.source, event.text, event.told_from, event.told_to,
             _day(first), _day(last)))

    def event(self, number: int, version: int | None = None) -> Event | None:
        row = self._execute(
            "SELECT version, text, told_from, told_to, told_first_day, "
            "told_last_day FROM event_versions WHERE event = :event AND "
            "version = coalesce(:version, (SELECT max(version) FROM "
            "event_versions WHERE event = :event))",
            {"event": number, "version": version}).fetchone()
        if row is None:
            return None
        version, text, told_from, told_to, *told = row
        this = number, version
        episodes = self._execute(
            f"SELECT episodes.id, lasting, day, kind FROM {_OF_AN_EVENT} "
            f"WHERE {_OF_THIS_VERSION} ORDER BY {_IN_THE_LOG}",
            this).fetchall()
        people = self._execute(
            f"SELECT entity, name FROM {_OF_AN_EVENT} "
            f"JOIN episode_entities AS named ON named.episode = episodes.id "
            f"JOIN entity_profiles ON entity_profiles.id = entity "
            f"WHERE {_OF_THIS_VERSION} ORDER BY {_IN_THE_LOG}, entity",
            this).fetchall()
        # By those that last alone. An episode's number says when the memory
        # was told it, and the log when it was said, which for one that was
        # read late is another.
        about = tuple(entity for entity, in self._execute(
            """SELECT entity FROM episode_entities
            WHERE subject AND episode = (
                SELECT episode FROM event_episodes AS held
                    JOIN episodes ON episodes.id = episode
                    JOIN episode_entities AS named USING (episode)
                WHERE event = ? AND version = ? AND lasting AND subject
                ORDER BY EXISTS (SELECT 1 FROM event_episodes AS made
                    WHERE (made.event, made.version, made.episode)
                        = (held.event, 1, held.episode)) DESC, episode
                LIMIT 1)
            ORDER BY entity""", this))
        mentions = tuple(in_turn(name for name, in self._execute(
            f"SELECT name FROM {_OF_AN_EVENT} "
            f"JOIN episode_mentions AS named "
            f"ON named.episode = episodes.id "
            f"WHERE {_OF_THIS_VERSION} ORDER BY {_IN_THE_LOG}, place",
            this)))
        return Event(
            text, told_from, told_to,
            tuple(map(date.fromisoformat, told)) if told[0] else None,
            tuple(episode for episode, *_ in episodes), number, version,
            any(lasting for _, lasting, _, _ in episodes),
            tuple(map(date.fromisoformat, _last_had(
                (day, day) for _, _, day, _ in episodes))),
            _last_had(people),
            mentions, _said(self._execute(
                f"SELECT value ->> 0, "
                f"({_said_to_be('value ->> 1')}) FROM json_each(?)",
                (_json([(name, alike(name)) for name in mentions]),))),
            about,
            any(lasting and kind == "asked"
                for _, lasting, _, kind in episodes),
            any(kind == "happened" for *_, kind in episodes))

    def search_events(self, words: Sequence[str], *, newest: int, skip: int,
                      most: int, first: date | None = None,
                      last: date | None = None) -> list[Event]:
        bounds = {"newest": newest, "places": _places(skip, most),
                  "first": _day(first), "last": _day(last)}
        by_its_text = self._ranked(
            "events", words, lambda index: _ranking(
                index, "events", _BY_ITS_OWN_DAYS), **bounds)
        # An event is ranked by the best of its episodes, and is there once.
        by_an_episode = self._ranked("episodes", words, lambda index: f"""
            WITH found AS MATERIALIZED (
                SELECT {_HELD_BY} AS event, bm25({index}) AS score
                FROM {index} JOIN episodes ON episodes.id = {index}.rowid
                WHERE {index} MATCH :words AND NOT {_LOOSE})
            SELECT events.id FROM (
                SELECT event, min(score) AS best FROM found GROUP BY event)
                CROSS JOIN events ON events.id = event
            WHERE events.id <= :newest AND {_BY_ITS_OWN_DAYS}
            ORDER BY best, events.id DESC LIMIT :places""", **bounds)
        return [self.event(number) for number in search.merged(
            *by_its_text, *by_an_episode)[skip:skip + most]]

    def what_happened(self, *, newest: int, most: int,
                      after: int | None = None,
                      about: Sequence[Collection[int]] = (),
                      first: date | None = None, last: date | None = None
                      ) -> list[Event | Episode]:
        return self._last_in_the_log(
            f"{_BY_ITS_DAYS}{_each_of(about, _NAMED)}",
            f"{_BY_ITS_OWN_DAYS}{_each_of(about, _NAMED_IN_IT)}", most,
            _FROM_HERE, newest=newest, after=after, first=_day(first),
            last=_day(last))

    def leave_pending(self, episode: int) -> None:
        self._execute("INSERT INTO pending_requests (episode, waits) "
                      "VALUES (?, 1) ON CONFLICT (episode) DO NOTHING",
                      (episode,))

    def requests(self, *, newest: int, most: int, after: int | None = None
                 ) -> list[Episode]:
        # Those of one event are one request, and each loose one is by itself.
        return self._episodes(
            f"""SELECT id FROM (
                SELECT episodes.id, first_message, row_number() OVER (
                    PARTITION BY ifnull({_HELD_BY}, -episodes.id)
                    ORDER BY {_LAST_FIRST}) AS place
                FROM pending_requests JOIN episodes
                    ON episodes.id = pending_requests.episode
                WHERE waits) AS episodes
            WHERE place = 1 AND {_FROM_HERE}
            ORDER BY {_LAST_FIRST} LIMIT :most""",
            newest=newest, after=after, most=most)

    def settle(self, episode: int, version: int | None) -> int | None:
        if self._execute("SELECT 1 FROM pending_requests WHERE episode = ?",
                         (episode,)).fetchone() is None:
            return None
        return len(self._execute(
            f"""UPDATE pending_requests SET waits = 0, closed_by = :version
            WHERE waits AND episode IN (
                SELECT :episode UNION
                SELECT event_episodes.episode FROM events
                    JOIN event_episodes ON {_OF_ITS_OWN}
                WHERE events.id = (
                    SELECT event FROM joined WHERE episode = :episode))
            RETURNING episode""",
            {"episode": episode, "version": version}).fetchall())

    def episodes_of_run(self, run: int, *, most: int,
                        after: Place | None = None) -> list[Episode]:
        message, episode = after or (None, None)
        return self._episodes(
            f"SELECT id FROM episodes WHERE {_ITS_RUNS} AND (:message IS "
            f"NULL OR ({_IN_THE_LOG}) > (:message, :episode)) "
            f"ORDER BY {_IN_THE_LOG} LIMIT :most", run=run, message=message,
            episode=episode, most=most)

    def unfinished_episodes(self) -> list[int]:
        return [number for number, in self._execute(
            f"SELECT id FROM episodes WHERE run > (SELECT coalesce(max(id), "
            f"0) FROM runs WHERE state = 'completed') AND {_LOOSE}")]

    def refuse_episodes(self, run: int, batch: int, episodes: Collection[int],
                        not_taken: bool, looked_through: bool = False) -> None:
        for episode in episodes:
            self._refuse("refused_episodes", run, {"episode": episode},
                         batch=batch, not_taken=not_taken,
                         looked_through=looked_through)

    def refused_episodes(self) -> list[RefusedEpisode]:
        return [RefusedEpisode(Place(message, episode), batch,
                               bool(not_taken), bool(looked_through),
                               bool(held), Refusal(*refusal))
                for message, episode, batch, not_taken, looked_through, held,
                *refusal in self._execute(
                    f"SELECT first_message, episode, batch, not_taken, "
                    f"looked_through, NOT {_LOOSE}, refused.run, tries, "
                    f"provider, model "
                    f"FROM refused_episodes AS refused CROSS JOIN episodes "
                    f"ON episodes.id = episode ORDER BY {_IN_THE_LOG}")]

    def decided_about(self, episodes: Collection[int]) -> None:
        self._execute(f"DELETE FROM refused_episodes "
                      f"WHERE episode IN {_among(episodes)}")

    def refuse_join(self, run: int, step: int, number: int) -> None:
        self._refuse("refused_joins", run, {"step": step, "number": number})

    def refused_joins(self) -> list[RefusedJoin]:
        return [RefusedJoin(_stored(row), number,
                            Refusal(run, tries, provider, model))
                for number, run, tries, provider, model, *row
                in self._execute(
                    f"SELECT refused.number, refused.run, tries, provider, "
                    f"model, {_STEP} FROM refused_joins AS refused "
                    f"CROSS JOIN steps ON steps.id = step "
                    f"ORDER BY step, number")]

    def answer_join(self, step: int, number: int) -> None:
        self._execute("DELETE FROM refused_joins WHERE step = ? AND number = "
                      "?", (step, number))

    def leave_out(self, run: int, episodes: Collection[int],
                  events: Collection[int]) -> None:
        self._execute(
            f"INSERT OR REPLACE INTO episodes_left_out (episode, provider, "
            f"model) SELECT episodes.id, provider, model FROM runs CROSS JOIN "
            f"episodes WHERE runs.id = ? AND episodes.id IN "
            f"{_among(episodes)}", (run,))
        self._execute(
            f"INSERT OR REPLACE INTO events_left_out (event, version, "
            f"provider, model) SELECT events.id, version, provider, model "
            f"FROM runs CROSS JOIN events WHERE runs.id = ? AND events.id IN "
            f"{_among(events)}", (run,))

    def left_out(self, provider: str, model: str | None) -> BesideNone:
        return BesideNone(*(frozenset(number for number, in self._execute(
            f"SELECT {numbers} WHERE (provider, model) IS (?, ?)",
            (provider, model))) for numbers in (
                "episode FROM episodes_left_out",
                "event FROM events_left_out AS refused CROSS JOIN events "
                "ON events.id = event AND events.version = refused.version")))

    def episodes_of_days(self, days: Collection[date],
                         before: Place) -> list[Episode]:
        return self._episodes(
            f"SELECT id FROM episodes WHERE day IN (SELECT value FROM "
            f"json_each(:days)) AND ({_IN_THE_LOG}) < (:message, :episode) "
            f"ORDER BY {_IN_THE_LOG}", days=_json([*map(_day, days)]),
            message=before.message, episode=before.episode)

    def events_by_words(self, words: Sequence[str], *, most: int,
                        without: Collection[int] = ()) -> list[Event]:
        return [self.event(number) for number in self._found(
            "events", words, sys.maxsize, 0, most,
            f"id NOT IN {_among(without)}")]

    def episodes_by_words(self, words: Sequence[str], *, most: int,
                          to_come: Mapping[int, Place],
                          without: Collection[int] = ()) -> list[Episode]:
        return [self.episode(number) for number in self._found(
            "episodes", words, sys.maxsize, 0, most,
            f"{_LOOSE} AND {_none_of(without, to_come)}")]

    def by_name(self, people: Collection[int], names: Collection[str], *,
                most: int, to_come: Mapping[int, Place],
                without_events: Collection[int] = (),
                without_episodes: Collection[int] = ()
                ) -> list[Event | Episode]:
        named = f"""SELECT episode FROM episode_entities
                    WHERE entity IN {_among(people)}
                UNION SELECT episode FROM episode_mentions
                    WHERE alike IN (SELECT value FROM json_each(:names))"""
        return self._last_in_the_log(
            f"episodes.id IN ({named}) "
            f"AND {_none_of(without_episodes, to_come)}",
            f"events.id IN (SELECT {_HELD_BY} FROM episodes "
            f"WHERE id IN ({named})) "
            f"AND events.id NOT IN {_among(without_events)}", most,
            names=_json([*map(alike, names)]))

    def _last_in_the_log(self, of_episodes: str, of_events: str, most: int,
                         at: str = "TRUE", **values: Any
                         ) -> list[Event | Episode]:
        """The loose episodes and the current events of which these are true,
        the last in the order of the log first, where an event stands at its
        last episode. at is true of the episode at which one of either
        stands."""
        return [self.episode(episode) if event is None else self.event(event)
                for event, episode, _ in self._execute(f"""
            SELECT NULL AS event, episodes.id AS episode,
                first_message AS message
            FROM episodes WHERE {at} AND {_LOOSE} AND {of_episodes}
            UNION ALL
            SELECT event, episodes.id, first_message FROM (
                SELECT events.id AS event, (
                    SELECT episodes.id FROM {_OF_AN_EVENT}
                    WHERE {_OF_ITS_OWN} ORDER BY {_LAST_FIRST} LIMIT 1
                    ) AS latest
                FROM events WHERE {of_events})
                JOIN episodes ON episodes.id = latest WHERE {at}
            ORDER BY message DESC, episode DESC LIMIT :most""",
                    {"most": most, **values}).fetchall()]

    def _found(self, table: str, words: Sequence[str], newest: int,
               skip: int, most: int, within: str, **bounds: str | None
               ) -> list[int]:
        """The numbers of the records of a table that a search finds, by
        both of its indexes, of those that are within the bounds. What stands
        after the last place asked for in an index stands after it in the
        ranking of the two."""
        return search.merged(*self._ranked(
            table, words, lambda index: _ranking(index, table, within),
            newest=newest, places=_places(skip, most),
            **bounds))[skip:skip + most]

    def _ranked(self, table: str, words: Sequence[str],
                ranking: Callable[[str], str], **values: Any
                ) -> list[list[int]]:
        """For each of the two indexes of a table, the numbers that it finds
        for the words, the best first, by the statement that ranking has for
        it."""
        return [[number for number, in self._execute(
            ranking(index), {"words": expression, **values})]
            if expression else []
            for index, expression in zip(
                (f"{table}_text", f"{table}_characters"),
                search.expressions(words), strict=True)]

    def _pair(self, where: str, version: int | None, *values: int
              ) -> Pair | None:
        row = self._execute(
            f"SELECT {_PAIR} FROM relationships "
            f"JOIN relationship_profile_versions "
            f"ON relationship = relationships.id WHERE {where} "
            f"AND version = coalesce(?, "
            f"{_CURRENT.format('relationship', 'relationships.id')})",
            (*values, version)).fetchone()
        return None if row is None else _pair(row)

    def _record_of(self, whose: Whose) -> tuple[int | None, int | None]:
        """The entity and the relationship of a profile, as two columns name
        it, one of which it has."""
        if len(whose) == 1:
            return whose[0], None
        [[relationship]] = self._execute(
            "SELECT id FROM relationships WHERE (first, second) = (?, ?)",
            whose).fetchall()
        return None, relationship

    def _refuse(self, table: str, run: int, key: Mapping[str, int],
                **more: int) -> None:
        """Write that what has this key in a table was refused by what a run
        calls now, once more where it was before, with what more there is to
        say of it."""
        held = {**key, **more}
        changed = ", ".join(f"{each} = excluded.{each}" for each in (
            *more, "run", "provider", "model"))
        self._execute(
            f"INSERT INTO {table} ({', '.join(held)}, run, tries, provider, "
            f"model) SELECT {', '.join('?' * len(held))}, id, 1, provider, "
            f"model FROM runs WHERE id = ? "
            f"ON CONFLICT ({', '.join(key)}) "
            f"DO UPDATE SET tries = tries + 1, {changed}",
            (*held.values(), run))

    def _aside(self, where: str, *values: int) -> list[Aside]:
        return [Aside(*row, bool(late), bool(not_taken), tried)
                for *row, late, not_taken, tried in self._execute(
                    f"{_ASIDE} WHERE {where} ORDER BY message, part", values)]

    def _moments(self, statement: str, *values: int) -> list[Moment]:
        return [Moment(what, note, _time(time, offset), last, number, version,
                       tuple(episode for episode, in self._execute(
                           f"SELECT episodes.id FROM moment_episodes "
                           f"JOIN episodes ON episodes.id = episode "
                           f"WHERE moment = ? AND version = ? "
                           f"ORDER BY {_IN_THE_LOG}", (number, version))))
                for what, note, time, offset, last, number, version
                in self._execute(statement, values).fetchall()]

    def _episodes(self, statement: str, **values: Any) -> list[Episode]:
        """The episodes whose numbers a statement gives."""
        return [self.episode(number) for number, in
                self._execute(statement, values).fetchall()]

    def _run(self, where: str, *values: str | int) -> Run | None:
        row = self._execute(f"{_RUN} WHERE {where}", values).fetchone()
        return None if row is None else _run(row)

    def _message(self, where: str, value: str | int) -> Message | None:
        row = self._execute(f"SELECT {_COLUMNS} FROM messages WHERE {where}",
                            (value,)).fetchone()
        return None if row is None else _read(row)


def _read(row: tuple) -> Message:
    """A message from its row."""
    number, key, time, offset, sender, name, text, attachments = row
    return Message(key, _time(time, offset), sender, name, text, tuple(
        Attachment(**each) for each in json.loads(attachments)), number)


def _run(row: Sequence[Any]) -> Run:
    """A run from its row, by the columns of _RUN."""
    held = dict(zip(_OF_A_RUN, row, strict=True))

    def time(name: str) -> datetime | None:
        at, offset = held[f"{name}_at"], held[f"{name}_offset"]
        return None if at is None else _time(at, offset)

    usage = held["usage"] and json.loads(held["usage"])
    return Run(
        task=held["task"], requested_by=held["requested_by"],
        requested=time("requested"), through=held["through"],
        after=held["after"], started=time("started"),
        provider=held["provider"], model=held["model"],
        at=None if held["function"] is None else At(
            held["function"], held["at_message"], held["at_part"],
            held["at_call"], _whose((held["at_entity"], held["at_other"]))),
        count=held["count"], release=held["counted_by"],
        day_start=DayStart(held["day_start_hour"], held["day_start_set_by"]),
        number=held["id"], state=held["state"],
        begins_after=held["begins_after"], done=held["done"],
        total=held["total"], answered=frozenset(json.loads(held["answered"])),
        unanswered=held["unanswered"], not_valid=held["not_valid"],
        leaves_aside=bool(held["leaves_aside"]), waited=bool(held["waited"]),
        last_model=held["last_model"], usage=usage and Usage(**{
            **usage, "resets_at": datetime.fromisoformat(
                usage["resets_at"])}),
        ended=time("ended"), failure=None if held["failure"] is None else
        RunFailure(held["failure"], held["failure_message"], time("until")),
        left_stale=held["left_stale"])


def _stored(row: Sequence[Any]) -> Stored:
    run, *held, answer, call, entity, other, number = row
    return Stored(run, NewStep(*held, json.loads(answer), call,
                               _whose((entity, other))), number)


def _at(at: At | None) -> tuple[str | int | None, ...]:
    """Where a run is as six columns hold it."""
    return (None,) * 6 if at is None else \
        (at.function, at.message, at.part, at.call, *_people(at.whose))


def _people(whose: Whose) -> tuple[int | None, int | None]:
    """Whose a profile is as two columns hold it, either of which may be
    empty."""
    one, other, *_ = (*whose, None, None)
    return one, other


def _whose(people: Sequence[int | None]) -> Whose:
    """Whose a profile is, by those two columns."""
    return tuple(each for each in people if each is not None)


def _kind(whose: Whose) -> str:
    """What the tables call the record that this is the profile of."""
    return "entity" if len(whose) == 1 else "relationship"


def _entity(row: Sequence[Any]) -> Entity:
    """An entity from its row, by the columns of _ENTITY."""
    number, role, version, name, others, *rest = row
    return Entity(number, role, version, Profile(
        name, tuple(json.loads(others)), *rest))


def _pair(row: Sequence[Any]) -> Pair:
    """A relationship from its row, by the columns of _PAIR."""
    number, first, second, version, *held = row
    return Pair(number, first, second, version, RelationshipProfile(*held))


def _ranking(index: str, table: str, within: str) -> str:
    """The records of a table, or of a view, that one of its indexes finds
    within the bounds, the best first and the newest first among equals."""
    return f"""SELECT {table}.id FROM {index}
            JOIN {table} ON {table}.id = {index}.rowid
            WHERE {index} MATCH :words AND {table}.id <= :newest AND {within}
            ORDER BY bm25({index}), {table}.id DESC LIMIT :places"""


def _places(skip: int, most: int) -> int:
    """How many places of a ranking are asked for, to pass over these."""
    return min(skip + most, sys.maxsize)


def _among(numbers: Collection[int]) -> str:
    """Numbers as a statement has them. They are written into it, since there
    may be more than it takes values."""
    return f"({', '.join(map(str, numbers))})"


def _one_of(episodes: Collection[int], events: Collection[int]) -> str:
    """That what waits is one of these episodes or of these events."""
    return f"episode IN {_among(episodes)} OR event IN {_among(events)}"


def _each_of(about: Sequence[Collection[int]], named: str) -> str:
    """That any one of each of these is named, by what named says of it."""
    return "".join(f" AND EXISTS ({named} AND entity IN {_among(each)})"
                   for each in about)


def _none_of(numbers: Collection[int], to_come: Mapping[int, Place]) -> str:
    """That an episode has none of these numbers, and is not to come, as the
    port has it."""
    return f"episodes.id NOT IN {_among(numbers)}" + "".join(
        f" AND NOT (run = {run} AND ({_IN_THE_LOG}) >= "
        f"({place.message}, {place.episode}))"
        for run, place in to_come.items())


def _last_had(pairs: Iterable[tuple[_Key, _Held]]) -> dict[_Key, _Held]:
    """What each key has last, in the order in which each was last there."""
    held: dict[_Key, _Held] = {}
    for key, value in pairs:
        held.pop(key, None)
        held[key] = value
    return held


def _said(held: Iterable[tuple[str, str | None]]) -> dict[str, str]:
    """What each of these is, but for those of which nothing says it."""
    return {name: what for name, what in held if what is not None}


def _columns(moment: datetime) -> tuple[str, int]:
    """A time as two columns hold it: in UTC, in the one form that sorts as
    text, and the minutes that its own clock is ahead of UTC."""
    return (moment.astimezone(timezone.utc).isoformat(
        timespec="milliseconds").replace("+00:00", "Z"),
            (moment.utcoffset() or timedelta()) // timedelta(minutes=1))


def _time(held: str, offset: int) -> datetime:
    """The time that two columns hold."""
    return datetime.fromisoformat(held).astimezone(
        timezone(timedelta(minutes=offset)))


def _json(held: Any) -> str:
    """What a column holds as JSON."""
    return json.dumps(held, ensure_ascii=False, separators=(",", ":"))


def _local(moment: datetime | None) -> str | None:
    """A local time in the form _LOCAL has, which sorts as text."""
    return None if moment is None else \
        moment.isoformat(timespec="milliseconds")


def _day(day: date | None) -> str | None:
    """A day as a column holds it."""
    return None if day is None else day.isoformat()


class _FormerNames:
    """The function former_names of the schema, over the names that a party's
    messages came under, in the order of the log: the party's other names, as
    a JSON list. Each is given as the bytes of its text, as by_character is
    given one."""

    def __init__(self) -> None:
        self._names: list[str] = []

    def step(self, name: bytes) -> None:
        self._names.append(name.decode())

    def finalize(self) -> str:
        return _json(in_turn(self._names)[:-1])


def _made(path: Path) -> None:
    """Make an empty file for its owner alone, when it is absent. SQLite
    gives the two files of its log the same permissions."""
    try:
        os.close(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
    except FileExistsError:
        pass
    except OSError as error:
        raise StorageUnavailable(
            NO_ACCESS, f"its file cannot be made ({error.strerror})"
        ) from error


def _configure(connection: driver.Connection) -> None:
    # A commit is on disk when it returns: appended to the log, and synced
    # with F_FULLFSYNC on a Mac, where a plain sync can leave it in the
    # drive's own cache.
    if connection.execute(
            "PRAGMA journal_mode = WAL").fetchall() != [("wal",)]:
        raise StorageUnavailable(
            NO_ACCESS, "its file cannot keep a write-ahead log")
    connection.execute("PRAGMA synchronous = FULL")
    connection.execute("PRAGMA fullfsync = ON")
    connection.execute("PRAGMA checkpoint_fullfsync = ON")
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA recursive_triggers = ON")
    # The schema's triggers call it, in the transaction of each row.
    connection.create_function(
        "by_character", 1, lambda text: characters.indexed(text.decode()),
        deterministic=True)
    # And the step to version 3 this one.
    connection.create_aggregate("former_names", 1, _FormerNames)
    # Nothing is sorted in a plain file on disk.
    connection.execute("PRAGMA temp_store = MEMORY")
