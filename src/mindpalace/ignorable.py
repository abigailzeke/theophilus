"""What shows nothing: the one test that names, the checks of a model's
text and the rule against structure all ask, so that a name made only of
such characters has nothing to show, and a tag or a heading that holds
them is still found as one.

A character shows nothing when it is white space; a control, DEL among
them; a separator; a mark with no width of its own, nonspacing or
enclosing; the empty cell of Braille, which has no dot; or a character
Unicode ignores by default when text is shown, which are format controls,
fillers, selectors and tags (Default_Ignorable_Code_Point in
DerivedCoreProperties.txt), given here as ranges of code points, both ends
included. A model may read a tag or a heading that holds any of them as
one that does not.

It imports nothing of the package."""

import functools
import re
import sys
import unicodedata

IGNORABLE = (
    (0x00AD, 0x00AD), (0x034F, 0x034F), (0x061C, 0x061C), (0x115F, 0x1160),
    (0x17B4, 0x17B5), (0x180B, 0x180F), (0x200B, 0x200F), (0x202A, 0x202E),
    (0x2060, 0x206F), (0x3164, 0x3164), (0xFE00, 0xFE0F), (0xFEFF, 0xFEFF),
    (0xFFA0, 0xFFA0), (0xFFF0, 0xFFF8), (0x1BCA0, 0x1BCA3),
    (0x1D173, 0x1D17A), (0xE0000, 0xE0FFF),
)

# The categories of what shows nothing: the separators, the controls, and
# the marks with no width of their own.
_CATEGORIES = frozenset({"Zs", "Zl", "Zp", "Cc", "Mn", "Me"})

# The empty cell of Braille.
_BRAILLE_BLANK = "⠀"


def shows_nothing(text: str) -> bool:
    """Whether a text is made only of characters that show nothing. An
    empty text shows nothing."""
    return all(_nothing(character) for character in text)


def _nothing(character):
    code = ord(character)
    return (character.isspace() or character == _BRAILLE_BLANK
            or unicodedata.category(character) in _CATEGORIES
            or any(low <= code <= high for low, high in IGNORABLE))


@functools.cache
def ranges(white_space: bool = True) -> tuple[tuple[int, int], ...]:
    """Every character that shows nothing, as ranges of code points, both
    ends included, in order; without white space when white_space is
    false. Worked out once, by the same test as shows_nothing."""
    category = unicodedata.category
    flags = bytearray(sys.maxunicode + 1)
    for code in range(sys.maxunicode + 1):
        character = chr(code)
        if character.isspace():
            flags[code] = white_space
        elif category(character) in _CATEGORIES:
            flags[code] = 1
    # Neither holds white space.
    for low, high in IGNORABLE:
        flags[low:high + 1] = b"\x01" * (high - low + 1)
    flags[ord(_BRAILLE_BLANK)] = 1
    return tuple((run.start(), run.end() - 1)
                 for run in re.finditer(rb"\x01+", flags))
