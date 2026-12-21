"""Version 5 of palace.db: its tables, the constraints and triggers that
stand behind the rules of the record, of patterns and of attachments, its
indexes, its four full-text indexes, and the stored form of a time, a
date and a JSON value.

Every table is STRICT and every reference a foreign key. Each constraint
and each trigger is named for the rule it keeps, and a refused write's
reason is that rule's sentence with its name, never a stored value, since
the reason reaches a model's prompt and a task's error.

The file is marked as this Mind Palace's with its application_id, and its
user_version is the schema's version. An empty file is built whole in one
transaction; a file of this application_id at a version UPGRADES names is
brought to this version in one transaction, by the statements it gives,
each of which only adds; any other file is opened only when it carries
this application_id at this version, and is otherwise refused
unchanged."""

import json
import re
from datetime import date, datetime

from ...errors import SchemaVersionError, WriteRefusedError

# "MIND", in the header of every database of this schema.
APPLICATION_ID = 0x4D494E44

VERSION = 5

# The white space a blank text holds: tab, the line breaks, form feed and
# the space. SQLite's trim() takes only the space unless told otherwise.
_WHITE_SPACE = "char(9, 10, 11, 12, 13, 32)"


def _not_blank(column):
    return f"trim({column}, {_WHITE_SPACE}) <> ''"


# The control characters but NUL, as a GLOB's class takes them: C0, DEL
# and C1. GLOB and length() stop reading at a NUL, which instr() finds.
_CONTROLS = "char(1) || '-' || char(31) || char(127) || '-' || char(159)"


# The characters that part a path, which a file's name never holds.
_SEPARATORS = "/\\"


def _plain(column, also=""):
    """A text that holds no control character, nor any character of
    also, as a GLOB's class takes them."""
    return (f"(instr({column}, char(0)) = 0 "
            f"AND {column} NOT GLOB '*[' || {_CONTROLS} || '{also}]*')")


# A stored time: RFC 3339 to the millisecond with its UTC offset, which
# keeps the local clock that decides its day. The round trip through
# strftime refuses a date or a clock time that does not exist, which SQLite
# would otherwise move on, and is NULL, so not IS, for text it cannot read.
# The year 0, which SQLite reads, is refused, since no reader of the port
# takes it.
_TIME = (
    "({column} GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T"
    "[0-9][0-9]:[0-9][0-9]:[0-9][0-9].[0-9][0-9][0-9][+-][0-9][0-9]:"
    "[0-9][0-9]'"
    " AND substr({column}, 1, 4) <> '0000'"
    " AND strftime('%Y-%m-%dT%H:%M:%f', substr({column}, 1, 23))"
    " IS substr({column}, 1, 23)"
    " AND substr({column}, 25, 2) < '24'"
    " AND substr({column}, 28, 2) < '60')")

# A stored date, which must exist, from the year 1.
_DATE = ("({column} GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'"
         " AND substr({column}, 1, 4) <> '0000'"
         " AND date({column}) IS {column})")


def _time(column):
    return _TIME.format(column=column)


def _date(column):
    return _DATE.format(column=column)


# The instant a stored time names, in seconds since 1970 to the
# millisecond: its own clock less its UTC offset. Rows are ordered by it,
# never by the text of their time, which sorts two offsets wrongly. The
# offset is taken off here, since unixepoch() reads none beyond fourteen
# hours and names no instant after 9999, where an aware datetime goes on.
# The whole seconds are taken off first and the milliseconds added last,
# so that one instant is one number in every offset: a clock's seconds
# and milliseconds read as one fraction are rounded by its size, which an
# offset changes.
_INSTANT = (
    "(unixepoch(substr({time}, 1, 19)) "
    "- (CASE substr({time}, 24, 1) WHEN '-' THEN -1 ELSE 1 END) "
    "* (CAST(substr({time}, 25, 2) AS INTEGER) * 3600 "
    "+ CAST(substr({time}, 28, 2) AS INTEGER) * 60) "
    "+ CAST(substr({time}, 21, 3) AS INTEGER) / 1000.0)")


def instant_of(time):
    """The instant of a stored time, as an expression: of a column, or of
    a statement's parameter, so that a time a statement is given is
    compared as the rows' own are."""
    return _INSTANT.format(time=time)


def _instant(column, time):
    """A column that holds the instant of a row's time. Virtual, so its
    indexes alone hold it."""
    return f"{column} REAL GENERATED ALWAYS AS {instant_of(time)} VIRTUAL"


# The hour a day starts, and the clock a range that is no moment shows at
# each of its ends.
_HOUR = "(SELECT day_start_hour FROM settings)"
_DAY_STARTS = f"printf('%02d:00:00.000', {_HOUR})"


def _day_of(time):
    """The day a stored time belongs to: its local date, taken back by the
    hour a day starts."""
    return f"date(substr({time}, 1, 19), printf('-%d hours', {_HOUR}))"


# The first day a period is named by, by its kind: the day itself, a
# week's Monday, the first Monday of a month, and the first Monday of a
# year's January, as a summary is kept.
_PERIOD_START = (
    "({kind} = 'day' OR (strftime('%w', {first_day}) = '1' AND ("
    "{kind} = 'week' "
    "OR ({kind} = 'month' "
    "AND CAST(strftime('%d', {first_day}) AS INTEGER) <= 7) "
    "OR ({kind} = 'year' AND strftime('%m', {first_day}) = '01' "
    "AND CAST(strftime('%d', {first_day}) AS INTEGER) <= 7))))")

_PERIOD_KINDS = "('day', 'week', 'month', 'year')"


def _range_columns(table):
    """The columns of a row of the record's range and of the period it
    belongs to, for episodes and for events: two times with their
    instants, and a period by its kind and the first day its summary is
    kept under."""
    return f"""starts TEXT NOT NULL CONSTRAINT {table}_starts
            CHECK {_time('starts')},
        {_instant('start_instant', 'starts')},
        ends TEXT NOT NULL CONSTRAINT {table}_ends CHECK {_time('ends')},
        {_instant('end_instant', 'ends')},
        period_kind TEXT NOT NULL CONSTRAINT {table}_period_kind
            CHECK (period_kind IN {_PERIOD_KINDS}),
        period_first_day TEXT NOT NULL CONSTRAINT {table}_period_first_day
            CHECK {_date('period_first_day')}"""


def _range_constraints(table):
    """What a table keeps of a range and its period beyond each column's
    own form: the range does not end before it starts, and the period is
    named by the first day its summary is kept under."""
    return f"""CONSTRAINT {table}_range CHECK (start_instant <= end_instant),
        CONSTRAINT {table}_period_start CHECK {_PERIOD_START.format(
            kind='period_kind', first_day='period_first_day')}"""


def _range_rules(table, one):
    """The sentences of the rules a range and its period keep, by name,
    for a table whose row is called one, as "an episode"."""
    return {
        f"{table}_starts": f"{one}'s start is in the stored form of a time",
        f"{table}_ends": f"{one}'s end is in the stored form of a time",
        f"{table}_range": f"{one}'s range does not end before it starts",
        f"{table}_period_kind":
            f"{one}'s period is a day, a week, a month or a year",
        f"{table}_period_first_day":
            f"{one}'s period's first day is a date that exists",
        f"{table}_period_start":
            f"{one}'s period is named by the first day its summary is kept "
            "under",
        f"{table}_range_on_days":
            f"{one}'s range that is no moment starts and ends at the hour "
            "a day starts",
        f"{table}_period_finest":
            f"{one}'s period is the finest that contains its range",
    }


# The Monday of the week a stored day is in.
_MONDAY = "date({day}, '-6 days', 'weekday 1')"


def _monday(day):
    return _MONDAY.format(day=day)


