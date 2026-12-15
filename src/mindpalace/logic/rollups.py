"""Rollups: the summary of a day, a week, a month or a year, each written by
one task, which is one model call. Its prompts are prompts/rollup_day.txt,
rollup_week.txt, rollup_month.txt and rollup_year.txt.

    request("month")
      │ the months due,
      │ oldest first, each with
      │ what it waits for, within
      │ the cap
      ▼
    days ─▶ week ─▶ month
    the finer tasks are queued
    at once; the last of them to
    be stored queues the coarser

A day's summary follows the day's pass, DECIDE (day), of decide_day.py,
which reads the whole day first, and a week's follows its pattern step,
PATTERN, of pattern.py, which reads the week's episodes and finds its
patterns: a request queues the pass or the step in its period's place,
with the input the summary would have had, and each queues its summary
with it, so the chain goes on as before:

    pass ─▶ the day's summary ─▶ … ─▶ PATTERN ─▶ the week's summary
      ─▶ month

A period is due when it has ended, by the hour a day starts, holds
something, and has no current summary: none, or one marked stale, or one
that is blank. A period holds the rows that belong to it, the live events
and the live episodes that joined no event: a day those whose range it
contains; a week those of its days, and those of its own, which belong to
it and to no day; a month those of the weeks that start in it, and those
of its own, which the calendar month contains and no week does; a year
those of its months, and those of its own.

A summary is written only from finer summaries that are current. A request
for a kind queues, for each period due, the finer summaries it waits for,
finest and oldest first, and its own task follows them, queued by the last
of them to be stored. Every task of such a chain counts towards the cap,
the coarser ones that follow included; a day counts two, its pass and its
summary, and a week two, its pattern step and its summary; the profile
rewrites a pass or a pattern step queues count for nothing. When the cap
cuts a chain, it cuts between periods, never between a day's pass or a
week's pattern step and its summary: the finer tasks that fit are queued
and the coarser summary waits for a later request. A period whose task,
its pass or its pattern step included, is pending or running, or failed
today, gets no second task, and nor does anything that waits on it, so a
request made twice is harmless.

A task that failed on another day than today, an earlier one or, under a
clock set ahead when it failed, a later one, is made pending again by the
first request that reaches its period, its attempts and reasons cleared
as retry_task clears them. Its chain goes on from it once it is stored, up
to the kind it was queued up to, and the request counts all of it: what
it still has for its period, two for a pass or a pattern step, with the
summary after it, and one for a summary; and the tasks of each coarser
period its chain may queue above it, each counted once by a request. The
request itself queues nothing above it. A task whose chain does not fit
what the cap leaves waits for a later request, and one whose chain is
longer than the cap waits until the cap is raised. A period whose output
is always refused costs its calls once a day.

A request first removes, with no call, the stale summaries of its kind and
of the finer kinds whose periods hold nothing now, the finer first. A week
that holds nothing now is never due, so a request for a week or a coarser
kind queues the pattern step of each such week that still has live
patterns, whether or not a stale summary of it was removed: the step
supersedes them with none in their place, with no call.

A task's input is {"period": "week:20261207", "up_to": "month"}: the
period it writes, and the coarsest kind of the chain it belongs to, which
the chain follows up to and no further. A task whose period is no longer
due is done with no call, and its chain goes on from it as from a stored
summary. A coarser task whose finer summary went stale,
or became due, after it was queued is overtaken: done, with nothing
stored, the finer periods named in its error.

A day's summary is written only from rows its pass read, and a week's
from rows its pattern step read. The pass or the step queues the summary
with "read" in its input, the ids of the rows it read as it left them:
{"period": "day:20261207", "up_to": "day", "read": {"episodes": [4, 7],
"events": [2]}}. A day's rows are its live events and its live episodes
of no event; a week's are the live episodes of its own and of its days,
whether or not they joined an event, and the live events of its own and
of its days. When the period holds a live row that is not among them,
written after the pass or the step, as by a wrap-up begun between it and
the summary, or by a task retried after it, or no longer holds one that
is, as when a correction superseded it in between, the summary is
overtaken, and the next request queues a fresh pass or step, which reads
the period as it then stands.

A summary records and does not infer: its prompt gives the rows of its
period, or its finer summaries and the rows of its own, with a week's
patterns, and nothing else, and code checks only its structure and its
length. A summary is one paragraph on one line, so that nothing in it can
begin a line of its own where it is shown.

Every function runs inside a unit the caller opened."""

