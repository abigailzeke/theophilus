"""Reads that several kinds of task share, and the text they render: the
parties' names, the episodes that are not the agent's, a message as
EXTRACT reads it, the attachments of a message as every rendering of one
lists them, the entity index, an entity's profile as it is kept and as a
prompt gives it, and an event's current row.

A message's attachment is shown by its name and its media type alone, as
<attachment name="…" type="…"/>, after the message's words and inside
its block, and nothing reads the file. A name is the user's: it is
escaped as an attribute, so that no quote, angle bracket or line break in
it can end the attribute, the tag or the block, and the type with it; and
the tag is broken in every message's own text, so that no words can pass
for an attachment.

Until set_parties names a party, it is called by its role, the agent or
the user. A name is kept to one line wherever it is shown: a name stored
with a line break would otherwise begin a line of its own, which could
pass for another entity's line of the index or another message. A line
of the index a prompt gives is shown by prompts.break_structure, so that
no tag in a name or an index line is read as one, and a relationship
whose first name begins with # starts no heading.

The entity index is a line for each entity, then one for each
relationship:

  Entities:
  [1] Lark, the agent
  [2] Alex Moreau (also: Al), the user — A librarian.
  [3] Westbury — The town where Alex Moreau lives.

  Relationships:
  Lark [1] and Alex Moreau [2] — Assistant and user.

Every function runs inside a unit the caller opened."""

from collections.abc import Iterable
from typing import NamedTuple

from ..interface import Message
from ..prompts import break_structure
from ..store.port import Entity, Episode, Event, Relationship, Unit
from .text import block, element, local_time, one_line

AGENT_ROLE = "the agent"
USER_ROLE = "the user"

# The tag of a file a message's block lists, which prompts.TAGS holds.
ATTACHMENT = "attachment"

# What a prompt gives for a profile that holds nothing yet.
EMPTY_PROFILE = "(Empty: nothing has been recorded in this profile yet.)"

# What the entity index says when the memory knows no entity.
NO_ENTITY = "(The memory knows no entity yet.)"


class Parties(NamedTuple):
    """The agent's entity and the user's, each None until set_parties
    names it, with their names on one line, or their roles until then."""
    agent: int | None
    agent_name: str
    user: int | None
    user_name: str

    @property
    def named(self) -> bool:
        """Whether both parties are named."""
        return self.agent is not None and self.user is not None

    def role(self, entity: int) -> str | None:
        """The role of an entity that is a party, or None for any other."""
        if entity == self.agent:
            return AGENT_ROLE
        if entity == self.user:
            return USER_ROLE
        return None

    def sender(self, sender: str) -> str:
        """Who sent a message, "agent" or "user", by name."""
        return self.agent_name if sender == "agent" else self.user_name


def name_of(entity: Entity) -> str:
    """An entity's name, on one line."""
    return one_line(entity.name)


def not_the_agents(unit: Unit, episodes: Iterable[Episode]
                   ) -> list[Episode]:
    """The episodes, in their order, without those whose message the
    agent sent. Who said an episode is read here and nowhere else.
    DECIDE, DECIDE (day) and PATTERN are given only these, and only a
    correction among them is resolved: what the agent states joins no
    event, supersedes nothing, and no pattern rests on it."""
    episodes = list(episodes)
    agents = {message.id for message in unit.messages(
        {episode.message for episode in episodes})
        if message.sender == "agent"}
    return [episode for episode in episodes
            if episode.message not in agents]


def parties(unit: Unit) -> Parties:
    """The parties as the settings name them, each called by its role
    until it is named."""
    row = unit.settings()
    named = [id for id in (row.agent, row.user) if id is not None]
    names = {entity.id: name_of(entity) for entity in unit.entities(named)}
    return Parties(row.agent, names.get(row.agent, AGENT_ROLE),
                   row.user, names.get(row.user, USER_ROLE))


def user_and_agent(parties: Parties) -> str:
    """Who the user and the agent are, as a summary's prompt gives them:
    the user's name on one line and the agent's on the next, each called
    by its role until it is named, with every tag in a name broken."""
    return break_structure(f"{parties.user_name}\n{parties.agent_name}")


def render_message(message: Message, parties: Parties) -> str:
    """One message as EXTRACT reads it: its id, its local time with the
    weekday, its sender by name, and scheduled="true" when it is the
    delivered words of a job; then its words, and its attachments after
    them."""
    attributes = [("id", message.id), ("time", local_time(message.time)),
                  ("sender", parties.sender(message.sender))]
    if message.job is not None:
        attributes.append(("scheduled", "true"))
    return block("message", attributes, message.text,
                 elements=attachment_tags(message))


def attachment_tags(message: Message) -> list[str]:
    """A message's attachments, in their order, each as every rendering of
    a message lists it: <attachment name="…" type="…"/>, its name and its
    media type escaped as attributes."""
    return [element(ATTACHMENT, [("name", attachment.name),
                                 ("type", attachment.media_type)])
            for attachment in message.attachments]


def labelled(entity: int, names: dict[int, str]) -> str:
    """An entity by its name and its id: "Alex Moreau [2]"."""
    return f"{names[entity]} [{entity}]"


def index_entry(entity: Entity, parties: Parties) -> str:
    """An entity's line of the index: its id, its name, its other names,
    its role when it is a party, and its index line when it has one."""
    line = f"[{entity.id}] {entity.name}"
    if entity.other_names:
        line += f" (also: {', '.join(entity.other_names)})"
    role = parties.role(entity.id)
    if role is not None:
        line += f", {role}"
    if entity.index_line:
        line += f" — {entity.index_line}"
    return one_line(line)


def relationship_entry(pair: Relationship, names: dict[int, str]) -> str:
    """A relationship's line of the index: its two entities, the lower id
    first, and its index line when it has one."""
    line = f"{labelled(pair.first, names)} and {labelled(pair.second, names)}"
    if pair.index_line:
        line += f" — {pair.index_line}"
    return one_line(line)


def entity_index(unit: Unit, parties: Parties) -> str:
    """The entity index as the record holds it now: every entity by id,
    then every relationship by id."""
    entities = unit.entities()
    if not entities:
        return NO_ENTITY
    lines = ["Entities:"] + [break_structure(index_entry(entity, parties))
                             for entity in entities]
    pairs = unit.relationships()
    if pairs:
        names = {entity.id: name_of(entity) for entity in entities}
        lines += ["", "Relationships:"] + [
            break_structure(relationship_entry(pair, names))
            for pair in pairs]
    return "\n".join(lines)


def profile_of(unit: Unit, entity: int | None) -> str:
    """An entity's profile as it is kept, or the empty text while it has
    none, as a party with no entity yet has none."""
    if entity is None:
        return ""
    found = unit.entities([entity])
    return found[0].profile if found else ""


def profile_text(profile: str) -> str:
    """A profile as a prompt gives it: as it stands, or the line that says
    it is empty."""
    return profile if profile.strip() else EMPTY_PROFILE


def current_event(unit: Unit, id: int) -> Event:
    """The event that stands for an event now: the event itself while it is
    live, otherwise the live event at the end of its replacements. The id
    is one the record holds, as an episode's event is."""
    event = unit.event(id)
    while event.replaced_by is not None:
        event = unit.event(event.replaced_by)
    return event
