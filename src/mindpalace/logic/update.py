"""UPDATE: one profile rewritten whole to take in its new events, within its
limit, with its index line. Its prompt is prompts/update.txt.

Its input is {"entity": id, "through": event} or {"relationship": id,
"through": event}: the profile, and the last event of its consolidation
that it takes in, or None when it takes in none. Its new events are the
live events that changed the profile after the last it includes, up to
through and no further, so that it never takes in an event of a
consolidation that has not reached it:

  events of the profile   3  5  8  9
  last it includes        3
  through                       8
  new events                 5  8

A profile that took in an event since replaced is also given each such
event whose line of replacements, up to through, ends at an event newer
than the last the profile includes, with that event, and the prompt gains
the section of prompts/update_replaced.txt. An
entity that an episode replaced by a correction of its consolidation
concerns is also given each such episode with its correction, followed by
every correction that has replaced that correction since, to the live end
of its line, and the prompt gains the section of
prompts/update_corrected.txt. Either may leave nothing in the profile
standing: an output with every part empty is then taken, and the profile
is stored empty.

An UPDATE that belongs to no consolidation, as each one the day's pass
queues, reads no consolidation: it takes in its new events and the
replacements of the events it took in, and no correction.

An entity's UPDATE that a week's pattern step queued names that step:
{"entity": id, "through": None, "patterns": task}. It is given the
entity's live patterns of the week the step read, and those of the
entity's that the step superseded, each by the mark it carries, and the
prompt gains the section of prompts/update_patterns.txt. The patterns
count as something taken in, so such an UPDATE runs with no new event,
and superseded patterns may leave nothing in the profile standing:

  entity 2's patterns of the week of Mon 7 Dec
    9    written by task 31, marked superseded by task 40
    12   written by task 40, live
  task 40's UPDATE of entity 2: given 12, and 9 as superseded

An UPDATE with nothing to take in, no new event, replacement, correction
or pattern, has nothing to do, and is done with no call. One that finds
nothing to take in when it stores fails, and nothing of it is stored.

A profile has three parts, facts, state and essence, and a relationship's
a fourth, what each does for the other. It is stored written out, a
heading for each part and a line for each statement, and must fit within
its limit at four characters a token:

  ## Facts

  - Alex Moreau moved to Westbury.

  ## State

  Nothing recorded.

The profile before it is kept as history, with the time of the change and
the last event the new profile includes: the latest it takes in, a
replacement counted as taken in, or, when it takes in none, the last it
already included, which is none for an owner no event has changed."""

from datetime import date
from typing import NamedTuple

from ..prompts import break_structure, render, with_section
from ..store.port import Episode, Event, Owner, Pattern
from .checking import (
    INDEX_LINE_LENGTH,
    Reasons,
    a_text,
    index_line,
    quoted,
    same_keys,
)
from .consolidation import UPDATE
from .names import has_line_break
from .record import labelled, name_of, parties, profile_text
from .settings import CHARACTERS_PER_TOKEN, in_force, tokens
from .tasks import Kind, KindError, Unneeded
from .text import block, day_in_words, one_line, range_in_words

# A profile's parts, by key and heading. A relationship's profile has a
# fourth, what each of the two does for the other.
PARTS = (("facts", "Facts"), ("state", "State"), ("essence", "Essence"))
RELATIONSHIP_PART = ("for_each_other", "What each does for the other")

# What an empty part is written as.
NOTHING = "Nothing recorded."

# What the prompt gives when there is no new event.
NO_EVENT = "(None.)"

# What the prompt gives for an owner with no index line yet.
NO_INDEX_LINE = "(none yet)"

# The heading of the prompt's own input, before which the instructions of
# each section go.
_INPUT = "\n\n# The profile to rewrite\n\n<subject>\n"


def parts(relationship: bool) -> tuple[tuple[str, str], ...]:
    """The parts of a profile, by key and heading, for an entity or a
    relationship."""
    return PARTS + ((RELATIONSHIP_PART,) if relationship else ())


def written_out(output: dict, relationship: bool) -> str:
    """A checked output's profile as it is stored: a heading for each part,
    then a line for each statement, or the line that says it holds
    nothing."""
    sections = []
    for key, heading in parts(relationship):
        lines = [f"- {line.strip()}" for line in output[key]] or [NOTHING]
        sections.append(f"## {heading}\n\n" + "\n".join(lines))
    return "\n\n".join(sections)


def last_included(taken: list[int], held: int | None) -> int | None:
    """The last event a profile includes once it is rewritten: the latest
    of the events it takes in, by id, or, when it takes in none, the last
    it already included, None for an owner no event has changed."""
    return max(taken, default=held)