# The finest period that contains the days from first to last, as
# logic/periods.py's containing() gives it: their day when they are one
# day, their week when one Monday starts both, their calendar month when
# one holds both, and otherwise the calendar year of the first, each named
# by the first day its summary is kept under. first and last are columns
# of the query it is selected from.
_FINEST = f"""SELECT CASE
        WHEN first = last THEN 'day'
        WHEN {_monday('first')} = {_monday('last')} THEN 'week'
        WHEN substr(first, 1, 7) = substr(last, 1, 7) THEN 'month'
        ELSE 'year' END AS kind,
    CASE
        WHEN first = last THEN first
        WHEN {_monday('first')} = {_monday('last')} THEN {_monday('first')}
        WHEN substr(first, 1, 7) = substr(last, 1, 7)
            THEN date(substr(first, 1, 7) || '-01', 'weekday 1')
        ELSE date(substr(first, 1, 4) || '-01-01', 'weekday 1') END
        AS first_day"""


def _days_of(starts, ends):
    """The first and the last of the days a range falls in, as
    logic/times.py's days_of() gives them, selected as first and last:
    the day its start belongs to, and for a moment that day again, and
    otherwise the day before the one its end belongs to, since a range
    that is no moment ends as a day starts and does not hold its end."""
    first = _day_of(starts)
    return f"""SELECT {first} AS first,
        CASE WHEN {instant_of(starts)} = {instant_of(ends)}
            THEN {first}
            ELSE date({_day_of(ends)}, '-1 day') END AS last"""


def _range_checked(table):
    """What a trigger refuses of a new row's range and period, where the
    hour a day starts decides: a range that is no moment and does not lie
    on the starts of two days, and a period other than the finest that
    contains the days the range falls in. Each waits on the rules that
    come before it, the columns' own among them, which refuse a time, a
    date, a kind or a period's name in another form, or a range that ends
    before it starts, by their own rules."""
    return f"""{_refuse(f'{table}_range_on_days')}
        WHERE {_time('NEW.starts')} AND {_time('NEW.ends')}
          AND {instant_of('NEW.starts')} <> {instant_of('NEW.ends')}
          AND (substr(NEW.starts, 12, 12) IS NOT {_DAY_STARTS}
               OR substr(NEW.ends, 12, 12) IS NOT {_DAY_STARTS});
        {_refuse(f'{table}_period_finest')}
        FROM ({_FINEST} FROM ({_days_of('NEW.starts', 'NEW.ends')}))
        WHERE {_time('NEW.starts')} AND {_time('NEW.ends')}
          AND {instant_of('NEW.starts')} <= {instant_of('NEW.ends')}
          AND {_date('NEW.period_first_day')}
          AND NEW.period_kind IN {_PERIOD_KINDS}
          AND {_PERIOD_START.format(kind='NEW.period_kind',
                                    first_day='NEW.period_first_day')}
          AND (NEW.period_kind IS NOT kind
               OR NEW.period_first_day IS NOT first_day);"""

# The limits and counts of the settings row, after the hour a day starts,
# in the order SettingsRow gives them. Each is NULL while it is unset.
SETTINGS_VALUES = (
    "segment_tokens", "overlap_tokens", "agent_profile_tokens",
    "user_profile_tokens", "parties_profile_tokens", "profile_tokens",
    "entity_index_tokens", "day_summaries_tokens",
    "yesterday_and_today_tokens", "recent_messages_tokens",
    "rollup_max_tasks")

# Every rule a constraint or a trigger keeps, by name, as its reason says
# it. The name is the constraint's, or the message of the trigger's RAISE.
RULES = {
    # Messages.
    "messages_session": "a message's session is 1 to 200 characters",
    "messages_time": "a message's time is in the stored form of a time",
    "messages_sender": "a message's sender is user or agent",
    "messages_text": "a message's text is not empty",
    "messages_job": "a message's job is not empty",
    "messages_job_agent": "only the agent's words carry a job",
    "messages_conversation_id":
        "a message's conversation ID is 1 to 200 characters",
    "messages_conversation_id_once":
        "a conversation ID is held by one message alone",
    "messages_not_changed": "a message is never changed",
    "messages_not_deleted": "a message is never deleted",
    "messages_session_open":
        "a session whose consolidation has begun takes no more messages",
    # Consolidations.
    "consolidations_begun":
        "a consolidation's time is in the stored form of a time",
    "consolidations_once": "a session's consolidation is begun once",
    "consolidations_need_a_message":
        "a consolidation is begun only for a session that holds a message",
    "consolidations_not_changed": "a consolidation is never changed",
    "consolidations_not_deleted": "a consolidation is never deleted",
    "consolidations_requested_by":
        "a consolidation is requested by the user or by the schedule",
    # Tasks.
    "tasks_kind": "a task's kind is not empty",
    "tasks_state": "a task is pending, running, done or failed",
    "tasks_input": "a task's input is JSON",
    "tasks_output": "a task's output is JSON",
    "tasks_attempts": "a task's attempts are counted from 0",
    "tasks_reasons": "a task's reasons are a JSON array",
    "tasks_usage": "a task's usage is a JSON object",
    "tasks_created": "a task's creation is in the stored form of a time",
    "tasks_started": "a task's start is in the stored form of a time",
    "tasks_finished": "a task's finish is in the stored form of a time",
    "tasks_in_parents_consolidation":
        "a task belongs to its parent's consolidation",
    "tasks_fixed": "a task's kind, input, parent, consolidation and "
                   "creation never change",
    "tasks_not_deleted": "a task is never deleted",
    "tasks_one_running": "one task at a time is running",
    # Entities and relationships.
    "entities_name": "an entity's name is not blank",
    "entities_name_key":
        "an entity's name key is not empty, trimmed, and holds no ASCII "
        "capital",
    "entities_name_key_once": "an entity's name key is held by no other "
                              "entity",
    "entities_aliases": "an entity's other names are a JSON array",
    "entities_profile_time":
        "a profile's time is in the stored form of a time",
    "entities_not_deleted": "an entity is never deleted",
    "entities_fixed": "an entity's id and the task that made it never "
                      "change",
    "relationships_pair_ordered":
        "a relationship names the lower entity id first",
    "relationships_pair_once": "a pair of entities has one relationship",
    "relationships_profile_time":
        "a profile's time is in the stored form of a time",
    "relationships_not_deleted": "a relationship is never deleted",
    "relationships_fixed": "a relationship's id, its pair and the task "
                           "that made it never change",
    # Settings.
    "settings_one_row": "the settings are one row, whose id is 1",
    "settings_parties_differ": "the agent's entity is not the user's",
    "settings_day_start_hour": "the hour a day starts is from 0 to 23",
    **{f"settings_{name}": f"{name} is unset or from 1"
       for name in SETTINGS_VALUES},
    "settings_kept": "the settings row is never deleted",
    "settings_day_start_kept":
        "the hour a day starts is kept once an episode, an event or a "
        "summary exists, and while a task is running",
    # Episodes.
    **_range_rules("episodes", "an episode"),
    "episodes_start_by_message":
        "an episode's range does not start after its message",
    "episodes_sentence": "an episode's sentence is not blank",
    "episodes_kind": "an episode is a happening or a correction",
    "episodes_replaces_correction": "only a correction supersedes an episode",
    "episodes_new_not_replaced": "a new episode is not already superseded",
    "episodes_not_deleted": "an episode is never deleted",
    "episodes_fixed": "an episode's own fields never change",
    "episodes_event_once": "an episode's event is set once",
    "episodes_replaces_once": "an episode's replaces is set once",
    "episodes_replaced_once": "an episode is superseded once",
    "episodes_replaced_by_replacement":
        "an episode is marked superseded only by the episode that "
        "supersedes it",
    "episodes_replace_older": "an episode supersedes only an older episode",
    "episodes_replaced_take_no_event": "a superseded episode takes no event",
    "episodes_event_live": "an episode joins only a live event",
    "episodes_replaced_take_no_replaces":
        "a superseded correction supersedes nothing",
    "episode_entities_once": "an episode concerns an entity once",
    "episode_entities_live": "a superseded episode takes no new entity",
    "episode_entities_not_changed": "an episode's entities never change",
    "episode_entities_not_deleted":
        "an episode's entities are never removed",
    # Events.
    **_range_rules("events", "an event"),
    "events_text": "an event's text is not blank",
    "events_new_not_replaced": "a new event is not already superseded",
    "events_not_deleted": "an event is never deleted",
    "events_fixed": "an event's own fields never change, and it supersedes "
                    "an event only when it is written",
    "events_replaced_once": "an event is superseded once",
    "events_replaced_by_replacement":
        "an event is marked superseded only by the event that supersedes it",
    "events_replace_older": "an event supersedes only an older event",
    "event_changes_one_owner":
        "a change names exactly one entity or one relationship",
    "event_changes_entity_once": "an event changes an entity once",
    "event_changes_relationship_once":
        "an event changes a relationship once",
    "event_changes_live": "a superseded event takes no new change",
    "event_changes_not_changed": "an event's changes never change",
    "event_changes_not_deleted": "an event's changes are never removed",
    # Profiles' history.
    "profile_history_one_owner":
        "a row of history belongs to exactly one entity or relationship",
    "profile_history_time":
        "a row of history's time is in the stored form of a time",
    # Patterns.
    "patterns_week": "a pattern's week is named by its Monday",
    "patterns_text": "a pattern's text is not blank",
    "patterns_written": "a pattern's time is in the stored form of a time",
    "patterns_replaced_later":
        "a pattern is replaced only by a task queued after the one that "
        "wrote it",
    "patterns_new_not_replaced": "a new pattern is not already replaced",
    "patterns_in_its_week": "a pattern rests on episodes that start in its "
                            "week",
    "patterns_two_days":
        "a pattern rests on episodes that start on two days or more",
    "patterns_not_deleted": "a pattern is never deleted",
    "patterns_fixed": "a pattern's own fields never change",
    "patterns_replaced_once": "a pattern is replaced once",
    "pattern_episodes_once": "a pattern rests on an episode once",
    "pattern_episodes_with_pattern":
        "a pattern's episodes are written with it, and none after",
    "pattern_episodes_live": "a pattern rests on no replaced episode",
    "pattern_episodes_not_changed": "a pattern's episodes never change",
    "pattern_episodes_not_deleted": "a pattern's episodes are never removed",
    # Summaries.
    "summaries_kind": "a summary is of a day, a week, a month or a year",
    "summaries_first_day": "a summary's first day is a date that exists",
    "summaries_period_start": "a summary is kept under its period's first "
                              "day",
    "summaries_stale": "a summary's staleness is 0 or 1",
    "summaries_written": "a summary's time is in the stored form of a time",
    "summaries_one_per_period": "a period has one summary",
    # Contexts.
    "contexts_session": "a context's session is 1 to 200 characters",
    "contexts_position": "a part's position is from 1 to 7",
    "contexts_name": "a part's name is not empty",
    "contexts_group": "a part's group is stable or changing",
    "contexts_text": "a part's text is not empty",
    "contexts_built": "a context's time is in the stored form of a time",
    "contexts_part_once": "a session's part is stored once",
    "contexts_not_changed": "a session's context is never changed",
    "contexts_not_deleted": "a session's context is never deleted",
    # Attachments.
    "attachments_id": "an attachment's id is 1 to 200 characters",
    "attachments_direction": "an attachment is sent or presented",
    "attachments_turn":
        "a presented attachment carries the conversation ID of its turn, "
        "1 to 200 characters, and a sent one none",
    "attachments_path": "an attachment's path is not empty and holds no NUL",
    "attachments_name":
        "an attachment's name is 1 to 255 characters, with no control "
        "character, slash or backslash",
    "attachments_media_type":
        "an attachment's media type is 1 to 255 characters, with no "
        "control character",
    "attachments_bytes": "an attachment's size is counted from 0 bytes",
    "attachments_pixels":
        "an attachment's width and height are given together, each from 1, "
        "or neither is",
    "attachments_time":
        "an attachment's time is in the stored form of a time",
    "attachments_position":
        "an attachment's position is from 1, and is given with its message "
        "alone",
    "attachments_position_once": "a message holds one attachment at each "
                                 "position",
    "attachments_attached_once":
        "an attachment is written unattached, and attached once",
    "attachments_fixed": "an attachment's own fields never change",
    "attachments_not_deleted": "an attached attachment is never deleted",
    "attachments_sender":
        "a sent attachment attaches to the user's message, and a presented "
        "one to the agent's",
    "attachments_session_open":
        "nothing attaches to a message of a session whose consolidation has "
        "begun",
    # Every table's ids.
    "ids_once": "a row's id is held by no other row of its table",
}

