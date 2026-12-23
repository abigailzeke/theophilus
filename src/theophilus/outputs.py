"""The files under OUTPUTS, the folder the agent writes what it makes for
the user to, as the App lists them: a read model over the Files port.

outputs_page gives a page of them, newest first by when each was last
changed, then by ID, at most OUTPUTS_PAGE, with the cursor of the page
after it. Each is the one object a file is given as everywhere, with
what a list adds, its own cursor among it: its place in the order, to the
nanosecond, by which the App puts a page read again over what it holds.
Its ID, output_id of its path, is what the App tells one
file of the list from another by, and what orders files changed at one
instant; no route takes it. Whether a file can be opened is decided from
its bytes by the rules a file presented is held to
(theophilus.file_types): its name, its size, and what its bytes are. Only
the files of the page are read, each once. output_opened opens a listed
file by its path for its bytes to be served, as a message's file is, held
to the same rules. Both read nothing but through the port, and keep
nothing."""

import hashlib
import re
from datetime import datetime, timezone
from pathlib import PurePosixPath
from typing import Any

from theophilus import file_types
from theophilus.file_types import FileRefused, Found, found_in, is_name
from theophilus.ports.files import OUTPUTS, Files, Opened, Output

# The files of a page.
OUTPUTS_PAGE = 50

# The bytes read at a time, of a file whose type is decided.
PIECE = 64 * 1024

# The hexadecimal digits of a listed file's ID.
ID_DIGITS = 16

# A file's cursor, its place in the order: when it was changed, in
# nanoseconds since 1970, and its ID. A page is asked for by the cursor of
# the last file before it.
_CURSOR = re.compile(rf"(-?[0-9]{{1,20}})\.([0-9a-f]{{{ID_DIGITS}}})")


class UnknownPage(Exception):
    """A cursor not of the form a page gives."""


def output_id(path: str) -> str:
    """The ID of the file under OUTPUTS at path, relative to the Workspace:
    the first ID_DIGITS hexadecimal digits of the SHA-256 of the path, the
    same for the same path from one start to the next."""
    return hashlib.sha256(path.encode("utf-8", "surrogateescape")) \
        .hexdigest()[:ID_DIGITS]


def cursor_of(output: Output) -> str:
    """The cursor of a file under OUTPUTS: its place in the order."""
    return f"{output.changed}.{output_id(output.path)}"


def outputs_page(files: Files, before: str | None = None) -> dict[str, Any]:
    """Return {"files", "before"}: the files after the cursor before, or
    from the newest with none, at most OUTPUTS_PAGE, each as output_shown
    gives it; and the cursor of the next page, or None when no file is
    left after this one. A file gone between its listing and its reading
    is left out. Raises UnknownPage for a cursor not of the form a page
    gives."""
    after = None if before is None else _place(before)
    listed = sorted(((_place(cursor_of(each)), each)
                     for each in files.outputs()), key=lambda pair: pair[0])
    if after is not None:
        listed = [pair for pair in listed if pair[0] > after]
    page = [output for _, output in listed[:OUTPUTS_PAGE]]
    shown = [output_shown(files, output) for output in page]
    return {"files": [each for each in shown if each is not None],
            "before": cursor_of(page[-1]) if len(listed) > len(page)
            else None}


def output_shown(files: Files, output: Output) -> dict[str, Any] | None:
    """Return a file under OUTPUTS as the App lists it, or None when it
    cannot be opened to be read: {"id", "name", "media_type", "bytes",
    "width", "height", "direction", "folder", "changed", "cursor",
    "refused"}.

    The first seven are a file's object, as a presented file's: its name
    is its path's last part, its type and its size what its bytes were
    found to be, and its direction "presented". folder is the path of the
    folder it lies in under OUTPUTS, or "" for OUTPUTS itself; changed,
    when it was last changed, to the second, in ISO 8601 with its offset;
    cursor, its place in the order, as cursor_of gives it; and refused,
    None, or the kind of refusal, a word of file_types, for a file that
    cannot be opened, whose type is then None, its size its folder's, and
    its sides None."""
    path = PurePosixPath(output.path)
    name = path.name
    found: Found | None = None
    refused: str | None = None
    try:
        found = _found(files, output, name)
    except FileRefused as refusal:
        refused = refusal.kind
    except _Gone:
        return None
    return {"id": output_id(output.path), "name": name,
            "media_type": found.media_type if found else None,
            "bytes": found.bytes if found else output.bytes,
            "width": found.width if found else None,
            "height": found.height if found else None,
            "direction": "presented",
            "folder": "/".join(path.parent.relative_to(OUTPUTS).parts),
            "changed": datetime.fromtimestamp(
                output.changed // 10 ** 9, timezone.utc).isoformat(),
            "cursor": cursor_of(output),
            "refused": refused}


def output_opened(files: Files, path: str) -> tuple[Opened, Found, str] | str:
    """Open the file under OUTPUTS at path, relative to the Workspace, with
    what its bytes are and its name, for its bytes to be served from the
    start of its stream; or return GONE or NOT_A_FILE, as the port's
    open_output does. Raises FileRefused, with the stream closed, for a
    file that cannot be opened by the rules a listed one is held to, and
    OSError for one that cannot be read."""
    name = PurePosixPath(path).name
    opened = files.open_output(path)
    if isinstance(opened, str):
        return opened
    try:
        _refused(name, opened.bytes)
        found = found_in(name, opened.stream, PIECE)
        opened.stream.seek(0)
    except BaseException:
        opened.stream.close()
        raise
    return opened, found, name


class _Gone(Exception):
    """A file listed that could not be opened to be read."""


def _refused(name: str, size: int) -> None:
    """Raise FileRefused for a file refused before its bytes are read: by
    its name, or by its size."""
    if not is_name(name):
        raise FileRefused(file_types.BAD_NAME)
    if size > file_types.MOST_BYTES:
        raise FileRefused(file_types.TOO_LARGE)


def _found(files: Files, output: Output, name: str) -> Found:
    """What a listed file is, from its bytes. Raises FileRefused, or _Gone
    when it cannot be opened."""
    _refused(name, output.bytes)
    try:
        opened = files.open_output(output.path)
    except OSError:
        raise _Gone() from None
    if isinstance(opened, str):
        raise _Gone()
    with opened.stream as stream:
        return found_in(name, stream, PIECE)


def _place(cursor: str) -> tuple[int, str]:
    """What a cursor sorts by, the newest first. Raises UnknownPage."""
    matched = _CURSOR.fullmatch(cursor)
    if matched is None:
        raise UnknownPage(cursor)
    return -int(matched.group(1)), matched.group(2)
