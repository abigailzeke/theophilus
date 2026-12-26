"""The tool registry: every tool Theophilus knows, in one list, wherever
each comes from.

Its sources each tell what they know of a tool, as an Entry of this
module's type, in this module's words: the registry joins what they tell
by the tool's ID, and does nothing else. A source leaves None whatever it
does not know. Each member of a joined entry is that of the first source,
in the order the registry is given them, that knows it; a state no source
knows is NOT_SEEN; and tools no source knows stay None. A source that
knows of a tool only what a run said of it, and not that it is still
there, gives no title: an ID that no source titles is no entry, so a tool
its own list no longer holds is not registered.

A tool's ID is its kind and its name, as tool_id writes it and
kind_and_name reads it. The list is in the order the sources first name
each tool. Nothing is kept: the sources are read each time the registry
is. An entry holds nothing of how a tool is reached: no command, argument,
variable, address or key."""

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace

# Where a tool comes from: Claude Code, Theophilus's own Tool server, a
# service installed with Theophilus, the user's list of MCP servers, or the
# user's Claude account.
BUILT_IN = "built-in"
OWN = "own"
MODULE = "module"
CONNECTION = "connection"
ACCOUNT = "account"
KINDS = (BUILT_IN, OWN, MODULE, CONNECTION, ACCOUNT)

# The states of a tool. NOT_SEEN is that of one whose state no source
# knows, as before any run has named it.
CONNECTED = "connected"
NEEDS_SIGN_IN = "needs sign-in"
FAILED = "failed"
PENDING = "pending"
DISABLED = "disabled"
NOT_SEEN = "not seen"


@dataclass(frozen=True)
class Tool:
    """One tool of an entry: its own name, and the name it is called by."""
    name: str
    called: str


@dataclass(frozen=True)
class Entry:
    """What is known of one registered tool.

    id is tool_id of its kind, one of KINDS, and its name; title, what it
    is called where a user reads it; state, one of those above; and tools,
    what it offers the agent, in its own order. As a source gives one,
    title, state and tools are each None where the source does not know it;
    as the registry gives one, tools alone may be."""
    id: str
    kind: str
    title: str | None = None
    state: str | None = None
    tools: tuple[Tool, ...] | None = None


# What reads one source: a function that tells what it knows now.
Source = Callable[[], Iterable[Entry]]


def tool_id(kind: str, name: str) -> str:
    """The ID of the tool of kind, one of KINDS, named name."""
    return f"{kind}:{name}"


def kind_and_name(id: str) -> tuple[str, str] | None:
    """The kind and the name tool_id made id of, or None for an ID that is
    no tool's."""
    kind, _, name = id.partition(":")
    return (kind, name) if kind in KINDS and name else None


class ToolRegistry:
    """The entries of sources, joined by ID each time they are read."""

    def __init__(self, sources: Sequence[Source]) -> None:
        self._sources = tuple(sources)

    def read(self) -> tuple[Entry, ...]:
        """Return every registered tool. What a source raises is raised."""
        joined: dict[str, Entry] = {}
        for source in self._sources:
            for told in source():
                known = joined.get(told.id)
                joined[told.id] = told if known is None else \
                    _joined(known, told)
        return tuple(replace(entry, state=entry.state or NOT_SEEN)
                     for entry in joined.values() if entry.title is not None)


def _joined(known: Entry, told: Entry) -> Entry:
    """Return known, with what it does not know taken from told."""
    return replace(known, **{
        member: getattr(told, member) for member in ("title", "state", "tools")
        if getattr(known, member) is None})