from collections.abc import Iterator, Mapping
from datetime import date, datetime

from ..prompts import render
from ..store.port import Event, Summary, TaskRow, Unit
from . import periods
from .checking import Reasons, a_text, same_keys
from .names import has_line_break
from .periods import KINDS, Period
from .record import labelled, name_of, parties, user_and_agent
from .settings import in_force
from .tasks import Kind, KindError, Overtaken, Unneeded, queue, retry
from .text import block, day_in_words, month_in_words, range_in_words
from .times import day_of

# The kind of task that writes each kind of summary.
TASK_KINDS = {kind: f"rollup_{kind}" for kind in KINDS}

# The kind of task of the day's pass, which comes before the day's summary.
DECIDE_DAY = "decide_day"

# The kind of task of the week's pattern step, which comes before the
# week's summary.
PATTERN = "pattern"

# The kind of task a period's own chain starts with: a day's pass, a
# week's pattern step, and the summary of any other.
FIRST_TASKS = TASK_KINDS | {"day": DECIDE_DAY, "week": PATTERN}

# The tasks a period's own chain counts: a day's pass and its summary, a
# week's pattern step and its summary, and the summary of any other.
OWN_TASKS = {"day": 2, "week": 2, "month": 1, "year": 1}

# The longest summary of each kind, in characters. Five days' summaries fit
# the day summaries of a session's starting context, 1,500 tokens by
# default, with their headings.
LIMITS = {"day": 1_000, "week": 1_500, "month": 2_000, "year": 3_000}

# The states of a task that hold its period, so that it gets no second.
HOLDING = ("pending", "running", "failed")

# The kinds of task of a period's own chain.
CHAIN = (DECIDE_DAY, PATTERN, *TASK_KINDS.values())

# What a finer period with no current summary is given as in a prompt.
NOTHING = {"day": "(Nothing is recorded on this day.)",
           "week": "(Nothing is recorded in this week.)",
           "month": "(Nothing is recorded in this month.)"}

# What a week's, a month's or a year's prompt gives when no row is its
# own, and what a week's gives when it has no pattern.
NO_OWN_ROW = "(None.)"
NO_PATTERN = "(None.)"


def check_kind(kind) -> str:
    """A kind of rollup: "day", "week", "month" or "year". Any other value
    is a TypeError when it is not a string, and a ValueError otherwise."""
    if not isinstance(kind, str):
        raise TypeError("a kind of rollup is a string: day, week, month or "
                        "year")
    if kind not in KINDS:
        raise ValueError(f"{kind!r} is not a kind of rollup; the kinds are "
                         "day, week, month and year")
    return kind


def today(unit: Unit, now: datetime) -> date:
    """The day a time belongs to, as the hour a day starts makes it."""
    return day_of(now, unit.settings().day_start_hour)


def current(summary: Summary | None) -> bool:
    """Whether a summary can be read and written from: it exists, holds
    more than white space, and has not been marked stale since it was
    written."""
    return summary is not None and bool(summary.text.strip()) \
        and not summary.stale


