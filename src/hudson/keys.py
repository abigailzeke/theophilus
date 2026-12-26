"""The key files: the store's own key, and one for each client.

A key is 32 random bytes, written as 64 hexadecimal digits in a file of its
own that only its owner reads. A file is refused when it is not a regular
file, when its owner cannot read it, when accounts other than its owner hold
permissions on it, and when it holds anything but the digits and one line feed
after them, and is left as it is. No message holds a key or any part of a
file."""

import os
import re
import secrets
import stat
from pathlib import Path

from hudson.whole_file import write_whole

_DIGITS = 64
_KEY = re.compile(rb"([0-9a-fA-F]{64})\n?")
_OPEN_TO_OTHERS = stat.S_IRWXG | stat.S_IRWXO

MISSING = "missing"
NOT_MADE = "not_made"
NOT_A_FILE = "not_a_file"
OPEN_TO_OTHERS = "open_to_others"
UNREADABLE = "unreadable"
NOT_A_KEY = "not_a_key"


class KeyRefused(Exception):
    """A key file is absent or refused. why is one of the words above."""

    def __init__(self, path: Path, why: str, said: str) -> None:
        super().__init__(f"{path}: {said}.")
        self.why = why


def there(path: Path) -> bool:
    """Whether a key file is at path, whatever it holds. Raises KeyRefused
    where its folder does not let that be known, which is not to be taken for
    a no, and the system's own error where it is the system that failed."""
    try:
        os.lstat(path)
    except FileNotFoundError:
        return False
    except PermissionError as error:
        raise _unreadable(path, error) from None
    return True


def made_key(path: Path) -> str:
    """The key in the file at path, which is made when it is absent."""
    if not there(path):
        _make(path)
    return read_key(path)


def read_key(path: Path) -> str:
    """The key in the file at path. Raises KeyRefused by what the file is,
    and the system's own error where it is the system that failed, as it does
    for a process with too many files open. The open never waits, so that a
    FIFO is refused as any other file that is not a regular one."""
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        try:
            status = os.fstat(descriptor)
            if not stat.S_ISREG(status.st_mode):
                raise KeyRefused(path, NOT_A_FILE,
                                 "the key file is not a regular file")
            if status.st_mode & _OPEN_TO_OTHERS:
                raise KeyRefused(path, OPEN_TO_OTHERS,
                                 "accounts other than its owner hold "
                                 "permissions on the key file")
            found = _KEY.fullmatch(os.read(descriptor, _DIGITS + 2))
        finally:
            os.close(descriptor)
    except FileNotFoundError:
        raise KeyRefused(path, MISSING, "the key file is missing") from None
    except PermissionError as error:
        raise _unreadable(path, error) from None
    if found is None:
        raise KeyRefused(path, NOT_A_KEY,
                         "the key file does not hold a key, which is 64 "
                         "hexadecimal digits")
    return found[1].decode("ascii")


def _unreadable(path: Path, error: PermissionError) -> KeyRefused:
    return KeyRefused(path, UNREADABLE,
                      f"the key file cannot be read ({error.strerror})")


def _make(path: Path) -> None:
    """Write a new key to the file at path, on disk before this returns."""
    try:
        write_whole(path, secrets.token_hex(_DIGITS // 2).encode("ascii"))
    except OSError as error:
        raise KeyRefused(path, NOT_MADE, f"the key file cannot be made "
                                         f"({error.strerror})") from error
