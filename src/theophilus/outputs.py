"""The files under OUTPUTS, the folder the agent writes what it makes for
the user to, as the App lists them: a read model over the Files port.

outputs_page gives a page of them, newest first by when each was last
changed, then by ID, at most OUTPUTS_PAGE, with the cursor of the page
after it. Each is the one object a file is given as everywhere, with
what a list adds. Whether a file can be opened is decided from its bytes
by the rules a file presented is held to (theophilus.file_types): its
name, its size, and what its bytes are. Only the files of the page are
read, each once. output_served opens a listed file by its ID for its
bytes to be served, as a message's file is, held to the same rules. Both
read nothing but through the port, and keep nothing."""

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

# A cursor: when the last file of a page was changed, in nanoseconds since
# 1970, and its ID.
_CURSOR = re.compile(r"(-?[0-9]{1,20})\.([0-9a-f]{16})")


class UnknownCursor(Exception):
    """A cursor not of the form a page gives."""


def outputs_page(files: Files, before: str | None = None) -> dict[str, Any]:
    """Return {"files", "before"}: the files after the cursor before, or
    from the newest with none, at most OUTPUTS_PAGE, each as output_shown
    gives it; and the cursor of the next page, or None when no file is
    left after this one. A file gone between its listing and its reading
    is left out. Raises UnknownCursor for a cursor not of the form a page
    gives."""
    after = None if before is None else _cursor(before)
    listed = sorted(files.outputs(), key=lambda each: (-each.changed,
                                                       each.id))
    if after is not None:
        listed = [each for each in listed
                  if (-each.changed, each.id) > (-after[0], after[1])]
    page = listed[:OUTPUTS_PAGE]
    shown = [each for each in (output_shown(files, output)
                               for output in page) if each is not None]
    left = len(listed) > OUTPUTS_PAGE
    return {"files": shown,
            "before": f"{page[-1].changed}.{page[-1].id}" if left else None}


def output_shown(files: Files, output: Output) -> dict[str, Any] | None:
    """Return a file under OUTPUTS as the App lists it, or None when it
    cannot be opened to be read: {"id", "name", "media_type", "bytes",
    "width", "height", "direction", "folder", "changed", "refused"}.

    The first seven are a file's object, as a presented file's: its name
    is its path's last part, its type and its size what its bytes were
    found to be, and its direction "presented". folder is the path of the
    folder it lies in under OUTPUTS, or "" for OUTPUTS itself; changed,
    when it was last changed, in ISO 8601 with its offset; and refused,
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
    return {"id": output.id, "name": name,
            "media_type": found.media_type if found else None,
            "bytes": found.bytes if found else output.bytes,
            "width": found.width if found else None,
            "height": found.height if found else None,
            "direction": "presented",
            "folder": "/".join(path.parent.relative_to(OUTPUTS).parts),
            "changed": datetime.fromtimestamp(
                output.changed // 10 ** 9, timezone.utc).isoformat(),
            "refused": refused}


def output_served(files: Files, id: str) -> tuple[Opened, Found, str] | None:
    """Open the file under OUTPUTS that has the ID id, with what its bytes
    are and its name, for its bytes to be served from the start of its
    stream; or return None when no file listed has that ID, or it cannot
    be opened. Raises FileRefused, with the stream closed, for a file
    that cannot be opened by the rules a listed one is held to."""
    output = next((each for each in files.outputs() if each.id == id), None)
    if output is None:
        return None
    name = PurePosixPath(output.path).name
    _refused(output, name)
    opened = files.open(output.path)
    if opened is None:
        return None
    try:
        found = found_in(name, opened.stream, PIECE)
        opened.stream.seek(0)
    except BaseException:
        opened.stream.close()
        raise
    return opened, found, name


class _Gone(Exception):
    """A file listed that could not be opened to be read."""


def _refused(output: Output, name: str) -> None:
    """Raise FileRefused for a file refused before its bytes are read: by
    its name, or by its size."""
    if not is_name(name):
        raise FileRefused(file_types.BAD_NAME)
    if output.bytes > file_types.MOST_BYTES:
        raise FileRefused(file_types.TOO_LARGE)


def _found(files: Files, output: Output, name: str) -> Found:
    """What a listed file is, from its bytes. Raises FileRefused, or _Gone
    when it cannot be opened."""
    _refused(output, name)
    opened = files.open(output.path)
    if opened is None:
        raise _Gone()
    with opened.stream as stream:
        return found_in(name, stream, PIECE)


def _cursor(given: str) -> tuple[int, str]:
    """A cursor's time and ID. Raises UnknownCursor."""
    matched = _CURSOR.fullmatch(given)
    if matched is None:
        raise UnknownCursor(given)
    return int(matched.group(1)), matched.group(2)