class _Subject:
    """Whose profile an UPDATE rewrites: its owner and its row, the line
    that names it in the prompt, and its limit in tokens."""

    def __init__(self, step):
        unit = step.unit
        named = parties(unit)
        limits = in_force(unit.settings())
        if "entity" in step.input:
            self.owner = Owner("entity", step.input["entity"])
            found = unit.entities([self.owner.id])
            if not found:
                raise KindError("the entity whose profile this is is not in "
                                "the record")
            [self.row] = found
            line = f"An entity: {name_of(self.row)} [{self.row.id}]"
            role = named.role(self.row.id)
            if role is not None:
                line += f", {role}"
            if self.row.other_names:
                line += f" (also: {', '.join(self.row.other_names)})"
            self.limit = {named.agent: limits.agent_profile_tokens,
                          named.user: limits.user_profile_tokens}.get(
                self.row.id, limits.profile_tokens)
            self.relationship = False
        else:
            self.owner = Owner("relationship", step.input["relationship"])
            self.row = unit.relationship(self.owner.id)
            if self.row is None:
                raise KindError("the relationship whose profile this is is "
                                "not in the record")
            pair = (self.row.first, self.row.second)
            names = {entity.id: name_of(entity)
                     for entity in unit.entities(pair)}
            line = (f"A relationship: between "
                    f"{labelled(self.row.first, names)} and "
                    f"{labelled(self.row.second, names)}")
            parties_pair = set(pair) == {named.agent, named.user}
            if parties_pair:
                line += ", the agent and the user"
            self.limit = limits.parties_profile_tokens if parties_pair \
                else limits.profile_tokens
            self.relationship = True
        self.line = one_line(line)

    @property
    def text(self) -> str:
        """The subject as the prompt gives it: the line that names it, then
        its index line, with every tag in a name or the index line
        broken."""
        return break_structure(f"{self.line}\nIndex line: "
                               f"{self.row.index_line or NO_INDEX_LINE}")


def _new_events(step, subject):
    """The profile's new events: live, after the last it includes and up
    to the input's through, in the order they happened."""
    through = step.input["through"]
    if through is None:
        return []
    held = subject.row.last_event or 0
    return sorted((event for event in step.unit.events_changing(
        subject.owner) if event.replaced_by is None
        and held < event.id <= through), key=_happened)


class _Replacement(NamedTuple):
    """An event the profile took in that has been replaced since: the old
    event, the event that replaces it now, and every event from the old
    one's replacement to that one, by id."""
    old: Event
    new: Event
    line: tuple[int, ...]


def _replaced(step, subject):
    """The events the profile took in, up to the last it includes, whose
    line of replacements, followed up to the input's through, ends at an
    event newer than the last the profile includes: each with that event,
    the end of its line, whichever profiles the events after it changed.
    Of the events of one line that the profile took in, the latest is
    given, since the profile already holds what replaced the earlier ones.
    In the order the old events happened."""
    through = step.input["through"]
    if through is None:
        return []
    unit, held = step.unit, subject.row.last_event or 0
    ends: dict[int, _Replacement] = {}
    for event in unit.events_changing(subject.owner):
        if event.id > held or event.replaced_by is None \
                or event.replaced_by > through:
            continue
        line = [unit.event(event.replaced_by)]
        while line[-1].replaced_by is not None and \
                line[-1].replaced_by <= through:
            line.append(unit.event(line[-1].replaced_by))
        end = line[-1]
        if end.id <= held:
            continue
        given = ends.get(end.id)
        if given is None or given.old.id < event.id:
            ends[end.id] = _Replacement(event, end,
                                        tuple(newer.id for newer in line))
    return sorted(ends.values(), key=lambda item: _happened(item.old))


class _Correction(NamedTuple):
    """An episode that a correction replaced, and that correction."""
    old: Episode
    correction: Episode


def _corrected(step, subject):
    """The episodes the entity concerns that the corrections of this
    task's consolidation replaced, each with its correction, and each
    correction followed to the live end of its line: every correction that
    has replaced it since, by whatever consolidation, finished or not, with
    the correction it replaced, whichever entities each concerns. So a
    profile never takes in a correction without what has replaced it. In
    the order the old episodes happened; none for a relationship, and none
    for an UPDATE that belongs to no consolidation."""
    if subject.relationship or step.consolidation is None:
        return []
    unit = step.unit
    found = {}
    for fix in unit.episodes_of_tasks(unit.task_ids(step.consolidation)):
        if fix.replaces is None:
            continue
        old = unit.episode(fix.replaces)
        if subject.owner.id not in old.entities:
            continue
        # Each episode is replaced once, so a line met again from an
        # earlier start is already followed from here on.
        while fix is not None and old.id not in found:
            found[old.id] = _Correction(old, fix)
            old, fix = fix, (None if fix.replaced_by is None
                             else unit.episode(fix.replaced_by))
    return sorted(found.values(), key=lambda item: _happened(item.old))


