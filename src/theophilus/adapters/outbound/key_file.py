"""The Secret store port's adapter for the keys' files: the Memory key's,
the Conversation key's, and those of the two clients of each module, the
agent's and Theophilus's own, which the module makes and keeps.

Each key is kept in a file of its own, on which no account but its owner
holds any permission. A key is 32 random bytes written as 64 hexadecimal
digits. The file holds those digits, alone or followed by one line feed,
which is dropped.

KeyFileSecretStore reads each key from the file at its path, afresh at
each read. It raises KeyFileRefused, a kind of the port's
MemoryKeyUnavailable, or ConversationKeyFileRefused, a kind of its
ConversationKeyUnavailable, or ClientKeyFileRefused, a kind of its
ClientKeyUnavailable, for a file that is missing, cannot be read, is
not a regular file, grants the group or others any permission, or does not
hold exactly a key. Its open never blocks, so a FIFO at the path is
refused too.

create_memory_key and create_conversation_key, beside the adapter and not
on the port, are for installation. Each writes a new key, the 64 digits
alone, readable by its owner only. Each raises KeyExists when the key's
file exists or the database the key is for exists, since a key is never
made for a database that already has one.

No message or repr holds the key or any part of the file, and no frame
of a refusal's traceback keeps the file's content among its locals. No
file descriptor is left open when a call on it raises."""

import contextlib
import os
import re
import secrets
import stat
from collections.abc import Callable, Mapping
from pathlib import Path

from theophilus.ports.secret_store import (
    ClientKey,
    ClientKeyUnavailable,
    ConversationKey,
    ConversationKeyUnavailable,
    MemoryKey,
    MemoryKeyUnavailable,
)

# A key's random bytes, each written as two hexadecimal digits.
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


class ConversationKeyFileRefused(ConversationKeyUnavailable):
    """The Conversation key's file was refused, as KeyFileRefused is for
    the Memory key's, with the port's reason."""


class ClientKeyFileRefused(ClientKeyUnavailable):
    """The file of a client's key to a module was refused, as KeyFileRefused
    is for the Memory key's, with the port's reason."""


class KeyExists(Exception):
    """No new key was made: the key's file exists, or the database it is
    for exists, which already has its key."""


class KeyFileSecretStore:
    """The Secret store port, with the Memory key in the file at path, the
    Conversation key in the file at conversation, and the agent's key to each
    module in the file that clients gives for the module's ID, as hosts gives
    that of Theophilus's own."""

    def __init__(self, path: Path, conversation: Path | None = None,
                 clients: Mapping[str, Path] | None = None,
                 hosts: Mapping[str, Path] | None = None) -> None:
        self.path = Path(path)
        self.conversation = None if conversation is None else \
            Path(conversation)
        self.clients = dict(clients or {})
        self.hosts = dict(hosts or {})

    def read_memory_key(self) -> MemoryKey:
        return MemoryKey(_key_at(
            self.path, "Memory key",
            lambda message, reason: KeyFileRefused(message)))

    def read_conversation_key(self) -> ConversationKey:
        if self.conversation is None:
            raise ConversationKeyFileRefused(
                "no file is named for the Conversation key",
                reason="key_missing")
        return ConversationKey(_key_at(
            self.conversation, "Conversation key",
            lambda message, reason: ConversationKeyFileRefused(
                message, reason=reason)))

    def read_client_key(self, id: str) -> ClientKey:
        return _client_key(self.clients.get(id))

    def read_host_key(self, id: str) -> ClientKey:
        return _client_key(self.hosts.get(id))


def _client_key(path: Path | None) -> ClientKey:
    """Return the key of a module's client in the file at path, which is None
    where none is named for it."""
    if path is None:
        raise ClientKeyFileRefused("no file is named for this client's key",
                                   reason="key_missing")
    return ClientKey(_key_at(
        path, "client's key",
        lambda message, reason: ClientKeyFileRefused(message, reason=reason)))


def _key_at(path: Path, what: str,
            refused: Callable[[str, str], Exception]) -> str:
    """Return the key the file at path holds, or raise what refused makes
    of a message and a reason; what names the key in the message."""
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    except FileNotFoundError as error:
        raise refused(f"{path}: there is no {what}'s file",
                      "key_missing") from error
    except OSError as error:
        raise refused(f"{path}: the {what}'s file cannot be opened "
                      f"({error.strerror})", "key_refused") from error
    try:
        status = os.fstat(descriptor)
        if not stat.S_ISREG(status.st_mode):
            raise refused(f"{path}: the {what}'s file is not a regular file",
                          "key_refused")
        if status.st_mode & _OPEN_TO_OTHERS:
            raise refused(
                f"{path}: accounts other than its owner hold permissions on "
                f"the {what}'s file (mode "
                f"{stat.S_IMODE(status.st_mode):04o})", "key_refused")
        key = _key_in(_read(descriptor, _READ))
    except OSError as error:
        raise refused(f"{path}: the {what}'s file cannot be read "
                      f"({error.strerror})", "key_refused") from error
    finally:
        os.close(descriptor)
    if key is None:
        raise refused(
            f"{path}: the file does not hold exactly a {what}, 64 "
            f"hexadecimal digits, alone or followed by one line feed",
            "key_refused")
    return key


def create_memory_key(path: Path, *, database: Path) -> None:
    """Write a new Memory key to the file at path, readable by its owner
    only.

    The key is 32 bytes from the system's secure random source, as 64
    lowercase hexadecimal digits and nothing else. database is the path of
    the memory database the key is for. If a file is at path, or anything
    at database, raises KeyExists and writes nothing."""
    _create(path, database, "Memory key", "memory database")


def create_conversation_key(path: Path, *, database: Path) -> None:
    """Write a new Conversation key to the file at path, as
    create_memory_key does the Memory key; database is the path of the
    conversation record the key is for."""
    _create(path, database, "Conversation key", "conversation record")


def _create(path: Path, database: Path, what: str, of: str) -> None:
    """Write a new key to the file at path, for the database there; what
    and of name the two in a refusal."""
    path, database = Path(path), Path(database)
    if os.path.lexists(database):
        raise KeyExists(
            f"{database}: a {of} is there, which has its key already, so no "
            f"new key is made")
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                             0o600)
    except FileExistsError as error:
        raise KeyExists(
            f"{path}: a {what}'s file is there already") from error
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
