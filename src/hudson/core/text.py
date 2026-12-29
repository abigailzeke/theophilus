"""What a text may hold, by one rule for whatever the suite keeps: so many
characters, and no control character but the line feed and the tab. Nothing
else is asked of it, and it is kept as it is written. Whether a line has
anything to read in it is asked here too, and what a panel shows of one, which
is a line as any block takes it, is made here."""

import unicodedata

from hudson.core.tool import NOTHING_CHANGED, Refused

# What is there to be read by nobody, by its general category in Unicode: the
# separators, and the control and the format characters, which turn, join or
# part what is beside them.
_UNREAD = ("Zs", "Zl", "Zp", "Cc", "Cf")

# The signs of other categories that draw a blank: the fillers of Hangul, and
# the pattern of Braille that has no dot.
_BLANK = "\u115f\u1160\u2800\u3164\uffa0"

# What a line of a block has a space in the place of: a tab, and the marks
# that turn the direction of the text after them, by which a line can be drawn
# as another.
_SPACED = str.maketrans(dict.fromkeys(
    "\t\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069", " "))


def seen(text: str, most: int, where: str) -> None:
    """See that a text can be kept. most is how many characters it may have,
    and where says in a sentence what it would be the text of, as "the page".
    Raises Refused, with nothing of the text."""
    if len(text) > most:
        raise Refused(f"{where[0].upper()}{where[1:]} would have "
                      f"{len(text):,} characters, which is "
                      f"{len(text) - most:,} more than it holds. "
                      f"{NOTHING_CHANGED} Write less, or ask the user what "
                      f"may go from {where}.")
    for place, character in enumerate(text):
        # Half of a surrogate pair is no character, and no file can hold it.
        if character not in "\n\t" and \
                unicodedata.category(character) in ("Cc", "Cs"):
            line = text.count("\n", 0, place) + 1
            raise Refused(f"Line {line} of {where} would hold "
                          f"U+{ord(character):04X}, and {where} keeps no "
                          f"control character but the line feed and the tab. "
                          f"{NOTHING_CHANGED} Write it without that.")


def is_read(line: str) -> bool:
    """Whether a line has something to read in it, one character at the
    least."""
    return any(unicodedata.category(character) not in _UNREAD
               and character not in _BLANK for character in line)


def as_line(text: str) -> str:
    """A text of one line as any block of a panel takes it, with no space
    round it."""
    return text.translate(_SPACED).strip()
