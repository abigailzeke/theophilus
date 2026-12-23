"""The blocks a panel of the dashboard is made of: their kinds, their
fields and their limits, and the check that every panel's blocks pass
before they are answered, whatever filled them.

  text    a line of text                 text
  list    items                          title, and any of note, detail,
                                         time, until and picture
  pairs   pairs of a name and a value    name, and either value or time
  meter   a share of something           label, share, and resets_at where
                                         it starts again by itself
  status  how something stands           tone, text, and any of note and
                                         time, its second line

A block is a JSON object of its kind, under "kind", and its fields; a list
holds its items under "items" and a pairs its pairs under "pairs", each an
object of its own fields. A field is one of five things:

  a line   plain text: one line of 1 to LINE_LENGTH characters with no
           space round it, and no control character, line separator, mark
           that turns the direction of text or half of a surrogate pair
  a time   ISO 8601 with its offset, or a date alone for a whole day
  a share  a number from 0 to 1
  a tone   one of TONES
  a path   the path of a file under the Workspace's outputs/, without that
           folder's name: a line whose parts, joined by "/", are none of
           them empty and none beginning with a dot. It is no address: the
           App makes one of it by its own route, so that nothing in a panel
           leads anywhere else

The first block of a panel is the one a glance at it shows. That is a rule
of the order in which a source gives its blocks, which fitted keeps, and no
field says it.

A list or a pairs holds at most MOST_ITEMS, and a panel at most
MOST_BLOCKS. fitted keeps what fits and drops the rest whole: a block, an
item or a pair with one field that does not fit is dropped with all its
fields, so that nothing is shown in part. This module knows nothing of
panels but what they may hold."""

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

# The kinds of block.
TEXT = "text"
LIST = "list"
PAIRS = "pairs"
METER = "meter"
STATUS = "status"

# The field of a list's item that is a file's picture.
PICTURE = "picture"

# How something stands, as a status says it.
GOOD = "good"
WAITING = "waiting"
WRONG = "wrong"
TONES = (GOOD, WAITING, WRONG)

# The most characters of a line; the most items of a list, and pairs of a
# pairs; and the most blocks of a panel.
LINE_LENGTH = 200
MOST_ITEMS = 10
MOST_BLOCKS = 6

# What no line holds: the control characters, C0, DEL and C1; the line and
# the paragraph separator; the marks that turn the direction of the text
# after them, U+202A to U+202E and U+2066 to U+2069, by which a name can be
# drawn as another; and half of a surrogate pair.
_NOT_PLAIN = re.compile("[\x00-\x1f\x7f-\x9f\u2028\u2029\u202a-\u202e"
                        "\u2066-\u2069\ud800-\udfff]")

# A time and a date, in the one form of each that a block holds.
_TIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?"
                   r"(?:Z|[+-]\d{2}:\d{2})", re.ASCII)
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}", re.ASCII)


class NotFilled(Exception):
    """What a panel holds could not be read. reason is a word for why,
    which the App is given in place of the blocks; the message holds
    nothing of what was read."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class Fitted:
    """The blocks that fit, each with its known fields alone, and how many
    blocks, items and pairs were dropped."""
    blocks: tuple[dict[str, Any], ...]
    dropped: int


def is_line(value: object) -> bool:
    """Whether value may be a field of text."""
    return isinstance(value, str) and 1 <= len(value) <= LINE_LENGTH and \
        value == value.strip() and _NOT_PLAIN.search(value) is None


def is_time(value: object) -> bool:
    """Whether value is a time with its offset, or a date alone."""
    if not isinstance(value, str):
        return False
    read = datetime.fromisoformat if _TIME.fullmatch(value) else \
        date.fromisoformat if _DATE.fullmatch(value) else None
    try:
        return read is not None and read(value) is not None
    except ValueError:
        return False


def is_share(value: object) -> bool:
    """Whether value is a number from 0 to 1. No comparison holds of what
    is not a number, and an integer of any size can be compared."""
    return isinstance(value, (int, float)) and \
        not isinstance(value, bool) and 0 <= value <= 1


def is_tone(value: object) -> bool:
    """Whether value is one of TONES."""
    return isinstance(value, str) and value in TONES


def is_path(value: object) -> bool:
    """Whether value is the path of a file under outputs/, without that
    folder's name."""
    return isinstance(value, str) and is_line(value) and \
        not any(not part or part.startswith(".")
                for part in value.split("/"))


