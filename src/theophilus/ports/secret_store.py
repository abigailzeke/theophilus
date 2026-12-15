"""The Secret store port: the interface that reads the Memory key."""

from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class MemoryKey:
    """The Memory key: 32 random bytes written as 64 hexadecimal digits.
    Its repr holds none of them."""
    value: str = field(repr=False)


class MemoryKeyUnavailable(Exception):
    """The Memory key cannot be read from where it is kept.

    It is missing, cannot be read, is open to accounts other than its
    owner, or is not a key. The message says which, and holds no part of
    the key."""


@runtime_checkable
class SecretStore(Protocol):
    """The Secret store port."""

    def read_memory_key(self) -> MemoryKey:
        """Read the Memory key.

        The Memory port reads it at first use, and opens the memory with
        it. Raises MemoryKeyUnavailable when the key cannot be read."""
        ...
