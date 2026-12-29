"""What a tool of the suite is, to whoever serves it: the operations it has,
and one way to carry each out, and the panels it has, and one way to read
each. A new tool is served with no change to what serves it."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from typing import Any, Protocol

from hudson.ports.store import HIGHEST, StoreUnavailable

__all__ = ["HIGHEST", "NOTHING_CHANGED", "Content", "Operation", "Panel",
           "Refused", "StoreUnavailable", "Tool"]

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
class Panel:
    """What a tool shows of what it keeps, to whoever draws it: its ID, a word
    by which it is read; its title; its icon, which is an SVG's file; how
    large it is, small, wide or tall, and whether it is shown, each before the
    user has chosen; how many rows it has; the kinds of block that it may hold,
    each with what a thing of it may have; whether it is read for a day; and
    what it says while it holds nothing. {agent} in a line of it stands for
    the agent's name."""

    id: str
    title: str
    icon: bytes
    size: str
    shown: bool
    rows: int
    blocks: Mapping[str, tuple[str, ...]]
    day: bool
    empty: tuple[str, ...]


@dataclass(frozen=True)
class Content:
    """What a panel holds as it is read: its blocks, each a JSON object of its
    kind, in their order. One that holds nothing has none."""

    blocks: tuple[Mapping[str, Any], ...]


class Refused(Exception):
    """An operation cannot be carried out, or a panel read, as it was asked,
    and nothing was changed. The message is for whoever asked, which is the
    model for an operation, and says what to do next."""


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

    def panels(self) -> tuple[Panel, ...]:
        """The panels that it has, which are the same for as long as the
        service runs."""

    def read(self, panel: str, day: date | None) -> Content:
        """What one of the panels holds now, by its ID: of a day, where the
        panel is read for one, and else with none. Raises Refused or
        StoreUnavailable."""
