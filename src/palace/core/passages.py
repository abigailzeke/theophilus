"""The edits of a profile, as a model gives them.

A profile is changed by the part: an edit puts its replace in the place of its
find, a passage of one part, and every other character of that stays as it
was. A part is prose: each paragraph is one line, an empty line stands between
two, and none begins as an item of a list. So a passage lies within one
paragraph, and one that goes over two is refused.

The model takes a passage word for word out of its prompt, where a backslash
stands before whatever of the part would pass for the structure round it. So a
passage is looked for in the part as the prompt gave it, and is replaced in the
part as it is stored, and no backslash of a prompt's is kept, neither of the
passage nor of what is put in its place.

The edits are made in their order, each on what the one before it left. One
that cannot be made is passed over here, and what is wrong with it is said, so
that a model is told of all of them at once."""

import re
import unicodedata
from collections.abc import Iterable, Mapping
from typing import Any, NamedTuple

from palace.core.edits import places_of
from palace.core.quoting import broken_at, unquoted, with_backslashes

_BETWEEN = "\n\n"

# How an item of a list begins.
_ITEM = re.compile(r"\s*(?:[-*+\u2022\u2023\u25e6\u00b7\u2013\u2014]|"
                   r"\(?\d{1,3}[.)])\s")


class Edited(NamedTuple):
    """The parts of a profile with the edits made that can be, by their names;
    and what is wrong with those that cannot, each by its number, from 1."""

    parts: dict[str, str]
    wrong: dict[int, str]


def edited(parts: Mapping[str, str], edits: Iterable[Mapping[str, Any]]
           ) -> Edited:
    """The parts with these edits made, each of which has part, find and
    replace."""
    held = {name: _Part(text, broken_at(text))
            for name, text in parts.items()}
    wrong = {}
    for number, edit in enumerate(edits, 1):
        made = _with(held[edit["part"]], edit["find"], edit["replace"])
        if isinstance(made, str):
            wrong[number] = made
        else:
            held[edit["part"]] = made
    return Edited({name: part.text for name, part in held.items()}, wrong)


def out_of_form(part: str) -> str | None:
    """Why a text is no prose in paragraphs, as a part is, or None where it
    is."""
    if any(unicodedata.category(each) in ("Cc", "Zl", "Zp")
           for each in part.replace("\n", "")):
        return "holds a character of control"
    paragraphs = part.split(_BETWEEN) if part else []
    if any(not each.strip() or "\n" in each for each in paragraphs):
        return ("has a line break in a paragraph, or more than one empty line "
                "between two")
    if any(map(_ITEM.match, paragraphs)):
        return "has a paragraph that begins as an item of a list"
    return None


class _Part(NamedTuple):
    """A part as it is stored, and where the prompt has a backslash in it:
    before the characters at these places."""

    text: str
    broken: list[int]

    def stored(self, place: int) -> int:
        """Where a place of the part as the prompt gave it is in what is
        stored."""
        for before, each in enumerate(self.broken):
            if each + before >= place:
                return place - before
        return place - len(self.broken)

    def replaced(self, start: int, end: int, text: str,
                 broken: Iterable[int] = ()) -> "_Part":
        """With a text in the place of what is stored from start to end. The
        model gave that text with a backslash at the places of broken, and
        may find it by these."""
        longer = len(text) - (end - start)
        return _Part(self.text[:start] + text + self.text[end:], [
            *(each for each in self.broken if each < start),
            *(start + each for each in broken),
            *(each + longer for each in self.broken if each >= end)])


def _with(part: _Part, find: str, replace: str) -> _Part | str:
    """The part with an edit made, or why it cannot be."""
    if not find:
        if not replace.strip():
            return "has nothing to find and nothing to add"
        end = len(part.text)
        added = part.replaced(end, end, _BETWEEN) if part.text else part
        end = len(added.text)
        return added.replaced(end, end, *unquoted(replace.strip()))
    if "\n" in find:
        return ("has a find that goes over the end of a paragraph. Give an "
                "edit for each paragraph")
    found = places_of(find, with_backslashes(*part))
    if len(found) > 1:
        return ("has a find that stands in its part more than once. Give more "
                "of the words round it, so that it stands there once")
    start = part.stored(found[0]) if found else 0
    end = part.stored(found[0] + len(find)) if found else 0
    if start == end:
        return ("has a find that does not stand in its part, as the edits "
                "before it leave it. Give a passage word for word as it "
                "stands there")
    if replace.strip():
        return part.replaced(start, end, *unquoted(replace))
    return part.replaced(*_taken_out(part.text, start, end), "")


def _taken_out(text: str, start: int, end: int) -> tuple[int, int]:
    """From where to where a text is cut so that nothing is left double where
    a passage was: with one of the two blanks round it, and with the empty
    line beside its paragraph where nothing else is in that."""
    first = text.rfind("\n", 0, start) + 1
    last = text.find("\n", end) if "\n" in text[end:] else len(text)
    if not (text[first:start] + text[end:last]).strip():
        return (first, last + len(_BETWEEN)) if last < len(text) else (
            max(first - len(_BETWEEN), 0), last)
    if end == last or text[end].isspace():
        if start == first or text[start - 1].isspace():
            return (start, end + 1) if end < last else (start - 1, end)
    return start, end
