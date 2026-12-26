"""What a model may answer extract, decide and decide_event with: the schema
of each, which the provider is given and which holds here again, and what no
schema can say, each thing that is wrong with a sentence for the model.

What it wrote is refused here for whatever the database would refuse it for,
so that a slip of the model's is asked for again and is never a fault of the
service's."""

import unicodedata
from collections import Counter
from collections.abc import Collection, Iterator, Mapping, Sequence
from datetime import datetime
from typing import Any, NamedTuple

from palace.core import limits
from palace.core.ids import EPISODE, number_of, shown_id
from palace.core.lines import entity_line
from palace.core.quoting import on_one_line
from palace.core.reasons import Reason
from palace.core.schemas import faults
from palace.core.times import as_told, is_told
from palace.ports.db import Message, Person
from palace.ports.names import alike


def _record(**properties: Any) -> dict[str, Any]:
    return {"type": "object", "properties": properties,
            "required": list(properties), "additionalProperties": False}


def _each(item: dict[str, Any]) -> dict[str, Any]:
    return {"type": "array", "items": item}


_TEXT = {"type": "string"}
_NUMBER = {"type": "integer"}
_TIME = {"type": ["string", "null"]}

# Every field is required and no other is allowed, and nothing more is said,
# since a provider that holds a model to its schema takes no more.
EXTRACT = _record(
    new_entities=_each(_record(name=_TEXT, other_names=_each(_TEXT),
                               line=_TEXT)),
    episodes=_each(_record(
        text=_TEXT, other_phrasings=_each(_TEXT),
        kind={"type": "string", "enum": ["happened", "said", "asked"]},
        lasting={"type": "boolean"},
        said_by={"type": "string", "enum": ["user", "agent"]},
        **{"from": _TIME}, to=_TIME, entities=_each(_NUMBER),
        new_entities=_each(_TEXT), mentions=_each(_TEXT),
        things=_each(_record(name=_TEXT, what=_TEXT)),
        subjects=_each(_NUMBER), named_subjects=_each(_TEXT),
        messages=_each(_NUMBER))))

DECIDE = _record(
    joins=_each(_record(event={"type": ["integer", "null"]},
                        episodes=_each(_NUMBER))),
    relationships=_each(_record(first=_NUMBER, second=_NUMBER,
                                because=_each(_TEXT))),
    moments=_each(_record(moment=_NUMBER, episodes=_each(_NUMBER))),
    pending=_each(_NUMBER))

DECIDE_EVENT = _record(events=_each(_record(
    join=_NUMBER, one_thing={"type": "boolean"},
    text={"type": ["string", "null"]}, **{"from": _TIME}, to=_TIME)))


# How much of an episode's text says which it is, and how many of the numbers
# of a join.
_WHICH = 60
_FEW = 5


def wrong_with(answer: Any, messages: Sequence[Message],
               numbers: Collection[int], people: Sequence[Person],
               start_hour: int) -> list[Reason]:
    """All that is wrong with an answer about these messages, none for one
    that can be stored. numbers are the people whose lines the prompt gave,
    and people all that the memory knows."""
    if slips := _of_its_form(answer, EXTRACT):
        return slips
    new = {alike(each["name"]) for each in answer["new_entities"]}
    given = {message.number: message for message in messages}
    named = {alike(name) for episode in answer["episodes"]
             for name in episode["new_entities"]}
    return [*_of_the_people(answer["new_entities"], named, people),
            *(Reason(f"{_which(place, episode)} {each}")
              for place, episode in enumerate(answer["episodes"], 1)
              for each in _of_an_episode(episode, given, numbers, new,
                                         start_hour))]


class Numbers(NamedTuple):
    """What a prompt of decide gave, by the numbers that an answer may take
    from it: the new episodes; the earlier ones, of the day and loose; the
    events, those that hold an episode of the day among them; the people; and
    the moments."""

    new: Collection[int]
    earlier: Collection[int]
    events: Collection[int]
    people: Collection[int]
    moments: Collection[int]


def wrong_with_decision(answer: Any, given: Numbers) -> list[Reason]:
    """All that is wrong with an answer of decide, none for one of which what
    stands can be kept."""
    return _of_its_form(answer, DECIDE) or [Reason(each) for each in (
        *_of_the_joins(answer["joins"], given),
        *_of_the_relationships(answer["relationships"], given),
        *_of_the_moments(answer["moments"], given),
        *(f"The pending request {number} is no episode of <episodes>."
          for number in answer["pending"] if number not in given.new))]


