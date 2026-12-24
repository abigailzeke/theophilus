"""The log port: what the core tells of its own work."""

from typing import Any, Protocol


class Log(Protocol):
    """The service's log."""

    def add(self, kind: str, **facts: Any) -> None:
        """Add a line of this kind, with facts that hold nothing of what is
        stored: no text, no name and no key. Never raises."""
        ...
