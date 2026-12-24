"""The schema of memory.db: its tables, the rules the schema itself holds,
and its full-text indexes, from each version to the next.

The file is marked as this service's by its application_id, and its
user_version is the schema's version. STEPS has for each version the
statements that make it out of the version before, the first out of an empty
file. A new file takes every step and an older one those it lacks, so that
both end alike, and whatever it takes is one transaction. A step that a
release has had is never edited: what changes is a step of its own. A file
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

Every kind of record that is searched, messages and moments, is a table or a
view with id, time and utc_offset, and has two full-text indexes, each named
for it and each without a copy of the text: _text holds the text as it is,
and _characters the form characters.py gives it, for what the first does not
hold as it reads. A trigger writes both in the transaction of the row. The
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
upgrade where there is one. So a change of those rules needs no step."""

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

STEPS = (_VERSION_1, _VERSION_2)

VERSION = len(STEPS)

# The text of a record of each kind, as its triggers give it to the second
# index of that kind.
_TEXTS = {"messages": "text", "moments": "what || char(10, 10) || note"}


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
    for kind, text in _TEXTS.items():
        index = f"{kind}_characters"
        connection.execute(
            f"INSERT INTO {index} ({index}) VALUES ('delete-all')")
        connection.execute(
            f"INSERT INTO {index} (rowid, text) "
            f"SELECT id, by_character(CAST({text} AS BLOB)) FROM {kind}")
    connection.execute("REPLACE INTO characters_rules (one, form, unicode) "
                       "VALUES (1, ?, ?)", characters.RULES)
