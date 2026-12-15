"""DECIDE: one segment's episodes, read with the profiles of the entities
they concern and of the relationships among those entities, and with the
events this consolidation has already written for those profiles,
returned as events: each with its text, the episodes that make it, and
the entities and pairs whose profiles it changed. Its prompt is
prompts/decide.txt.

Its input is its segment's, as EXTRACT's, with "extract", the EXTRACT
whose episodes it reads: {"segment": n, "segments": [[message ids], …],
"extract": id}. An episode that changed nothing joins no event, and an
output with no event is valid. An episode whose message the agent sent is
not given, so it joins no event, and a correction the agent states opens
no event.

Code decides what is written. An event takes the range of the latest
episode it rests on, by the start of the range and then by id, and the
period that range belongs to; its episodes join it; and each entity and
each pair it changed is recorded as a change. A pair that has no
relationship is given one, the lower id first.

A correction of the segment that a SELECT resolved adds what it touched:
the episode it replaced, the event that episode belongs to now, open to
replacement, that event's other live episodes, and the profiles it
changed, which join those given. The prompt then gains the section of
prompts/decide_corrections.txt, and each open event is replaced by exactly
one event of the output, which names it in "replaces" and names among its
episodes every correction that opened it:

  replaced episode  31, by 88
  open event        40, opened by 88
  its replacement   replaces 40,
                    episodes [88, …]

A replacing event takes the range of the latest correction that opened it
and states a time, otherwise the open event's own, since a correction
changes what is recorded of a thing and not when it happened. Storing it
marks the open event replaced, and the open event's period stale. A
segment with no resolved correction is given, asked and checked exactly as
before."""

from ..prompts import render, with_section
from ..store.port import Owner, Relationship
from .checking import Reasons, a_list, a_text, is_id, quoted, same_keys, \
    shown
from .consolidation import DECIDE, after_segment
from .corrections import resolved, states_a_time
from .periods import of_range
from .record import labelled, name_of, not_the_agents, parties, \
    profile_text
from .staleness import mark_stale
from .tasks import Kind, Unneeded
from .text import block, range_in_words

# What the prompt gives when this consolidation has written no event for
# the profiles given.
NO_EVENT = "(None.)"

# The heading of the prompt's own input, before which the instructions of
# the section of corrections go.
_INPUT = "\n\n# The episodes\n\n<episodes>\n"

# The keys of an event of the output, and the one an event may add when a
# correction is resolved.
_KEYS = ("text", "episodes", "entities", "pairs")
_REPLACES = "replaces"


