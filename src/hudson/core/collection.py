"""One collection: items with fields and a status, as its definition has them,
over its part of the store.

An item is a record that holds its status and its fields, and no field that
has nothing. A save makes a new one, or changes what it is given of one that
is there and no more, all of it or none. It gives back what it replaced, and a
removal what it removed, so that either can be undone.

A day. Where the definition has one, an item is of each day from its first
time to its second, and each of the two is of the day that it is written in,
at its own offset: no time zone is known here. What ends at the first moment
of a day is not of that day, unless it begins on it too. With a day come the
items of the days before it that are still open. Its panel has a day without
those, and has the items of the statuses that the definition shows, each
called by its name as a line that any block takes. What is kept is as it was
written, and a name with nothing to read in it is never kept.

The order of a reading. Each item has its place in it, a tuple of whole
numbers, and the lowest comes first. A cursor is the place of the last item
that a page gave, so that what stays as it is comes once over all the pages,
whatever else changes between them. It begins with a mark of that place and of
the reading, by which it is told from another reading's, and from one that was
cut or changed."""

import heapq
import json
import unicodedata
import zlib
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from datetime import UTC, date, datetime, timedelta
from typing import Any

from hudson.core.definitions import Definition
from hudson.core.fields import (
    FIELDS,
    LINE,
    PROSE,
    begins_its_day,
    day_of,
    is_date,
    moment_of,
)
from hudson.core.once import Came, Once
from hudson.core.passages import edited_at
from hudson.core.schedule import Thing, schedule
from hudson.core.text import as_line
from hudson.core.tool import NOTHING_CHANGED, Content, Refused
from hudson.ports.store import Reading, Record, Writing

# How many items a collection holds at the most, and a page.
MOST = 5_000
PAGE = 50

_SAVE = "save"
_REMOVE = "remove"

_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)

_Place = tuple[int, ...]

# What the place of an item on a day's page begins with.
_OF_THE_DAY = 0
_FROM_BEFORE = 1


