"""What a tool of the suite is, to whoever serves it: the operations it has,
and one way to carry each out. A new tool is served with no change to what
serves it."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol

from hudson.ports.store import HIGHEST, StoreUnavailable

__all__ = ["HIGHEST", "NOTHING_CHANGED", "Content", "Operation", "Refused",
           "StoreUnavailable", "Tool"]

# What a refusal of a change says of what is kept.
NOTHING_CHANGED = "Nothing was changed."


@dataclass(frozen=True)
class Operation:
    """One thing that a tool does for the agent. The agent reads the
    description. takes and gives are the JSON Schemas of its arguments and of
    its answer, which whoever serves the tool holds the two to, and changes
    says whether it changes anything that is kept."""

    name: str
    description: str
    takes: Mapping[str, Any]
    gives: Mapping[str, Any]
    changes: bool


@dataclass(frozen=True)
class Content:
    """What a panel holds as it is read: its blocks, each a JSON object of its
    kind, in their order. One that holds nothing has none."""

    blocks: tuple[Mapping[str, Any], ...]


class Refused(Exception):
    """An operation cannot be carried out as it was asked, and nothing was
    changed. The message is for the model, and says what to do next."""


class Tool(Protocol):
    def keeps(self) -> tuple[str, ...]:
        """What it keeps for the user, each thing by what the user calls
        it."""

    def operations(self) -> tuple[Operation, ...]: ...

    def call(self, operation: str, given: Mapping[str, Any],
             call: str | None) -> Mapping[str, Any]:
        """Carry out one of the operations, by its name, with arguments that
        fit its schema. call is the caller's own ID of the call, where it has
        one. Raises Refused or StoreUnavailable."""
