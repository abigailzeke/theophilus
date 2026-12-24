"""When two names are one: what the core, which makes the parties and looks
for a person by a name, and the adapter, which finds a mention by its name and
makes the parties of a log that was there before them, hold alike.

Two names are one when they are alike without regard to case and with any run
of spaces taken as one. An accent may be a character of its own or a part of
its letter, which nobody sees, and so makes no other name either."""

import unicodedata
from collections.abc import Iterable


def alike(name: str) -> str:
    """What every name that is one with this one has in common, and no
    other."""
    return unicodedata.normalize("NFC", " ".join(name.split()).casefold())


def in_turn(names: Iterable[str]) -> list[str]:
    """Names in the order that each was last given in, each once, and as it
    was written then. Of the names that a party's messages came under, in the
    order of the log, the last is its name, and those before it are its other
    names: one that it takes back is no longer among the others, and the one
    it had until then is."""
    held: dict[str, str] = {}
    for name in names:
        held.pop(alike(name), None)
        held[alike(name)] = name
    return list(held.values())
