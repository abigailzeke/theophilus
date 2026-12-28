"""How the messages of a run are cut into what one call of extract is given,
which of them could not be read, what has been read by now, and how much is
not.

A segment is whole messages that follow each other, each of whose texts is
counted alone, or one part of a message that is longer than a segment. A part
is a segment by itself. It ends at the end of a line where there is one in its
last quarter, else after a word there, else where it is full, so that the
parts put together are the message. By which size a message was cut is kept
with whatever is stored of its parts, and it is cut by that size from then on:
the third part is then the same words, whatever a segment may hold later."""

from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, replace

from palace.core import limits
from palace.core.limits import tokens
from palace.core.lines import message_line, size
from palace.core.running import due_again
from palace.ports.db import Aside, At, Covered, Message, Run, Unit

# The function whose steps the segments are.
FUNCTION = "extract"


@dataclass(frozen=True)
class Segment:
    """The messages from first to last, by their numbers, or for a part the
    one message, with the number of the part and the size, in tokens, that it
    is cut by. attempts is how often its answer is asked for. waits is whether
    a run before set it aside, and again what is said of it, where that run
    has completed. late is the number of the last step about it, where the
    call of that came to no answer, or 0: so by their late what is not late
    comes first, and then what was tried longest ago."""

    first: int
    last: int
    part: int | None = None
    cut_by: int | None = None
    attempts: int = limits.ATTEMPTS
    waits: bool = False
    again: Aside | None = None
    late: int = 0

    @property
    def at(self) -> At:
        return At(FUNCTION, self.first, self.part)

    def holds(self, at: At) -> bool:
        """Whether this is where a run was, or has that in it."""
        return at.function == FUNCTION and \
            self.first <= at.message <= self.last and self.part == at.part

    def halves(self) -> tuple["Segment", ...]:
        """The two halves of a segment, each tried once, or none for one
        message, which is not divided."""
        if self.first == self.last:
            return ()
        middle = self.first + (self.last - self.first + 1) // 2
        return (replace(self, last=middle - 1, attempts=1),
                replace(self, first=middle, attempts=1))


def parts_of(text: str, cut_by: int) -> list[str]:
    """The parts of a text, each of at most so many tokens."""
    parts, start, most = [], 0, cut_by * limits.TOKEN
    while len(text) - start > most:
        end = start + most
        late = text[end - most // 4:end]
        for ends in ("\n", " "):
            if (found := late.rfind(ends)) >= 0:
                end += found + 1 - len(late)
                break
        parts.append(text[start:end])
        start = end
    return [*parts, text[start:]]


class Read:
    """What of a run's own messages is not to be read by it any more, by what
    it and the failed runs that it finishes have stored."""

    def __init__(self, run: int, begins_after: int,
                 stored: Iterable[Covered]) -> None:
        self._whole: set[int] = set()
        # Of each message that is read in parts, by what it is cut, and the
        # parts that are done.
        self._cut_by: dict[int, int] = {}
        self._parts: dict[int, set[int]] = {}
        left: dict[tuple[int, int | None], Segment] = {}
        for each in stored:
            if each.last <= begins_after:
                continue
            key = each.first, each.part
            if each.part is not None:
                self._cut_by[each.first] = each.cut_by
                self._parts.setdefault(each.first, set()).add(each.part)
            else:
                self._whole.update(range(each.first, each.last + 1))
            # One that a failed run set aside is read again, and by the run
            # that takes it up, once.
            if each.read or each.run == run:
                left.pop(key, None)
            else:
                left[key] = Segment(each.first, each.last, each.part,
                                    each.cut_by, waits=True,
                                    late=each.number if each.late else 0)
        self.again = [left[key] for key in sorted(
            left, key=lambda key: (key[0], key[1] or 0))]

    def rest(self, messages: Iterable[Message],
             most: int) -> Iterator[Segment]:
        """The segments of the messages that are not read, each of at most
        so many tokens."""
        begun: Segment | None = None
        texts = stands = 0
        for message in messages:
            number, text = message.number, tokens(message.text)
            cut_by = self._cut_by.get(number, most)
            whole = number in self._whole
            in_parts = not whole and (number in self._cut_by or text > most)
            stand = 0 if whole or in_parts else size(message_line(message))
            if begun and (whole or in_parts or texts + text > most or
                          stands + stand > limits.SEGMENT_AS_IT_STANDS):
                yield begun
                begun = None
            if in_parts:
                for part in range(1, len(parts_of(message.text, cut_by)) + 1):
                    if part not in self._parts.get(number, ()):
                        yield Segment(number, number, part, cut_by)
            elif begun:
                begun = replace(begun, last=number)
                texts, stands = texts + text, stands + stand
            elif not whole:
                begun = Segment(number, number)
                texts, stands = text, stand
        if begun:
            yield begun


def set_aside(unit: Unit, run: Run) -> int:
    """How many messages of its own a run could not read, by what it has
    stored: one that is read in parts counts once, and one that a run before
    it had set aside, and that it tried again, is none of its own."""
    return len({each.first for each in unit.covered(run.number, FUNCTION)
                if each.run == run.number and not each.read and
                each.first > run.begins_after})


def unread(unit: Unit) -> int:
    """How many messages the memory has not read, each once: what no run has
    taken in, up to the newest of the log; what the last run has still to
    read, or had as it failed; and what is set aside. One that is read in
    parts is not read until every part of it is. None is counted that stands
    before where the first run was told to begin."""
    begins, last, done = unit.consolidated() or 0, unit.last_run(), {}
    if last is not None:
        begins = max(begins, last.begins_after)
        # What was set aside may be read since, by the last step about it.
        done = {(each.first, each.part): each
                for each in unit.covered(last.number, FUNCTION)
                if each.last > begins}
    read, parts = set(), Counter()
    for each in done.values():
        if each.read and each.part is None:
            read.update(range(max(each.first, begins + 1), each.last + 1))
        elif each.read:
            parts[each.first, each.cut_by] += 1
    read.update(number for (number, cut_by), count in parts.items()
                if count == len(parts_of(unit.message(number).text, cut_by)))
    return unit.newest_message() - begins - len(read) + len(
        {each.message for each in unit.left_aside()})


def all_read(unit: Unit, since: int, before: int) -> bool:
    """Whether nothing more can come of any message from the one of the number
    since on and before the other, since each has been read: by a run that has
    completed, by the one that works or a failed one that it finishes, or by
    the step that this is at. One that is read in parts may have a part to
    come, as long as no run that read it has completed."""
    if any(since <= each.message < before for each in unit.left_aside()):
        return False
    run = unit.last_run()
    if run.at is not None:
        before = min(before, run.at.message)
    # A completed run left no other of those that it took in.
    left = {*range(max(since, (unit.consolidated() or 0) + 1), before)}
    for each in unit.covered(run.number, FUNCTION) if left else ():
        if each.read and each.part is None:
            left.difference_update(range(each.first, each.last + 1))
    return not left


def tried_again(aside: Sequence[Aside], provider: str, model: str | None,
                stored: Iterable[Covered] = ()) -> list[Segment]:
    """The messages that completed runs set aside, and that a run with this
    provider and this model tries again: each at every run until the model has
    answered about it, once more at the run after that, and then once each
    time that what it is tried with is another. stored is what that run has
    stored already, for one that goes on, since none is tried twice in one."""
    tried = {(each.first, each.part) for each in stored}
    return [Segment(each.message, each.message, each.part, each.cut_by, 1,
                    True, each, each.tried if each.late else 0)
            for each in aside
            if (each.message, each.part) not in tried and (
                each.late or due_again(each, provider, model))]