# The rules the adapter keeps outside the database's constraints.
ADAPTER_RULES = {
    "references_exist": "every reference names a row that exists",
    "unit_reads_only": "a unit that reads writes nothing",
    "inspection_reads_only": "an inspection only reads",
    "entities_exist": "a renaming names entities that exist",
    "entities_named_once": "a renaming names each entity once",
    "tasks_exist": "a task's fields are saved only to a task that exists",
    "owners_exist":
        "a profile is written only to an entity or a relationship that "
        "exists",
    "episodes_exist": "an episode is changed only when it exists",
    "attachments_exist":
        "an attachment is attached or removed only when it exists",
    "messages_words":
        "a message's text holds more than white space, or is empty for a "
        "message with no words",
}

# Each unique constraint, by the columns SQLite names when it refuses a
# row, with the rule it keeps.
UNIQUES = {
    "messages.conversation_id": "messages_conversation_id_once",
    "tasks.state": "tasks_one_running",
    "consolidations.session": "consolidations_once",
    "entities.name_key": "entities_name_key_once",
    "relationships.entity_a, relationships.entity_b":
        "relationships_pair_once",
    "settings.id": "settings_one_row",
    "episode_entities.episode, episode_entities.entity":
        "episode_entities_once",
    "event_changes.entity, event_changes.event": "event_changes_entity_once",
    "event_changes.relationship, event_changes.event":
        "event_changes_relationship_once",
    "pattern_episodes.pattern, pattern_episodes.episode":
        "pattern_episodes_once",
    "summaries.kind, summaries.first_day": "summaries_one_per_period",
    "contexts.session, contexts.position": "contexts_part_once",
    "attachments.message, attachments.position": "attachments_position_once",
    # A clash of ids, which only a statement that gives an id makes; the
    # settings row's is its own rule's, above.
    **{f"{table}.id": "ids_once" for table in (
        "messages", "consolidations", "tasks", "entities", "relationships",
        "episodes", "events", "event_changes", "profile_history",
        "patterns", "summaries", "contexts", "attachments")},
}


# Who requested a consolidation: "user", "schedule", or NULL where it is
# not known, as for one begun before version 4. A column of its own, so
# that the table's statement and the upgrade from version 3 define it
# alike.
_REQUESTED_BY = ("requested_by TEXT CONSTRAINT consolidations_requested_by "
                 "CHECK (requested_by IN ('user', 'schedule'))")


def _refuse(rule):
    return f"SELECT RAISE(ABORT, '{rule}')"


