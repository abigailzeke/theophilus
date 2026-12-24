"""The text that the agent writes to be kept.

Its line breaks are line feeds: a carriage return before one is dropped. It
holds no control character but a line feed and a tab, since JSON writes any
other as six characters, and a text within its own limit could then pass a
result's.

The instructions, which the user is asked to approve and a moment is not,
hold beside that no character that shows nothing by itself, but in an emoji
that is made with one. Those are the characters of Unicode's property
Default_Ignorable_Code_Point, and the two separators of its categories Zl and
Zp, line breaks that few programs show as one."""

import re
import unicodedata

from palace.core.emoji import SEQUENCES
from palace.core.failures import invalid
from palace.ports.words import UNSEEN

_TAKEN = "\n\t"

_HIDDEN = re.compile(f"{UNSEEN.pattern}|[\u2028\u2029]")


def with_line_feeds(text: str) -> str:
    return text.replace("\r\n", "\n")


def kept_text(text: str, name: str) -> str:
    """The text as it is kept. name is the argument's, for the failure that
    a control character in it is."""
    text = with_line_feeds(text)
    if any(unicodedata.category(character) == "Cc" and
           character not in _TAKEN for character in text):
        raise invalid(f"{name} holds a control character. Leave it out: a "
                      f"text may hold line breaks and tabs, and no other.")
    return text


def seen_text(text: str, name: str) -> str:
    """The text, every character of which the user sees who is asked to
    approve it. name is the argument's, for the failure that one which shows
    nothing is."""
    if hides(text):
        raise invalid(f"{name} holds a character that shows nothing by "
                      f"itself, as a zero-width space does, and the user "
                      f"would approve what they cannot see. Give the same "
                      f"words without it: only an emoji may hold one.")
    return text


def hides(text: str) -> bool:
    """Whether a character of the text shows nothing, and is in no emoji."""
    return _HIDDEN.search(SEQUENCES.sub("", text)) is not None
