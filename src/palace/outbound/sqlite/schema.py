"""The schema of memory.db: its tables, the rules the schema itself holds,
and its full-text indexes, from each version to the next.

The file is marked as this service's by its application_id, and its
user_version is the schema's version. STEPS has for each version the
statements that make it out of the version before, the first out of an empty
file. A new file takes every step and an older one those it lacks, so that
both end alike, and whatever it takes is one transaction. A step that a
release has had is never edited, and neither is the seventh, by which a memory
in use was made before one had it: what changes is a step of its own. A file
of a later version, or of another program, is refused as it is.

Version 1. messages is the session log, one row a message, in the order they
arrived:

  id           its number, one above the last
  key          the host's own ID of it, held once
  time         when it was said, in UTC, as 2026-12-07T10:15:00.000Z,
               which sorts as text
  utc_offset   the minutes that local time was ahead of UTC then
  sender       user or agent
  name         the sender's name as it was then
  text         its words
  attachments  a JSON list of {"name", "media_type"}

messages_text is its full-text index, which keeps no copy of the text, and
is written by a trigger in the transaction of the row.

Version 2. moment_versions and instructions_versions are the tables of
versions of the moments and of the instructions. A version is never changed
and never deleted, its number is one more than its record's last, and the
highest is the current one:

  moment       in the first alone, the number of the moment it is of
  version      its number
  made_at, made_offset
               when it was made, as time and utc_offset have it
  made_by      the tool that made it, or the command
  made_from    the version it was made from, of the same record: none for
               the first

A moment's version has what and note, the agent's words; kept_at and
kept_offset, when they were kept; and last_message, the newest message then.
A version of the instructions has text, the whole of them, and edits, the
JSON list of {"find", "replace"} that made it, empty for one that was
restored. moments is a view of the current version of each moment.

Every kind of record that is searched is a table or a view with id, and has
two full-text indexes, each named for it and each without a copy of the text:
_text holds the text as it is, and _characters the form characters.py gives
it, for what the first does not hold as it reads. A message and a moment have
time and utc_offset beside, by which a search bounds them, and an episode has
days of its own. A trigger writes both in the transaction of the row. The
second form is made by by_character, a function that the adapter gives each
of its connections: without it no row is written at all, so that none is in
one index and not in the other. It takes the bytes of a text, in UTF-8, since
the driver hands a function a text only as far as its first NUL. Of a moment,
what and note are its text, as two paragraphs, so that no word is found that
begins in the one and ends in the other. Its new version takes the place of
the one before in both.

characters_rules holds, in its one row, the rules that the second indexes were
made by, as characters.py numbers them. A file that has others, or none yet, is
opened once they are filled again out of the records, in the transaction of the
upgrade where there is one. So a change of those rules needs no step.

Version 3. The records that a run of the consolidation makes, the run itself,
and the people they are about. No row of them is changed or deleted, but for a
run's own while it works and those of set_aside.

entities has a person's number, and role for the two parties, user or agent,
of which there is one each. relationships has the two entities, the one of the
lower number first. entity_profile_versions and relationship_profile_versions
are the tables of versions of their profiles, with what a version has in
version 2, and:

  name, other_names
               of an entity alone, its name and a JSON list of its others
  line         who the entity is, or what the two are to each other
  facts, state, essence, for_each_other
               the parts in prose, the last of a relationship alone, each
               empty while nothing is known

entity_profiles is a view of the current version of each entity's. An entity
and a relationship are there only with the first version of their profile,
which each refers to as the transaction ends. Every name is one line, and only
a party's, which a host gives, may hold what else controls a text.

runs has one row a run, which changes while the run works, and one run works
at a time:

  id, task     its number, and its ID to the host, 32 hexadecimal digits
  state        working, completed or failed
  requested_by, requested_at, requested_offset
               who asked for it, and when, as the request says
  through, after
               the last message it takes in, and the one up to which it takes
               in none, where the request named one
  started_at, started_offset, ended_at, ended_offset
  provider, model
               what it was started with, model none for the provider's own
  last_model, usage
               the model its last call ran on, and the JSON object that the
               last call to report the account's usage told of it
  total        how many calls it is known to need
  unanswered   how many messages in a row, each asked about by itself, have
               come to no answer since a call was last answered
  answered     whether any call of it was answered
  function, at_message, at_part
               the step it is at: the function, the first of the messages that
               are given, and the part, from 1, of one that is read in parts
  count, counted_by
               how often that step has ended the service, or ended in a fault
               of the service's own, and the release that counted it
  failure, failure_message, failure_until, failure_until_offset
               its failure's kind, the sentence that says it, and when a limit
               ends, where that was told
  day_start_hour, day_start_set_by
               the hour a day started as it began, and what gave it

Once it has ended it is not changed, but that the count of a failed one is
cleared. steps has a row for each thing a run has stored: the function; the
first and the last of the messages it was given; of one that was read in parts
the part, from 1, and cut_by, the most tokens of a part that it was cut by, so
that a part is the same part whatever a segment may hold later; and answer, a
JSON value, which is the model's of a step that reads messages, and null where
they could not be read, and of any other what its function keeps. set_aside
has the messages that could not be, each with the part and cut_by, where it
was read in parts, the run that set it aside, how often the model answered
about it, which is not at all where each call came to no answer, the provider
and the model of the last such time, or of the first call, as the run has
them, and late, whether the last call about it came to no answer.

day_start holds, in its one row, the hour a day starts and what gave it, as it
was with the first episode, which is refused without it. Until that row is
there the hour is that of the settings, and from then on this one, whatever
they say.

episodes has an episode's run, its kind, whether it is lasting, who said it
and its text; first_message, the first of its messages in the log, by which
the episodes are in the order of the log, and whose time is the episode's;
day, the day it was said on; told_from and told_to, the time it tells of as it
was told; and told_first_day and told_last_day, the days of that time.
other_phrasings is reserved, and an empty list. Beside it:

  episode_messages  the messages it came from
  episode_entities  the entities it names, each with subject, whether the
                    episode is about it
  episode_mentions  the names of whatever else it names, the same way: place,
                    from 1, is the order they were given in, and alike what a
                    name has in common with every other that is one with it,
                    as ports/names.py says, so that an episode has it once

An episode is written whole. The rows beside it come first, and the episode's
own last, which is refused where they have no message or no subject, or more
than twelve names between them; from then on none is added. Its indexes have
two columns, text and mentions, the names with a divider between each two, so
that no word is found that begins in one name and ends in the next.
episode_texts is a view of what they hold.

The parties of the log that is there are made by the step itself, and by
former_names, a function that the adapter gives its connections too.

Version 4. An event is the join of two episodes or more that are one thing.
event_versions is the table of versions of the events, with what a version has
in version 2, and with text, what is now known of the thing, and told_from,
told_to, told_first_day and told_last_day, the time it tells of, as an episode
has them. event_episodes has a row for each episode of a version, and is the
one place where they are said: they are the version's sources. They are written
before the version, which is refused where they are fewer than two or where one
of them is in the current version of another event; from then on none is
added.

events is a view of the current version of each event, and joined of the
episodes that these hold, each with its event. An episode that is not in joined
is loose. No episode says so itself, since none changes when it is joined.
joined is asked by the episode alone, one at a time: the index
event_episodes_by_episode then answers it, in which the last version that an
episode was in stands first, so that it is found at once in an event of
hundreds of versions too. The episodes of an event are asked for by its number
and its version. The events have two indexes, as every kind that is searched.

moment_episodes has the episodes that a version of a moment belongs to, which a
run finds after the moment was kept. pending_requests has the episodes that ask
something of the agent for good, and that a run found in no instruction, with
waits, whether one is still to be settled, and closed_by, of one that is not,
the version of the instructions that closed it, or none where no edit did. A
row of it changes as it is settled, and none is deleted.

steps and runs gain call and at_call, the number, from 1, of one of several
calls of a function that may begin at one message, and none where there can be
but one. part is another thing, the part of a message that is read in parts. A
step that asks about moments alone is given no message, and has none. The
episodes gain two indexes, by the run that made them and by their day.

Version 5. episode_mentions gains what, a line that says what the thing is
where its episode gave it, and null where that gave nothing. What stands for a
name is the one that the last episode to give any gave, by the order of the
log, and is said nowhere: episode_mentions_said_to_be, an index of those rows
alone, finds it. The indexes of an episode hold what it gave in the column of
the names, each after its name and behind the same divider. An episode of
before gave nothing, and stands in them as it did.

Version 6. runs gains leaves_aside, whether the run asks no more about what a
run before it set aside, since three calls in a row came to no answer;
not_valid, how many of those that unanswered counts were so since the provider
took the request for one that is not valid; and waited, whether such a request
was waited for and made again, which is done once in a run. It loses answered
to functions_answered, which has for each run the functions of which the model
that it calls answered a call, and has none again once it calls another. When
a message that is set aside was last tried is said by the steps alone, by
their numbers, and steps_of_what_is_set_aside, an index of those that read
nothing, finds the last about one.

set_aside gains not_taken, whether nothing came of the message since the
provider took the request for one that is not valid, or since the model
declined. Of one that is there already nothing says why, and each that a model
answered about is taken for such a one.

refused_episodes has the episodes that wait to be decided about since their
batch was refused to the end, whichever run it was: batch, the first episode
of that batch, by which its episodes are together; the run that was last
refused it, how often it was by now, and the provider and the model that this
run called then; not_taken, as set_aside has it; and looked_through, whether
the batch was not taken, though it is by itself, for no one thing of what stood
beside it, each of which was looked at. refused_moments has a row of the same
kind, but for these two, for each version of a moment that was asked about by
itself, and refused_joins for each join whose event could not be written, by
the step that says it and its number among the joins there. A row of any is
changed as it is refused once more, and deleted once there is an answer. Those
that the steps of before tell of are taken over, each as one that was refused
once and was not taken, since no step said more.

episodes_left_out has the episodes for which something else was not taken that
they stood beside, though they are decided about, and events_left_out the
versions of events; each with the provider and the model that did not take it
last. It is left out for these alone.

moments_given has the versions of moments that a run was given to find their
episodes, and has done so with, whether it found any or not. It is the one
place that says so, and is asked by the moment, so that no step is read for
it. The step that brings it fills it from the steps that are there, which said
it before.

episode_mentions and episode_entities gain message, the first message of their
episode, by which an index has the mentions of a name, and those of a person,
in the order of the log. An episode is refused where one of them stands at
another. By episode_mentions_in_the_log the last episode to mention a name
before a message is found at once, however many do, and by
episode_mentions_said_to_be, which now has the same order and the words
themselves, what the last to say it said that the thing is. By
episode_entities_in_the_log, which takes the place of the index by the entity
alone, the last that names a person is.

Version 7. What a version of a profile was made from, whether it is out of
date, and what a profile has still to take in. sources has a row for each
record that a version says something by, and stale_marks one for each that has
changed under it since:

  entity, relationship
                 whose profile it is, one of the two
  version        the version of that profile
  event, event_version
                 the event, as this version of it has it
  episode        or the episode
  run, command   in stale_marks alone, which of the two raised the mark

Of either side one kind is set, which a trigger holds and no CHECK, since a
later version may bring others. A row of either is never changed and never
deleted: a mark is of one version, and the next has none but those that are
raised of it anew, for what has changed and it was not told of. What a profile
refused to take in marks it too, though it does not rest on that. What it rests
on are the sources of its current version and of each back along the line of
those that they were made from, and not those of a version that is no more on
it. sources_by_event and sources_by_episode find what rests on a record, and
sources_of_a_version and stale_marks_of_a_version what a version has.

pairs_named has the pair whose relationship decide said that an episode
changes, for each such episode, in the order in which they were said. The step
of decide says it no more. The step that brings the table fills it from those
that are there.

to_take_in has each event, and each episode that none holds, that lasts and
that a profile has still to take in; with what it was refused by last, as
refused_episodes has it, or with nothing while nobody has asked about it; and
with late, whether that was since no answer about it by itself came in time.
Whose profile that is is said nowhere, since the next version of an event may
move it. refused_profiles has a row of the same kind for a profile that was
marked, had nothing to take in, and could not be made again, by its one person
or its two. A row of either goes once there is an answer. The step that brings
to_take_in fills it with what the runs since the last that completed have
decided about, so that one which is gone on with has all of its own.

steps and runs gain entity and other, and at_entity and at_other, the one
person or the two whose profile a step is of, none for a step that is of no
profile. A relationship is named by its two, since it may not be there yet.
Such a step has no message, and its answer holds what the profile was told of
by the IDs of the records, those that were changed and those that were new; the
model's answer, or null where every one was refused; and whether it was asked
about again, and whether the profile was made again with nothing to take in.
runs gains left_stale, how many profiles were out of date as the run ended,
and 0 until then: those that were marked in their current version, and those
of two who had none yet and were refused what waits for them.

A part of a profile is paragraphs of one line each, with one empty line
between two, and holds nothing else that controls a text. A version that has
it otherwise is refused.

Version 8. entities gains name and other_names, as version 3 has the two, which
entity_profile_versions loses: whoever has a name has it in their own row, and
no version of a profile holds one. They are what of an entity may change, in
place. entity_profiles gives them beside the current version as it did. The
step takes them from there, so that what an earlier version was written under
is not kept, but that a party's messages say it of themselves."""

