"""Names: the key an entity is unique by, what shows nothing, and the
characters at which a line ends. What shows nothing is the one test of
ignorable.py, which the checks of a model's text and the rule against
structure ask too.

Two names are one entity's when they differ only in case, in Unicode's
compatibility forms, such as full-width letters or a decomposed accent, or
in white space: "Élodie Roux", "élodie  roux" and "ÉLODIE ROUX" share the
key "élodie roux". Accents count, so "Elodie Roux" is another name. The
name itself is kept as written."""

import unicodedata

from ..ignorable import shows_nothing

# Every character at which a line ends, as str.splitlines() finds them: a
# text that holds one shows on two lines wherever it is read.
LINE_BREAKS = frozenset("\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029")

__all__ = ["LINE_BREAKS", "name_key", "shows_nothing", "has_line_break"]


def name_key(name: str) -> str:
    """The key of a name: NFKC, case folded, and NFKC again, since folding
    can leave a text that is not in NFKC, with each run of white space made
    one space and the ends trimmed. A name that is not a string is a
    TypeError; a blank name has no key, and is a ValueError."""
    if not isinstance(name, str):
        raise TypeError("a name is a string")
    folded = unicodedata.normalize(
        "NFKC", unicodedata.normalize("NFKC", name).casefold())
    key = " ".join(folded.split())
    if not key:
        raise ValueError("a name holds more than white space")
    return key


def has_line_break(text: str) -> bool:
    """Whether a text holds a line break of any kind."""
    return not LINE_BREAKS.isdisjoint(text)
