"""What defines a collection: one file of collections/, named by the
collection's ID, with its icon's beside it, and nothing else. No code names a
collection.

  id      what the agent and the store know it by, and its panel is known by
  title   what the user calls it
  one     what the user calls one item of it
  kept    what is kept of it:
    holds      what it is for, in a sentence that the agent reads
    saved      when an item is saved in it, in sentences that the agent reads
    name       the field that an item is called by, a line that is needed
    fields     its fields by their names, each with its type and whether it
               is needed
    statuses   those that an item may have, each with its ID and its title.
               A new item has the first
    day        where its items have one: the fields it goes from and to,
               both times, and the statuses that are still open
  shown   where it has a panel, how that is drawn:
    icon       the name of its icon's file, which ends in .svg
    size       how large it is before the user has chosen: small, wide or tall
    shown      whether it is shown before the user has chosen
    rows       how many rows it has, from 1 to MOST_ROWS
    as         what it holds of a day: under schedule the statuses of the
               items that are there, under done those of them that are done,
               and under untimed what heads the items of a date alone
    empty      what it says while it holds nothing, on two lines

What a panel shows as it stands, the title among it, is a line as a panel's
block takes one, and {agent} stands in it for the agent's name.

A definition that has anything else, or that does not agree with itself, is
refused, and so is one whose part of the store would be another tool's."""

import json
import os
import re
import stat
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from importlib import resources
from typing import Any

from hudson.core.fields import FIELDS, LINE, TIME
from hudson.core.text import as_line
from hudson.core.tool import Refused

_FOLDER = resources.files(__package__).joinpath("collections")

_ID = re.compile("[a-z][a-z0-9_-]*")

_SIZES = ("small", "wide", "tall")
MOST_ROWS = 10

_ICON = re.compile(rf"{_ID.pattern}[.]svg")

# How many bytes an icon's file has at the most.
MOST_OF_AN_ICON = 8 * 1024

# What stands in a line for the agent's name.
_AGENT = "{agent}"


class DefinitionRefused(Exception):
    """A definition cannot be used. The message says where it is wrong."""


@dataclass(frozen=True)
class Field:
    """One field: the name of its type, and whether every item has it."""

    type: str
    needed: bool

    @property
    def says(self) -> str:
        return FIELDS[self.type].says


@dataclass(frozen=True)
class Day:
    """How an item has a day: the fields that it goes from and to, and the
    statuses in which it is not over when its day is."""

    start: str
    end: str
    open: tuple[str, ...]


@dataclass(frozen=True)
class Shown:
    """How a collection is shown on its panel: the file of its icon; how large
    the panel is and whether it is shown, each before the user has chosen, and
    its rows; the statuses whose items a day has there, and those of them that
    are done; what heads the items of a date alone; and what the panel says
    while it holds nothing."""

    icon: bytes
    size: str
    shown: bool
    rows: int
    scheduled: tuple[str, ...]
    done: tuple[str, ...]
    untimed: str
    empty: tuple[str, ...]


@dataclass(frozen=True)
class Definition:
    id: str
    title: str
    one: str
    holds: str
    saved: str
    name: str
    fields: Mapping[str, Field]
    statuses: Mapping[str, str]
    day: Day | None
    shown: Shown | None

    def of_type(self, *types: str) -> tuple[str, ...]:
        """The names of the fields that are of one of these types."""
        return tuple(name for name, field in self.fields.items()
                     if field.type in types)


