"""How new episodes are put together into what one call of decide is asked
about.

A batch is at most BATCH episodes, in the order of the log. The episodes of
one message, each by the first that it comes from, are in one batch, so that
nothing told at once is decided about apart, unless the message alone gives
more than a batch holds."""

from collections.abc import Callable, Iterable, Iterator, Sequence
from itertools import groupby
from typing import Any

from palace.core import limits
from palace.core.episodes import place_of
from palace.ports.db import Episode

Batch = tuple[Episode, ...]


def batches(own: Iterable[Episode], late: Iterable[Episode] = (),
            begun: Callable[[Episode], Any] = lambda each: None
            ) -> list[Batch]:
    """The batches of a run's new episodes, those of late first. late are
    those of messages that an earlier run had set aside, which are in no batch
    with the run's own: what was said between the two is known to the one,
    and not to the other. begun says of which batch an episode is that was
    asked about before, or None, and what is left of one is by itself."""
    return [batch for part in (late, own)
            for _, held in groupby(sorted(part, key=place_of), begun)
            for batch in _together(held)]


def halves(batch: Batch, down_to_one: bool = False) -> tuple[Batch, ...]:
    """The two halves of a batch, cut between two messages at the middle one,
    or none for the episodes of one message, which are not parted but where
    it is cut down to one episode."""
    messages = list(_by_message(batch))
    if len(messages) == 1 and down_to_one:
        messages = [(each,) for each in batch]
    if len(messages) == 1:
        return ()
    middle = len(messages) // 2
    return tuple(tuple(each for message in half for each in message)
                 for half in (messages[:middle], messages[middle:]))


def part_of(message: Sequence[Episode], first: Episode) -> int | None:
    """Which part of the episodes of a message begins with this one, from 1,
    where they are more than a batch holds and are parted, and else None."""
    return None if len(message) <= limits.BATCH else \
        message.index(first) // limits.BATCH + 1


def _together(episodes: Iterable[Episode]) -> list[Batch]:
    held: list[Batch] = []
    for message in _by_message(episodes):
        for start in range(0, len(message), limits.BATCH):
            part = message[start:start + limits.BATCH]
            if held and len(held[-1]) + len(part) <= limits.BATCH:
                held[-1] += part
            else:
                held.append(part)
    return held


def _by_message(episodes: Iterable[Episode]) -> Iterator[Batch]:
    for _, together in groupby(episodes, lambda each: each.messages[0]):
        yield tuple(together)
