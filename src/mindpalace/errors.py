"""The errors Mind Palace raises to its caller.

Every one is a MindPalaceError. No error of a database or its driver
reaches the caller: an adapter translates each into one of these, so the
caller depends on Mind Palace alone. Three also carry the standard base a
caller would catch anyway: an invalid key is a ValueError, a re-entered
call a RuntimeError, and an unknown ID a KeyError."""


class MindPalaceError(Exception):
    """The base of every error Mind Palace raises."""


class InvalidKeyError(MindPalaceError, ValueError):
    """The key is not 64 hexadecimal digits. Raised before anything is
    made, and its message never repeats the key."""


class WrongKeyError(MindPalaceError):
    """The key does not open the database. An encrypted file cannot tell a
    wrong key from a file that is not a database, so this covers both. The
    data is left as it was."""


class SchemaVersionError(MindPalaceError):
    """The database is not one this version of Mind Palace can open: a
    newer version's, an earlier Mind Palace's, or another program's. It is
    left unchanged."""


class ClosedError(MindPalaceError):
    """The memory has been closed."""


class ReentryError(MindPalaceError, RuntimeError):
    """A call entered Mind Palace from the thread that already holds its
    lock, as when one operation calls another. Raised at once, since
    waiting for the lock would never end."""


class WriteRefusedError(MindPalaceError):
    """A write was refused: it would change or delete the record, set a
    field a second time, or break a rule of the record. The message gives
    the reason."""


class StorageError(MindPalaceError):
    """The database failed for a reason other than a refused write: it was
    busy for too long, full, unreadable or corrupt."""


class NotFoundError(MindPalaceError, KeyError):
    """No row has the ID given: a task, a consolidation, a message or a
    row of the record. Shown as its message, without the quotes a KeyError
    puts round it."""

    def __str__(self):
        return str(self.args[0]) if self.args else ""
