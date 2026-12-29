"""How a record stands in a prompt, each on a line that begins with its number,
its ID or its name. What is stored is quoted in it.

An episode, an event, a relationship and a moment are one line each, whatever
their texts hold. Of what is not known, as the time that an episode tells of,
or of what there is none of, as the people of one that names nobody, the line
says nothing.

A message alone may go on over several lines, as it was written. One that is
cut keeps its first line, since the first line of a letter says whose it is,
and its end, since that is what a short answer answers."""

from collections.abc import Iterable, Sequence
from datetime import date, datetime

from palace.core import limits
from palace.core.ids import EPISODE, EVENT, shown_id
from palace.core.limits import tokens
from palace.core.quoting import LEFT_OUT, PART, on_one_line, quoted
from palace.ports.db import (
    Entity,
    Episode,
    Event,
    Message,
    Moment,
    Profile,
)

_DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday",
         "Sunday")

# How far the beginning of an end moves to stand at a word's.
_NUDGE = 40


def message_line(message: Message) -> str:
    """A message whole, and the files it came with."""
    return f"{_head(message)}: {quoted(message.text)}{_files(message)}"


def part_line(message: Message, texts: Sequence[str], part: int,
              begins: str) -> str:
    """A part of a message, whose parts are texts. The first stands as a
    message does, and each after it says which it is and how the message
    begins, which is given as first_line gives it. The files come with the
    last."""
    text = quoted(texts[part - 1])
    if part == len(texts):
        text += _files(message)
    if part == 1:
        return f"{_head(message)}: {text}"
    which = PART.format(part=part, parts=len(texts))
    return f'{_head(message)}, {which} "{begins}": {text}'


def end_line(message: Message, room: int) -> str:
    """A message that is longer than room, in tokens, as its first line, the
    mark of what is left out, and as much of its end as there is room for."""
    begins = (f"{_head(message)}: {first_line(message.text)}\n{LEFT_OUT}\n")
    ends = _files(message)
    # The line's own end is counted too, as size has it.
    left = room * limits.TOKEN - len(begins) - len(ends) - 1
    # By halves, since what is quoted is longer: a longer end takes no less.
    fits, over = 0, min(left, len(message.text)) + 1
    while over - fits > 1:
        middle = (fits + over) // 2
        if len(quoted(message.text[-middle:])) > left:
            over = middle
        else:
            fits = middle
    end = message.text[len(message.text) - fits:]
    for place, character in enumerate(end[:_NUDGE]):
        if character.isspace():
            end = end[place + 1:]
            break
    return f"{begins}{quoted(end)}{ends}"


def first_line(text: str) -> str:
    """The first line of a text that says anything, and no more of it than
    FIRST_LINE characters."""
    line = next((line.strip() for line in text.splitlines() if line.strip()),
                "")
    if len(line) > limits.FIRST_LINE:
        line = f"{line[:limits.FIRST_LINE].rstrip()}\u2026"
    return on_one_line(line)


def entity_line(number: int, profile: Profile) -> str:
    """A person. One whose line is left out is known by the names alone."""
    line = profile.line and f": {on_one_line(profile.line)}"
    return f"[{number}] {names_line(profile)}{line}"


def names_line(profile: Profile) -> str:
    """What a person is called. Of many other names the last are given, which
    were given last."""
    names = on_one_line(profile.name)
    if profile.other_names:
        others = profile.other_names[-limits.OTHER_NAMES:]
        names += f", also {', '.join(map(on_one_line, others))}"
    return names


def names_of_the_parties(entities: Iterable[Entity]) -> dict[str, str]:
    """What a prompt calls the user and the agent, by these two words, of all
    whom the memory knows. One that has said nothing yet has no name."""
    return {"user": "the user", "agent": "the agent"} | {
        each.role: on_one_line(each.profile.name)
        for each in entities if each.role}


def mention_line(name: str, what: str | None, text: str) -> str:
    """A name that is no person's, with what the thing is, where anything says
    it, and the text of the last episode that names it."""
    known = "" if what is None else f" ({on_one_line(what)})"
    return f"{on_one_line(name)}{known}: {on_one_line(text)}"


def person_line(number: int, profile: Profile) -> str:
    """A person by name alone, where who is meant is known by the number."""
    return (f"[{number}] {on_one_line(profile.name)}: "
            f"{on_one_line(profile.line)}")


def relationship_line(first: int, second: int, line: str) -> str:
    """What the memory holds of two people, by their numbers."""
    return f"{first} and {second}: {on_one_line(line)}"


def moment_line(moment: Moment) -> str:
    """A moment, by the time it was kept, with its note."""
    return (f"[{moment.number}] {_when(moment.kept)}: "
            f"{on_one_line(moment.what)} ({on_one_line(moment.note)})")


def episode_line(episode: Episode) -> str:
    return f"{_told(episode)}: {on_one_line(episode.text)}"


def taken_in_line(record: Episode | Event) -> str:
    """An episode or an event that lasts, as a profile takes it in: by its ID,
    and with what each thing is that it mentions, where that is known. Nothing
    says that it lasts, since all do."""
    if isinstance(record, Event):
        told = _said_on(record)
    else:
        told = _told_by(record, "")
    return f"[{id_of(record)}] {told}: {_with_what_is_known(record)}"


def was_line(record: Episode | Event, text: str) -> str:
    """What a profile took in of a record, which says something else by now,
    or is in an event."""
    return f"[{id_of(record)}] was: {on_one_line(text)}"