class Collection:
    """The collection of a definition, over its part of the store."""

    def __init__(self, definition: Definition, once: Once) -> None:
        self.definition = definition
        self._once = once

    def page(self, asked: Mapping[str, Any]) -> Mapping[str, Any]:
        """The items of a reading, PAGE of them at the most, without their
        prose. It may ask for those of a status, for those that hold words,
        and for a day's, and for those after a cursor. Raises Refused."""
        if "status" in asked:
            self._look_at_status(asked["status"])
        placed = self._of_day(self._day(asked["day"])) if "day" in asked \
            else _latest
        after = _after(asked) if "cursor" in asked else None
        words = _folded(asked.get("words", "")).split()

        def chosen(reading: Reading) -> Iterator[tuple[_Place, Record]]:
            for record in reading.records():
                place = placed(record)
                if place is not None and (after is None or place > after) \
                        and asked.get("status") in (
                            None, record.held["status"]) \
                        and self._holds(record, words):
                    yield place, record
        with self._once.reading() as reading:
            found = heapq.nsmallest(PAGE + 1, chosen(reading),
                                    key=lambda each: each[0])
        items = [self._item(record) for _, record in found[:PAGE]]
        if "day" in asked:
            for item, (place, _) in zip(items, found):
                if place[0] == _FROM_BEFORE:
                    item["from_before"] = True
        return {"items": items} if len(found) <= PAGE else {
            "items": items, "next": _cursor(asked, found[PAGE - 1][0])}

    def item(self, number: int) -> Mapping[str, Any]:
        """One item whole. Raises Refused."""
        with self._once.reading() as reading:
            return self._item(self._there(reading, number), whole=True)

    def day(self, asked: date) -> Content:
        """What its panel holds of a day, where the definition shows one."""
        shown = self.definition.shown

        def is_there(record: Record) -> bool:
            days = self._days(record)
            return record.held["status"] in shown.scheduled and \
                days is not None and days[0] <= asked <= days[1]
        with self._once.reading() as reading:
            things = [self._thing(record) for record in reading.records()
                      if is_there(record)]
        return schedule(asked, things, shown.untimed)

    def save(self, asked: Mapping[str, Any], call: str | None
             ) -> Mapping[str, Any]:
        """Make a new item, or change the one of a number: its fields, its
        status, and its prose by passages. Raises Refused."""
        return self._once.write(_SAVE, asked, call,
                                lambda writing: self._saved(writing, asked))

    def remove(self, number: int, call: str | None) -> Mapping[str, Any]:
        """Take an item away, and give it whole. Raises Refused."""
        def change(writing: Writing) -> Came:
            record = self._there(writing, number)
            writing.remove(number)
            return Came({"number": number, "revision": record.revision},
                        {"item": self._item(record, whole=True)})
        return self._once.write(_REMOVE, {"number": number}, call, change)

    # An item.

    def _there(self, reading: Reading, number: int) -> Record:
        record = reading.record(number)
        if record is None:
            raise Refused(f"The collection {self.definition.id} has no item "
                          f"under that number. {NOTHING_CHANGED} Read the "
                          f"collection for the numbers there are.")
        return record

    def _item(self, record: Record, whole: bool = False) -> dict[str, Any]:
        """An item as it is given, in the order of the definition: with its
        prose where it is given whole, and with the names of it elsewhere."""
        held = record.held["fields"]
        prose = [name for name in self.definition.of_type(PROSE)
                 if name in held and not whole]
        item = {"number": record.number, "revision": record.revision,
                "status": record.held["status"],
                "fields": {name: held[name] for name in self.definition.fields
                           if name in held and name not in prose}}
        return {**item, "prose": prose} if prose else item

    def _holds(self, record: Record, words: Sequence[str]) -> bool:
        """Whether an item's lines and prose hold every one of the words."""
        held = record.held["fields"]
        text = _folded("\n".join(
            held.get(name, "") for name in self.definition.of_type(
                LINE, PROSE))) if words else ""
        return all(word in text for word in words)

    # A save.

    def _saved(self, writing: Writing, asked: Mapping[str, Any]) -> Came:
        number = asked.get("number")
        before = None if number is None else \
            self._there(writing, number).held
        self._look_at(asked)
        held = {"status": asked.get("status") or (
            before["status"] if before else next(iter(
                self.definition.statuses))),
            "fields": self._changed(before["fields"] if before else {},
                                    asked)}
        name = self.definition.name
        others = [(each.number, _folded(each.held["fields"][name]))
                  for each in writing.records() if each.number != number]
        if len(others) >= MOST:
            raise Refused(f"The collection {self.definition.id} holds "
                          f"{MOST:,} items, which is the most. "
                          f"{NOTHING_CHANGED} Ask the user what may go from "
                          f"it.")
        record = writing.add(held) if before is None else \
            writing.put(number, held)
        words = {"item": self._item(record)}
        if before is not None:
            words["was"] = _replaced(before, asked)
        same = [other for other, called in others
                if called == _folded(held["fields"][name])]
        if same:
            words["same_name"] = same
        return Came({"number": record.number, "revision": record.revision},
                    words)

    def _look_at(self, asked: Mapping[str, Any]) -> None:
        """See that a save asks for what the collection has. Raises
        Refused."""
        given, edits = asked.get("fields", {}), _edited_fields(asked)
        if "number" not in asked and edits:
            raise Refused(f"edits change an item that is there. "
                          f"{NOTHING_CHANGED} Give its number, or give a new "
                          f"item its whole text in fields.")
        if "number" in asked and not {"fields", "status", "edits"} & {*asked}:
            raise Refused(f"A save of an item that is there needs fields, "
                          f"status or edits. {NOTHING_CHANGED} Give what is "
                          f"to change.")
        if not {*given, *edits} <= {*self.definition.fields}:
            raise Refused(f"One of the fields given is none of the "
                          f"collection {self.definition.id}'s, which are "
                          f"{_listed(self.definition.fields, 'and')}. "
                          f"{NOTHING_CHANGED} Use those.")
        for name in edits:
            if name not in self.definition.of_type(PROSE):
                raise Refused(f"An edit changes prose alone, which the field "
                              f"{name} is not. {NOTHING_CHANGED} Give the "
                              f"field anew in fields.")
            if name in given:
                raise Refused(f"The field {name} stands in fields and in "
                              f"edits. {NOTHING_CHANGED} Give it in one of "
                              f"the two.")
        if "status" in asked:
            self._look_at_status(asked["status"])

    def _look_at_status(self, status: str) -> None:
        if status not in self.definition.statuses:
            raise Refused(f"status takes "
                          f"{_listed(self.definition.statuses, 'or')}. "
                          f"{NOTHING_CHANGED} Give one of those.")

    def _changed(self, before: Mapping[str, str], asked: Mapping[str, Any]
                 ) -> Mapping[str, str]:
        """The fields of an item once a save has changed them. Raises
        Refused."""
        fields: dict[str, str | None] = {**before, **{
            name: None if given is None else self._held(name, given)
            for name, given in asked.get("fields", {}).items()}}
        for name in _edited_fields(asked):
            left = edited_at(fields.get(name) or "", [
                (place, edit) for place, edit in enumerate(asked["edits"])
                if edit["field"] == name])
            fields[name] = self._held(name, left) if left.strip() else None
        kept = {name: held for name, held in fields.items()
                if held is not None}
        for name, field in self.definition.fields.items():
            if field.needed and name not in kept:
                raise Refused(f"The field {name} is needed by every item of "
                              f"the collection {self.definition.id}. "
                              f"{NOTHING_CHANGED} Give it.")
        self._look_at_day(kept)
        return kept

    def _held(self, name: str, given: Any) -> str:
        return FIELDS[self.definition.fields[name].type].held(
            given, f"the field {name}")

    # A day.

    def _day(self, given: str) -> date:
        """The day that a reading asks for. Raises Refused."""
        if self.definition.day is None:
            raise Refused(f"The items of the collection {self.definition.id} "
                          f"have no day. Read it without one.")
        if not is_date(given):
            raise Refused("day takes a date alone, as 2026-12-31. Give one "
                          "that there is.")
        return day_of(given)

    def _look_at_day(self, fields: Mapping[str, str]) -> None:
        """See that an item's second time goes with its first. Raises
        Refused."""
        day = self.definition.day
        if day is None or day.end not in fields:
            return
        why = None
        if day.start not in fields:
            why = f"needs the field {day.start}, which the item would not have"
        else:
            start, end = (moment_of(fields[name]) or day_of(fields[name])
                          for name in (day.start, day.end))
            if type(start) is not type(end):
                why = (f"must have the form that the field {day.start} has: "
                       f"a date alone where that is one, or a time of day "
                       f"where that has one")
            elif end < start:
                why = f"would be before the field {day.start}"
        if why is not None:
            raise Refused(f"The field {day.end} {why}. {NOTHING_CHANGED} Give "
                          f"the two together, or null for the field "
                          f"{day.end}.")

    def _of_day(self, asked: date) -> Callable[[Record], _Place | None]:
        """What gives the place of an item on a day's page, or None where it
        has none: those of the day come first, and then those that are still
        open from before it, the oldest day first. Of one day, those of a
        date alone come first, and then the others by their moment."""
        day = self.definition.day

        def placed(record: Record) -> _Place | None:
            days = self._days(record)
            if days is None:
                return None
            first, last = days
            if first <= asked <= last:
                since = _OF_THE_DAY, 0
            elif last < asked and record.held["status"] in day.open:
                since = _FROM_BEFORE, first.toordinal()
            else:
                return None
            moment = moment_of(record.held["fields"][day.start])
            return (*since, *((1, _count(moment)) if moment else (0, 0)),
                    record.number)
        return placed

    def _days(self, record: Record) -> tuple[date, date] | None:
        """The first day that an item is of and the last, or None where it is
        of no day."""
        held, day = record.held["fields"], self.definition.day
        if day.start not in held:
            return None
        end = held.get(day.end, held[day.start])
        start_day, end_day = day_of(held[day.start]), day_of(end)
        # The second is written on the day before the first where it is at an
        # offset far enough behind.
        if begins_its_day(end) and end_day != start_day:
            end_day += timedelta(days=-1 if end_day > start_day else 1)
        return min(start_day, end_day), max(start_day, end_day)

    def _thing(self, record: Record) -> Thing:
        """An item of a day as its panel has it."""
        held, day = record.held["fields"], self.definition.day
        return Thing(
            record.number, as_line(held[self.definition.name]),
            held[day.start], held.get(day.end),
            record.held["status"] in self.definition.shown.done,
            moment_of(held[day.start]))


