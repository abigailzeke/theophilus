"""How a record stands in a prompt, each on a line that begins with its number
or its name. What is stored is quoted in it.

A message alone may go on over several lines, as it was written. One that is
cut keeps its first line, since the first line of a letter says whose it is,
and its end, since that is what a short answer answers."""

from palace.core import limits
from palace.core.limits import tokens
from palace.core.quoting import LEFT_OUT, PART, on_one_line, quoted
from palace.ports.db import Message, Profile

_DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday",
         "Sunday")

# How far the beginning of an end moves to stand at a word's.
_NUDGE = 40


def message_line(message: Message) -> str:
    """A message whole, and the files it came with."""
    return f"{_head(message)}: {quoted(message.text)}{_files(message)}"


def part_line(message: Message, texts: list[str], part: int) -> str:
    """A part of a message, whose parts are texts. The first stands as a
    message does, and each after it says which it is and how the message
    begins. The files come with the last."""
    text = quoted(texts[part - 1])
    if part == len(texts):
        text += _files(message)
    if part == 1:
        return f"{_head(message)}: {text}"
    which = PART.format(part=part, parts=len(texts))
    return (f'{_head(message)}, {which} "{first_line(message.text)}": '
            f"{text}")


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
    """A person. Of many other names the last are given, which were given
    last."""
    names = on_one_line(profile.name)
    if profile.other_names:
        others = profile.other_names[-limits.OTHER_NAMES:]
        names += f", also {', '.join(map(on_one_line, others))}"
    return f"[{number}] {names}: {on_one_line(profile.line)}"


def mention_line(name: str, text: str) -> str:
    return f"{on_one_line(name)}: {on_one_line(text)}"


def size(line: str) -> int:
    """The tokens of a line, its end among them."""
    return tokens(f"{line}\n")


def _head(message: Message) -> str:
    """The number of a message, its local time and its sender."""
    time = message.time.replace(tzinfo=None)
    return (f"[{message.number}] {_DAYS[time.weekday()]} "
            f"{time.isoformat(sep=' ', timespec='minutes')}, "
            f"{message.sender}, {on_one_line(message.name)}")


def _files(message: Message) -> str:
    return "".join(f" ({on_one_line(each.name)}, "
                   f"{on_one_line(each.media_type)})"
                   for each in message.attachments)
