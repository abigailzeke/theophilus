"""What stands of an answer of decide that was not refused. Each rule here
leaves something of it out, and the rest is kept, since what is left out is no
slip that a second attempt would mend: it is what the memory does not keep."""

from collections.abc import Iterator, Mapping, Sequence
from typing import Any

from palace.core.ids import EPISODE, number_of
from palace.ports.db import Episode

ASKED = "asked"


def standing(answer: Any, batch: Sequence[Episode],
             earlier: Sequence[Episode], held: Mapping[int, int],
             instructions: str) -> dict[str, Any]:
    """What is kept of an answer about a batch, in the form of an answer, so
    that it can be stored and read as one is. earlier are the other episodes
    that the prompt gave. held has the event of each of these that one holds:
    a join that names such an episode is a join with that event, and what
    joins it are the episodes that no event holds. answer is None where none
    could be had, and nothing then stands but the requests that wait."""
    if answer is None:
        kept = {"joins": [], "relationships": [], "moments": []}
    else:
        episodes = {each.number: each for each in (*earlier, *batch)}
        kept = {
            "joins": list(joins_that_stand(answer["joins"], episodes,
                                           held)),
            "relationships": list(_relationships(answer["relationships"],
                                                 episodes)),
            "moments": _moments(answer["moments"])}
    return {**kept, "pending": requests_that_wait(answer, batch,
                                                  instructions)}


def requests_that_wait(answer: Any, batch: Sequence[Episode],
                       instructions: str) -> list[int]:
    """The requests of a batch that no instruction holds, by the numbers of
    their episodes: of those that ask something lasting, the ones that the
    answer names. All of them wait where there is no answer to say that one is
    held, and where there are no instructions, since none can be."""
    asks = [each.number for each in batch
            if each.kind == ASKED and each.lasting]
    if answer is None or not instructions.strip():
        return asks
    return [each for each in asks if each in answer["pending"]]


def joins_that_stand(joins: Sequence[Mapping[str, Any]],
                     episodes: Mapping[int, Episode],
                     held: Mapping[int, int]) -> Iterator[dict[str, Any]]:
    """The joins that stand, each with the event it is with, or None. One of
    two events does not, nor one that adds nothing to its event, nor a new one
    of fewer than two episodes or of what one message told, nor one that has
    an episode or the event of a join before it that stands."""
    taken: set[int] = set()
    joined: set[int] = set()
    for join in joins:
        events = {held[each] for each in join["episodes"] if each in held}
        if join["event"] is not None:
            events.add(join["event"])
        joining = [each for each in dict.fromkeys(join["episodes"])
                   if each not in held]
        messages = {message for each in joining
                    for message in episodes[each].messages}
        if len(events) > 1 or not joining or \
                not events and (len(joining) < 2 or len(messages) < 2) or \
                events & joined or taken.intersection(joining):
            continue
        taken.update(joining)
        joined |= events
        yield {**join, "event": next(iter(events), None),
               "episodes": joining}


def _relationships(pairs: Sequence[Mapping[str, Any]],
                   episodes: Mapping[int, Episode]
                   ) -> Iterator[dict[str, Any]]:
    """The relationships that change, each by the episodes that change it. An
    episode that asks changes none, and any other the first that it is given
    for alone."""
    before: set[str] = set()
    for pair in pairs:
        because = [each for each in dict.fromkeys(pair["because"])
                   if each not in before and
                   episodes[number_of(EPISODE, each)].kind != ASKED]
        before.update(because)
        if because:
            yield {**pair, "because": because}


def _moments(moments: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The moments that an episode tells of, each once with all of these."""
    held: dict[int, list[int]] = {}
    for each in moments:
        held.setdefault(each["moment"], []).extend(each["episodes"])
    return [{"moment": number, "episodes": list(dict.fromkeys(told))}
            for number, told in held.items() if told]
