"""A write that is sent twice, for every tool of the suite: a client that did
not hear the first answered sends the same call again, and it is not to be
carried out again.

A tool has its part of the store through Once alone, so that none can write
past the rule. What a write came to is kept under the call's own ID, in the
transaction of the write, for as long as the ID counts. For that long the same
call is told that it was carried out, with the numbers that it came to, and
one that has its ID and asks for anything else is refused, since it is no
second of that one. No word is kept with the numbers: what a write replaced or
took away is in the first answer alone, and is gone from the store.

Whoever is to hear of a tool's changes hears of each from here too, once it is
kept and can be read, and of no write that changed nothing."""

from collections.abc import Callable, Mapping
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

from hudson.core.tool import Refused
from hudson.ports.store import Part, Reading, Writing

# How long the ID of a call counts.
_COUNTS_FOR = timedelta(minutes=10)

_ALREADY = ("This change was made when the same call came before, and was not "
            "made again. The numbers are as it left them. Read it for what it "
            "says now.")
_ANOTHER = ("This call has the ID of an earlier one, which asked for "
            "something else and was carried out, so this one was not. "
            "Nothing was changed by it. Send it as a new call, with an ID of "
            "its own.")

# The member that the schema of a write's answer has for a call that was
# carried out before.
ALREADY = {"already": {
    "type": "string",
    "description": "Only where this same call had made the change before, "
                   "which says so. Its numbers are given again, and nothing "
                   "else of what it gave."}}


@dataclass(frozen=True)
class Came:
    """What a change came to: the numbers that are kept under the call's ID
    and given to a repeat, and the words that the first answer alone gives."""

    to: Mapping[str, int]
    words: Mapping[str, Any] = field(default_factory=dict)


class Once:
    """A tool's part of the store. kept is called once for each change of it,
    after the change is kept, in the thread that made it: it takes no time and
    raises nothing, since the change stands whoever hears of it."""

    def __init__(self, part: Part, kept: Callable[[], None] = lambda: None
                 ) -> None:
        self._part = part
        self._kept = kept

    def reading(self) -> AbstractContextManager[Reading]:
        return self._part.reading()

    def write(self, operation: str, given: Mapping[str, Any],
              call: str | None, change: Callable[[Writing], Came]
              ) -> Mapping[str, Any]:
        """Make a change in one transaction, and answer what it came to, or,
        where this same call has made it, what it came to then. call is the
        caller's own ID of the call, where it has one. Raises Refused where
        another call had that ID, and whatever change raises, with nothing
        changed."""
        with self._part.writing() as writing:
            before = None if call is None else \
                writing.answered(call, operation, given)
            if before is not None:
                if not before.same:
                    raise Refused(_ANOTHER)
                return {**before.came_to, "already": _ALREADY}
            came = change(writing)
            if call is not None:
                writing.answer(call, operation, given, came.to, _COUNTS_FOR)
        self._kept()
        return {**came.to, **came.words}