def wrong_with_events(answer: Any, asked: Mapping[int, datetime],
                      start_hour: int) -> list[Reason]:
    """All that is wrong with an answer of decide_event, none for one that
    can be stored. asked has the number of each join that it was asked about,
    with when the first of that join's episodes was said."""
    if slips := _of_its_form(answer, DECIDE_EVENT):
        return slips
    count = Counter(each["join"] for each in answer["events"])
    wrong = [f"Join {number} is not answered." for number in asked
             if number not in count]
    for number, times in count.items():
        if number not in asked:
            wrong.append(f"There is no join {number} in <joins>.")
        elif times > 1:
            wrong.append(f"Join {number} is answered {times} times. Answer "
                         f"each once.")
    for each in answer["events"]:
        if each["one_thing"] and each["join"] in asked:
            wrong += (f"The event of join {each['join']} {slip}"
                      for slip in _of_an_event(each, asked[each["join"]],
                                               start_hour))
    return list(map(Reason, wrong))


def _of_its_form(answer: Any, schema: Mapping[str, Any]) -> list[Reason]:
    return [Reason(on_one_line(each))
            for each in faults(answer, schema, "The answer")]


def _of_the_joins(joins: Sequence[Mapping[str, Any]], given: Numbers
                  ) -> Iterator[str]:
    for place, join in enumerate(joins, 1):
        which = f"Join {place} {_listed(join['episodes'])}"
        event = join["event"]
        if event is not None and event not in given.events:
            yield (f"{which} names the event {event}, which is neither in "
                   f"<earlier_events> nor in <same_day>.")
        for number in join["episodes"]:
            if number not in given.new and number not in given.earlier:
                yield (f"{which} names the episode {number}, which is in "
                       f"none of <episodes>, <same_day> and "
                       f"<earlier_episodes>.")


def _of_the_relationships(pairs: Sequence[Mapping[str, Any]], given: Numbers
                          ) -> Iterator[str]:
    for place, pair in enumerate(pairs, 1):
        ends = pair["first"], pair["second"]
        which = f"Relationship {place} {_listed(ends)}"
        for number in dict.fromkeys(ends):
            if number not in given.people:
                yield (f"{which} names the person {number}, who is not in "
                       f"<entities>.")
        if ends[0] == ends[1]:
            yield (f"{which} is of one person, and a relationship is between "
                   f"two.")
        if not pair["because"]:
            yield (f"{which} has no because. It names at least one new "
                   f"episode, by which it changes.")
        for source in pair["because"]:
            if number_of(EPISODE, source) not in given.new:
                yield (f"{which} has the because {_shown(source)}, which is "
                       f"the ID of no episode of <episodes>, written as in "
                       f"{shown_id(EPISODE, 31)}.")


def _of_the_moments(moments: Sequence[Mapping[str, Any]], given: Numbers
                    ) -> Iterator[str]:
    for each in moments:
        which = f"The moment {each['moment']}"
        if each["moment"] not in given.moments:
            yield f"{which} is not in <moments>."
        for number in each["episodes"]:
            if number not in given.new:
                yield (f"{which} names the episode {number}, which is not in "
                       f"<episodes>.")


def _of_an_event(event: Mapping[str, Any], said: datetime, start_hour: int
                 ) -> Iterator[str]:
    if slip := _not_a_line(event["text"] or "", limits.EVENT):
        yield f"has a text that {slip}."
    yield from _of_its_time(event, said, start_hour)


def _of_the_people(new: Sequence[Mapping[str, Any]], named: Collection[str],
                   people: Sequence[Person]) -> Iterator[Reason]:
    """What is wrong with the new entities. Two may share a name where one is
    a party, which is named by its messages alone."""
    held = {alike(name): each.entity for each in reversed(people)
            if each.entity.role is None for name in (
                *each.entity.profile.other_names, each.entity.profile.name)}
    before: set[str] = set()
    for place, person in enumerate(new, 1):
        name = person["name"]
        which = f"New entity {place}, {_shown(name)},"
        for each, what in ((name, "a name"), *(
                (other, "another name") for other in person["other_names"])):
            if slip := _not_a_line(each, limits.NAME):
                yield Reason(f"{which} has {what} that {slip}.")
        if slip := _not_a_line(person["line"], limits.LINE):
            yield Reason(f"{which} has a line that {slip}.")
        if there := held.get(alike(name)):
            yield Reason(
                f"{which} has the name of one that is known already: "
                f"{entity_line(there.number, there.profile)} Give it by its "
                f"number in entities, or, where it is somebody else, give a "
                f"fuller name.", there.number)
        if alike(name) in before:
            yield Reason(f"{which} is given twice.")
        before.add(alike(name))
        if alike(name) not in named:
            yield Reason(f"{which} is named by no episode.")


