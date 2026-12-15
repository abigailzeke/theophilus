"""A session cut into segments, and the overlap each segment is given of
the one before.

A segment is a run of whole messages, in the order of the conversation,
whose sizes add up to at most the segment size, each run as long as it can
be. A message larger than a segment is a segment by itself, and no message
is ever split:

  sizes     4 3 5 9 2 2 20 1
  size 10   [4 3][5][9][2 2][20][1]

Each segment after the first is read with the last whole messages of the
segment before, as context only: as many as fit in the overlap size, and
at least one. A last message larger than a segment is not repeated, and
the first segment has nothing before it. The overlap says which of the
three holds, so that the prompt can say so:

  before    [5 3 2 1]   overlap 4
  repeated      [2 1]

The cut and the overlap are given the sizes, in tokens. A session's own
messages are sized as EXTRACT reads them, each rendered with its header,
at four characters a token, rounded up, and its segments are fixed when
its consolidation begins: they are carried in its tasks' inputs, as lists
of message ids. A segment's overlap is worked out when its EXTRACT is
built, from the ids of the segment before it, sized in the same way, by
the sizes of segment and overlap in force then."""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum
from typing import NamedTuple

from ..interface import Message
from ..store.port import Unit
from . import settings
from .record import Parties, parties, render_message
from .tasks import KindError


class Sized(NamedTuple):
    """A message by its id, with its size in tokens."""
    id: int
    tokens: int


class Before(Enum):
    """What a segment is given of the one before it."""
    # The first segment of its session: nothing comes before it.
    NOTHING = "nothing"
    # The last message before is larger than a segment, and is not
    # repeated.
    TOO_LONG = "too long"
    # The last whole messages before are repeated, as context only.
    REPEATED = "repeated"


@dataclass(frozen=True)
class Overlap:
    """The messages a segment is given of the one before it, by their ids
    in the order of the conversation, and which case holds. Only a
    repeated overlap names any message."""
    case: Before
    ids: tuple[int, ...] = ()


def cut(messages: Sequence[Sized], segment_tokens: int) -> list[list[int]]:
    """A session's messages, in the order of the conversation, cut into
    segments, each a list of message ids: the longest runs whose sizes add
    up to at most segment_tokens, with a message larger than that a
    segment by itself. A session with no message has no segment."""
    segments, run, total = [], [], 0
    for id, tokens in messages:
        if run and total + tokens > segment_tokens:
            segments.append(run)
            run, total = [], 0
        run.append(id)
        total += tokens
    if run:
        segments.append(run)
    return segments


def sized(messages: Sequence[Message], named: Parties) -> list[Sized]:
    """Messages, each with its size as EXTRACT reads it: rendered with its
    header, a party not yet named called by its role, at four characters
    a token, rounded up."""
    return [Sized(message.id, settings.tokens(render_message(message, named)))
            for message in messages]


def of_session(unit: Unit, session: str) -> list[list[int]]:
    """A session's own messages, in the order of the conversation, cut into
    segments of at most the segment size in force, each a list of message
    ids; none for a session with no message. Runs inside a unit the caller
    opened."""
    limit = settings.in_force(unit.settings()).segment_tokens
    return cut(sized(unit.session_messages(session), parties(unit)), limit)


def before(unit: Unit, segments: Sequence[Sequence[int]],
           number: int) -> Overlap:
    """What segment number, counted from 1, of a session's segments, each
    a list of message ids, is given of the segment before it: worked out
    now, from that segment's messages sized as the cut sizes them, by the
    sizes of segment and overlap in force. The first segment is given
    nothing. A message of the segment before that the record does not hold
    is a KindError. Runs inside a unit the caller opened."""
    if number == 1:
        return Overlap(Before.NOTHING)
    ids = segments[number - 2]
    messages = unit.messages(ids)
    if not messages or len(messages) != len(set(ids)):
        raise KindError("a message of the segment before is not in the "
                        "record")
    limits = settings.in_force(unit.settings())
    return overlap(sized(messages, parties(unit)), limits.overlap_tokens,
                   limits.segment_tokens)


def overlap(before: Sequence[Sized] | None, overlap_tokens: int,
            segment_tokens: int) -> Overlap:
    """What a segment is given of the segment before it, sized: its last
    whole messages, as many as add up to at most overlap_tokens, and at
    least one; none when its last message is larger than segment_tokens;
    and none for the first segment, whose before is None. A segment holds
    at least one message, so an empty one is a ValueError."""
    if before is None:
        return Overlap(Before.NOTHING)
    if not before:
        raise ValueError("a segment holds at least one message")
    _, last = before[-1]
    if last > segment_tokens:
        return Overlap(Before.TOO_LONG)
    taken, total = [], 0
    for id, tokens in reversed(before):
        if taken and total + tokens > overlap_tokens:
            break
        taken.append(id)
        total += tokens
    return Overlap(Before.REPEATED, tuple(reversed(taken)))