from collections.abc import Callable

from palace.outbound.sqlite import characters
from palace.outbound.sqlite.driver import Connection
from palace.ports.db import (
    OTHER_PROGRAM,
    OTHER_VERSION,
    StorageUnavailable,
)

# "PALC", in the header of every file of this service.
APPLICATION_ID = 0x50414C43

# English stemming over words in Unicode, with accents dropped. An index and
# whatever is compared with it are made with the same one.
TOKENIZE = "tokenize = 'porter unicode61 remove_diacritics 2'"

# An index that keeps no text and lets a row be replaced. A row is taken out
# by its number alone, whatever its text would be made into by then.
_ALONE = "content = '', contentless_delete = 1"

_VERSION_1 = (
    """CREATE TABLE messages (
        id INTEGER PRIMARY KEY,
        key TEXT NOT NULL UNIQUE,
        time TEXT NOT NULL CHECK (
            strftime('%Y-%m-%dT%H:%M:%fZ', time) IS time),
        utc_offset INTEGER NOT NULL CHECK (
            utc_offset BETWEEN -1439 AND 1439),
        sender TEXT NOT NULL CHECK (sender IN ('user', 'agent')),
        name TEXT NOT NULL CHECK (name <> ''),
        text TEXT NOT NULL,
        attachments TEXT NOT NULL CHECK (
            json_valid(attachments) AND json_type(attachments) = 'array'),
        CHECK (text <> '' OR json_array_length(attachments) > 0)
    ) STRICT""",
    # A REPLACE deletes the row in its way, which this trigger refuses too,
    # since the connection has recursive triggers on.
    """CREATE TRIGGER messages_not_deleted BEFORE DELETE ON messages
    BEGIN SELECT RAISE(ABORT, 'a message is never deleted'); END""",
    """CREATE TRIGGER messages_not_changed BEFORE UPDATE ON messages
    BEGIN SELECT RAISE(ABORT, 'a message is never changed'); END""",
    f"""CREATE VIRTUAL TABLE messages_text USING fts5 (
        text, content = 'messages', content_rowid = 'id', {TOKENIZE})""",
    """CREATE TRIGGER messages_indexed AFTER INSERT ON messages
    BEGIN INSERT INTO messages_text (rowid, text)
        VALUES (NEW.id, NEW.text); END""",
)

