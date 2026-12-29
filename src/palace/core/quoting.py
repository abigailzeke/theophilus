"""Stored text as it stands in a prompt, where none of it can pass for what
stands round it.

A backslash is put into whatever would: after the bracket of a tag that a
template uses, and before a line that reads as a heading, as the line of a
record, or as the mark of a text that was cut. A record's line begins with its
number or its ID in square brackets, and that of a message goes on with the day
and the hour, by which a reader takes it for one whatever stands round its
number, or with no number at all. The words that a part of a message is
announced by are broken alike, wherever they stand.

A text is looked at as a reader sees it, each character in its plain form, so
that a bracket of full width is a bracket, and a circled number a number.
Nothing is taken out or changed, and a line that reads as none of these stays
as it is.

A model that gives a stored text back gives it as it read it. What it wrote is
kept without these backslashes, so that none of a prompt is ever stored."""

import re
import unicodedata
from collections.abc import Iterable, Sequence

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

# What reads as the structure of a prompt: a tag, from behind its bracket on;
# the words that a part of a message is announced by; and what a line begins
# with.
_TAG = f"{_NOTHING}(?:/{_NOTHING})?(?:{'|'.join(TAGS)})\\b"
_PART = r"part \d+ of \d+ of a message that begins"
_LINE = (f"(?:#{{1,6}}(?:\\s|$)|(?:=+|-+){_NOTHING}$|"
         f"[{_OPEN}]{_NOTHING}(?:[a-z]+{_NOTHING}:{_NOTHING})?\\d+{_NOTHING}"
         f"[{_CLOSED}]|[\\W\\d_]{{0,16}}{_DAY}|"
         f"(?:[({{<{_OPEN}]{_NOTHING})?{re.escape(LEFT_OUT[1:-1])})")


def _forms(broken: str) -> tuple[re.Pattern[str], ...]:
    """The forms of the three, each up to where its backslash goes, or with
    one there already, as broken says. The last is of a line."""
    return tuple(re.compile(form, re.IGNORECASE) for form in (
        f"<{broken}(?={_TAG})", f"{broken}(?={_PART})",
        f"{_NOTHING}{broken}(?={_LINE})"))


_WHOLE, _BROKEN = _forms(""), _forms(r"\\")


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
    return with_backslashes(text, broken_at(text))


def broken_at(text: str) -> list[int]:
    """Where a backslash is put into a text: before the characters at these
    places, in their order."""
    return _ends(text, _WHOLE)


def with_backslashes(text: str, places: Iterable[int]) -> str:
    """The text with a backslash before the character at each of these places,
    which are in their order."""
    pieces, start = [], 0
    for place in places:
        pieces.append(text[start:place])
        start = place
    return "\\".join([*pieces, text[start:]])


def unquoted(text: str) -> tuple[str, list[int]]:
    """What a model wrote, without each backslash that quoted would have put
    there, and where these stood: before the characters at these places of
    what is left."""
    pieces, places, start = [], [], 0
    for end in _ends(text, _BROKEN):
        # One of another width is the writer's own.
        if text[end - 1] == "\\":
            pieces.append(text[start:end - 1])
            places.append(end - 1 - len(places))
            start = end
    return "".join([*pieces, text[start:]]), places


def _ends(text: str, forms: Sequence[re.Pattern[str]]) -> list[int]:
    """Where what each of these forms finds in a text ends, in order."""
    *anywhere, at_a_line = forms
    plain = text.translate(_PLAIN)
    places = {found.end() for form in anywhere
              for found in form.finditer(plain)}
    start = 0
    for line in text.splitlines(keepends=True):
        end = start + len(line)
        if found := at_a_line.match(plain, start, end):
            places.add(found.end())
        start = end
    return sorted(places)


def on_one_line(text: str) -> str:
    """A text that a record holds on its own line."""
    return quoted(" ".join(text.splitlines()))
