"""The collections as one tool: three operations over every one there is,
which read a collection, save an item in it and remove one, and a panel for
each that is shown. What the agent is told of them, which there are and how
each is shown is made from their definitions."""

from collections.abc import Iterable, Mapping
from datetime import date
from typing import Any

from hudson.core.collection import MOST, PAGE, Collection
from hudson.core.once import ALREADY
from hudson.core.schedule import HAS, KIND
from hudson.core.tool import HIGHEST, Content, Operation, Panel, Refused

_READ = "read_collection"
_SAVE = "save_to_collection"
_REMOVE = "remove_from_collection"

_NUMBER = {"type": "integer", "minimum": 1, "maximum": HIGHEST}
_REVISION = {"type": "integer", "minimum": 1,
             "description": "How often the item was saved."}
_FIELDS = {"type": "object", "additionalProperties": {"type": "string"},
           "description": "What it holds, by the names of the fields. A "
                          "field that is neither here nor in `prose` has "
                          "nothing."}
_ITEM = {
    "type": "object", "additionalProperties": False,
    "required": ["number", "revision", "status", "fields"],
    "properties": {
        "number": {**_NUMBER, "description": "What the item is known by."},
        "revision": _REVISION,
        "status": {"type": "string"},
        "fields": _FIELDS,
        "prose": {"type": "array", "items": {"type": "string"},
                  "description": "The names of the fields that hold prose, "
                                 "which is given by a read of this item "
                                 "alone."},
        "from_before": {"type": "boolean",
                        "description": "Whether it is of a day before the "
                                       "one asked for, and still open."}}}


class Collections:
    """The tool, over the collections."""

    def __init__(self, collections: Iterable[Collection]) -> None:
        self._of = {each.definition.id: each for each in collections}
        self._does = {_READ: self._read, _SAVE: self._save,
                      _REMOVE: self._remove}

    def keeps(self) -> tuple[str, ...]:
        return tuple(each.definition.title for each in self._of.values())

    def operations(self) -> tuple[Operation, ...]:
        of = [each.definition for each in self._of.values()]
        there = "\n".join(f"- {each.id}: {each.holds}" for each in of)
        saved = "\n".join(f"- {each.id}: {each.holds} {each.saved}"
                          for each in of)
        which = {"type": "string", "enum": list(self._of),
                 "description": "The collection, by its ID."}
        return (_reading(there, which), _saving(saved, which),
                _removing(there, which))

    def call(self, operation: str, given: Mapping[str, Any],
             call: str | None) -> Mapping[str, Any]:
        return self._does[operation](given, call)

    def panels(self) -> tuple[Panel, ...]:
        return tuple(_panel(each) for each in self._of.values()
                     if each.definition.shown is not None)

    def read(self, panel: str, day: date | None) -> Content:
        return self._of[panel].day(day)

    def _read(self, given: Mapping[str, Any],
              call: str | None) -> Mapping[str, Any]:
        if not given:
            return {"collections": [_told(each)
                                    for each in self._of.values()]}
        if "collection" not in given:
            raise Refused(f"What was given is of one collection. Give "
                          f"collection too, which is one of "
                          f"{', '.join(self._of)}.")
        collection = self._of[given["collection"]]
        if "number" not in given:
            return collection.page(given)
        if len(given) > 2:
            raise Refused("number stands with collection alone, for one item "
                          "whole. Leave out the rest, or leave out number.")
        return {"item": collection.item(given["number"])}

    def _save(self, given: Mapping[str, Any],
              call: str | None) -> Mapping[str, Any]:
        return self._of[given["collection"]].save(given, call)

    def _remove(self, given: Mapping[str, Any],
                call: str | None) -> Mapping[str, Any]:
        return self._of[given["collection"]].remove(given["number"], call)


def _told(collection: Collection) -> Mapping[str, Any]:
    """What a collection is, as the agent reads it."""
    of = collection.definition
    told = {"id": of.id, "title": of.title, "one": of.one, "holds": of.holds,
            "name": of.name,
            "fields": [{"name": name, "takes": field.says,
                        "needed": field.needed}
                       for name, field in of.fields.items()],
            "statuses": [{"id": id, "title": title}
                         for id, title in of.statuses.items()]}
    return told if of.day is None else {**told, "day": {
        "from": of.day.start, "to": of.day.end, "open": list(of.day.open)}}


def _panel(collection: Collection) -> Panel:
    """The panel of a collection that is shown, which has its ID."""
    of = collection.definition
    return Panel(of.id, of.title, of.shown.icon, of.shown.size,
                 of.shown.shown, of.shown.rows, {KIND: HAS}, day=True,
                 empty=of.shown.empty)


def _object(needed: Iterable[str], /, **properties: Any
            ) -> Mapping[str, Any]:
    return {"type": "object", "additionalProperties": False,
            "required": list(needed), "properties": properties}


def _words(description: str) -> Mapping[str, Any]:
    return {"type": "string", "description": description}