def shipped(taken: Collection[str] = ()) -> tuple[Definition, ...]:
    """The definition of each collection there is, by the names of their
    files, which end in .json: no other file beside them is read. taken are
    the parts of the store that other tools have. Raises DefinitionRefused,
    which names the file."""
    found = []
    files = (file for file in _FOLDER.iterdir()
             if file.name.endswith(".json"))
    for file in sorted(files, key=lambda file: file.name):
        try:
            definition = definition_of(json.loads(file.read_text("utf-8")))
            if file.name != f"{definition.id}.json":
                raise DefinitionRefused("its own name is not its id")
            if definition.id in taken:
                raise DefinitionRefused("its id is another tool's part of "
                                        "the store")
        except UnicodeDecodeError as error:
            raise DefinitionRefused(f"{file.name}: it is not UTF-8"
                                    ) from error
        except json.JSONDecodeError as error:
            raise DefinitionRefused(f"{file.name}: it is not JSON") from error
        except DefinitionRefused as refused:
            raise DefinitionRefused(f"{file.name}: {refused}") from refused
        found.append(definition)
    return tuple(found)


def definition_of(data: Any) -> Definition:
    """The definition that data is, as JSON has it. Raises
    DefinitionRefused."""
    whole = _object(data, "the definition", "id", "title", "one", "kept",
                    may=("shown",))
    kept = _object(whole["kept"], "kept", "holds", "saved", "name", "fields",
                   "statuses", may=("day",))
    fields = {_id(name, "a name in kept.fields"): _field(
        given, f"kept.fields.{name}")
        for name, given in _object(kept["fields"], "kept.fields",
                                   may=None).items()}
    statuses = _statuses(kept["statuses"])
    name = _one_of(kept["name"], [
        name for name, field in fields.items()
        if field.type == LINE and field.needed],
        "kept.name", "a line among its fields that is needed")
    day = _day(kept["day"], fields, statuses) if "day" in kept else None
    return Definition(
        _id(whole["id"], "id"),
        (_line if "shown" in whole else _words)(whole["title"], "title"),
        _words(whole["one"], "one"), _words(kept["holds"], "kept.holds"),
        _words(kept["saved"], "kept.saved"), name, fields, statuses, day,
        _shown(whole["shown"], statuses, day) if "shown" in whole else None)


def _field(given: Any, where: str) -> Field:
    given = _object(given, where, "type", may=("needed",))
    return Field(_one_of(given["type"], FIELDS, f"{where}.type",
                         "a type of a field"),
                 _true_or_false(given.get("needed", False),
                                f"{where}.needed"))


def _statuses(given: Any) -> Mapping[str, str]:
    where = "kept.statuses"
    each = [_object(status, f"{where}[{place}]", "id", "title")
            for place, status in enumerate(_list(given, where))]
    statuses = {_id(status["id"], f"{where}[{place}].id"): _words(
        status["title"], f"{where}[{place}].title")
        for place, status in enumerate(each)}
    if len(statuses) < len(each):
        raise DefinitionRefused(f"{where} has one ID twice")
    return statuses


def _day(given: Any, fields: Mapping[str, Field],
         statuses: Mapping[str, str]) -> Day:
    given = _object(given, "kept.day", "from", "to", "open")
    times = [name for name, field in fields.items() if field.type == TIME]
    start, end = (_one_of(given[each], times, f"kept.day.{each}",
                          "a time among its fields")
                  for each in ("from", "to"))
    return Day(start, end, _some_of(given["open"], statuses, "kept.day.open",
                                    "one of its statuses"))


def _shown(given: Any, statuses: Mapping[str, str], day: Day | None
           ) -> Shown:
    given = _object(given, "shown", "icon", "size", "shown", "rows", "as",
                    "empty")
    held = _object(given["as"], "shown.as", "schedule", "done", "untimed")
    if day is None:
        raise DefinitionRefused("shown.as has a schedule, and kept has no "
                                "day")
    scheduled = _some_of(held["schedule"], statuses, "shown.as.schedule",
                         "one of its statuses")
    rows = given["rows"]
    if type(rows) is not int or not 1 <= rows <= MOST_ROWS:
        raise DefinitionRefused(f"shown.rows is not a whole number from 1 to "
                                f"{MOST_ROWS}")
    empty = _list(given["empty"], "shown.empty")
    if len(empty) != 2:
        raise DefinitionRefused("shown.empty is not two lines")
    return Shown(
        _icon(given["icon"]),
        _one_of(given["size"], _SIZES, "shown.size",
                f"one of {', '.join(_SIZES)}"),
        _true_or_false(given["shown"], "shown.shown"), rows, scheduled,
        _some_of(held["done"], scheduled, "shown.as.done",
                 "one of those in shown.as.schedule"),
        _line(held["untimed"], "shown.as.untimed"),
        tuple(_line(each, "shown.empty") for each in empty))


