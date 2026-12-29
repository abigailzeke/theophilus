"""The cursor of a page of a search or of a list: where the page after it
begins.

It holds, for each kind of record, the newest ID there was at the first
page, so that nothing recorded since is given, and how many rows were given
already. In a list of one record's versions the newest of them stands for
the ID, and in that of an event's episodes the version that they are of. In a
list by the order of the log, of episodes, of what happened or of requests,
where one written between two pages may belong among those that were given, the
ID of the last that was given stands for how many were, or of an event that of
the episode at which it stands. That of a person's relationships has the
newest episode too, since they are in the order of the last that names both.
Its form is the base64 of a short JSON list, behind a digest of that list and
of what was asked: a cursor that was damaged, and one given with another
search or to another tool, are both refused. The digest is a check against
damage and no protection, since anyone can work it out, so what the cursor
holds is checked too. It holds nothing of what was searched for."""

import base64
import binascii
import hashlib
import json
from collections.abc import Collection
from typing import Any

from palace.core.failures import invalid
from palace.core.ids import MOST
from palace.core.json_text import written

_DIGEST = 9

Places = dict[str, tuple[int, int]]


def longest(kinds: Collection[str]) -> int:
    """The most characters a cursor of these kinds of record takes, for the
    room a page keeps for it."""
    return len(cursor_of(None, dict.fromkeys(kinds, (MOST, MOST))))


def cursor_of(search: Any, places: Places) -> str:
    """The cursor that goes on from places: for each kind the newest ID, and
    how many rows were given. search is what was asked, a JSON value that no
    other tool has."""
    held = written([[kind, *place] for kind, place in places.items()])
    return base64.urlsafe_b64encode(
        _digest(search, held) + held.encode("utf-8")).decode("ascii")


def places_of(search: Any, kinds: Collection[str], cursor: str) -> Places:
    """Where the cursor of this search, of these kinds of record, goes on
    from. Raises a Failure for a cursor that is damaged, or of another
    search."""
    try:
        raw = base64.b64decode(cursor.encode("ascii"), altchars=b"-_",
                               validate=True)
        held = raw[_DIGEST:].decode("utf-8")
        if raw[:_DIGEST] == _digest(search, held):
            places = {kind: (newest, given)
                      for kind, newest, given in json.loads(held)}
            if places.keys() == set(kinds) and all(
                    type(each) is int and 0 <= each <= MOST
                    for place in places.values() for each in place):
                return places
    except (binascii.Error, ValueError, TypeError):
        pass
    raise invalid("cursor is the next of a page that this tool returned, "
                  "given back unchanged and with the other arguments as they "
                  "were. This one is not. Leave it out for the first page.")


def _digest(search: Any, held: str) -> bytes:
    return hashlib.sha256(
        written([search, held]).encode("utf-8")).digest()[:_DIGEST]
