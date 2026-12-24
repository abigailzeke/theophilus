"""The Files port's adapter over the Workspace, the folder the
configuration names.

Paths are resolved against the Workspace's real path, read again at each
call, so that a Workspace reached through a link is the folder it leads
to. A file is opened without following a link, and the file opened is
checked to be the one resolved, by its device and inode, so that a link
put in its place meanwhile is never followed. A store writes a
temporary file in the day's folder, UNFINISHED by its name, syncs it,
links it to its name, which fails when a file already holds that name,
and syncs the folder. The temporary name stays while the file waits for its
message: a file waits when a name of its own ID and that form is, on disk,
the same file. A copy of one, as a restored folder holds, is another file,
and waits for nothing. Each folder it makes is readable, writable and
searchable by its owner only. The files under
OUTPUTS are walked as those under UPLOADS are, with no link followed, and
no folder is_output does not take; each is listed only when its real path,
read as it is listed, lies under the Workspace's real path followed by
/OUTPUTS/; and one is opened, and removed, by the same rule, read again as
it is. A known limit, as for a sent file: a folder swapped for a link
between that reading and the unlinking.

A known limit: a folder swapped for a link between the resolving and the
removing of a file under it, or between the checking of the day's folder
and the storing of a file in it. Doing so needs rights in the Workspace
that already reach every file the account can."""

import contextlib
import errno
import os
import re
import stat
import tempfile
from collections.abc import Callable, Iterable
from datetime import date
from pathlib import Path, PurePosixPath

from theophilus.ports.files import (
    GONE,
    ID_DIGITS,
    NOT_A_FILE,
    NOT_READ,
    OUTPUTS,
    REMOVED,
    UPLOADS,
    Opened,
    Output,
    is_id,
    is_output,
)

# The name of a store's temporary file, as mkstemp makes it of the file's ID.
_SUFFIX = ".part"
UNFINISHED = re.compile(rf"\.([0-9a-f]{{{ID_DIGITS}}})\..+\.part")

# An extension: lower-case letters and digits.
_EXTENSION = re.compile(r"[a-z0-9]{1,10}")


