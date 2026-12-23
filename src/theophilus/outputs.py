"""The files under OUTPUTS, the folder the agent writes what it makes for
the user to, as the App lists and opens them: a read model over the Files
port.

Outputs.page gives a page of them, newest first by when each was last
changed, then by ID, at most OUTPUTS_PAGE, with the cursor of the page
after it. Each is the one object a file is given as everywhere, with
what a list adds, its own cursor among it: its place in the order, to the
nanosecond, by which the App puts a page read again over what it holds.
Its ID, output_id of its path, is what the App tells one file of the list
from another by, and what orders files changed at one instant; no route
takes it. Outputs.open opens one by its path for its bytes to be served,
as a message's file is. Outputs.newest gives the first of the same order as
the port lists them, with nothing opened, and Outputs.at the one at a path,
with nothing read; and Outputs.is_picture says whether one of either is a
picture that opens.

Whether a file can be opened is decided by the rules a file presented is
held to (theophilus.file_types): its name, its size, and what its bytes
are. One that cannot be is listed with the kind of its refusal, a word of
those rules, or the port's NOT_READ for one the server cannot read. Only
the files of a page are read, and only as far as their type needs: a PDF
to its head, any other file whole. One that is_picture is asked about is
read whole only where its first bytes are a picture's. What a file's bytes
are is then kept in the process, by its path, its size and when it was
changed, so that one version of a file is read for it once, however often
it is listed or served: for at most VERDICTS_KEPT files, the one asked for
longest ago let go of first. Nothing else is kept, and nothing is read but
through the port."""

import hashlib
import re
import threading
from collections import OrderedDict
from collections.abc import Iterable
from datetime import datetime, timezone
from pathlib import PurePosixPath
from typing import Any

from theophilus import file_types
from theophilus.file_types import (
    FileRefused,
    Found,
    begins_as_picture,
    file_object,
    found_in,
    is_name,
    is_utf8,
)
from theophilus.http_guard import PIECE
from theophilus.ports.files import (
    GONE,
    NOT_A_FILE,
    NOT_READ,
    OUTPUTS,
    Files,
    Opened,
    Output,
)

# The files of a page.
OUTPUTS_PAGE = 50

# The most files whose bytes are known from an earlier reading: twenty
# pages, each file a path and a few words.
VERDICTS_KEPT = 1000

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


def changed_at(output: Output) -> str:
    """When a file under OUTPUTS was last changed, to the second, in ISO
    8601 with its offset, in UTC."""
    return datetime.fromtimestamp(output.changed // 10 ** 9,
                                  timezone.utc).isoformat()


def changed_exactly_at(output: Output) -> str:
    """The same as changed_at to the nanosecond, as the file's folder holds
    it: what tells a file from one made before it at its path, within one
    second too."""
    time, plus, offset = changed_at(output).partition("+")
    return f"{time}.{output.changed % 10 ** 9:09d}{plus}{offset}"


