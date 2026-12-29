"""The edits of a text.

Each puts its replace in the place of its find, a passage that is in the
text exactly once: two places that overlap are two. An empty replace removes
the passage, and an empty find adds the replace at the end of the text, as a
paragraph of its own. The edits are made in their order, each on what the
one before it left, and one that cannot be made refuses them all. So does a
part of an emoji or of a word that they leave and that shows nothing."""

from collections.abc import Sequence

from palace.core.failures import invalid
from palace.core.texts import hidden_at, named
from palace.ports.db import Edit

_NONE_MADE = "None of the edits was made."


def edited(text: str, edits: Sequence[Edit]) -> str:
    """The text once all the edits were made. Raises a Failure, which names
    the edit, for the first that cannot be."""
    for place, edit in enumerate(edits):
        name = f"edits[{place}]"
        if not edit.find:
            if not edit.replace.strip():
                raise invalid(f"{name} has nothing to find and nothing to "
                              f"add. {_NONE_MADE}")
            text += _break_after(text) + edit.replace
            continue
        found = places_of(edit.find, text)
        if not found:
            raise invalid(f"{name}.find is not in the text as the edits "
                          f"before it leave it. Give a passage word for word "
                          f"as it was read. {_NONE_MADE}")
        if len(found) > 1:
            raise invalid(f"{name}.find is in the text more than once. Give "
                          f"more of the words round it, so that it is there "
                          f"once. {_NONE_MADE}")
        [start] = found
        text = text[:start] + edit.replace + text[start + len(edit.find):]
    place = hidden_at(text)
    if place is not None:
        raise invalid(f"The edits take an emoji or a word apart, and leave a "
                      f"part of it that shows nothing: {named(text, place)} "
                      f"of the text. Find the whole of it. {_NONE_MADE}")
    return text


def places_of(passage: str, text: str) -> list[int]:
    """Where a passage that an edit names begins in a text: the first two
    places at the most, since one that is there twice is none that an edit can
    be made at. Two that overlap are two."""
    places: list[int] = []
    while len(places) < 2 and (place := text.find(
            passage, places[-1] + 1 if places else 0)) >= 0:
        places.append(place)
    return places


def _break_after(text: str) -> str:
    """The line breaks that a text lacks for a blank line after it."""
    if not text or text.endswith("\n\n"):
        return ""
    return "\n" if text.endswith("\n") else "\n\n"