_VERSION_2 = (
    """CREATE TABLE moment_versions (
        moment INTEGER NOT NULL CHECK (moment > 0),
        version INTEGER NOT NULL,
        made_at TEXT NOT NULL CHECK (
            strftime('%Y-%m-%dT%H:%M:%fZ', made_at) IS made_at),
        made_offset INTEGER NOT NULL CHECK (
            made_offset BETWEEN -1439 AND 1439),
        made_by TEXT NOT NULL CHECK (made_by <> ''),
        made_from INTEGER CHECK (made_from < version),
        what TEXT NOT NULL CHECK (what <> ''),
        note TEXT NOT NULL CHECK (note <> ''),
        kept_at TEXT NOT NULL CHECK (
            strftime('%Y-%m-%dT%H:%M:%fZ', kept_at) IS kept_at),
        kept_offset INTEGER NOT NULL CHECK (
            kept_offset BETWEEN -1439 AND 1439),
        last_message INTEGER REFERENCES messages (id),
        PRIMARY KEY (moment, version),
        FOREIGN KEY (moment, made_from)
            REFERENCES moment_versions (moment, version),
        CHECK ((made_from IS NULL) = (version = 1))
    ) STRICT""",
    """CREATE TRIGGER moment_versions_not_deleted
    BEFORE DELETE ON moment_versions
    BEGIN SELECT RAISE(ABORT, 'a version is never deleted'); END""",
    """CREATE TRIGGER moment_versions_not_changed
    BEFORE UPDATE ON moment_versions
    BEGIN SELECT RAISE(ABORT, 'a version is never changed'); END""",
    """CREATE TRIGGER moment_versions_in_order
    BEFORE INSERT ON moment_versions
    WHEN NEW.version IS NOT (
        SELECT coalesce(max(version), 0) + 1 FROM moment_versions
        WHERE moment = NEW.moment)
    BEGIN SELECT RAISE(ABORT, 'a version is one more than the last'); END""",
    """CREATE VIEW moments AS
    SELECT moment AS id, version, what, note, kept_at AS time,
        kept_offset AS utc_offset, last_message
    FROM moment_versions
    WHERE version = (SELECT max(version) FROM moment_versions AS every
        WHERE every.moment = moment_versions.moment)""",
    f"""CREATE VIRTUAL TABLE moments_text USING fts5 (
        text, {_ALONE}, {TOKENIZE})""",
    f"""CREATE VIRTUAL TABLE moments_characters USING fts5 (
        text, {_ALONE}, {characters.TOKENIZE})""",
    """CREATE TRIGGER moments_indexed AFTER INSERT ON moment_versions BEGIN
        REPLACE INTO moments_text (rowid, text)
            VALUES (NEW.moment, NEW.what || char(10, 10) || NEW.note);
        REPLACE INTO moments_characters (rowid, text) VALUES (NEW.moment,
            by_character(CAST(NEW.what || char(10, 10) || NEW.note AS BLOB)));
    END""",
    """CREATE TABLE instructions_versions (
        version INTEGER PRIMARY KEY,
        made_at TEXT NOT NULL CHECK (
            strftime('%Y-%m-%dT%H:%M:%fZ', made_at) IS made_at),
        made_offset INTEGER NOT NULL CHECK (
            made_offset BETWEEN -1439 AND 1439),
        made_by TEXT NOT NULL CHECK (made_by <> ''),
        made_from INTEGER REFERENCES instructions_versions (version)
            CHECK (made_from < version),
        text TEXT NOT NULL,
        edits TEXT NOT NULL CHECK (
            json_valid(edits) AND json_type(edits) = 'array'),
        CHECK ((made_from IS NULL) = (version = 1))
    ) STRICT""",
    """CREATE TRIGGER instructions_versions_not_deleted
    BEFORE DELETE ON instructions_versions
    BEGIN SELECT RAISE(ABORT, 'a version is never deleted'); END""",
    """CREATE TRIGGER instructions_versions_not_changed
    BEFORE UPDATE ON instructions_versions
    BEGIN SELECT RAISE(ABORT, 'a version is never changed'); END""",
    """CREATE TRIGGER instructions_versions_in_order
    BEFORE INSERT ON instructions_versions
    WHEN NEW.version IS NOT (
        SELECT coalesce(max(version), 0) + 1 FROM instructions_versions)
    BEGIN SELECT RAISE(ABORT, 'a version is one more than the last'); END""",
    f"""CREATE VIRTUAL TABLE messages_characters USING fts5 (
        text, {_ALONE}, {characters.TOKENIZE})""",
    """CREATE TRIGGER messages_indexed_by_character AFTER INSERT ON messages
    BEGIN INSERT INTO messages_characters (rowid, text)
        VALUES (NEW.id, by_character(CAST(NEW.text AS BLOB))); END""",
    """CREATE TABLE characters_rules (
        one INTEGER PRIMARY KEY CHECK (one = 1),
        form INTEGER NOT NULL,
        unicode TEXT NOT NULL
    ) STRICT""",
)

# What the tables of version 3 say alike. A time as two columns hold it, the
# hour of a day, what gave it, and how a version was made.
_TIME = """{0} TEXT{2} CHECK (
            strftime('%Y-%m-%dT%H:%M:%fZ', {0}) IS {0}),
        {1} INTEGER{2} CHECK (
            {1} BETWEEN -1439 AND 1439)"""
_HOUR = """INTEGER NOT NULL CHECK (
            {0} BETWEEN 0 AND 23)"""
_SET_BY = "TEXT NOT NULL CHECK ({0} IN ('default', 'file', 'variable'))"
_MADE = f"""{_TIME.format('made_at', 'made_offset', ' NOT NULL')},
        made_by TEXT NOT NULL CHECK (made_by <> ''),
        made_from INTEGER CHECK (made_from < version)"""

# One line of a length: what holds no line break, whatever makes one, and one
# that holds no other character of control either, which JSON would write as
# six. length counts a text only as far as its first NUL.
_LINE = """
            {0} <> '' AND length({0}) <= {1}
            AND {0} NOT GLOB '*[' || char(10) || '-' || char(13) ||
                char(28) || '-' || char(30) || char(133, 8232, 8233) || ']*'"""
_PLAIN = """{0} NOT GLOB '*[' || char(1) || '-' || char(31) ||
                char(127) || '-' || char(159) || ']*'
            AND instr({0}, char(0)) = 0"""

# A day, and a time told of in one of its four forms, of a year there is.
_DAY = "TEXT{1} CHECK (date({0}) IS {0})"
_TOLD = """TEXT CHECK (
            length({0}) IN (4, 7, 10, 16) AND {0} >= '0001'
            AND strftime('%Y-%m-%dT%H:%M',
            {0} || substr('0001-01-01T00:00', length({0}) + 1)) IS
            {0} || substr('0001-01-01T00:00', length({0}) + 1))"""

# An episode's own rows are written before it, and are looked for by its
# number as the transaction ends.
_OF_AN_EPISODE = """episode INTEGER NOT NULL
            REFERENCES episodes (id) DEFERRABLE INITIALLY DEFERRED"""


def _unchanged(table: str, what: str) -> tuple[str, str]:
    """The triggers that refuse any change of a row of a table, and any
    deletion of one."""
    return (
        f"""CREATE TRIGGER {table}_not_deleted
    BEFORE DELETE ON {table}
    BEGIN SELECT RAISE(ABORT, '{what} is never deleted'); END""",
        f"""CREATE TRIGGER {table}_not_changed
    BEFORE UPDATE ON {table}
    BEGIN SELECT RAISE(ABORT, '{what} is never changed'); END""")


def _in_order(table: str, of: str) -> str:
    """The trigger that refuses a version out of its number."""
    return f"""CREATE TRIGGER {table}_in_order
    BEFORE INSERT ON {table}
    WHEN NEW.version IS NOT (
        SELECT coalesce(max(version), 0) + 1 FROM {table}
        WHERE {of} = NEW.{of})
    BEGIN SELECT RAISE(ABORT, 'a version is one more than the last'); END"""


