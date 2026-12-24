"""The Files port: the interface that keeps the bytes of the files messages
carry, with the Workspace behind it.

A sent file, one the user sends with a message, is stored by Theophilus
under UPLOADS in the Workspace, as uploads/<yyyy-mm-dd>/<id>.<extension>:
the day it was received, its ID, ID_DIGITS hexadecimal digits that new_id
makes, and the extension of the type its bytes were found to be. It is
written as its bytes arrive, to a temporary file in its folder, and given
its name once whole, never in place of another file, readable and
writable by its owner only. It then waits for its message, and the folder
says so itself, by the temporary name the file has too until keep takes it
away. So whether a message was ever to carry a file is known from the file,
whatever becomes of what was recorded of it, and only one that waits is
ever removed. A presented file, one the agent makes, stays
where the agent wrote it, anywhere in the Workspace but under UPLOADS,
and is presented to the user from there. OUTPUTS is the folder the agent
is told to write what it makes for the user to.

Every path the port takes and gives is relative to the Workspace, with "/"
between its parts; a path it takes may also be absolute. A path names a
file only when it is a regular file, not a link, whose real path lies
inside the Workspace's real path. A link, a folder, anything else that is
not a regular file, a path that leads outside the Workspace and one that
is missing name none, and are never opened or removed. remove removes a
sent file that waits, alone: one that a message was to carry is the user's
to remove, and a presented one the agent's own. Whether a file lies
under UPLOADS is decided by the folder it lies in on disk, never by how a
path spells it, since a file system that ignores case or folds Unicode
takes more than one spelling of the same folder. An UPLOADS that is a link
is no folder of the Workspace's own, and holds no sent file.

The files under OUTPUTS are listed, opened and removed by one rule, by
outputs, open_output and remove_output. The path is one is_output takes,
which names nothing hidden; what is there is a regular file, not a link;
and its real path lies under the Workspace's real path followed by
/OUTPUTS/, the rule by which a write there is allowed unasked. An OUTPUTS
that is a link, like an UPLOADS that is one, is no folder of the
Workspace's own, and holds none. Removing one is the user's own act, and
for good: no folder, no link and nothing elsewhere is ever removed so, and
a folder left empty is left.

A store cut off, by a crash among other causes, can leave its temporary
file behind, with no other name; clear_unfinished removes every one, and is
called at start, before any file is stored. The port reads no file's
content but to give it, and keeps nothing of it."""

import re
import secrets
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import BinaryIO, Protocol, runtime_checkable

# The folder of the sent files, in the Workspace.
UPLOADS = "uploads"

# The folder of what the agent makes for the user, in the Workspace.
OUTPUTS = "outputs"

# What came of opening or removing a file under OUTPUTS: it was removed;
# nothing was there; what was there is no file that may be opened or removed
# so; or it is there and cannot be read.
REMOVED = "removed"
GONE = "gone"
NOT_A_FILE = "not_a_file"
NOT_READ = "not_read"

# A file's ID: so many hexadecimal digits, which new_id makes at random.
ID_DIGITS = 16
_ID = re.compile(f"[0-9a-f]{{{ID_DIGITS}}}")


