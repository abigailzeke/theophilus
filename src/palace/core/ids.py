"""The ID of a record: its kind and its number, such as message:345. The
instructions are one record, and have their name alone."""

import re

_ID = re.compile(r"([a-z]+):([1-9][0-9]*)")

MESSAGE = "message"
MOMENT = "moment"
ENTITY = "entity"
RELATIONSHIP = "relationship"
EPISODE = "episode"
EVENT = "event"

INSTRUCTIONS = "instructions"

# The largest number a record can have, which is the largest the database
# stores.
MOST = 2 ** 63 - 1


def shown_id(kind: str, number: int) -> str:
    return f"{kind}:{number}"


def number_of(kind: str, text: str) -> int | None:
    """The number of the record of this kind that a text names, or None
    when it names none of this kind. One past MOST is 0, which no record
    has."""
    found = _ID.fullmatch(text)
    if found is None or found[1] != kind:
        return None
    digits = found[2]
    number = int(digits) if len(digits) <= len(str(MOST)) else MOST + 1
    return number if number <= MOST else 0