_VERSION_3 = (
    """CREATE TABLE entities (
        id INTEGER PRIMARY KEY,
        role TEXT UNIQUE CHECK (role IN ('user', 'agent')),
        first_version INTEGER NOT NULL AS (1),
        FOREIGN KEY (id, first_version)
            REFERENCES entity_profile_versions (entity, version)
            DEFERRABLE INITIALLY DEFERRED
    ) STRICT""",
    *_unchanged("entities", "an entity"),
    f"""CREATE TABLE entity_profile_versions (
        entity INTEGER NOT NULL REFERENCES entities (id),
        version INTEGER NOT NULL,
        {_MADE},
        name TEXT NOT NULL CHECK ({_LINE.format('name', 200)}),
        other_names TEXT NOT NULL CHECK (
            json_valid(other_names) AND json_type(other_names) = 'array'),
        line TEXT NOT NULL CHECK ({_LINE.format('line', 200)}
            AND {_PLAIN.format('line')}),
        facts TEXT NOT NULL,
        state TEXT NOT NULL,
        essence TEXT NOT NULL,
        PRIMARY KEY (entity, version),
        FOREIGN KEY (entity, made_from)
            REFERENCES entity_profile_versions (entity, version),
        CHECK ((made_from IS NULL) = (version = 1))
    ) STRICT""",
    *_unchanged("entity_profile_versions", "a version"),
    _in_order("entity_profile_versions", "entity"),
    f"""CREATE TRIGGER entity_profile_versions_names
    BEFORE INSERT ON entity_profile_versions BEGIN
        SELECT RAISE(ABORT, 'a name is one line of 1 to 200 characters')
            FROM json_each(NEW.other_names) WHERE type <> 'text'
                OR NOT ({_LINE.format('value', 200)});
        SELECT RAISE(ABORT, 'a name holds no control character')
            FROM (SELECT NEW.name AS value UNION ALL
                SELECT value FROM json_each(NEW.other_names))
            WHERE NOT ({_PLAIN.format('value')}) AND NOT EXISTS (
                SELECT 1 FROM entities
                WHERE id = NEW.entity AND role IS NOT NULL);
    END""",
    """CREATE VIEW entity_profiles AS
    SELECT id, role, version, name, other_names, line, facts, state, essence
    FROM entities JOIN entity_profile_versions ON entity = id
    WHERE version = (SELECT max(version) FROM entity_profile_versions
        WHERE entity = id)""",
    """CREATE TABLE relationships (
        id INTEGER PRIMARY KEY,
        first INTEGER NOT NULL REFERENCES entities (id),
        second INTEGER NOT NULL REFERENCES entities (id),
        first_version INTEGER NOT NULL AS (1),
        UNIQUE (first, second),
        CHECK (first < second),
        FOREIGN KEY (id, first_version)
            REFERENCES relationship_profile_versions (relationship, version)
            DEFERRABLE INITIALLY DEFERRED
    ) STRICT""",
    *_unchanged("relationships", "a relationship"),
    f"""CREATE TABLE relationship_profile_versions (
        relationship INTEGER NOT NULL REFERENCES relationships (id),
        version INTEGER NOT NULL,
        {_MADE},
        line TEXT NOT NULL CHECK ({_LINE.format('line', 200)}
            AND {_PLAIN.format('line')}),
        facts TEXT NOT NULL,
        state TEXT NOT NULL,
        essence TEXT NOT NULL,
        for_each_other TEXT NOT NULL,
        PRIMARY KEY (relationship, version),
        FOREIGN KEY (relationship, made_from)
            REFERENCES relationship_profile_versions (relationship, version),
        CHECK ((made_from IS NULL) = (version = 1))
    ) STRICT""",
    *_unchanged("relationship_profile_versions", "a version"),
    _in_order("relationship_profile_versions", "relationship"),
    f"""CREATE TABLE runs (
        id INTEGER PRIMARY KEY,
        task TEXT NOT NULL UNIQUE CHECK (
            length(task) = 32 AND task NOT GLOB '*[^0-9a-f]*'),
        state TEXT NOT NULL CHECK (
            state IN ('working', 'completed', 'failed')),
        requested_by TEXT NOT NULL CHECK (
            requested_by IN ('user', 'share', 'clock', 'full')),
        {_TIME.format('requested_at', 'requested_offset', ' NOT NULL')},
        through INTEGER NOT NULL REFERENCES messages (id),
        after INTEGER REFERENCES messages (id) CHECK (after <= through),
        {_TIME.format('started_at', 'started_offset', ' NOT NULL')},
        {_TIME.format('ended_at', 'ended_offset', '')},
        provider TEXT NOT NULL CHECK (provider <> ''),
        model TEXT CHECK (model <> ''),
        last_model TEXT CHECK (last_model <> ''),
        usage TEXT CHECK (
            json_valid(usage) AND json_type(usage) = 'object'),
        total INTEGER NOT NULL DEFAULT 0 CHECK (total >= 0),
        unanswered INTEGER NOT NULL DEFAULT 0 CHECK (unanswered >= 0),
        answered INTEGER NOT NULL DEFAULT 0 CHECK (answered IN (0, 1)),
        function TEXT CHECK (function <> ''),
        at_message INTEGER REFERENCES messages (id),
        at_part INTEGER CHECK (at_part > 0),
        count INTEGER NOT NULL CHECK (count >= 0),
        counted_by TEXT NOT NULL CHECK (counted_by <> ''),
        failure TEXT CHECK (failure IN (
            'provider_unavailable', 'model_unavailable', 'provider_limited',
            'output_refused', 'settings_unreadable', 'storage_failed',
            'service_fault')),
        failure_message TEXT CHECK (failure_message <> ''),
        {_TIME.format('failure_until', 'failure_until_offset', '')},
        day_start_hour {_HOUR.format('day_start_hour')},
        day_start_set_by {_SET_BY.format('day_start_set_by')},
        CHECK (at_message IS NULL OR function IS NOT NULL),
        CHECK (at_part IS NULL OR at_message IS NOT NULL),
        CHECK ((state = 'working') = (ended_at IS NULL)),
        CHECK ((ended_at IS NULL) = (ended_offset IS NULL)),
        CHECK ((state = 'failed') = (failure IS NOT NULL)),
        CHECK ((failure IS NULL) = (failure_message IS NULL)),
        CHECK (failure IS NOT NULL OR failure_until IS NULL),
        CHECK ((failure_until IS NULL) = (failure_until_offset IS NULL))
    ) STRICT""",
    """CREATE UNIQUE INDEX runs_one_working ON runs (state)
    WHERE state = 'working'""",
    """CREATE TRIGGER runs_not_deleted BEFORE DELETE ON runs
    BEGIN SELECT RAISE(ABORT, 'a run is never deleted'); END""",
    """CREATE TRIGGER runs_not_changed_once_ended BEFORE UPDATE OF
        id, task, state, requested_by, requested_at, requested_offset,
        through, after, started_at, started_offset, ended_at, ended_offset,
        provider, model, last_model, usage, total, unanswered, answered,
        function, at_message, at_part, failure, failure_message, failure_until,
        failure_until_offset, day_start_hour, day_start_set_by
    ON runs WHEN OLD.state <> 'working'
    BEGIN SELECT RAISE(ABORT, 'a run that has ended is never changed'); END""",
    """CREATE TRIGGER runs_count_cleared BEFORE UPDATE OF count, counted_by
    ON runs WHEN OLD.state = 'completed'
        OR OLD.state = 'failed' AND NEW.count <> 0
    BEGIN SELECT RAISE(ABORT, 'the count of a failed run is only cleared');
    END""",
    """CREATE TABLE steps (
        id INTEGER PRIMARY KEY,
        run INTEGER NOT NULL REFERENCES runs (id),
        function TEXT NOT NULL CHECK (function <> ''),
        first_message INTEGER REFERENCES messages (id),
        last_message INTEGER REFERENCES messages (id),
        part INTEGER CHECK (part > 0),
        cut_by INTEGER CHECK (cut_by > 0),
        answer TEXT NOT NULL CHECK (json_valid(answer)),
        CHECK ((part IS NULL) = (cut_by IS NULL)),
        CHECK ((first_message IS NULL) = (last_message IS NULL)),
        CHECK (first_message <= last_message),
        CHECK (part IS NULL OR first_message IS NOT NULL
            AND first_message = last_message)
    ) STRICT""",
    "CREATE INDEX steps_of_a_run ON steps (run)",
    *_unchanged("steps", "a step"),
    """CREATE TABLE set_aside (
        message INTEGER NOT NULL REFERENCES messages (id),
        part INTEGER CHECK (part > 0),
        cut_by INTEGER CHECK (cut_by > 0),
        run INTEGER NOT NULL REFERENCES runs (id),
        tries INTEGER NOT NULL CHECK (tries >= 0),
        provider TEXT NOT NULL CHECK (provider <> ''),
        model TEXT CHECK (model <> ''),
        late INTEGER NOT NULL CHECK (late IN (0, 1)),
        CHECK (tries > 0 OR late),
        CHECK ((part IS NULL) = (cut_by IS NULL))
    ) STRICT""",
    """CREATE UNIQUE INDEX set_aside_once
    ON set_aside (message, ifnull(part, 0))""",
    f"""CREATE TABLE day_start (
        one INTEGER PRIMARY KEY CHECK (one = 1),
        hour {_HOUR.format('hour')},
        set_by {_SET_BY.format('set_by')}
    ) STRICT""",
    *_unchanged("day_start", "the hour kept"),
    f"""CREATE TABLE episodes (
        id INTEGER PRIMARY KEY,
        run INTEGER NOT NULL REFERENCES runs (id),
        first_message INTEGER NOT NULL REFERENCES messages (id),
        day {_DAY.format('day', ' NOT NULL')},
        kind TEXT NOT NULL CHECK (kind IN ('happened', 'said', 'asked')),
        lasting INTEGER NOT NULL CHECK (lasting IN (0, 1)),
        said_by TEXT NOT NULL CHECK (said_by IN ('user', 'agent')),
        text TEXT NOT NULL CHECK ({_LINE.format('text', 500)}
            AND {_PLAIN.format('text')}),
        other_phrasings TEXT NOT NULL DEFAULT '[]' CHECK (
            other_phrasings = '[]'),
        told_from {_TOLD.format('told_from')},
        told_to {_TOLD.format('told_to')},
        told_first_day {_DAY.format('told_first_day', '')},
        told_last_day {_DAY.format('told_last_day', '')},
        CHECK ((told_first_day IS NULL)
            = (told_from IS NULL AND told_to IS NULL)),
        CHECK ((told_first_day IS NULL) = (told_last_day IS NULL)),
        CHECK (told_first_day <= told_last_day)
    ) STRICT""",
    "CREATE INDEX episodes_in_the_log ON episodes (first_message, id)",
    *_unchanged("episodes", "an episode"),
    f"""CREATE TABLE episode_messages (
        {_OF_AN_EPISODE},
        message INTEGER NOT NULL REFERENCES messages (id),
        PRIMARY KEY (episode, message)
    ) STRICT, WITHOUT ROWID""",
    f"""CREATE TABLE episode_entities (
        {_OF_AN_EPISODE},
        entity INTEGER NOT NULL REFERENCES entities (id),
        subject INTEGER NOT NULL CHECK (subject IN (0, 1)),
        PRIMARY KEY (episode, entity)
    ) STRICT, WITHOUT ROWID""",
    """CREATE INDEX episode_entities_by_entity
    ON episode_entities (entity, episode)""",
    f"""CREATE TABLE episode_mentions (
        {_OF_AN_EPISODE},
        place INTEGER NOT NULL CHECK (place > 0),
        name TEXT NOT NULL CHECK ({_LINE.format('name', 200)}
            AND {_PLAIN.format('name')}),
        alike TEXT NOT NULL CHECK (alike <> ''),
        subject INTEGER NOT NULL CHECK (subject IN (0, 1)),
        PRIMARY KEY (episode, place)
    ) STRICT, WITHOUT ROWID""",
    """CREATE UNIQUE INDEX episode_mentions_by_name
    ON episode_mentions (alike, episode)""",
    *(statement for table in ("messages", "entities", "mentions")
      for statement in (
          *_unchanged(f"episode_{table}", "an episode"),
          f"""CREATE TRIGGER episode_{table}_before_it
    BEFORE INSERT ON episode_{table}
    WHEN EXISTS (SELECT 1 FROM episodes WHERE id = NEW.episode)
    BEGIN SELECT RAISE(ABORT, 'an episode is written whole'); END""")),
    """CREATE TRIGGER episodes_whole BEFORE INSERT ON episodes BEGIN
        SELECT RAISE(ABORT, 'an episode needs the hour a day starts')
            WHERE NOT EXISTS (SELECT 1 FROM day_start);
        SELECT RAISE(ABORT, 'an episode stands at the first of its messages')
            WHERE NEW.first_message IS NOT (SELECT min(message)
                FROM episode_messages WHERE episode = NEW.id);
        SELECT RAISE(ABORT, 'an episode is about something it names')
            WHERE NOT EXISTS (SELECT 1 FROM episode_entities
                    WHERE episode = NEW.id AND subject)
                AND NOT EXISTS (SELECT 1 FROM episode_mentions
                    WHERE episode = NEW.id AND subject);
        SELECT RAISE(ABORT, 'an episode names at most twelve')
            WHERE (SELECT count(*) FROM episode_entities
                    WHERE episode = NEW.id)
                + (SELECT count(*) FROM episode_mentions
                    WHERE episode = NEW.id) > 12;
    END""",
    f"""CREATE VIEW episode_texts AS
    SELECT id, text, (
        SELECT coalesce(group_concat(name, ' {characters.DIVIDER} '
            ORDER BY place), '')
        FROM episode_mentions WHERE episode = episodes.id) AS mentions
    FROM episodes""",
    f"""CREATE VIRTUAL TABLE episodes_text USING fts5 (
        text, mentions, content = 'episode_texts', content_rowid = 'id',
        {TOKENIZE})""",
    f"""CREATE VIRTUAL TABLE episodes_characters USING fts5 (
        text, mentions, {_ALONE},
        {characters.TOKENIZE})""",
    """CREATE TRIGGER episodes_indexed AFTER INSERT ON episodes BEGIN
        INSERT INTO episodes_text (rowid, text, mentions)
            SELECT id, text, mentions FROM episode_texts WHERE id = NEW.id;
        INSERT INTO episodes_characters (rowid, text, mentions)
            SELECT id, by_character(CAST(text AS BLOB)),
                by_character(CAST(mentions AS BLOB))
            FROM episode_texts WHERE id = NEW.id;
    END""",
    # The parties of the log that is there, in the order of their first
    # messages, as record_message makes them.
    """INSERT INTO entities (id, role)
    SELECT row_number() OVER (ORDER BY min(id)), sender
    FROM messages GROUP BY sender""",
    """INSERT INTO entity_profile_versions (entity, version, made_at,
        made_offset, made_by, name, other_names, line, facts, state, essence)
    SELECT id, 1, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'), (
            SELECT utc_offset FROM messages ORDER BY id DESC LIMIT 1),
        'upgrade', (
            SELECT name FROM messages WHERE sender = role
            ORDER BY id DESC LIMIT 1), (
            SELECT former_names(CAST(name AS BLOB) ORDER BY id)
            FROM messages WHERE sender = role),
        CASE role WHEN 'user' THEN 'The user.' ELSE 'The agent.' END,
        '', '', ''
    FROM entities""",
    """INSERT INTO relationships (id, first, second)
    SELECT 1, min(id), max(id) FROM entities HAVING count(*) = 2""",
    """INSERT INTO relationship_profile_versions (relationship, version,
        made_at, made_offset, made_by, line, facts, state, essence,
        for_each_other)
    SELECT relationships.id, 1, made_at, made_offset, made_by,
        'The user and the agent.', '', '', '', ''
    FROM relationships JOIN entity_profile_versions ON entity = first""",
)