class Survey:
    """What rollups are decided by, read at once: the periods that hold
    something, the summaries, and the periods whose task holds them, as of
    today. A task pending, running or failed holds its period; one done,
    or overtaken, holds nothing. A day's pass holds its day as its summary
    does, and a week's pattern step its week. failed maps each period
    whose task failed on another day than today to that task, which a
    request makes pending again, and reached holds the coarser periods
    that the chains of the tasks a request made pending again were counted
    for.

    A survey within a period reads only the summaries kept within that
    period's span, and is asked only of the periods inside it. A rollup's
    task surveys the year its period belongs to, which holds every period
    it waits on and every coarser period its chain may queue."""

    def __init__(self, unit: Unit, today: date, within: Period | None = None):
        self.today = today
        self.within = within
        self.held: set[Period] = set()
        for kind, first_day in unit.held_periods():
            self.held.update(periods.lineage(
                periods.kept_under(kind, first_day)))
        first, last = (None, None) if within is None else within.span()
        self.summaries = {(summary.kind, summary.first_day): summary
                          for summary in unit.summaries(first=first,
                                                        last=last)}
        hour = unit.settings().day_start_hour
        self.holding = set()
        self.failed: dict[str, TaskRow] = {}
        self.reached: set[Period] = set()
        for row in unit.tasks_in(HOLDING, CHAIN):
            if not isinstance(row.input, dict):
                continue
            period = row.input.get("period")
            self.holding.add(period)
            if row.state == "failed" and day_of(row.finished, hour) != today:
                self.failed[period] = row

    def summary(self, period: Period) -> Summary | None:
        return self.summaries.get((period.kind, period.first_day))

    def needs(self, period: Period) -> bool:
        """Whether the period's summary is to be written: it has ended,
        holds something, and has no current summary."""
        return period in self.held and period.ended(self.today) \
            and not current(self.summary(period))

    def in_flight(self, period: Period) -> bool:
        """Whether a task of the period is pending, running or failed."""
        return period.id in self.holding

    def retry_of(self, period: Period, room: int
                 ) -> tuple[TaskRow, int] | None:
        """The period's task that failed on another day, to make pending
        again, and the tasks its chain counts, when they fit within room;
        otherwise None. Its chain counts the tasks it still has for its
        period, and those of each coarser period it may queue that no
        earlier retry of the same survey counted. It is given once, so that
        no later plan of the same survey retries it again."""
        row = self.failed.get(period.id)
        if row is None:
            return None
        reached = [target for target in self.above(
            period, row.input.get("up_to", period.kind))
            if target not in self.reached]
        count = _left(row) + sum(OWN_TASKS[target.kind]
                                 for target in reached)
        if count > room:
            return None
        del self.failed[period.id]
        self.reached.update(reached)
        return row, count

    def above(self, period: Period, up_to: str) -> Iterator[Period]:
        """The coarser periods a chain may queue above a period, as it
        goes up to the kind up_to, finest first: each whose summary is to
        be written, until one that a task holds. One whose summary is
        current is passed over."""
        target = period.parent()
        while target is not None and \
                KINDS.index(target.kind) <= KINDS.index(up_to):
            if self.needs(target):
                if self.in_flight(target):
                    return
                yield target
            target = target.parent()

    def waiting(self, period: Period) -> list[Period]:
        """The finer periods whose summaries this one waits for, in
        order."""
        return [child for child in period.children() if self.needs(child)]

    def due(self, kind: str) -> list[Period]:
        """The periods of a kind whose summaries are to be written, oldest
        first."""
        return sorted((period for period in self.held
                       if period.kind == kind and self.needs(period)),
                      key=lambda period: period.start)


# A request.


def request(unit: Unit, registry: Mapping[str, Kind], kind: str,
            now: datetime) -> int:
    """Queues the rollups of one kind that are due, oldest period first,
    each with the finer summaries it waits for, at most the cap in all,
    and gives how many tasks it counted: those it queued, those it made
    pending again, and those that follow them, a day's summary after its
    pass, a week's after its pattern step, and each coarser summary after
    what it waits for. A day is queued as its pass, and a week as its
    pattern step. A task of a period it reaches that failed on another day
    is made pending again in place of a new one. It writes no summary,
    and first removes the stale summaries of its kind and of the finer
    kinds whose periods hold nothing now. A request for a week or a
    coarser kind then queues, within the cap and before what is due, the
    pattern step of each week that holds nothing now and still has live
    patterns, which counts two, its step and its summary, as any week
    does, though neither makes a call."""
    check_kind(kind)
    survey = Survey(unit, today(unit, now))
    _remove_emptied(unit, survey, kind)
    cap = in_force(unit.settings()).rollup_max_tasks
    counted = 0
    for week in _patterned_and_empty(unit, survey, kind):
        if not survey.in_flight(week):
            if counted + OWN_TASKS["week"] > cap:
                break
            queue(unit, registry, PATTERN,
                  {"period": week.id, "up_to": "week"}, now)
            counted += OWN_TASKS["week"]
            continue
        taken = survey.retry_of(week, cap - counted)
        if taken is None:
            break
        failed, count = taken
        retry(unit, failed.id)
        counted += count
    for period in survey.due(kind):
        if counted >= cap:
            break
        leaves, failed, count, _ = _plan(survey, period, cap - counted)
        for leaf, up_to in leaves:
            queue(unit, registry, FIRST_TASKS[leaf.kind],
                  {"period": leaf.id, "up_to": up_to}, now)
        for id in failed:
            retry(unit, id)
        counted += count
    return counted


