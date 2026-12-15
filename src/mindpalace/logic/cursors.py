"""The more row: where a page of a retrieval stopped, which the caller gives
back as before for the page that follows.

A page that leaves rows of its list unread ends with a row of kind more.
Its ID is "more:" and digits that the caller treats as opaque, and that
hold what the next page needs:

  version    1 byte
  key        1 byte: entity, date,
             words or of
  arguments  8 bytes of a digest of
             the key's value
  stopped    by entity, date or of,
             the place of the last
             row given; by words,
             the rows given so far,
             by source
  check      4 bytes of a digest of
             all the above

A list by entity, date or of is in an order of keys that its rows hold
themselves, so where a page stopped is a place in that order: the last
row's section of the list and its key there, as whole numbers. The next
page is the rows after that place in the list as it stands when the next
page is read, whether or not the row that marked it is still in the list,
so a page is never refused because the memory changed between two pages.
A list by words is several sources, each ranked on its own, and a row
written between two pages moves the ranks of its source; so where each
source stopped is the set of its rows given so far, and the next page
gives the best of the rest. A row that matched and still matches is then
given once, whatever is written between two pages.

The bytes are written as digits, so that the ID is a kind and a number as
every other row's is: each seven bytes as seventeen digits, and a last,
shorter group as the fewest digits that its bytes need. Digits that do not
decode, a check that does not hold, and the more row of another key or of
other arguments are each refused with a ValueError, worded for the model
that sent it. The check finds a changed ID; it is not a secret, and a more
row can do no more than any retrieval can."""

import hashlib
import re
from typing import NamedTuple

from ..interface import Row

KIND = "more"

TEXT = ("There are more rows: call again with the same arguments and this "
        "row's ID as before to get them.")

KEYS = ("entity", "date", "words", "of")

# The most digits a more row's ID may hold, far beyond any page of a
# memory: a longer one is refused before it is decoded.
LONGEST = 1_000_000

UNREAD = ("before is not the ID of a more row this memory gave, or it has "
          "been changed; give the ID of the more row exactly as it was "
          "returned, or retrieve again without before")

_VERSION = 1
_ARGUMENTS = 8
_CHECK = 4

# Bytes in a group, and the digits of a whole group and of a last, shorter
# one, by its bytes, and back.
_GROUP = 7
_GROUP_DIGITS = len(str(256 ** _GROUP - 1))
_WIDTHS = {size: len(str(256 ** size - 1)) for size in range(1, _GROUP)}
_SIZES = {width: size for size, width in _WIDTHS.items()}

# The most bytes of one number: a varint of 64 bits, which a place's
# negated id takes once it is zigzagged.
_VARINT = 10

_DIGITS = re.compile("[0-9]+", re.ASCII)


class Cursor(NamedTuple):
    """A more row read back: by entity, date or of, place, the place of the
    last row given, whole numbers in the list's order; by words, given, the
    ids of the rows given so far, a frozenset for each source, in order."""
    place: tuple[int, ...] | None = None
    given: tuple[frozenset[int], ...] | None = None


def row(key: str, arguments: str, *, place: tuple[int, ...] | None = None,
        given=None) -> Row:
    """The more row that ends a page of a retrieval by key, whose value is
    arguments, as text: by words with given, the ids of the rows given so
    far, an iterable of ints for each source; otherwise with place, the
    place of the last row given, whole numbers in the list's order."""
    return Row(f"{KIND}:{_as_digits(_encoded(key, arguments, place, given))}",
               KIND, None, TEXT)