class Outputs:
    """The files under OUTPUTS, read through files, the Files port. It may
    be called from any thread."""

    def __init__(self, files: Files) -> None:
        self._files = files
        # What each file's bytes are, by its path, with the version of it
        # they were read of: its size and when it was changed. None where
        # no more is known of a version than that it begins as no picture.
        # The lock is held while a file is read, one at a time, so that two
        # callers never read one version twice.
        self._verdicts: OrderedDict[str, tuple[tuple[int, int],
                                               Found | str | None]] = \
            OrderedDict()
        self._reading = threading.Lock()

    def page(self, before: str | None = None) -> dict[str, Any]:
        """Return {"files", "before"}: the files after the cursor before, or
        from the newest with none, at most OUTPUTS_PAGE, each as _shown
        gives it; and the cursor of the next page, or None when no file is
        left after this one. A file no longer there as it comes to be read
        is left out. Raises UnknownPage for a cursor not of the form a page
        gives."""
        after = None if before is None else _place(before)
        listed = _in_order(self._files.outputs())
        if after is not None:
            listed = [pair for pair in listed if pair[0] > after]
        page = [output for _, output in listed[:OUTPUTS_PAGE]]
        shown = [self._shown(output) for output in page]
        return {"files": [each for each in shown if each is not None],
                "before": cursor_of(page[-1]) if len(listed) > len(page)
                else None}

    def newest(self, most: int) -> tuple[Output, ...]:
        """Return the first files of page's order, at most most, each as the
        port lists it. None is opened, so one that cannot be is among them.
        """
        return tuple(output for _, output in
                     _in_order(self._files.outputs(most))[:most])

    def at(self, path: str) -> Output | None:
        """Return the file under OUTPUTS at path, relative to the Workspace,
        as newest gives one; or None when it is not there or cannot be
        opened. It is opened for its size and its time alone."""
        opened = self._files.open_output(path)
        if isinstance(opened, str):
            return None
        opened.stream.close()
        return Output(path, opened.bytes, opened.changed)

    def is_picture(self, output: Output,
                   most_bytes: int = file_types.PICTURE_BYTES,
                   most_side: int = file_types.PICTURE_SIDE) -> bool:
        """Whether a file newest or at gave is a picture that can be opened,
        by what its bytes are, and holds at most most_bytes and most_side
        pixels a side. One of more bytes is not opened; one whose first
        bytes are no picture's is read no further, and any other whole, each
        version once. False for one no longer there."""
        path, version = output.path, (output.bytes, output.changed)
        if output.bytes > most_bytes or \
                _refused(path, output.bytes) is not None:
            return False
        with self._reading:
            told = self._known(path, version)
            if told is None and self._verdicts.get(path) == (version, None):
                return False
        if told is None:
            opened = self._files.open_output(path)
            if isinstance(opened, str):
                return False
            with opened.stream:
                told = self._picture_in(path, opened)
        return isinstance(told, Found) and told.width is not None and \
            told.height is not None and told.bytes <= most_bytes and \
            max(told.width, told.height) <= most_side

    def open(self, path: str) -> tuple[Opened, Found, str] | str:
        """Open the file under OUTPUTS at path, relative to the Workspace,
        with what its bytes are and its name, for its bytes to be served
        from the start of its stream; or return why it is not opened: the
        port's word, GONE, NOT_A_FILE or NOT_READ, or the kind of its
        refusal, as a listed file's. Nothing of a version known already is
        read for it."""
        opened = self._files.open_output(path)
        if isinstance(opened, str):
            return opened
        try:
            found = _refused(path, opened.bytes) or self._found(path, opened)
            if isinstance(found, Found):
                opened.stream.seek(0)
                return opened, found, PurePosixPath(path).name
        except BaseException:
            opened.stream.close()
            raise
        opened.stream.close()
        return found

    def _shown(self, output: Output) -> dict[str, Any] | None:
        """Return a file under OUTPUTS as the App lists it, or None when it
        cannot be opened to be read: {"id", "name", "media_type", "bytes",
        "width", "height", "direction", "folder", "changed", "cursor",
        "refused"}.

        The first seven are a file's object, as a presented file's: its
        name is its path's last part, its type what its bytes were found to
        be, its size its folder's, and its direction "presented". folder is
        the path of the folder it lies in under OUTPUTS, or "" for OUTPUTS
        itself; changed, when it was last changed, to the second, in ISO
        8601 with its offset; cursor, its place in the order, as cursor_of
        gives it; and refused, None, or the kind of its refusal for a file
        that cannot be opened, whose type and sides are then None."""
        path = PurePosixPath(output.path)
        told = self._listed(output)
        if told in (GONE, NOT_A_FILE):
            return None
        found = told if isinstance(told, Found) else None
        refused = told if isinstance(told, str) else None
        return {**file_object(
                    id=output_id(output.path), name=path.name,
                    media_type=found.media_type if found else None,
                    bytes=output.bytes,
                    width=found.width if found else None,
                    height=found.height if found else None,
                    direction="presented"),
                "folder": "/".join(path.parent.relative_to(OUTPUTS).parts),
                "changed": changed_at(output),
                "cursor": cursor_of(output),
                "refused": refused}

    def _listed(self, output: Output) -> Found | str:
        """What a listed file's bytes are, or why it is not opened, as open
        gives it: the file is opened only where its version is not known
        yet."""
        refused = _refused(output.path, output.bytes)
        if refused is not None:
            return refused
        with self._reading:
            known = self._known(output.path, (output.bytes, output.changed))
        if known is not None:
            return known
        opened = self._files.open_output(output.path)
        if isinstance(opened, str):
            return opened
        with opened.stream:
            return self._found(output.path, opened)

    def _picture_in(self, path: str, opened: Opened) -> Found | str | None:
        """What an opened file's bytes are, as _found gives it, or None,
        which is kept, where the first of them are no picture's."""
        version = (opened.bytes, opened.changed)
        try:
            begins = begins_as_picture(opened.stream)
            opened.stream.seek(0)
        except OSError:
            return NOT_READ
        if begins:
            return self._found(path, opened)
        with self._reading:
            if self._known(path, version) is None:
                self._keep(path, version, None)
        return None

    def _found(self, path: str, opened: Opened) -> Found | str:
        """What an opened file's bytes are, or the kind they are refused by,
        read from its stream only where its version is not known yet;
        NOT_READ, which is not kept, where they cannot be read."""
        version = (opened.bytes, opened.changed)
        with self._reading:
            known = self._known(path, version)
            if known is not None:
                return known
            try:
                known = found_in(PurePosixPath(path).name, opened.stream,
                                 opened.bytes, PIECE)
            except FileRefused as refused:
                known = refused.kind
            except OSError:
                return NOT_READ
            self._keep(path, version, known)
        return known

    def _keep(self, path: str, version: tuple[int, int],
              known: Found | str | None) -> None:
        """Keep what a version of the file at path is, with the lock held,
        and let go of the one asked for longest ago where there are too
        many."""
        self._verdicts[path] = version, known
        self._verdicts.move_to_end(path)
        if len(self._verdicts) > VERDICTS_KEPT:
            self._verdicts.popitem(last=False)

    def _known(self, path: str, version: tuple[int, int]) \
            -> Found | str | None:
        """What a version of the file at path was found to be, or the kind
        it was refused by; None when it is not known."""
        held, known = self._verdicts.get(path, (None, None))
        if held != version:
            return None
        self._verdicts.move_to_end(path)
        return known


def _in_order(outputs: Iterable[Output]
              ) -> list[tuple[tuple[int, str], Output]]:
    """Files under OUTPUTS, each with its place, the newest first."""
    return sorted(((_place(cursor_of(each)), each) for each in outputs),
                  key=lambda pair: pair[0])


def _refused(path: str, size: int) -> str | None:
    """The kind of a file refused before its bytes are read, or None: by its
    name, or a folder's of its path that is not UTF-8, so that no address
    names the file; or by its size."""
    if not is_name(PurePosixPath(path).name) or not is_utf8(path):
        return file_types.BAD_NAME
    return file_types.TOO_LARGE if size > file_types.MOST_BYTES else None


def _place(cursor: str) -> tuple[int, str]:
    """What a cursor sorts by, the newest first. Raises UnknownPage."""
    matched = _CURSOR.fullmatch(cursor)
    if matched is None:
        raise UnknownPage(cursor)
    return -int(matched.group(1)), matched.group(2)
