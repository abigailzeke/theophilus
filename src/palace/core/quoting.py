"""Stored text as it stands in a prompt, where none of it can pass for what
stands round it.

A backslash is put into whatever would: after the bracket of a tag that a
template uses, and before a line that reads as a heading, as the line of a
record, which begins with its number, or as the mark of a text that was cut.
The words that a part of a message is announced by are broken alike, wherever
they stand. Nothing is taken out, and a line that reads as none of these stays
as it is."""

import re

from palace.core.templates import TAGS
from palace.ports.words import UNSEEN

# What stands in the place of what is left out of a message, on a line of its
# own.
LEFT_OUT = "(a part of this message is left out here)"

# How the line of a part of a message says which it is.
PART = "part {part} of {parts} of a message that begins"

# What may stand where nothing is seen to.
_NOTHING = f"(?:\\s|{UNSEEN.pattern})*"

_TAG = re.compile(f"<(?={_NOTHING}/?{_NOTHING}(?:{'|'.join(TAGS)})\\b)",
                  re.IGNORECASE)
_PART = re.compile(r"(?=part \d+ of \d+ of a message that begins)",
                   re.IGNORECASE)
_LINE = re.compile(
    f"({_NOTHING})(?=#{{1,6}}(?:\\s|$)|\\[\\d+\\]|(?:=+|-+){_NOTHING}$|"
    f"{re.escape(LEFT_OUT)})", re.IGNORECASE)


def quoted(text: str) -> str:
    """A text of any number of lines, which it keeps."""
    text = _PART.sub(r"\\", _TAG.sub(r"<\\", text))
    return "".join(_LINE.sub(r"\1\\", line, count=1) if _LINE.match(line)
                   else line for line in text.splitlines(keepends=True))


def on_one_line(text: str) -> str:
    """A text that a record holds on its own line."""
    return quoted(" ".join(text.splitlines()))
