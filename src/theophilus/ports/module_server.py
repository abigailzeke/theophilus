"""The Module server port: the interface to one module, a service installed
with Theophilus, by which Theophilus finds whether the agent can have its
operations, and which they are.

An operation is a tool in MCP's sense, which the agent calls and Theophilus
does not. What a module says of each, in its annotations, is what Theophilus
goes by when it decides a call of it, and never the operation's name."""

from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

# Why a module cannot be reached: it does not answer in time, or not at all;
# the agent's key to it is missing; that key cannot be used, or the module
# refuses it; or what it answers is nothing that a module says.
NO_ANSWER = "no_answer"
KEY_MISSING = "key_missing"
KEY_REFUSED = "key_refused"
NOT_UNDERSTOOD = "not_understood"


@dataclass(frozen=True)
class Operation:
    """One of a module's operations: its name there; whether it is declared
    to read alone; and whether it is declared to change nothing outside the
    module. One of which neither is declared may change anything."""
    name: str
    reads: bool = False
    closed: bool = False


@dataclass(frozen=True)
class Reached:
    """A module that can be reached: the address and the agent's key by which
    a run reaches it too, and its operations. Its repr holds no key."""
    address: str
    key: str = field(repr=False)
    operations: tuple[Operation, ...] = ()


class ModuleUnavailable(Exception):
    """The module cannot be reached. module is its ID, and reason one of the
    words above. The message is that word, and holds nothing of what the
    module answered."""

    def __init__(self, module: str, reason: str) -> None:
        super().__init__(reason)
        self.module = module
        self.reason = reason


@runtime_checkable
class ModuleServer(Protocol):
    """The Module server port, of one module."""

    def reached(self) -> Reached:
        """Ask the module now, with the agent's key as it is now, for its
        operations. Raises ModuleUnavailable."""
        ...
