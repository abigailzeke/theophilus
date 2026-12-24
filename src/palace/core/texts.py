"""The text that the agent writes to be kept.

Its line breaks are line feeds: a carriage return before one is dropped. It
holds no control character but a line feed and a tab, since JSON writes any
other as six characters, and a text within its own limit could then pass a
result's."""

import unicodedata

from palace.core.failures import invalid

_TAKEN = "\n\t"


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
