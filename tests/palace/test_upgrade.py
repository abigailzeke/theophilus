"""The upgrade of a memory of version 1, from a file made by that version's
own statements: what it keeps, the copy it leaves, and what a stop or a full
disk leaves behind. And an index made by other rules than today's, which is
made anew."""

import os
import resource
import stat
import subprocess
import sys
import unicodedata
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from palace.core.failures import Failure
from palace.core.memory import Memory
from palace.outbound import sqlite
from palace.outbound.sqlite import (
    SqliteDatabase,
    characters,
    driver,
    schema,
)
from palace.ports.db import DayStart, NewEpisode, StorageUnavailable
from support import MEMORY_KEY, RUN, said

# Version 1's statements, as they stood in the release that made them. They
# are copied here, and not read from the code, so that nothing the code
# becomes moves what an old file is.
VERSION_1 = (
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
    """CREATE TRIGGER messages_not_deleted BEFORE DELETE ON messages
    BEGIN SELECT RAISE(ABORT, 'a message is never deleted'); END""",
    """CREATE TRIGGER messages_not_changed BEFORE UPDATE ON messages
    BEGIN SELECT RAISE(ABORT, 'a message is never changed'); END""",
    """CREATE VIRTUAL TABLE messages_text USING fts5 (
        text, content = 'messages', content_rowid = 'id', """
    """tokenize = 'porter unicode61 remove_diacritics 2')""",
    """CREATE TRIGGER messages_indexed AFTER INSERT ON messages
    BEGIN INSERT INTO messages_text (rowid, text)
        VALUES (NEW.id, NEW.text); END""")

# Version 2's, in the same way.
VERSION_2 = (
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
    """CREATE VIRTUAL TABLE moments_text USING fts5 (
        text, content = '', contentless_delete = 1, """
    """tokenize = 'porter unicode61 remove_diacritics 2')""",
    """CREATE VIRTUAL TABLE moments_characters USING fts5 (
        text, content = '', contentless_delete = 1, """
    """tokenize = "porter unicode61 remove_diacritics 2 categories """
    """'L* N* Co M*'")""",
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
    """CREATE VIRTUAL TABLE messages_characters USING fts5 (
        text, content = '', contentless_delete = 1, """
    """tokenize = "porter unicode61 remove_diacritics 2 categories """
    """'L* N* Co M*'")""",
    """CREATE TRIGGER messages_indexed_by_character AFTER INSERT ON messages
    BEGIN INSERT INTO messages_characters (rowid, text)
        VALUES (NEW.id, by_character(CAST(NEW.text AS BLOB))); END""",
    """CREATE TABLE characters_rules (
        one INTEGER PRIMARY KEY CHECK (one = 1),
        form INTEGER NOT NULL,
        unicode TEXT NOT NULL
    ) STRICT""")

