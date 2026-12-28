"""What a run has decided about, and what is left to it.

A run decides about the episodes that it made, and about those of the failed
runs that it finishes, a batch at a time. What came of a batch is a decision,
and a step of decide holds it whole: which batch it is of, which episodes it
was about, which moments it settled, the model's answer, what code kept of
that, and where every answer was refused what refused it. What is left is read
from the steps alone, so that a run which was cut off goes on as if it had not
been, and nothing is decided about twice.

A decision of the run's own stands, whatever it came to. One of a failed run
stands where there was an answer to keep. What that run was refused is asked
about once more, by the run that finishes it, and from then on only by a run
that calls another provider or another model than the last that refused it.
Until one does it is left loose, as what was refused to a run that completed
is for good. A batch that is asked about again is the batch that it was, with
nothing new in it, and is none of those that a run may fail by: a model that
cannot decide about it has said so already."""

from bisect import bisect_left, bisect_right
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, NamedTuple

from palace.core import limits
from palace.core.batches import Batch, batches, halves, part_of
from palace.core.episodes import place_of
from palace.ports.db import (
    At,
    Covered,
    Episode,
    Moment,
    NewStep,
    Place,
    Run,
    Stored,
)

# The function whose steps the decisions are, and the one that writes the
# events of a decision's joins, in steps of its own.
FUNCTION = "decide"
EVENTS = "decide_event"


@dataclass(frozen=True)
class Piece:
    """Episodes that are asked about together: a batch, or a half or a quarter
    of one that was refused, or what is left of one that a run was cut off in.
    batch has the numbers of all the episodes of the whole of it, by which the
    pieces of a batch are known for one, and cuts is how often this was cut.
    call is which of several batches it is that begin at one message, from 1,
    or None where there is but one."""

    episodes: Batch
    batch: tuple[int, ...]
    cuts: int = 0
    call: int | None = None

    @property
    def at(self) -> At:
        return At(FUNCTION, self.episodes[0].messages[0], None, self.call)

    def holds(self, at: At) -> bool:
        first = self.episodes[0].messages[0]
        return at.function == FUNCTION and \
            at.message in {each.messages[0] for each in self.episodes} and \
            at.call == (self.call if at.message == first else None)

    def halves(self) -> tuple["Piece", ...]:
        """The two halves that are asked about in its place once it is
        refused, or none where it is not to be cut again."""
        if self.cuts == limits.CUTS:
            return ()
        return tuple(replace(self, episodes=half, cuts=self.cuts + 1,
                             call=self.call if place == 0 else None)
                     for place, half in enumerate(halves(self.episodes)))

    def decided(self, run: Run, moments: Iterable[Moment], answer: Any,
                kept: Mapping[str, Any]) -> "Decision":
        """What came of it in this run, with these moments beside it. answer
        is None where every one was refused."""
        return Decision(
            self.at, self.episodes[-1].messages[0], self.batch,
            tuple(each.number for each in self.episodes),
            tuple((each.number, each.version) for each in moments), answer,
            kept, _called(run) if answer is None else None)


@dataclass(frozen=True)
class MomentsLeft:
    """The step that asks about moments alone. It has no episode to decide
    about, and so no message at which it stands."""

    at: At = At(FUNCTION)

    def holds(self, at: At) -> bool:
        return at == self.at

    def decided(self, moments: Iterable[Moment], answer: Any,
                kept: Mapping[str, Any]) -> "Decision":
        """What came of it. Nothing but the moments is taken of an answer."""
        return Decision(
            self.at, None, None, (),
            tuple((each.number, each.version) for each in moments), answer,
            {**dict.fromkeys(kept, []), "moments": kept["moments"]})


@dataclass(frozen=True)
class Decision:
    """What came of a call of decide: where it stood; the first message of the
    last of its episodes; the batch that these are, or are of, by the numbers
    of all that it has; their own numbers; the moments that it was given and
    settled, each by its number and its version; the model's answer, or None
    where none could be kept; what code kept, in the form of an answer; and of
    a batch with no answer the provider and the model that refused it, as a
    run has them, or None where that is not known. One about moments alone has
    no batch and no episode."""

    at: At
    last: int | None
    batch: tuple[int, ...] | None
    episodes: tuple[int, ...]
    moments: tuple[tuple[int, int], ...]
    answer: Any
    kept: Mapping[str, Any]
    refused_by: tuple[str, str | None] | None = None

    @property
    def step(self) -> NewStep:
        return NewStep(FUNCTION, self.at.message, self.last, None, None, {
            "batch": self.batch, "episodes": self.episodes,
            "moments": self.moments, "answer": self.answer,
            "kept": self.kept, "refused_by": self.refused_by}, self.at.call)