_TABLES = (
    f"""CREATE TABLE messages (
        id INTEGER PRIMARY KEY,
        session TEXT NOT NULL CONSTRAINT messages_session
            CHECK (length(session) BETWEEN 1 AND 200),
        time TEXT NOT NULL CONSTRAINT messages_time CHECK {_time('time')},
        {_instant('instant', 'time')},
        sender TEXT NOT NULL CONSTRAINT messages_sender
            CHECK (sender IN ('user', 'agent')),
        -- Compared with '', not measured, since length() stops at the
        -- first NUL, which a text may hold.
        text TEXT NOT NULL CONSTRAINT messages_text CHECK (text <> ''),
        -- The message job whose delivered words these are.
        job TEXT CONSTRAINT messages_job CHECK (job <> ''),
        conversation_id TEXT CONSTRAINT messages_conversation_id
            CHECK (length(conversation_id) BETWEEN 1 AND 200),
        CONSTRAINT messages_job_agent CHECK (job IS NULL OR sender = 'agent')
    ) STRICT""",
    "CREATE INDEX messages_by_session ON messages (session, instant)",
    "CREATE INDEX messages_by_instant ON messages (instant)",
    "CREATE UNIQUE INDEX messages_by_conversation_id ON messages "
    "(conversation_id) WHERE conversation_id IS NOT NULL",

    # A session whose consolidation has begun. Its session holds a
    # message, so is as long as a message's session may be.
    f"""CREATE TABLE consolidations (
        id INTEGER PRIMARY KEY,
        session TEXT NOT NULL UNIQUE,
        begun TEXT NOT NULL CONSTRAINT consolidations_begun
            CHECK {_time('begun')},
        {_REQUESTED_BY}
    ) STRICT""",

    f"""CREATE TABLE tasks (
        id INTEGER PRIMARY KEY,
        kind TEXT NOT NULL CONSTRAINT tasks_kind CHECK (kind <> ''),
        state TEXT NOT NULL DEFAULT 'pending' CONSTRAINT tasks_state
            CHECK (state IN ('pending', 'running', 'done', 'failed')),
        input TEXT NOT NULL CONSTRAINT tasks_input CHECK (json_valid(input)),
        output TEXT CONSTRAINT tasks_output CHECK (json_valid(output)),
        parent INTEGER REFERENCES tasks (id),
        consolidation INTEGER REFERENCES consolidations (id),
        attempts INTEGER NOT NULL DEFAULT 0 CONSTRAINT tasks_attempts
            CHECK (attempts >= 0),
        error TEXT,
        reasons TEXT CONSTRAINT tasks_reasons
            CHECK (json_valid(reasons) AND json_type(reasons) = 'array'),
        usage TEXT CONSTRAINT tasks_usage
            CHECK (json_valid(usage) AND json_type(usage) = 'object'),
        created TEXT NOT NULL CONSTRAINT tasks_created
            CHECK {_time('created')},
        started TEXT CONSTRAINT tasks_started CHECK {_time('started')},
        finished TEXT CONSTRAINT tasks_finished CHECK {_time('finished')}
    ) STRICT""",
    "CREATE INDEX tasks_by_state ON tasks (state, id)",
    # One task at a time runs, so that nothing is written between a
    # prompt being built and its answer being stored.
    "CREATE UNIQUE INDEX tasks_one_running ON tasks (state) "
    "WHERE state = 'running'",
    "CREATE INDEX tasks_by_parent ON tasks (parent)",
    "CREATE INDEX tasks_by_consolidation ON tasks (consolidation, state) "
    "WHERE consolidation IS NOT NULL",

    # A person, place or thing, unique by its name's key. The database
    # cannot fold Unicode, so it checks only that the key is trimmed and
    # holds no ASCII capital, as a folded key never does. task made it, and
    # profile_task wrote its current profile; each is NULL on a row the
    # host wrote.
    f"""CREATE TABLE entities (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL CONSTRAINT entities_name
            CHECK ({_not_blank('name')}),
        name_key TEXT NOT NULL UNIQUE CONSTRAINT entities_name_key
            CHECK (name_key <> ''
                   AND name_key = trim(name_key, {_WHITE_SPACE})
                   AND name_key NOT GLOB '*[A-Z]*'),
        aliases TEXT NOT NULL DEFAULT '[]' CONSTRAINT entities_aliases
            CHECK (json_valid(aliases) AND json_type(aliases) = 'array'),
        index_line TEXT NOT NULL DEFAULT '',
        profile TEXT NOT NULL DEFAULT '',
        profile_time TEXT CONSTRAINT entities_profile_time
            CHECK {_time('profile_time')},
        profile_through INTEGER REFERENCES events (id),
        task INTEGER REFERENCES tasks (id),
        profile_task INTEGER REFERENCES tasks (id)
    ) STRICT""",

    f"""CREATE TABLE relationships (
        id INTEGER PRIMARY KEY,
        entity_a INTEGER NOT NULL REFERENCES entities (id),
        entity_b INTEGER NOT NULL REFERENCES entities (id),
        index_line TEXT NOT NULL DEFAULT '',
        profile TEXT NOT NULL DEFAULT '',
        profile_time TEXT CONSTRAINT relationships_profile_time
            CHECK {_time('profile_time')},
        profile_through INTEGER REFERENCES events (id),
        task INTEGER REFERENCES tasks (id),
        profile_task INTEGER REFERENCES tasks (id),
        CONSTRAINT relationships_pair_ordered CHECK (entity_a < entity_b),
        UNIQUE (entity_a, entity_b)
    ) STRICT""",
    "CREATE INDEX relationships_by_b ON relationships (entity_b)",

    # The memory's own settings, in one row, so that they are encrypted,
    # change in the same transactions as the rows they describe, and name
    # the parties by a checked reference. A limit or a count is NULL while
    # it is unset, and logic gives it its default.
    "CREATE TABLE settings (\n"
    "    id INTEGER PRIMARY KEY CONSTRAINT settings_one_row CHECK (id = 1),\n"
    "    agent_entity INTEGER REFERENCES entities (id),\n"
    "    user_entity INTEGER REFERENCES entities (id),\n"
    "    day_start_hour INTEGER NOT NULL DEFAULT 4\n"
    "        CONSTRAINT settings_day_start_hour\n"
    "        CHECK (day_start_hour BETWEEN 0 AND 23),\n"
    + "".join(f"    {name} INTEGER CONSTRAINT settings_{name} "
              f"CHECK ({name} >= 1),\n" for name in SETTINGS_VALUES)
    + "    CONSTRAINT settings_parties_differ\n"
      "        CHECK (agent_entity IS NULL OR agent_entity IS NOT "
      "user_entity)\n"
      ") STRICT",
    "INSERT INTO settings (id) VALUES (1)",

    # One thing that happened or was stated, with the message it was said
    # in. Its valid time is a range, which holds its start and not its
    # end: a moment starts and ends at one instant, and any other range
    # starts and ends as a day starts. It belongs to the finest period
    # that contains its range, which logic works out when it is written
    # and the trigger checks, and it starts no later than its message.
    f"""CREATE TABLE episodes (
        id INTEGER PRIMARY KEY,
        {_range_columns('episodes')},
        sentence TEXT NOT NULL CONSTRAINT episodes_sentence
            CHECK ({_not_blank('sentence')}),
        kind TEXT NOT NULL CONSTRAINT episodes_kind
            CHECK (kind IN ('happening', 'correction')),
        message INTEGER NOT NULL REFERENCES messages (id),
        event INTEGER REFERENCES events (id),
        replaces INTEGER REFERENCES episodes (id),
        replaced_by INTEGER REFERENCES episodes (id),
        task INTEGER NOT NULL REFERENCES tasks (id),
        {_range_constraints('episodes')},
        CONSTRAINT episodes_replaces_correction
            CHECK (replaces IS NULL OR kind = 'correction')
    ) STRICT""",
    "CREATE INDEX episodes_by_period "
    "ON episodes (period_kind, period_first_day)",
    "CREATE INDEX episodes_by_start ON episodes (start_instant)",
    "CREATE INDEX episodes_by_event ON episodes (event)",
    "CREATE INDEX episodes_by_task ON episodes (task)",

    """CREATE TABLE episode_entities (
        episode INTEGER NOT NULL REFERENCES episodes (id),
        entity INTEGER NOT NULL REFERENCES entities (id),
        PRIMARY KEY (episode, entity)
    ) STRICT, WITHOUT ROWID""",
    "CREATE INDEX episode_entities_by_entity "
    "ON episode_entities (entity, episode)",

    # Episodes that changed an entity or a relationship. Its range and its
    # period are an episode's, fixed when it is written.
    f"""CREATE TABLE events (
        id INTEGER PRIMARY KEY,
        {_range_columns('events')},
        text TEXT NOT NULL CONSTRAINT events_text
            CHECK ({_not_blank('text')}),
        replaces INTEGER REFERENCES events (id),
        replaced_by INTEGER REFERENCES events (id),
        task INTEGER NOT NULL REFERENCES tasks (id),
        {_range_constraints('events')}
    ) STRICT""",
    "CREATE INDEX events_by_period "
    "ON events (period_kind, period_first_day)",
    "CREATE INDEX events_by_start ON events (start_instant)",
    "CREATE INDEX events_by_task ON events (task)",

    # An event changed the profile of exactly one entity or relationship.
    """CREATE TABLE event_changes (
        id INTEGER PRIMARY KEY,
        event INTEGER NOT NULL REFERENCES events (id),
        entity INTEGER REFERENCES entities (id),
        relationship INTEGER REFERENCES relationships (id),
        CONSTRAINT event_changes_one_owner
            CHECK ((entity IS NULL) <> (relationship IS NULL))
    ) STRICT""",
    "CREATE INDEX event_changes_by_event ON event_changes (event)",
    "CREATE UNIQUE INDEX event_changes_by_entity "
    "ON event_changes (entity, event) WHERE entity IS NOT NULL",
    "CREATE UNIQUE INDEX event_changes_by_relationship "
    "ON event_changes (relationship, event) WHERE relationship IS NOT NULL",

    # A profile as it stood before a change: when the change was made, the
    # last event it took in, NULL when it was made with no event, and the
    # task that wrote the text it holds.
    f"""CREATE TABLE profile_history (
        id INTEGER PRIMARY KEY,
        entity INTEGER REFERENCES entities (id),
        relationship INTEGER REFERENCES relationships (id),
        time TEXT NOT NULL CONSTRAINT profile_history_time
            CHECK {_time('time')},
        text TEXT NOT NULL,
        event INTEGER REFERENCES events (id),
        task INTEGER REFERENCES tasks (id),
        CONSTRAINT profile_history_one_owner
            CHECK ((entity IS NULL) <> (relationship IS NULL))
    ) STRICT""",
    "CREATE INDEX profile_history_by_entity "
    "ON profile_history (entity, id) WHERE entity IS NOT NULL",
    "CREATE INDEX profile_history_by_relationship "
    "ON profile_history (relationship, id) WHERE relationship IS NOT NULL",

    # What was told of one entity on two or more days of one week, as a
    # line of text, kept under the week's Monday. Its episodes are written
    # just before it, in the same operation, so that its insertion finds
    # them and no episode joins it later; its reference to the pattern is
    # checked when the transaction commits. Nothing of it changes but its
    # mark, set once, which names the task that found its week's patterns
    # again.
    f"""CREATE TABLE patterns (
        id INTEGER PRIMARY KEY,
        entity INTEGER NOT NULL REFERENCES entities (id),
        week TEXT NOT NULL CONSTRAINT patterns_week
            CHECK ({_date('week')} AND strftime('%w', week) = '1'),
        text TEXT NOT NULL CONSTRAINT patterns_text
            CHECK ({_not_blank('text')}),
        written TEXT NOT NULL CONSTRAINT patterns_written
            CHECK {_time('written')},
        task INTEGER NOT NULL REFERENCES tasks (id),
        replaced_by INTEGER REFERENCES tasks (id),
        CONSTRAINT patterns_replaced_later
            CHECK (replaced_by IS NULL OR replaced_by > task)
    ) STRICT""",
    "CREATE INDEX patterns_by_week ON patterns (week, entity)",
    "CREATE INDEX patterns_by_entity ON patterns (entity, week)",

    """CREATE TABLE pattern_episodes (
        pattern INTEGER NOT NULL
            REFERENCES patterns (id) DEFERRABLE INITIALLY DEFERRED,
        episode INTEGER NOT NULL REFERENCES episodes (id),
        PRIMARY KEY (pattern, episode)
    ) STRICT, WITHOUT ROWID""",

    # A week is kept under its Monday, a month under the first Monday in
    # it, and a year under the first Monday of its January.
    f"""CREATE TABLE summaries (
        id INTEGER PRIMARY KEY,
        kind TEXT NOT NULL CONSTRAINT summaries_kind
            CHECK (kind IN ('day', 'week', 'month', 'year')),
        first_day TEXT NOT NULL CONSTRAINT summaries_first_day
            CHECK {_date('first_day')},
        text TEXT NOT NULL,
        stale INTEGER NOT NULL DEFAULT 0 CONSTRAINT summaries_stale
            CHECK (stale IN (0, 1)),
        written TEXT NOT NULL CONSTRAINT summaries_written
            CHECK {_time('written')},
        task INTEGER NOT NULL REFERENCES tasks (id),
        CONSTRAINT summaries_period_start CHECK {_PERIOD_START.format(
            kind='kind', first_day='first_day')},
        UNIQUE (kind, first_day)
    ) STRICT""",
    "CREATE INDEX summaries_stale ON summaries (kind) WHERE stale = 1",

    # One part of a session's starting context, in its position.
    f"""CREATE TABLE contexts (
        id INTEGER PRIMARY KEY,
        session TEXT NOT NULL CONSTRAINT contexts_session
            CHECK (length(session) BETWEEN 1 AND 200),
        position INTEGER NOT NULL CONSTRAINT contexts_position
            CHECK (position BETWEEN 1 AND 7),
        name TEXT NOT NULL CONSTRAINT contexts_name CHECK (name <> ''),
        part_group TEXT NOT NULL CONSTRAINT contexts_group
            CHECK (part_group IN ('stable', 'changing')),
        text TEXT NOT NULL CONSTRAINT contexts_text CHECK (text <> ''),
        built TEXT NOT NULL CONSTRAINT contexts_built CHECK {_time('built')},
        UNIQUE (session, position)
    ) STRICT""",
)


