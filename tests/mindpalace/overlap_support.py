"""What the tests of the overlap share: the user's messages recorded a
minute apart, each one's size as EXTRACT reads it, and what an EXTRACT's
prompt gives as context of the segment before it."""

import re

from session_fixtures import AGENT, USER
from shared_support import at
from consolidation_runner import message_ids, section

NOTHING = '{"new_entities": [], "episodes": []}'

# What the context holds when it repeats no message.
FIRST_PART = "(None: this is the first part of the session.)"
TOO_LONG = "(None: the part before is too long to repeat.)"

# Texts of one length, so that each message of a session is one size.
SIX = [f"Message {number}. " + "words " * 20 for number in range(6)]


def rendered(id, minute, text, sender=USER, scheduled=False):
    """A message of Monday 7 December 2026, in Singapore, as EXTRACT reads
    it."""
    mark = ' scheduled="true"' if scheduled else ""
    return (f'<message id="{id}" time="Monday 7 December 2026, 18:'
            f'{minute:02d}" sender="{sender}"{mark}>\n{text}\n</message>')


def tokens(text):
    return -(-len(text) // 4)


def recorded(palace, texts, session="s-1", start=0):
    """The parties named, and the texts recorded as the user's in the
    session, a minute apart from 18:00 and the minute start: each one's
    size as EXTRACT reads it."""
    palace.set_parties(AGENT, USER)
    sizes = []
    for minute, text in enumerate(texts, start=start):
        id = palace.record_message(session, at(2026, 12, 7, 18, minute),
                                   "user", text).id
        sizes.append(tokens(rendered(id, minute, text)))
    return sizes


_MESSAGE_ID = re.compile(r'^<message id="(\d+)"', re.MULTILINE)


def context(prompt):
    """What an EXTRACT's prompt gives as context: the ids of the messages
    it repeats, in order, or its line when it repeats none."""
    given = section(prompt, "context_messages")
    return [int(id) for id in _MESSAGE_ID.findall(given)] or given


def walked(palace, session="s-1"):
    """Begins the session's consolidation and takes each of its EXTRACTs in
    turn, each answered with no episode: for each, what its prompt gives as
    context, and the ids of the messages it gives to extract from."""
    consolidation = palace.begin_consolidation(session)
    found = []
    while (task := palace.next_task()) is not None:
        assert task.kind == "extract"
        found.append((context(task.prompt), message_ids(task.prompt)))
        assert palace.complete_task(task.id, NOTHING) is True
    assert palace.consolidation(consolidation)["state"] == "done"
    return found
