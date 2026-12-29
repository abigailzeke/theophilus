"""What of the memory extract is given beside the messages, so that it calls
whoever and whatever they name as the memory does: the people, and the names
that earlier episodes mention.

The two share one room, which is filled in one order until something does not
fit: the parties; the people whose name, or another of whose names, stands in
the segment; the mentions that do; and then the rest of both. Of those that
are alike in this the ones that were named last come first, by the place in
the log of the last episode that names them."""

from collections.abc import Collection, Iterable, Sequence
from typing import NamedTuple

from palace.core import limits
from palace.core.episodes import last_first
from palace.core.lines import entity_line, fitting, mention_line
from palace.core.parties import ROLES
from palace.core.references import Names, names_of, places_of
from palace.ports.db import Mentioned, Message, Person
from palace.ports.names import alike


class Known(NamedTuple):
    """The lines that are given, and the numbers of the people among them."""

    entities: tuple[str, ...]
    mentions: tuple[str, ...]
    numbers: frozenset[int]


def known(people: Collection[Person], mentioned: Iterable[Mentioned],
          messages: Sequence[Message]) -> Known:
    """What is given beside these messages."""
    said = alike("\n".join(text for message in messages for text in (
        message.text, *(each.name for each in message.attachments))))
    ranked = sorted([*((_rank_of(each, said), each) for each in people),
                     *(((2 if stands_in(each.name, said) else 3,
                         *last_first(each.last), 0, each.name), each)
                       for each in mentioned)], key=lambda each: each[0])
    names = names_of(each.entity for each in people)
    held = [each for _, each in ranked]
    held = held[:fitting((_line_of(each, names) for each in held),
                         limits.KNOWN)]
    given = [each for each in held if isinstance(each, Person)]
    return Known(tuple(_line_of(each, names) for each in given),
                 tuple(_line_of(each, names) for each in held
                       if isinstance(each, Mentioned)),
                 frozenset(each.entity.number for each in given))


def _line_of(each: Person | Mentioned, names: Names) -> str:
    return entity_line(each.entity, names) if isinstance(each, Person) else \
        mention_line(each.name, each.what, each.text, names)


def _rank_of(person: Person, said: str) -> tuple[int, int, int, int, str]:
    """Where a person comes among those that are given."""
    entity = person.entity
    number, role = entity.number, entity.role
    if role:
        return 0, ROLES.index(role), 0, number, ""
    named = any(stands_in(name, said)
                for name in (entity.name, *entity.other_names))
    return 1 if named else 3, *last_first(person.last), number, ""


def stands_in(name: str, text: str) -> bool:
    """Whether a name stands whole in a text, which is given as alike gives
    it."""
    return next(places_of(alike(name), text), None) is not None