# The rules of the record. Messages, episodes and events are never
# deleted, and a message never changes. After insertion an episode takes
# only its event, its replaces and its replaced_by, each once, and an event
# only its replaced_by; a row is marked replaced only by the row that
# replaces it, which is newer, and a replaced row is not replaced again
# and takes no new link.
_TRIGGERS = (
    f"""CREATE TRIGGER messages_not_changed BEFORE UPDATE ON messages
    BEGIN {_refuse('messages_not_changed')}; END""",
    f"""CREATE TRIGGER messages_not_deleted BEFORE DELETE ON messages
    BEGIN {_refuse('messages_not_deleted')}; END""",
    f"""CREATE TRIGGER messages_session_open BEFORE INSERT ON messages
    WHEN EXISTS (SELECT 1 FROM consolidations WHERE session = NEW.session)
    BEGIN {_refuse('messages_session_open')}; END""",

    f"""CREATE TRIGGER consolidations_checked BEFORE INSERT ON consolidations
    WHEN NOT EXISTS (SELECT 1 FROM messages WHERE session = NEW.session)
    BEGIN {_refuse('consolidations_need_a_message')}; END""",
    f"""CREATE TRIGGER consolidations_not_changed
    BEFORE UPDATE ON consolidations
    BEGIN {_refuse('consolidations_not_changed')}; END""",
    f"""CREATE TRIGGER consolidations_not_deleted
    BEFORE DELETE ON consolidations
    BEGIN {_refuse('consolidations_not_deleted')}; END""",

    f"""CREATE TRIGGER tasks_checked BEFORE INSERT ON tasks
    WHEN NEW.parent IS NOT NULL AND NEW.consolidation IS NOT (
        SELECT consolidation FROM tasks WHERE id = NEW.parent)
    BEGIN {_refuse('tasks_in_parents_consolidation')}; END""",
    f"""CREATE TRIGGER tasks_fixed
    BEFORE UPDATE OF id, kind, input, parent, consolidation, created ON tasks
    BEGIN {_refuse('tasks_fixed')}; END""",
    # A task is kept as the provenance of what it wrote, and a replacement,
    # which deletes the task it conflicts with, would rewrite its fixed
    # fields.
    f"""CREATE TRIGGER tasks_not_deleted BEFORE DELETE ON tasks
    BEGIN {_refuse('tasks_not_deleted')}; END""",

    # An entity and a relationship are kept, as is the task that made each
    # and a relationship's pair; a replacement, which deletes the row it
    # conflicts with, is refused with them.
    f"""CREATE TRIGGER entities_not_deleted BEFORE DELETE ON entities
    BEGIN {_refuse('entities_not_deleted')}; END""",
    f"""CREATE TRIGGER entities_fixed BEFORE UPDATE OF id, task ON entities
    BEGIN {_refuse('entities_fixed')}; END""",
    f"""CREATE TRIGGER relationships_not_deleted
    BEFORE DELETE ON relationships
    BEGIN {_refuse('relationships_not_deleted')}; END""",
    f"""CREATE TRIGGER relationships_fixed
    BEFORE UPDATE OF id, entity_a, entity_b, task ON relationships
    BEGIN {_refuse('relationships_fixed')}; END""",

    f"""CREATE TRIGGER settings_kept BEFORE DELETE ON settings
    BEGIN {_refuse('settings_kept')}; END""",
    # Every stored day follows from the hour, and a running task may have
    # been told the hour in its prompt.
    f"""CREATE TRIGGER settings_day_start_kept
    BEFORE UPDATE OF day_start_hour ON settings
    WHEN NEW.day_start_hour IS NOT OLD.day_start_hour AND (
        EXISTS (SELECT 1 FROM episodes) OR EXISTS (SELECT 1 FROM events)
        OR EXISTS (SELECT 1 FROM summaries)
        OR EXISTS (SELECT 1 FROM tasks WHERE state = 'running'))
    BEGIN {_refuse('settings_day_start_kept')}; END""",

    f"""CREATE TRIGGER episodes_checked BEFORE INSERT ON episodes
    BEGIN
        {_refuse('episodes_new_not_replaced')}
        WHERE NEW.replaced_by IS NOT NULL;
        {_refuse('episodes_event_live')}
        WHERE (SELECT replaced_by FROM events WHERE id = NEW.event)
            IS NOT NULL;
        {_range_checked('episodes')}
        {_refuse('episodes_start_by_message')}
        WHERE {_time('NEW.starts')} AND {instant_of('NEW.starts')}
            > (SELECT instant FROM messages WHERE id = NEW.message);
    END""",
    f"""CREATE TRIGGER episodes_not_deleted BEFORE DELETE ON episodes
    BEGIN {_refuse('episodes_not_deleted')}; END""",
    f"""CREATE TRIGGER episodes_fixed
    BEFORE UPDATE OF id, starts, ends, period_kind, period_first_day,
        sentence, kind, message, task
    ON episodes
    BEGIN {_refuse('episodes_fixed')}; END""",
    f"""CREATE TRIGGER episodes_event_once BEFORE UPDATE OF event ON episodes
    WHEN OLD.event IS NOT NULL
    BEGIN {_refuse('episodes_event_once')}; END""",
    f"""CREATE TRIGGER episodes_replaced_take_no_event
    BEFORE UPDATE OF event ON episodes
    WHEN NEW.event IS NOT NULL AND OLD.replaced_by IS NOT NULL
    BEGIN {_refuse('episodes_replaced_take_no_event')}; END""",
    f"""CREATE TRIGGER episodes_replaces_once
    BEFORE UPDATE OF replaces ON episodes WHEN OLD.replaces IS NOT NULL
    BEGIN {_refuse('episodes_replaces_once')}; END""",
    f"""CREATE TRIGGER episodes_replaced_take_no_replaces
    BEFORE UPDATE OF replaces ON episodes
    WHEN NEW.replaces IS NOT NULL AND OLD.replaced_by IS NOT NULL
    BEGIN {_refuse('episodes_replaced_take_no_replaces')}; END""",
    f"""CREATE TRIGGER episodes_replaced_once
    BEFORE UPDATE OF replaced_by ON episodes
    WHEN OLD.replaced_by IS NOT NULL
    BEGIN {_refuse('episodes_replaced_once')}; END""",
    f"""CREATE TRIGGER episodes_replaced_by_replacement
    BEFORE UPDATE OF replaced_by ON episodes
    WHEN NEW.replaced_by IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM episodes
        WHERE id = NEW.replaced_by AND replaces = OLD.id)
    BEGIN {_refuse('episodes_replaced_by_replacement')}; END""",
    f"""CREATE TRIGGER episodes_replace_on_insert AFTER INSERT ON episodes
    WHEN NEW.replaces IS NOT NULL
    BEGIN
        {_refuse('episodes_replace_older')} WHERE NEW.replaces >= NEW.id;
        UPDATE episodes SET replaced_by = NEW.id WHERE id = NEW.replaces;
    END""",
    f"""CREATE TRIGGER episodes_replace_on_update
    AFTER UPDATE OF replaces ON episodes WHEN NEW.replaces IS NOT NULL
    BEGIN
        {_refuse('episodes_replace_older')} WHERE NEW.replaces >= NEW.id;
        UPDATE episodes SET replaced_by = NEW.id WHERE id = NEW.replaces;
    END""",

    f"""CREATE TRIGGER episode_entities_live BEFORE INSERT ON episode_entities
    WHEN (SELECT replaced_by FROM episodes WHERE id = NEW.episode) IS NOT NULL
    BEGIN {_refuse('episode_entities_live')}; END""",
    f"""CREATE TRIGGER episode_entities_not_changed
    BEFORE UPDATE ON episode_entities
    BEGIN {_refuse('episode_entities_not_changed')}; END""",
    f"""CREATE TRIGGER episode_entities_not_deleted
    BEFORE DELETE ON episode_entities
    BEGIN {_refuse('episode_entities_not_deleted')}; END""",

    f"""CREATE TRIGGER events_checked BEFORE INSERT ON events
    BEGIN
        {_refuse('events_new_not_replaced')}
        WHERE NEW.replaced_by IS NOT NULL;
        {_range_checked('events')}
    END""",
    f"""CREATE TRIGGER events_not_deleted BEFORE DELETE ON events
    BEGIN {_refuse('events_not_deleted')}; END""",
    f"""CREATE TRIGGER events_fixed
    BEFORE UPDATE OF id, starts, ends, period_kind, period_first_day, text,
        replaces, task
    ON events
    BEGIN {_refuse('events_fixed')}; END""",
    f"""CREATE TRIGGER events_replaced_once
    BEFORE UPDATE OF replaced_by ON events WHEN OLD.replaced_by IS NOT NULL
    BEGIN {_refuse('events_replaced_once')}; END""",
    f"""CREATE TRIGGER events_replaced_by_replacement
    BEFORE UPDATE OF replaced_by ON events
    WHEN NEW.replaced_by IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM events WHERE id = NEW.replaced_by AND replaces = OLD.id)
    BEGIN {_refuse('events_replaced_by_replacement')}; END""",
    f"""CREATE TRIGGER events_replace_on_insert AFTER INSERT ON events
    WHEN NEW.replaces IS NOT NULL
    BEGIN
        {_refuse('events_replace_older')} WHERE NEW.replaces >= NEW.id;
        UPDATE events SET replaced_by = NEW.id WHERE id = NEW.replaces;
    END""",

    # A replaced event takes no new episode, as it takes no new change; an
    # episode written with its event is checked as it is inserted.
    f"""CREATE TRIGGER episodes_event_live BEFORE UPDATE OF event ON episodes
    WHEN (SELECT replaced_by FROM events WHERE id = NEW.event) IS NOT NULL
    BEGIN {_refuse('episodes_event_live')}; END""",
    f"""CREATE TRIGGER event_changes_live BEFORE INSERT ON event_changes
    WHEN (SELECT replaced_by FROM events WHERE id = NEW.event) IS NOT NULL
    BEGIN {_refuse('event_changes_live')}; END""",
    f"""CREATE TRIGGER event_changes_not_changed BEFORE UPDATE ON event_changes
    BEGIN {_refuse('event_changes_not_changed')}; END""",
    f"""CREATE TRIGGER event_changes_not_deleted BEFORE DELETE ON event_changes
    BEGIN {_refuse('event_changes_not_deleted')}; END""",

    # A pattern finds the episodes written for it, each live, when it is
    # inserted: they start in its week, by the day each one's range starts
    # in, and on two days or more.
    f"""CREATE TRIGGER pattern_episodes_checked
    BEFORE INSERT ON pattern_episodes
    BEGIN
        {_refuse('pattern_episodes_with_pattern')}
        WHERE EXISTS (SELECT 1 FROM patterns WHERE id = NEW.pattern);
        {_refuse('pattern_episodes_live')}
        WHERE (SELECT replaced_by FROM episodes WHERE id = NEW.episode)
            IS NOT NULL;
    END""",
    f"""CREATE TRIGGER pattern_episodes_not_changed
    BEFORE UPDATE ON pattern_episodes
    BEGIN {_refuse('pattern_episodes_not_changed')}; END""",
    f"""CREATE TRIGGER pattern_episodes_not_deleted
    BEFORE DELETE ON pattern_episodes
    BEGIN {_refuse('pattern_episodes_not_deleted')}; END""",
    f"""CREATE TRIGGER patterns_checked BEFORE INSERT ON patterns
    BEGIN
        {_refuse('patterns_new_not_replaced')}
        WHERE NEW.replaced_by IS NOT NULL;
        {_refuse('patterns_in_its_week')}
        WHERE {_date('NEW.week')} AND strftime('%w', NEW.week) = '1'
          AND EXISTS (
            SELECT 1 FROM pattern_episodes
            JOIN episodes ON episodes.id = pattern_episodes.episode
            WHERE pattern_episodes.pattern = NEW.id
              AND {_day_of('episodes.starts')} NOT BETWEEN NEW.week
                  AND date(NEW.week, '+6 days'));
        {_refuse('patterns_two_days')}
        WHERE (SELECT count(DISTINCT {_day_of('episodes.starts')})
               FROM pattern_episodes
               JOIN episodes ON episodes.id = pattern_episodes.episode
               WHERE pattern_episodes.pattern = NEW.id) < 2;
    END""",
    f"""CREATE TRIGGER patterns_not_deleted BEFORE DELETE ON patterns
    BEGIN {_refuse('patterns_not_deleted')}; END""",
    f"""CREATE TRIGGER patterns_fixed
    BEFORE UPDATE OF id, entity, week, text, written, task ON patterns
    BEGIN {_refuse('patterns_fixed')}; END""",
    f"""CREATE TRIGGER patterns_replaced_once
    BEFORE UPDATE OF replaced_by ON patterns
    WHEN OLD.replaced_by IS NOT NULL
    BEGIN {_refuse('patterns_replaced_once')}; END""",

    f"""CREATE TRIGGER contexts_not_changed BEFORE UPDATE ON contexts
    BEGIN {_refuse('contexts_not_changed')}; END""",
    f"""CREATE TRIGGER contexts_not_deleted BEFORE DELETE ON contexts
    BEGIN {_refuse('contexts_not_deleted')}; END""",
)


