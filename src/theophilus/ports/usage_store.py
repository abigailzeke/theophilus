"""The Usage store port: the interface that keeps the account's latest
Usage from one start to the next.

It keeps one usage, the last saved, as a run of the provider reported it.
Whether its window has started again since is for whoever reads it to
find."""

from typing import Protocol, runtime_checkable

from theophilus.ports.provider import Usage


class UsageUnavailable(Exception):
    """What is kept cannot be read as a usage, or a usage could not be
    kept.

    reason is a word for why, which the log keeps in place of the
    message."""

    def __init__(self, message: str, *, reason: str) -> None:
        super().__init__(message)
        self.reason = reason


@runtime_checkable
class UsageStore(Protocol):
    """The Usage store port."""

    def read(self) -> Usage | None:
        """Return the usage last saved, or None when none is kept. Raises
        UsageUnavailable when what is kept cannot be read as one."""
        ...

    def save(self, usage: Usage) -> None:
        """Keep usage in place of whatever is kept, readable as a usage or
        not. Raises UsageUnavailable, leaving what is kept as it was, when
        it cannot be kept."""
        ...
