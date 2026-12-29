"""A day's things as a block of a panel, whatever tool they are of.

Those that begin at an hour come first, by the moment at which they do, so
that one which began on an earlier day stands before the rest, and then, under
a title of their own, those of a date alone. Those of one moment, and those of
a date alone, stand by their numbers. A block has the first MOST of them in
that order, and says how many there are."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from hudson.core.tool import Content

# The kind of the block, and what a thing of it may have.
KIND = "schedule"
HAS = ("number", "title", "time", "until", "done")

# How many things it holds at the most.
MOST = 50


@dataclass(frozen=True)
class Thing:
    """One thing of a day. time and until are when it begins and ends, as
    they are written, until None where that is not said, and begins the
    moment of the first, or None where it is a date alone."""

    number: int
    title: str
    time: str
    until: str | None
    done: bool
    begins: datetime | None


def schedule(day: date, things: Iterable[Thing], untimed: str) -> Content:
    """What a panel holds of a day: its one block, or none where the day has
    nothing. untimed is the title of those of a date alone."""
    ordered = sorted(things, key=_place)
    if not ordered:
        return Content(())
    first = ordered[:MOST]
    groups = [{"items": [_given(each) for each in first if each.begins]},
              {"title": untimed,
               "items": [_given(each) for each in first if not each.begins]}]
    return Content(({"kind": KIND, "day": day.isoformat(),
                     "total": len(ordered),
                     "groups": [group for group in groups
                                if group["items"]]},))


def _place(thing: Thing) -> tuple[Any, ...]:
    return (True, thing.number) if thing.begins is None else \
        (False, thing.begins, thing.number)


def _given(thing: Thing) -> Mapping[str, Any]:
    """A thing as the block has it, with no member that says nothing."""
    return {"number": thing.number, "title": thing.title, "time": thing.time,
            **({} if thing.until is None else {"until": thing.until}),
            **({"done": True} if thing.done else {})}