# English stemming, so that "ran" and "running" meet "run", over Unicode
# words, with accents folded, so that "cafe" finds "café".
_TOKENIZE = "tokenize = 'porter unicode61 remove_diacritics 2'"


def _full_text(table, columns, changing):
    """An FTS5 index over columns of table that reads the table's own rows
    by id and keeps no copy of the text, and the triggers that keep it in
    step: on insertion alone for a table whose indexed text never changes,
    and on change and deletion too for one whose text does."""
    index = f"{table}_fts"
    listed = ", ".join(columns)
    new = ", ".join(f"NEW.{column}" for column in columns)
    old = ", ".join(f"OLD.{column}" for column in columns)
    statements = [
        f"""CREATE VIRTUAL TABLE {index} USING fts5 (
            {listed}, content = '{table}', content_rowid = 'id',
            {_TOKENIZE})""",
        f"""CREATE TRIGGER {index}_insert AFTER INSERT ON {table}
        BEGIN
            INSERT INTO {index} (rowid, {listed}) VALUES (NEW.id, {new});
        END""",
    ]
    if changing:
        statements += [
            f"""CREATE TRIGGER {index}_update
            AFTER UPDATE OF id, {listed} ON {table}
            BEGIN
                INSERT INTO {index} ({index}, rowid, {listed})
                VALUES ('delete', OLD.id, {old});
                INSERT INTO {index} (rowid, {listed}) VALUES (NEW.id, {new});
            END""",
            f"""CREATE TRIGGER {index}_delete AFTER DELETE ON {table}
            BEGIN
                INSERT INTO {index} ({index}, rowid, {listed})
                VALUES ('delete', OLD.id, {old});
            END""",
        ]
    return tuple(statements)


