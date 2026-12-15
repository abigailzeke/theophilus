"""PATTERN: what was told of each entity on two or more days of one week,
found once the week has ended, before its summary is written, the first
time and each time after the summary went stale. Its prompt is
prompts/pattern.txt.

Its input is the week's summary's, {"period": "week:20261207", "up_to":
"month"}: a request for rollups queues the step in the week's place, and
the step queues the week's summary with the same input once it is stored
or found unneeded, so that the chain goes on from there as before. The
summary's input also names the rows the step read, so that a summary is
never written from a row its step did not read: one added after the step,
by a wrap-up or a task retried in between, overtakes the summary, as a row
it read and a correction then superseded does, and the next request finds
the week's patterns again first.

It is shown the week's episodes themselves, never cut: the live episodes
that belong to the week or to one of its days and whose message the user
sent, whether or not they joined an event, each of an event under that
event, and the others after them; with the week's live events, and the
event each of its episodes joined, as it stands now, whatever period that
event belongs to. An episode whose message the agent sent is not shown,
so no pattern rests on it. Each episode is given with the day its range
starts in, by which its day is counted. It returns patterns, each tied to
one entity and resting on at least two of those episodes, which concern
that entity and start on at least two different days:

  {"patterns": [{"entity", "text", "episodes"}]}

A pattern states what was told, so an episode is one telling, whatever
days its range runs over: a weekend told once counts for the day it
starts on alone.

Code decides what is written, in this order, which the store enforces:
the week's live patterns are read, then each is marked superseded by this
task, and then the patterns found are written, live. A pattern is never
edited or removed. Two patterns are the same when they are tied to the
same entity and rest on the same episodes, and an output that holds one
twice is refused. An UPDATE is queued for each entity whose patterns of
the week are not the same as before, by that test, and for no other,
entities by id, naming this task, so that it is shown the patterns found
and those this task superseded; then the week's summary. The UPDATEs
belong to no consolidation and wait on nothing: one that fails holds the
summary back from nothing.

    request ─▶ PATTERN ─┬▶ UPDATE …   one for each entity whose
                        │             patterns of the week changed
                        └▶ the week's summary

A week whose episodes shown start on fewer than two days holds nothing a
pattern could rest on: the step is done with no call, the week's earlier
patterns are superseded with none in their place, and what follows is
queued as above. So is a week that holds nothing now, which is never due
and never summarised: a request queues its step when it still has live
patterns, and its summary then ends with no call. A step that fails holds
its week, as a failed summary does, until a request on another day, or
retry_task, makes it pending again.

Every function runs inside a unit the caller opened."""

from ..prompts import render
from ..store.port import Event
from . import periods
from .checking import Reasons, a_list, a_text, is_id, quoted, same_keys, \
    shown
from .consolidation import UPDATE
from .names import has_line_break
from .record import current_event, labelled, name_of, not_the_agents, \
    parties, user_and_agent
from .rollups import PATTERN, TASK_KINDS, period_in_words, read_rows, \
    rows_read, week_keys
from .tasks import Kind, KindError, Unneeded
from .text import block, day_in_words, range_in_words
from .times import day_of

# The longest a pattern's text may be, in characters, once its ends are
# trimmed: one line, which a week's row in retrieval and a profile's
# rewrite show.
LENGTH = 400

# What the prompt gives when the week has no event, or no episode of no
# event.
NONE = "(None.)"

# The keys of a pattern of the output.
_KEYS = ("entity", "text", "episodes")


def _happened(row):
    """A row's place in the order rows happened: by the start of its
    range, then by its end, then by id."""
    return row.start, row.end, row.id


class _Week:
    """What the step is shown, read from the record: the week, its live
    episodes whose message the user sent, joined or not, each with the day
    its range starts in; the events they joined, as each stands now, and
    the week's own live events; and the entities the episodes concern."""

    def __init__(self, step):
        unit = step.unit
        try:
            self.period = periods.parse(step.input["period"])
        except (KeyError, TypeError, ValueError):
            raise KindError("the task's input names no period") from None
        if self.period.kind != "week":
            raise KindError(f"the task's input names {self.period.id}, which "
                            "is not a week")
        self.hour = unit.settings().day_start_hour
        keys = week_keys(self.period)
        self.episodes = not_the_agents(unit, unit.episodes_of_periods(keys))
        self.days = {episode.id: day_of(episode.start, self.hour)
                     for episode in self.episodes}
        held = unit.period_rows(keys)
        self.holds = bool(held)
        events = {row.id: row for row in held if isinstance(row, Event)}
        self.under: dict[int, list] = {}
        self.alone = []
        for episode in self.episodes:
            if episode.event is None:
                self.alone.append(episode)
                continue
            event = current_event(unit, episode.event)
            events.setdefault(event.id, event)
            self.under.setdefault(event.id, []).append(episode)
        self.events = sorted(events.values(), key=_happened)
        ids = sorted({entity for episode in self.episodes
                      for entity in episode.entities})
        self.entities = list(unit.entities(ids)) if ids else []
        self.unit = unit

    @property
    def to_act_on(self) -> bool:
        """Whether a pattern could rest on the week: it holds something,
        and its episodes start on two days or more. A week that holds
        nothing is never summarised, so no pattern of it is found, even
        when its episodes, each joined to an event of another period, start
        on two days."""
        return self.holds and len(set(self.days.values())) >= 2

    @property
    def episode_ids(self) -> list[int]:
        return [episode.id for episode in self.episodes]

    @property
    def entity_ids(self) -> list[int]:
        return [entity.id for entity in self.entities]

    def names(self) -> dict[int, str]:
        return {entity.id: name_of(entity) for entity in self.entities}


