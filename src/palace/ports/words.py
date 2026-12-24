"""What a word is: the one thing that the core, which takes a search apart
into words, and the adapter, which finds them in a text, hold alike.

A word begins with a letter or a digit and goes on through letters, digits
and the marks that some scripts write inside a word, and through what shows
nothing by itself, as a joiner or a zero-width space. A mark of punctuation
that stands between two of them, as in don't, well-known, 3.5 or
name@example.com, is inside the word too, and divides it into parts. In a
script written without spaces a word so read is as long as the writer's
sentence, up to its punctuation.

A mark that encloses what it is written after, as that of a keycap does its
digit, ends a word, and is no part of it. A keycap is a sign, and no part of a
word on either side of it, so that the number a mark encloses is a word by
itself, whatever letters stand before it, and so are letters after a number."""

import re
import unicodedata
from collections.abc import Iterator

# The characters that show nothing by themselves: those with Unicode's
# property Default_Ignorable_Code_Point, by DerivedCoreProperties.txt of
# Unicode 16.0, since Python has no word for it.
UNSEEN = re.compile(
    "[\u00ad\u034f\u061c\u115f\u1160\u17b4\u17b5\u180b-\u180f\u200b-\u200f"
    "\u202a-\u202e\u2060-\u206f\u3164\ufe00-\ufe0f\ufeff\uffa0\ufff0-\ufff8"
    "\U0001bca0-\U0001bca3\U0001d173-\U0001d17a\U000e0000-\U000e0fff]")

# What may stand inside a word: apostrophes, hyphens, a full stop, an at
# sign and an underscore, and those of full width.
INSIDE = "'\u2019-\u2010\u2011.@_\uff07\uff0d\uff0e\uff20\uff3f"


def words_in(text: str) -> Iterator[tuple[int, str]]:
    """The words of a text, in their order, each with where it begins."""
    start = None
    for place, character in enumerate(text):
        if character.isalnum():
            # Some letters show nothing, and begin no word.
            if start is None and not UNSEEN.match(character):
                start = place
        elif start is not None and not is_mark(character) and not (
                character in INSIDE and text[place + 1:place + 2].isalnum()):
            if unicodedata.category(character) == "Me":
                enclosed = _enclosed(text, start, place)
                if start < enclosed:
                    yield start, text[start:enclosed].rstrip(INSIDE)
                start = enclosed
            yield start, text[start:place]
            start = None
    if start is not None:
        yield start, text[start:]


def is_mark(character: str) -> bool:
    """Whether a character only goes on with the one before it, inside a
    word. A mark that encloses it does not."""
    return unicodedata.category(character) in ("Mn", "Mc") or \
        UNSEEN.match(character) is not None


def _enclosed(text: str, start: int, end: int) -> int:
    """Where what is enclosed by the mark at end begins, in the word that goes
    from start to it: the number that the word ends in, or the letters."""
    begins = end
    for place in range(end - 1, start - 1, -1):
        if text[place].isalnum() and not is_mark(text[place]):
            if begins < end and \
                    text[place].isalpha() != text[begins].isalpha():
                break
            begins = place
    return begins
