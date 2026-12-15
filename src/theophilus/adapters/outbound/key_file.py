"""The Secret store port's adapter for the Memory key's file
(docs/theophilus.md, 4 and 5.1).

The key is kept in a file of its own, on which no account but its owner
holds any permission. The Memory key is 32 random bytes written as 64
hexadecimal digits (docs/mind-palace.md, 8.7). The file holds those
digits, alone or followed by one line feed, which is dropped.

KeyFileSecretStore reads the key from the file at its path, afresh at
each read. It raises KeyFileRefused, a kind of the port's
MemoryKeyUnavailable, for a file that is missing, cannot be read, is not
a regular file, grants the group or others any permission, or does not
hold exactly a key. Its open never blocks, so a FIFO at the path is
refused too.

create_memory_key, beside the adapter and not on the port, is for
installation. It writes a new key, the 64 digits alone, readable by its
owner only. It raises KeyExists when the key's file exists or a memory
database exists, since a key is never made for a memory that already has
one.

No message or repr holds the key or any part of the file, and no frame
of a refusal's traceback keeps the file's content among its locals. No
file descriptor is left open when a call on it raises.

Design: docs/theophilus.md 4, 5.1 and 5.3; docs/mind-palace.md 8.7."""

import contextlib
import os
import re
import secrets
import stat
from pathlib import Path

from theophilus.ports.secret_store import MemoryKey, MemoryKeyUnavailable

# The Memory key's random bytes, each written as two hexadecimal digits.
KEY_BYTES = 32

_DIGITS = 2 * KEY_BYTES

_KEY = re.compile(rb"[0-9a-fA-F]{64}")

# What may follow the digits: nothing, or one line feed.
_ENDS = (b"", b"\n")

# A read takes two bytes more than a key, so a second character after it
# is found.
_READ = _DIGITS + 2

# The permission bits of the group and others.
_OPEN_TO_OTHERS = stat.S_IRWXG | stat.S_IRWXO


class KeyFileRefused(MemoryKeyUnavailable):
    """The Memory key's file was refused.

    It is missing, cannot be read, is not a regular file, is open to
    accounts other than its owner, or does not hold exactly a key. The
    message names the file and the rule, and holds nothing of the file."""


class KeyExists(Exception):
    """No new Memory key was made: the key's file exists, or a memory
    database exists, which already has its key."""


class KeyFileSecretStore:
    """The Secret store port, with the Memory key in the file at path."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def read_memory_key(self) -> MemoryKey:
        try:
            descriptor = os.open(self.path, os.O_RDONLY | os.O_NONBLOCK)
        except FileNotFoundError as error:
            raise KeyFileRefused(
                f"{self.path}: there is no Memory key's file") from error
        except OSError as error:
            raise KeyFileRefused(
                f"{self.path}: the Memory key's file cannot be opened "
                f"({error.strerror})") from error
        try:
            status = os.fstat(descriptor)
            if not stat.S_ISREG(status.st_mode):
                raise KeyFileRefused(
                    f"{self.path}: the Memory key's file is not a regular "
                    f"file")
            if status.st_mode & _OPEN_TO_OTHERS:
                raise KeyFileRefused(
                    f"{self.path}: accounts other than its owner hold "
                    f"permissions on the Memory key's file (mode "
                    f"{stat.S_IMODE(status.st_mode):04o})")
            key = _key_in(_read(descriptor, _READ))
        except OSError as error:
            raise KeyFileRefused(
                f"{self.path}: the Memory key's file cannot be read "
                f"({error.strerror})") from error
        finally:
            os.close(descriptor)
        if key is None:
            raise KeyFileRefused(
                f"{self.path}: the file does not hold exactly a Memory key, "
                f"64 hexadecimal digits, alone or followed by one line feed")
        return MemoryKey(key)


def create_memory_key(path: Path, *, database: Path) -> None:
    """Write a new Memory key to the file at path, readable by its owner
    only.

    The key is 32 bytes from the system's secure random source, as 64
    lowercase hexadecimal digits and nothing else. database is the path of
    the memory database the key is for. If a file is at path, or anything
    at database, raises KeyExists and writes nothing."""
    path, database = Path(path), Path(database)
    if os.path.lexists(database):
        raise KeyExists(
            f"{database}: a memory database is there, which has its key "
            f"already, so no new key is made")
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                             0o600)
    except FileExistsError as error:
        raise KeyExists(
            f"{path}: a Memory key's file is there already") from error
    try:
        try:
            os.fchmod(descriptor, 0o600)
            _write(descriptor, secrets.token_hex(KEY_BYTES).encode("ascii"))
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(path)
        raise
    _sync_directory(path.parent)


def _key_in(content: bytes) -> str | None:
    """Return the key a file's content holds: its 64 hexadecimal digits,
    when nothing but one line feed follows them; None for anything else.
    The content stays in this frame, which has returned before any refusal
    is raised."""
    digits, end = content[:_DIGITS], content[_DIGITS:]
    if _KEY.fullmatch(digits) and end in _ENDS:
        return digits.decode("ascii")
    return None


def _read(descriptor: int, size: int) -> bytes:
    """Read at most size bytes from the start of an open file; fewer only
    at its end."""
    content = b""
    while len(content) < size:
        chunk = os.read(descriptor, size - len(content))
        if not chunk:
            break
        content += chunk
    return content


def _write(descriptor: int, data: bytes) -> None:
    """Write all of data to an open file."""
    while data:
        data = data[os.write(descriptor, data):]


def _sync_directory(directory: Path) -> None:
    """Flush the directory's entry for a file just made in it to disk."""
    descriptor = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
