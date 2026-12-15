"""First words: the use case in which the agent writes the conversation's
first message, with no user's message before it, once the user has
confirmed both names (docs/theophilus.md, 5.1 and 5.3).

  when       Both names are confirmed and the memory holds no message at
             all. Only the memory says so: no flag of Theophilus's own
             records that the first words were said.
  the run    A new session, whose context the memory builds, with the
             self-description first, and an instruction of Theophilus's
             own, submitted to the Provider port with no tools.
  the words  Recorded as the agent's message, with the job FIRST_WORDS and
             the conversation ID FIRST_WORDS.

The instruction is a read-only template beside this module, TEMPLATE,
that ships with the package. It is rendered strictly: every place in it,
written {{name}}, must be bound and every value given must be used, or
TemplateRefused is raised before any port is called. Its values are the
user's name, the agent's, and the date and time from the clock, the
user's own. It is recorded nowhere in the memory, so nothing the memory
consolidates can read it as something the user said. It reaches the
provider alone, as the first turn of the session's conversation, which
the user's first message then continues.

Two starts at once record one message, and the memory alone decides it.
The first words have one conversation ID, FIRST_WORDS, which the memory
holds on one message only. So whichever is recorded second is refused as
ConversationIdTaken, or, with the same text, comes back as the message
held and returns None. Each start's session is new, so the second's is
left with no message, and is no open session.

The words greet by the current names. After the reply comes, before it
records, First words reads the names again. If either has changed since
the instruction was rendered, as by a second confirmation during the run,
it records nothing and raises NamesChanged, so the caller runs it again
with the names as they now stand.

Returns the Reply once the words are recorded, and None when it records
nothing and nothing went wrong: the names are not both confirmed, the
memory holds a message, or another start's words were recorded first.
When the provider fails, its error is raised as is and nothing is
recorded. A reply of only white space raises NothingSaid, and nothing is
recorded. In both cases, and after NamesChanged, the pieces passed to
on_text are void.

Each change is announced through the Notices port once made: that a
reply has begun, as the instruction is submitted, and the words, once
recorded, as a message.

Design: docs/theophilus.md 5.1 and 5.3; docs/mind-palace.md 5.2 and 8.1."""

import functools
import re
from collections.abc import Callable
from datetime import datetime
from importlib import resources

from theophilus.ports.memory import (
    ConversationIdTaken,
    Memory,
    Message,
    Parties,
    SessionContext,
)
from theophilus.ports.notices import (
    MESSAGE,
    REPLY_BEGUN,
    UNHEARD,
    Notices,
)
from theophilus.ports.provider import Provider, Reply, Submission

# The job of the agent's first words, and their message's conversation ID:
# one name for both, the same at every start.
FIRST_WORDS = "first_words"

# The files of the instruction's template and of the self-description,
# beside this module.
TEMPLATE = "first_words.txt"
SELF_DESCRIPTION = "self_description.txt"

# Joins two parts of the session context in the one text submitted, as the
# Chat turn does.
BETWEEN_PARTS = "\n\n"

# A place in a template.
_PLACE = re.compile(r"\{\{([a-z_]+)\}\}")

# English day and month names, for the date the instruction gives.
_DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday",
         "Sunday")
_MONTHS = ("January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December")


class TemplateRefused(ValueError):
    """The instruction's template could not be rendered strictly: a place
    with no value, a value with no place, or braces that make no place.
    Nothing was called."""


class NothingSaid(Exception):
    """The agent's reply to the instruction was only white space, so no
    first words were recorded."""


class NamesChanged(Exception):
    """A name changed while the first words were being written.

    They would greet by a name that no longer stands, so nothing was
    recorded, and First words is to run again with the current names. It
    is not a failure."""


def first_words(*, on_text: Callable[[str], None] | None = None,
                memory: Memory, provider: Provider,
                names: Callable[[], Parties | None],
                new_session: Callable[[], str],
                clock: Callable[[], datetime],
                notices: Notices = UNHEARD) -> Reply | None:
    """Have the agent write the conversation's first message, and record
    it as the agent's.

    Runs only when both names are confirmed and the memory holds no
    message. Returns the Reply, or None when nothing was recorded and
    nothing went wrong. on_text is passed on to the provider; names
    returns the confirmed names, or None; new_session returns a new
    session's ID; clock returns the time, an aware datetime; notices is
    the Notices port, which hears each change."""
    parties = names()
    if parties is None:
        return None
    if memory.read_messages(1):
        return None
    instruction = instruction_for(parties, clock())
    description = self_description()
    session = new_session()
    context = memory.build_context(session)
    notices.announce(REPLY_BEGUN)
    reply = provider.submit(
        Submission(session, _joined(description, context), instruction,
                   tools=False), on_text)
    if names() != parties:
        raise NamesChanged("a name changed while the first words were "
                           "being written")
    if not reply.text.strip():
        raise NothingSaid("the agent's first words were empty")
    try:
        recorded = memory.record_message(Message(
            session, clock(), "agent", reply.text, FIRST_WORDS, FIRST_WORDS))
    except ConversationIdTaken:
        # Another start's words were recorded first.
        return None
    if not recorded.created:
        return None
    notices.announce(MESSAGE)
    return reply


def instruction_for(parties: Parties, when: datetime) -> str:
    """Return the instruction for the first words, rendered strictly from
    TEMPLATE with the two names and the date and time of when."""
    return render(template(), user_name=parties.user,
                  agent_name=parties.agent, date=_date(when),
                  time=f"{when:%H:%M}")


def render(text: str, /, **values: str) -> str:
    """Return text with each place bound to the value of the same name.

    Binds in one pass, so a place written inside a value is not a place.
    Raises TemplateRefused for a place with no value, a value with no
    place, or leftover braces that make no place; TypeError for a value
    that is not a string."""
    places = set(_PLACE.findall(text))
    missing = sorted(places - values.keys())
    unused = sorted(values.keys() - places)
    if missing or unused:
        raise TemplateRefused(
            f"the template's places and its values differ: no value for "
            f"{missing or 'none'}, no place for {unused or 'none'}")
    stray = _PLACE.sub("", text)
    if "{{" in stray or "}}" in stray:
        raise TemplateRefused("the template holds braces that make no place")
    for name, value in values.items():
        if not isinstance(value, str):
            raise TypeError(f"the value of {name} is a string")
    return _PLACE.sub(lambda found: values[found.group(1)], text)


@functools.cache
def template() -> str:
    """Return the instruction's template, read once from the package,
    without its final line ending."""
    return _read(TEMPLATE)


@functools.cache
def self_description() -> str:
    """Return the self-description, read once from the package, as the
    Chat turn reads it."""
    return _read(SELF_DESCRIPTION)


def _read(name: str) -> str:
    return resources.files(__package__).joinpath(name) \
        .read_text(encoding="utf-8").rstrip("\n")


def _joined(description: str, context: SessionContext) -> str:
    """Return the session context as one text, as the Chat turn joins it:
    the self-description first, then the memory's parts in their order."""
    return BETWEEN_PARTS.join([description,
                               *(part.text for part in context.parts)])


def _date(when: datetime) -> str:
    """Return a date as the instruction gives it: "Saturday 12 December
    2026"."""
    return (f"{_DAYS[when.weekday()]} {when.day} {_MONTHS[when.month - 1]} "
            f"{when.year}")