_VERSION_4 = (
    f"""CREATE TABLE event_versions (
        event INTEGER NOT NULL CHECK (event > 0),
        version INTEGER NOT NULL,
        {_MADE},
        text TEXT NOT NULL CHECK ({_LINE.format('text', 1000)}
            AND {_PLAIN.format('text')}),
        told_from {_TOLD.format('told_from')},
        told_to {_TOLD.format('told_to')},
        told_first_day {_DAY.format('told_first_day', '')},
        told_last_day {_DAY.format('told_last_day', '')},
        PRIMARY KEY (event, version),
        FOREIGN KEY (event, made_from)
            REFERENCES event_versions (event, version),
        CHECK ((made_from IS NULL) = (version = 1)),
        CHECK ((told_first_day IS NULL)
            = (told_from IS NULL AND told_to IS NULL)),
        CHECK ((told_first_day IS NULL) = (told_last_day IS NULL)),
        CHECK (told_first_day <= told_last_day)
    ) STRICT""",
    *_unchanged("event_versions", "a version"),
    _in_order("event_versions", "event"),
    """CREATE TABLE event_episodes (
        event INTEGER NOT NULL,
        version INTEGER NOT NULL,
        episode INTEGER NOT NULL REFERENCES episodes (id),
        PRIMARY KEY (event, version, episode),
        FOREIGN KEY (event, version)
            REFERENCES event_versions (event, version)
            DEFERRABLE INITIALLY DEFERRED
    ) STRICT, WITHOUT ROWID""",
    """CREATE INDEX event_episodes_by_episode
    ON event_episodes (episode, version DESC, event)""",
    *_unchanged("event_episodes", "a version"),
    """CREATE TRIGGER event_episodes_before_it
    BEFORE INSERT ON event_episodes
    WHEN EXISTS (SELECT 1 FROM event_versions
        WHERE event = NEW.event AND version = NEW.version)
    BEGIN SELECT RAISE(ABORT, 'a version is written whole'); END""",
    """CREATE VIEW events AS
    SELECT event AS id, version, text, told_from, told_to, told_first_day,
        told_last_day
    FROM event_versions
    WHERE version = (SELECT max(version) FROM event_versions AS every
        WHERE every.event = event_versions.event)""",
    """CREATE VIEW joined AS
    SELECT episode, event FROM event_episodes
    WHERE version = (SELECT max(version) FROM event_versions
        WHERE event_versions.event = event_episodes.event)""",
    """CREATE TRIGGER event_versions_whole
    BEFORE INSERT ON event_versions BEGIN
        SELECT RAISE(ABORT, 'an event joins two episodes or more')
            WHERE (SELECT count(*) FROM event_episodes
                WHERE event = NEW.event AND version = NEW.version) < 2;
        SELECT RAISE(ABORT, 'an episode is in one event at most')
            WHERE EXISTS (SELECT 1 FROM event_episodes AS own
                WHERE own.event = NEW.event AND own.version = NEW.version
                    AND (SELECT event FROM joined
                        WHERE joined.episode = own.episode) <> NEW.event);
    END""",
    f"""CREATE VIRTUAL TABLE events_text USING fts5 (
        text, {_ALONE}, {TOKENIZE})""",
    f"""CREATE VIRTUAL TABLE events_characters USING fts5 (
        text, {_ALONE}, {characters.TOKENIZE})""",
    """CREATE TRIGGER events_indexed AFTER INSERT ON event_versions BEGIN
        REPLACE INTO events_text (rowid, text) VALUES (NEW.event, NEW.text);
        REPLACE INTO events_characters (rowid, text)
            VALUES (NEW.event, by_character(CAST(NEW.text AS BLOB)));
    END""",
    """CREATE TABLE moment_episodes (
        moment INTEGER NOT NULL,
        version INTEGER NOT NULL,
        episode INTEGER NOT NULL REFERENCES episodes (id),
        PRIMARY KEY (moment, version, episode),
        FOREIGN KEY (moment, version)
            REFERENCES moment_versions (moment, version)
    ) STRICT, WITHOUT ROWID""",
    *_unchanged("moment_episodes", "a link"),
    """CREATE TABLE pending_requests (
        episode INTEGER PRIMARY KEY REFERENCES episodes (id),
        waits INTEGER NOT NULL CHECK (waits IN (0, 1)),
        closed_by INTEGER REFERENCES instructions_versions (version),
        CHECK (closed_by IS NULL OR NOT waits)
    ) STRICT""",
    """CREATE INDEX pending_requests_waiting ON pending_requests (episode)
    WHERE waits""",
    """CREATE TRIGGER pending_requests_asked BEFORE INSERT ON pending_requests
    WHEN NOT EXISTS (SELECT 1 FROM episodes
        WHERE id = NEW.episode AND kind = 'asked' AND lasting)
    BEGIN SELECT RAISE(ABORT, 'a request is a lasting episode that asks');
    END""",
    """CREATE TRIGGER pending_requests_not_deleted
    BEFORE DELETE ON pending_requests
    BEGIN SELECT RAISE(ABORT, 'a request is never deleted'); END""",
    """ALTER TABLE steps ADD COLUMN call INTEGER CHECK (
            call IS NULL OR call > 0 AND first_message IS NOT NULL)""",
    """ALTER TABLE runs ADD COLUMN at_call INTEGER CHECK (
            at_call IS NULL OR at_call > 0 AND at_message IS NOT NULL)""",
    "DROP TRIGGER runs_not_changed_once_ended",
    """CREATE TRIGGER runs_not_changed_once_ended BEFORE UPDATE OF
        id, task, state, requested_by, requested_at, requested_offset,
        through, after, started_at, started_offset, ended_at, ended_offset,
        provider, model, last_model, usage, total, unanswered, answered,
        function, at_message, at_part, at_call, failure, failure_message,
        failure_until, failure_until_offset, day_start_hour, day_start_set_by
    ON runs WHEN OLD.state <> 'working'
    BEGIN SELECT RAISE(ABORT, 'a run that has ended is never changed'); END""",
    "CREATE INDEX episodes_of_a_run ON episodes (run, first_message, id)",
    "CREATE INDEX episodes_of_a_day ON episodes (day, first_message, id)",
)