def _remove_emptied(unit, survey, kind):
    """Removes the stale summaries of this kind and of every finer kind,
    the finer first, whose periods hold nothing now. Such a summary can be
    neither read nor written again, and nothing waits on it."""
    for finer in KINDS[:KINDS.index(kind) + 1]:
        for key in sorted(survey.summaries):
            summary = survey.summaries[key]
            if summary.kind != finer or not summary.stale:
                continue
            if periods.kept_under(finer, summary.first_day) in survey.held:
                continue
            unit.remove_summary(finer, summary.first_day)
            del survey.summaries[key]


def _patterned_and_empty(unit, survey, kind):
    """The weeks, oldest first, that hold nothing now and still have live
    patterns, for a request of a week or a coarser kind: each has ended,
    and no task holds it but one that failed on another day. Such a week is
    never due again, so its pattern step is queued here, or its failed
    task made pending again, which supersedes its patterns with none in
    their place, with no call, and queues the UPDATEs they lead to; its
    summary then ends with no call, as a summary of an empty period
    does."""
    if KINDS.index(kind) < KINDS.index("week"):
        return []
    weeks = (periods.kept_under("week", monday)
             for monday in sorted({pattern.week
                                   for pattern in unit.patterns()}))
    return [week for week in weeks if week not in survey.held
            and week.ended(survey.today)
            and (not survey.in_flight(week) or week.id in survey.failed)]


def _plan(survey, period, room):
    """The tasks a period's summary needs, within room: finer first,
    oldest first, each period counted only once all it waits for is, and
    whole, a day's pass or a week's pattern step and its summary together,
    and none for a period whose task holds it, nor for anything above it.
    A period whose task failed on another day has that task made pending
    again instead, counted with its chain as Survey.retry_of counts it, and
    nothing above it is planned. Gives the periods to queue now, each with
    the kind its chain goes up to, the failed tasks to make pending again,
    how many tasks are counted, and whether the period itself is."""
    if survey.in_flight(period):
        taken = survey.retry_of(period, room)
        if taken is None:
            return [], [], 0, False
        failed, count = taken
        return [], [failed.id], count, False
    leaves, again, count, whole = [], [], 0, True
    waiting = survey.waiting(period)
    for child in waiting:
        found, failed, counted, included = _plan(survey, child,
                                                 room - count)
        leaves += found
        again += failed
        count += counted
        whole = whole and included
    own = OWN_TASKS[period.kind]
    if not whole or count + own > room:
        return leaves, again, count, False
    if not waiting:
        return [[period, period.kind]], again, count + own, True
    for leaf in leaves:
        leaf[1] = period.kind
    return leaves, again, count + own, True


def _left(row) -> int:
    """The tasks a failed task's chain still has for its period: a pass or
    a pattern step and the summary after it, or a summary alone."""
    return 2 if row.kind in (DECIDE_DAY, PATTERN) else 1


def _follow(step, period, up_to, survey):
    """What follows a stored summary, or a task found unneeded: the first
    coarser period its chain may queue, up to the kind its chain goes to,
    once nothing it waits for is left, a week as its pattern step."""
    target = next(survey.above(period, up_to), None)
    if target is not None and not survey.waiting(target):
        step.queue(FIRST_TASKS[target.kind],
                   {"period": target.id, "up_to": up_to})


# The kinds of task.