class _Given:
    """What a DECIDE is given, read from the record: the segment's live
    episodes whose message the user sent, what its resolved corrections
    among them touched, the entities the episodes concern and the
    relationships among them, with the profiles each open event changed,
    and the live events this consolidation wrote for those profiles, in
    the order they happened, each with the owners it changed. A replaced
    episode is given only as what a correction replaced."""

    def __init__(self, step):
        unit = step.unit
        self.episodes = not_the_agents(unit, [
            episode for episode in unit.episodes_of_tasks(
                [step.input["extract"]]) if episode.replaced_by is None])
        self.resolved = resolved(unit, self.episodes)
        ids = sorted({entity for episode in self.episodes
                      for entity in episode.entities})
        relationships = list(unit.relationships(among=ids)) if ids else []
        opened = self.resolved.open_events.values()
        if opened:
            ids = sorted(set(ids) | {id for event in opened
                                     for id in event.owners("entity")})
            held = {pair.id for pair in relationships}
            relationships = sorted(relationships + [
                unit.relationship(id) for id in sorted({
                    id for event in opened
                    for id in event.owners("relationship")} - held)],
                key=lambda pair: pair.id)
        self.entities = list(unit.entities(ids)) if ids else []
        self.relationships = relationships
        owners = {Owner("entity", id) for id in ids} | {
            Owner("relationship", pair.id) for pair in self.relationships}
        events = []
        for event in unit.events_of_tasks(unit.task_ids(step.consolidation)):
            if event.replaced_by is not None:
                continue
            changes = unit.changes_of(event.id)
            if owners.intersection(changes):
                events.append((event, changes))
        self.events = sorted(events, key=lambda found: (
            found[0].start, found[0].end, found[0].id))
        self.unit = unit
        self.hour = unit.settings().day_start_hour

    @property
    def episode_ids(self) -> list[int]:
        return [episode.id for episode in self.episodes]

    @property
    def entity_ids(self) -> list[int]:
        return [entity.id for entity in self.entities]

    @property
    def members(self) -> list[int]:
        """The entities a pair may name: those given, and both of each
        relationship given."""
        return sorted(set(self.entity_ids) | {
            member for pair in self.relationships
            for member in (pair.first, pair.second)})

    def shown(self) -> tuple[dict[int, str], dict[int, Relationship]]:
        """What the prompt shows of the entities and the relationships it
        names: the name of every entity, by id, those given, both of each
        relationship given, and those the events so far changed, alone or
        in a pair; and every relationship given or changed by an event so
        far, by id."""
        names = {entity.id: name_of(entity) for entity in self.entities}
        pairs = {pair.id: pair for pair in self.relationships}
        wanted = set(self.members)
        for _, changes in self.events:
            for owner in changes:
                if owner.kind == "entity":
                    wanted.add(owner.id)
                    continue
                if owner.id not in pairs:
                    pairs[owner.id] = self.unit.relationship(owner.id)
                wanted.update((pairs[owner.id].first,
                               pairs[owner.id].second))
        missing = sorted(wanted - set(names))
        if missing:
            names |= {entity.id: name_of(entity)
                      for entity in self.unit.entities(missing)}
        return names, pairs


class Decide(Kind):
    """The kind of task that decides which episodes changed a profile."""

    name = DECIDE

    def build(self, step):
        """The prompt, with the segment's live episodes, the profiles they
        concern and the events so far, and, when a correction of the
        segment was resolved, what it touched; and the schema of the IDs it
        may name. A segment left with no episode to give, its episodes all
        the agent's or replaced after it was queued, has nothing to
        decide: it is done with no call, and what follows its segment is
        queued."""
        given = _Given(step)
        if not given.episodes:
            raise Unneeded(after_segment)
        named = parties(step.unit)
        names, pairs = given.shown()
        prompt = render(
            "decide",
            episodes="\n\n".join(episode_block(episode, names, given.hour)
                                 for episode in given.episodes),
            profiles="\n\n".join(
                [entity_profile(entity, named) for entity in given.entities]
                + [pair_profile(pair, names)
                   for pair in given.relationships]),
            events_so_far="\n\n".join(
                event_block(event, changes, names, pairs, given.hour)
                for event, changes in given.events) or NO_EVENT)
        if not given.resolved:
            return prompt, schema(given.episode_ids, given.entity_ids)
        prompt = with_section(
            prompt, _INPUT, render("decide_corrections"),
            render("decide_corrections_given", corrections=_corrections(
                given.resolved, names, pairs, given.hour)))
        return prompt, schema(given.episode_ids, given.entity_ids,
                              given.members,
                              list(given.resolved.open_events))

    def check(self, step, output):
        reasons = Reasons()
        if same_keys(output, "the output", ("events",), reasons) and \
                a_list(output["events"], "events", reasons, "events"):
            _check_events(output["events"], _Given(step), reasons)
        return reasons.as_list()

    def store(self, step, output):
        """Writes each event with its range, its period, its episodes and
        its changes, making the relationship of a pair that has none; an
        event that replaces an open event names it, and marks it replaced.
        Marks stale the summaries of the periods its rows belong to, and
        of each replaced event's, and queues what follows."""
        unit = step.unit
        given = _Given(step)
        episodes = {episode.id: episode for episode in given.episodes}
        changed = []
        for event in output["events"]:
            joined = [episodes[id] for id in event["episodes"]]
            older = given.resolved.open_events.get(event.get(_REPLACES))
            if older is None:
                start, end = latest_range(joined)
            else:
                start, end = _replacing_range(unit, older, episodes)
                changed.append(older.event.period)
            period = of_range(start, end, given.hour).key
            stored = unit.add_event(
                start, end, period, event["text"].strip(), step.id,
                replaces=None if older is None else older.event.id)
            unit.join_event([episode.id for episode in joined], stored)
            for entity in event["entities"]:
                unit.add_change(stored, Owner("entity", entity))
            for first, second in event["pairs"]:
                unit.add_change(stored, Owner("relationship", relationship_of(
                    step, first, second)))
            # The event is a new row of its period, and each episode it
            # joins leaves the episodes of no event of its own.
            changed.append(period)
            changed += [episode.period for episode in joined]
        mark_stale(unit, changed)
        after_segment(step)