def _reading(there: str, which: Mapping[str, Any]) -> Operation:
    return Operation(_READ, (
        f"Read the user's collections, which are lists of items, each with "
        f"fields and a status:\n{there}\n"
        f"Call it with no arguments to learn the fields and the statuses of "
        f"each. Give `collection` for its items, what changed last first and "
        f"{PAGE} at the most, and with it any of `status`, `words` and `day` "
        f"to choose among them. A `day` gives the items of that day, those "
        f"with no time first, then by their time, and after them those from "
        f"the days before that are still open, each with `from_before`. Give "
        f"`collection` and `number` for one item whole, with its prose. Read "
        f"how a thing stands from here before you speak of it or change it, "
        f"and not from what you remember."),
        takes=_object(
            [], collection=which,
            status=_words("Only the items that have this status, by its "
                          "ID."),
            words={"type": "string", "pattern": r"\S", "description":
                   "Only the items whose lines and prose hold every one of "
                   "these, as a word or a part of one, in any case."},
            day=_words("Only the items of this day, and what is still open "
                       "from before it, where the collection has a day. A "
                       "date, as 2026-12-31."),
            cursor=_words("The `next` of the page before, to go on from it. "
                          "Give all else as it was then."),
            number={**_NUMBER, "description": "One item, by its number. It "
                                              "stands with `collection` "
                                              "alone."}),
        gives=_object(
            [],
            collections={
                "type": "array",
                "description": "Where nothing was given: every collection.",
                "items": _object(
                    ["id", "title", "one", "holds", "name", "fields",
                     "statuses"],
                    id=_words("What the operations know it by."),
                    title=_words("What the user calls it."),
                    one=_words("What the user calls one item of it."),
                    holds=_words("What it is for."),
                    name=_words("The field that an item is called by."),
                    fields={"type": "array", "items": _object(
                        ["name", "takes", "needed"],
                        name=_words("The field."),
                        takes=_words("What it takes."),
                        needed={"type": "boolean"})},
                    statuses={"type": "array", "description":
                              "A new item has the first, unless it is given "
                              "another.",
                              "items": _object(
                                  ["id", "title"], id=_words("The status."),
                                  title=_words("What the user calls it."))},
                    day={**_object(
                        ["from", "to", "open"],
                        **{"from": _words("The field of its first day."),
                           "to": _words("The field of its last."),
                           "open": {"type": "array",
                                    "items": {"type": "string"},
                                    "description": "The statuses in which an "
                                                   "item is still open once "
                                                   "its day is over."}}),
                        "description": "Only where its items have a day."})},
            items={"type": "array", "items": _ITEM,
                   "description": "A page of a collection's items."},
            next=_words("Only where there are more items: the `cursor` of "
                        "the page after this one."),
            item={**_ITEM, "description": "The one item, whole."}),
        changes=False)


def _saving(there: str, which: Mapping[str, Any]) -> Operation:
    return Operation(_SAVE, (
        f"Save an item in one of the user's collections, a new one or one "
        f"that is there:\n{there}\n"
        f"Save a thing that belongs in one as the user speaks of it, without "
        f"asking, and say in your reply that it was saved. Never save one "
        f"for a name that is only mentioned. With no `number` a new item is "
        f"made, so read first whether the thing is there already. With "
        f"`number` that item is changed in what you give and in nothing "
        f"else, as when it is moved, done or given up. What you leave out "
        f"stays as it was, so give an item's start and its end together when "
        f"you move it. All of a save is made or none of it. Call {_READ} "
        f"with no arguments for the fields and the statuses of each. A "
        f"collection holds {MOST:,} items at the most."),
        takes=_object(
            ["collection"], collection=which,
            number={**_NUMBER, "description": "The item to change. Leave it "
                                              "out for a new one."},
            fields={"type": "object", "minProperties": 1, "description":
                    "The fields to give a value, by their names. null clears "
                    "one that is not needed. The user's own words about a "
                    "thing go in its prose, as they were said."},
            status=_words("The status, by its ID. A new item has the "
                          "collection's first unless you give another."),
            edits={
                "type": "array", "minItems": 1, "maxItems": 20,
                "description": "Changes of passages in the prose of an item "
                               "that is there, made in their order. A field "
                               "stands here or in `fields`, not in both.",
                "items": _object(
                    ["field", "old", "new"],
                    field=_words("The field, which holds prose."),
                    old={"type": "string", "minLength": 1, "description":
                         "A passage of it, word for word, which is in it "
                         "exactly once as the edits before this one leave "
                         "it."},
                    new=_words("What takes its place. An empty one takes "
                               "the passage out."))}),
        gives=_object(
            ["number", "revision"], number=_NUMBER, revision=_REVISION,
            item={**_ITEM, "description": "The item as it is now, with the "
                                          "names of its prose."},
            was={**_object(["fields"], fields={
                **_FIELDS, "description": "What the fields that you gave or "
                                          "edited held before, whole. One "
                                          "that is not here had nothing."},
                status=_words("The status before, where you gave one.")),
                "description": "Where the item was there: what the save "
                               "replaced, so that it can be put back."},
            same_name={"type": "array", "items": _NUMBER, "description":
                       "Only where other items have the same name: their "
                       "numbers. One of them may be the same thing."},
            **ALREADY),
        changes=True)


def _removing(there: str, which: Mapping[str, Any]) -> Operation:
    return Operation(_REMOVE, (
        f"Remove an item from one of the user's collections:\n{there}\n"
        f"Do it only when the user asks for it to be removed. What is done "
        f"or given up is not removed: it is given another status, by "
        f"{_SAVE}. The answer gives the item whole, so that you "
        f"can save it again where the user wants it back, under a new "
        f"number."),
        takes=_object(["collection", "number"], collection=which,
                      number={**_NUMBER, "description": "The item."}),
        gives=_object(
            ["number", "revision"], number=_NUMBER, revision=_REVISION,
            item={**_ITEM, "description": "The item as it was, whole."},
            **ALREADY),
        changes=True)
