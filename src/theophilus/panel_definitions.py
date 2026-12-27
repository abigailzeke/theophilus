"""The definitions of the dashboard's panels: the form of one, and the
reading of those that ship with the package, in DEFINITIONS, which is data
and holds no code.

A definition says what a panel is, once: its ID, its title, its mark, the
size of its tile, the source that fills it, whether it is shown until the
user has chosen, the blocks it may hold, each kind with the fields taken of
it, what leads its list, where it may hold one, how many rows its tile
shows, where it says so, whether its source counts what in it waits for the
user, and the ID of the tool it shows, where it shows one. It knows the
blocks (theophilus.panel_blocks) and nothing of where a source finds its
data, nor of the tool registry: what reads a tool's ID is given by whoever
reads the definitions, and one whose tool has an ID that it cannot read is
refused, so that where a panel's tool comes from is always known. So is one
whose own ID is a tool's that it does not show: that tool has a panel by
the same ID, and an ID is one panel's.

By its mark and its lead the App draws a panel small, by the one thing in
it worth a glance, for a tool it has never heard of as for any other. The
mark is one of MARKS and says what the panel is about, never a picture or a
product: the App has an icon for each, and draws one it does not know as
"tool". The lead is one of LEADS and says what of the first item of a list
is drawn large:

  title    the item's title
  time     when it is
  who      the title, which is whoever wrote, with the note, which is what
           they wrote about
  picture  the file's picture

Each needs a field of the item, which the definition takes.

The size is one of SIZES: how large the panel's tile is until the user
chooses otherwise. A wide tile shows as many rows of the panel's first
block as rows says, where a definition that may hold a list or questions
gives it, and only counts the rest. One that may hold a schedule may give it
too: that is then how many rows the tile asks for, and how many things it
shows in their room is the App's to say. And count is true where the source
counts how many things in the panel wait for the user, a number that is the
source's to give (theophilus.panel_blocks.Given). The sources:

  own       the server's own data, read as the dashboard is
  tool      what is known of the panel's tool
  provider  a fetch through the provider, which is off until the user
            switches it on: such a panel is never shown by default, and a
            definition that says otherwise is refused. What fills it can
            be a stranger's words, so it takes no picture of a file, nor a
            file that a press would open

Only a definition whose source is own takes questions: a tool's server can
be a stranger's too, and nothing but the agent asks the user for anything.

A definition whose source is the provider may also hold "asks", an object
of whatever its source is to be asked for. It is kept as given and not
read here, so that what a fetch needs is between the definition and its
source. None ships yet.

Definitions holds the panels defined one by one, in the order they are
shown, and the generic definition, which gives every other tool a panel:
of_tool makes one, with the tool's ID as its own and as its tool, and the
tool's title.

A file or a definition of another form raises DefinitionRefused, which
says what is wrong with it."""

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from importlib import resources
from typing import Any

from theophilus.panel_blocks import (
    KINDS,
    LIST,
    MOST_ITEMS,
    OF_A_FILE,
    QUESTIONS,
    SCHEDULE,
    is_number,
)
from theophilus.plain_text import is_line, one_line

# The file of the definitions, beside this module.
DEFINITIONS = "panel_definitions.json"

# The sources of what a panel holds.
OWN = "own"
TOOL = "tool"
PROVIDER = "provider"
SOURCES = (OWN, TOOL, PROVIDER)

# What a panel is about, for the App's icon of it.
MARKS = ("queue", "memory", "context", "usage", "files", "calendar", "mail",
         "subagents", "tool")

# How large a panel's tile is.
SIZES = ("small", "wide", "tall")

# What of a list's first item is drawn large, each with the field of an
# item that it needs.
LEADS = {"title": "title", "time": "time", "who": "note",
         "picture": "picture"}

# The members of a definition, the generic's and any other's: those it
# has, and those it may have. A lead is needed where it may hold a list,
# and refused where it may not.
_GENERIC = frozenset({"mark", "size", "source", "shown", "blocks"})
_GENERIC_OPTIONAL = frozenset({"lead", "rows"})
_NEEDED = _GENERIC | {"id", "title"}
_OPTIONAL = _GENERIC_OPTIONAL | {"count", "tool", "asks"}

# What reads a tool's ID: given one, returns the tool's kind and its name, or
# None for an ID that is no tool's; and what such an ID looks like, for
# whoever writes a definition and is refused.
ReadTool = Callable[[str], tuple[str, str] | None]
TOOL_ID = "connection:fares"


