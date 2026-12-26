"""The tool registry's sources: what each part that knows of tools tells
the registry, turned from its own words into the registry's.

  built_in     the built-in tools of a message's run, by their names, but
               for the one that starts subagents
  own          the Tool server's table of the agent's tools, by their
               names
  modules      the services installed with Theophilus, by their IDs and
               titles, and which of them the last look missed
  connections  the user's list of MCP servers, by their names alone
  last_run     the MCP servers the latest message's run named as it
               started, with each one's state and its tools

Each is given what its part holds and returns entries; none reads a part
itself, and the composition root binds each to what it reads. Of a server
in the user's list, of a module, or of the Tool server, last_run tells the
state and the tools and no title, since their own lists say which there are: a
connection the user has removed is no longer registered, though the latest
run had it. The account's connectors are known from a run alone, so it
titles those, and unseen gives the entry of one that the latest run did not
name, or that no run has named since the start. A connector that the user
has turned off is disabled by either, since no run will have it."""

from collections.abc import Collection, Iterable, Mapping
from typing import Any

from theophilus.claude_code_tools import (
    AGENT,
    CONNECTOR_PREFIX,
    TOOL_SEARCH,
    TOOL_SERVER,
    WEB_FETCH,
    WEB_SEARCH,
    name_problem,
    tool_prefix,
)
from theophilus.tool_registry import (
    ACCOUNT,
    BUILT_IN,
    CONNECTED,
    CONNECTION,
    DISABLED,
    FAILED,
    MODULE,
    NEEDS_SIGN_IN,
    NOT_SEEN,
    OWN,
    PENDING,
    Entry,
    Tool,
    kind_and_name,
    tool_id,
)

# The titles of the built-in tools whose names are not words as they stand.
# Any other is titled by its name.
BUILT_IN_TITLES = {WEB_SEARCH: "Web search", WEB_FETCH: "Web fetch",
                   TOOL_SEARCH: "Tool search"}

# The title of the Tool server's entry.
OWN_TITLE = "Theophilus"

# Each state Claude Code gives a server, as the registry's.
SERVER_STATES = {"connected": CONNECTED, "needs-auth": NEEDS_SIGN_IN,
                 "failed": FAILED, "pending": PENDING, "disabled": DISABLED}


def built_in(names: Iterable[str]) -> tuple[Entry, ...]:
    """The built-in tools named names, one entry each, connected in every
    run, but AGENT: what it starts are the subagents, which the App reads as
    a list of their own. This function alone decides which has an entry."""
    return tuple(Entry(tool_id(BUILT_IN, name), BUILT_IN,
                       BUILT_IN_TITLES.get(name, name), CONNECTED,
                       (Tool(name, name),))
                 for name in names if name != AGENT)


def own(names: Iterable[str]) -> tuple[Entry, ...]:
    """The Tool server, offering the agent's tools named names."""
    return (Entry(tool_id(OWN, TOOL_SERVER), OWN, OWN_TITLE,
                  tools=_tools(TOOL_SERVER, names)),)


def modules(titles: Iterable[tuple[str, str]],
            missed: Collection[str] = ()) -> tuple[Entry, ...]:
    """The services installed with Theophilus, each given by its ID and its
    title. One whose ID is among missed is not to be reached, as the latest
    message's run found it, which says more than a run before it did."""
    return tuple(Entry(tool_id(MODULE, id), MODULE, title,
                       FAILED if id in missed else None)
                 for id, title in titles)


def connections(names: Iterable[object],
                reserved: Collection[str] = ()) -> tuple[Entry, ...]:
    """The servers of the user's list, by their names. One that name_problem
    refuses, as a file changed by hand may name one, or one that has the ID
    of a module, which reserved holds, is left out of every run by that same
    rule, and so is no tool."""
    return tuple(Entry(tool_id(CONNECTION, name), CONNECTION, name)
                 for name in names if name_problem(name, reserved) is None)


def last_run(servers: Iterable[Mapping[str, Any]],
             kinds: Mapping[str, str],
             off: Collection[str] = ()) -> tuple[Entry, ...]:
    """The servers a run named, each {"name", "status", "from", "tools"},
    with the names of its tools as it names them, or None when the run
    listed none.

    kinds gives the kind of tool each word of "from" stands for; a server
    from anywhere else is left out. off holds the kinds the user has turned
    off since, each tool of which is DISABLED, whatever the run found. A
    state that is no word of SERVER_STATES is not known. Nor is what a
    server offers when it is not connected and the run listed no tool of
    its own."""
    entries = []
    for server in servers:
        kind = kinds.get(server["from"])
        if kind is None:
            continue
        name = server["name"]
        state = DISABLED if kind in off else \
            SERVER_STATES.get(server["status"])
        listed = server["tools"]
        entries.append(Entry(
            tool_id(kind, name), kind,
            _account_title(name) if kind == ACCOUNT else None, state,
            None if listed is None or (not listed and state != CONNECTED)
            else _tools(name, listed)))
    return tuple(entries)


def unseen(id: str, off: Collection[str] = ()) -> Entry | None:
    """The entry of a tool that no source names now, by its ID, when it is
    of the kind that is known from a run alone, one of the account's
    connectors: DISABLED while its kind is among off, the kinds the user
    has turned off, and else NOT_SEEN. None for any other, which is no
    longer there."""
    kind, name = kind_and_name(id) or (None, "")
    if kind != ACCOUNT:
        return None
    return Entry(id, kind, _account_title(name),
                 DISABLED if kind in off else NOT_SEEN)


def _tools(server: str, names: Iterable[str]) -> tuple[Tool, ...]:
    """The tools of server, each by its name there and by its full name."""
    prefix = tool_prefix(server)
    return tuple(Tool(name, prefix + name) for name in names)


def _account_title(name: str) -> str:
    """A connector's name without what begins every connector's: "Gmail" for
    "claude.ai Gmail". One with nothing after it is titled whole."""
    return name.removeprefix(CONNECTOR_PREFIX).strip() or name
