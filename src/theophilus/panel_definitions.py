"""The definitions of the dashboard's panels: the form of one; the reading of
those that ship with the package, in DEFINITIONS, which is data and holds no
code; and the making of one of what a module, a service installed with
Theophilus, says of a panel that it offers.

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
  server    the module that offers the panel. It knows no file of the
            Workspace's, so it takes none either

Only a definition whose source is own takes questions: a tool's server can
be a stranger's too, and nothing but the agent asks the user for anything.

A definition whose source is the provider may also hold "asks", an object
of whatever its source is to be asked for. It is kept as given and not
read here, so that what a fetch needs is between the definition and its
source. None ships yet.

Definitions holds the panels defined one by one, in the order they are
shown, and the generic definition, which gives every other tool a panel:
of_tool makes one, with the tool's ID as its own and as its tool, and the
tool's title. No two of them show one tool.

A panel that a module offers is held to the same rules, by offered: it says
its size, whether it is shown, its rows, its lead and its blocks, and the rest
is made here, since its mark is "tool", its tool the module and its source
"server", and it counts nothing. A module may offer several, which all show
that one tool. Such a definition has three things more: service, the module's
title; icon, a picture of its own, where the module gives one that is not
refused, whose shapes alone are used (theophilus.panel_icon); and empty, what
it says while it holds nothing and what the user can do then, where the module
says so. said_by puts the agent's name in those two lines, in the place of
AGENT. And unreached makes the one panel of a module of which none is known
yet: it holds nothing, and is there to say why.

A file or a definition of another form raises DefinitionRefused, which
says what is wrong with it."""

import base64
import json
import math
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
from theophilus.panel_icon import MOST as MOST_OF_AN_ICON
from theophilus.panel_icon import icon_of
from theophilus.plain_text import is_line, one_line

# The file of the definitions, beside this module.
DEFINITIONS = "panel_definitions.json"

# The sources of what a panel holds.
OWN = "own"
TOOL = "tool"
PROVIDER = "provider"
SERVER = "server"
SOURCES = (OWN, TOOL, PROVIDER, SERVER)

# The sources that take nothing of a file, each as a refusal names it.
_NO_FILE = {PROVIDER: "the provider", SERVER: "a service"}

# What a panel is about, for the App's icon of it.
MARKS = ("queue", "memory", "context", "usage", "files", "calendar", "mail",
         "subagents", "tool")

# How large a panel's tile is.
SIZES = ("small", "wide", "tall")

# The mark of a panel that a module offers, and of one of a module of which
# none is known, with the size of that.
_OF_A_MODULE = "tool"
_OF_ONE_UNREACHED = "small"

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

# What a module says of a panel that it offers, beside its title and its icon:
# the template of the addresses of its days, which its source reads it by, and
# what it says while it holds nothing among it.
_OFFERED = frozenset({"size", "shown", "blocks", "day"})
_OFFERED_OPTIONAL = _GENERIC_OPTIONAL | {"empty"}

# What stands for the agent's name in a module's words; and what is said while
# the agent has none.
AGENT = "{agent}"
NAMELESS = "the agent"

# How an icon that is whole in its own address begins, and how long such an
# address is at the most: four characters for every three bytes.
_ICON = "data:image/svg+xml;base64,"
_LONGEST_ICON = len(_ICON) + 4 * math.ceil(MOST_OF_AN_ICON / 3)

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
    is asked for, or None. icon, empty and service are of a panel that a
    module offers, and None for any other: the address of a picture of its
    own, whole in it, or None; what it says while it holds nothing, two lines,
    or None; and the module's title."""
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
    icon: str | None = None
    empty: tuple[str, ...] | None = None
    service: str | None = None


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
    if source in _NO_FILE and of_a_file:
        raise DefinitionRefused(f"{id}: a panel {_NO_FILE[source]} fills "
                                f"takes no {', '.join(sorted(of_a_file))}")
    return Definition(id, data["title"], mark, size, source, shown, blocks,
                      _lead(id, data.get("lead"), blocks),
                      _rows(id, data, blocks), count, tool, asks)


def offered(says: Mapping[str, Any], *, id: str, title: Any, icon: Any,
            tool: str, service: str, read_tool: ReadTool) -> Definition:
    """Return the definition of a panel that a module offers, by the name id
    on the dashboard, titled title. says holds what the module says of it, and
    icon the address of its icon, or None; tool is the module's ID as a tool,
    and service its title. Where the icon is refused the panel has none."""
    held = {key: value for key, value in says.items() if value is not None}
    _held(id, held, _OFFERED, _OFFERED_OPTIONAL)
    day, empty = held.pop("day"), held.pop("empty", None)
    if not is_line(day):
        raise DefinitionRefused(f"{id}: day is a template of addresses, one "
                                f"line")
    if empty is not None and not (isinstance(empty, (list, tuple)) and
                                  len(empty) == 2 and
                                  all(map(is_line, empty))):
        raise DefinitionRefused(f"{id}: empty is two lines")
    return replace(
        definition_of({**held, "id": id, "title": title,
                       "mark": _OF_A_MODULE, "source": SERVER, "tool": tool},
                      read_tool),
        icon=_icon(icon), empty=None if empty is None else tuple(empty),
        service=service)


def said_by(definition: Definition, agent: str | None) -> Definition:
    """Return definition with the agent's name in what it says while it holds
    nothing, or with NAMELESS there for None, each line a line still."""
    if definition.empty is None:
        return definition
    return replace(definition, empty=tuple(
        one_line(line.replace(AGENT, agent or NAMELESS))
        for line in definition.empty))


def unreached(tool: str, service: str) -> Definition:
    """Return the panel of a module of which none is known yet, whose ID as a
    tool is tool, and whose title is service."""
    return Definition(tool, service, _OF_A_MODULE, _OF_ONE_UNREACHED, SERVER,
                      True, {}, tool=tool, service=service)


def _icon(given: Any) -> str | None:
    """Return the address of an icon made anew of the one at the address
    given, each whole in its address, or None for one that is refused."""
    if not isinstance(given, str) or not given.startswith(_ICON) or \
            len(given) > _LONGEST_ICON:
        return None
    try:
        made = icon_of(base64.b64decode(given.removeprefix(_ICON),
                                        validate=True))
    except ValueError:
        return None
    return None if made is None else \
        _ICON + base64.b64encode(made).decode("ascii")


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