_VERSION_5 = (
    f"""ALTER TABLE episode_mentions ADD COLUMN what TEXT CHECK (
            {_LINE.format('what', 100)}
            AND {_PLAIN.format('what')})""",
    """CREATE INDEX episode_mentions_said_to_be
    ON episode_mentions (alike, episode) WHERE what IS NOT NULL""",
    # What an episode's own row says, and never what stands for a name now:
    # the first index is held to it.
    "DROP VIEW episode_texts",
    f"""CREATE VIEW episode_texts AS
    SELECT id, text, (
        SELECT coalesce(group_concat(
            name || ifnull(' {characters.DIVIDER} ' || what, ''),
            ' {characters.DIVIDER} ' ORDER BY place), '')
        FROM episode_mentions WHERE episode = episodes.id) AS mentions
    FROM episodes""",
)

# What a run called that something was refused to; and by which run it was last
# refused, and how often.
_CALLED = """provider TEXT NOT NULL CHECK (provider <> ''),
        model TEXT CHECK (model <> '')"""
_REFUSED = f"""run INTEGER NOT NULL REFERENCES runs (id),
        tries INTEGER NOT NULL CHECK (tries > 0),
        {_CALLED}"""

_VERSION_6 = (
    """ALTER TABLE runs ADD COLUMN leaves_aside INTEGER NOT NULL DEFAULT 0
        CHECK (leaves_aside IN (0, 1))""",
    """ALTER TABLE runs ADD COLUMN not_valid INTEGER NOT NULL DEFAULT 0
        CHECK (not_valid BETWEEN 0 AND unanswered)""",
    """ALTER TABLE runs ADD COLUMN waited INTEGER NOT NULL DEFAULT 0
        CHECK (waited IN (0, 1))""",
    """CREATE TABLE functions_answered (
        run INTEGER NOT NULL REFERENCES runs (id),
        function TEXT NOT NULL CHECK (function <> ''),
        PRIMARY KEY (run, function)
    ) STRICT, WITHOUT ROWID""",
    # Of a run of before, of which a call was answered, those that it has
    # stored something of.
    """INSERT INTO functions_answered (run, function)
    SELECT DISTINCT runs.id, steps.function
    FROM runs JOIN steps ON steps.run = runs.id WHERE answered""",
    "DROP TRIGGER runs_not_changed_once_ended",
    "ALTER TABLE runs DROP COLUMN answered",
    """CREATE TRIGGER runs_not_changed_once_ended BEFORE UPDATE OF
        id, task, state, requested_by, requested_at, requested_offset,
        through, after, started_at, started_offset, ended_at, ended_offset,
        provider, model, last_model, usage, total, unanswered, leaves_aside,
        not_valid, waited, function, at_message, at_part, at_call, failure,
        failure_message, failure_until, failure_until_offset, day_start_hour,
        day_start_set_by
    ON runs WHEN OLD.state <> 'working'
    BEGIN SELECT RAISE(ABORT, 'a run that has ended is never changed'); END""",
    """CREATE INDEX steps_of_what_is_set_aside ON steps (first_message, part)
    WHERE answer = 'null'""",
    """ALTER TABLE set_aside ADD COLUMN not_taken INTEGER NOT NULL DEFAULT 0
        CHECK (not_taken IN (0, 1))""",
    "UPDATE set_aside SET not_taken = tries > 0",
    f"""CREATE TABLE refused_episodes (
        episode INTEGER PRIMARY KEY REFERENCES episodes (id),
        batch INTEGER NOT NULL REFERENCES episodes (id),
        {_REFUSED},
        not_taken INTEGER NOT NULL CHECK (not_taken IN (0, 1)),
        looked_through INTEGER NOT NULL DEFAULT 0
            CHECK (looked_through IN (0, 1))
    ) STRICT""",
    # The last that asked about an episode says whether it was refused.
    """INSERT INTO refused_episodes (episode, batch, run, tries, provider,
        model, not_taken)
    SELECT episode, answer ->> '$.batch[0]', runs.id, 1, provider, model, 1
    FROM (SELECT asked.value AS episode, max(steps.id) AS step
            FROM steps, json_each(answer, '$.episodes') AS asked
            WHERE json_type(answer, '$.batch') = 'array' GROUP BY asked.value)
        JOIN steps ON steps.id = step JOIN runs ON runs.id = steps.run
    WHERE json_type(answer, '$.answer') = 'null'""",
    """CREATE TABLE moments_given (
        moment INTEGER NOT NULL,
        version INTEGER NOT NULL,
        PRIMARY KEY (moment, version),
        FOREIGN KEY (moment, version)
            REFERENCES moment_versions (moment, version)
    ) STRICT, WITHOUT ROWID""",
    *_unchanged("moments_given", "a moment given"),
    """INSERT INTO moments_given (moment, version)
    SELECT DISTINCT given.value ->> 0, given.value ->> 1
    FROM steps, json_each(answer, '$.moments') AS given
    WHERE json_type(answer, '$.answer') <> 'null'""",
    f"""CREATE TABLE refused_joins (
        step INTEGER NOT NULL REFERENCES steps (id),
        number INTEGER NOT NULL CHECK (number > 0),
        {_REFUSED},
        PRIMARY KEY (step, number)
    ) STRICT, WITHOUT ROWID""",
    # A step that was refused joins names the decision that says them by its
    # message and by the first of its episodes. The decisions that have an
    # answer are found once, since a look at every step for each such join
    # takes a minute in a memory of years.
    """INSERT INTO refused_joins (step, number, run, tries, provider, model)
    WITH decided AS MATERIALIZED (
        SELECT id, first_message, answer ->> '$.episodes[0]' AS episode
        FROM steps WHERE json_type(answer, '$.answer') <> 'null')
    SELECT decided.id, asked.value, runs.id, 1, provider, model
    FROM steps AS refused JOIN runs ON runs.id = refused.run
        JOIN json_each(refused.answer, '$.joins') AS asked
        JOIN decided ON decided.first_message = refused.first_message
            AND decided.episode = refused.answer ->> '$.episode'
    WHERE json_type(refused.answer, '$.answer') = 'null'""",
    f"""CREATE TABLE episodes_left_out (
        episode INTEGER PRIMARY KEY REFERENCES episodes (id),
        {_CALLED}
    ) STRICT""",
    f"""CREATE TABLE events_left_out (
        event INTEGER NOT NULL,
        version INTEGER NOT NULL,
        {_CALLED},
        PRIMARY KEY (event, version),
        FOREIGN KEY (event, version)
            REFERENCES event_versions (event, version)
    ) STRICT, WITHOUT ROWID""",
    f"""CREATE TABLE refused_moments (
        moment INTEGER NOT NULL,
        version INTEGER NOT NULL,
        {_REFUSED},
        PRIMARY KEY (moment, version),
        FOREIGN KEY (moment, version)
            REFERENCES moment_versions (moment, version)
    ) STRICT, WITHOUT ROWID""",
    """INSERT OR REPLACE INTO refused_moments (moment, version, run, tries,
        provider, model)
    SELECT DISTINCT given.value ->> 0, given.value ->> 1, runs.id, 1,
        provider, model
    FROM steps JOIN runs ON runs.id = steps.run,
        json_each(answer, '$.moments') AS given
    WHERE json_type(answer, '$.answer') = 'null'""",
    *(statement for table, what in (("mentions", "a mention"),
                                    ("entities", "a name"))
      for statement in (
          f"""ALTER TABLE episode_{table} ADD COLUMN message INTEGER
        REFERENCES messages (id)""",
          f"DROP TRIGGER episode_{table}_not_changed",
          f"""UPDATE episode_{table} SET message = (
        SELECT first_message FROM episodes WHERE id = episode)""",
          _unchanged(f"episode_{table}", "an episode")[1],
          f"""CREATE TRIGGER episodes_where_their_{table}_are
    BEFORE INSERT ON episodes WHEN EXISTS (SELECT 1 FROM episode_{table}
        WHERE episode = NEW.id AND message IS NOT NEW.first_message)
    BEGIN SELECT RAISE(ABORT, '{what} stands where its episode does');
    END""")),
    "DROP INDEX episode_entities_by_entity",
    """CREATE INDEX episode_entities_in_the_log
    ON episode_entities (entity, message, episode)""",
    """CREATE INDEX episode_mentions_in_the_log
    ON episode_mentions (alike, message, episode)""",
    "DROP INDEX episode_mentions_said_to_be",
    """CREATE INDEX episode_mentions_said_to_be
    ON episode_mentions (alike, message, episode, what)
    WHERE what IS NOT NULL""",
)

