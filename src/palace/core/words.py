"""The words of a search.

A word begins with a letter or a digit and goes on through letters, digits
and the marks and joiners that some scripts write inside a word. A mark of
punctuation that stands between two of them, as in don't, well-known, 3.5
or name@example.com, is inside the word too, so that such a word is looked
for whole, its parts side by side, and not each part by itself."""

import unicodedata

# The zero-width non-joiner and joiner.
_JOINERS = "\u200c\u200d"

# What may stand inside a word: apostrophes, hyphens, a full stop, an at
# sign and an underscore.
_INSIDE = "'\u2019-\u2010\u2011.@_"


def words(text: str) -> tuple[str, ...]:
    """The words of a text, each once whatever its case, in the order they
    first appear. A text with no letter and no digit has none."""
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
        once.setdefault(word.casefold(), word)
    return tuple(once.values())


def _marks(character: str) -> bool:
    return character in _JOINERS or \
        unicodedata.category(character).startswith("M")
