"""Naming: the use case that saves the two confirmed names, the user's and
the agent's (docs/theophilus.md, 5.3).

The agent's name is a default label until the user confirms it. When the
user confirms the two names, Naming gives them to the memory, by
set_parties through the Memory port. Only once the memory has accepted
them does it save them through User settings, by save_names, which the
composition root binds. So the Settings never hold a name the memory
refused.

A name is refused before either call, at least wherever the memory's own
check would refuse it for a single character:

  anywhere      a control character (C0, DEL and C1, including NUL and
                the control line breaks), a line or paragraph separator,
                or half of a surrogate pair
  once trimmed  empty; showing nothing, as the memory counts it; or longer
                than 80 characters

Joiners and directional marks are accepted, as the memory accepts them,
since some scripts need them. The trimmed names are the ones given to the
memory and saved. Each refusal is a NameRefused whose field names the
name, "agent" or "user". It says which name and why, and never repeats
the name. Two names the memory would hold as one, by its key, are refused
too, in Naming's words, before the memory is asked: a NameRefused about
neither name, whose field is None. So the only refusal from the memory's
own words is the one Naming turns into a TakenName.

A name the memory refuses as another entity's is a TakenName. Its field
says which, and its message says so in plain words, with none of the
memory's, which name an entity by its ID. The memory does not say which,
so Naming works it out, as the memory checks them:

  one changed  Only a name that differs from the saved one, by the
               memory's key, can be another's: when one alone differs, it
               is that one.
  both         The memory checks the agent's first, and refuses it when
               an entity holds it as its own name and is neither party.
               So it is the user's when the agent takes the name the user
               had; the agent's when the user takes the name the agent
               had; the user's when a search by the agent's finds no
               entity; the agent's when one by the user's finds none; and
               neither otherwise.

A search only reads, and finds an entity by an earlier name too, which
the memory does not count against a name. So a search that finds an
entity cannot say whose name is taken; only one that finds none tells.
Where Naming cannot be sure, it names neither: a sentence beside the wrong
name is worse than one beside neither. The same holds when the memory
cannot search, and when no names are saved, since a search would then
find a party's own entity as well as another's. Through Theophilus, the
memory refuses no name before names are saved, since a first naming
takes the entity that holds each name.

The saved names are announced through the Notices port, as a change of
the names.

Once both are confirmed, the names are final: confirmable refuses any
other names with NamesConfirmed, and the same names again pass.

Design: docs/theophilus.md 5.3; docs/mind-palace.md 5.2, 5.4 and 8.1."""

import unicodedata
from collections.abc import Callable

from theophilus.ports.memory import (
    Memory,
    MemoryUnavailable,
    NameTaken,
    Parties,
    Search,
    SearchRefused,
)
from theophilus.ports.notices import NAMES, UNHEARD, Notices

# The two names, by the field each is confirmed in, and how a refusal
# names it.
FIELDS = {"agent": "the agent's name", "user": "the user's name"}

# Message for two names the memory would hold as one.
ONE_NAME = ("the agent's name and the user's name are one name once case, "
            "white space and the forms of a character are set aside: give "
            "two different names")

# Message for a name the memory holds for another entity, by the field it
# is in, or None when Naming cannot tell which.
TAKEN = {
    "agent": "The agent's name is already the name of someone or something "
             "else in the memory: choose another name for the agent.",
    "user": "The user's name is already the name of someone or something "
            "else in the memory: choose another name for the user.",
    None: "One of the two names is already the name of someone or "
          "something else in the memory: choose another.",
}


class NameRefused(ValueError):
    """A name refused before either call. field is "agent" or "user", the
    name refused, or None for two names that are one. The message says
    which and why."""

    def __init__(self, message: str, field: str | None) -> None:
        super().__init__(message)
        self.field = field


class TakenName(NameTaken):
    """A name the memory refused as another entity's. field is "agent" or
    "user", the name taken, or None when it cannot be told. The message
    says which, in plain words."""

    def __init__(self, field: str | None) -> None:
        super().__init__(TAKEN[field])
        self.field = field

# The most characters a name may hold, once trimmed.
LONGEST_NAME = 80

# The line and paragraph separators, which end a line as a control line
# break does.
_SEPARATORS = frozenset("\u2028\u2029")

# What shows nothing, as the memory counts it (src/mindpalace/ignorable.py):
# white space; separators, controls and marks with no width of their own,
# by category; the empty Braille cell; and the characters Unicode ignores
# by default when text is shown, as ranges of code points, ends included.
_NOTHING_CATEGORIES = frozenset({"Zs", "Zl", "Zp", "Cc", "Mn", "Me"})
_BRAILLE_BLANK = "\u2800"
_IGNORABLE = (
    (0x00AD, 0x00AD), (0x034F, 0x034F), (0x061C, 0x061C), (0x115F, 0x1160),
    (0x17B4, 0x17B5), (0x180B, 0x180F), (0x200B, 0x200F), (0x202A, 0x202E),
    (0x2060, 0x206F), (0x3164, 0x3164), (0xFE00, 0xFE0F), (0xFEFF, 0xFEFF),
    (0xFFA0, 0xFFA0), (0xFFF0, 0xFFF8), (0x1BCA0, 0x1BCA3),
    (0x1D173, 0x1D17A), (0xE0000, 0xE0FFF),
)