class _Patterns(NamedTuple):
    """The patterns an entity's UPDATE takes in: the entity's live
    patterns of the week whose patterns a pattern step found, and those of
    the entity's that the step superseded, each by id."""
    week: date
    live: tuple[Pattern, ...]
    superseded: tuple[Pattern, ...]


def _patterns(step, subject):
    """The patterns of the week the input's pattern step read, for an
    entity: its live ones, whichever step wrote them, and those the step
    superseded, by the mark each carries. None for an UPDATE that names no
    pattern step, for a relationship, which has no patterns, and when the
    step neither found nor superseded a pattern of the entity's."""
    task = step.input.get("patterns")
    if task is None or subject.relationship:
        return None
    entity = subject.owner.id
    mine = [pattern for pattern in step.unit.patterns(
        None, [entity], replaced=True) if task in (pattern.task,
                                                   pattern.replaced_by)]
    if not mine:
        return None
    week = mine[0].week
    found = step.unit.patterns([week], [entity], replaced=True)
    live = tuple(pattern for pattern in found if pattern.replaced_by is None)
    superseded = tuple(pattern for pattern in found
                       if pattern.replaced_by == task)
    return _Patterns(week, live, superseded) if live or superseded else None


def _happened(row):
    """A row's place in the order rows happened: by the start of its
    range, then by its end, then by id."""
    return row.start, row.end, row.id


class _TakenIn(NamedTuple):
    """What an UPDATE takes in: its new events, the events it took in that
    have been replaced since, the episodes corrected that its entity
    concerns, and the patterns of a week, or None."""
    events: list
    replaced: list
    corrected: list
    patterns: _Patterns | None

    def __bool__(self) -> bool:
        return bool(self.events or self.replaced or self.corrected
                    or self.patterns)

    @property
    def may_be_empty(self) -> bool:
        """Whether the profile may be left with no statement: when a
        replacement, a correction or a superseded pattern may leave
        nothing in it standing."""
        return bool(self.replaced or self.corrected or (
            self.patterns is not None and self.patterns.superseded))

    def last(self, held: int | None) -> int | None:
        """The last event the profile includes once it is rewritten, each
        replacement counted as taken in."""
        return last_included(
            [event.id for event in self.events]
            + [id for item in self.replaced for id in item.line], held)


def _taken_in(step, subject) -> _TakenIn:
    return _TakenIn(_new_events(step, subject), _replaced(step, subject),
                    _corrected(step, subject), _patterns(step, subject))


def _replacements(replaced, hour):
    """The replaced events as the prompt gives them: each old event, then
    the event that replaces it now."""
    blocks = []
    for item in replaced:
        old, new = item.old, item.new
        blocks.append(block("old_event", [
            ("id", old.id), ("time", _time(old, hour)),
            ("replaced_by", new.id)], old.text))
        blocks.append(block("new_event", [
            ("id", new.id), ("time", _time(new, hour)),
            ("replaces", old.id)], new.text))
    return "\n\n".join(blocks)


def _corrections(corrected, hour):
    """The corrected episodes as the prompt gives them: each old episode,
    then the correction that replaced it."""
    blocks = []
    for item in corrected:
        old, fix = item.old, item.correction
        blocks.append(block("old_episode", [
            ("id", old.id), ("time", _time(old, hour)),
            ("replaced_by", fix.id)], old.sentence))
        blocks.append(block("correction", [
            ("id", fix.id), ("time", _time(fix, hour)),
            ("replaces", old.id)], fix.sentence))
    return "\n\n".join(blocks)


def _week_patterns(patterns):
    """A week's patterns as the prompt gives them: each live one, then each
    superseded one, each with its id and its week."""
    first = patterns.week
    last = date.fromordinal(first.toordinal() + 6)
    week = f"{day_in_words(first)} to {day_in_words(last)}"
    return "\n\n".join(
        [block("pattern", [("id", pattern.id), ("week", week)], pattern.text)
         for pattern in patterns.live]
        + [block("superseded_pattern", [("id", pattern.id), ("week", week)],
                 pattern.text) for pattern in patterns.superseded])