def moments_of(run: int, decisions: Iterable[Stored]
               ) -> set[tuple[int, int]]:
    """The moments that a run settled, each by its number and its version.
    decisions are its own, and those of the failed runs that it finished."""
    return {moment for by, decision in map(_of, decisions)
            if _stands(run, by, decision) for moment in decision.moments}


def _stands(run: int, by: int, decision: Decision) -> bool:
    """Whether what a run decided stands for this one, which it is itself or
    which finishes it."""
    return by == run or decision.answer is not None


def _called(run: Run) -> tuple[str, str | None]:
    """What a run calls, by which one that calls another is known."""
    return run.provider, run.model


def _of(stored: Stored) -> tuple[int, Decision]:
    """A decision, and the number of the run that made it."""
    by, step = stored
    held = step.answer
    # A step of before said nothing of what refused it.
    refused_by = held.get("refused_by")
    return by, Decision(
        At(FUNCTION, step.first, None, step.call), step.last,
        None if held["batch"] is None else tuple(held["batch"]),
        tuple(held["episodes"]), tuple(map(tuple, held["moments"])),
        held["answer"], held["kept"], refused_by and tuple(refused_by))


@dataclass(frozen=True)
class EventCall:
    """A step of decide_event: it asks about joins of one decision, by their
    numbers, which are their places in it from 1. episode is the first that
    the decision was about, and message the one that it stands at. call is
    which of the calls it is that begin at that message, from 1."""

    message: int
    last: int
    episode: int
    call: int
    joins: tuple[int, ...]

    @property
    def at(self) -> At:
        return At(EVENTS, self.message, None, self.call)

    def holds(self, at: At) -> bool:
        return at == self.at

    def answered(self, answer: Any) -> NewStep:
        """The step, with the model's answer, or None where every one was
        refused."""
        return NewStep(EVENTS, self.message, self.last, None, None, {
            "episode": self.episode, "joins": self.joins, "answer": answer},
            self.call)


class ToCome(NamedTuple):
    """The episodes that are still to be decided about, as a search is told
    of them: for each run the place from which on all of its own are, and the
    numbers of those that were read late."""

    places: Mapping[int, Place]
    late: frozenset[int]


