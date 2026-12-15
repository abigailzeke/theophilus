"""DECIDE (day): one pass over a whole day once it has ended, before its
summary is written, the first time and each time after the summary went
stale. Its prompt is prompts/decide_day.txt.

Its input is the day's summary's, {"period": "day:20261207", "up_to":
"week"}: a request for rollups queues the pass in the day's place, and the
pass queues the day's summary with the same input once it is stored or
found unneeded, so that the chain goes on from there as before. The
summary's input also names the rows the pass left the day with, so that
a summary is never written from a row its pass did not read: one added
after the pass, by a wrap-up or a task retried in between, overtakes the
summary, as a row it read and a correction then superseded does, and the
next request queues a fresh pass.

    request ─▶ DECIDE (day) ─┬▶ UPDATE …   one for each profile
                             │             a further event changed
                             └▶ the day's summary

It is shown the day's rows, never cut: the day's live episodes that
joined no event and whose message the user sent, and the day's live
events, as what an episode may join, each with the profiles it changed;
with the profiles of the entities they concern, an event's being those it
changed, of the relationships among those entities, and of each
relationship an event changed. An episode whose message the agent sent is
not shown, so it joins no event. It returns further events, each resting
on at least two of those episodes, and joins, each of one of those
episodes to one of those events:

  {"events": [{"text", "episodes", "entities", "pairs"}],
   "joins": [{"episode", "event"}]}

An episode is named once at most, in one further event or in one join.

Code decides what is written. A further event takes the range of the
latest episode it rests on, by the start of the range and then by id, and
the period that range belongs to; its episodes join it; and each entity
and each pair it changed is recorded as a change, a pair that has no
relationship given one, as a session's DECIDE does. A join sets the
episode's event and nothing else: the event's range and text stay as they
were written, and no profile changes. Nothing is superseded: the output
has no way to name an event to supersede, and nothing here marks a row
superseded. The summaries of the periods its writes reach are marked
stale, the day's among them; then an UPDATE is queued for each profile a
further event changed, through the last such event, entities first and
then relationships, each by id, and the day's summary after them. The
UPDATEs belong to no consolidation and wait on nothing: one that fails
holds the summary back from nothing.

A day with no such episode, or with one and no event, holds nothing a
pass could act on: the pass is done with no call, and queues the day's
summary, which goes on as a summary does, whether the day is still due or
holds nothing now. A pass that fails holds its day, as a failed summary
does, until a request on another day, or retry_task, makes it pending
again.

Its own writes queue no second pass: what follows it is the day's
summary, and a request finds the day held until that is stored.

Every function runs inside a unit the caller opened."""

from ..prompts import render
from ..store.port import Event, Owner
from . import periods
from .checking import Reasons, a_list, a_text, is_id, quoted, same_keys, \
    shown
from .consolidation import UPDATE
from .decide import (
    check_entities,
    check_pairs,
    entity_profile,
    episode_block,
    event_block,
    latest_range,
    pair_profile,
    relationship_of,
)
from .periods import of_range
from .record import name_of, not_the_agents, parties, user_and_agent
from .rollups import DECIDE_DAY, TASK_KINDS, period_in_words, rows_read
from .staleness import mark_stale
from .tasks import Kind, KindError, Unneeded

# What the prompt gives when the day has no event.
NO_EVENT = "(None.)"

# The keys of a further event of the output, and of a join.
_EVENT = ("text", "episodes", "entities", "pairs")
_JOIN = ("episode", "event")


class _Day:
    """What the pass is shown, read from the record: the day, its live
    episodes that joined no event and whose message the user sent, and its
    live events, in the order they happened, each event with the owners it
    changed; and the entities they concern with the relationships among
    them and those the events changed."""

    def __init__(self, step):
        unit = step.unit
        try:
            self.period = periods.parse(step.input["period"])
        except (KeyError, TypeError, ValueError):
            raise KindError("the task's input names no period") from None
        if self.period.kind != "day":
            raise KindError(f"the task's input names {self.period.id}, which "
                            "is not a day")
        self.hour = unit.settings().day_start_hour
        rows = unit.period_rows([self.period.key])
        self.events = [row for row in rows if isinstance(row, Event)]
        self.episodes = not_the_agents(unit, [
            row for row in rows if not isinstance(row, Event)])
        self.changes = {event.id: unit.changes_of(event.id)
                        for event in self.events}
        ids = sorted({entity for episode in self.episodes
                      for entity in episode.entities} | {
            owner.id for changes in self.changes.values()
            for owner in changes if owner.kind == "entity"})
        relationships = {pair.id: pair for pair in (
            unit.relationships(among=ids) if ids else ())}
        for changes in self.changes.values():
            for owner in changes:
                if owner.kind == "relationship" and \
                        owner.id not in relationships:
                    relationships[owner.id] = unit.relationship(owner.id)
        self.entities = list(unit.entities(ids)) if ids else []
        self.relationships = [relationships[id]
                              for id in sorted(relationships)]
        self.unit = unit

    @property
    def to_act_on(self) -> bool:
        """Whether a pass could act on the day: it has two episodes of no
        event or more, which a further event may rest on, or one, which
        may join one of its events."""
        return len(self.episodes) >= 2 or bool(self.episodes and
                                                self.events)

    @property
    def episode_ids(self) -> list[int]:
        return [episode.id for episode in self.episodes]

    @property
    def event_ids(self) -> list[int]:
        return [event.id for event in self.events]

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

    def shown(self):
        """The name of every entity the prompt names, by id, and every
        relationship given, by id."""
        names = {entity.id: name_of(entity) for entity in self.entities}
        missing = sorted(set(self.members) - set(names))
        if missing:
            names |= {entity.id: name_of(entity)
                      for entity in self.unit.entities(missing)}
        return names, {pair.id: pair for pair in self.relationships}