# Version 3's, in the same way.
VERSION_3 = (
    """CREATE TABLE entities (
        id INTEGER PRIMARY KEY,
        role TEXT UNIQUE CHECK (role IN ('user', 'agent')),
        first_version INTEGER NOT NULL AS (1),
        FOREIGN KEY (id, first_version)
            REFERENCES entity_profile_versions (entity, version)
            DEFERRABLE INITIALLY DEFERRED
    ) STRICT""",
    """CREATE TRIGGER entities_not_deleted
    BEFORE DELETE ON entities
    BEGIN SELECT RAISE(ABORT, 'an entity is never deleted'); END""",
    """CREATE TRIGGER entities_not_changed
    BEFORE UPDATE ON entities
    BEGIN SELECT RAISE(ABORT, 'an entity is never changed'); END""",
    """CREATE TABLE entity_profile_versions (
        entity INTEGER NOT NULL REFERENCES entities (id),
        version INTEGER NOT NULL,
        made_at TEXT NOT NULL CHECK (
            strftime('%Y-%m-%dT%H:%M:%fZ', made_at) IS made_at),
        made_offset INTEGER NOT NULL CHECK (
            made_offset BETWEEN -1439 AND 1439),
        made_by TEXT NOT NULL CHECK (made_by <> ''),
        made_from INTEGER CHECK (made_from < version),
        name TEXT NOT NULL CHECK (
            name <> '' AND length(name) <= 200
            AND name NOT GLOB '*[' || char(10) || '-' || char(13) ||
                char(28) || '-' || char(30) || char(133, 8232, 8233) || ']*'),
        other_names TEXT NOT NULL CHECK (
            json_valid(other_names) AND json_type(other_names) = 'array'),
        line TEXT NOT NULL CHECK (
            line <> '' AND length(line) <= 200
            AND line NOT GLOB '*[' || char(10) || '-' || char(13) ||
                char(28) || '-' || char(30) || char(133, 8232, 8233) || ']*'
            AND line NOT GLOB '*[' || char(1) || '-' || char(31) ||
                char(127) || '-' || char(159) || ']*'
            AND instr(line, char(0)) = 0),
        facts TEXT NOT NULL,
        state TEXT NOT NULL,
        essence TEXT NOT NULL,
        PRIMARY KEY (entity, version),
        FOREIGN KEY (entity, made_from)
            REFERENCES entity_profile_versions (entity, version),
        CHECK ((made_from IS NULL) = (version = 1))
    ) STRICT""",
    """CREATE TRIGGER entity_profile_versions_not_deleted
    BEFORE DELETE ON entity_profile_versions
    BEGIN SELECT RAISE(ABORT, 'a version is never deleted'); END""",
    """CREATE TRIGGER entity_profile_versions_not_changed
    BEFORE UPDATE ON entity_profile_versions
    BEGIN SELECT RAISE(ABORT, 'a version is never changed'); END""",
    """CREATE TRIGGER entity_profile_versions_in_order
    BEFORE INSERT ON entity_profile_versions
    WHEN NEW.version IS NOT (
        SELECT coalesce(max(version), 0) + 1 FROM entity_profile_versions
        WHERE entity = NEW.entity)
    BEGIN SELECT RAISE(ABORT, 'a version is one more than the last'); END""",
    """CREATE TRIGGER entity_profile_versions_names
    BEFORE INSERT ON entity_profile_versions BEGIN
        SELECT RAISE(ABORT, 'a name is one line of 1 to 200 characters')
            FROM json_each(NEW.other_names) WHERE type <> 'text'
                OR NOT (
            value <> '' AND length(value) <= 200
            AND value NOT GLOB '*[' || char(10) || '-' || char(13) ||
                char(28) || '-' || char(30) || char(133, 8232, 8233) || ']*');
        SELECT RAISE(ABORT, 'a name holds no control character')
            FROM (SELECT NEW.name AS value UNION ALL
                SELECT value FROM json_each(NEW.other_names))
            WHERE NOT (value NOT GLOB '*[' || char(1) || '-' || char(31) ||
                char(127) || '-' || char(159) || ']*'
            AND instr(value, char(0)) = 0) AND NOT EXISTS (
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
    """CREATE TRIGGER relationships_not_deleted
    BEFORE DELETE ON relationships
    BEGIN SELECT RAISE(ABORT, 'a relationship is never deleted'); END""",
    """CREATE TRIGGER relationships_not_changed
    BEFORE UPDATE ON relationships
    BEGIN SELECT RAISE(ABORT, 'a relationship is never changed'); END""",
    """CREATE TABLE relationship_profile_versions (
        relationship INTEGER NOT NULL REFERENCES relationships (id),
        version INTEGER NOT NULL,
        made_at TEXT NOT NULL CHECK (
            strftime('%Y-%m-%dT%H:%M:%fZ', made_at) IS made_at),
        made_offset INTEGER NOT NULL CHECK (
            made_offset BETWEEN -1439 AND 1439),
        made_by TEXT NOT NULL CHECK (made_by <> ''),
        made_from INTEGER CHECK (made_from < version),
        line TEXT NOT NULL CHECK (
            line <> '' AND length(line) <= 200
            AND line NOT GLOB '*[' || char(10) || '-' || char(13) ||
                char(28) || '-' || char(30) || char(133, 8232, 8233) || ']*'
            AND line NOT GLOB '*[' || char(1) || '-' || char(31) ||
                char(127) || '-' || char(159) || ']*'
            AND instr(line, char(0)) = 0),
        facts TEXT NOT NULL,
        state TEXT NOT NULL,
        essence TEXT NOT NULL,
        for_each_other TEXT NOT NULL,
        PRIMARY KEY (relationship, version),
        FOREIGN KEY (relationship, made_from)
            REFERENCES relationship_profile_versions (relationship, version),
        CHECK ((made_from IS NULL) = (version = 1))
    ) STRICT""",
    """CREATE TRIGGER relationship_profile_versions_not_deleted
    BEFORE DELETE ON relationship_profile_versions
    BEGIN SELECT RAISE(ABORT, 'a version is never deleted'); END""",
    """CREATE TRIGGER relationship_profile_versions_not_changed
    BEFORE UPDATE ON relationship_profile_versions
    BEGIN SELECT RAISE(ABORT, 'a version is never changed'); END""",
    """CREATE TRIGGER relationship_profile_versions_in_order
    BEFORE INSERT ON relationship_profile_versions
    WHEN NEW.version IS NOT (
        SELECT coalesce(max(version), 0) + 1 FROM relationship_profile_versions
        WHERE relationship = NEW.relationship)
    BEGIN SELECT RAISE(ABORT, 'a version is one more than the last'); END""",
    """CREATE TABLE runs (
        id INTEGER PRIMARY KEY,
        task TEXT NOT NULL UNIQUE CHECK (
            length(task) = 32 AND task NOT GLOB '*[^0-9a-f]*'),
        state TEXT NOT NULL CHECK (
            state IN ('working', 'completed', 'failed')),
        requested_by TEXT NOT NULL CHECK (
            requested_by IN ('user', 'share', 'clock', 'full')),
        requested_at TEXT NOT NULL CHECK (
            strftime('%Y-%m-%dT%H:%M:%fZ', requested_at) IS requested_at),
        requested_offset INTEGER NOT NULL CHECK (
            requested_offset BETWEEN -1439 AND 1439),
        through INTEGER NOT NULL REFERENCES messages (id),
        after INTEGER REFERENCES messages (id) CHECK (after <= through),
        started_at TEXT NOT NULL CHECK (
            strftime('%Y-%m-%dT%H:%M:%fZ', started_at) IS started_at),
        started_offset INTEGER NOT NULL CHECK (
            started_offset BETWEEN -1439 AND 1439),
        ended_at TEXT CHECK (
            strftime('%Y-%m-%dT%H:%M:%fZ', ended_at) IS ended_at),
        ended_offset INTEGER CHECK (
            ended_offset BETWEEN -1439 AND 1439),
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
        failure_until TEXT CHECK (
            strftime('%Y-%m-%dT%H:%M:%fZ', failure_until) IS failure_until),
        failure_until_offset INTEGER CHECK (
            failure_until_offset BETWEEN -1439 AND 1439),
        day_start_hour INTEGER NOT NULL CHECK (
            day_start_hour BETWEEN 0 AND 23),
        day_start_set_by TEXT NOT NULL CHECK (day_start_set_by IN ('default', 'file', 'variable')),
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
    """CREATE INDEX steps_of_a_run ON steps (run)""",
    """CREATE TRIGGER steps_not_deleted
    BEFORE DELETE ON steps
    BEGIN SELECT RAISE(ABORT, 'a step is never deleted'); END""",
    """CREATE TRIGGER steps_not_changed
    BEFORE UPDATE ON steps
    BEGIN SELECT RAISE(ABORT, 'a step is never changed'); END""",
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
    """CREATE TABLE day_start (
        one INTEGER PRIMARY KEY CHECK (one = 1),
        hour INTEGER NOT NULL CHECK (
            hour BETWEEN 0 AND 23),
        set_by TEXT NOT NULL CHECK (set_by IN ('default', 'file', 'variable'))
    ) STRICT""",
    """CREATE TRIGGER day_start_not_deleted
    BEFORE DELETE ON day_start
    BEGIN SELECT RAISE(ABORT, 'the hour kept is never deleted'); END""",
    """CREATE TRIGGER day_start_not_changed
    BEFORE UPDATE ON day_start
    BEGIN SELECT RAISE(ABORT, 'the hour kept is never changed'); END""",
    """CREATE TABLE episodes (
        id INTEGER PRIMARY KEY,
        run INTEGER NOT NULL REFERENCES runs (id),
        first_message INTEGER NOT NULL REFERENCES messages (id),
        day TEXT NOT NULL CHECK (date(day) IS day),
        kind TEXT NOT NULL CHECK (kind IN ('happened', 'said', 'asked')),
        lasting INTEGER NOT NULL CHECK (lasting IN (0, 1)),
        said_by TEXT NOT NULL CHECK (said_by IN ('user', 'agent')),
        text TEXT NOT NULL CHECK (
            text <> '' AND length(text) <= 500
            AND text NOT GLOB '*[' || char(10) || '-' || char(13) ||
                char(28) || '-' || char(30) || char(133, 8232, 8233) || ']*'
            AND text NOT GLOB '*[' || char(1) || '-' || char(31) ||
                char(127) || '-' || char(159) || ']*'
            AND instr(text, char(0)) = 0),
        other_phrasings TEXT NOT NULL DEFAULT '[]' CHECK (
            other_phrasings = '[]'),
        told_from TEXT CHECK (
            length(told_from) IN (4, 7, 10, 16) AND told_from >= '0001'
            AND strftime('%Y-%m-%dT%H:%M',
            told_from || substr('0001-01-01T00:00', length(told_from) + 1)) IS
            told_from || substr('0001-01-01T00:00', length(told_from) + 1)),
        told_to TEXT CHECK (
            length(told_to) IN (4, 7, 10, 16) AND told_to >= '0001'
            AND strftime('%Y-%m-%dT%H:%M',
            told_to || substr('0001-01-01T00:00', length(told_to) + 1)) IS
            told_to || substr('0001-01-01T00:00', length(told_to) + 1)),
        told_first_day TEXT CHECK (date(told_first_day) IS told_first_day),
        told_last_day TEXT CHECK (date(told_last_day) IS told_last_day),
        CHECK ((told_first_day IS NULL)
            = (told_from IS NULL AND told_to IS NULL)),
        CHECK ((told_first_day IS NULL) = (told_last_day IS NULL)),
        CHECK (told_first_day <= told_last_day)
    ) STRICT""",
    """CREATE INDEX episodes_in_the_log ON episodes (first_message, id)""",
    """CREATE TRIGGER episodes_not_deleted
    BEFORE DELETE ON episodes
    BEGIN SELECT RAISE(ABORT, 'an episode is never deleted'); END""",
    """CREATE TRIGGER episodes_not_changed
    BEFORE UPDATE ON episodes
    BEGIN SELECT RAISE(ABORT, 'an episode is never changed'); END""",
    """CREATE TABLE episode_messages (
        episode INTEGER NOT NULL
            REFERENCES episodes (id) DEFERRABLE INITIALLY DEFERRED,
        message INTEGER NOT NULL REFERENCES messages (id),
        PRIMARY KEY (episode, message)
    ) STRICT, WITHOUT ROWID""",
    """CREATE TABLE episode_entities (
        episode INTEGER NOT NULL
            REFERENCES episodes (id) DEFERRABLE INITIALLY DEFERRED,
        entity INTEGER NOT NULL REFERENCES entities (id),
        subject INTEGER NOT NULL CHECK (subject IN (0, 1)),
        PRIMARY KEY (episode, entity)
    ) STRICT, WITHOUT ROWID""",
    """CREATE INDEX episode_entities_by_entity
    ON episode_entities (entity, episode)""",
    """CREATE TABLE episode_mentions (
        episode INTEGER NOT NULL
            REFERENCES episodes (id) DEFERRABLE INITIALLY DEFERRED,
        place INTEGER NOT NULL CHECK (place > 0),
        name TEXT NOT NULL CHECK (
            name <> '' AND length(name) <= 200
            AND name NOT GLOB '*[' || char(10) || '-' || char(13) ||
                char(28) || '-' || char(30) || char(133, 8232, 8233) || ']*'
            AND name NOT GLOB '*[' || char(1) || '-' || char(31) ||
                char(127) || '-' || char(159) || ']*'
            AND instr(name, char(0)) = 0),
        alike TEXT NOT NULL CHECK (alike <> ''),
        subject INTEGER NOT NULL CHECK (subject IN (0, 1)),
        PRIMARY KEY (episode, place)
    ) STRICT, WITHOUT ROWID""",
    """CREATE UNIQUE INDEX episode_mentions_by_name
    ON episode_mentions (alike, episode)""",
    """CREATE TRIGGER episode_messages_not_deleted
    BEFORE DELETE ON episode_messages
    BEGIN SELECT RAISE(ABORT, 'an episode is never deleted'); END""",
    """CREATE TRIGGER episode_messages_not_changed
    BEFORE UPDATE ON episode_messages
    BEGIN SELECT RAISE(ABORT, 'an episode is never changed'); END""",
    """CREATE TRIGGER episode_messages_before_it
    BEFORE INSERT ON episode_messages
    WHEN EXISTS (SELECT 1 FROM episodes WHERE id = NEW.episode)
    BEGIN SELECT RAISE(ABORT, 'an episode is written whole'); END""",
    """CREATE TRIGGER episode_entities_not_deleted
    BEFORE DELETE ON episode_entities
    BEGIN SELECT RAISE(ABORT, 'an episode is never deleted'); END""",
    """CREATE TRIGGER episode_entities_not_changed
    BEFORE UPDATE ON episode_entities
    BEGIN SELECT RAISE(ABORT, 'an episode is never changed'); END""",
    """CREATE TRIGGER episode_entities_before_it
    BEFORE INSERT ON episode_entities
    WHEN EXISTS (SELECT 1 FROM episodes WHERE id = NEW.episode)
    BEGIN SELECT RAISE(ABORT, 'an episode is written whole'); END""",
    """CREATE TRIGGER episode_mentions_not_deleted
    BEFORE DELETE ON episode_mentions
    BEGIN SELECT RAISE(ABORT, 'an episode is never deleted'); END""",
    """CREATE TRIGGER episode_mentions_not_changed
    BEFORE UPDATE ON episode_mentions
    BEGIN SELECT RAISE(ABORT, 'an episode is never changed'); END""",
    """CREATE TRIGGER episode_mentions_before_it
    BEFORE INSERT ON episode_mentions
    WHEN EXISTS (SELECT 1 FROM episodes WHERE id = NEW.episode)
    BEGIN SELECT RAISE(ABORT, 'an episode is written whole'); END""",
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
    """CREATE VIEW episode_texts AS
    SELECT id, text, (
        SELECT coalesce(group_concat(name, ' \ue000 '
            ORDER BY place), '')
        FROM episode_mentions WHERE episode = episodes.id) AS mentions
    FROM episodes""",
    """CREATE VIRTUAL TABLE episodes_text USING fts5 (
        text, mentions, content = 'episode_texts', content_rowid = 'id',
        tokenize = 'porter unicode61 remove_diacritics 2')""",
    """CREATE VIRTUAL TABLE episodes_characters USING fts5 (
        text, mentions, content = '', contentless_delete = 1,
        tokenize = "porter unicode61 remove_diacritics 2 categories """
    """'L* N* Co M*'")""",
    """CREATE TRIGGER episodes_indexed AFTER INSERT ON episodes BEGIN
        INSERT INTO episodes_text (rowid, text, mentions)
            SELECT id, text, mentions FROM episode_texts WHERE id = NEW.id;
        INSERT INTO episodes_characters (rowid, text, mentions)
            SELECT id, by_character(CAST(text AS BLOB)),
                by_character(CAST(mentions AS BLOB))
            FROM episode_texts WHERE id = NEW.id;
    END""",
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
    FROM relationships JOIN entity_profile_versions ON entity = first""")

# Version 4's, in the same way.
VERSION_4 = (
    """CREATE TABLE event_versions (
        event INTEGER NOT NULL CHECK (event > 0),
        version INTEGER NOT NULL,
        made_at TEXT NOT NULL CHECK (
            strftime('%Y-%m-%dT%H:%M:%fZ', made_at) IS made_at),
        made_offset INTEGER NOT NULL CHECK (
            made_offset BETWEEN -1439 AND 1439),
        made_by TEXT NOT NULL CHECK (made_by <> ''),
        made_from INTEGER CHECK (made_from < version),
        text TEXT NOT NULL CHECK (
            text <> '' AND length(text) <= 1000
            AND text NOT GLOB '*[' || char(10) || '-' || char(13) ||
                char(28) || '-' || char(30) || char(133, 8232, 8233) || ']*'
            AND text NOT GLOB '*[' || char(1) || '-' || char(31) ||
                char(127) || '-' || char(159) || ']*'
            AND instr(text, char(0)) = 0),
        told_from TEXT CHECK (
            length(told_from) IN (4, 7, 10, 16) AND told_from >= '0001'
            AND strftime('%Y-%m-%dT%H:%M',
            told_from || substr('0001-01-01T00:00', length(told_from) + 1)) IS
            told_from || substr('0001-01-01T00:00', length(told_from) + 1)),
        told_to TEXT CHECK (
            length(told_to) IN (4, 7, 10, 16) AND told_to >= '0001'
            AND strftime('%Y-%m-%dT%H:%M',
            told_to || substr('0001-01-01T00:00', length(told_to) + 1)) IS
            told_to || substr('0001-01-01T00:00', length(told_to) + 1)),
        told_first_day TEXT CHECK (date(told_first_day) IS told_first_day),
        told_last_day TEXT CHECK (date(told_last_day) IS told_last_day),
        PRIMARY KEY (event, version),
        FOREIGN KEY (event, made_from)
            REFERENCES event_versions (event, version),
        CHECK ((made_from IS NULL) = (version = 1)),
        CHECK ((told_first_day IS NULL)
            = (told_from IS NULL AND told_to IS NULL)),
        CHECK ((told_first_day IS NULL) = (told_last_day IS NULL)),
        CHECK (told_first_day <= told_last_day)
    ) STRICT""",
    """CREATE TRIGGER event_versions_not_deleted
    BEFORE DELETE ON event_versions
    BEGIN SELECT RAISE(ABORT, 'a version is never deleted'); END""",
    """CREATE TRIGGER event_versions_not_changed
    BEFORE UPDATE ON event_versions
    BEGIN SELECT RAISE(ABORT, 'a version is never changed'); END""",
    """CREATE TRIGGER event_versions_in_order
    BEFORE INSERT ON event_versions
    WHEN NEW.version IS NOT (
        SELECT coalesce(max(version), 0) + 1 FROM event_versions
        WHERE event = NEW.event)
    BEGIN SELECT RAISE(ABORT, 'a version is one more than the last'); END""",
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
    """CREATE TRIGGER event_episodes_not_deleted
    BEFORE DELETE ON event_episodes
    BEGIN SELECT RAISE(ABORT, 'a version is never deleted'); END""",
    """CREATE TRIGGER event_episodes_not_changed
    BEFORE UPDATE ON event_episodes
    BEGIN SELECT RAISE(ABORT, 'a version is never changed'); END""",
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
    """CREATE VIRTUAL TABLE events_text USING fts5 (
        text, content = '', contentless_delete = 1, """
    """tokenize = 'porter unicode61 remove_diacritics 2')""",
    """CREATE VIRTUAL TABLE events_characters USING fts5 (
        text, content = '', contentless_delete = 1, """
    """tokenize = "porter unicode61 remove_diacritics 2 categories """
    """'L* N* Co M*'")""",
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
    """CREATE TRIGGER moment_episodes_not_deleted
    BEFORE DELETE ON moment_episodes
    BEGIN SELECT RAISE(ABORT, 'a link is never deleted'); END""",
    """CREATE TRIGGER moment_episodes_not_changed
    BEFORE UPDATE ON moment_episodes
    BEGIN SELECT RAISE(ABORT, 'a link is never changed'); END""",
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
    """DROP TRIGGER runs_not_changed_once_ended""",
    """CREATE TRIGGER runs_not_changed_once_ended BEFORE UPDATE OF
        id, task, state, requested_by, requested_at, requested_offset,
        through, after, started_at, started_offset, ended_at, ended_offset,
        provider, model, last_model, usage, total, unanswered, answered,
        function, at_message, at_part, at_call, failure, failure_message,
        failure_until, failure_until_offset, day_start_hour, day_start_set_by
    ON runs WHEN OLD.state <> 'working'
    BEGIN SELECT RAISE(ABORT, 'a run that has ended is never changed'); END""",
    """CREATE INDEX episodes_of_a_run ON episodes (run, first_message, id)""",
    """CREATE INDEX episodes_of_a_day ON episodes (day, first_message, id)""")

# Version 5's, in the same way.
VERSION_5 = (
    """ALTER TABLE episode_mentions ADD COLUMN what TEXT CHECK (
            
            what <> '' AND length(what) <= 100
            AND what NOT GLOB '*[' || char(10) || '-' || char(13) ||
                char(28) || '-' || char(30) || char(133, 8232, 8233) || ']*'
            AND what NOT GLOB '*[' || char(1) || '-' || char(31) ||
                char(127) || '-' || char(159) || ']*'
            AND instr(what, char(0)) = 0)""",
    """CREATE INDEX episode_mentions_said_to_be
    ON episode_mentions (alike, episode) WHERE what IS NOT NULL""",
    """DROP VIEW episode_texts""",
    """CREATE VIEW episode_texts AS
    SELECT id, text, (
        SELECT coalesce(group_concat(
            name || ifnull(' \ue000 ' || what, ''),
            ' \ue000 ' ORDER BY place), '')
        FROM episode_mentions WHERE episode = episodes.id) AS mentions
    FROM episodes""")

# Version 6's, in the same way.
VERSION_6 = (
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
    """INSERT INTO functions_answered (run, function)
    SELECT DISTINCT runs.id, steps.function
    FROM runs JOIN steps ON steps.run = runs.id WHERE answered""",
    """DROP TRIGGER runs_not_changed_once_ended""",
    """ALTER TABLE runs DROP COLUMN answered""",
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
    """UPDATE set_aside SET not_taken = tries > 0""",
    """CREATE TABLE refused_episodes (
        episode INTEGER PRIMARY KEY REFERENCES episodes (id),
        batch INTEGER NOT NULL REFERENCES episodes (id),
        run INTEGER NOT NULL REFERENCES runs (id),
        tries INTEGER NOT NULL CHECK (tries > 0),
        provider TEXT NOT NULL CHECK (provider <> ''),
        model TEXT CHECK (model <> ''),
        not_taken INTEGER NOT NULL CHECK (not_taken IN (0, 1)),
        looked_through INTEGER NOT NULL DEFAULT 0
            CHECK (looked_through IN (0, 1))
    ) STRICT""",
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
    """CREATE TRIGGER moments_given_not_deleted
    BEFORE DELETE ON moments_given
    BEGIN SELECT RAISE(ABORT, 'a moment given is never deleted'); END""",
    """CREATE TRIGGER moments_given_not_changed
    BEFORE UPDATE ON moments_given
    BEGIN SELECT RAISE(ABORT, 'a moment given is never changed'); END""",
    """INSERT INTO moments_given (moment, version)
    SELECT DISTINCT given.value ->> 0, given.value ->> 1
    FROM steps, json_each(answer, '$.moments') AS given
    WHERE json_type(answer, '$.answer') <> 'null'""",
    """CREATE TABLE refused_joins (
        step INTEGER NOT NULL REFERENCES steps (id),
        number INTEGER NOT NULL CHECK (number > 0),
        run INTEGER NOT NULL REFERENCES runs (id),
        tries INTEGER NOT NULL CHECK (tries > 0),
        provider TEXT NOT NULL CHECK (provider <> ''),
        model TEXT CHECK (model <> ''),
        PRIMARY KEY (step, number)
    ) STRICT, WITHOUT ROWID""",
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
    """CREATE TABLE episodes_left_out (
        episode INTEGER PRIMARY KEY REFERENCES episodes (id),
        provider TEXT NOT NULL CHECK (provider <> ''),
        model TEXT CHECK (model <> '')
    ) STRICT""",
    """CREATE TABLE events_left_out (
        event INTEGER NOT NULL,
        version INTEGER NOT NULL,
        provider TEXT NOT NULL CHECK (provider <> ''),
        model TEXT CHECK (model <> ''),
        PRIMARY KEY (event, version),
        FOREIGN KEY (event, version)
            REFERENCES event_versions (event, version)
    ) STRICT, WITHOUT ROWID""",
    """CREATE TABLE refused_moments (
        moment INTEGER NOT NULL,
        version INTEGER NOT NULL,
        run INTEGER NOT NULL REFERENCES runs (id),
        tries INTEGER NOT NULL CHECK (tries > 0),
        provider TEXT NOT NULL CHECK (provider <> ''),
        model TEXT CHECK (model <> ''),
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
    """ALTER TABLE episode_mentions ADD COLUMN message INTEGER
        REFERENCES messages (id)""",
    """DROP TRIGGER episode_mentions_not_changed""",
    """UPDATE episode_mentions SET message = (
        SELECT first_message FROM episodes WHERE id = episode)""",
    """CREATE TRIGGER episode_mentions_not_changed
    BEFORE UPDATE ON episode_mentions
    BEGIN SELECT RAISE(ABORT, 'an episode is never changed'); END""",
    """CREATE TRIGGER episodes_where_their_mentions_are
    BEFORE INSERT ON episodes WHEN EXISTS (SELECT 1 FROM episode_mentions
        WHERE episode = NEW.id AND message IS NOT NEW.first_message)
    BEGIN SELECT RAISE(ABORT, 'a mention stands where its episode does');
    END""",
    """ALTER TABLE episode_entities ADD COLUMN message INTEGER
        REFERENCES messages (id)""",
    """DROP TRIGGER episode_entities_not_changed""",
    """UPDATE episode_entities SET message = (
        SELECT first_message FROM episodes WHERE id = episode)""",
    """CREATE TRIGGER episode_entities_not_changed
    BEFORE UPDATE ON episode_entities
    BEGIN SELECT RAISE(ABORT, 'an episode is never changed'); END""",
    """CREATE TRIGGER episodes_where_their_entities_are
    BEFORE INSERT ON episodes WHEN EXISTS (SELECT 1 FROM episode_entities
        WHERE episode = NEW.id AND message IS NOT NEW.first_message)
    BEGIN SELECT RAISE(ABORT, 'a name stands where its episode does');
    END""",
    """DROP INDEX episode_entities_by_entity""",
    """CREATE INDEX episode_entities_in_the_log
    ON episode_entities (entity, message, episode)""",
    """CREATE INDEX episode_mentions_in_the_log
    ON episode_mentions (alike, message, episode)""",
    """DROP INDEX episode_mentions_said_to_be""",
    """CREATE INDEX episode_mentions_said_to_be
    ON episode_mentions (alike, message, episode, what)
    WHERE what IS NOT NULL""")


# Version 7's, in the same way.
VERSION_7 = (
    """CREATE TABLE sources (
        id INTEGER PRIMARY KEY,
        entity INTEGER,
        relationship INTEGER,
        version INTEGER NOT NULL,
        event INTEGER,
        event_version INTEGER,
        episode INTEGER REFERENCES episodes (id),
        FOREIGN KEY (entity, version)
            REFERENCES entity_profile_versions (entity, version),
        FOREIGN KEY (relationship, version)
            REFERENCES relationship_profile_versions (relationship, version),
        FOREIGN KEY (event, event_version)
            REFERENCES event_versions (event, version)
    ) STRICT""",
    """CREATE TRIGGER sources_of_one_kind BEFORE INSERT ON sources
    BEGIN
        SELECT RAISE(ABORT, 'a source is of one profile')
            WHERE (NEW.entity IS NULL) = (NEW.relationship IS NULL);
        SELECT RAISE(ABORT, 'a source is an event by its version or an episode')
            WHERE (NEW.event IS NULL) = (NEW.episode IS NULL)
                OR (NEW.event IS NULL) <> (NEW.event_version IS NULL);
        SELECT RAISE(ABORT, 'a source is there once')
            WHERE EXISTS (SELECT 1 FROM sources WHERE (entity, relationship, version, event, episode)
                IS (NEW.entity, NEW.relationship, NEW.version, NEW.event, NEW.episode));
    END""",
    """CREATE TRIGGER sources_not_deleted
    BEFORE DELETE ON sources
    BEGIN SELECT RAISE(ABORT, 'a source is never deleted'); END""",
    """CREATE TRIGGER sources_not_changed
    BEFORE UPDATE ON sources
    BEGIN SELECT RAISE(ABORT, 'a source is never changed'); END""",
    """CREATE INDEX sources_by_event
    ON sources (event, entity, relationship, version)""",
    """CREATE INDEX sources_by_episode
    ON sources (episode, entity, relationship, version)""",
    """CREATE INDEX sources_of_a_version
    ON sources (entity, relationship, version)""",
    """CREATE TABLE stale_marks (
        id INTEGER PRIMARY KEY,
        entity INTEGER,
        relationship INTEGER,
        version INTEGER NOT NULL,
        event INTEGER,
        event_version INTEGER,
        episode INTEGER REFERENCES episodes (id),
        run INTEGER REFERENCES runs (id),
        command TEXT CHECK (command <> ''),
        FOREIGN KEY (entity, version)
            REFERENCES entity_profile_versions (entity, version),
        FOREIGN KEY (relationship, version)
            REFERENCES relationship_profile_versions (relationship, version),
        FOREIGN KEY (event, event_version)
            REFERENCES event_versions (event, version),
        CHECK ((run IS NULL) <> (command IS NULL))
    ) STRICT""",
    """CREATE TRIGGER stale_marks_of_one_kind BEFORE INSERT ON stale_marks
    BEGIN
        SELECT RAISE(ABORT, 'a mark is of one profile')
            WHERE (NEW.entity IS NULL) = (NEW.relationship IS NULL);
        SELECT RAISE(ABORT, 'a mark is an event by its version or an episode')
            WHERE (NEW.event IS NULL) = (NEW.episode IS NULL)
                OR (NEW.event IS NULL) <> (NEW.event_version IS NULL);
        SELECT RAISE(ABORT, 'a mark is there once')
            WHERE EXISTS (SELECT 1 FROM stale_marks WHERE (entity, relationship, version, event, event_version, episode)
                IS (NEW.entity, NEW.relationship, NEW.version, NEW.event, NEW.event_version, NEW.episode));
    END""",
    """CREATE TRIGGER stale_marks_not_deleted
    BEFORE DELETE ON stale_marks
    BEGIN SELECT RAISE(ABORT, 'a mark is never deleted'); END""",
    """CREATE TRIGGER stale_marks_not_changed
    BEFORE UPDATE ON stale_marks
    BEGIN SELECT RAISE(ABORT, 'a mark is never changed'); END""",
    """CREATE INDEX stale_marks_of_a_version
    ON stale_marks (entity, relationship, version)""",
    """CREATE TABLE pairs_named (
        id INTEGER PRIMARY KEY,
        episode INTEGER NOT NULL UNIQUE REFERENCES episodes (id),
        first INTEGER NOT NULL REFERENCES entities (id),
        second INTEGER NOT NULL REFERENCES entities (id),
        CHECK (first < second)
    ) STRICT""",
    """CREATE TRIGGER pairs_named_not_deleted
    BEFORE DELETE ON pairs_named
    BEGIN SELECT RAISE(ABORT, 'the pair of an episode is never deleted'); END""",
    """CREATE TRIGGER pairs_named_not_changed
    BEFORE UPDATE ON pairs_named
    BEGIN SELECT RAISE(ABORT, 'the pair of an episode is never changed'); END""",
    """INSERT INTO pairs_named (episode, first, second)
    SELECT substr(because.value, 9), min(pair.value ->> '$.first',
            pair.value ->> '$.second'), max(pair.value ->> '$.first',
            pair.value ->> '$.second')
    FROM steps, json_each(answer, '$.kept.relationships') AS pair,
        json_each(pair.value, '$.because') AS because
    ORDER BY steps.id, pair.key, because.key""",
    """CREATE TABLE to_take_in (
        event INTEGER UNIQUE,
        episode INTEGER UNIQUE REFERENCES episodes (id),
        first_version INTEGER NOT NULL AS (1),
        late INTEGER NOT NULL DEFAULT 0
            CHECK (late IN (0, 1) AND (run IS NOT NULL OR NOT late)),
        run INTEGER REFERENCES runs (id),
        tries INTEGER CHECK (tries > 0),
        provider TEXT CHECK (provider <> ''),
        model TEXT CHECK (
            model IS NULL OR model <> '' AND run IS NOT NULL),
        CHECK ((run IS NULL) = (tries IS NULL)),
        CHECK ((run IS NULL) = (provider IS NULL)),
        CHECK ((event IS NULL) <> (episode IS NULL)),
        FOREIGN KEY (event, first_version)
            REFERENCES event_versions (event, version)
    ) STRICT""",
    """INSERT INTO to_take_in (episode)
    SELECT id FROM (SELECT DISTINCT asked.value AS decided
            FROM steps, json_each(answer, '$.episodes') AS asked
            WHERE run > (SELECT coalesce(max(id), 0) FROM runs WHERE state = 'completed') AND json_type(answer, '$.batch') = 'array'
                AND json_type(answer, '$.answer') <> 'null')
        JOIN episodes ON id = decided
    WHERE lasting AND kind <> 'asked'
        AND NOT EXISTS (SELECT 1 FROM joined WHERE episode = id)
        AND EXISTS (SELECT 1 FROM episode_entities
            WHERE episode = id AND subject)""",
    """INSERT INTO to_take_in (event)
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
        WHERE written.run > (SELECT coalesce(max(id), 0) FROM runs WHERE state = 'completed')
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
    """CREATE TABLE refused_profiles (
        entity INTEGER NOT NULL REFERENCES entities (id),
        other INTEGER REFERENCES entities (id) CHECK (entity < other),
        run INTEGER NOT NULL REFERENCES runs (id),
        tries INTEGER NOT NULL CHECK (tries > 0),
        provider TEXT NOT NULL CHECK (provider <> ''),
        model TEXT CHECK (model <> ''),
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
    """DROP TRIGGER runs_not_changed_once_ended""",
    """CREATE TRIGGER runs_not_changed_once_ended BEFORE UPDATE OF
        id, task, state, requested_by, requested_at, requested_offset,
        through, after, started_at, started_offset, ended_at, ended_offset,
        provider, model, last_model, usage, total, unanswered, leaves_aside,
        not_valid, waited, function, at_message, at_part, at_call, at_entity,
        at_other, left_stale, failure, failure_message, failure_until,
        failure_until_offset, day_start_hour, day_start_set_by
    ON runs WHEN OLD.state <> 'working'
    BEGIN SELECT RAISE(ABORT, 'a run that has ended is never changed'); END""",
    """CREATE TRIGGER entity_profile_versions_parts BEFORE INSERT ON entity_profile_versions
    BEGIN
        SELECT RAISE(ABORT, 'a part is paragraphs, each of one line')
            FROM (SELECT NEW.facts AS part UNION ALL SELECT NEW.state AS part UNION ALL SELECT NEW.essence AS part)
            WHERE part GLOB '*[' || char(1) || '-' || char(9, 11) || '-' ||
                    char(31, 127) || '-' || char(159, 8232, 8233) || ']*'
                OR instr(part, char(0)) > 0
                OR instr(replace(part, char(10, 10), ''), char(10)) > 0
                OR instr(part, char(10, 10, 10)) > 0
                OR part GLOB char(10) || '*' OR part GLOB '*' || char(10);
    END""",
    """CREATE TRIGGER relationship_profile_versions_parts BEFORE INSERT ON relationship_profile_versions
    BEGIN
        SELECT RAISE(ABORT, 'a part is paragraphs, each of one line')
            FROM (SELECT NEW.facts AS part UNION ALL SELECT NEW.state AS part UNION ALL SELECT NEW.essence AS part UNION ALL SELECT NEW.for_each_other AS part)
            WHERE part GLOB '*[' || char(1) || '-' || char(9, 11) || '-' ||
                    char(31, 127) || '-' || char(159, 8232, 8233) || ']*'
                OR instr(part, char(0)) > 0
                OR instr(replace(part, char(10, 10), ''), char(10)) > 0
                OR instr(part, char(10, 10, 10)) > 0
                OR part GLOB char(10) || '*' OR part GLOB '*' || char(10);
    END""",
    """CREATE INDEX relationships_by_the_second
    ON relationships (second, first)""")

VERSION_8 = (
    """DROP VIEW entity_profiles""",
    """DROP TRIGGER entity_profile_versions_names""",
    """DROP TRIGGER entities_not_changed""",
    """ALTER TABLE entities ADD COLUMN name TEXT
        CHECK (
            name <> '' AND length(name) <= 200
            AND name NOT GLOB '*[' || char(10) || '-' || char(13) ||
                char(28) || '-' || char(30) || char(133, 8232, 8233) || ']*')""",
    """ALTER TABLE entities ADD COLUMN other_names TEXT CHECK (
            json_valid(other_names) AND json_type(other_names) = 'array')""",
    """UPDATE entities SET (name, other_names) = (
        SELECT held.name, held.other_names
        FROM entity_profile_versions AS held WHERE held.entity = entities.id
        ORDER BY held.version DESC LIMIT 1)""",
    """ALTER TABLE entities ALTER COLUMN name SET NOT NULL""",
    """ALTER TABLE entities ALTER COLUMN other_names SET NOT NULL""",
    """ALTER TABLE entity_profile_versions DROP COLUMN name""",
    """ALTER TABLE entity_profile_versions DROP COLUMN other_names""",
    """CREATE TRIGGER entities_not_changed
    BEFORE UPDATE OF id, role ON entities
    BEGIN SELECT RAISE(ABORT, 'an entity is never changed but in its names');
    END""",
    """CREATE TRIGGER entities_named BEFORE INSERT ON entities BEGIN
        SELECT RAISE(ABORT, 'a name is one line of 1 to 200 characters')
            FROM json_each(NEW.other_names) WHERE type <> 'text'
                OR NOT (
            value <> '' AND length(value) <= 200
            AND value NOT GLOB '*[' || char(10) || '-' || char(13) ||
                char(28) || '-' || char(30) || char(133, 8232, 8233) || ']*');
        SELECT RAISE(ABORT, 'a name holds no control character')
            FROM (SELECT NEW.name AS value UNION ALL
                SELECT value FROM json_each(NEW.other_names))
            WHERE NEW.role IS NULL AND NOT (value NOT GLOB '*[' || char(1) || '-' || char(31) ||
                char(127) || '-' || char(159) || ']*'
            AND instr(value, char(0)) = 0);
    END""",
    """CREATE TRIGGER entities_renamed BEFORE UPDATE OF name, other_names ON entities BEGIN
        SELECT RAISE(ABORT, 'a name is one line of 1 to 200 characters')
            FROM json_each(NEW.other_names) WHERE type <> 'text'
                OR NOT (
            value <> '' AND length(value) <= 200
            AND value NOT GLOB '*[' || char(10) || '-' || char(13) ||
                char(28) || '-' || char(30) || char(133, 8232, 8233) || ']*');
        SELECT RAISE(ABORT, 'a name holds no control character')
            FROM (SELECT NEW.name AS value UNION ALL
                SELECT value FROM json_each(NEW.other_names))
            WHERE NEW.role IS NULL AND NOT (value NOT GLOB '*[' || char(1) || '-' || char(31) ||
                char(127) || '-' || char(159) || ']*'
            AND instr(value, char(0)) = 0);
    END""",
    """CREATE VIEW entity_profiles AS
    SELECT id, role, name, other_names, version, line, facts, state, essence
    FROM entities JOIN entity_profile_versions ON entity = id
    WHERE version = (SELECT max(version) FROM entity_profile_versions
        WHERE entity = id)""")

TEXTS = ("The harbour at noon", "She walked to the caf\xe9",
         "\u6628\u65e5\u306f\u6771\u4eac\u99c5\u3067\u4f1a\u3063\u305f")

TOKYO = "\u6771\u4eac"

COPY = "memory.before-upgrade.db"


def make_older(folder, version, *messages):
    """A memory of an earlier version in a folder, that holds these messages,
    each a sender, a name and a text. One that is only a text is the user's.
    One of version 3 or later has the parties of its messages, as the release
    that made it has them, which made one out of the version before in this
    order."""
    connection = driver.connect(folder / "memory.db", MEMORY_KEY)
    (folder / "memory.db").chmod(0o600)
    sqlite._configure(connection)
    for step in (VERSION_1, VERSION_2)[:version]:
        for statement in step:
            connection.execute(statement)
    if version > 1:
        connection.execute("INSERT INTO characters_rules VALUES (1, ?, ?)",
                           characters.RULES)
    connection.execute("PRAGMA application_id = 0x50414C43")
    connection.execute(f"PRAGMA user_version = {version}")
    connection.execute("BEGIN")
    connection.executemany(
        "INSERT INTO messages (key, time, utc_offset, sender, name, text, "
        "attachments) VALUES (?, '2026-12-07T10:15:00.000Z', 480, ?, ?, ?, "
        "'[]')", [(f"k{place}", *(("user", "Ines", message) if
                                  isinstance(message, str) else message))
                  for place, message in enumerate(messages, 1)])
    for step in (VERSION_3, VERSION_4, VERSION_5, VERSION_6, VERSION_7
                 )[:max(0, version - 2)]:
        for statement in step:
            connection.execute(statement)
    connection.execute("COMMIT")
    connection.close()


def make_first(folder, *texts):
    """A memory of version 1 in a folder, that holds these messages."""
    make_older(folder, 1, *texts)


def _database(folder):
    return SqliteDatabase(folder / "memory.db", lambda: MEMORY_KEY)


def _opened(folder):
    database = _database(folder)
    database.open()
    return database


def _version(path):
    """The version of a file, which is left as it is."""
    return driver.looked_at(path, MEMORY_KEY, schema.version_of)


def _names(folder):
    return sorted(path.name for path in folder.iterdir())


@pytest.fixture
def first(tmp_path):
    make_first(tmp_path, *TEXTS)
    assert _version(tmp_path / "memory.db") == 1
    return tmp_path


def _keeps_every_message(folder):
    """Opened by this release, the memory has the messages of version 1, and
    takes the next."""
    database = _opened(folder)
    memory = Memory(database, lambda: 4)
    for number, text in enumerate(TEXTS, 1):
        read = memory.read_message(f"message:{number}")["message"]
        assert (read["text"], read["time"]) == (
            text, "2026-12-07T18:15:00.000+08:00")
    # As before, and by character.
    for words, number in (("HARBOURS", 1), ("walk cafe", 2),
                          ("\u6771\u4eac", 3), ("\u99c5", 3)):
        [row] = memory.search_text(words)["rows"]
        assert row["id"] == f"message:{number}"
    assert memory.record_message(**said("k1", TEXTS[0]))["created"] is False
    assert memory.record_message(**said("next", "A boat"))[
        "message_id"] == "message:4"
    database.close()


def test_the_messages_of_an_older_memory_are_found_and_read_as_before(first):
    _keeps_every_message(first)
    assert _version(first / "memory.db") == schema.VERSION == 8
    assert _names(first) == [COPY, "memory.db"]


def test_the_whole_of_an_older_message_is_found_by_character(tmp_path):
    """What stands after a NUL in it too."""
    make_first(tmp_path, "a\x00 \u6771\u4eac\u99c5")
    database = _opened(tmp_path)
    assert len(Memory(database, lambda: 4).search_text("\u6771\u4eac")[
        "rows"]) == 1
    database.close()


def test_the_statements_of_a_version_are_never_edited():
    """What a release has made of a file is not changed by an edit of what
    made it. A change is a step of its own. Until version 8 is in a release,
    its statements may change here and in the code together; those of version
    7 may not, though none has had it."""
    assert schema.STEPS == (VERSION_1, VERSION_2, VERSION_3, VERSION_4,
                            VERSION_5, VERSION_6, VERSION_7, VERSION_8)


@pytest.mark.parametrize("text, form", [
    ("The harbour, 3.5 km, caf\xe9", ""), ("", ""), ("\x00", ""),
    ("\u6771\u4eac\u99c5\u3001\u5927\u962a-\u57ce",
     "\u6771 \u4eac \u99c5 | \u5927 \u962a | \u57ce |"),
    ("a\x00 \u0e19\u0e49\u0e33", "\u0e19 \u0e49 \u0e4d \u0e32 |"),
    ("2026\u5e74\u306biPhone J-POP\u304c",
     "2026 \u5e74 \u306b iPhone | J-POP \u304c |"),
    ("\uff12\uff10\uff12\uff16 \uff97\uff70\uff92\uff9d",
     "2026 | \u30e9 \u30fc \u30e1 \u30f3 |"), ("\u304b\u3099", "\u304c |"),
    ("1\xbd 10\xb2 \uff12\u2075 CO\u2082", "2\u2075 | CO2 |"),
    ("\u6771\n\u4eac\r\n\u99c5\n\n\u3067", "\u6771 \u4eac \u99c5 | \u3067 |"),
    ("\u1781\u17d2\u200b\u1798", "\u1781 \u17d2 \u1798 |"),
    ("har\xadbour", "harbour |"), ("a \u0926\u093f\u0928",
                                   "\u0926\u093f\u0928 |"),
    ("\u092e\u093e\u0901 \u095b\u0940", "\u092e\u093e\u0902 | \u091c\u0940 |"),
    ("\u0939\u093f\u0928\u094d\u0926\u0940",
     "\u0939\u093f\u0902\u0926\u0940 |"),
    ("boat, thanks\U0001f923 500\u20bd", "thanks | 500 |"),
    ("boat, 1\ufe0f\u20e3yes no2\u20e3", "1 | yes | no | 2 |"),
    ("\u0987\u09a8\u09cd\u09b8 \u0935\u0928\u094d\u0938 "
     "\u09b0\u0999\u09c7\u09b0 \u09b0\u0999 \u09b8\u09ce",
     "\u0987\u09a8\u09cd\u09b8 | \u0935\u0902\u0938 | "
     "\u09b0\u0999\u09c7\u09b0 | \u09b0\u0982 | \u09b8\u09a4\u09cd |"),
    ("\u0a2b\u0a3c\u0a3f\u0a32\u0a2e \u0a38\u0a3e\u0a3c\u0a32 "
     "\u0b13\u0b21\u0b3c\u0b3f\u0b06", "\u0a2b\u0a3f\u0a32\u0a2e | "
     "\u0a38\u0a3c\u0a3e\u0a32 | \u0b13\u0b21\u0b3f\u0b06 |"),
    ("\u0d05\u0d35\u0d28\u0d4d\u200d \u0d05\u0d35\u0d28\u0d4d "
     "\u0d05\u0d35\u0d7b\u0d31\u0d46", "\u0d05\u0d35\u0d7b | "
     "\u0d05\u0d35\u0d28\u0d4d | \u0d05\u0d35\u0d28\u0d4d\u0d31\u0d46 |")])
def test_what_by_character_makes_of_a_text_has_its_number(first, text, form):
    """The index of every record that is there was filled with it, so that a
    change of it takes the next number, and the index is filled again. The
    number costs no step, so that it goes up before a release too: a memory
    that this code made at any time says by which rules."""
    assert characters.RULES == (2, unicodedata.unidata_version)
    database = _opened(first)
    [held] = database._connection.execute(
        "SELECT by_character(CAST(? AS BLOB))", (text,)).fetchone()
    database.close()
    assert held == form.replace("|", "\ue000")


def test_an_older_memory_ends_with_the_schema_of_a_new_one(tmp_path):
    """Whichever version it is of."""
    held = []
    for version in range(8):
        folder = tmp_path / str(version)
        folder.mkdir()
        if version:
            make_older(folder, version, *TEXTS)
        database = _opened(folder)
        held.append((
            set(database._connection.execute(
                "SELECT type, name, tbl_name, sql FROM sqlite_master")),
            database._connection.execute(
                "SELECT * FROM characters_rules").fetchall(),
            *(database._connection.execute(f"PRAGMA {each}").fetchone()
              for each in ("application_id", "user_version",
                           "journal_mode"))))
        database.close()
    assert all(each == held[0] for each in held)
    assert len(held[0][0]) > 90


def test_the_copy_is_the_memory_as_it_was_and_opens_with_its_key(first):
    _opened(first).close()
    path = first / COPY
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    held = path.read_bytes()
    for plain in ("harbour", "walk", "Ines", "SQLite format", "CREATE",
                  "\u6771\u4eac"):
        assert plain.encode() not in held
    assert _version(path) == 1
    with pytest.raises(StorageUnavailable, match="key does not open"):
        driver.connect(path, "d4" * 32, reading=True)
    # Put back in the memory's place, it is upgraded as any other.
    path.replace(first / "memory.db")
    _keeps_every_message(first)


def test_a_copy_is_made_by_an_upgrade_alone(tmp_path):
    """And by neither the first start of a memory nor one after it."""
    for _ in range(2):
        _opened(tmp_path).close()
        assert _names(tmp_path) == ["memory.db"]


def test_one_copy_is_kept_and_the_next_upgrade_replaces_it(first):
    """With whatever a copy that was cut off left behind."""
    (first / COPY).write_bytes(b"The copy of an upgrade long ago")
    (first / f".{COPY}.new").write_bytes(b"Half of a copy" * 1_000)
    _opened(first).close()
    assert _version(first / COPY) == 1
    assert _names(first) == [COPY, "memory.db"]


def test_nothing_is_upgraded_that_the_copy_does_not_hold(first, monkeypatch):
    """Nobody can write from before the copy until the upgrade is made."""
    copied, refused = driver.copied, []

    def written_to(path, key, copy):
        other = driver.connect(path, key)
        other.execute("PRAGMA busy_timeout = 0")
        with pytest.raises(driver.Error, match="locked") as error:
            other.execute("BEGIN IMMEDIATE")
        refused.append(error)
        other.close()
        copied(path, key, copy)

    monkeypatch.setattr(driver, "copied", written_to)
    _opened(first).close()
    assert len(refused) == 1


def test_an_upgrade_that_another_made_meanwhile_is_not_made_again(first):
    """After the version was read, and before the file was this one's to
    write: it is read again then."""
    connection = driver.connect(first / "memory.db", MEMORY_KEY)
    sqlite._configure(connection)

    class Late:
        in_transaction = property(lambda self: connection.in_transaction)

        def execute(self, statement):
            if statement == "BEGIN IMMEDIATE":
                _opened(first).close()
            return connection.execute(statement)

    schema.upgrade(Late(), lambda: None)
    connection.close()
    _keeps_every_message(first)


# An index that was made by other rules.

NOW = characters.RULES


def _index(database):
    """All that the second index of each kind holds, and the rules by which
    the file says that it was made."""
    connection = database._connection
    held = {"rules": connection.execute(
        "SELECT form, unicode FROM characters_rules").fetchall()}
    for table, in connection.execute(
            "SELECT name FROM sqlite_master WHERE sql LIKE 'CREATE VIRTUAL%' "
            "AND name LIKE '%characters'").fetchall():
        connection.execute(f"CREATE VIRTUAL TABLE temp.held USING fts5vocab "
                           f"(main, {table}, instance)")
        held[table] = connection.execute(
            "SELECT doc, col, offset, term FROM temp.held "
            "ORDER BY doc, col, offset").fetchall()
        connection.execute("DROP TABLE temp.held")
    return held


def _told(database, text, *mentions):
    """Write an episode of the first message, which is about these
    mentions."""
    with database.writing() as unit:
        unit.add_episode(NewEpisode(
            1, "said", False, "user", text, None, None, (1,), {},
            dict.fromkeys(mentions, True)), date(2026, 12, 7), None)


def _joined(database, text, version, *episodes):
    """Write a version of the one event there is, which joins these
    episodes."""
    with database.writing() as unit:
        for episode in episodes:
            unit.connection.execute("INSERT INTO event_episodes VALUES (1, ?, "
                                    "?)", (version, episode))
        unit.connection.execute(
            "INSERT INTO event_versions (event, version, made_at, "
            "made_offset, made_by, made_from, text) VALUES (1, ?, "
            "'2026-12-07T10:15:00.000Z', 480, 'decide_event', ?, ?)",
            (version, version - 1 or None, text))


def _told_of(memory, word):
    """The episodes that a search for a word finds."""
    return [row["id"] for row in memory.search_text(word, ["episode"])["rows"]]


def _made_by(folder, monkeypatch, rules):
    """A memory in a folder, made by the code of these rules, and what its
    index holds. By others than today's a character in Tokyo's name is no
    letter, as one that Unicode has not assigned yet is none, so that it
    divides the name; and each record has a word that it has not today."""
    folder.mkdir()
    indexed = characters.indexed
    with monkeypatch.context() as patched:
        if rules != NOW:
            patched.setattr(characters, "RULES", rules)
            patched.setattr(characters, "indexed", lambda text: "%s older" %
                            indexed(text.replace("\u6771", "\ufffd")))
        database = _opened(folder)
        memory = Memory(database, lambda: 4)
        for place, text in enumerate((*TEXTS, "\u4eac", "a\x00 \u6771\u4eac")):
            memory.record_message(**said(f"k{place}", text))
        memory.keep_moment("A boat \u4eac", "Why")
        memory.keep_moment("\u6771\u4eac", "Why", "moment:1")
        memory.keep_moment("\u6771", "\u4eac")
        with database.writing() as unit:
            unit.add_run(RUN)
            unit.keep_day_start(DayStart(4, "default"))
        _told(database, TOKYO, "\u4eac", "a", TOKYO)
        _told(database, "A boat", "\u6771", "\u4eac")
        for _ in range(2):
            _told(database, "Joined", "a")
        _joined(database, "A boat \u4eac", 1, 3, 4)
        _joined(database, TOKYO, 2, 3, 4)
        held = _index(database)
        database.close()
    return held


@pytest.mark.parametrize("rules", [
    (NOW[0], "1.0.0"), (NOW[0], "99.0.0"), (NOW[0] - 1, NOW[1]),
    (NOW[0] + 1, NOW[1])])
def test_an_index_made_by_other_rules_is_made_anew(tmp_path, monkeypatch,
                                                   rules):
    """As it is opened by a Python with a later Unicode or an earlier one, or
    by another release: it then holds what the index of a memory made by it
    does, for every kind of record, and finds what was written."""
    folder, now = tmp_path / "other", _made_by(tmp_path / "now", monkeypatch,
                                               NOW)
    before = _made_by(folder, monkeypatch, rules)
    assert before["rules"] == [rules] and now["rules"] == [NOW]
    assert all(before[index] != held for index, held in now.items())
    # Every such index that the schema has is one of those that are filled.
    assert {*now} == {"rules", *(f"{kind}_characters"
                                 for kind in schema._TEXTS)}
    database = _opened(folder)
    assert _index(database) == now
    memory = Memory(database, lambda: 4)
    assert {row["id"] for row in memory.search_text("\u6771\u4eac")["rows"]} \
        == {"message:3", "message:5", "moment:1", "episode:1", "event:1"}
    # Of the names too, of which none runs into the next.
    assert _told_of(memory, TOKYO) == ["episode:1"]
    assert _told_of(memory, "\u4eac") == ["episode:1", "episode:2"]
    # What is written next is found too, and the next start changes nothing.
    memory.record_message(**said("next", "\u6771\u4eac"))
    assert len(memory.search_text("\u6771\u4eac")["rows"]) == 6
    _told(database, "A boat", TOKYO)
    assert sorted(_told_of(memory, TOKYO)) == ["episode:1", "episode:5"]
    database.close()
    # No record was changed, and no copy is made.
    assert _names(folder) == ["memory.db"]


def test_an_index_made_by_the_same_rules_is_left_as_it_is(tmp_path,
                                                          monkeypatch):
    held = _made_by(tmp_path / "now", monkeypatch, NOW)
    monkeypatch.setattr(characters, "indexed", lambda text: "another")
    path = tmp_path / "now" / "memory.db"
    before = path.read_bytes()
    database = _opened(path.parent)
    assert _index(database) == held
    database.close()
    assert path.read_bytes() == before


def test_an_index_that_could_not_be_made_anew_is_the_one_there_was(
        tmp_path, monkeypatch):
    """Whole, with its rules, and the next start makes it."""
    now = _made_by(tmp_path / "now", monkeypatch, NOW)
    folder = tmp_path / "other"
    before = _made_by(folder, monkeypatch, (0, "14.0.0"))
    indexed, made = characters.indexed, []

    def stopped(text):
        made.append(text)
        return indexed(text) if len(made) < 7 else 1 / 0

    with monkeypatch.context() as patched:
        patched.setattr(characters, "indexed", stopped)
        with pytest.raises(StorageUnavailable):
            _opened(folder)
    assert len(made) == 7
    connection = driver.connect(folder / "memory.db", MEMORY_KEY)
    assert _index(SimpleNamespace(_connection=connection)) == before
    connection.close()
    database = _opened(folder)
    assert _index(database) == now
    database.close()


# A stop, and a disk with no room.

# Where a start is killed: as the copy is being written, once it has its
# name, in the middle of the upgrade, and just before it is committed.
KILLED = {
    "in the copy": """
        connect = driver.connect
        journal = Path(sys.argv[1] + "-journal")
        def connected(path, key, *, reading=False):
            connection = connect(path, key, reading=reading)
            if reading:
                connection.set_progress_handler(
                    lambda: journal.exists() and os._exit(9), 1)
            return connection
        driver.connect = connected""",
    "after the copy": """
        keep = SqliteDatabase._keep_copy
        def killed(self, key):
            keep(self, key)
            os._exit(9)
        SqliteDatabase._keep_copy = killed""",
    "in the upgrade": """
        schema.STEPS = (*schema.STEPS[:-1], (*schema.STEPS[-1][:-1],
                        "SELECT killed()", schema.STEPS[-1][-1]))""",
    "at its end": """
        schema.STEPS = (*schema.STEPS[:-1], (*schema.STEPS[-1],
                        "SELECT killed()"))"""}


@pytest.mark.parametrize("where", KILLED)
def test_a_start_killed_on_the_way_leaves_the_older_memory(first, where):
    """The next start goes on from there."""
    script = f"""if True:
        import os, sys
        from pathlib import Path
        sys.path[:0] = {[str(Path(driver.__file__).parents[3])]!r}
        from palace.outbound import sqlite
        from palace.outbound.sqlite import SqliteDatabase, driver, schema
        configure = sqlite._configure
        def configured(connection):
            configure(connection)
            connection.create_function("killed", 0, lambda: os._exit(9))
        sqlite._configure = configured
        {KILLED[where].strip()}
        SqliteDatabase(Path({str(first / "memory.db")!r}),
                       lambda: {MEMORY_KEY!r}).open()"""
    unfinished = first / f".{COPY}.new"
    assert subprocess.run([sys.executable, "-c", script, str(unfinished)],
                          timeout=60).returncode == 9
    assert _version(first / "memory.db") == 1
    # The copy is whole or is not there.
    if where == "in the copy":
        assert not (first / COPY).exists() and unfinished.exists()
    else:
        assert _version(first / COPY) == 1
    _keeps_every_message(first)
    assert _version(first / COPY) == 1
    assert _names(first) == [COPY, "memory.db"]


def _no_room_for_the_copy(monkeypatch, limit):
    """The copy's own writes fail, past the largest file this process may
    write for a while."""
    copied = driver.copied

    def cut_short(*given):
        limit(3 * 4096)
        try:
            copied(*given)
        finally:
            limit(None)

    monkeypatch.setattr(driver, "copied", cut_short)


def _a_full_disk_for_the_copy(monkeypatch, limit):
    """What SQLite does and leaves on a disk with no room, as was seen on
    one: no test can fill a disk."""
    connect = driver.connect

    class Full:
        def __init__(self, connection):
            self.close = connection.close

        def execute(self, statement, given):
            assert statement == "VACUUM INTO ?"
            for left in given[0], f"{given[0]}-journal":
                Path(left).write_bytes(b"half of it" * 1_000)
            error = driver.Error("database or disk is full")
            error.sqlite_errorcode = 13
            raise error

    looks = []

    def connected(path, key, *, reading=False):
        """The first to read looks at the file, and the second copies it."""
        connection = connect(path, key, reading=reading)
        looks.append(reading)
        return Full(connection) if looks.count(True) == 2 else connection

    monkeypatch.setattr(driver, "connect", connected)


def _no_room_for_the_upgrade(monkeypatch, limit):
    """The memory itself takes no page more."""
    configure = sqlite._configure

    def configured(connection):
        configure(connection)
        pages = connection.execute("PRAGMA page_count").fetchone()[0]
        connection.execute(f"PRAGMA max_page_count = {pages}")

    monkeypatch.setattr(sqlite, "_configure", configured)


@pytest.fixture
def limit():
    """Sets the largest file this process may write, or for None takes that
    limit away."""
    soft, hard = resource.getrlimit(resource.RLIMIT_FSIZE)

    def limit(most):
        resource.setrlimit(resource.RLIMIT_FSIZE, (
            soft if most is None else most, hard))

    yield limit
    limit(None)


@pytest.mark.parametrize("no_room, reason, left", [
    (_no_room_for_the_copy, "failed", ["memory.db"]),
    (_a_full_disk_for_the_copy, "disk_full", ["memory.db"]),
    (_no_room_for_the_upgrade, "disk_full", [COPY, "memory.db"])])
def test_a_disk_with_no_room_leaves_the_older_memory_and_says_so(
        first, monkeypatch, limit, no_room, reason, left):
    """Every call says why, and with room again the next start goes on."""
    no_room(monkeypatch, limit)
    database = _database(first)
    with pytest.raises(StorageUnavailable) as told:
        database.open()
    assert told.value.reason == reason
    with pytest.raises(Failure) as failure:
        Memory(database, lambda: 4).search_text("harbour")
    assert (failure.value.kind, failure.value.reason) == (
        "storage_unavailable", reason)
    monkeypatch.undo()
    assert _version(first / "memory.db") == 1
    assert _names(first) == left
    _keeps_every_message(first)


def test_a_copy_that_cannot_be_written_leaves_the_older_memory(first):
    (first / f".{COPY}.new").mkdir()
    with pytest.raises(StorageUnavailable, match="the copy that is kept"
                       ) as told:
        _opened(first)
    assert told.value.reason == "no_access"
    assert _version(first / "memory.db") == 1


def test_a_copy_that_does_not_open_stops_the_upgrade(first, monkeypatch):
    """And the copy before it stays."""
    (first / COPY).write_bytes(b"The copy of an upgrade long ago")
    monkeypatch.setattr(driver, "copied", lambda path, key, copy:
                        copy.write_bytes(os.urandom(8192)))
    with pytest.raises(StorageUnavailable):
        _opened(first)
    assert _version(first / "memory.db") == 1
    assert (first / COPY).read_bytes() == b"The copy of an upgrade long ago"
    assert _names(first) == [COPY, "memory.db"]
