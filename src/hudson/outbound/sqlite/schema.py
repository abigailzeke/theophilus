"""The schema of the store's file, as this release has it.

The file is marked as this service's by its application_id, and its
user_version is the schema's version. The schema of a release is fixed once
it is out: what changes after it is a step from its version to the next."""

from hudson.outbound.sqlite.driver import Connection
from hudson.ports.store import KEY_OR_FILE, NEWER_VERSION, StoreUnavailable

# "Huds" in ASCII.
APPLICATION_ID = 0x48756473

VERSION = 1

# A time is text, in UTC to the millisecond, so that the text of an earlier one
# comes before that of a later.
_STATEMENTS = (
    """CREATE TABLE records (
        tool TEXT NOT NULL,
        number INTEGER NOT NULL CHECK (number >= 1),
        revision INTEGER NOT NULL CHECK (revision >= 1),
        held TEXT NOT NULL CHECK (json_valid(held)),
        made TEXT NOT NULL,
        changed TEXT NOT NULL,
        PRIMARY KEY (tool, number)
    ) STRICT""",
    """CREATE TABLE answers (
        tool TEXT NOT NULL,
        call TEXT NOT NULL,
        asked BLOB NOT NULL,
        came_to TEXT NOT NULL CHECK (json_valid(came_to)),
        until TEXT NOT NULL,
        PRIMARY KEY (tool, call)
    ) STRICT""",
    # The last number that each tool gave, whether its record is still there or
    # not.
    """CREATE TABLE numbers (
        tool TEXT NOT NULL PRIMARY KEY,
        last INTEGER NOT NULL CHECK (last >= 1)
    ) STRICT""",
    f"PRAGMA application_id = {APPLICATION_ID}",
    f"PRAGMA user_version = {VERSION}",
)


def make(connection: Connection) -> None:
    """Make the schema in an empty file, in one transaction."""
    connection.execute("BEGIN IMMEDIATE")
    for statement in _STATEMENTS:
        connection.execute(statement)
    connection.execute("COMMIT")


def look(connection: Connection) -> None:
    """See that the file is a store of this release's version, and only read
    it. Raises StoreUnavailable."""
    [[mark]] = connection.execute("PRAGMA application_id").fetchall()
    [[version]] = connection.execute("PRAGMA user_version").fetchall()
    if mark != APPLICATION_ID or version < 1:
        raise StoreUnavailable(KEY_OR_FILE)
    if version > VERSION:
        raise StoreUnavailable(NEWER_VERSION)


def write_nothing(connection: Connection) -> None:
    """See that the file can be written: write its version, as it stands, and
    take that back, so that the journal of a write is made and filled beside
    the file, and the file is left as it was, byte for byte. Raises the
    driver's own error."""
    connection.execute("BEGIN")
    try:
        connection.execute(f"PRAGMA user_version = {VERSION}")
    finally:
        # Some failures have ended it already.
        if connection.in_transaction:
            connection.execute("ROLLBACK")