class WorkspaceFiles:
    """The files messages carry, in workspace (see the module)."""

    def __init__(self, workspace: Path) -> None:
        self.workspace = Path(workspace)

    def store(self, pieces: Iterable[bytes], id: str, extension: str,
              day: date) -> str:
        if not is_id(id):
            raise ValueError("a file's ID is of new_id's form")
        if not isinstance(extension, str) or \
                not _EXTENSION.fullmatch(extension):
            raise ValueError("an extension is 1 to 10 lower-case letters "
                             "and digits")
        folder = self._folder(day.isoformat())
        descriptor, temporary = tempfile.mkstemp(
            prefix=f".{id}.", suffix=_SUFFIX, dir=folder)
        try:
            os.fchmod(descriptor, 0o600)
            with os.fdopen(descriptor, "wb") as file:
                for piece in pieces:
                    file.write(piece)
                file.flush()
                os.fsync(file.fileno())
            # Linked to its name, never replacing a file that holds it.
            os.link(temporary, os.path.join(folder, f"{id}.{extension}"))
        except BaseException:
            # One left by a failed unlink is cleared at the next start.
            with contextlib.suppress(OSError):
                os.unlink(temporary)
            raise
        _sync(folder)
        return f"{UPLOADS}/{day.isoformat()}/{id}.{extension}"

    def resolve(self, path: str) -> str | None:
        found = self._found(path)
        return None if found is None else found[1]

    def open(self, path: str) -> Opened | None:
        found = self._found(path)
        if found is None:
            return None
        real, relative = found

        def held() -> os.stat_result | None:
            again = self._found(relative)
            return None if again is None else os.lstat(again[0])
        try:
            return _opened(real, held)
        except OSError:
            return None

    def sent(self, path: str) -> bool:
        found = self._found(path)
        return found is not None and self._in_uploads(found[0])

    def keep(self, path: str) -> bool:
        # A file that is gone waits for nothing. One in a folder that cannot
        # be entered may wait, and lstat raises for it.
        with contextlib.suppress(FileNotFoundError, NotADirectoryError):
            os.lstat(os.path.join(self._root(), path))
        return self._unlinked(*self._names(path)[1:])

    def remove(self, path: str) -> bool:
        names = self._names(path)
        # Its own first, so that a stop between leaves what a store cut off.
        return len(names) > 1 and self._unlinked(*names)

    def outputs(self, newest: int | None = None) -> tuple[Output, ...]:
        root = self._root()
        # The allowance's own rule: under the Workspace's real path
        # followed by /OUTPUTS/, read now.
        under = os.path.join(root, OUTPUTS, "")
        walked = self._walked(OUTPUTS, is_output)
        if newest is not None:
            walked.sort(key=lambda pair: pair[1].st_mtime_ns, reverse=True)
        listed: list[Output] = []
        for relative, held in walked:
            if newest is not None and len(listed) >= newest and \
                    held.st_mtime_ns != listed[-1].changed:
                break
            try:
                real = os.path.realpath(os.path.join(root, relative),
                                        strict=True)
            except (OSError, ValueError):
                continue
            if real.startswith(under):
                listed.append(Output(relative, held.st_size,
                                     held.st_mtime_ns))
        return tuple(listed)

    def open_output(self, path: str) -> Opened | str:
        def held() -> os.stat_result | None:
            again = self._output(path)
            return None if isinstance(again, str) else again[1]
        try:
            found = self._output(path)
            return found if isinstance(found, str) else \
                _opened(found[0], held) or GONE
        except (FileNotFoundError, NotADirectoryError):
            return GONE
        except OSError as failed:
            # A link, put in its place since it was found, is not followed.
            return NOT_A_FILE if failed.errno == errno.ELOOP else NOT_READ

    def remove_output(self, path: str) -> str:
        found = self._output(path)
        if isinstance(found, str):
            return found
        try:
            os.unlink(found[0])
        except FileNotFoundError:
            return GONE
        # It is gone by now, whatever comes of flushing its folder, which
        # may itself be gone.
        with contextlib.suppress(OSError):
            _sync(os.path.dirname(found[0]))
        return REMOVED

    def clear_unfinished(self) -> int:
        # Each found again, so that a folder swapped for a link once listed
        # costs nothing outside UPLOADS.
        return sum(
            self._unlinked(found[0]) for relative, held in self._listed()
            if held.st_nlink == 1 and
            UNFINISHED.fullmatch(PurePosixPath(relative).name) and
            (found := self._found(relative)) is not None and
            self._in_uploads(found[0]))

    # Resolving.

    def _root(self) -> str:
        """The Workspace's real path."""
        return os.path.realpath(self.workspace)

    def _found(self, path: object) -> tuple[str, str] | None:
        """The real path of the regular file path names, and its path
        relative to the Workspace; or None when it names none."""
        if not isinstance(path, str) or not path or "\x00" in path:
            return None
        root = self._root()
        given = os.path.join(root, path)
        try:
            if not stat.S_ISREG(os.lstat(given).st_mode):
                return None
            real = os.path.realpath(given, strict=True)
        except (OSError, ValueError):
            return None
        if not real.startswith(root.rstrip(os.sep) + os.sep):
            return None
        relative = Path(os.path.relpath(real, root)).as_posix()
        return real, relative

    def _output(self, path: str) -> tuple[str, os.stat_result] | str:
        """Where the file under OUTPUTS at path lies on disk, with what its
        folder holds of it, by the rule open_output and remove_output keep;
        or GONE or NOT_A_FILE, as they return them."""
        if not is_output(path):
            return NOT_A_FILE
        root = self._root()
        given = os.path.join(root, path)
        try:
            held = os.lstat(given)
            if not stat.S_ISREG(held.st_mode):
                return NOT_A_FILE
            real = os.path.realpath(given, strict=True)
        except (FileNotFoundError, NotADirectoryError):
            return GONE
        if not real.startswith(os.path.join(root, OUTPUTS, "")):
            return NOT_A_FILE
        return given, held

    def _in_uploads(self, real: str) -> bool:
        """Whether a real path inside the Workspace lies under UPLOADS: the
        first folder it names in the Workspace's real path is, on disk, the
        Workspace's own UPLOADS, by what lstat gives of each, however the
        path spells it."""
        root = self._root()
        parts = PurePosixPath(os.path.relpath(real, root)).parts
        if len(parts) < 2:
            return False
        try:
            return os.path.samestat(os.lstat(os.path.join(root, parts[0])),
                                    os.lstat(os.path.join(root, UPLOADS)))
        except OSError:
            return False

    def _names(self, path: str) -> list[str]:
        """The names on disk of the sent file at path: its own, and then the
        temporary one that it has too while it waits for its message; none
        when path names no sent file."""
        found = self._found(path)
        if found is None or not self._in_uploads(found[0]):
            return []
        real = found[0]
        folder, name = os.path.split(real)
        return [real, *(other for each in os.listdir(folder)
                        if (made := UNFINISHED.fullmatch(each)) and
                        made[1] == PurePosixPath(name).stem and
                        os.path.samefile(real, other := os.path.join(
                            folder, each)))]

    def _unlinked(self, *names: str) -> bool:
        """Remove these names of one file, in their order, and flush their
        folder. Return whether any was there."""
        there = False
        for name in names:
            with contextlib.suppress(FileNotFoundError):
                os.unlink(name)
                there = True
        if there:
            _sync(os.path.dirname(names[0]))
        return there

    def _own(self, name: str) -> str | None:
        """The path of the Workspace's folder of that name, when it is a
        folder of the Workspace's own: a folder, and not a link, in the
        Workspace's real path, so its real path is the one it has in the
        Workspace."""
        top = os.path.join(self._root(), name)
        try:
            return top if stat.S_ISDIR(os.lstat(top).st_mode) else None
        except OSError:
            return None

    def _listed(self) -> list[tuple[str, os.stat_result]]:
        """Each regular file under UPLOADS, as _walked gives them."""
        return self._walked(UPLOADS, lambda path: True)

    def _walked(self, name: str, takes: Callable[[str], bool]) \
            -> list[tuple[str, os.stat_result]]:
        """Each regular file under the Workspace's own folder of that name,
        by its path relative to the Workspace, with what its folder holds
        of it, in the order of their paths: none when it is not a folder of
        the Workspace's own. No link is followed, and a file or a folder
        whose path takes says no to is passed over, with all in it."""
        top = self._own(name)
        if top is None:
            return []
        root = self._root()
        found = []
        for folder, folders, names in os.walk(top, followlinks=False):
            within = Path(os.path.relpath(folder, root))
            folders[:] = [each for each in folders
                          if takes((within / each).as_posix())]
            for each in names:
                relative = (within / each).as_posix()
                if not takes(relative):
                    continue
                try:
                    held = os.lstat(os.path.join(folder, each))
                except OSError:
                    continue
                if stat.S_ISREG(held.st_mode):
                    found.append((relative, held))
        return sorted(found, key=lambda pair: pair[0])

    def _folder(self, day: str) -> str:
        """The day's folder under UPLOADS, made with UPLOADS when missing;
        OSError when either is a link or not a folder. Each is in the
        Workspace's real path, so neither leads outside it."""
        folder = self._root()
        for part in (UPLOADS, day):
            folder = os.path.join(folder, part)
            try:
                os.mkdir(folder, 0o700)
            except FileExistsError:
                pass
            if not stat.S_ISDIR(os.lstat(folder).st_mode):
                raise OSError(f"{UPLOADS} is not a folder of the "
                              f"Workspace's own")
        return folder


def _opened(where: str, held: Callable[[], os.stat_result | None]) \
        -> Opened | None:
    """Open the regular file at a path for reading, following no link. held
    gives what the path it was found by holds now, and is asked once the
    file is open: the file opened is the one there, or None is given.
    Raises OSError when it cannot be opened."""
    descriptor = os.open(where, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC |
                         os.O_NONBLOCK)
    try:
        opened = os.fstat(descriptor)
        again = held()
        if again is not None and stat.S_ISREG(opened.st_mode) and \
                _same(again, opened):
            return Opened(os.fdopen(descriptor, "rb"), opened.st_size,
                          opened.st_mtime_ns)
    except BaseException:
        os.close(descriptor)
        raise
    os.close(descriptor)
    return None


def _same(resolved: os.stat_result, opened: os.stat_result) -> bool:
    """Whether a file opened is the one resolved."""
    return (resolved.st_dev, resolved.st_ino) == (opened.st_dev,
                                                  opened.st_ino)


def _sync(folder: str) -> None:
    """Flush a folder's entries, as just changed, to disk."""
    descriptor = os.open(folder, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
