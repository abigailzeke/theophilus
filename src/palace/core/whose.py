"""Whose profile a thing goes to, which is an event or an episode that none
holds; and how it begins to wait for that profile to take it in.

A profile is of one person, or of two, and each thing is in one at the most.
An event stays with whom its first telling that lasts is about, so that what
puts it right reaches the profile that has it, whoever else that is about, and
whoever something of a day alone was about before. Only a decision that names
two for a telling that lasts moves it to theirs. It is said nowhere where a
thing is, and so is asked each time that it matters."""

from palace.core.standing import ASKED
from palace.ports.db import Episode, Event, Unit, Whose


def whose(unit: Unit, thing: Event | Episode) -> Whose | None:
    """Whose profile keeps this thing, or None where none does: where it does
    not last; where it is a lasting request or holds one, which goes to the
    instructions; and where it, or what of an event lasts, is about mentions
    alone.

    Where a decision said that it changes what two are to each other, or of an
    event that one that lasts of its tellings does, it is theirs, and of
    several pairs that of the one that was named first. Else it is the one's
    whom it is about, an event by its first telling that lasts; or of more,
    that of the two of them whom the memory has known longest, by their IDs.
    The two may have no relationship yet."""
    if isinstance(thing, Event):
        about, asks, episodes = thing.about, thing.asks, thing.episodes
    else:
        about = tuple(sorted(number for number, subject
                             in thing.entities.items() if subject))
        asks, episodes = thing.kind == ASKED, (thing.number,)
    if not thing.lasting or asks or not about:
        return None
    return unit.pair_named(episodes) or about[:2]


def begins_to_wait(unit: Unit, thing: Event | Episode) -> None:
    """Have a thing that was just decided on or written wait for the profile
    that it goes to, as what nobody has asked about, where it goes to one. An
    event waits in the place of its episodes, and an episode that one holds
    does not."""
    keeps = whose(unit, thing) is not None
    if isinstance(thing, Event):
        unit.wait_no_more(episodes=thing.episodes,
                          events=() if keeps else (thing.number,))
        if keeps:
            unit.begin_to_wait(events=(thing.number,))
    elif keeps and thing.event is None:
        unit.begin_to_wait(episodes=(thing.number,))