def _icon(given: Any) -> bytes:
    """What an icon's file holds, which lies beside the definition. What it is
    is asked before it is opened, since to open a pipe is to wait for another
    end of it, and a link leads out of the folder."""
    if not isinstance(given, str) or not _ICON.fullmatch(given):
        raise DefinitionRefused("shown.icon is not the plain name of a file "
                                "that ends in .svg")
    icon = _FOLDER.joinpath(given)
    try:
        status = os.lstat(icon)
    except FileNotFoundError as error:
        raise DefinitionRefused("shown.icon is a file that is not beside it"
                                ) from error
    if not stat.S_ISREG(status.st_mode):
        raise DefinitionRefused("shown.icon is not a plain file, which a "
                                "link, a folder and a pipe are not")
    if status.st_size > MOST_OF_AN_ICON:
        raise DefinitionRefused(f"shown.icon has more than "
                                f"{MOST_OF_AN_ICON:,} bytes")
    if not os.access(icon, os.R_OK):
        raise DefinitionRefused("shown.icon is a file that cannot be read")
    return icon.read_bytes()


def _object(given: Any, where: str, *needed: str,
            may: Collection[str] | None = ()) -> Mapping[str, Any]:
    """An object with the members it needs and no more than those it may
    have, which are any where may is None."""
    if not isinstance(given, dict):
        raise DefinitionRefused(f"{where} is not an object")
    for name in needed:
        if name not in given:
            raise DefinitionRefused(f"{where} has no {name}")
    for name in given:
        if may is not None and name not in {*needed, *may}:
            raise DefinitionRefused(f"{where} has {name}, which is not known")
    return given


def _list(given: Any, where: str) -> list[Any]:
    if not isinstance(given, list) or not given:
        raise DefinitionRefused(f"{where} is not a list of one or more")
    return given


def _words(given: Any, where: str) -> str:
    if not isinstance(given, str) or not given.strip():
        raise DefinitionRefused(f"{where} is not a text")
    return given


def _line(given: Any, where: str) -> str:
    """A text that a panel shows as it stands."""
    try:
        kept = FIELDS[LINE].held(given, where)
    except Refused:
        kept = None
    if kept is None or kept != as_line(kept):
        raise DefinitionRefused(f"{where} is not {FIELDS[LINE].says}, with "
                                f"no space round it and no tab or mark that "
                                f"turns the direction of text in it")
    if set("{}") & set(kept.replace(_AGENT, "")):
        raise DefinitionRefused(f"{where} has another word in braces than "
                                f"{_AGENT}")
    return kept


def _true_or_false(given: Any, where: str) -> bool:
    if not isinstance(given, bool):
        raise DefinitionRefused(f"{where} is not true or false")
    return given


def _id(given: Any, where: str) -> str:
    if not isinstance(given, str) or not _ID.fullmatch(given):
        raise DefinitionRefused(f"{where} is not a word of small letters, "
                                f"digits, _ and -")
    return given


def _one_of(given: Any, those: Collection[str], where: str, what: str
            ) -> str:
    if not isinstance(given, str) or given not in those:
        raise DefinitionRefused(f"{where} is not {what}")
    return given


def _some_of(given: Any, those: Collection[str], where: str, what: str
             ) -> tuple[str, ...]:
    return tuple(_one_of(each, those, where, what)
                 for each in _list(given, where))
