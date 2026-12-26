"""What the modules are, as the latest message's run found them, held in the
process alone.

A look asks all of them side by side, each through its own server, the Module
server port. One that cannot be reached is missed, with the port's word for
why: it is left out of the run whole, and the next run looks again. The agent
is told of each in a line of its own beside the message, so that it knows what
it lacks before it answers: by its title, and by what the module says that it
keeps, where it says so, since the user asks for a thing by its own name.

An operation is known by its full name, as a run calls it, among those that
the latest look found, and by what its module declares of it. Of two of one
module that a run calls by one name nobody can say which is called, so both
are left out as the module is reached, and left_out is told of that name. No
module and no operation is named here."""

from collections import Counter
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace

from theophilus.added import ADDED
from theophilus.claude_code_tools import tool_name_of, tool_prefix
from theophilus.module_list import NAMED_TWICE, Module
from theophilus.ports.module_server import (
    KEY_MISSING,
    KEY_REFUSED,
    NO_ANSWER,
    NOT_UNDERSTOOD,
    ModuleServer,
    ModuleUnavailable,
    Operation,
    Reached,
)

# What the agent is told of a module that was missed, by its title and why;
# and then what it is to do, of one that says what it keeps, and of any other.
MISSED = (f"{ADDED} The tools of {{title}} are missing from this reply, "
          "because {why}.")
OF_WHAT_IT_KEEPS = ("{keeps} If the user asks for any of that, or speaks of "
                    "something that belongs there, say that {title} cannot "
                    "be reached now. Do not look for it anywhere else, and "
                    "do not say that anything is noted or saved.")
OF_ITS_TOOLS = "If the user asks for something that needs them, say so."
WHY = {NO_ANSWER: "it did not answer",
       KEY_MISSING: "its key is missing",
       KEY_REFUSED: "its key was refused",
       NOT_UNDERSTOOD: "its answer could not be understood"}


@dataclass(frozen=True)
class Look:
    """What one look found: each module that was reached, and the reason of
    each that was missed, by its ID; and what the agent is told of these, the
    empty text for none."""
    reached: Mapping[str, Reached] = field(default_factory=dict)
    missed: Mapping[str, str] = field(default_factory=dict)
    told: str = ""


class Modules:
    """The modules, each with its server. Their order is that in which the
    agent is told of them. left_out is told, at each look, of operations that
    are left out: by their module's ID, the one full name that they have in a
    run, and why, in module_list's word."""

    def __init__(self, servers: Mapping[Module, ModuleServer],
                 left_out: Callable[[str, str, str], None]) -> None:
        self._servers = dict(servers)
        self._left_out = left_out
        self._last = Look()

    def look(self) -> Look:
        """Look for every module now, and return what was found, once each has
        answered or its time is up."""
        if self._servers:
            with ThreadPoolExecutor(len(self._servers)) as side_by_side:
                found = dict(zip(self._servers, side_by_side.map(
                    _reached, self._servers.values())))
            missed = {module: reason for module, reason in found.items()
                      if isinstance(reason, str)}
            self._last = Look(
                {module.id: self._told_apart(module.id, reached)
                 for module, reached in found.items()
                 if module not in missed},
                {module.id: reason for module, reason in missed.items()},
                "\n".join(_told(module, reason)
                          for module, reason in missed.items()))
        return self._last

    def last(self) -> Look:
        """Return what the latest look found, or nothing before any."""
        return self._last

    def operation(self, tool: str) -> Operation | None:
        """Return the operation that a run calls by the name tool, as the
        latest look found it, or None for any other tool."""
        return next((operation for id, reached in self._last.reached.items()
                     for operation in reached.operations
                     if _full_name(id, operation) == tool), None)

    def _told_apart(self, id: str, reached: Reached) -> Reached:
        """A module as it was reached, without the operations that share a
        full name with another of its own."""
        named = Counter(_full_name(id, operation)
                        for operation in reached.operations)
        for name, count in named.items():
            if count > 1:
                self._left_out(id, name, NAMED_TWICE)
        return replace(reached, operations=tuple(
            operation for operation in reached.operations
            if named[_full_name(id, operation)] == 1))


def _full_name(id: str, operation: Operation) -> str:
    """The name by which a run calls an operation of the module id."""
    return tool_prefix(id) + tool_name_of(operation.name)


def _told(module: Module, reason: str) -> str:
    """What the agent is told of a module that was missed, in one line."""
    then = OF_WHAT_IT_KEEPS if module.keeps else OF_ITS_TOOLS
    return f"{MISSED} {then}".format(title=module.title, why=WHY[reason],
                                     keeps=module.keeps)


def _reached(server: ModuleServer) -> Reached | str:
    """What a look found of one module: how it is reached, or why it was
    missed."""
    try:
        return server.reached()
    except ModuleUnavailable as error:
        return error.reason
