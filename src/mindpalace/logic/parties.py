"""The two parties of the conversation: the agent's entity and the user's,
named in the settings, and their relationship.

A party with no entity yet takes the entity that already has its name, or
a new one, but never the other party's. A party whose name has changed
renames its entity, which keeps every earlier name as another name unless
the two share a key, and drops another name that the new name now holds.
No name is a placeholder. The parties may exchange their names, or one may
take the other's while the other takes a third, since every renaming is
written at once:

  before   agent Orrin   user Ana
  after    agent Ana     user Orrin

No name is one party's name and the other's other name, so a party's
name is dropped from the other's other names, the name it gave up
included. A name that any other entity holds is refused, and nothing is
written. Runs inside a unit the caller opened."""

from ..errors import WriteRefusedError
from ..store.port import Naming, Unit
from .names import has_line_break, name_key, shows_nothing


def checked(agent_name, user_name) -> tuple[str, str]:
    """The keys of the agent's name and the user's. A name that is not a
    string is a TypeError. A name that holds a line break of any kind, one
    of characters that show nothing, and two names with one key are each a
    ValueError."""
    for name in (agent_name, user_name):
        if not isinstance(name, str):
            raise TypeError("a party's name is a string")
    for name in (agent_name, user_name):
        # A line break would begin a line of its own wherever the name is
        # shown, which could pass for another line.
        if has_line_break(name):
            raise ValueError("a party's name is one line, with no line "
                             "break")
        if shows_nothing(name):
            raise ValueError("a party's name has something to show, and "
                             "not only white space and characters that "
                             "show nothing")
    agent_key, user_key = name_key(agent_name), name_key(user_name)
    if agent_key == user_key:
        raise ValueError("the agent and the user are two entities, whose "
                         "names differ by more than case and white space")
    return agent_key, user_key


def set_parties(unit: Unit, agent_name: str, user_name: str) -> None:
    """Makes or adopts the agent's entity and the user's, renames each
    whose name has changed, names both in the settings, and makes their
    relationship when it does not exist. The same names given again write
    nothing."""
    names = (agent_name, user_name)
    keys = checked(agent_name, user_name)
    row = unit.settings()
    was = (row.agent, row.user)
    entities = [_entity_of(unit, party, keys[party], was)
                for party in (0, 1)]
    for party in (0, 1):
        if entities[party] is None:
            entities[party] = unit.add_entity(
                names[party], keys[party], (), "", None)
    namings = []
    for entity in unit.entities(entities):
        party = entities.index(entity.id)
        naming = _named(entity, names[party], keys[party], keys[1 - party])
        if naming != Naming(entity.id, entity.name, entity.key,
                            entity.other_names):
            namings.append(naming)
    if namings:
        unit.rename_entities(namings)
    agent, user = entities
    if (agent, user) != was:
        unit.change_settings({"agent": agent, "user": user})
    first, second = sorted((agent, user))
    if not unit.relationships(among=(first, second)):
        unit.add_relationship(first, second, None)


def _entity_of(unit, party, key, was):
    """The entity a party ends with, by id, or None for one to be made.
    A party keeps its entity, and takes a name the other party gives up;
    one with none adopts the entity that holds its name, unless it is the
    other party's. A name held by any other entity is refused."""
    own, other = was[party], was[1 - party]
    holder = unit.entity_by_key(key)
    held_by = None if holder is None else holder.id
    if own is None:
        if held_by is not None and held_by == other:
            raise WriteRefusedError(
                "that name is the other party's, and a party never takes "
                "the other's entity")
        return held_by
    if held_by not in (None, own, other):
        raise WriteRefusedError(
            f"that name is held by another entity, {held_by}")
    return own


def _named(entity, name, key, others_key):
    """What an entity of a party is named: the name given, with its earlier
    name kept as another name unless the two share a key, and without
    another name that the new name, or the other party's, holds."""
    other_names = list(entity.other_names)
    if entity.name != name:
        other_names = [other for other in other_names
                       if _key(other) != key]
        if entity.key != key and \
                entity.key not in map(_key, other_names):
            other_names.append(entity.name)
    other_names = [other for other in other_names
                   if _key(other) != others_key]
    return Naming(entity.id, name, key, tuple(other_names))


def _key(name):
    """A name's key, or None for one that has none."""
    try:
        return name_key(name)
    except (TypeError, ValueError):
        return None