_SEARCH = (
    _full_text("episodes", ("sentence",), changing=False)
    + _full_text("events", ("text",), changing=False)
    + _full_text("entities", ("name", "aliases", "index_line", "profile"),
                 changing=True)
    + _full_text("relationships", ("index_line", "profile"), changing=True)
)

# A file that belongs to one message: sent, by the user, or presented, by
# the agent. Each is written unattached, a presented one with its turn, the
# conversation ID of the user's message being answered, and is attached
# once, to its message at its position, from 1, in that message's own
# transaction; its path is where its bytes lie, which the memory never
# reads. Nothing of a row changes but its message and its position, set
# together and once; an attached row is kept with its message, and an
# unattached one may be removed. A sent attachment attaches to the user's
# message and a presented one to the agent's, and none to a message whose
# session's consolidation has begun, as no message joins that session.
_ATTACHMENTS = (
    f"""CREATE TABLE attachments (
        id TEXT NOT NULL PRIMARY KEY CONSTRAINT attachments_id
            CHECK (length(id) BETWEEN 1 AND 200),
        direction TEXT NOT NULL CONSTRAINT attachments_direction
            CHECK (direction IN ('sent', 'presented')),
        turn TEXT,
        message INTEGER REFERENCES messages (id),
        position INTEGER,
        path TEXT NOT NULL CONSTRAINT attachments_path
            CHECK (path <> '' AND instr(path, char(0)) = 0),
        name TEXT NOT NULL CONSTRAINT attachments_name
            CHECK (length(name) BETWEEN 1 AND 255
                   AND {_plain('name', _SEPARATORS)}),
        media_type TEXT NOT NULL CONSTRAINT attachments_media_type
            CHECK (length(media_type) BETWEEN 1 AND 255
                   AND {_plain('media_type')}),
        bytes INTEGER NOT NULL CONSTRAINT attachments_bytes
            CHECK (bytes >= 0),
        width INTEGER,
        height INTEGER,
        time TEXT NOT NULL CONSTRAINT attachments_time CHECK {_time('time')},
        CONSTRAINT attachments_turn CHECK (
            (direction = 'presented') = (turn IS NOT NULL)
            AND (turn IS NULL OR length(turn) BETWEEN 1 AND 200)),
        CONSTRAINT attachments_position CHECK (
            (message IS NULL) = (position IS NULL)
            AND (position IS NULL OR position >= 1)),
        CONSTRAINT attachments_pixels CHECK (
            (width IS NULL) = (height IS NULL)
            AND (width IS NULL OR (width >= 1 AND height >= 1)))
    ) STRICT""",
    # A message's attachments, in their order, which a page of messages
    # reads with them.
    "CREATE UNIQUE INDEX attachments_by_message ON attachments "
    "(message, position) WHERE message IS NOT NULL",
    # The attachments that wait for their message, few beside all there
    # have been: a turn's, which its reply names, and the old, which are
    # forgotten.
    "CREATE INDEX attachments_unattached ON attachments (turn) "
    "WHERE message IS NULL",
    f"""CREATE TRIGGER attachments_attached_once BEFORE INSERT ON attachments
    WHEN NEW.message IS NOT NULL
    BEGIN {_refuse('attachments_attached_once')}; END""",
    f"""CREATE TRIGGER attachments_attached
    BEFORE UPDATE OF message, position ON attachments
    BEGIN
        {_refuse('attachments_attached_once')}
        WHERE OLD.message IS NOT NULL;
        {_refuse('attachments_sender')}
        WHERE (SELECT sender FROM messages WHERE id = NEW.message)
            <> CASE NEW.direction WHEN 'sent' THEN 'user' ELSE 'agent' END;
        {_refuse('attachments_session_open')}
        WHERE EXISTS (SELECT 1 FROM consolidations WHERE session = (
            SELECT session FROM messages WHERE id = NEW.message));
    END""",
    f"""CREATE TRIGGER attachments_fixed
    BEFORE UPDATE OF id, direction, turn, path, name, media_type, bytes,
        width, height, time
    ON attachments
    BEGIN {_refuse('attachments_fixed')}; END""",
    f"""CREATE TRIGGER attachments_not_deleted BEFORE DELETE ON attachments
    WHEN OLD.message IS NOT NULL
    BEGIN {_refuse('attachments_not_deleted')}; END""",
)