def _latest(record: Record) -> _Place:
    """The place of an item where what changed last comes first."""
    return -_count(record.changed), -record.number


def _count(moment: datetime) -> int:
    """A moment as a whole number, by which it is before or after another."""
    return (moment - _EPOCH) // timedelta(microseconds=1)


def _cursor(asked: Mapping[str, Any], place: _Place) -> str:
    mark = zlib.crc32(json.dumps([{**asked, "cursor": None}, place],
                                 sort_keys=True).encode("ascii"))
    return ".".join(map(str, (mark, *place)))


def _after(asked: Mapping[str, Any]) -> _Place:
    """The place that a reading's cursor is. Raises Refused."""
    try:
        place = tuple(map(int, asked["cursor"].split(".")[1:]))
    except ValueError:
        place = ()
    if asked["cursor"] != _cursor(asked, place):
        raise Refused("cursor is none that this reading gave. Give the "
                      "`next` of the page before, just as it was given, and "
                      "all else as it was, or leave cursor out to begin "
                      "again.")
    return place


def _edited_fields(asked: Mapping[str, Any]) -> Sequence[str]:
    """The fields that a save edits, each once."""
    return list(dict.fromkeys(edit["field"]
                              for edit in asked.get("edits", ())))


def _replaced(before: Mapping[str, Any], asked: Mapping[str, Any]
              ) -> Mapping[str, Any]:
    """What an item had of all that a save gave it."""
    was: dict[str, Any] = {"fields": {
        name: before["fields"][name]
        for name in (*asked.get("fields", ()), *_edited_fields(asked))
        if name in before["fields"]}}
    if "status" in asked:
        was["status"] = before["status"]
    return was


def _folded(text: str) -> str:
    """A text as it is compared, in any case and in either form of a letter
    with a mark."""
    return unicodedata.normalize("NFC", text.casefold())


def _listed(words: Iterable[str], last: str) -> str:
    *others, end = words
    return f"{', '.join(others)} {last} {end}" if others else end