class Rollup(Kind):
    """The kind of task that writes the summary of one period of a
    kind."""

    def __init__(self, kind: str):
        self.kind = check_kind(kind)
        self.name = TASK_KINDS[kind]

    def build(self, step):
        """The prompt, with the period and its rows, or its finer
        summaries and the rows of its own, with a week's live patterns,
        and who the user and the agent are, and the schema of the summary.
        A period no longer due is done with no call, and its chain goes on
        from it; one whose finer summary went stale or became due after
        the task was queued is overtaken, and so is a day whose rows are no
        longer those its pass read, and a week whose rows are no longer
        those its pattern step read."""
        period, survey = self._taken(step)
        if not survey.needs(period):
            # Written already, or nothing is left under it. Its chain goes
            # on as it would after a summary: the coarser period may wait
            # on nothing else now.
            up_to = step.input.get("up_to", self.kind)
            raise Unneeded(lambda step: _follow(step, period, up_to, survey))
        waiting = survey.waiting(period)
        if waiting:
            raise Overtaken(
                f"{period.id} was overtaken by a later write: "
                f"{', '.join(child.id for child in waiting)} went stale or "
                "became due after its task was queued; a later request "
                "queues them first, and it after them")
        if self.kind == "day" and _unread(step, period):
            raise Overtaken(
                f"{period.id} was overtaken by a later write: its rows are no "
                "longer those its pass read; a later request reads the day "
                "again first, and summarises it after")
        if self.kind == "week" and _unread(step, period):
            raise Overtaken(
                f"{period.id} was overtaken by a later write: its rows are no "
                "longer those its pattern step read; a later request finds "
                "its patterns again first, and summarises it after")
        hour = step.unit.settings().day_start_hour
        values = {"period": period_in_words(period, hour),
                  "limit_characters": f"{LIMITS[self.kind]:,}",
                  "user": user_and_agent(parties(step.unit))}
        rows = _rows(step.unit, period, hour)
        if self.kind == "day":
            values["rows"] = rows
        else:
            values[f"{periods.finer(self.kind)}s"] = "\n\n".join(
                _finer(child, survey) for child in period.children())
            values["own_rows"] = rows or NO_OWN_ROW
        if self.kind == "week":
            values["patterns"] = _patterns(step.unit, period) or NO_PATTERN
        return render(self.name, **values), schema(self.kind)

    def check(self, step, output):
        """A summary with something to show and no NUL, on one line,
        within its kind's limit."""
        reasons = Reasons()
        if not same_keys(output, "the output", ("summary",), reasons):
            return reasons.as_list()
        text = output["summary"]
        limit = LIMITS[self.kind]
        if a_text(text, "summary", reasons,
                  "summary must be the summary, a string that holds more "
                  "than white space"):
            length = len(text.strip())
            if has_line_break(text):
                reasons.add("summary holds a line break; write the summary "
                            "as one paragraph on one line, with no line "
                            "break and no list")
            elif length > limit:
                reasons.add(f"summary is {length:,} characters long, over "
                            f"its limit of {limit:,}; condense it as the "
                            "prompt says")
        return reasons.as_list()

    def store(self, step, output):
        """Writes the summary in place of any the period had, not stale,
        and queues the coarser period its chain reaches once nothing it
        waits for is left. A period that holds nothing now gets no
        summary: one task at a time runs, so nothing can empty it after
        its prompt was built, and the task fails closed."""
        period, survey = self._taken(step)
        if period not in survey.held:
            raise KindError(f"{period.id} holds nothing now, and gets no "
                            "summary")
        step.unit.put_summary(self.kind, period.first_day,
                              output["summary"].strip(), step.now, step.id)
        _follow(step, period, step.input.get("up_to", self.kind),
                Survey(step.unit, survey.today, survey.within))

    def _taken(self, step):
        """The task's period, and the survey of the year it belongs to as
        of the day of the task's time."""
        try:
            period = periods.parse(step.input["period"])
        except (KeyError, TypeError, ValueError):
            raise KindError("the task's input names no period") from None
        if period.kind != self.kind:
            raise KindError(f"the task's input names {period.id}, which is "
                            f"not a {self.kind}")
        year = periods.lineage(period)[-1]
        return period, Survey(step.unit, today(step.unit, step.now), year)