def _time(row, hour):
    """A row's range as the prompt words it."""
    return range_in_words(row.start, row.end, hour)


class Update(Kind):
    """The kind of task that rewrites one profile."""

    name = UPDATE

    def build(self, step):
        """The prompt, with the subject, its profile as it stands, its new
        events and its limit, the events it took in that have been
        replaced since, the episodes corrected that it concerns and a
        week's patterns, when there are any; and the schema of an entity's
        or a relationship's profile."""
        subject = _Subject(step)
        taken = _taken_in(step, subject)
        if not taken:
            raise Unneeded()
        hour = step.unit.settings().day_start_hour
        prompt = render(
            "update",
            subject=subject.text,
            profile=break_structure(profile_text(subject.row.profile),
                                    laid_out=True),
            events="\n\n".join(block("event", [
                ("id", event.id), ("time", _time(event, hour))],
                event.text) for event in taken.events) or NO_EVENT,
            limit_characters=f"{subject.limit * CHARACTERS_PER_TOKEN:,}",
            limit_tokens=f"{subject.limit:,}")
        if taken.replaced:
            prompt = with_section(
                prompt, _INPUT, render("update_replaced"),
                render("update_replaced_given",
                       replacements=_replacements(taken.replaced, hour)))
        if taken.corrected:
            prompt = with_section(
                prompt, _INPUT, render("update_corrected"),
                render("update_corrected_given",
                       corrections=_corrections(taken.corrected, hour)))
        if taken.patterns is not None:
            prompt = with_section(
                prompt, _INPUT, render("update_patterns"),
                render("update_patterns_given",
                       patterns=_week_patterns(taken.patterns)))
        return prompt, schema(subject.relationship)

    def check(self, step, output):
        """Each part is a list of statements, each with something to show
        and no NUL, on one line; the index line is one line of at most its
        length; the profile holds at least one statement, unless a
        replacement, a correction or a superseded pattern it takes in may
        leave nothing standing, and written out fits within its limit."""
        subject = _Subject(step)
        keys = [key for key, _ in parts(subject.relationship)]
        reasons = Reasons()
        if not same_keys(output, "the output", keys + ["index_line"],
                         reasons):
            return reasons.as_list()
        statements = 0
        for key in keys:
            lines = output[key]
            if not isinstance(lines, list):
                reasons.add(f"{key} must be a JSON array of statements, or "
                            "an empty array")
                continue
            for position, line in enumerate(lines):
                where = f"{key}[{position}]"
                if not a_text(line, where, reasons,
                              f"{where} must be a statement, a string that "
                              "holds more than white space"):
                    continue
                if has_line_break(line):
                    reasons.add(f"{key}[{position}] ({quoted(line)}) holds a "
                                "line break; write each statement on one "
                                "line, and two statements as two")
                else:
                    statements += 1
        if not reasons and not statements and \
                not _taken_in(step, subject).may_be_empty:
            reasons.add("the profile is empty: every part has no statement; "
                        "write what the events and the profile as it stands "
                        "state")
        index_line(output["index_line"], "index_line", reasons)
        if not reasons:
            text = written_out(output, subject.relationship)
            if tokens(text) > subject.limit:
                reasons.add(
                    f"the profile, written out, is {len(text):,} characters, "
                    "over its limit of "
                    f"{subject.limit * CHARACTERS_PER_TOKEN:,}; condense it "
                    "as the prompt says, keeping every fact")
        return reasons.as_list()

    def store(self, step, output):
        """Writes the profile and its index line, keeping the one before it
        as history, with the last event it now includes. A profile with no
        statement, left with nothing standing, is stored empty."""
        subject = _Subject(step)
        taken = _taken_in(step, subject)
        if not taken:
            raise KindError("the profile's new events were taken in by "
                            "another task after this prompt was built")
        keys = [key for key, _ in parts(subject.relationship)]
        profile = written_out(output, subject.relationship) \
            if any(output[key] for key in keys) else ""
        step.unit.write_profile(
            subject.owner, profile, output["index_line"].strip(), step.now,
            taken.last(subject.row.last_event), step.id)


def schema(relationship: bool) -> dict:
    """The JSON Schema of UPDATE's output, for an entity's profile or a
    relationship's."""
    statements = {"type": "array",
                  "items": {"type": "string", "minLength": 1}}
    keys = [key for key, _ in parts(relationship)]
    return {
        "type": "object",
        "properties": {key: statements for key in keys} | {
            "index_line": {"type": "string", "minLength": 1,
                           "maxLength": INDEX_LINE_LENGTH}},
        "required": keys + ["index_line"],
        "additionalProperties": False,
    }
