"""One line of plain text: what is one, and how any text is made one.

A line has 1 to LINE_LENGTH characters with no space round it, and no
control character, line separator, mark that turns the direction of text or
half of a surrogate pair. The dashboard's blocks and the work queue hold
their texts to it, and a subagent's title and step are made one. This module
knows no other of the package."""

import re

# The most characters of a line.
LINE_LENGTH = 200

# What no line holds: the control characters, C0, DEL and C1; the line and
# the paragraph separator; the marks that turn the direction of the text
# after them, U+202A to U+202E and U+2066 to U+2069, by which a name can be
# drawn as another; and half of a surrogate pair.
_NOT_PLAIN = re.compile("[\x00-\x1f\x7f-\x9f\u2028\u2029\u202a-\u202e"
                        "\u2066-\u2069\ud800-\udfff]")


def is_line(value: object) -> bool:
    """Whether value is a line."""
    return isinstance(value, str) and 1 <= len(value) <= LINE_LENGTH and \
        value == value.strip() and _NOT_PLAIN.search(value) is None


def one_line(text: str, keep: int = 0) -> str:
    """Return text made a line: its white space, and each character no line
    holds, made one space, none left round it, and cut, where it is longer
    than a line, with "…" for what was cut, which is at its end but for its
    last keep characters. "" for a text that holds nothing else."""
    line = " ".join(_NOT_PLAIN.sub(" ", text).split())
    if len(line) <= LINE_LENGTH:
        return line
    end = line[len(line) - keep:]
    return line[:LINE_LENGTH - 1 - keep].rstrip() + "…" + end