def _summary(step) -> None:
    """Queues the day's summary, with the pass's own input and the rows
    the pass leaves the day with, those it read and those it wrote, which
    the summary may be written from and no other."""
    day = periods.parse(step.input["period"])
    step.queue(TASK_KINDS["day"], step.input | {
        "read": rows_read(step.unit.period_rows([day.key]))})


class DecideDay(Kind):
    """The kind of task that reads a whole day before its summary is
    written, for further events and for episodes that belong to one of
    its events."""

    name = DECIDE_DAY

    def build(self, step):
        """The prompt, with the day, its episodes of no event, its events,
        the profiles they concern and who the user and the agent are; and
        the schema of the IDs it may name. A day with nothing to act on is
        done with no call, and its summary is queued."""
        day = _Day(step)
        if not day.to_act_on:
            raise Unneeded(_summary)
        named = parties(step.unit)
        names, pairs = day.shown()
        prompt = render(
            "decide_day",
            period=period_in_words(day.period, day.hour),
            episodes="\n\n".join(episode_block(episode, names, day.hour)
                                 for episode in day.episodes),
            events="\n\n".join(
                event_block(event, day.changes[event.id], names, pairs,
                            day.hour)
                for event in day.events) or NO_EVENT,
            profiles="\n\n".join(
                [entity_profile(entity, named) for entity in day.entities]
                + [pair_profile(pair, names) for pair in day.relationships]),
            user=user_and_agent(named))
        return prompt, schema(day.episode_ids, day.event_ids,
                              day.entity_ids, day.members)

    def check(self, step, output):
        reasons = Reasons()
        if same_keys(output, "the output", ("events", "joins"), reasons):
            _check(output, _Day(step), reasons)
        return reasons.as_list()

    def store(self, step, output):
        """Writes each further event with its range, its period, its
        episodes and its changes, and each join; marks stale the summaries
        of the periods the writes reach; and queues an UPDATE for each
        profile a further event changed, then the day's summary."""
        unit = step.unit
        day = _Day(step)
        episodes = {episode.id: episode for episode in day.episodes}
        changed, through = [], {}
        for event in output["events"]:
            joined = [episodes[id] for id in event["episodes"]]
            start, end = latest_range(joined)
            period = of_range(start, end, day.hour).key
            stored = unit.add_event(start, end, period,
                                    event["text"].strip(), step.id)
            unit.join_event([episode.id for episode in joined], stored)
            owners = [Owner("entity", entity)
                      for entity in event["entities"]] + [
                Owner("relationship", relationship_of(step, first, second))
                for first, second in event["pairs"]]
            for owner in owners:
                unit.add_change(stored, owner)
                through[owner] = max(through.get(owner, stored), stored)
            # The event is a new row of its period, and each episode it
            # joins leaves the episodes of no event of its own.
            changed.append(period)
            changed += [episode.period for episode in joined]
        for join in output["joins"]:
            episode = episodes[join["episode"]]
            unit.join_event([episode.id], join["event"])
            changed.append(episode.period)
        mark_stale(unit, changed)
        for owner in sorted(through, key=lambda owner: (
                owner.kind != "entity", owner.id)):
            step.queue(UPDATE, {owner.kind: owner.id,
                                "through": through[owner]})
        _summary(step)