def is_now_line(event: Event) -> str:
    """What an event says that said something else as a profile took it in."""
    return f"[{id_of(event)}] is now: {_with_what_is_known(event)}"


def kept_with_line(event: Event, names: Sequence[str]) -> str:
    """That an event is in the profile of these by now, or in none."""
    where = f"with {' and '.join(map(on_one_line, names))}" if names else \
        "in no profile"
    return f"[{id_of(event)}] is kept {where} now"


def day_passed_line(record: Episode | Event) -> str:
    """A plan for a day that has passed since a profile took it in."""
    return f"[{id_of(record)}] its day has passed: {on_one_line(record.text)}"


def id_of(record: Episode | Event) -> str:
    return shown_id(EVENT if isinstance(record, Event) else EPISODE,
                    record.number)


def _with_what_is_known(record: Episode | Event) -> str:
    """The text of a record, and what each thing is that it mentions, of so
    many as a page has the newest."""
    return on_one_line(record.text) + "".join(
        f" ({on_one_line(name)}: {on_one_line(record.what[name])})"
        for name in [*record.mentions][-limits.PAGE:] if name in record.what)


def new_episode_line(episode: Episode) -> str:
    """An episode with the people that it names and the messages that it
    comes from, by their numbers."""
    numbers = "".join(f", {called} {' '.join(map(str, held))}"
                      for called, held in (("entities", episode.entities),
                                           ("messages", episode.messages))
                      if held)
    return f"{_told(episode)}{numbers}: {on_one_line(episode.text)}"


def day_line(episode: Episode, dated: bool) -> str:
    """An episode among those of its day: that it lasts, where it does, and
    the number of the event that holds it, where one does. dated is whether
    its date is given too."""
    time = episode.time.replace(tzinfo=None)
    said = time.isoformat(sep=" ", timespec="minutes") if dated else \
        f"{time:%H:%M}"
    lasts = ", lasting" if episode.lasting else ""
    held = "" if episode.event is None else f", event {episode.event}"
    return (f"[{episode.number}] {said}{lasts}{held}: "
            f"{on_one_line(episode.text)}")


def event_line(event: Event) -> str:
    """An event: that it lasts, where it does, and of the days on which it was
    said, how many there are, the first and the last, since what is told again
    for years has too many to be given."""
    lasts = "lasting, " if event.lasting else ""
    return (f"[{event.number}] {lasts}{_said_on(event)}: "
            f"{on_one_line(event.text)}")


def _said_on(event: Event) -> str:
    days = event.days
    said = f"on {min(days)}" if len(days) == 1 else \
        f"on {len(days):,} days from {min(days)} to {max(days)}"
    return f"said {said}{_tells_of(event.told_from, event.told_to)}"


def standing_line(told_from: str | None, told_to: str | None,
                  text: str) -> str:
    """What an event says before more is joined to it."""
    return (f"The event as it stands{_tells_of(told_from, told_to)}: "
            f"{on_one_line(text)}")


def join_lines(number: int, stands: str | None, left_out: int,
               episodes: Iterable[Episode]) -> str:
    """A join by its number in the prompt: what its event says, where it is
    there already; of how many of the event's episodes nothing is given; and
    the rest of these, with those that join them."""
    lines = [f"Join {number}"]
    if stands is not None:
        lines.append(stands)
    lines.append("Its episodes:")
    if left_out:
        lines.append(f"{left_out} earlier episode"
                     f"{' is' if left_out == 1 else 's are'} left out.")
    return "\n".join([*lines, *map(episode_line, episodes)])


def size(line: str) -> int:
    """The tokens of a line, its end among them."""
    return tokens(f"{line}\n")


def fitting(lines: Iterable[str], room: int) -> int:
    """How many of the lines fit into so many tokens, up to the first that
    does not."""
    count = 0
    for line in lines:
        room -= size(line)
        if room < 0:
            break
        count += 1
    return count


def _head(message: Message) -> str:
    """The number of a message, its local time and its sender."""
    return (f"[{message.number}] {_when(message.time)}, {message.sender}, "
            f"{on_one_line(message.name)}")


def _told(episode: Episode) -> str:
    """The number of an episode, when and by whom it was said, what it is,
    whether it lasts and the time that it tells of."""
    lasts = ", lasting" if episode.lasting else ", not lasting"
    return f"[{episode.number}] {_told_by(episode, lasts)}"


def _told_by(episode: Episode, lasts: str) -> str:
    return (f"{_when(episode.time)}, {episode.kind}{lasts}, said by the "
            f"{episode.said_by}"
            f"{_tells_of(episode.told_from, episode.told_to)}")


def _tells_of(told_from: str | None, told_to: str | None) -> str:
    if told_from is None:
        return "" if told_to is None else \
            f", tells of the time until {told_to}"
    return f", tells of {told_from}" + ("" if told_to is None else
                                        f" to {told_to}")


def _when(time: datetime) -> str:
    """A time by its own clock, to the minute, with the day of the week."""
    return f"{day_named(time)} {time:%H:%M}"


def day_named(day: date) -> str:
    """A day with the day of the week."""
    return f"{_DAYS[day.weekday()]} {day.isoformat()[:10]}"


def _files(message: Message) -> str:
    return "".join(f" ({on_one_line(each.name)}, "
                   f"{on_one_line(each.media_type)})"
                   for each in message.attachments)
