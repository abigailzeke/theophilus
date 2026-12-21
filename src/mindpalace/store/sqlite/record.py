"""The port's operations of the record, the first of its two groups, in
SQLite's SQL: messages and consolidations, attachments, the settings row,
entities and relationships, profiles and their history, episodes, events
and their changes, patterns, the rows of periods, search, summaries and a
session's context.

A message with no words has the empty text, which the messages table
refuses: it is kept as NO_WORDS, a text of white space alone, which no
message is otherwise given, and read back as the empty text.

A unit runs these through its own statements, _rows, _row, _inserted and
_changed, and guards each one: see SqliteUnit.

A write that names a row which does not exist is refused: a row it
changes by its id, with the rule of that row's kind, and a row it refers
to, with the rule that every reference names a row that exists. A foreign
key keeps that rule, and the operation keeps it itself, before it writes,
where the database would refuse the write first by another rule, or would
not refuse it at all."""

from ...errors import WriteRefusedError
from ...interface import Attachment, Message, Part
from ..port import (
    Entity,
    Episode,
    Event,
    History,
    Match,
    Naming,
    Owner,
    Pattern,
    Relationship,
    SettingsRow,
    StatementError,
    Summary,
)
from .schema import (
    SETTINGS_VALUES,
    a_limit,
    a_reference,
    an_id,
    an_optional_reference,
    instant_of,
    read_day,
    read_json,
    read_time,
    reason,
    stored_day,
    stored_ids,
    stored_json,
    stored_texts,
    stored_time,
)
from .search import match_expression, ranked_statement

# The stored text of a message with no words.
NO_WORDS = " "

_ATTACHMENT_COLUMNS = (
    "attachments.id, attachments.direction, attachments.turn, "
    "attachments.message, attachments.position, attachments.path, "
    "attachments.name, attachments.media_type, attachments.bytes, "
    "attachments.width, attachments.height, attachments.time")

_ATTACHMENT = f"SELECT {_ATTACHMENT_COLUMNS} FROM attachments"

# A message, with its attachments in their order as a JSON array of
# arrays, so that a page of messages is one statement.
_MESSAGE = (
    "SELECT id, conversation_id, session, time, sender, text, job, "
    f"(SELECT json_group_array(json_array({_ATTACHMENT_COLUMNS}) "
    "ORDER BY attachments.position) FROM attachments "
    "WHERE attachments.message = messages.id) FROM messages")

# The order in which attachments were written: a row's rowid is larger
# than that of every row there when it was written.
_WRITTEN = "attachments.rowid"

_ENTITY = ("SELECT id, name, name_key, aliases, index_line, profile, "
           "profile_time, profile_through, task, profile_task FROM entities")

_RELATIONSHIP = (
    "SELECT id, entity_a, entity_b, index_line, profile, profile_time, "
    "profile_through, task, profile_task FROM relationships")

# The fields of SettingsRow that name an entity.
_PARTIES = ("agent", "user")

# Each field of SettingsRow, by its column in the settings row.
_SETTINGS = {"agent": "agent_entity", "user": "user_entity",
             "day_start_hour": "day_start_hour"} | {
    name: name for name in SETTINGS_VALUES}

_LATEST = f"""{_MESSAGE}
    WHERE (NOT :older OR (instant, id) < (
               SELECT instant, id FROM messages WHERE id = :before))
      AND (:except IS NULL OR session <> :except)
    ORDER BY instant DESC, id DESC LIMIT :limit"""

# An episode, with the ids of the entities it concerns as a JSON array.
_EPISODE_COLUMNS = (
    "episodes.id, episodes.starts, episodes.ends, episodes.period_kind, "
    "episodes.period_first_day, episodes.sentence, episodes.kind, "
    "episodes.message, episodes.event, episodes.replaces, "
    "episodes.replaced_by, episodes.task, "
    "(SELECT json_group_array(entity) FROM episode_entities "
    "WHERE episode = episodes.id)")

_EPISODE = f"SELECT {_EPISODE_COLUMNS} FROM episodes"

