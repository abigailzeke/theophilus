"""What a run has decided about, and what is left to it; and how much the
memory has not decided about.

A run decides about the episodes that it made, and about those of the failed
runs that it finishes, a batch at a time. What came of a batch is a decision,
and a step of decide holds it whole: which batch it is of, which episodes it
was about, the model's answer, and what code kept of that. What nobody has
asked about yet is read from the steps alone, so that a run which was cut off
goes on as if it had not been, and nothing is decided about twice. Which
moments were asked about beside is no part of it: the memory says that of each
moment, whichever run it was.

A decision with an answer stands. What was refused to the end waits in the
memory, whichever run it was refused to, one that has completed among them,
and is loose until there is an answer. The memory says of each such episode
what refused it, and whether it was not taken, by which it is given beside no
other. It is asked about once more by the next run, and from then on once each
time that a run calls another provider or another model than the last that
refused it. What is asked about again comes after all that is asked about for
the first time, since it may be refused again. It is the batch that it was,
with nothing new in it, and is none of those that a run may fail by: a model
that cannot decide about it has said so already."""

from bisect import bisect_left, bisect_right
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, NamedTuple

from palace.core import limits
from palace.core.batches import Batch, batches, halves, part_of
from palace.core.episodes import place_of
from palace.core.running import due_again
from palace.ports.db import (
    At,
    Covered,
    Episode,
    Moment,
    NewStep,
    Place,
    RefusedEpisode,
    Run,
    Stored,
    Unit,
)

# The function whose steps the decisions are, and the one that writes the
# events of a decision's joins, in steps of its own.
FUNCTION = "decide"
EVENTS = "decide_event"


@dataclass(frozen=True)
class Piece:
    """Episodes that are asked about together: a batch, or a half or a quarter
    of one that was refused, or what is left of one that a run was cut off in.
    batch has the numbers of all the episodes of the whole of it, or of all of
    them that wait, by which the pieces of a batch are known for one. again is
    whether it is asked about again, since it was refused to a run before, and
    cuts how often this was cut. call is which of several batches it is that
    begin at one message, from 1, or None where there is but one."""

    episodes: Batch
    batch: tuple[int, ...]
    again: bool = False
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

    def decided(self, answer: Any, kept: Mapping[str, Any],
                not_taken: bool) -> "Decision":
        """What came of it. answer is None where every one was refused."""
        return Decision(
            self.at, self.episodes[-1].messages[0], self.batch,
            tuple(each.number for each in self.episodes), answer, kept,
            self.again, not_taken)


@dataclass(frozen=True)
class MomentsLeft:
    """The step that asks about moments alone. It has no episode to decide
    about, and so no message at which it stands."""

    at: At = At(FUNCTION)

    def holds(self, at: At) -> bool:
        return at == self.at

    def decided(self, answer: Any, kept: Mapping[str, Any]) -> "Decision":
        """What came of it. Nothing but the moments is taken of an answer."""
        return Decision(self.at, None, None, (), answer, {
            **dict.fromkeys(kept, []), "moments": kept["moments"]})


@dataclass(frozen=True)
class Decision:
    """What came of a call of decide: where it stood; the first message of the
    last of its episodes; the batch that these are, or are of, by the numbers
    of all that it has; their own numbers; the model's answer, or None where
    none could be kept; what code kept, in the form of an answer; and whether
    it was asked about again, as Piece has it. One about moments alone has no
    batch and no episode. not_taken is whether there is no answer since the
    request was not taken. It is said of the episodes where they wait, and is
    not in the step."""

    at: At
    last: int | None
    batch: tuple[int, ...] | None
    episodes: tuple[int, ...]
    answer: Any
    kept: Mapping[str, Any]
    again: bool = False
    not_taken: bool = False

    @property
    def step(self) -> NewStep:
        return NewStep(FUNCTION, self.at.message, self.last, None, None, {
            "batch": self.batch, "episodes": self.episodes,
            "answer": self.answer, "kept": self.kept, "again": self.again},
            self.at.call)


