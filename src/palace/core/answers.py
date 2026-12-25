"""What a model may answer extract with: the schema, which the provider is
given and which holds here again, and what no schema can say, each thing that
is wrong with a sentence for the model.

What it wrote is refused here for whatever the database would refuse it for,
so that a slip of the model's is asked for again and is never a fault of the
service's."""

import unicodedata
from collections.abc import Collection, Iterator, Mapping, Sequence
from typing import Any

from palace.core import limits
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
        subjects=_each(_NUMBER), named_subjects=_each(_TEXT),
        messages=_each(_NUMBER))))


# How much of an episode's text says which it is.
_WHICH = 60


def wrong_with(answer: Any, messages: Sequence[Message],
               numbers: Collection[int], people: Sequence[Person],
               start_hour: int) -> list[Reason]:
    """All that is wrong with an answer about these messages, none for one
    that can be stored. numbers are the people whose lines the prompt gave,
    and people all that the memory knows."""
    slips = [Reason(on_one_line(each)) for each in
             faults(answer, EXTRACT, "The answer")]
    if slips:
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
    from_, to = episode["from"], episode["to"]
    for name, told in (("from", from_), ("to", to)):
        if told is not None and not is_told(told):
            yield (f"has a {name} of {_shown(told)}, which is no time in one "
                   f"of the four forms, YYYY, YYYY-MM, YYYY-MM-DD and "
                   f"YYYY-MM-DDTHH:MM.")
            to = None
    of = [given[number] for number in sorted(episode["messages"])
          if number in given]
    if not of:
        return
    senders = {message.sender for message in of}
    if len(senders) > 1:
        yield ("comes from messages of two senders. Give an episode for each "
               "of the two, with its own messages.")
    elif {episode["said_by"]} != senders:
        yield (f"is said by the {episode['said_by']}, and its messages are "
               f"the {of[0].sender}'s.")
    if to is None:
        return
    begins = from_ if from_ is not None else \
        as_told(of[0].time, start_hour, to)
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


def _shown(text: str) -> str:
    """The beginning of what the model wrote, by which it knows it again."""
    text = on_one_line(text)
    return f'"{text}"' if len(text) <= _WHICH else f'"{text[:_WHICH]}\u2026"'