def _of_an_episode(episode: Mapping[str, Any],
                   given: Mapping[int, Message], numbers: Collection[int],
                   new: Collection[str], start_hour: int) -> Iterator[str]:
    if slip := _not_a_line(episode["text"], limits.EPISODE):
        yield f"has a text that {slip}."
    for number in episode["entities"]:
        if number not in numbers:
            yield f"names the entity {number}, which is not in <entities>."
    names = {alike(name): name for name in episode["new_entities"]}
    for each, name in names.items():
        if each not in new:
            yield (f"names {_shown(name)} in its new_entities, which is not "
                   f"among the new_entities of the answer.")
    mentions = {alike(name): name for name in episode["mentions"]}
    for each, name in mentions.items():
        if slip := _not_a_line(name, limits.NAME):
            yield f"has a mention, {_shown(name)}, that {slip}."
        if each in names:
            yield (f"has {_shown(name)} both as a new entity and as a "
                   f"mention. It is one of the two.")
    said: set[str] = set()
    for each in episode["things"]:
        name = each["name"]
        if alike(name) not in mentions:
            yield (f"has {_shown(name)} in its things, which is not among its "
                   f"mentions.")
        if alike(name) in said:
            yield (f"has {_shown(name)} in its things twice. Say once what it "
                   f"is.")
        said.add(alike(name))
        if slip := _not_a_line(each["what"], limits.WHAT):
            yield f"has in its things, for {_shown(name)}, a what that {slip}."
    count = len({*episode["entities"]}) + len(names) + len(mentions)
    if count > limits.NAMES:
        yield (f"names {count} people and mentions, and may name "
               f"{limits.NAMES} at most. Keep the {limits.NAMES} that it is "
               f"most about, in its entities, new_entities and mentions, and "
               f"leave the others in its text alone.")
    for number in episode["subjects"]:
        if number not in episode["entities"]:
            yield f"has the subject {number}, which is not in its entities."
    for name in episode["named_subjects"]:
        if alike(name) not in names and alike(name) not in mentions:
            yield (f"has the subject {_shown(name)}, which is neither in its "
                   f"new_entities nor in its mentions.")
    if not episode["subjects"] and not episode["named_subjects"]:
        yield "has no subject. It is about at least one of those it names."
    yield from _of_its_messages(episode, given, start_hour)


def _of_its_messages(episode: Mapping[str, Any],
                     given: Mapping[int, Message], start_hour: int
                     ) -> Iterator[str]:
    """What is wrong with the messages that an episode comes from, and with
    the time that it tells of, which is held against that of the first."""
    if not episode["messages"]:
        yield "comes from no message."
    for number in episode["messages"]:
        if number not in given:
            yield f"comes from message {number}, which is not in <messages>."
    of = [given[number] for number in sorted(episode["messages"])
          if number in given]
    yield from _of_its_time(episode, of[0].time if of else None, start_hour)
    if not of:
        return
    senders = {message.sender for message in of}
    if len(senders) > 1:
        yield ("comes from messages of two senders. Give an episode for each "
               "of the two, with its own messages.")
    elif {episode["said_by"]} != senders:
        yield (f"is said by the {episode['said_by']}, and its messages are "
               f"the {of[0].sender}'s.")


def _of_its_time(told: Mapping[str, Any], said: datetime | None,
                 start_hour: int) -> Iterator[str]:
    """What is wrong with the time that an episode or an event tells of, by
    its from and its to. said is when it was said, or first was, which is
    where it starts when no from is told, or None where that is not known."""
    from_, to = told["from"], told["to"]
    for name, each in (("from", from_), ("to", to)):
        if each is not None and not is_told(each):
            yield (f"has a {name} of {_shown(each)}, which is no time in one "
                   f"of the four forms, YYYY, YYYY-MM, YYYY-MM-DD and "
                   f"YYYY-MM-DDTHH:MM.")
            to = None
    if to is None or said is None:
        return
    begins = from_ if from_ is not None else as_told(said, start_hour, to)
    fineness = min(len(begins), len(to))
    if to[:fineness] < begins[:fineness]:
        yield (f"ends before it starts: its to is {to}, and it starts at "
               f"{begins}.")


def _not_a_line(text: str, most: int) -> str | None:
    """Why a text is not one line that says something, as the memory keeps
    one, or None where it is."""
    if not text.strip():
        return "is empty"
    if len(text) > most:
        return (f"is {len(text)} characters long, and may be {most} at "
                f"most")
    if any(unicodedata.category(each) in ("Cc", "Zl", "Zp")
           for each in text):
        return ("holds a line break or another character of control, and is "
                "one line of plain text")
    return None


def _which(place: int, episode: Mapping[str, Any]) -> str:
    return f"Episode {place}, {_shown(episode['text'])},"


def _listed(numbers: Sequence[int]) -> str:
    """The first of the numbers that the model wrote."""
    return f"({', '.join(map(str, numbers[:_FEW]))}" + (
        ")" if len(numbers) <= _FEW else ", \u2026)")


def _shown(text: str) -> str:
    """The beginning of what the model wrote, by which it knows it again."""
    text = on_one_line(text)
    return f'"{text}"' if len(text) <= _WHICH else f'"{text[:_WHICH]}\u2026"'