def _of(stored: Stored) -> tuple[int, Decision]:
    """A decision, and the number of the run that made it."""
    by, step, _ = stored
    held = step.answer
    # A step of before said nothing of whether it asked again.
    return by, Decision(
        At(FUNCTION, step.first, None, step.call), step.last,
        None if held["batch"] is None else tuple(held["batch"]),
        tuple(held["episodes"]), held["answer"], held["kept"],
        held.get("again", False))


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


def due(refused: Iterable[RefusedEpisode], provider: str,
        model: str | None) -> list[RefusedEpisode]:
    """Those of the episodes that wait which a run that calls this provider
    and this model asks about again."""
    return [each for each in refused
            if due_again(each.refusal, provider, model)]


def undecided(unit: Unit) -> int:
    """How many episodes the memory has not decided about, each once: those of
    the runs since the last that completed which no answer was about, and
    those that wait since they were refused, whichever run it was."""
    left = {*unit.unfinished_episodes()}
    if left:
        for stored in unit.stored(unit.last_run().number, FUNCTION):
            _, decision = _of(stored)
            if decision.answer is not None:
                left.difference_update(decision.episodes)
    return len(left.union(each.place.episode
                          for each in unit.refused_episodes()))


class ToCome(NamedTuple):
    """The episodes that are still to be decided about, as a search is told
    of them: for each run the place from which on all of its own are, and the
    numbers of those that were read late or are asked about again."""

    places: Mapping[int, Place]
    numbers: frozenset[int]