def new_id() -> str:
    """Return a new file's ID: ID_DIGITS hexadecimal digits, at random."""
    return secrets.token_hex(ID_DIGITS // 2)


def is_id(value: object) -> bool:
    """Whether value has the form of a file's ID that new_id makes."""
    return isinstance(value, str) and _ID.fullmatch(value) is not None


def is_output(path: object) -> bool:
    """Whether path, relative to the Workspace, names a place under OUTPUTS
    by its own parts: OUTPUTS, then one part or more, none of them empty or
    beginning with a dot, with no NUL. So neither "." nor ".." is ever one,
    and a hidden file, or one in a hidden folder, as .DS_Store and what lies
    in .git are, is in no list, and is neither opened nor removed."""
    if not isinstance(path, str) or "\x00" in path:
        return False
    top, *parts = path.split("/")
    return top == OUTPUTS and bool(parts) and \
        not any(not part or part.startswith(".") for part in parts)


@dataclass(frozen=True)
class Opened:
    """A file opened for reading: its bytes, as a stream its caller reads,
    may seek back to its start, and closes; its size, in bytes; and when it
    was last changed, in nanoseconds since 1970, as its folder holds it."""
    stream: BinaryIO
    bytes: int
    changed: int


@dataclass(frozen=True)
class Output:
    """A file under OUTPUTS: its path, relative to the Workspace; its size,
    in bytes; and when it was last changed, in nanoseconds since 1970, as
    its folder holds it."""
    path: str
    bytes: int
    changed: int


@runtime_checkable
class Files(Protocol):
    """The Files port."""

    def store(self, pieces: Iterable[bytes], id: str, extension: str,
              day: date) -> str:
        """Store a sent file, which then waits for its message, and return
        its path, uploads/<day>/<id>.<extension>.

        pieces are its bytes, in order, written as they come. When reading
        them raises, the temporary file is removed and what was raised is
        raised again, so nothing is stored. A stored file never replaces
        another: FileExistsError is raised, and nothing stored, when a file
        already holds its name. Raises ValueError for an ID not of
        new_id's form or an extension that is not 1 to 10 lower-case
        letters and digits, and OSError when the folder cannot be written,
        or when UPLOADS or the day's folder is a link or not a folder of
        the Workspace's own."""
        ...

    def resolve(self, path: str) -> str | None:
        """Return the path of the regular file a path names, relative to
        the Workspace, from its real path; or None when it names none."""
        ...

    def open(self, path: str) -> Opened | None:
        """Open the regular file a path names, for reading, or return None
        when it names none or cannot be opened. The file opened is the one
        resolved: a link put in its place meanwhile is never followed."""
        ...

    def sent(self, path: str) -> bool:
        """Whether a path names a sent file: a regular file whose first
        folder in the Workspace is, on disk, the Workspace's own UPLOADS,
        however the path spells it. False when it names no file."""
        ...

    def keep(self, path: str) -> bool:
        """Have a sent file wait no longer, as a message is about to carry
        it, and return whether it waited. From then on it is never removed.
        Raises OSError when that cannot be done, or cannot be told, as in a
        folder that cannot be written to or entered."""
        ...

    def remove(self, path: str) -> bool:
        """Remove the file a path names, and return True; return False
        when it names none, or names one that is not sent, or one that does
        not wait for its message."""
        ...

    def outputs(self, newest: int | None = None) -> tuple[Output, ...]:
        """Return every regular file under OUTPUTS, at any depth, in the
        order of their paths: none when OUTPUTS is missing, a link, or not
        a folder of the Workspace's own. A link under it is never followed,
        and a file whose path is_output does not take, or whose real path
        does not lie under the Workspace's real path followed by /OUTPUTS/,
        is never listed.

        Given newest, at least 1, return only so many, those last changed
        the latest, the newest first; and with them every other changed at
        the same instant as the last, so that whoever asks may order those
        of one instant. It costs less than the whole list, since no more is
        asked of the files left out than when each was changed."""
        ...

    def open_output(self, path: str) -> Opened | str:
        """Open the file under OUTPUTS at path, relative to the Workspace,
        for reading; or return GONE when nothing is there; NOT_A_FILE, when
        path is not one is_output takes, or what is there is a folder, a
        link, anything else that is not a regular file, or a file whose
        real path does not lie under the Workspace's real path followed by
        /OUTPUTS/; and NOT_READ when it is there and cannot be opened. The
        file opened is the one found so: a link put in its place meanwhile
        is never followed."""
        ...

    def remove_output(self, path: str) -> str:
        """Remove the file under OUTPUTS at path, relative to the
        Workspace, for good, with no Trash, and return REMOVED; or return
        GONE or NOT_A_FILE, removing nothing, as open_output does. A folder
        the file leaves empty is left. Raises OSError when the file cannot
        be removed."""
        ...

    def clear_unfinished(self) -> int:
        """Remove the temporary file of every store that was cut off, and
        return how many. One whose file waits for its message is left.
        Called at start, before any file is stored."""
        ...