# A version of a profile, by whose it is, and a record beside it: one that it
# says something by, or one that has changed under it.
_OF_A_PROFILE = """entity INTEGER,
        relationship INTEGER,
        version INTEGER NOT NULL,
        event INTEGER,
        event_version INTEGER,
        episode INTEGER REFERENCES episodes (id)"""
_BY_THEIR_VERSIONS = """FOREIGN KEY (entity, version)
            REFERENCES entity_profile_versions (entity, version),
        FOREIGN KEY (relationship, version)
            REFERENCES relationship_profile_versions (relationship, version),
        FOREIGN KEY (event, event_version)
            REFERENCES event_versions (event, version)"""

# That what a run called is there where it was refused, and only then.
_REFUSED_OR_NOT = """run INTEGER REFERENCES runs (id),
        tries INTEGER CHECK (tries > 0),
        provider TEXT CHECK (provider <> ''),
        model TEXT CHECK (
            model IS NULL OR model <> '' AND run IS NOT NULL),
        CHECK ((run IS NULL) = (tries IS NULL)),
        CHECK ((run IS NULL) = (provider IS NULL))"""


def _of_one_kind(table: str, what: str, once: str) -> str:
    """The trigger that refuses a row which is of no profile or of two, or of
    no record or of two, and one that is there already, by the columns once."""
    return f"""CREATE TRIGGER {table}_of_one_kind BEFORE INSERT ON {table}
    BEGIN
        SELECT RAISE(ABORT, '{what} is of one profile')
            WHERE (NEW.entity IS NULL) = (NEW.relationship IS NULL);
        SELECT RAISE(ABORT, '{what} is an event by its version or an episode')
            WHERE (NEW.event IS NULL) = (NEW.episode IS NULL)
                OR (NEW.event IS NULL) <> (NEW.event_version IS NULL);
        SELECT RAISE(ABORT, '{what} is there once')
            WHERE EXISTS (SELECT 1 FROM {table} WHERE ({once})
                IS ({', '.join(f'NEW.{each}' for each in once.split(', '))}));
    END"""


def _in_paragraphs(table: str, parts: tuple[str, ...]) -> str:
    """The trigger that refuses a version one of whose parts is not in
    paragraphs of one line each, with one empty line between two."""
    return f"""CREATE TRIGGER {table}_parts BEFORE INSERT ON {table}
    BEGIN
        SELECT RAISE(ABORT, 'a part is paragraphs, each of one line')
            FROM (SELECT {' UNION ALL SELECT '.join(
                f'NEW.{part} AS part' for part in parts)})
            WHERE part GLOB '*[' || char(1) || '-' || char(9, 11) || '-' ||
                    char(31, 127) || '-' || char(159, 8232, 8233) || ']*'
                OR instr(part, char(0)) > 0
                OR instr(replace(part, char(10, 10), ''), char(10)) > 0
                OR instr(part, char(10, 10, 10)) > 0
                OR part GLOB char(10) || '*' OR part GLOB '*' || char(10);
    END"""


# The runs since the last that completed, and what of the decisions stands
# that they have stored: of a step of a decision the batch is a list, and only
# one that writes events says of itself which joins it was about.
_SINCE = "(SELECT coalesce(max(id), 0) FROM runs WHERE state = 'completed')"

_VERSION_7 = (
    f"""CREATE TABLE sources (
        id INTEGER PRIMARY KEY,
        {_OF_A_PROFILE},
        {_BY_THEIR_VERSIONS}
    ) STRICT""",
    _of_one_kind("sources", "a source",
                 "entity, relationship, version, event, episode"),
    *_unchanged("sources", "a source"),
    """CREATE INDEX sources_by_event
    ON sources (event, entity, relationship, version)""",
    """CREATE INDEX sources_by_episode
    ON sources (episode, entity, relationship, version)""",
    """CREATE INDEX sources_of_a_version
    ON sources (entity, relationship, version)""",
    f"""CREATE TABLE stale_marks (
        id INTEGER PRIMARY KEY,
        {_OF_A_PROFILE},
        run INTEGER REFERENCES runs (id),
        command TEXT CHECK (command <> ''),
        {_BY_THEIR_VERSIONS},
        CHECK ((run IS NULL) <> (command IS NULL))
    ) STRICT""",
    _of_one_kind("stale_marks", "a mark", "entity, relationship, version, "
                                          "event, event_version, episode"),
    *_unchanged("stale_marks", "a mark"),
    """CREATE INDEX stale_marks_of_a_version
    ON stale_marks (entity, relationship, version)""",
    """CREATE TABLE pairs_named (
        id INTEGER PRIMARY KEY,
        episode INTEGER NOT NULL UNIQUE REFERENCES episodes (id),
        first INTEGER NOT NULL REFERENCES entities (id),
        second INTEGER NOT NULL REFERENCES entities (id),
        CHECK (first < second)
    ) STRICT""",
    *_unchanged("pairs_named", "the pair of an episode"),
    # An episode is decided about once, and changes the first pair alone that
    # it is given for.
    """INSERT INTO pairs_named (episode, first, second)
    SELECT substr(because.value, 9), min(pair.value ->> '$.first',
            pair.value ->> '$.second'), max(pair.value ->> '$.first',
            pair.value ->> '$.second')
    FROM steps, json_each(answer, '$.kept.relationships') AS pair,
        json_each(pair.value, '$.because') AS because
    ORDER BY steps.id, pair.key, because.key""",
    f"""CREATE TABLE to_take_in (
        event INTEGER UNIQUE,
        episode INTEGER UNIQUE REFERENCES episodes (id),
        first_version INTEGER NOT NULL AS (1),
        late INTEGER NOT NULL DEFAULT 0
            CHECK (late IN (0, 1) AND (run IS NOT NULL OR NOT late)),
        {_REFUSED_OR_NOT},
        CHECK ((event IS NULL) <> (episode IS NULL)),
        FOREIGN KEY (event, first_version)
            REFERENCES event_versions (event, version)
    ) STRICT""",
    # What lasts, is no request and is about somebody, an event by what of it
    # lasts. The decision of a step that writes events is known as version 6
    # knows it.
    f"""INSERT INTO to_take_in (episode)
    SELECT id FROM (SELECT DISTINCT asked.value AS decided
            FROM steps, json_each(answer, '$.episodes') AS asked
            WHERE run > {_SINCE} AND json_type(answer, '$.batch') = 'array'
                AND json_type(answer, '$.answer') <> 'null')
        JOIN episodes ON id = decided
    WHERE lasting AND kind <> 'asked'
        AND NOT EXISTS (SELECT 1 FROM joined WHERE episode = id)
        AND EXISTS (SELECT 1 FROM episode_entities
            WHERE episode = id AND subject)""",
    f"""INSERT INTO to_take_in (event)
    WITH decided AS MATERIALIZED (
        SELECT first_message, answer ->> '$.episodes[0]' AS episode,
            answer -> '$.kept.joins' AS joins
        FROM steps WHERE json_type(answer, '$.batch') = 'array'
            AND json_type(answer, '$.answer') <> 'null'),
    held AS MATERIALIZED (
        SELECT DISTINCT joined.event
        FROM steps AS written
            JOIN json_each(written.answer, '$.joins') AS asked
            JOIN decided ON decided.first_message = written.first_message
                AND decided.episode = written.answer ->> '$.episode'
            JOIN json_each(joins, '$[' || (asked.value - 1) || '].episodes')
                AS one
            CROSS JOIN joined ON joined.episode = one.value
        WHERE written.run > {_SINCE}
            AND json_type(written.answer, '$.answer') <> 'null')
    SELECT held.event FROM held CROSS JOIN events ON events.id = held.event
        CROSS JOIN event_episodes ON event_episodes.event = held.event
            AND event_episodes.version = events.version
        CROSS JOIN episodes ON episodes.id = event_episodes.episode
        LEFT JOIN episode_entities AS about
            ON about.episode = episodes.id AND subject AND lasting
    GROUP BY held.event
    HAVING max(lasting) AND NOT max(lasting AND kind = 'asked')
        AND count(entity)""",
    f"""CREATE TABLE refused_profiles (
        entity INTEGER NOT NULL REFERENCES entities (id),
        other INTEGER REFERENCES entities (id) CHECK (entity < other),
        {_REFUSED},
        late INTEGER NOT NULL DEFAULT 0 CHECK (late IN (0, 1))
    ) STRICT""",
    """CREATE UNIQUE INDEX refused_profiles_once
    ON refused_profiles (entity, ifnull(other, 0))""",
    """ALTER TABLE steps ADD COLUMN entity INTEGER REFERENCES entities (id)
        CHECK (entity IS NULL OR first_message IS NULL)""",
    """ALTER TABLE steps ADD COLUMN other INTEGER REFERENCES entities (id)
        CHECK (other IS NULL OR entity IS NOT NULL AND entity < other)""",
    """ALTER TABLE runs ADD COLUMN at_entity INTEGER REFERENCES entities (id)
        CHECK (at_entity IS NULL OR
            function IS NOT NULL AND at_message IS NULL)""",
    """ALTER TABLE runs ADD COLUMN at_other INTEGER REFERENCES entities (id)
        CHECK (at_other IS NULL OR
            at_entity IS NOT NULL AND at_entity < at_other)""",
    """ALTER TABLE runs ADD COLUMN left_stale INTEGER NOT NULL DEFAULT 0
        CHECK (left_stale >= 0)""",
    "DROP TRIGGER runs_not_changed_once_ended",
    """CREATE TRIGGER runs_not_changed_once_ended BEFORE UPDATE OF
        id, task, state, requested_by, requested_at, requested_offset,
        through, after, started_at, started_offset, ended_at, ended_offset,
        provider, model, last_model, usage, total, unanswered, leaves_aside,
        not_valid, waited, function, at_message, at_part, at_call, at_entity,
        at_other, left_stale, failure, failure_message, failure_until,
        failure_until_offset, day_start_hour, day_start_set_by
    ON runs WHEN OLD.state <> 'working'
    BEGIN SELECT RAISE(ABORT, 'a run that has ended is never changed'); END""",
    _in_paragraphs("entity_profile_versions", ("facts", "state", "essence")),
    _in_paragraphs("relationship_profile_versions",
                   ("facts", "state", "essence", "for_each_other")),
    """CREATE INDEX relationships_by_the_second
    ON relationships (second, first)""",
)

