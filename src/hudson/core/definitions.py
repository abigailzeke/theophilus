"""What defines a collection: one file of collections/, named by the
collection's ID, and nothing else. No code names a collection.

  id      what the agent and the store know it by
  title   what the user calls it
  one     what the user calls one item of it
  kept    what is kept of it:
    holds      what it is for, in a sentence that the agent reads
    name       the field that an item is called by, a line that is needed
    fields     its fields by their names, each with its type and whether it
               is needed
    statuses   those that an item may have, each with its ID and its title.
               A new item has the first
    day        where its items have one: the fields it goes from and to,
               both times, and the statuses that are still open

A definition that has anything else, or that does not agree with itself, is
refused, and so is one whose part of the store would be another tool's."""

import json
import re
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from importlib import resources
from typing import Any

from hudson.core.fields import FIELDS, LINE, TIME

_FOLDER = resources.files(__package__).joinpath("collections")

_ID = re.compile("[a-z][a-z0-9_-]*")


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
class Definition:
    id: str
    title: str
    one: str
    holds: str
    name: str
    fields: Mapping[str, Field]
    statuses: Mapping[str, str]
    day: Day | None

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
    whole = _object(data, "the definition", "id", "title", "one", "kept")
    kept = _object(whole["kept"], "kept", "holds", "name", "fields",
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
    return Definition(
        _id(whole["id"], "id"), _words(whole["title"], "title"),
        _words(whole["one"], "one"), _words(kept["holds"], "kept.holds"),
        name, fields, statuses,
        _day(kept["day"], fields, statuses) if "day" in kept else None)


def _field(given: Any, where: str) -> Field:
    given = _object(given, where, "type", may=("needed",))
    needed = given.get("needed", False)
    if not isinstance(needed, bool):
        raise DefinitionRefused(f"{where}.needed is not true or false")
    return Field(_one_of(given["type"], FIELDS, f"{where}.type",
                         "a type of a field"), needed)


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
    return Day(start, end, tuple(
        _one_of(status, statuses, "kept.day.open", "one of its statuses")
        for status in _list(given["open"], "kept.day.open")))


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