def schema(episode_ids: list[int], entity_ids: list[int],
           member_ids: list[int] | None = None,
           open_events: list[int] | None = None) -> dict:
    """The JSON Schema of DECIDE's output, with the episode IDs and the
    entity IDs it may name. When a correction of the segment was resolved,
    a pair may also name both of a relationship given, member_ids, and an
    event may name in "replaces" an event open to replacement, or null."""
    entity = {"type": "integer", "enum": entity_ids}
    member = entity if member_ids is None else {"type": "integer",
                                                "enum": member_ids}
    properties = {
        "text": {"type": "string", "minLength": 1},
        "episodes": {"type": "array", "minItems": 1, "items": {
            "type": "integer", "enum": episode_ids}},
        "entities": {"type": "array", "items": entity},
        "pairs": {"type": "array", "items": {
            "type": "array", "minItems": 2, "maxItems": 2,
            "items": member}},
    }
    if open_events is not None:
        properties[_REPLACES] = {"anyOf": [
            {"type": "integer", "enum": open_events},
            {"type": "null"}]} if open_events else {"type": "null"}
    return {
        "type": "object",
        "properties": {"events": {"type": "array", "items": {
            "type": "object",
            "properties": properties,
            "required": list(_KEYS),
            "additionalProperties": False}}},
        "required": ["events"],
        "additionalProperties": False,
    }


def latest_range(episodes):
    """The range of the latest of these episodes, by the start of its
    range and then by id."""
    latest = max(episodes, key=lambda episode: (episode.start, episode.id))
    return latest.start, latest.end


def _replacing_range(unit, older, episodes):
    """The range of an event that replaces an open event: that of the
    latest correction that opened it and states a time; otherwise the open
    event's own."""
    stated = [episodes[id] for id in older.opened_by
              if states_a_time(unit, episodes[id])]
    if not stated:
        return older.event.start, older.event.end
    return latest_range(stated)


def relationship_of(step, first, second):
    """The id of the relationship of two entities, made, the lower id
    first, by this task when they have none."""
    first, second = sorted((first, second))
    for pair in step.unit.relationships(among=(first, second)):
        if (pair.first, pair.second) == (first, second):
            return pair.id
    return step.unit.add_relationship(first, second, step.id)


# The prompt's parts, which the day's pass shares.


def episode_block(episode, names, hour):
    """An episode as DECIDE and the day's pass give it: its id, its
    range, its kind and the entities it concerns, each by name and id."""
    return block("episode", [
        ("id", episode.id),
        ("time", range_in_words(episode.start, episode.end, hour)),
        ("kind", episode.kind),
        ("concerns", ", ".join(labelled(entity, names)
                               for entity in episode.entities)),
    ], episode.sentence)


def entity_profile(entity, named):
    """An entity's profile as it stands, with its id, its name and, for
    a party, its role."""
    attributes = [("entity", entity.id), ("name", name_of(entity))]
    role = named.role(entity.id)
    if role is not None:
        attributes.append(("role", role))
    return block("profile", attributes, profile_text(entity.profile),
                 laid_out=True)