def naming(parties: Parties, *, memory: Memory,
           save_names: Callable[[Parties], None],
           names: Callable[[], Parties | None] = lambda: None,
           notices: Notices = UNHEARD) -> None:
    """Give the confirmed names to the memory, then save them.

    names returns the names saved before, or None. A refused name raises
    TypeError or NameRefused before either call. When the memory refuses a
    name as another entity's, TakenName is raised; any other memory error
    is raised as is; and nothing is saved. The saved names are announced
    to notices."""
    confirmed = checked(parties)
    try:
        memory.set_parties(confirmed)
    except NameTaken as taken:
        raise TakenName(_taken(confirmed, names(), memory)) from taken
    save_names(confirmed)
    notices.announce(NAMES)


def checked(parties: Parties) -> Parties:
    """Return the names as Naming takes them, each trimmed.

    Raises TypeError or NameRefused, saying which name and which rule, or
    that the two are one name. Nothing is called."""
    names = Parties(agent=_checked(parties.agent, "agent"),
                    user=_checked(parties.user, "user"))
    if _key(names.agent) == _key(names.user):
        raise NameRefused(ONE_NAME, None)
    return names


class NamesConfirmed(Exception):
    """Names other than the two confirmed, once both are: confirmed names
    are final."""


def confirmable(parties: Parties,
                names: Callable[[], Parties | None]) -> None:
    """Refuse names that may not be confirmed.

    Raises TypeError or NameRefused, as checked does, for names Naming
    would refuse. Then, once names returns the confirmed names, raises
    NamesConfirmed for any others. The same names again pass. names is
    read only after the names are checked."""
    asked = checked(parties)
    standing = names()
    if standing is not None and standing != asked:
        raise NamesConfirmed()


def _taken(confirmed: Parties, saved: Parties | None,
           memory: Memory) -> str | None:
    """Return which confirmed name the memory holds for another entity,
    "agent" or "user", or None when it cannot be told."""
    if saved is None:
        # A search would find a party's own entity as well as another's.
        return None
    changed = [field for field in FIELDS
               if _key(getattr(confirmed, field)) !=
               _key(getattr(saved, field))]
    if len(changed) == 1:
        return changed[0]
    if _key(confirmed.agent) == _key(saved.user):
        return "user"
    if _key(confirmed.user) == _key(saved.agent):
        return "agent"
    for field, other in (("agent", "user"), ("user", "agent")):
        held = _held(memory, getattr(confirmed, field))
        if held is None:
            return None
        if not held:
            return other
    return None


def _held(memory: Memory, name: str) -> bool | None:
    """Whether a search of the memory by name finds an entity, by its own
    name or an earlier one. None when the memory cannot search."""
    try:
        return bool(memory.retrieve(Search(entity=name)))
    except SearchRefused:
        # An earlier name of several entities, and no entity's own name.
        return False
    except MemoryUnavailable:
        return None


def _key(name: str) -> str:
    """Return a name's key, as the memory makes it: NFKC, case folded, NFKC
    again, each run of white space one space, and the ends trimmed."""
    folded = unicodedata.normalize(
        "NFKC", unicodedata.normalize("NFKC", name).casefold())
    return " ".join(folded.split())


def _checked(name: object, field: str) -> str:
    """Return the name confirmed in field, trimmed. Raises TypeError or
    NameRefused, saying which name and which rule it breaks."""
    what = FIELDS[field]
    if not isinstance(name, str):
        raise TypeError(f"{what} is a string")
    for character in name:
        category = unicodedata.category(character)
        if category == "Cc":
            raise NameRefused(f"{what} holds a control character", field)
        if character in _SEPARATORS:
            raise NameRefused(f"{what} holds a line or paragraph separator",
                              field)
        if category == "Cs":
            raise NameRefused(f"{what} holds half of a surrogate pair, "
                              f"which is not text", field)
    name = name.strip()
    if not name:
        raise NameRefused(f"{what} is empty", field)
    if all(_shows_nothing(character) for character in name):
        raise NameRefused(f"{what} shows nothing: it holds only characters "
                          f"that are not seen", field)
    if len(name) > LONGEST_NAME:
        raise NameRefused(f"{what} is longer than {LONGEST_NAME} characters",
                          field)
    return name


def _shows_nothing(character: str) -> bool:
    code = ord(character)
    return (character.isspace() or character == _BRAILLE_BLANK
            or unicodedata.category(character) in _NOTHING_CATEGORIES
            or any(low <= code <= high for low, high in _IGNORABLE))
