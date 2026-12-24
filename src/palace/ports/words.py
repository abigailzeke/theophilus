"""What a word is: the one thing that the core, which takes a search apart
into words, and the adapter, which finds them in a text, hold alike.

A word begins with a letter or a digit and goes on through letters, digits
and the marks and joiners that some scripts write inside a word. A mark of
punctuation that stands between two of them, as in don't, well-known, 3.5
or name@example.com, is inside the word too, and divides it into parts. In a
script written without spaces a word so read is as long as the writer's
sentence, up to its punctuation."""

import unicodedata
from collections.abc import Iterator

# The zero-width non-joiner and joiner.
JOINERS = "\u200c\u200d"

# What may stand inside a word: apostrophes, hyphens, a full stop, an at
# sign and an underscore, and those of full width.
INSIDE = "'\u2019-\u2010\u2011.@_\uff07\uff0d\uff0e\uff20\uff3f"


def words_in(text: str) -> Iterator[tuple[int, str]]:
    """The words of a text, in their order, each with where it begins."""
    start = None
    for place, character in enumerate(text):
        if character.isalnum():
            start = place if start is None else start
        elif start is not None and not is_mark(character) and not (
                character in INSIDE and text[place + 1:place + 2].isalnum()):
            yield start, text[start:place]
            start = None
    if start is not None:
        yield start, text[start:]


def is_mark(character: str) -> bool:
    """Whether a character only goes on with the one before it."""
    return character in JOINERS or \
        unicodedata.category(character).startswith("M")