def pair_profile(pair, names):
    """A relationship's profile as it stands, with its pair of ids and
    its two names."""
    return block("profile", [
        ("pair", f"{pair.first} {pair.second}"),
        ("names", f"{labelled(pair.first, names)} and "
                  f"{labelled(pair.second, names)}"),
    ], profile_text(pair.profile), laid_out=True)


def _changes(changes, names, pairs):
    """The profiles an event changed, as the prompt names them, in the
    order the changes were recorded."""
    shown_changes = []
    for owner in changes:
        if owner.kind == "entity":
            shown_changes.append(labelled(owner.id, names))
        else:
            pair = pairs[owner.id]
            shown_changes.append(f"{labelled(pair.first, names)} and "
                                 f"{labelled(pair.second, names)}")
    return "; ".join(shown_changes)


def _corrections(given, names, pairs, hour):
    """What the resolved corrections touched, as the prompt gives it: for
    each in turn, the episode it replaced, then, the first time it is
    reached, the event that episode belongs to now, open to replacement,
    with its other live episodes."""
    blocks, shown_events = [], set()
    for replaced in given.replaced:
        episode = replaced.episode
        blocks.append(block("replaced_episode", [
            ("id", episode.id),
            ("time", range_in_words(episode.start, episode.end, hour)),
            ("replaced_by", replaced.correction),
            ("event", "none" if replaced.event is None else replaced.event),
        ], episode.sentence))
        if replaced.event is None or replaced.event in shown_events:
            continue
        shown_events.add(replaced.event)
        opened = given.open_events[replaced.event]
        event = opened.event
        blocks.append(block("open_event", [
            ("id", event.id),
            ("time", range_in_words(event.start, event.end, hour)),
            ("changes", _changes(opened.changes, names, pairs)),
            ("opened_by", ", ".join(map(str, opened.opened_by))),
        ], event.text))
        blocks += [block("follower", [
            ("id", follower.id), ("event", event.id),
            ("time", range_in_words(follower.start, follower.end, hour)),
        ], follower.sentence) for follower in opened.followers]
    return "\n\n".join(blocks)


def event_block(event, changes, names, pairs, hour):
    """An event so far, with each profile it changed, in the order the
    changes were recorded."""
    return block("event", [
        ("id", event.id),
        ("time", range_in_words(event.start, event.end, hour)),
        ("changes", _changes(changes, names, pairs)),
    ], event.text)


# The checks.


def _check_events(events, given, reasons):
    """Each event has text with something to show and no NUL, episodes
    from those given, each once, none already joined and none in two
    events, and names at least one profile: entities given, each once, or
    pairs of two distinct entities given, or a relationship given, each
    once. When a correction was resolved, an event may name in "replaces"
    an event open to replacement, and each open event is replaced by
    exactly one."""
    episodes = set(given.episode_ids)
    joined = {episode.id for episode in given.episodes
              if episode.event is not None}
    entities = set(given.entity_ids)
    relationships = {frozenset((pair.first, pair.second))
                     for pair in given.relationships}
    taken, replaced = {}, {}
    for position, event in enumerate(events):
        path = f"events[{position}]"
        fields = event
        if given.resolved and isinstance(event, dict) and _REPLACES in event:
            fields = {key: value for key, value in event.items()
                      if key != _REPLACES}
        if not same_keys(fields, path, _KEYS, reasons):
            continue
        if a_text(event["text"], f"{path}.text", reasons,
                  f"{path}.text must be the event's text, a string that "
                  "holds more than white space"):
            path += f" ({quoted(event['text'])})"
        _check_episodes(event["episodes"], path, position, episodes, joined,
                        taken, reasons)
        named = check_entities(event["entities"], path, entities, reasons)
        named += check_pairs(event["pairs"], path, entities, relationships,
                              reasons)
        if not named and isinstance(event["entities"], list) and \
                isinstance(event["pairs"], list):
            reasons.add(f"{path} names no profile it changed; name at least "
                        "one entity in entities or one pair in pairs, or "
                        "leave the event out when it changed nothing")
        if fields is not event and event[_REPLACES] is not None:
            _check_replaces(event, path, position, given.resolved, replaced,
                            reasons)
    for id in given.resolved.open_events:
        if id not in replaced:
            reasons.add(
                f"event {id} in <corrections> is open, and no event "
                f'supersedes it; return one event with "replaces": {id}, '
                "which states that event as it now stands and names the "
                "corrections that opened it")


