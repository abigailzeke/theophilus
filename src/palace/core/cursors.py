"""The cursor of a page of a search: where the page after it begins.

It holds, for each kind of record, the newest ID there was at the first
page, so that nothing recorded since is given, and how many rows were given
already. Its form is the base64 of a short JSON list, behind a digest of
that list and of the search it belongs to: a cursor that was damaged, and
one given with another search, are both refused. It is no secret, and holds
nothing of what was searched for."""

import base64
import binascii
import hashlib
import json
from typing import Any

from palace.core.failures import invalid
from palace.core.ids import MOST
from palace.core.json_text import written

_DIGEST = 9

# The most characters a cursor of one kind of record takes, for the room a
# page keeps for it.
LONGEST = 100

Places = dict[str, tuple[int, int]]


def cursor_of(search: Any, places: Places) -> str:
    """The cursor of the search, a JSON value, that goes on from places:
    for each kind the newest ID, and how many rows were given."""
    held = written([[kind, *place] for kind, place in places.items()])
    return base64.urlsafe_b64encode(
        _digest(search, held) + held.encode("utf-8")).decode("ascii")


def places_of(search: Any, cursor: str) -> Places:
    """Where the cursor of this search goes on from. Raises a Failure for a
    cursor that is damaged, or of another search."""
    try:
        raw = base64.b64decode(cursor.encode("ascii"), altchars=b"-_",
                               validate=True)
        held = raw[_DIGEST:].decode("utf-8")
        if raw[:_DIGEST] == _digest(search, held):
            places = {kind: (newest, given)
                      for kind, newest, given in json.loads(held)}
            if all(type(each) is int and 0 <= each <= MOST
                   for place in places.values() for each in place):
                return places
    except (binascii.Error, ValueError, TypeError):
        pass
    raise invalid("cursor is the next of a page that search_text returned, "
                  "given back unchanged with the same words, kinds, from and "
                  "to. This one is not. Search again without it for the "
                  "first page.")


def _digest(search: Any, held: str) -> bytes:
    return hashlib.sha256(
        written([search, held]).encode("utf-8")).digest()[:_DIGEST]