class DefinitionRefused(ValueError):
    """A definition not of the form."""


@dataclass(frozen=True)
class Definition:
    """One panel's definition. mark is one of MARKS, and size one of SIZES;
    blocks holds the kinds of block it may hold, each with the fields taken
    of it; lead, one of LEADS, or None for one that may hold no list; rows,
    how many rows of its first block a wide tile asks for, or None where it
    does not say; count, whether its source counts what waits for the user;
    tool, the ID of the tool it shows, or None; and asks, what its source
    is asked for, or None."""
    id: str
    title: str
    mark: str
    size: str
    source: str
    shown: bool
    blocks: Mapping[str, frozenset[str]]
    lead: str | None = None
    rows: int | None = None
    count: bool = False
    tool: str | None = None
    asks: Mapping[str, Any] | None = None


@dataclass(frozen=True)
class Definitions:
    """The panels defined, in order, and the definition of every other
    tool's."""
    panels: tuple[Definition, ...]
    generic: Definition

    def of_tool(self, id: str, title: str) -> Definition:
        """The generic panel of the tool whose ID is id, titled title, or by
        its ID where title leaves nothing to read, each as one line."""
        return replace(self.generic, id=id,
                       title=one_line(title) or one_line(id), tool=id)


def shipped(read_tool: ReadTool) -> Definitions:
    """Return the definitions that ship with the package."""
    return definitions_of(json.loads(
        resources.files(__package__).joinpath(DEFINITIONS)
        .read_text(encoding="utf-8")), read_tool)


def definitions_of(data: Any, read_tool: ReadTool) -> Definitions:
    """Return the definitions data, a file's JSON, holds: {"panels": [...],
    "tool": {...}}, the last the generic one."""
    if not isinstance(data, dict) or set(data) != {"panels", "tool"} or \
            not isinstance(data["panels"], list):
        raise DefinitionRefused("the definitions are an object of panels, a "
                                "list, and tool")
    panels = tuple(definition_of(each, read_tool) for each in data["panels"])
    for named in ([panel.id for panel in panels],
                  [panel.tool for panel in panels if panel.tool is not None]):
        if len(set(named)) != len(named):
            raise DefinitionRefused("two definitions have one ID, or show "
                                    "one tool")
    generic = data["tool"]
    _held("the generic definition", generic, _GENERIC, _GENERIC_OPTIONAL)
    # Its ID and its title are each tool's own.
    return Definitions(panels, definition_of(
        {**generic, "id": "tool", "title": "Tool"}, read_tool))


def definition_of(data: Any, read_tool: ReadTool) -> Definition:
    """Return the definition data, a JSON object, holds."""
    _held(_named(data), data, _NEEDED, _OPTIONAL)
    id, source, shown = data["id"], data["source"], data["shown"]
    mark, size, count = data["mark"], data["size"], data.get("count", False)
    if not is_line(id) or not is_line(data["title"]):
        raise DefinitionRefused("a definition's ID and title are each one "
                                "line")
    if mark not in MARKS:
        raise DefinitionRefused(f"{id}: its mark is one of "
                                f"{', '.join(MARKS)}")
    if size not in SIZES:
        raise DefinitionRefused(f"{id}: its size is one of "
                                f"{', '.join(SIZES)}")
    if source not in SOURCES:
        raise DefinitionRefused(f"{id}: its source is one of "
                                f"{', '.join(SOURCES)}")
    if not isinstance(shown, bool):
        raise DefinitionRefused(f"{id}: shown is true or false")
    if not isinstance(count, bool):
        raise DefinitionRefused(f"{id}: count is true or false")
    if source == PROVIDER and shown:
        raise DefinitionRefused(f"{id}: a panel the provider fills is not "
                                f"shown by default")
    tool, asks = data.get("tool"), data.get("asks")
    if tool is not None and (not is_line(tool) or read_tool(tool) is None):
        raise DefinitionRefused(f"{id}: its tool is a tool's ID, its kind "
                                f"and its name, as {TOOL_ID}")
    if tool != id and read_tool(id) is not None:
        raise DefinitionRefused(f"{id}: its ID is that of a tool which it "
                                f"does not show, and which has a panel of "
                                f"its own")
    if asks is not None and (source != PROVIDER or
                             not isinstance(asks, dict)):
        raise DefinitionRefused(f"{id}: asks is an object, of a definition "
                                f"whose source is {PROVIDER}")
    blocks = _blocks(id, data["blocks"])
    if source != OWN and QUESTIONS in blocks:
        raise DefinitionRefused(f"{id}: a definition whose source is not "
                                f"{OWN} takes no {QUESTIONS}, since a "
                                f"stranger's words can fill its panel, and "
                                f"only the agent asks the user for anything")
    of_a_file = OF_A_FILE & frozenset().union(*blocks.values())
    if source == PROVIDER and of_a_file:
        raise DefinitionRefused(f"{id}: a panel the provider fills takes no "
                                f"{', '.join(sorted(of_a_file))}")
    return Definition(id, data["title"], mark, size, source, shown, blocks,
                      _lead(id, data.get("lead"), blocks),
                      _rows(id, data, blocks), count, tool, asks)