def _follow(step, earlier) -> None:
    """What follows the step: an UPDATE for each entity whose patterns of
    the week, live now, are not the same as earlier, by id; then the
    week's summary, with the step's own input and the rows it read, which
    the summary may be written from and no other."""
    week = periods.parse(step.input["period"])
    for entity in changed(earlier, step.unit.patterns([week.first_day])):
        step.queue(UPDATE, {"entity": entity, "through": None,
                            "patterns": step.id})
    step.queue(TASK_KINDS["week"], step.input | {
        "read": rows_read(read_rows(step.unit, week))})


def changed(earlier, found) -> list[int]:
    """The entities, by id, whose patterns differ between two sets of a
    week's patterns: two patterns are the same when they are tied to the
    same entity and rest on the same episodes, whatever their words."""
    def kept(patterns):
        held = {}
        for pattern in patterns:
            held.setdefault(pattern.entity, set()).add(
                frozenset(pattern.episodes))
        return held

    before, after = kept(earlier), kept(found)
    return sorted(entity for entity in before.keys() | after.keys()
                  if before.get(entity) != after.get(entity))


def _found_none(step) -> None:
    """A week with nothing a pattern could rest on: its earlier patterns
    read, then superseded with none in their place, and what follows
    queued."""
    week = periods.parse(step.input["period"])
    earlier = step.unit.patterns([week.first_day])
    step.unit.replace_patterns(week.first_day, step.id)
    _follow(step, earlier)


class Pattern(Kind):
    """The kind of task that finds what was told of each entity on two or
    more days of a week, before the week's summary is written."""

    name = PATTERN

    def build(self, step):
        """The prompt, with the week, its events with the episodes that
        joined them, its episodes of no event, and who the user and the
        agent are; and the schema of the IDs it may name. A week that holds
        nothing, or whose episodes start on fewer than two days, is done
        with no call: its earlier patterns are superseded, and what follows
        is queued."""
        week = _Week(step)
        if not week.to_act_on:
            raise Unneeded(_found_none)
        names = week.names()
        prompt = render(
            "pattern",
            period=period_in_words(week.period, week.hour),
            events="\n\n".join(
                "\n\n".join([_event_block(event, week.hour)] + [
                    _episode_block(episode, event.id, week, names)
                    for episode in week.under.get(event.id, ())])
                for event in week.events) or NONE,
            episodes="\n\n".join(_episode_block(episode, None, week, names)
                                 for episode in week.alone) or NONE,
            user=user_and_agent(parties(step.unit)),
            limit_characters=f"{LENGTH:,}")
        return prompt, schema(week.episode_ids, week.entity_ids)

    def check(self, step, output):
        reasons = Reasons()
        if same_keys(output, "the output", ("patterns",), reasons):
            _check(output, _Week(step), reasons)
        return reasons.as_list()

    def store(self, step, output):
        """Reads the week's live patterns, marks each superseded by this
        task, writes each pattern found, and queues an UPDATE for each
        entity whose patterns changed, then the week's summary."""
        unit = step.unit
        week = periods.parse(step.input["period"])
        earlier = unit.patterns([week.first_day])
        unit.replace_patterns(week.first_day, step.id)
        for pattern in output["patterns"]:
            unit.add_pattern(pattern["entity"], week.first_day,
                             pattern["text"].strip(), pattern["episodes"],
                             step.now, step.id)
        _follow(step, earlier)


def schema(episode_ids: list[int], entity_ids: list[int]) -> dict:
    """The JSON Schema of the step's output, with the IDs of the episodes
    and of the entities it may name."""
    pattern = {
        "type": "object",
        "properties": {
            "entity": {"type": "integer", "enum": entity_ids},
            "text": {"type": "string", "minLength": 1, "maxLength": LENGTH},
            "episodes": {"type": "array", "minItems": 2, "items": {
                "type": "integer", "enum": episode_ids}},
        },
        "required": list(_KEYS),
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "properties": {"patterns": {"type": "array", "items": pattern}},
        "required": ["patterns"],
        "additionalProperties": False,
    }


