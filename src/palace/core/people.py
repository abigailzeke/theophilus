"""Whom the agent means by a name, or by an entity's ID."""

from collections.abc import Collection, Sequence
from difflib import get_close_matches

from palace.core import limits
from palace.core.failures import UNKNOWN_NAME, UNKNOWN_RECORD, Failure
from palace.core.ids import ENTITY, number_of
from palace.ports.db import Entity
from palace.ports.names import alike


def meant(people: Sequence[Entity], asked: str,
          argument: str) -> Collection[int]:
    """The numbers of the people that one name or ID stands for: those who
    have the name, or where nobody does those who have it among their other
    names. Raises a Failure for a name that nobody holds, with the nearest
    there are, and for an ID that nothing has. argument is what the name is
    called, for that."""
    number = number_of(ENTITY, asked)
    if number is not None:
        if any(person.number == number for person in people):
            return [number]
        raise Failure(UNKNOWN_RECORD, f"{argument} is the ID of a person, "
                                      f"and there is none with it. Give the "
                                      f"person's name in its place, or take "
                                      f"the ID from an episode's entities.")
    wanted = alike(asked)
    found = [person.number for person in people
             if alike(person.profile.name) == wanted] or [
        person.number for person in people
        if wanted in map(alike, person.profile.other_names)]
    if not found:
        raise _unknown(people, wanted, argument)
    return found


def _unknown(people: Sequence[Entity], wanted: str,
             argument: str) -> Failure:
    """That nobody holds a name, with those nearest to it: first the ones
    that are written much as it is, the nearest first, and then the ones that
    have a word in common with it."""
    names = {alike(name): name for person in people for name in (
        *person.profile.other_names, person.profile.name)}
    near = get_close_matches(wanted, names, limits.NEAREST)
    words = set(wanted.split())
    near += [name for name in names
             if name not in near and words & set(name.split())]
    told = "; ".join(" ".join(names[name].split())
                     for name in near[:limits.NEAREST])
    return Failure(
        UNKNOWN_NAME, f"{argument} is a name that no person here has. "
        f"{f'The nearest are: {told}. ' if told else ''}Only a person has a "
        f"profile, and only people are looked for here. For anything else, "
        f"such as a place, an animal or a thing, give its name to "
        f"search_text, which finds it.")