def one_line(text: str, keep: int = 0) -> str:
    """Return text as a field may hold it: its white space, and each
    character no line holds, made one space, none left round it, and cut,
    where it is longer than a line, with "…" for what was cut, which is at
    its end but for its last keep characters. "" for a text that holds
    nothing else."""
    line = " ".join(_NOT_PLAIN.sub(" ", text).split())
    if len(line) <= LINE_LENGTH:
        return line
    end = line[len(line) - keep:]
    return line[:LINE_LENGTH - 1 - keep].rstrip() + "…" + end


@dataclass(frozen=True)
class Kind:
    """One kind of block: the check of each field; the fields it needs; the
    fields of which it holds exactly one; and, for a kind that holds
    several things, each with those fields, the member that holds them."""
    fields: Mapping[str, Callable[[object], bool]]
    needs: frozenset[str]
    one_of: frozenset[str] = frozenset()
    several: str | None = None


KINDS: Mapping[str, Kind] = {
    TEXT: Kind({"text": is_line}, frozenset({"text"})),
    LIST: Kind({"title": is_line, "note": is_line, "detail": is_line,
                "time": is_time, "until": is_time, PICTURE: is_path},
               frozenset({"title"}), several="items"),
    PAIRS: Kind({"name": is_line, "value": is_line, "time": is_time},
                frozenset({"name"}), frozenset({"value", "time"}),
                several="pairs"),
    METER: Kind({"label": is_line, "share": is_share, "resets_at": is_time},
                frozenset({"label", "share"})),
    STATUS: Kind({"tone": is_tone, "text": is_line, "note": is_line,
                  "time": is_time},
                 frozenset({"tone", "text"})),
}


def fitted(given: object, allowed: Mapping[str, frozenset[str]]) -> Fitted:
    """Check given, a list of blocks, and return those that fit.

    allowed holds the kinds of block taken, each with the fields taken of
    it. Dropped, and counted: a block of another kind, or that is not an
    object of its kind's own members; a block, an item or a pair with a
    field that is not taken, that does not pass its check, or that is
    missing; and every one past the limits. A field that is null is as one
    left out. A list or a pairs with nothing in it says nothing, and is left
    out without being counted. Never raises for what given holds."""
    if not isinstance(given, (list, tuple)):
        return Fitted((), 1)
    kept: list[dict[str, Any]] = []
    dropped = 0
    for block in given:
        fits, lost = _block(block, allowed)
        if fits is not None and len(kept) == MOST_BLOCKS:
            fits, lost = None, 1
        dropped += lost
        if fits is not None:
            kept.append(fits)
    return Fitted(tuple(kept), dropped)


def _block(block: object, allowed: Mapping[str, frozenset[str]]
           ) -> tuple[dict[str, Any] | None, int]:
    """Return a block as it fits, or None, and how many were dropped of
    it."""
    named = block.get("kind") if isinstance(block, Mapping) else None
    if not isinstance(named, str) or named not in KINDS or \
            named not in allowed:
        return None, 1
    kind, taken = KINDS[named], allowed[named]
    rest = {key: value for key, value in block.items() if key != "kind"}
    if kind.several is None:
        fits = _thing(rest, kind, taken)
        return (None, 1) if fits is None else ({"kind": named, **fits}, 0)
    things = rest.get(kind.several)
    if set(rest) != {kind.several} or not isinstance(things, (list, tuple)):
        return None, 1
    fit = [thing for thing in (_thing(each, kind, taken) for each in things)
           if thing is not None][:MOST_ITEMS]
    return ({"kind": named, kind.several: fit} if fit else None,
            len(things) - len(fit))


def _thing(thing: object, kind: Kind,
           taken: frozenset[str]) -> dict[str, Any] | None:
    """Return the fields of a block, an item or a pair of kind, in the
    order of its table, or None when one of them does not fit."""
    if not isinstance(thing, Mapping):
        return None
    held = {key: value for key, value in thing.items() if value is not None}
    if not set(held) <= taken or not kind.needs <= set(held) or \
            (kind.one_of and len(kind.one_of & set(held)) != 1):
        return None
    if not all(kind.fields[key](value) for key, value in held.items()):
        return None
    return {key: held[key] for key in kind.fields if key in held}
