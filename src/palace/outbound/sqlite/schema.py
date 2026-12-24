"""Version 1 of memory.db: its tables, the rules the schema itself holds,
and its full-text index.

The file is marked as this service's by its application_id, and its
user_version is the schema's version. An empty file is built whole in one
transaction. A file of another version, or of another program, is refused as
it is.

messages is the session log, one row a message, in the order they arrived:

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
is written by a trigger in the transaction of the row."""

from palace.outbound.sqlite.driver import Connection
from palace.ports.db import (
    OTHER_PROGRAM,
    OTHER_VERSION,
    StorageUnavailable,
)

# "PALC", in the header of every file of this service.
APPLICATION_ID = 0x50414C43

VERSION = 1

# English stemming over words in Unicode, with accents dropped. An index and
# whatever is compared with it are made with the same one.
TOKENIZE = "tokenize = 'porter unicode61 remove_diacritics 2'"

STATEMENTS = (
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


def is_empty(connection: Connection) -> bool:
    """Whether the file is empty, and to be built. It only reads. Raises
    StorageUnavailable for a file this release does not open."""
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    owner = connection.execute("PRAGMA application_id").fetchone()[0]
    if not version and not owner and not connection.execute(
            "SELECT count(*) FROM sqlite_master").fetchone()[0]:
        return True
    if owner != APPLICATION_ID:
        raise StorageUnavailable(OTHER_PROGRAM,
                                 "its file is another program's")
    if version > VERSION:
        raise StorageUnavailable(OTHER_VERSION,
                                 "its file was written by a newer release")
    if version < VERSION:
        raise StorageUnavailable(OTHER_VERSION,
                                 "its file is of a version this release does "
                                 "not open")
    return False


def build(connection: Connection) -> None:
    """Build this version in an empty file, in one transaction, so that a
    build that is stopped leaves the file empty."""
    connection.execute("BEGIN IMMEDIATE")
    try:
        for statement in STATEMENTS:
            connection.execute(statement)
        connection.execute(f"PRAGMA application_id = {APPLICATION_ID}")
        connection.execute(f"PRAGMA user_version = {VERSION}")
        connection.execute("COMMIT")
    except BaseException:
        if connection.in_transaction:
            connection.execute("ROLLBACK")
        raise
