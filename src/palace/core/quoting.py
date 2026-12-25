"""Stored text as it stands in a prompt, where none of it can pass for what
stands round it.

A backslash is put into whatever would: after the bracket of a tag that a
template uses, and before a line that reads as a heading, as the line of a
record, or as the mark of a text that was cut. A record's line begins with its
number in square brackets, and that of a message goes on with the day and the
hour, by which a reader takes it for one whatever stands round its number, or
with no number at all. The words that a part of a message is announced by are
broken alike, wherever they stand.

A text is looked at as a reader sees it, each character in its plain form, so
that a bracket of full width is a bracket, and a circled number a number.
Nothing is taken out or changed, and a line that reads as none of these stays
as it is."""

import re
import unicodedata

from palace.core.templates import TAGS
from palace.ports.words import UNSEEN

# What stands in the place of what is left out of a message, on a line of its
# own.
LEFT_OUT = "(a part of this message is left out here)"

# How the line of a part of a message says which it is.
PART = "part {part} of {parts} of a message that begins"

# What may stand where nothing is seen to.
_NOTHING = f"(?:\\s|{UNSEEN.pattern})*"

# The brackets that read as square ones, in their plain forms: those with a
# quill, those that are white or have the shape of a lens or of a tortoise's
# shell. A number that begins with one may end with any bracket.
_OPEN = "\\[\u2045\u2772\u27e6\u27ec\u298b\u298d\u298f\u2997\u3010\u3014" \
        "\u3016\u3018\u301a"
_CLOSED = "\\])}>\u2046\u2773\u27e7\u27ed\u298c\u298e\u2990\u2998\u3011" \
          "\u3015\u3017\u3019\u301b"

_DASH = "[-\u2010-\u2015\u2212]"
_DAY = (f"(?:mon|tues|wednes|thurs|fri|satur|sun)day{_NOTHING}"
        f"\\d{{4}}{_DASH}\\d\\d{_DASH}\\d\\d{_NOTHING}\\d\\d:\\d\\d"
        f"{_NOTHING},")

_TAG = re.compile(
    f"<(?={_NOTHING}(?:/{_NOTHING})?(?:{'|'.join(TAGS)})\\b)",
    re.IGNORECASE)
_PART = re.compile(r"(?=part \d+ of \d+ of a message that begins)",
                   re.IGNORECASE)
_LINE = re.compile(
    f"({_NOTHING})(?:#{{1,6}}(?:\\s|$)|(?:=+|-+){_NOTHING}$|"
    f"[{_OPEN}]{_NOTHING}\\d+{_NOTHING}[{_CLOSED}]|[\\W\\d_]{{0,16}}{_DAY}|"
    f"(?:[({{<{_OPEN}]{_NOTHING})?{re.escape(LEFT_OUT[1:-1])})",
    re.IGNORECASE)


class _Plain(dict):
    """The plain form of each character, by its code point: a table for
    str.translate, filled as characters are met. Each is one character too, so
    that a place in the one text is the same place in the other."""

    def __missing__(self, code: int) -> str:
        character = chr(code)
        form = unicodedata.normalize("NFKC", character)
        if len(form) != 1:
            # A number with brackets or a full stop in it is one all the same.
            form = "1" if unicodedata.category(character) == "No" else \
                character
        self[code] = form
        return form


_PLAIN = _Plain()


def quoted(text: str) -> str:
    """A text of any number of lines, which it keeps."""
    plain = text.translate(_PLAIN)
    places = {found.end() for found in _TAG.finditer(plain)} | {
        found.start() for found in _PART.finditer(plain)}
    start = 0
    for line in text.splitlines(keepends=True):
        end = start + len(line)
        if found := _LINE.match(plain, start, end):
            places.add(found.end(1))
        start = end
    pieces, start = [], 0
    for place in sorted(places):
        pieces.append(text[start:place])
        start = place
    return "\\".join([*pieces, text[start:]])


def on_one_line(text: str) -> str:
    """A text that a record holds on its own line."""
    return quoted(" ".join(text.splitlines()))