def schema(episode_ids: list[int], event_ids: list[int],
           entity_ids: list[int], member_ids: list[int]) -> dict:
    """The JSON Schema of the pass's output, with the IDs of the episodes,
    the events and the entities it may name, and the entities a pair may
    name. With fewer than two episodes it can make no further event, and
    with no event it can make no join."""
    member = {"type": "integer", "enum": member_ids}
    event = {
        "type": "object",
        "properties": {
            "text": {"type": "string", "minLength": 1},
            "episodes": {"type": "array", "minItems": 2, "items": {
                "type": "integer", "enum": episode_ids}},
            "entities": {"type": "array", "items": {
                "type": "integer", "enum": entity_ids}},
            "pairs": {"type": "array", "items": {
                "type": "array", "minItems": 2, "maxItems": 2,
                "items": member}},
        },
        "required": list(_EVENT),
        "additionalProperties": False,
    }
    join = {
        "type": "object",
        "properties": {
            "episode": {"type": "integer", "enum": episode_ids},
            "event": {"type": "integer", "enum": event_ids},
        },
        "required": list(_JOIN),
        "additionalProperties": False,
    }
    none = {"type": "array", "maxItems": 0}
    return {
        "type": "object",
        "properties": {
            "events": {"type": "array", "items": event}
            if len(episode_ids) >= 2 else none,
            "joins": {"type": "array", "items": join} if event_ids else none,
        },
        "required": ["events", "joins"],
        "additionalProperties": False,
    }


# The checks.


def _check(output, day, reasons):
    """Each further event has text with something to show and no NUL,
    rests on at least two episodes given, and names at least one profile:
    entities given, each once, or pairs of two distinct entities given, or
    a relationship given, each once. Each join names an episode given and
    an event given. No episode is named twice, in one event or across the
    events and the joins."""
    episodes, events = set(day.episode_ids), set(day.event_ids)
    entities = set(day.entity_ids)
    relationships = {frozenset((pair.first, pair.second))
                     for pair in day.relationships}
    taken = {}
    if a_list(output["events"], "events", reasons,
              "further events, each resting on at least two episodes from "
              "<episodes>, or an empty array"):
        for position, event in enumerate(output["events"]):
            _check_event(event, f"events[{position}]", episodes, entities,
                         relationships, taken, reasons)
    if a_list(output["joins"], "joins", reasons,
              "joins, each of an episode from <episodes> to an event from "
              "<events>, or an empty array"):
        for position, join in enumerate(output["joins"]):
            _check_join(join, f"joins[{position}]", episodes, events, taken,
                        reasons)


def _check_event(event, where, episodes, entities, relationships, taken,
                 reasons):
    if not same_keys(event, where, _EVENT, reasons):
        return
    path = where
    if a_text(event["text"], f"{where}.text", reasons,
              f"{where}.text must be the event's text, a string that holds "
              "more than white space"):
        path += f" ({quoted(event['text'])})"
    _check_rests_on(event["episodes"], where, path, episodes, taken,
                    reasons)
    named = check_entities(event["entities"], path, entities, reasons)
    named += check_pairs(event["pairs"], path, entities, relationships,
                         reasons)
    if not named and isinstance(event["entities"], list) and \
            isinstance(event["pairs"], list):
        reasons.add(f"{path} names no profile it changed; name at least "
                    "one entity in entities or one pair in pairs, or leave "
                    "the event out when it changed nothing")


def _check_rests_on(listed, where, path, episodes, taken, reasons):
    """A further event's episodes: at least two, each an episode given and
    named once."""
    if not isinstance(listed, list):
        reasons.add(f"{path}.episodes must be a JSON array of the IDs of at "
                    "least two episodes from <episodes>")
        return
    if len(listed) < 2:
        rests = "no episode" if not listed else "one episode"
        reasons.add(f"{path} rests on {rests}; a further event rests on at "
                    "least two episodes from <episodes>, which make a change "
                    "together that none of them made alone, so leave it out "
                    "or name every episode that makes the change")
    seen = set()
    for episode in listed:
        if not is_id(episode) or episode not in episodes:
            reasons.add(f"{path}.episodes names {shown(episode)}, which is "
                        "not the ID of an episode in <episodes>")
        elif episode in seen:
            reasons.add(f"{path}.episodes names episode {episode} twice")
        else:
            seen.add(episode)
            _take(episode, where, path, taken, reasons)


def _check_join(join, where, episodes, events, taken, reasons):
    if not same_keys(join, where, _JOIN, reasons):
        return
    episode, event = join["episode"], join["event"]
    if not is_id(episode) or episode not in episodes:
        reasons.add(f"{where}.episode names {shown(episode)}, which is not "
                    "the ID of an episode in <episodes>")
    else:
        _take(episode, where, where, taken, reasons)
    if not is_id(event) or event not in events:
        reasons.add(f"{where}.event names {shown(event)}, which is not the "
                    "ID of an event in <events>")


def _take(episode, where, path, taken, reasons):
    """An episode named once: by one further event or one join."""
    if episode in taken:
        reasons.add(f"{path} names episode {episode}, which {taken[episode]} "
                    "names too; an episode is named once, in one further "
                    "event or in one join")
    else:
        taken[episode] = where
