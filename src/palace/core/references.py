"""How a stored text names somebody: by a reference to who it is, and never by
their name, which is stored once, with the entity that bears it. Whoever is
given the text is given the name of the day in its place, so that a rename is
seen in all of the memory and changes nothing that is stored.

A reference is the entity's number between two characters that stand in no
stored text but there. The checks refuse either in whatever a model writes and
in what the agent has kept, so that nothing which looks like a reference is
stored without being one. A message is kept word for word, may hold them, and
is never read for references. No text holds a reference yet: with_references is
there for whatever writes one, and nothing calls it.

The two are U+E2FB and U+E2FC. Unicode has them for private use, so that no
writing has them, and SQLite's full-text index takes them for letters, and a
reference for one word. They stand in a gap that the common icon fonts leave,
by the lists that these published by December 2026, but for Fluent UI's, which
fills all of that area. U+E000 is none of them, since it divides what the
search's indexes hold."""

import re
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import fields, replace
from typing import TypeVar

from palace.core.ids import MOST
from palace.ports.db import Entity, Profile, RelationshipProfile
from palace.ports.words import is_mark, is_unspaced

OPENS, CLOSES = "\ue2fb", "\ue2fc"

# The names of the day: the one that each entity has now, by its number.
Names = Mapping[int, str]

_REFERENCE = re.compile(f"{OPENS}([1-9][0-9]{{0,{len(str(MOST)) - 1}}})"
                        f"{CLOSES}")
_KEPT = re.compile(f"[{OPENS}{CLOSES}]")

_Profile = TypeVar("_Profile", Profile, RelationshipProfile)


def shown(text: str, names: Names) -> str:
    """A stored text as it is given, with a name in the place of each
    reference: the one way by which anything gives one. What only looks like a
    reference, since nobody has its number, stays as it is."""
    return _REFERENCE.sub(
        lambda found: names.get(int(found[1]), found[0]), text)


def profile_shown(profile: _Profile, names: Names) -> _Profile:
    """A profile as it is given: all that one holds, its line and its parts,
    are stored texts."""
    return replace(profile, **{
        each.name: shown(getattr(profile, each.name), names)
        for each in fields(profile)})


def with_references(text: str, names: Names) -> str:
    """A text as it is stored, with a reference to each of these in the place
    of their name, wherever that stands whole and as it is written here. Of
    two names that overlap the longer is the one that is meant. shown gives
    the text back to the letter. The text holds no reference yet, and no two
    of these have one name."""
    found: list[tuple[int, int, int]] = []
    for number, name in sorted(names.items(), key=lambda each: -len(each[1])):
        for start in places_of(name, text):
            end = start + len(name)
            if all(end <= first or last <= start for first, last, _ in found):
                found.append((start, end, number))
    pieces, place = [], 0
    for start, end, number in sorted(found):
        pieces += text[place:start], f"{OPENS}{number}{CLOSES}"
        place = end
    return "".join([*pieces, text[place:]])


def kept_for_references(text: str) -> int | None:
    """Where the first of the two characters stands in a text that somebody
    writes, or None where neither does."""
    found = _KEPT.search(text)
    return found and found.start()


def names_of(entities: Iterable[Entity]) -> dict[int, str]:
    """The names of the day of these entities."""
    return {each.number: each.name for each in entities}


def places_of(name: str, text: str) -> Iterator[int]:
    """Where a name begins in a text, each time that it stands there whole,
    and not as a part of a longer word. In a script written without spaces
    nothing shows where a word ends, and a name is found wherever its
    characters are."""
    start = text.find(name) if name else -1
    while start >= 0:
        end = start + len(name)
        if _divided(text[max(start - 1, 0):start], name[0]) and \
                _divided(name[-1], text[end:end + 1]):
            yield start
        start = text.find(name, start + 1)


def _divided(before: str, after: str) -> bool:
    """Whether a word may end between two characters, either of which may be
    none."""
    return not (before and after and _in_a_word(before) and
                _in_a_word(after)) or \
        is_unspaced(before) or is_unspaced(after)


def _in_a_word(character: str) -> bool:
    return character.isalnum() or is_mark(character)