def _names_of_an_entity(comes: str, of: str) -> str:
    """The trigger that refuses names which are none as an entity comes to
    have them, by its row being written or changed, as of says."""
    return f"""CREATE TRIGGER entities_{comes} BEFORE {of} ON entities BEGIN
        SELECT RAISE(ABORT, 'a name is one line of 1 to 200 characters')
            FROM json_each(NEW.other_names) WHERE type <> 'text'
                OR NOT ({_LINE.format('value', 200)});
        SELECT RAISE(ABORT, 'a name holds no control character')
            FROM (SELECT NEW.name AS value UNION ALL
                SELECT value FROM json_each(NEW.other_names))
            WHERE NEW.role IS NULL AND NOT ({_PLAIN.format('value')});
    END"""


_VERSION_8 = (
    # While both tables have a name, it does not say which it is of.
    "DROP VIEW entity_profiles",
    "DROP TRIGGER entity_profile_versions_names",
    "DROP TRIGGER entities_not_changed",
    f"""ALTER TABLE entities ADD COLUMN name TEXT
        CHECK ({_LINE.format('name', 200)})""",
    """ALTER TABLE entities ADD COLUMN other_names TEXT CHECK (
            json_valid(other_names) AND json_type(other_names) = 'array')""",
    """UPDATE entities SET (name, other_names) = (
        SELECT held.name, held.other_names
        FROM entity_profile_versions AS held WHERE held.entity = entities.id
        ORDER BY held.version DESC LIMIT 1)""",
    "ALTER TABLE entities ALTER COLUMN name SET NOT NULL",
    "ALTER TABLE entities ALTER COLUMN other_names SET NOT NULL",
    "ALTER TABLE entity_profile_versions DROP COLUMN name",
    "ALTER TABLE entity_profile_versions DROP COLUMN other_names",
    """CREATE TRIGGER entities_not_changed
    BEFORE UPDATE OF id, role ON entities
    BEGIN SELECT RAISE(ABORT, 'an entity is never changed but in its names');
    END""",
    _names_of_an_entity("named", "INSERT"),
    _names_of_an_entity("renamed", "UPDATE OF name, other_names"),
    """CREATE VIEW entity_profiles AS
    SELECT id, role, name, other_names, version, line, facts, state, essence
    FROM entities JOIN entity_profile_versions ON entity = id
    WHERE version = (SELECT max(version) FROM entity_profile_versions
        WHERE entity = id)""",
)

STEPS = (_VERSION_1, _VERSION_2, _VERSION_3, _VERSION_4, _VERSION_5,
         _VERSION_6, _VERSION_7, _VERSION_8)

VERSION = len(STEPS)

# For each kind of record that is searched, where its triggers take what they
# give to its second index from, and what that is for each column of it.
_TEXTS = {
    "messages": ("messages", {"text": "text"}),
    "moments": ("moments", {"text": "what || char(10, 10) || note"}),
    "episodes": ("episode_texts", {"text": "text", "mentions": "mentions"}),
    "events": ("events", {"text": "text"})}


def version_of(connection: Connection) -> int:
    """The version of the file, or 0 for an empty one. It only reads. Raises
    StorageUnavailable for a file that no step of this release starts from."""
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    owner = connection.execute("PRAGMA application_id").fetchone()[0]
    if not version and not owner and not connection.execute(
            "SELECT count(*) FROM sqlite_master").fetchone()[0]:
        return 0
    if owner != APPLICATION_ID:
        raise StorageUnavailable(OTHER_PROGRAM,
                                 "its file is another program's")
    if version > VERSION:
        raise StorageUnavailable(OTHER_VERSION,
                                 "its file was written by a newer release")
    if version < 1:
        raise StorageUnavailable(OTHER_VERSION,
                                 "its file is of a version this release does "
                                 "not open")
    return version


def rules_of(connection: Connection) -> tuple[int, str] | None:
    """The rules that the second indexes of a file of VERSION were made by, as
    characters.RULES has those of this code and this Python. None before they
    are first filled."""
    return connection.execute("SELECT form, unicode FROM characters_rules"
                              ).fetchone()


def upgrade(connection: Connection, keep: Callable[[], None]) -> None:
    """Bring the file to VERSION, and its second indexes to the rules of this
    code, in one transaction, so that one that is stopped leaves the file as
    it was. A file of an earlier version is first kept by keep, which is
    called once nobody else can write to it."""
    if version_of(connection) == VERSION and \
            rules_of(connection) == characters.RULES:
        return
    connection.execute("BEGIN IMMEDIATE")
    try:
        version = version_of(connection)
        if 0 < version < VERSION:
            keep()
        for step in STEPS[version:]:
            for statement in step:
                connection.execute(statement)
        if rules_of(connection) != characters.RULES:
            _fill(connection)
        connection.execute(f"PRAGMA application_id = {APPLICATION_ID}")
        connection.execute(f"PRAGMA user_version = {VERSION}")
        connection.execute("COMMIT")
    except BaseException:
        if connection.in_transaction:
            connection.execute("ROLLBACK")
        raise


def _fill(connection: Connection) -> None:
    """Make the second index of each kind anew, out of the records that are
    there."""
    for kind, (source, texts) in _TEXTS.items():
        index = f"{kind}_characters"
        forms = (f"by_character(CAST({text} AS BLOB))"
                 for text in texts.values())
        connection.execute(
            f"INSERT INTO {index} ({index}) VALUES ('delete-all')")
        connection.execute(
            f"INSERT INTO {index} (rowid, {', '.join(texts)}) "
            f"SELECT id, {', '.join(forms)} FROM {source}")
    connection.execute("REPLACE INTO characters_rules (one, form, unicode) "
                       "VALUES (1, ?, ?)", characters.RULES)
