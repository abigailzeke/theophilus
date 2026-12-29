"""What marks a profile as stale: that something which it says, it says by a
record that has changed since. It is said in the transaction of that change,
and the profile stays as it is until it is made again."""

from palace.ports.db import Source, Unit


def flag_stale(unit: Unit, event: int, version: int, by: int | str) -> None:
    """Mark each profile that rests on an event, or on an episode which this
    version of it has, as stale by this version, which was just written. by is
    the number of the run that wrote it, or the name of the command that did.
    What was refused of a profile before was refused as it was then, and is
    asked about once more with this."""
    for whose in unit.resting_on(event, version):
        unit.mark(whose, Source(event, version), by)
        unit.answer_profile(whose)