def read(text: str, key: str, arguments: str) -> Cursor:
    """What a more row's ID holds, for a call by key whose value is
    arguments, as text: the ID of another key's more row, of other
    arguments', or one that does not decode or was changed, is a
    ValueError."""
    digits = text[len(KIND) + 1:] if text.startswith(f"{KIND}:") else ""
    if len(digits) > LONGEST or not _DIGITS.fullmatch(digits):
        raise ValueError(UNREAD)
    try:
        data = _as_bytes(digits)
    except ValueError:
        raise ValueError(UNREAD) from None
    body, check = data[:-_CHECK], data[-_CHECK:]
    if len(body) < 2 + _ARGUMENTS or _digest(body, _CHECK) != check \
            or body[0] != _VERSION or body[1] >= len(KEYS):
        raise ValueError(UNREAD)
    made_by = KEYS[body[1]]
    if made_by != key:
        raise ValueError(f"before is the more row of a retrieval by "
                         f"{made_by}; give it with the same {made_by} as "
                         "the call that returned it")
    if body[2:2 + _ARGUMENTS] != _arguments(key, arguments):
        other = "other words" if key == "words" else f"another {key}"
        raise ValueError(f"before is the more row of a retrieval by {other}; "
                         f"give it with the same {key} as the call that "
                         "returned it")
    try:
        return _stopped(key, body, 2 + _ARGUMENTS)
    except ValueError:
        raise ValueError(UNREAD) from None


def _encoded(key, arguments, place, given):
    data = bytearray([_VERSION, KEYS.index(key)])
    data += _arguments(key, arguments)
    if key == "words":
        sources = [sorted(ids) for ids in given]
        _write_varint(len(sources), data)
        for ids in sources:
            _write_varint(len(ids), data)
            previous = 0
            for id in ids:
                _write_varint(id - previous, data)
                previous = id
    else:
        _write_varint(len(place), data)
        for number in place:
            _write_varint(_zigzag(number), data)
    return bytes(data) + _digest(data, _CHECK)


def _stopped(key, data, at):
    """Where the page stopped, read from data at at, which must end where
    it ends."""
    if key == "words":
        sources, at = _read_varint(data, at)
        given = []
        for _ in range(sources):
            count, at = _read_varint(data, at)
            ids, previous = set(), 0
            for _ in range(count):
                step, at = _read_varint(data, at)
                previous += step
                ids.add(previous)
            given.append(frozenset(ids))
        cursor = Cursor(given=tuple(given))
    else:
        count, at = _read_varint(data, at)
        place = []
        for _ in range(count):
            number, at = _read_varint(data, at)
            place.append(_unzigzag(number))
        cursor = Cursor(place=tuple(place))
    if at != len(data):
        raise ValueError("bytes are left over")
    return cursor


def _arguments(key, arguments):
    return _digest(f"{key}\x00{arguments}".encode("utf-8"), _ARGUMENTS)


def _digest(data, size):
    return hashlib.sha256(bytes(data)).digest()[:size]


def _write_varint(number, data):
    """A whole number from 0, seven bits to a byte, the lowest first, each
    byte but the last with its high bit set."""
    while True:
        low, number = number & 0x7F, number >> 7
        if not number:
            data.append(low)
            return
        data.append(low | 0x80)


def _zigzag(number):
    """A whole number of either sign as one from 0: 0, -1, 1, -2 … as 0, 1,
    2, 3 …"""
    return number << 1 if number >= 0 else ((-number) << 1) - 1


def _unzigzag(number):
    return number >> 1 if not number & 1 else -((number + 1) >> 1)


def _read_varint(data, at):
    number = 0
    for place in range(_VARINT):
        if at >= len(data):
            raise ValueError("a number runs past the end")
        byte = data[at]
        at += 1
        number |= (byte & 0x7F) << (7 * place)
        if not byte & 0x80:
            return number, at
    raise ValueError("a number is too long")


def _as_digits(data):
    groups = []
    for start in range(0, len(data), _GROUP):
        group = data[start:start + _GROUP]
        width = _GROUP_DIGITS if len(group) == _GROUP else _WIDTHS[len(group)]
        groups.append(f"{int.from_bytes(group, 'big'):0{width}d}")
    return "".join(groups)


def _as_bytes(digits):
    whole, rest = divmod(len(digits), _GROUP_DIGITS)
    if rest and rest not in _SIZES:
        raise ValueError("the digits end in a group of no size")
    data = bytearray()
    for start in range(0, whole * _GROUP_DIGITS, _GROUP_DIGITS):
        data += _group(digits[start:start + _GROUP_DIGITS], _GROUP)
    if rest:
        data += _group(digits[whole * _GROUP_DIGITS:], _SIZES[rest])
    return bytes(data)


def _group(digits, size):
    number = int(digits)
    if number >= 256 ** size:
        raise ValueError("a group is larger than its bytes")
    return number.to_bytes(size, "big")