STATEMENTS = _TABLES + _TRIGGERS + _SEARCH + _ATTACHMENTS

# The versions a file may be upgraded from, each with the statements that
# bring it to the next; each statement only adds, so that nothing a file
# holds is changed. Version 3 gains who requested each consolidation,
# unknown for those it holds, and version 4 the attachments, of which it
# holds none.
UPGRADES = {3: (f"ALTER TABLE consolidations ADD COLUMN {_REQUESTED_BY}",),
            4: _ATTACHMENTS}


def check(connection) -> bool:
    """Whether the file is empty and must be built, reading only. A file
    that carries this schema's application_id at its version opens, and
    so does one at a version UPGRADES names, which upgrade then brings to
    this version; an empty one, at version 0 with no application_id and
    nothing in it, is to be built; any other is refused with
    SchemaVersionError, and is left as it was."""
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    application_id = connection.execute(
        "PRAGMA application_id").fetchone()[0]
    if version == 0 and application_id == 0:
        objects = connection.execute(
            "SELECT count(*) FROM sqlite_master").fetchone()[0]
        if not objects:
            return True
    if application_id != APPLICATION_ID:
        raise SchemaVersionError("this database is not this Mind Palace's")
    if version != VERSION and version not in UPGRADES:
        *earlier, last = sorted(UPGRADES)
        upgraded = (f"versions {', '.join(map(str, earlier))} and {last}"
                    if earlier else f"version {last}")
        raise SchemaVersionError(
            f"this database is at schema version {version}, and this Mind "
            f"Palace opens version {VERSION} alone, and upgrades {upgraded} "
            "to it")
    return False


def build(connection):
    """Builds this version in an empty file, in one transaction, so that a
    build that fails leaves the file empty. The file is read again under
    the write lock, since another process may have built it since."""
    connection.execute("BEGIN IMMEDIATE")
    try:
        if check(connection):
            for statement in STATEMENTS:
                connection.execute(statement)
            connection.execute(f"PRAGMA application_id = {APPLICATION_ID}")
            connection.execute(f"PRAGMA user_version = {VERSION}")
        connection.execute("COMMIT")
    except BaseException:
        if connection.in_transaction:
            connection.execute("ROLLBACK")
        raise


def upgrade(connection, keep):
    """Brings a file at a version UPGRADES names to this version, one
    version at a time, in one transaction, so that an upgrade that fails
    leaves the file as it was. The file is read again under the write
    lock, since another process may have upgraded it since; a file at this
    version is left alone. keep is given the version the file is at, under
    the lock and before anything is changed, to keep a copy of it; when it
    raises, nothing is changed."""
    connection.execute("BEGIN IMMEDIATE")
    try:
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version in UPGRADES:
            keep(version)
        while version in UPGRADES:
            for statement in UPGRADES[version]:
                connection.execute(statement)
            version += 1
            connection.execute(f"PRAGMA user_version = {version}")
        connection.execute("COMMIT")
    except BaseException:
        if connection.in_transaction:
            connection.execute("ROLLBACK")
        raise


# The reasons of refused writes.

_CHECK = re.compile(r"CHECK constraint failed: (\w+)")
_UNIQUE_FAILED = re.compile(r"UNIQUE constraint failed: (.+)")
_NOT_NULL = re.compile(r"NOT NULL constraint failed: (\w+)\.(\w+)")
_TYPE = re.compile(r"cannot store (\w+) value in (\w+) column (\w+)\.(\w+)")
_FOREIGN_KEY = "FOREIGN KEY constraint failed"


def reason(message: str) -> str:
    """The reason of a refused write, from the database's message: the
    sentence of the rule it names, then the rule's name. A message names a
    rule and never a value, so neither does the reason."""
    if message in RULES or message in ADAPTER_RULES:
        return _said(message)
    found = _CHECK.fullmatch(message)
    if found and found[1] in RULES:
        return _said(found[1])
    found = _UNIQUE_FAILED.fullmatch(message)
    if found and found[1] in UNIQUES:
        return _said(UNIQUES[found[1]])
    if message == _FOREIGN_KEY:
        return _said("references_exist")
    found = _NOT_NULL.fullmatch(message)
    if found:
        table, column = found.groups()
        return f"a row of {table} gives its {column} ({table}_{column}_given)"
    found = _TYPE.fullmatch(message)
    if found:
        _, kind, table, column = found.groups()
        return (f"{table}.{column} holds a value of the type "
                f"{kind.lower()} ({table}_{column}_type)")
    return f"the database refused the write: {message}"


def _said(rule):
    sentence = RULES.get(rule) or ADAPTER_RULES[rule]
    return f"{sentence} ({rule})"


# The stored forms. A time is RFC 3339 text to the millisecond with its UTC
# offset, and a date ISO 8601 text. A task's JSON is its compact text with
# every character beyond ASCII escaped, so that any string is kept, a lone
# surrogate included; a list of texts, as an entity's other names, keeps
# its characters as written, so that the full-text index reads its words.


def stored_time(moment: datetime) -> str:
    if not isinstance(moment, datetime):
        raise TypeError("a time is a datetime")
    return moment.isoformat(timespec="milliseconds")


def read_time(text: str | None) -> datetime | None:
    return None if text is None else datetime.fromisoformat(text)


def stored_day(day: date) -> str:
    if not isinstance(day, date) or isinstance(day, datetime):
        raise TypeError("a day is a date")
    return day.isoformat()


def read_day(text: str) -> date:
    return date.fromisoformat(text)


def stored_json(value) -> str:
    return json.dumps(value, ensure_ascii=True, allow_nan=False,
                      separators=(",", ":"))


def read_json(text: str | None):
    return None if text is None else json.loads(text)


def stored_ids(ids) -> str:
    """A collection of ids as the JSON array json_each() reads, so that a
    statement takes any number of them in one parameter."""
    if isinstance(ids, (str, bytes)):
        raise TypeError("ids are a collection of ints")
    return stored_json([an_id(value) for value in ids])


def stored_texts(values) -> str:
    """A collection of texts as a JSON array, its characters as written:
    an entity's other names, or the states and kinds json_each() reads."""
    if isinstance(values, (str, bytes)):
        raise TypeError("a collection of strings is not a string")
    found = []
    for value in values:
        if not isinstance(value, str):
            raise TypeError("each value is a string")
        found.append(value)
    return json.dumps(found, ensure_ascii=False, separators=(",", ":"))


# The integers SQLite stores: an id beyond them names no row.
_INTEGERS = range(-2**63, 2**63)


def an_id(value) -> int | None:
    """An id as a statement takes it, to find a row by: an int, and never
    a bool or a text that SQLite would read as a number. An id beyond the
    integers SQLite stores names no row, and is given as None, which no
    row's id equals."""
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError("an id is an int")
    return value if value in _INTEGERS else None


def a_reference(value) -> int:
    """An id a row is written with to name another row: an int, as an_id
    takes it. One beyond the integers SQLite stores names no row, and is
    refused as any reference to no row is."""
    found = an_id(value)
    if found is None:
        raise WriteRefusedError(reason("references_exist"))
    return found


def an_optional_reference(value) -> int | None:
    return None if value is None else a_reference(value)


def a_limit(value) -> int:
    """A limit as LIMIT takes it, where a negative one would mean none: at
    most that many rows, so none for a limit below 1."""
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError("a limit is an int")
    return max(value, 0)