_EVENT = ("SELECT id, starts, ends, period_kind, period_first_day, text, "
          "replaces, replaced_by, task FROM events")

# The order of rows with a range: by start, then by end, then by id.
_BY_RANGE = "start_instant, end_instant, id"

_SUMMARY = ("SELECT kind, first_day, text, stale, written, task "
            "FROM summaries")

# The patterns of weeks and of entities, each with the ids of the episodes
# it rests on as a JSON array; None in place of the weeks or the entities
# selects every one, and the replaced are taken only when asked for.
_PATTERNS = """
    SELECT id, entity, week, text,
           (SELECT json_group_array(episode) FROM pattern_episodes
            WHERE pattern = patterns.id),
           written, task, replaced_by
    FROM patterns
    WHERE (:weeks IS NULL
           OR week IN (SELECT value FROM json_each(:weeks)))
      AND (:entities IS NULL
           OR entity IN (SELECT value FROM json_each(:entities)))
      AND (:replaced OR replaced_by IS NULL)
    ORDER BY week, id"""

# A value among the ids of a JSON array, as json_each() reads them.
_LISTED = "IN (SELECT value FROM json_each(?))"

# The live episodes below an id that concern any of a set of entities,
# each with how many of them it concerns.
_CONCERNING = f"""SELECT {_EPISODE_COLUMNS}, found.shared FROM episodes
    JOIN (SELECT episode, count(*) AS shared FROM episode_entities
          WHERE entity IN (SELECT value FROM json_each(:entities))
          GROUP BY episode) AS found ON found.episode = episodes.id
    WHERE episodes.replaced_by IS NULL
      AND (:before IS NULL OR episodes.id < :before)
    ORDER BY episodes.id"""

# A period among those of a JSON array of pairs, each a kind and a first
# day.
_AMONG = ("(period_kind, period_first_day) IN (SELECT "
          "json_extract(value, '$[0]'), json_extract(value, '$[1]') "
          "FROM json_each(:periods))")

# The live events, and the live episodes of no event, of periods, each
# with its source, 0 for an event and 1 for an episode, so that an event
# comes before an episode of the same range.
_PERIOD_ROWS = f"""
    SELECT 0 AS source, id, starts, ends, period_kind, period_first_day,
           text, NULL, NULL, NULL, replaces, replaced_by, task, NULL,
           start_instant, end_instant
    FROM events
    WHERE replaced_by IS NULL AND {_AMONG}
    UNION ALL
    SELECT 1, id, starts, ends, period_kind, period_first_day, sentence,
           kind, message, event, replaces, replaced_by, task,
           (SELECT json_group_array(entity) FROM episode_entities
            WHERE episode = episodes.id),
           start_instant, end_instant
    FROM episodes
    WHERE replaced_by IS NULL AND event IS NULL AND {_AMONG}
    ORDER BY start_instant, end_instant, source, id"""

_HELD = """
    SELECT period_kind, period_first_day FROM events
    WHERE replaced_by IS NULL
    UNION
    SELECT period_kind, period_first_day FROM episodes
    WHERE replaced_by IS NULL AND event IS NULL"""

# The live episodes below an id whose range shares an instant with a range
# given: a range holds its start and not its end, and a moment, whose two
# are one, holds that instant. So a row overlaps when it starts before the
# range ends and ends after the range starts, or starts as the range does.
_OVERLAPPING = f"""{_EPISODE}
    WHERE replaced_by IS NULL AND (:before IS NULL OR id < :before)
      AND (start_instant < {instant_of(':end')}
           OR start_instant = {instant_of(':start')})
      AND (end_instant > {instant_of(':start')}
           OR start_instant = {instant_of(':start')})
    ORDER BY id"""

# Each entity's latest live episode: the latest start, then the latest
# end, and of two with one range the later written.
_LAST_SEEN = """
    SELECT entity, starts FROM (
        SELECT episode_entities.entity AS entity, episodes.starts AS starts,
               row_number() OVER (
                   PARTITION BY episode_entities.entity
                   ORDER BY episodes.start_instant DESC,
                            episodes.end_instant DESC,
                            episodes.id DESC) AS place
        FROM episode_entities
        JOIN episodes ON episodes.id = episode_entities.episode
        WHERE episodes.replaced_by IS NULL)
    WHERE place = 1"""