class Decided:
    """The episodes of a run, which are all that it made or that the failed
    runs before it did, in the order of the log, and what is decided of them.
    read are the steps by which the messages were read, decisions those of
    decide, and events those of decide_event, each of the same runs. refused
    are the episodes that wait, whichever run they were refused to, and beside
    has every episode of each message at which one of those stands that this
    run asks about again."""

    def __init__(self, run: Run, episodes: Sequence[Episode],
                 read: Iterable[Covered], decisions: Sequence[Stored],
                 events: Sequence[Stored],
                 refused: Sequence[RefusedEpisode] = (),
                 beside: Iterable[Episode] = ()) -> None:
        self._run = run
        self._episodes = episodes
        # Those of the messages that no run before had taken in.
        self._new = [each for each in episodes
                     if each.messages[0] > run.begins_after]
        # The message up to which the log is read by now, and by which a moment
        # was kept that is asked about.
        self.read_to = max((run.begins_after, *(each.last for each in read)))
        # What is left: what nobody has asked about, and what is asked about
        # again, by the batches that it waits of. What this run was refused
        # itself is taken out of it below.
        self._left = {each.number for each in episodes}.difference(
            each.place.episode for each in refused)
        self._again = {each.place.episode: each.batch for each in due(
            refused, run.provider, run.model)}
        self._beside = sorted(beside, key=place_of)
        # All that waits of each batch, by the first of its episodes.
        self._waits: dict[int, tuple[int, ...]] = {}
        for each in refused:
            self._waits[each.batch] = (*self._waits.get(each.batch, ()),
                                       each.place.episode)
        # The episodes that are given beside no other.
        self.not_taken = {each.place.episode for each in refused
                          if each.not_taken}
        self._standing: list[Decision] = []
        # Of each decision, by the first of its episodes, the joins that
        # decide_event was asked about; and how many calls of that began at
        # each message.
        self._asked: dict[int, set[int]] = {}
        self._calls: Counter[int] = Counter()
        # Of the batches that are asked about for the first time, and of those
        # that were refused before: all that something came of, and those of
        # which this run could keep nothing of some piece.
        self._batches: dict[bool, set[tuple[int, ...]]] = {
            False: set(), True: set()}
        self._refused: dict[bool, set[tuple[int, ...]]] = {
            False: set(), True: set()}
        # The batch that an episode is of which nobody has asked about, where
        # a run has asked about something else of that; and those of these
        # batches of which something was refused to a failed run. That is
        # counted there, and what is left of one is no batch more.
        self._batch_of: dict[int, tuple[int, ...]] = {}
        self._counted: set[tuple[int, ...]] = set()
        for by, decision in map(_of, decisions):
            for episode in decision.batch or ():
                self._batch_of[episode] = decision.batch
            if decision.answer is not None or by == run.number:
                self.add(decision)
            elif decision.batch is not None:
                self._counted.add(decision.batch)
        for _, step, _ in events:
            self.add_events(step)

    def add(self, decision: Decision) -> None:
        """Take in what came of a call, as of one that this run has just made:
        what is decided about, or was refused to this run, is not left to
        it."""
        self._left.difference_update(decision.episodes)
        for episode in decision.episodes:
            self._again.pop(episode, None)
        self._standing.append(decision)
        if decision.not_taken:
            self.not_taken.update(decision.episodes)
        elif decision.answer is not None:
            self.not_taken.difference_update(decision.episodes)
        if decision.batch is not None:
            again = decision.again or decision.batch in self._counted
            self._batches[again].add(decision.batch)
            if decision.answer is None:
                self._refused[again].add(decision.batch)

    def refused(self, left: Iterable[Piece], again: bool) -> tuple[int, int]:
        """Of how many batches this run could keep nothing of some piece, and
        of how many in all, those that are done and these, which are left: of
        those that are asked about for the first time, or of those of which
        something was refused before."""
        return len(self._refused[again]), len(self._batches[again].union(
            each.batch for each in left if again == (
                each.again or each.batch in self._counted)))

    # The episodes.

    def _parted(self) -> tuple[list[Episode], list[Episode]]:
        """What is to be decided about, in the order of the log, in two. What
        was read late is all that stands before something which is decided
        about already, or before the messages that the run begins with. The
        rest stands after all of that."""
        reached = max((Place(self._run.begins_after + 1, 0), *(
            place_of(each) for each in self._episodes
            if not self.is_left(each.number))))
        late, own = [], []
        for each in self._episodes:
            if each.number in self._left:
                (late if place_of(each) < reached else own).append(each)
        return late, own

    def left(self) -> list[Piece]:
        """What is to be decided about, a batch at a time, what was read late
        first and in batches of its own, and then what is asked about again.
        What is left of a batch that was asked about before is of that batch
        still."""
        late, own = self._parted()
        begun, again = self._batch_of, self._again
        first = [Piece(batch, begun.get(batch[0].number) or tuple(
            each.number for each in batch),
            call=_call_of(self._episodes, batch[0]))
            for batch in batches(own, late,
                                 lambda each: begun.get(each.number))]
        return first + [Piece(
            batch, self._waits[again[batch[0].number]], again=True,
            call=_call_of(self._beside, batch[0])) for batch in batches(
                [each for each in self._beside if each.number in again],
                begun=lambda each: again[each.number])]

    def is_left(self, episode: int | None) -> bool:
        return episode in self._left or episode in self._again

    def to_come(self) -> ToCome:
        late, own = self._parted()
        places: dict[int, Place] = {}
        for each in own:
            places.setdefault(each.run, place_of(each))
        return ToCome(places, frozenset({each.number for each in late}.union(
            self._again)))

    # The moments.

    def goes_with(self, moment: Moment) -> int | None:
        """The number of the episode with which a moment is asked about: of
        those that no message read late gave, the last that comes from no
        message after the one that was the newest as the moment was kept."""
        place = bisect_right(self._new, moment.last_message, key=_message)
        return self._new[place - 1].number if place else None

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


def _call_of(episodes: Sequence[Episode], first: Episode) -> int | None:
    """Which of the batches that begin at a message begins with this episode,
    where the message alone gives more than one has. The episodes are in the
    order of the log, and all that this message gave are among them."""
    begins, ends = (find(episodes, first.messages[0], key=_message)
                    for find in (bisect_left, bisect_right))
    return part_of(episodes[begins:ends], first)


def _message(episode: Episode) -> int:
    return episode.messages[0]
