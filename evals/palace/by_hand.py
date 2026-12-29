"""Records written by hand, for the cases of every set but that of extract:
what the memory would hold of a conversation, and what is new beside it. No
database holds them. The parties are those of extract's cases."""

from datetime import date, datetime, timezone

from palace.core.times import day_of
from palace.ports.db import (
    Entity,
    Episode,
    Event,
    Moment,
    Person,
    Profile,
    Relationship,
)

NADIA, ORRIN = 1, 2

# The hour at which a day starts.
START = 4

PARTIES = (Person(Entity(NADIA, "user", "Nadia", (), 1,
                         Profile("The user.")), None),
           Person(Entity(ORRIN, "agent", "Orrin", (), 1,
                         Profile("The agent.")), None))


def _at(told):
    return datetime.fromisoformat(told).replace(tzinfo=timezone.utc)


def told(number, said, text, *, kind="said", lasting=False, by="user",
         names=(NADIA,), about=None, mentions=(), what={}, tells=None,
         until=None, message=None, event=None):
    """An episode, said at a local time. It comes from a message of its own,
    unless it is given the number of one that it shares. It is about all that
    it names, unless it says whom, and is loose, unless it is given the number
    of the event that holds it. what has what its mentions are."""
    time = _at(said)
    subjects = names if about is None else about
    return Episode(
        1, kind, lasting, by, text, tells, until,
        (number + 5_000 if message is None else message,),
        {each: each in subjects for each in names},
        dict.fromkeys((*mentions, *what), True), number, time,
        day_of(time, START), dict.fromkeys(names, ""), event, what)


def event(number, days, text, *, lasting=False, tells=None, until=None,
          names=(), what={}):
    """An event, said on these days. Its episodes, which no prompt has, are
    not told. names are the numbers of the people that they name, and what has
    what each thing is that they mention."""
    return Event(text, tells, until, None, (), number, 1, lasting,
                 tuple(map(date.fromisoformat, days)),
                 dict.fromkeys(names, ""), tuple(what), what)


def person(number, name, line):
    return Person(Entity(number, None, name, (), 1, Profile(line)), None)


def relationship(first, second, line):
    return Relationship(1, first, second, line, None)


def moment(number, kept, what, note):
    return Moment(what, note, _at(kept), None, number, 1)
