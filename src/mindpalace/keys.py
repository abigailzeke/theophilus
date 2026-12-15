"""The database key: made, and its form checked.

A key is 32 random bytes written as 64 hexadecimal digits, so any key
source can hold it as text. It is random at full strength, so it opens the
database as a raw key, with no key-derivation function: stretching protects
a guessable passphrase, and would only slow every opening of a random key.

The key is never stored, logged, or put in a message or a repr."""

import re
import secrets

from .errors import InvalidKeyError

KEY_BYTES = 32

_FORM = re.compile(r"[0-9a-fA-F]{64}")


def generate_key() -> str:
    """A new key: 32 bytes from the operating system's secure random
    source, as 64 lowercase hexadecimal digits."""
    return secrets.token_hex(KEY_BYTES)


def check_key(key) -> str:
    """The key in lowercase, as it is used. A key that is not a string of
    64 hexadecimal digits, in either case, raises InvalidKeyError, whose
    message does not repeat it."""
    if not isinstance(key, str) or not _FORM.fullmatch(key):
        raise InvalidKeyError(
            "a key is a string of 64 hexadecimal digits, as generate_key() "
            "gives")
    return key.lower()