def _named(data: Any) -> str:
    """What a refusal calls the definition data holds: its ID; its title,
    where it has no ID that is one line; or, with neither, a definition."""
    given = data if isinstance(data, dict) else {}
    return next((given[name] for name in ("id", "title")
                 if is_line(given.get(name))), "a definition")


def _held(whose: str, data: Any, needed: frozenset[str],
          optional: frozenset[str]) -> None:
    """Refuse data, which a refusal calls whose, unless it is an object of
    every member needed, and of no other but those that are optional."""
    if not isinstance(data, dict):
        raise DefinitionRefused(f"{whose} is an object of "
                                f"{', '.join(sorted(needed))}")
    if missing := needed - set(data):
        raise DefinitionRefused(f"{whose}: it has no "
                                f"{', '.join(sorted(missing))}")
    if others := set(data) - needed - optional:
        raise DefinitionRefused(f"{whose}: it may not hold "
                                f"{', '.join(sorted(others))}, since each "
                                f"member is one of "
                                f"{', '.join(sorted(needed | optional))}")


def _lead(id: str, given: Any,
          blocks: Mapping[str, frozenset[str]]) -> str | None:
    """Return what leads the list a definition may hold, one of LEADS whose
    field its items take, or None for a definition that may hold no list."""
    items = blocks.get(LIST)
    if items is None:
        if given is not None:
            raise DefinitionRefused(f"{id}: lead is of a definition that may "
                                    f"hold a {LIST}")
        return None
    if not isinstance(given, str) or given not in LEADS:
        raise DefinitionRefused(f"{id}: a definition that may hold a {LIST} "
                                f"has a lead, one of {', '.join(LEADS)}")
    if LEADS[given] not in items:
        raise DefinitionRefused(f"{id}: the lead {given} needs the "
                                f"{LIST}'s {LEADS[given]}")
    return given


def _rows(id: str, data: Mapping[str, Any],
          blocks: Mapping[str, frozenset[str]]) -> int | None:
    """Return how many rows of its first block a definition has a wide tile
    ask for, as data gives it, or None for one that does not say."""
    if "rows" not in data:
        return None
    rows = data["rows"]
    if blocks.keys().isdisjoint((LIST, QUESTIONS, SCHEDULE)):
        raise DefinitionRefused(f"{id}: rows is of a definition that may "
                                f"hold a {LIST}, {QUESTIONS} or a {SCHEDULE}")
    if not is_number(rows) or rows > MOST_ITEMS:
        raise DefinitionRefused(f"{id}: rows is a whole number from 1 to "
                                f"{MOST_ITEMS}")
    return rows


def _blocks(id: str, given: Any) -> dict[str, frozenset[str]]:
    """Return the blocks a definition may hold: known kinds, each with
    known fields, every one it needs among them, and one at least of those
    it holds exactly one of."""
    if not isinstance(given, dict) or not given:
        raise DefinitionRefused(f"{id}: blocks is an object of the kinds it "
                                f"may hold")
    blocks = {}
    for name, fields in given.items():
        kind = KINDS.get(name)
        if kind is None or not isinstance(fields, list) or \
                not all(isinstance(field, str) for field in fields):
            raise DefinitionRefused(f"{id}: each block is a known kind with "
                                    f"a list of its fields")
        taken = frozenset(fields)
        if not kind.needs <= taken <= set(kind.fields) or \
                (kind.one_of and not kind.one_of & taken):
            raise DefinitionRefused(f"{id}: {name} takes fields it does not "
                                    f"have, or not those it needs")
        blocks[name] = taken
    return blocks
