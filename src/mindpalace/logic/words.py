"""The words of a text, as the memory searches for them.

A word is a run of letters, digits and underscores, with the marks and
joiners that some scripts write inside a word: the vowel signs and viramas
of Devanagari and Thai, or the zero-width non-joiner of Persian. A run made
only of marks and joiners is no word. Each word is searched for whole, so
a word written with a joiner matches where its parts stand together, never
where one of them stands alone."""

import unicodedata

# Characters that join the letters on either side into one word, though
# they are not letters themselves: the zero-width non-joiner and joiner.
_JOINERS = frozenset("\u200c\u200d")


def words(text: str) -> tuple[str, ...]:
    """The distinct words of a text, in lowercase, in the order they first
    appear. A text with no word gives none."""
    found, word = [], []
    for character in text + " ":
        if _inside(character):
            word.append(character)
            continue
        if any(_core(part) for part in word):
            found.append("".join(word).lower())
        word = []
    return tuple(dict.fromkeys(found))


def _core(character):
    """A letter, a digit or an underscore."""
    return character.isalnum() or character == "_"


def _inside(character):
    """A character that can stand inside a word."""
    return (_core(character) or character in _JOINERS
            or unicodedata.category(character).startswith("M"))
