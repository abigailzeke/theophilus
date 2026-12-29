"""The Secret store port: the interface that reads the keys, each kept by
itself: the Memory key, the Conversation key, and the two by which each module
knows its clients, the agent's and Theophilus's own."""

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


@dataclass(frozen=True)
class ConversationKey:
    """The Conversation key, which opens the host's own record of the
    conversation and nothing else: of the Memory key's form."""
    value: str = field(repr=False)


class ConversationKeyUnavailable(Exception):
    """The Conversation key cannot be read from where it is kept, for a
    reason the Memory key could not be.

    reason says it in a word, which the log and the App are given in place
    of the message: "key_missing" when there is none, and "key_refused" for
    any other."""

    def __init__(self, message: str = "", *,
                 reason: str = "key_refused") -> None:
        super().__init__(message)
        self.reason = reason


@dataclass(frozen=True)
class ClientKey:
    """The key by which one client is known to one module: of the Memory
    key's form."""
    value: str = field(repr=False)


class ClientKeyUnavailable(Exception):
    """A client's key cannot be read from where its module keeps it, for a
    reason the Memory key could not be, which reason says in a word of
    ConversationKeyUnavailable's."""

    def __init__(self, message: str = "", *,
                 reason: str = "key_refused") -> None:
        super().__init__(message)
        self.reason = reason


@runtime_checkable
class SecretStore(Protocol):
    """The Secret store port."""

    def read_memory_key(self) -> MemoryKey:
        """Read the Memory key.

        The Memory port reads it at first use, and opens the memory with
        it. Raises MemoryKeyUnavailable when the key cannot be read."""
        ...

    def read_conversation_key(self) -> ConversationKey:
        """Read the Conversation key.

        The Conversation port reads it at first use, and opens the record
        with it. Raises ConversationKeyUnavailable when the key cannot be
        read."""
        ...

    def read_client_key(self, id: str) -> ClientKey:
        """Read the agent's key to the module whose ID is id.

        It is read each time the module is looked for, so that one that is
        changed or put back is used from then on. Raises
        ClientKeyUnavailable when the key cannot be read."""
        ...

    def read_host_key(self, id: str) -> ClientKey:
        """Read Theophilus's own key to the module whose ID is id, by which
        it has the module's panels, as read_client_key reads the agent's."""
        ...
