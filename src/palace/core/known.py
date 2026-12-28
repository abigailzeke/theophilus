"""What of the memory extract is given beside the messages, so that it calls
whoever and whatever they name as the memory does: the people, and the names
that earlier episodes mention.

The two share one room, which is filled in one order until something does not
fit: the parties; the people whose name, or another of whose names, stands in
the segment; the mentions that do; and then the rest of both. Of those that
are alike in this the ones that were named last come first, by the place in
the log of the last episode that names them."""

from collections.abc import Iterable, Sequence
from typing import NamedTuple

from palace.core import limits
from palace.core.episodes import last_first
from palace.core.lines import entity_line, fitting, mention_line
from palace.core.parties import ROLES
from palace.core.words import divided
from palace.ports.db import Mentioned, Message, Person
from palace.ports.names import alike
from palace.ports.words import is_mark, is_unspaced


# How much of a word is looked at where it may be one of a name.
_BEGINS = 3


class Known(NamedTuple):
    """The lines that are given, and the numbers of the people among them."""

    entities: tuple[str, ...]
    mentions: tuple[str, ...]
    numbers: frozenset[int]


def known(people: Iterable[Person], mentioned: Iterable[Mentioned],
          messages: Sequence[Message]) -> Known:
    """What is given beside these messages."""
    said = _said(messages)
    ranked = sorted([*((_rank_of(each, said), each) for each in people),
                     *(((2 if stands_in(each.name, said) else 3,
                         *last_first(each.last), 0, each.name), each)
                       for each in mentioned)], key=lambda each: each[0])
    held = [each for _, each in ranked]
    held = held[:fitting(map(_line_of, held), limits.KNOWN)]
    given = [each for each in held if isinstance(each, Person)]
    return Known(tuple(map(_line_of, given)),
                 tuple(_line_of(each) for each in held
                       if isinstance(each, Mentioned)),
                 frozenset(each.entity.number for each in given))


def who_may_be_named(people: Iterable[Person],
                     messages: Sequence[Message]) -> list[Person]:
    """The parties, and of the others those whom these messages may name: by a
    name of theirs, or by a word that begins as one in it does, as Ada, or
    Adas, may be Ada Lovelace. One who was left out could be taken for somebody
    new by such a word, and one who is given in vain is not."""
    said = _said(messages)
    begin = _beginnings(said)
    return [each for each in people
            if each.entity.role or _is_named(each, said) or any(
                not begin.isdisjoint(_beginnings(name))
                for name in _names_of(each))]


def _said(messages: Sequence[Message]) -> str:
    """All that these messages say, and what their files are called, as alike
    gives a text."""
    return alike("\n".join(text for message in messages for text in (
        message.text, *(each.name for each in message.attachments))))


def _beginnings(text: str) -> set[str]:
    return {alike(word)[:_BEGINS] for word in divided(text)}


def _names_of(person: Person) -> tuple[str, ...]:
    profile = person.entity.profile
    return profile.name, *profile.other_names


def _is_named(person: Person, said: str) -> bool:
    return any(stands_in(name, said) for name in _names_of(person))


def _line_of(each: Person | Mentioned) -> str:
    return entity_line(each.entity.number, each.entity.profile) \
        if isinstance(each, Person) else \
        mention_line(each.name, each.what, each.text)


def _rank_of(person: Person, said: str) -> tuple[int, int, int, int, str]:
    """Where a person comes among those that are given."""
    number, role = person.entity.number, person.entity.role
    if role:
        return 0, ROLES.index(role), 0, number, ""
    return 1 if _is_named(person, said) else 3, *last_first(
        person.last), number, ""


def stands_in(name: str, text: str) -> bool:
    """Whether a name stands in a text, which is given as alike gives it, and
    not as a part of a longer word. In a script written without spaces nothing
    shows where a word ends, and a name is found wherever its characters
    are."""
    name = alike(name)
    start = text.find(name) if name else -1
    while start >= 0:
        end = start + len(name)
        if _divided(text[max(start - 1, 0):start], name[0]) and \
                _divided(name[-1], text[end:end + 1]):
            return True
        start = text.find(name, start + 1)
    return False


def _divided(before: str, after: str) -> bool:
    """Whether a word may end between two characters, either of which may be
    none."""
    return not (before and after and _in_a_word(before) and
                _in_a_word(after)) or \
        is_unspaced(before) or is_unspaced(after)


def _in_a_word(character: str) -> bool:
    return character.isalnum() or is_mark(character)
