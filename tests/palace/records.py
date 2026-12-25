"""Records made by hand, for the tests of what is given of them: no database
holds them, and what of one a test does not name is as it stands here. All of
it is invented."""

from datetime import datetime, timedelta, timezone

from palace.core.times import day_of
from palace.ports.db import Entity, Episode, Moment, Person, Place, Profile

ZONE = timezone(timedelta(hours=8))


def at(told):
    """A time by the clock of the tests' own zone, on 7 December 2026 where
    no day is named."""
    if " " not in told:
        told = f"2026-12-07 {told}"
    return datetime.fromisoformat(told).replace(tzinfo=ZONE)


def episode(number, text="Ines spoke.", said="12:40", *, messages=None,
            kind="said", lasting=False, by="user", tells=(None, None),
            entities=(1,), subjects=(1,), mentions=()):
    """An episode. It comes from the message of its own number, unless it is
    given others."""
    time = at(said)
    return Episode(
        1, kind, lasting, by, text, *tells,
        (number,) if messages is None else tuple(messages),
        {each: each in subjects for each in entities},
        dict.fromkeys(mentions, True), number, time, day_of(time, 4),
        {each: f"Person {each}" for each in entities})


def moment(number, what="Ines laughed.", note="At last.", kept="12:40"):
    return Moment(what, note, at(kept), None, number, 1)


def somebody(number, name=None, line="Someone.", *, role=None, others=(),
             last=None):
    """A person, and where the last episode that names them stands."""
    return Person(Entity(number, role, 1, Profile(
        name or f"Person {number}", tuple(others), line)),
        last and Place(*last))
