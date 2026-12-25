"""How new episodes are put together into what one call of decide is asked
about.

A batch is at most BATCH episodes, in the order of the log. The episodes of
one message, each by the first that it comes from, are in one batch, so that
nothing told at once is decided about apart, unless the message alone gives
more than a batch holds."""

from collections.abc import Iterable, Iterator, Sequence
from itertools import groupby

from palace.core import limits
from palace.ports.db import Episode, Place

Batch = tuple[Episode, ...]


def batches(own: Iterable[Episode], late: Iterable[Episode] = ()
            ) -> list[Batch]:
    """The batches of a run's new episodes, those of late first. late are
    those of messages that an earlier run had set aside, which are in no batch
    with the run's own: what was said between the two is known to the one,
    and not to the other."""
    return [*_together(late), *_together(own)]


def place_of(episode: Episode) -> Place:
    """Where an episode stands in the order of the log."""
    return Place(episode.messages[0], episode.number)


def halves(batch: Batch) -> tuple[Batch, ...]:
    """The two halves of a batch, cut between two messages at the middle one,
    or none for the episodes of one message, which are not parted."""
    messages = list(_by_message(batch))
    if len(messages) == 1:
        return ()
    middle = len(messages) // 2
    return tuple(tuple(each for message in half for each in message)
                 for half in (messages[:middle], messages[middle:]))


def _together(episodes: Iterable[Episode]) -> list[Batch]:
    held: list[Batch] = []
    for message in _by_message(sorted(episodes, key=place_of)):
        for start in range(0, len(message), limits.BATCH):
            part = message[start:start + limits.BATCH]
            if held and len(held[-1]) + len(part) <= limits.BATCH:
                held[-1] += part
            else:
                held.append(part)
    return held


def _by_message(episodes: Sequence[Episode]) -> Iterator[Batch]:
    for _, together in groupby(episodes, lambda each: each.messages[0]):
        yield tuple(together)
