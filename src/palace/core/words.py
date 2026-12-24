"""The words of a search.

A word begins with a letter or a digit and goes on through letters, digits
and the marks and joiners that some scripts write inside a word. A mark of
punctuation that stands between two of them, as in don't, well-known, 3.5
or name@example.com, is inside the word too, so that such a word is looked
for whole, its parts side by side, and not each part by itself. A final 's
is no part of the word: Ines's looks for Ines, and so finds both."""

import unicodedata

from palace.core import limits
from palace.core.failures import invalid

# The zero-width non-joiner and joiner.
_JOINERS = "\u200c\u200d"

# What may stand inside a word: apostrophes, hyphens, a full stop, an at
# sign and an underscore.
_INSIDE = "'\u2019-\u2010\u2011.@_"

_POSSESSIVES = ("'s", "\u2019s")


def words(text: str) -> tuple[str, ...]:
    """The words of a text, each once whatever its case, in the order they
    first appear. A text with no letter and no digit has none. Raises a
    Failure for a word of more than WORD_PARTS parts, since the time it
    takes to find a word grows with them."""
    found: list[str] = []
    start = None
    for place, character in enumerate(text):
        if character.isalnum():
            start = place if start is None else start
        elif start is not None and not _marks(character) and not (
                character in _INSIDE and text[place + 1:place + 2].isalnum()):
            found.append(text[start:place])
            start = None
    if start is not None:
        found.append(text[start:])
    once: dict[str, str] = {}
    for word in found:
        if word.casefold().endswith(_POSSESSIVES):
            word = word[:-2]
        if sum(map(word.count, _INSIDE)) >= limits.WORD_PARTS:
            raise invalid(f"words holds a word with more than "
                          f"{limits.WORD_PARTS} parts, as well-known has "
                          f"two. Give its parts with spaces between them.")
        once.setdefault(word.casefold(), word)
    return tuple(once.values())


def _marks(character: str) -> bool:
    return character in _JOINERS or \
        unicodedata.category(character).startswith("M")
