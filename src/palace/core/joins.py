"""What decide_event is asked about: joins, each of episodes that are taken
for one thing, with the event that they would belong to, where there is one.

An event that comes to more than EVENT_EPISODES is given by its text, by every
episode that joins it and by the newest of the rest, and the prompt says how
many are left out."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import NamedTuple

from palace.core import limits
from palace.core.batches import place_of
from palace.core.lines import join_lines, size, standing_line
from palace.ports.db import Episode


class Stated(NamedTuple):
    """What an event states: its text, and the time that it tells of."""

    text: str
    told_from: str | None
    told_to: str | None


@dataclass(frozen=True)
class Join:
    """A join by its number in the prompt. stands is what its event states,
    and earlier has all of that event's episodes, None and none for an event
    that is new. joining are the episodes that join it, none of which it
    has."""

    number: int
    stands: Stated | None
    earlier: tuple[Episode, ...]
    joining: tuple[Episode, ...]

    @property
    def episodes(self) -> list[Episode]:
        """All that the event is then made of, in the order of the log."""
        return sorted((*self.earlier, *self.joining), key=place_of)

    @property
    def text(self) -> str:
        """The join as the prompt has it."""
        earlier = sorted(self.earlier, key=place_of)
        if len(earlier) + len(self.joining) > limits.EVENT_EPISODES:
            earlier = earlier[-limits.NEWEST_EPISODES:]
        return join_lines(
            self.number, self.stands and standing_line(
                self.stands.told_from, self.stands.told_to,
                self.stands.text), len(self.earlier) - len(earlier),
            sorted((*earlier, *self.joining), key=place_of))


def calls_of(joins: Sequence[Join]) -> list[tuple[Join, ...]]:
    """The joins of a batch as they are asked about, as many in each call as
    fit into JOINS tokens, in their order."""
    calls: list[tuple[Join, ...]] = []
    room = 0
    for join in joins:
        # An empty line stands between each two.
        length = sum(map(size, (*join.text.split("\n"), "")))
        if not calls or length > room:
            calls.append(())
            room = limits.JOINS
        calls[-1] += (join,)
        room -= length
    return calls