def _check_replaces(event, path, position, given, replaced, reasons):
    """An event replaces only an event open to replacement, which no other
    event of the output replaces, and names among its episodes every
    correction that opened it."""
    older = event[_REPLACES]
    if not is_id(older) or older not in given.open_events:
        reasons.add(f"{path}.replaces names {shown(older)}, which is not the "
                    "ID of an open event in <corrections>")
        return
    if older in replaced:
        reasons.add(f"{path} supersedes event {older}, which "
                    f"events[{replaced[older]}] supersedes too; an open "
                    "event is superseded by one event")
        return
    replaced[older] = position
    listed = event["episodes"] if isinstance(event["episodes"], list) else []
    for correction in given.open_events[older].opened_by:
        if correction not in listed:
            reasons.add(f"{path} supersedes event {older}, and must name "
                        f"among its episodes episode {correction}, the "
                        "correction that opened it")


def _check_episodes(listed, path, position, episodes, joined, taken,
                    reasons):
    if not isinstance(listed, list) or not listed:
        reasons.add(f"{path}.episodes must be a JSON array of at least one "
                    "episode ID from <episodes>")
        return
    seen = set()
    for episode in listed:
        if not is_id(episode) or episode not in episodes:
            reasons.add(f"{path}.episodes names {shown(episode)}, which is "
                        "not the ID of an episode in <episodes>")
            continue
        if episode in seen:
            reasons.add(f"{path}.episodes names episode {episode} twice")
        elif episode in joined:
            reasons.add(f"{path}.episodes names episode {episode}, which "
                        "already belongs to an event")
        elif episode in taken:
            reasons.add(f"{path}.episodes names episode {episode}, which "
                        f"events[{taken[episode]}] names too; an episode "
                        "joins one event at most")
        else:
            taken[episode] = position
        seen.add(episode)


def check_entities(listed, path, entities, reasons):
    """How many of the entities listed are given, each once."""
    if not isinstance(listed, list):
        reasons.add(f"{path}.entities must be a JSON array of the IDs of "
                    "entities whose profile the event changed, or an empty "
                    "array")
        return 0
    seen = set()
    for entity in listed:
        if not is_id(entity) or entity not in entities:
            reasons.add(f"{path}.entities names {shown(entity)}, which is "
                        "not the ID of an entity with a profile in "
                        "<profiles>")
        elif entity in seen:
            reasons.add(f"{path}.entities names entity {entity} twice")
        else:
            seen.add(entity)
    return len(seen)


def check_pairs(listed, path, entities, relationships, reasons):
    """How many of the pairs listed are two distinct entities given, or the
    two of a relationship given, each pair once, whichever way round."""
    if not isinstance(listed, list):
        reasons.add(f"{path}.pairs must be a JSON array of pairs of entity "
                    "IDs, [A, B], whose relationship the event changed, or "
                    "an empty array")
        return 0
    seen = set()
    for pair in listed:
        if not (isinstance(pair, list) and len(pair) == 2
                and all(is_id(entity) for entity in pair)):
            reasons.add(f"{path}.pairs holds {shown(pair)}; each pair must "
                        "be two entity IDs, [A, B]")
        elif pair[0] == pair[1]:
            reasons.add(f"{path}.pairs holds {shown(pair)}, an entity paired "
                        "with itself; a pair is two entities")
        elif not set(pair) <= entities and \
                frozenset(pair) not in relationships:
            reasons.add(f"{path}.pairs holds {shown(pair)}; both must be IDs "
                        "of entities with a profile in <profiles>")
        elif frozenset(pair) in seen:
            reasons.add(f"{path}.pairs names the pair {shown(pair)} twice")
        else:
            seen.add(frozenset(pair))
    return len(seen)