def read_rows(unit: Unit, period: Period) -> tuple:
    """The rows a day's pass or a week's pattern step reads, which its
    summary may be written from and no other: a day's live events and live
    episodes of no event; a week's live episodes of its own and of its
    days, whether or not they joined an event, and the live events of its
    own and of its days. In the base order of the store's reads."""
    if period.kind == "day":
        return unit.period_rows([period.key])
    keys = week_keys(period)
    return unit.episodes_of_periods(keys) + tuple(
        row for row in unit.period_rows(keys) if isinstance(row, Event))


def week_keys(period: Period) -> list:
    """A week and its seven days, as the store names them."""
    return [period.key] + [day.key for day in period.children()]


def rows_read(rows) -> dict[str, list[int]]:
    """The rows a day's pass or a week's pattern step read, for its
    summary's input: the ids of the events and of the episodes, each in
    order."""
    return {"episodes": sorted(row.id for row in rows
                               if not isinstance(row, Event)),
            "events": sorted(row.id for row in rows
                             if isinstance(row, Event))}


def _unread(step, period):
    """Whether a day's or a week's rows are no longer those its pass or
    its pattern step read, which the summary's input gives: it holds a
    live row that is not among them, or no longer holds one that is, as
    when a correction superseded it. A summary queued with no record of
    them is held to differ."""
    read = step.input.get("read")
    if not isinstance(read, dict):
        return True
    held = rows_read(read_rows(step.unit, period))
    return any(set(ids) != set(read.get(kind) or ())
               for kind, ids in held.items())


def schema(kind: str) -> dict:
    """The JSON Schema of a rollup's output, for a kind of period."""
    return {"type": "object",
            "properties": {"summary": {"type": "string", "minLength": 1,
                                       "maxLength": LIMITS[kind]}},
            "required": ["summary"], "additionalProperties": False}


# What a prompt shows.


def _rows(unit, period, hour):
    """The rows of a period's own, which a summary is written from: the
    live events and the live episodes of no event that belong to it and to
    no finer period, in the order they happened, by start and then by end,
    an event before an episode of the same range: each a block with its
    kind and its range in words. An empty text when there are none."""
    found = sorted(unit.period_rows([period.key]),
                   key=lambda row: (row.start, row.end,
                                    not isinstance(row, Event), row.id))
    return "\n\n".join(block("row", [
        ("kind", "event" if isinstance(row, Event) else "episode"),
        ("time", range_in_words(row.start, row.end, hour))],
        row.text if isinstance(row, Event) else row.sentence)
        for row in found)


def _patterns(unit, period):
    """A week's live patterns, which its summary is written from: each a
    block with the entity it is tied to, by name and id, in the order they
    were written. An empty text when there are none."""
    found = unit.patterns([period.first_day])
    names = {entity.id: name_of(entity) for entity in unit.entities(
        sorted({pattern.entity for pattern in found}))} if found else {}
    return "\n\n".join(block("pattern", [
        ("entity", labelled(pattern.entity, names))], pattern.text)
        for pattern in found)


def _finer(period, survey):
    """A finer period as a block: its current summary, or the line that
    says nothing is recorded in it."""
    summary = survey.summary(period)
    text = summary.text if current(summary) else NOTHING[period.kind]
    first, last = period.span()
    if period.kind == "day":
        attributes = [("date", day_in_words(first))]
    elif period.kind == "week":
        attributes = [("from", day_in_words(first)),
                      ("to", day_in_words(last))]
    else:
        attributes = [("month", month_in_words(period.start.year,
                                               period.start.month))]
    return block(period.kind, attributes, text)


def period_in_words(period, hour):
    """A period as its prompt names it: a day with the hours it runs, and
    a week, a month or a year with the days its weeks run from and to."""
    first, last = period.span()
    if period.kind == "day":
        following = day_in_words(periods.shifted(first, 1))
        return (f"{day_in_words(first)}, from {hour:02d}:00 that day until "
                f"{hour:02d}:00 on {following}")
    weeks = f"{day_in_words(first)} to {day_in_words(last)}"
    if period.kind == "week":
        return f"The week from {weeks}"
    if period.kind == "month":
        month = month_in_words(period.start.year, period.start.month)
        return f"{month}: the weeks from {weeks}"
    return f"{period.start.year:04d}: the weeks from {weeks}"