# What the prompt shows.


def _event_block(event, hour):
    """An event as the step is shown it: its id and its range."""
    return block("event", [
        ("id", event.id),
        ("time", range_in_words(event.start, event.end, hour))], event.text)


def _episode_block(episode, event, week, names):
    """An episode as the step is shown it: its id, its range, the day it
    counts for, the day its range starts in, its kind, the event it
    joined, as it stands now, when it joined one, and the entities it
    concerns, each by name and id."""
    attributes = [
        ("id", episode.id),
        ("time", range_in_words(episode.start, episode.end, week.hour)),
        ("day", day_in_words(week.days[episode.id])),
        ("kind", episode.kind)]
    if event is not None:
        attributes.append(("event", event))
    attributes.append(("concerns", ", ".join(
        labelled(entity, names) for entity in episode.entities)))
    return block("episode", attributes, episode.sentence)


# The checks.


def _check(output, week, reasons):
    """Each pattern is tied to one entity given, has text with something
    to show and no NUL, on one line, within its length, and rests on at
    least two episodes given, each named once, each concerning its entity,
    that start on at least two different days. No two patterns are tied
    to the same entity and rest on the same episodes."""
    if not a_list(output["patterns"], "patterns", reasons,
                  "patterns, each of one entity resting on at least two "
                  "episodes on at least two days, or an empty array"):
        return
    episodes = {episode.id: episode for episode in week.episodes}
    entities = set(week.entity_ids)
    seen = {}
    for position, pattern in enumerate(output["patterns"]):
        where = f"patterns[{position}]"
        if not same_keys(pattern, where, _KEYS, reasons):
            continue
        path = where
        if _text(pattern["text"], where, reasons):
            path += f" ({quoted(pattern['text'])})"
        entity = pattern["entity"]
        if not is_id(entity) or entity not in entities:
            reasons.add(f"{path}.entity names {shown(entity)}, which is not "
                        "the ID of an entity that an episode given concerns")
            entity = None
        rested = _check_rests_on(pattern["episodes"], path, entity,
                                 episodes, week, reasons)
        if entity is None or rested is None:
            continue
        same = seen.get((entity, rested))
        if same is not None:
            reasons.add(f"{path} is tied to the same entity and rests on the "
                        f"same episodes as {same}; a pattern is stated once, "
                        "so leave one of them out")
        else:
            seen[(entity, rested)] = where


def _text(text, where, reasons):
    """A pattern's text: something to show and no NUL, on one line, within
    its length."""
    if not a_text(text, f"{where}.text", reasons,
                  f"{where}.text must be the pattern's text, a string that "
                  "holds more than white space"):
        return False
    if has_line_break(text):
        reasons.add(f"{where}.text ({quoted(text)}) holds a line break; "
                    "write a pattern on one line, and two patterns as two")
    elif len(text.strip()) > LENGTH:
        reasons.add(f"{where}.text is {len(text.strip()):,} characters long, "
                    f"over its limit of {LENGTH:,}; shorten it")
    return True


def _check_rests_on(listed, path, entity, episodes, week, reasons):
    """A pattern's episodes: at least two, each given, named once and
    concerning its entity, starting on at least two days. Gives them as
    a frozenset when every one is an episode given, and None otherwise."""
    if not isinstance(listed, list):
        reasons.add(f"{path}.episodes must be a JSON array of the IDs of at "
                    "least two episodes given, on at least two days")
        return None
    whole, seen = True, set()
    for id in listed:
        if not is_id(id) or id not in episodes:
            reasons.add(f"{path}.episodes names {shown(id)}, which is not "
                        "the ID of an episode given")
            whole = False
        elif id in seen:
            reasons.add(f"{path}.episodes names episode {id} twice")
        else:
            seen.add(id)
            if entity is not None and entity not in episodes[id].entities:
                reasons.add(f"{path}.episodes names episode {id}, which "
                            f"does not concern entity {entity}; a pattern "
                            "rests only on episodes that concern its entity")
    if len(listed) < 2:
        rests = "no episode" if not listed else "one episode"
        reasons.add(f"{path} rests on {rests}; a pattern rests on at least "
                    "two episodes, on at least two days, so leave it out or "
                    "name every episode it counts")
    elif whole and len({week.days[id] for id in seen}) < 2:
        reasons.add(f"{path} rests on episodes that all start on one day; a "
                    "pattern is what was told of at least two different days, "
                    "each episode counted for the day its range starts in, so "
                    "leave it out")
    return frozenset(seen) if whole else None