# The kinds of summary from the finest to the coarsest.
_FINEST_FIRST = ("CASE kind WHEN 'day' THEN 0 WHEN 'week' THEN 1 "
                 "WHEN 'month' THEN 2 ELSE 3 END")

# The table, and the column of a change or of history, that each kind of
# owner names.
_OWNERS = {"entity": ("entities", "entity"),
           "relationship": ("relationships", "relationship")}

# The integers SQLite stores.
_LOWEST, _HIGHEST = -2**63, 2**63 - 1


class Record:
    """The record's operations, for SqliteUnit."""

    # Messages and consolidations.

    def add_message(self, session, time, sender, text, job,
                    conversation_id):
        return self._inserted(
            "INSERT INTO messages "
            "(session, time, sender, text, job, conversation_id) "
            "VALUES (?, ?, ?, ?, ?, ?) RETURNING id",
            (session, stored_time(time), sender, _stored_text(text), job,
             conversation_id))

    def message_by_conversation_id(self, conversation_id):
        row = self._row(f"{_MESSAGE} WHERE conversation_id = ?",
                        (conversation_id,))
        return None if row is None else _message(row)

    def session_messages(self, session):
        return tuple(_message(row) for row in self._rows(
            f"{_MESSAGE} WHERE session = ? ORDER BY instant, id",
            (session,)))

    def messages(self, ids):
        return tuple(_message(row) for row in self._rows(
            f"{_MESSAGE} WHERE id IN (SELECT value FROM json_each(?)) "
            "ORDER BY instant, id", (stored_ids(ids),)))

    def latest_messages(self, limit, before=None, except_session=None):
        return tuple(_message(row) for row in self._rows(_LATEST, {
            "limit": a_limit(limit), "older": before is not None,
            "before": None if before is None else an_id(before),
            "except": except_session}))

    def consolidation_of(self, session):
        row = self._row("SELECT id FROM consolidations WHERE session = ?",
                        (session,))
        return None if row is None else row[0]

    def consolidation_requested_by(self, session):
        row = self._row(
            "SELECT requested_by FROM consolidations WHERE session = ?",
            (session,))
        return None if row is None else row[0]

    def add_consolidation(self, session, begun, requested_by=None):
        return self._inserted(
            "INSERT INTO consolidations (session, begun, requested_by) "
            "VALUES (?, ?, ?) RETURNING id",
            (session, stored_time(begun), requested_by))

    # Attachments.

    def add_attachment(self, id, direction, turn, path, name, media_type,
                       bytes, width, height, time):
        self._changed(
            "INSERT INTO attachments (id, direction, turn, path, name, "
            "media_type, bytes, width, height, time) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (id, direction, turn, path, name, media_type, bytes, width,
             height, stored_time(time)))

    def attachment(self, id):
        row = self._row(f"{_ATTACHMENT} WHERE id = ?", (id,))
        return None if row is None else _attachment(row)

    def join_message(self, attachments, message):
        given = stored_texts(attachments)
        ids = read_json(given)
        message = self._existing("messages", a_reference(message))
        if self._row(f"SELECT count(*) FROM attachments WHERE id {_LISTED}",
                     (given,))[0] < len(set(ids)):
            raise WriteRefusedError(reason("attachments_exist"))
        for position, id in enumerate(ids, start=1):
            self._changed(
                "UPDATE attachments SET message = ?, position = ? "
                "WHERE id = ?", (message, position, id))

    def turn_attachments(self, turn):
        return tuple(_attachment(row) for row in self._rows(
            f"{_ATTACHMENT} WHERE message IS NULL AND turn = ? "
            f"ORDER BY {_WRITTEN}", (turn,)))

    def unattached_attachments(self, older_than):
        return tuple(_attachment(row) for row in self._rows(
            f"{_ATTACHMENT} WHERE message IS NULL "
            f"AND {instant_of('time')} < {instant_of(':older_than')} "
            f"ORDER BY {instant_of('time')}, {_WRITTEN}",
            {"older_than": stored_time(older_than)}))

    def remove_attachment(self, id):
        if not self._changed("DELETE FROM attachments WHERE id = ?", (id,)):
            raise WriteRefusedError(reason("attachments_exist"))

    # Settings.

    def settings(self):
        columns = ", ".join(_SETTINGS.values())
        return SettingsRow(*self._row(
            f"SELECT {columns} FROM settings WHERE id = 1"))

    def change_settings(self, values):
        values = dict(values)
        unknown = set(values) - set(_SETTINGS)
        if unknown:
            raise StatementError(
                "no field of the settings row is named "
                + ", ".join(sorted(unknown)))
        if not values:
            return
        values = {name: an_optional_reference(value) if name in _PARTIES
                  else value for name, value in values.items()}
        assigned = ", ".join(f"{_SETTINGS[name]} = ?" for name in values)
        self._changed(f"UPDATE settings SET {assigned} WHERE id = 1",
                      tuple(values.values()))

    def has_dated_rows(self):
        return bool(self._row(
            "SELECT EXISTS (SELECT 1 FROM episodes) "
            "OR EXISTS (SELECT 1 FROM events) "
            "OR EXISTS (SELECT 1 FROM summaries)")[0])

    # Entities and relationships.

    def entities(self, ids=None):
        if ids is None:
            rows = self._rows(f"{_ENTITY} ORDER BY id")
        else:
            rows = self._rows(
                f"{_ENTITY} WHERE id IN (SELECT value FROM json_each(?)) "
                "ORDER BY id", (stored_ids(ids),))
        return tuple(_entity(row) for row in rows)

    def entity_by_key(self, key):
        row = self._row(f"{_ENTITY} WHERE name_key = ?", (key,))
        return None if row is None else _entity(row)

    def add_entity(self, name, key, other_names, index_line, task):
        return self._inserted(
            "INSERT INTO entities (name, name_key, aliases, index_line, task) "
            "VALUES (?, ?, ?, ?, ?) RETURNING id",
            (name, key, stored_texts(other_names), index_line,
             an_optional_reference(task)))

    def rename_entities(self, namings):
        namings = tuple(namings)
        for naming in namings:
            if not isinstance(naming, Naming):
                raise TypeError("a renaming is a sequence of Naming")
        ids = [naming.id for naming in namings]
        given = stored_ids(ids)
        if len(set(ids)) < len(ids):
            raise WriteRefusedError(reason("entities_named_once"))
        held = self._row(
            "SELECT count(*) FROM entities "
            "WHERE id IN (SELECT value FROM json_each(?))", (given,))[0]
        if held < len(ids):
            raise WriteRefusedError(reason("entities_exist"))
        # A key is unique row by row as it is written, so each entity first
        # takes a key no name can give, its own, and then its new one: two
        # entities may so exchange their names.
        for naming in namings:
            self._changed("UPDATE entities SET name_key = ? WHERE id = ?",
                          (_working_key(naming.id), naming.id))
        for naming in namings:
            self._changed(
                "UPDATE entities SET name = ?, name_key = ?, aliases = ? "
                "WHERE id = ?",
                (naming.name, naming.key, stored_texts(naming.other_names),
                 naming.id))

    def relationships(self, among=None):
        if among is None:
            rows = self._rows(f"{_RELATIONSHIP} ORDER BY id")
        else:
            rows = self._rows(
                f"{_RELATIONSHIP} "
                "WHERE entity_a IN (SELECT value FROM json_each(:among)) "
                "AND entity_b IN (SELECT value FROM json_each(:among)) "
                "ORDER BY id", {"among": stored_ids(among)})
        return tuple(_relationship(row) for row in rows)

    def relationship(self, id):
        row = self._row(f"{_RELATIONSHIP} WHERE id = ?", (an_id(id),))
        return None if row is None else _relationship(row)

    def add_relationship(self, first, second, task):
        return self._inserted(
            "INSERT INTO relationships (entity_a, entity_b, task) "
            "VALUES (?, ?, ?) RETURNING id",
            (a_reference(first), a_reference(second),
             an_optional_reference(task)))

    # Profiles.

    def write_profile(self, owner, profile, index_line, time, last_event,
                      task):
        table, column, id = _owner(owner)
        id, time = an_id(id), stored_time(time)
        last_event = an_optional_reference(last_event)
        task = a_reference(task)
        # The profile it replaces, with the task that wrote it, as history.
        kept = self._changed(
            f"INSERT INTO profile_history ({column}, time, text, event, task) "
            f"SELECT id, ?, profile, ?, profile_task FROM {table} "
            "WHERE id = ?", (time, last_event, id))
        if not kept:
            raise WriteRefusedError(reason("owners_exist"))
        self._changed(
            f"UPDATE {table} SET profile = ?, index_line = ?, "
            "profile_time = ?, profile_through = ?, profile_task = ? "
            "WHERE id = ?",
            (profile, index_line, time, last_event, task, id))

    def profile_history(self, owner):
        _, column, id = _owner(owner)
        return tuple(
            History(owner=owner, time=read_time(time), text=text,
                    last_event=event, task=task)
            for time, text, event, task in self._rows(
                "SELECT time, text, event, task FROM profile_history "
                f"WHERE {column} = ? ORDER BY id", (an_id(id),)))

    # Episodes.

    def add_episode(self, start, end, period, sentence, kind, message,
                    task, entities):
        id = self._inserted(
            "INSERT INTO episodes (starts, ends, period_kind, "
            "period_first_day, sentence, kind, message, task) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?) RETURNING id",
            (stored_time(start), stored_time(end), *_period(period),
             sentence, kind, a_reference(message), a_reference(task)))
        self._changed(
            "INSERT INTO episode_entities (episode, entity) "
            "SELECT ?, value FROM json_each(?)", (id, _references(entities)))
        return id

    def episode(self, id):
        row = self._row(f"{_EPISODE} WHERE id = ?", (an_id(id),))
        return None if row is None else _episode(row)

    def episodes_of_tasks(self, tasks):
        return tuple(_episode(row) for row in self._rows(
            f"{_EPISODE} WHERE task {_LISTED} ORDER BY id",
            (stored_ids(tasks),)))

    def join_event(self, episodes, event):
        given = stored_ids(episodes)
        event = self._existing("events", a_reference(event))
        if self._row(f"SELECT count(*) FROM episodes WHERE id {_LISTED}",
                     (given,))[0] < len(set(read_json(given))):
            raise WriteRefusedError(reason("episodes_exist"))
        self._changed(f"UPDATE episodes SET event = ? WHERE id {_LISTED}",
                      (event, given))

    def replace_episode(self, correction, older):
        older = self._existing("episodes", a_reference(older))
        if not self._changed(
                "UPDATE episodes SET replaces = ? WHERE id = ?",
                (older, an_id(correction))):
            raise WriteRefusedError(reason("episodes_exist"))

    def episodes_concerning(self, before, entities):
        return tuple((_episode(row[:-1]), row[-1]) for row in self._rows(
            _CONCERNING, {"before": _bound(before),
                          "entities": stored_ids(entities)}))

    def episodes_overlapping(self, before, start, end):
        return tuple(_episode(row) for row in self._rows(
            _OVERLAPPING, {"before": _bound(before),
                           "start": stored_time(start),
                           "end": stored_time(end)}))

    # Events.

    def add_event(self, start, end, period, text, task, replaces=None):
        if replaces is not None:
            replaces = self._existing("events", a_reference(replaces))
        return self._inserted(
            "INSERT INTO events (starts, ends, period_kind, "
            "period_first_day, text, task, replaces) "
            "VALUES (?, ?, ?, ?, ?, ?, ?) RETURNING id",
            (stored_time(start), stored_time(end), *_period(period), text,
             a_reference(task), replaces))

    def event(self, id):
        row = self._row(f"{_EVENT} WHERE id = ?", (an_id(id),))
        return None if row is None else _event(row)

    def events_of_tasks(self, tasks):
        return tuple(_event(row) for row in self._rows(
            f"{_EVENT} WHERE task {_LISTED} ORDER BY id",
            (stored_ids(tasks),)))

    def add_change(self, event, owner):
        _, column, id = _owner(owner)
        self._changed(
            f"INSERT INTO event_changes (event, {column}) VALUES (?, ?)",
            (a_reference(event), a_reference(id)))

    def changes_of(self, event):
        return tuple(
            Owner("entity", entity) if entity is not None
            else Owner("relationship", relationship)
            for entity, relationship in self._rows(
                "SELECT entity, relationship FROM event_changes "
                "WHERE event = ? ORDER BY id", (an_id(event),)))

    def events_changing(self, owner):
        _, column, id = _owner(owner)
        return tuple(_event(row) for row in self._rows(
            f"{_EVENT} WHERE id IN (SELECT event FROM event_changes "
            f"WHERE {column} = ?) ORDER BY {_BY_RANGE}", (an_id(id),)))

    def episodes_of_events(self, events):
        return tuple(_episode(row) for row in self._rows(
            f"{_EPISODE} WHERE replaced_by IS NULL AND event {_LISTED} "
            f"ORDER BY {_BY_RANGE}", (stored_ids(events),)))

    # Patterns.

    def add_pattern(self, entity, week, text, episodes, written, task):
        values = (a_reference(entity), stored_day(week), text,
                  stored_time(written), a_reference(task))
        episodes = _references(episodes)
        # The pattern's id is chosen first, the next after every id of
        # its kind, so that its episodes are written before it and its
        # insertion finds them.
        id = self._row("SELECT coalesce(max(id), 0) + 1 FROM patterns")[0]
        self._changed(
            "INSERT INTO pattern_episodes (pattern, episode) "
            "SELECT ?, value FROM json_each(?)", (id, episodes))
        return self._inserted(
            "INSERT INTO patterns (id, entity, week, text, written, task) "
            "VALUES (?, ?, ?, ?, ?, ?) RETURNING id", (id, *values))

    def patterns(self, weeks=None, entities=None, *, replaced=False):
        if not isinstance(replaced, bool):
            raise TypeError("replaced is a bool")
        return tuple(_pattern(row) for row in self._rows(_PATTERNS, {
            "weeks": None if weeks is None else _days(weeks),
            "entities": None if entities is None else stored_ids(entities),
            "replaced": replaced}))

    def replace_patterns(self, week, task):
        day = stored_day(week)
        # A week is named by its Monday, as a pattern's is when it is
        # written: any other day would mark nothing, and say nothing.
        if week.weekday():
            raise WriteRefusedError(reason("patterns_week"))
        task = self._existing("tasks", a_reference(task))
        return self._changed(
            "UPDATE patterns SET replaced_by = ? "
            "WHERE week = ? AND replaced_by IS NULL", (task, day))

    # Periods and search.

    def period_rows(self, periods):
        return tuple(_ranged(row) for row in self._rows(
            _PERIOD_ROWS, {"periods": _periods(periods)}))

    def episodes_of_periods(self, periods):
        return tuple(_episode(row) for row in self._rows(
            f"{_EPISODE} WHERE replaced_by IS NULL AND {_AMONG} "
            f"ORDER BY {_BY_RANGE}", {"periods": _periods(periods)}))

    def held_periods(self):
        return frozenset((kind, read_day(first_day))
                         for kind, first_day in self._rows(_HELD))

    def last_seen(self):
        return {entity: read_time(starts)
                for entity, starts in self._rows(_LAST_SEEN)}

    def search(self, source, words, before=None):
        statement = ranked_statement(source)
        bound = None if before is None else _bound(before)
        expression = match_expression(words)
        if expression is None:
            return ()
        return tuple(Match(id=id, rank=rank) for id, rank in self._rows(
            statement, {"expression": expression, "before": bound}))

    # Summaries.

    def summaries(self, kind=None, first=None, last=None):
        return tuple(_summary(row) for row in self._rows(
            f"{_SUMMARY} WHERE (:kind IS NULL OR kind = :kind) "
            "AND (:first IS NULL OR first_day >= :first) "
            "AND (:last IS NULL OR first_day <= :last) "
            f"ORDER BY first_day, {_FINEST_FIRST}",
            {"kind": kind, "first": _day_or_none(first),
             "last": _day_or_none(last)}))

    def put_summary(self, kind, first_day, text, written, task):
        self._changed(
            "INSERT INTO summaries (kind, first_day, text, stale, written, "
            "task) VALUES (?, ?, ?, 0, ?, ?) "
            "ON CONFLICT (kind, first_day) DO UPDATE SET "
            "text = excluded.text, stale = 0, "
            "written = excluded.written, task = excluded.task",
            (kind, stored_day(first_day), text, stored_time(written),
             a_reference(task)))

    def mark_stale(self, periods):
        return self._changed(
            "UPDATE summaries SET stale = 1 WHERE stale = 0 "
            "AND (kind, first_day) IN (SELECT json_extract(value, '$[0]'), "
            "json_extract(value, '$[1]') FROM json_each(?))",
            (_periods(periods),))

    def remove_summary(self, kind, first_day):
        self._changed(
            "DELETE FROM summaries "
            "WHERE kind = ? AND first_day = ? AND stale = 1",
            (kind, stored_day(first_day)))

    def _existing(self, table, id):
        """An id a write refers to, once a row of table is found to hold
        it: where the rules of the record would otherwise refuse the
        write first by another rule, or not at all, the reference is
        refused by its own."""
        if not self._row(
                f"SELECT EXISTS (SELECT 1 FROM {table} WHERE id = ?)",
                (id,))[0]:
            raise WriteRefusedError(reason("references_exist"))
        return id

    # A session's context.

    def context(self, session):
        parts = tuple(Part(name=name, group=group, text=text)
                      for name, group, text in self._rows(
                          "SELECT name, part_group, text FROM contexts "
                          "WHERE session = ? ORDER BY position", (session,)))
        return parts or None

    def save_context(self, session, parts, built):
        parts = tuple(parts)
        for part in parts:
            if not isinstance(part, Part):
                raise TypeError("a context is a sequence of Part")
        built = stored_time(built)
        for position, part in enumerate(parts, start=1):
            self._changed(
                "INSERT INTO contexts "
                "(session, position, name, part_group, text, built) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (session, position, part.name, part.group, part.text, built))

def _working_key(id):
    """The key an entity holds while a renaming writes: its own, by its id,
    and no name's, since a name's key holds no white space but single
    spaces, and this one holds a tab."""
    return f"renaming\t{id}"


def _stored_text(text):
    """A message's text as the messages table keeps it: NO_WORDS for the
    empty text, and any other as it is. A text of white space alone, which
    could be read back as no words, is refused."""
    if text == "":
        return NO_WORDS
    if isinstance(text, str) and not text.strip():
        raise WriteRefusedError(reason("messages_words"))
    return text


def _message(row):
    (id, conversation_id, session, time, sender, text, job,
     attachments) = row
    return Message(id=id, conversation_id=conversation_id, session=session,
                   time=read_time(time), sender=sender,
                   text="" if text == NO_WORDS else text, job=job,
                   attachments=tuple(_attachment(each)
                                     for each in read_json(attachments)))


def _attachment(row):
    (id, direction, turn, message, position, path, name, media_type, size,
     width, height, time) = row
    return Attachment(id=id, direction=direction, turn=turn, message=message,
                      position=position, path=path, name=name,
                      media_type=media_type, bytes=size, width=width,
                      height=height, time=read_time(time))


def _entity(row):
    (id, name, key, aliases, index_line, profile, profile_time, through,
     task, profile_task) = row
    return Entity(id=id, name=name, key=key,
                  other_names=tuple(read_json(aliases)),
                  index_line=index_line, profile=profile,
                  profile_time=read_time(profile_time), last_event=through,
                  task=task, profile_task=profile_task)


def _relationship(row):
    (id, first, second, index_line, profile, profile_time, through, task,
     profile_task) = row
    return Relationship(id=id, first=first, second=second,
                        index_line=index_line, profile=profile,
                        profile_time=read_time(profile_time),
                        last_event=through, task=task,
                        profile_task=profile_task)


def _owner(owner):
    """The table, the column and the id of an owner."""
    if not isinstance(owner, Owner) or owner.kind not in _OWNERS:
        raise StatementError("an owner is an Owner of an entity or a "
                             "relationship")
    return (*_OWNERS[owner.kind], owner.id)


def _bound(value):
    """An id that rows are taken below, as a statement compares with it: an
    int, and never a bool; None, which is no bound, when every id SQLite
    stores is below it; and SQLite's lowest integer, below which no id is,
    when it is lower still."""
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError("an id is an int")
    return None if value > _HIGHEST else max(value, _LOWEST)


def _day_or_none(day):
    """A day a read is bounded by, in its stored form, or None for no
    bound."""
    return None if day is None else stored_day(day)


def _period(period):
    """A period as a row is written with it: its kind, a string, and its
    first day in its stored form."""
    kind, first_day = period
    if not isinstance(kind, str):
        raise TypeError("a period's kind is a string")
    return kind, stored_day(first_day)


def _days(days):
    """Days as the JSON array json_each() reads, each in its stored
    form."""
    if isinstance(days, (str, bytes)):
        raise TypeError("days are a collection of dates")
    return stored_json([stored_day(day) for day in days])


def _periods(periods):
    """Periods as the JSON array of pairs json_each() reads, so that a
    statement takes any number of them in one parameter."""
    return stored_json([list(_period(period)) for period in periods])


def _references(ids):
    """The ids a row is written to name, as the JSON array json_each()
    reads, each as a_reference takes it."""
    if isinstance(ids, (str, bytes)):
        raise TypeError("ids are a collection of ints")
    return stored_json([a_reference(value) for value in ids])


def _episode(row):
    (id, starts, ends, period_kind, period_first_day, sentence, kind,
     message, event, replaces, replaced_by, task, entities) = row
    return Episode(id=id, start=read_time(starts), end=read_time(ends),
                   period=(period_kind, read_day(period_first_day)),
                   sentence=sentence, kind=kind, message=message,
                   event=event, replaces=replaces, replaced_by=replaced_by,
                   task=task, entities=tuple(sorted(read_json(entities))))


def _event(row):
    (id, starts, ends, period_kind, period_first_day, text, replaces,
     replaced_by, task) = row
    return Event(id=id, start=read_time(starts), end=read_time(ends),
                 period=(period_kind, read_day(period_first_day)),
                 text=text, replaces=replaces, replaced_by=replaced_by,
                 task=task)


def _ranged(row):
    """An event or an episode, from a row of _PERIOD_ROWS."""
    (source, id, starts, ends, period_kind, period_first_day, text, kind,
     message, event, replaces, replaced_by, task, entities, _, _) = row
    if source == 0:
        return _event((id, starts, ends, period_kind, period_first_day,
                       text, replaces, replaced_by, task))
    return _episode((id, starts, ends, period_kind, period_first_day, text,
                     kind, message, event, replaces, replaced_by, task,
                     entities))


def _pattern(row):
    id, entity, week, text, episodes, written, task, replaced_by = row
    return Pattern(id=id, entity=entity, week=read_day(week), text=text,
                   episodes=tuple(sorted(read_json(episodes))),
                   written=read_time(written), task=task,
                   replaced_by=replaced_by)


def _summary(row):
    kind, first_day, text, stale, written, task = row
    return Summary(kind=kind, first_day=read_day(first_day), text=text,
                   stale=bool(stale), written=read_time(written), task=task)
