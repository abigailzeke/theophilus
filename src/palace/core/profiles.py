"""A profile as the agent is given it: whom it asks for, by a name or an ID,
and the rows of a profile and of the pairs that somebody is in.

A profile is given whole, whatever is in it. So whoever writes one keeps its
line and its parts within what room_of_a_profile says, and of all that stands
beside them only the names a person had give way."""

from collections.abc import Mapping, Sequence
from typing import Any

from palace.core import limits
from palace.core.failures import UNKNOWN_RECORD, Failure, invalid
from palace.core.ids import (
    ENTITY,
    EPISODE,
    MOST,
    RELATIONSHIP,
    number_of,
    shown_id,
)
from palace.core.json_text import size
from palace.core.people import meant
from palace.ports.db import Entity, Pair, Unit, Whose

# The kinds of record by which the cursor of a page of pairs goes on: the
# pairs, and the episodes by which they are in their order.
KINDS = (RELATIONSHIP, EPISODE)


def asked_for(unit: Unit, people: Mapping[int, Entity],
              names: Sequence[str]) -> Entity | Pair:
    """The person, or the relationship, that one or two names or IDs stand
    for, of all the people there are, by their numbers. Raises a Failure where
    they stand for none, or for more than one."""
    if any(number_of(RELATIONSHIP, each) is not None for each in names):
        return _by_its_id(unit, names)
    one, *other = (_one(people, each, f"names[{place}]")
                   for place, each in enumerate(names))
    if not other:
        return one
    if one.number == other[0].number:
        raise invalid("names has the same person twice. Give one name for "
                      "what is known of one person, and those of two for what "
                      "they are to each other.")
    pair = unit.pair_of(one.number, other[0].number)
    if pair is None:
        each, another = (shown_id(ENTITY, person.number)
                         for person in (one, *other))
        raise Failure(UNKNOWN_RECORD, f"{each} and {another} have no profile "
                                      f"together, since nothing is known that "
                                      f"is about the two of them. Each has "
                                      f"one alone: ask for {each}, or for "
                                      f"{another}.")
    return pair


def _by_its_id(unit: Unit, names: Sequence[str]) -> Pair:
    if len(names) > 1:
        raise invalid("The ID of a relationship stands for two people, and is "
                      "given alone in names.")
    pair = unit.pair(number_of(RELATIONSHIP, names[0]))
    if pair is None:
        raise Failure(UNKNOWN_RECORD, "names[0] is the ID of a relationship, "
                                      "and there is none with it. Give the "
                                      "names of the two in its place.")
    return pair


def _one(people: Mapping[int, Entity], asked: str, argument: str) -> Entity:
    """The one person that a name or an ID stands for."""
    found = [people[number] for number in
             meant([*people.values()], asked, argument)]
    if len(found) > 1:
        each = ", ".join(f'{shown_id(ENTITY, person.number)} '
                         f'("{person.profile.line}")' for person in found)
        raise invalid(f"{argument} is a name that {len(found)} people here "
                      f"have: {each}. Give the ID of the one you mean in its "
                      f"place.")
    return found[0]


def whose_is(held: Entity | Pair) -> Whose:
    """Whose profile that of a person, or of a relationship, is."""
    return (held.number,) if isinstance(held, Entity) else (held.first,
                                                            held.second)


def as_of(unit: Unit, held: Entity | Pair,
          version: int | None) -> Entity | Pair:
    """The same with that version of its profile, or as it is. Raises a
    Failure for a version that it does not have."""
    if version is None or version == held.version:
        return held
    if not 0 < version < held.version:
        raise invalid(f"version is none of this profile's, of which the last "
                      f"is {held.version}. Leave it out for the profile as it "
                      f"is now.")
    return (unit.entity if isinstance(held, Entity) else unit.pair)(
        held.number, version)


def profile_row(held: Entity | Pair, people: Mapping[int, Entity],
                stale: bool, room: int) -> dict[str, Any]:
    """A profile whole. Of the names a person had it gives the last, as every
    prompt does, and fewer where it would take more than room."""
    if isinstance(held, Entity):
        profile = held.profile
        kind, name, for_each_other = ENTITY, profile.name, None
        others = [*profile.other_names[-limits.OTHER_NAMES:]]
    else:
        profile, others = held.profile, []
        kind, for_each_other = RELATIONSHIP, profile.for_each_other
        name = " and ".join(people[number].profile.name
                            for number in whose_is(held))
    row = {"id": shown_id(kind, held.number), "version": held.version,
           "name": name, "other_names": others, "line": profile.line,
           "facts": profile.facts, "state": profile.state,
           "essence": profile.essence, "for_each_other": for_each_other,
           "stale": stale}
    while others and size(row) > room:
        del others[0]
    return row


def pair_row(pair: Pair, of: int, people: Mapping[int, Entity],
             stale: bool) -> dict[str, Any]:
    """A relationship among those of the person of a number, by the other of
    the two."""
    other = pair.second if pair.first == of else pair.first
    return {"id": shown_id(RELATIONSHIP, pair.number),
            "with": {"id": shown_id(ENTITY, other),
                     "name": people[other].profile.name},
            "line": pair.profile.line, "stale": stale}


def room_of_a_profile() -> int:
    """How many characters the line and the parts of a profile may take, as
    JSON writes what is in them, so that a result holds them whatever its
    people come to be called: each of two by the longest name there may be,
    of characters that JSON writes as six. Of one person, who has pairs, there
    is room for a cursor in that of the second name."""
    name = "\0" * limits.NAME
    return limits.RESULT - size({
        "profile": {
            "id": shown_id(RELATIONSHIP, MOST), "version": MOST,
            "name": f"{name} and {name}", "other_names": [], "line": "",
            "facts": "", "state": "", "essence": "", "for_each_other": "",
            "stale": False},
        "relationships": {"rows": [], "next": None}})
