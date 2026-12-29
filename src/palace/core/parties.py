"""The two parties, the user and the agent, as entities. They are made by code
out of the log, and named by the messages of each alone."""

from palace.core import limits
from palace.core.references import kept_for_references
from palace.core.versions import Clock, made_now
from palace.ports.db import Profile, RelationshipProfile, Unit
from palace.ports.names import in_turn

# The roles of the two, in the order in which a prompt gives them.
ROLES = ("user", "agent")

# What each is called while it has no name.
UNNAMED = {role: f"the {role}" for role in ROLES}

# The line of each, by its role, and that of the relationship of the two.
_LINES = {"user": "The user.", "agent": "The agent."}
_LINE = "The user and the agent."

_BY = "record_message"


def is_a_name(name: str) -> bool:
    """Whether a party may be called what a message came under. A name stands
    in every prompt, and a model that gave back one with a character of a
    reference would be refused each time."""
    return kept_for_references(name) is None


def named(unit: Unit, clock: Clock, role: str, name: str) -> None:
    """Make the party of this role what it is once the newest message of the
    log is one of its own, which came under name: an entity from its first
    message on, with a relationship to the other once that is one too, and
    under its new name from one that has another. That changes its own row
    alone, and no version of a profile. Of the names that a party had before,
    it keeps the last OTHER_NAMES, as every prompt gives them.

    What is no name leaves the party called as it was. One that has none yet
    is made all the same, so that what is said of it has somebody to be about,
    and is called by its role until a message gives it one."""
    party = unit.party(role)
    if not is_a_name(name):
        name = party.name if party else UNNAMED[role]
    if party is None:
        making = made_now(unit, clock, _BY, None)
        number = unit.add_entity(role, name, (), Profile(_LINES[role]),
                                 making)
        [other] = _LINES.keys() - {role}
        if there := unit.party(other):
            unit.add_relationship(there.number, number,
                                  RelationshipProfile(_LINE), making)
    elif party.name != name:
        *others, newest = in_turn([*party.other_names, party.name, name])
        unit.rename(party.number, newest, others[-limits.OTHER_NAMES:])