class Decided:
    """The episodes of a run, which are all that it made or that the failed
    runs before it did, in the order of the log, and what is decided of them.
    read are the steps by which the messages were read, decisions those of
    decide, and events those of decide_event, each of the same runs. moments
    are those that were settled by the runs which completed at the message
    that this one begins after."""

    def __init__(self, run: Run, episodes: Sequence[Episode],
                 read: Iterable[Covered], decisions: Sequence[Stored],
                 events: Iterable[Stored],
                 moments: Iterable[tuple[int, int]]) -> None:
        self._run = run
        self._episodes = episodes
        # Those of the messages that no run before had taken in.
        self._new = [each for each in episodes
                     if each.messages[0] > run.begins_after]
        self._read_to = max((run.begins_after, *(each.last for each in read)))
        self._left = {each.number for each in episodes}
        self._moments = set(moments)
        self._standing: list[Decision] = []
        # Of each decision, by the first of its episodes, the joins that
        # decide_event was asked about; and how many calls of that began at
        # each message.
        self._asked: dict[int, set[int]] = {}
        self._calls: Counter[int] = Counter()
        # The batches of which something was refused to a failed run. Of all
        # others those that anything stands of, and those of them of which
        # this run could keep nothing of some piece.
        self._again: set[tuple[int, ...]] = set()
        self._batches: set[tuple[int, ...]] = set()
        self.refused: set[tuple[int, ...]] = set()
        # The batch that an episode is of, where any run has asked about it.
        self._batch_of: dict[int, tuple[int, ...]] = {}
        # The requests that were left to wait, by their episodes, also by a
        # decision that does not stand.
        self.waiting: set[int] = set()
        self._take_in([*map(_of, decisions)])
        for _, step in events:
            self.add_events(step)

    def _take_in(self, decisions: Sequence[tuple[int, Decision]]) -> None:
        """Take in what is stored: what stands, and what was refused to the
        failed runs, of which only that is left which is to be asked about
        again."""
        refused = [each for each in decisions
                   if not _stands(self._run.number, *each)]
        self._again = {decision.batch for _, decision in refused}
        # By which runs an episode was refused, and to what each called.
        by: dict[int, dict[int, tuple[str, str | None] | None]] = {}
        for run, decision in refused:
            self.waiting.update(decision.kept["pending"])
            for episode in decision.episodes:
                by.setdefault(episode, {})[run] = decision.refused_by
        self._left -= {
            episode for episode, runs in by.items() if len(runs) > 1 and
            [*runs.values()][-1] == _called(self._run)}
        for run, decision in decisions:
            for episode in decision.batch or ():
                self._batch_of[episode] = decision.batch
            if _stands(self._run.number, run, decision):
                self.add(decision)

    def add(self, decision: Decision) -> None:
        """Take in a decision that stands, as one that this run has just
        stored does."""
        self.waiting.update(decision.kept["pending"])
        self._left.difference_update(decision.episodes)
        self._moments.update(decision.moments)
        self._standing.append(decision)
        if decision.batch is not None and decision.batch not in self._again:
            self._batches.add(decision.batch)
            if decision.answer is None:
                self.refused.add(decision.batch)

    def count_with(self, left: Iterable[Piece]) -> int:
        """How many batches a run has by which it may fail, those that are
        done and these, which are left. One that a failed run was refused is
        none of them."""
        return len((self._batches | {each.batch for each in left})
                   - self._again)

    # The episodes.

    def _parted(self) -> tuple[list[Episode], list[Episode]]:
        """What is to be decided about, in the order of the log, in two. What
        was read late is all that stands before something which is decided
        about already, or before the messages that the run begins with. The
        rest stands after all of that."""
        reached = max((Place(self._run.begins_after + 1, 0), *(
            place_of(each) for each in self._episodes
            if each.number not in self._left)))
        late, own = [], []
        for each in self._episodes:
            if each.number in self._left:
                (late if place_of(each) < reached else own).append(each)
        return late, own

    def left(self) -> list[Piece]:
        """What is to be decided about, a batch at a time, what was read late
        first and in batches of its own. What is left of a batch that was
        asked about before is of that batch still."""
        late, own = self._parted()
        begun = self._batch_of
        return [Piece(batch, begun.get(batch[0].number) or tuple(
            each.number for each in batch), call=self._call_of(batch[0]))
            for batch in batches(own, late,
                                 lambda each: begun.get(each.number))]

    def _call_of(self, first: Episode) -> int | None:
        """Which of the batches that begin at a message begins with this
        episode, where the message alone gives more than one has."""
        begins, ends = (find(self._episodes, first.messages[0], key=_message)
                        for find in (bisect_left, bisect_right))
        return part_of(self._episodes[begins:ends], first)

    def is_left(self, episode: int | None) -> bool:
        return episode in self._left

    def to_come(self) -> ToCome:
        late, own = self._parted()
        places: dict[int, Place] = {}
        for each in own:
            places.setdefault(each.run, place_of(each))
        return ToCome(places, frozenset(each.number for each in late))

    # The moments.

    @property
    def span(self) -> tuple[int, int]:
        """The messages by which the run's moments are asked for, those that
        follow the first up to the second. One that was kept when the newest
        message was the last that completed runs had taken in may have been
        kept since these, and is then this one's."""
        return self._run.begins_after - 1, self._read_to

    def is_open(self, moment: Moment) -> bool:
        """Whether nobody has said yet which episodes a moment belongs to."""
        return not moment.episodes and \
            (moment.number, moment.version) not in self._moments

    def goes_with(self, moment: Moment) -> int | None:
        """The number of the episode with which a moment is asked about: of
        those that no message read late gave, the last that comes from no
        message after the one that was the newest as the moment was kept."""
        place = _after(self._new, moment)
        return self._new[place - 1].number if place else None

    def first_after(self, moment: Moment) -> int | None:
        """The number of the first episode there is that comes from a message
        after that one."""
        place = _after(self._episodes, moment)
        return self._episodes[place].number \
            if place < len(self._episodes) else None

    # The joins.

    def add_events(self, step: NewStep) -> None:
        """Take in a step of decide_event that is stored."""
        self._asked.setdefault(step.answer["episode"], set()).update(
            step.answer["joins"])
        self._calls[step.first] += 1

    def unwritten(self) -> list[Decision]:
        """The decisions with a join that decide_event is still to be asked
        about, as where a run was cut off between the two."""
        return [each for each in self._standing if self.joins_left(each)]

    def joins_left(self, decision: Decision) -> dict[int, dict[str, Any]]:
        """Those joins of a decision, by their numbers in it."""
        asked = self._asked.get(next(iter(decision.episodes), None), ())
        return {number: join for number, join
                in enumerate(decision.kept["joins"], 1)
                if number not in asked}

    def next_call(self, decision: Decision, joins: Iterable[int]
                  ) -> EventCall:
        """The step that asks about these of its joins now."""
        message = decision.at.message
        return EventCall(message, decision.last, decision.episodes[0],
                         self._calls[message] + 1, tuple(joins))


def _after(episodes: Sequence[Episode], moment: Moment) -> int:
    """How many of these stand no later than where a moment was kept."""
    return bisect_right(episodes, moment.last_message, key=_message)


def _message(episode: Episode) -> int:
    return episode.messages[0]
