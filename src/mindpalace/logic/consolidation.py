"""A session's consolidation: its beginning, the order of its tasks, and
its state, read from its tasks.

A consolidation begins once for a session that holds a message. Its row
and the first segment's EXTRACT are written in one unit, with the
session's segments fixed then and carried in every task's input. Each task
then queues what follows it in the unit that stores its own output:

  begin_consolidation
    │
  EXTRACT 1 ─▶ SELECT … ─▶ DECIDE 1
    ─▶ EXTRACT 2 ─▶ DECIDE 2
    ─▶ … ─▶ DECIDE n
    │
    ├─▶ UPDATE, one per profile
    └─▶ UPDATE …

An EXTRACT that stored an episode is followed by the SELECT of its first
correction that can be resolved and has a candidate, one page at a time,
then the next correction's, and then its segment's DECIDE; a segment with
no such correction goes from its EXTRACT to its DECIDE. An EXTRACT that
stored nothing has nothing to decide, and is followed by what follows its
segment. After the last segment every UPDATE is queued at once, as
siblings, so that one failing leaves the others to run: one for each
profile an event of the consolidation changed, for each profile an event
it replaced had changed, and for each entity an episode its corrections
replaced concerns. A failed task queues nothing until retry_task.

  pending  a task is pending or running
  failed   none is, and one has failed
  done     every task is done

Runs inside a unit the caller opened."""

from collections.abc import Mapping
from datetime import datetime

from ..errors import NotFoundError
from ..store.port import Owner, Unit
from .corrections import next_correction
from .segments import of_session
from .tasks import Kind, queue

EXTRACT = "extract"
SELECT = "select"
DECIDE = "decide"
UPDATE = "update"


def begin(unit: Unit, registry: Mapping[str, Kind], session: str,
          now: datetime, requested_by: str | None = None) -> int | None:
    """Begins a session's consolidation at now, at the request of
    requested_by, and gives its id: its segments cut, its row written and
    its first segment's EXTRACT queued. A session whose consolidation has
    begun gives the same id, queues nothing and keeps who requested it; a
    session with no message gives None and writes nothing."""
    held = unit.consolidation_of(session)
    if held is not None:
        return held
    segments = of_session(unit, session)
    if not segments:
        return None
    consolidation = unit.add_consolidation(session, now, requested_by)
    queue(unit, registry, EXTRACT, {"segment": 1, "segments": segments},
          now, consolidation=consolidation)
    return consolidation


def after_extract(step, stored: bool) -> None:
    """Queues what follows an EXTRACT that stored an episode: the SELECT of
    its first correction that can be resolved and has a candidate,
    otherwise its segment's DECIDE, which reads the episodes the EXTRACT
    named in its input stored. One that stored nothing is followed by what
    follows its segment."""
    if not stored:
        after_segment(step)
        return
    _resolve_or_decide(step, step.id, 0)


def after_selection(step) -> None:
    """Queues what follows a SELECT that ended: the SELECT of the next
    correction of its EXTRACT that can be resolved and has a candidate,
    otherwise the segment's DECIDE, whose input names the EXTRACT."""
    _resolve_or_decide(step, step.input["extract"], step.input["correction"])


def next_page(step, shown) -> None:
    """Queues the same correction's next page, leaving out the candidates
    shown so far."""
    step.queue(SELECT, step.input | {
        "page": step.input["page"] + 1,
        "shown": step.input["shown"] + list(shown)})


def _resolve_or_decide(step, extract: int, after: int) -> None:
    """The SELECT of the first correction the EXTRACT stored after the
    episode after that can be resolved and has a candidate, or, when none
    is left, the segment's DECIDE."""
    segment = {"segment": step.input["segment"],
               "segments": step.input["segments"], "extract": extract}
    following = next_correction(step.unit, extract, after)
    if following is None:
        step.queue(DECIDE, segment)
        return
    step.queue(SELECT, segment | {"correction": following, "page": 1,
                                  "shown": []})


def after_segment(step) -> None:
    """Queues what follows a segment: the next segment's EXTRACT, or after
    the last an UPDATE for each profile changed_profiles gives, with the
    last event of the consolidation it takes in, or none."""
    segment, segments = step.input["segment"], step.input["segments"]
    if segment < len(segments):
        step.queue(EXTRACT, {"segment": segment + 1, "segments": segments})
        return
    for owner, through in changed_profiles(step.unit, step.consolidation):
        step.queue(UPDATE, {owner.kind: owner.id, "through": through})


def changed_profiles(unit: Unit, consolidation: int
                     ) -> list[tuple[Owner, int | None]]:
    """Each profile to rewrite once a consolidation's last segment is
    decided, with the last event of the consolidation it takes in, by id:
    each profile an event of the consolidation changed, through the last
    such event; each profile that any event back along a line the
    consolidation replaced had changed, by whatever consolidation it was
    written, through the event at the end of that line that the
    consolidation wrote, so that a line it replaced more than once is
    taken in at its live end and never at a replacement itself replaced;
    and each entity that an episode the consolidation's corrections
    replaced concerns, through no event, None, unless another of the three
    gives one. Entities first, then relationships, each by id."""
    tasks = unit.task_ids(consolidation)
    through: dict[Owner, int | None] = {}
    events = unit.events_of_tasks(tasks)
    written = {event.id: event for event in events}

    def changed(owner, event):
        held = through.get(owner)
        through[owner] = event if held is None else max(held, event or 0)

    def last_written(event):
        """The last event of an event's line that the consolidation
        wrote."""
        while event.replaced_by in written:
            event = written[event.replaced_by]
        return event.id

    for event in events:
        for owner in unit.changes_of(event.id):
            changed(owner, event.id)
        end, older = last_written(event), event.replaces
        while older is not None:
            for owner in unit.changes_of(older):
                changed(owner, end)
            older = unit.event(older).replaces
    for episode in unit.episodes_of_tasks(tasks):
        if episode.replaces is not None:
            for entity in unit.episode(episode.replaces).entities:
                changed(Owner("entity", entity), None)
    return sorted(through.items(),
                  key=lambda item: (item[0].kind != "entity", item[0].id))


def state(unit: Unit, id: int) -> dict:
    """{"state": "pending" | "failed" | "done", "failed_task": int | None,
    "tasks_done": int, "tasks_pending": int}. tasks_pending counts the
    running with the pending, and failed_task is the oldest that failed,
    whenever one has. An unknown id is NotFoundError."""
    counts = unit.consolidation_counts(id)
    if counts is None:
        raise NotFoundError(f"no consolidation has the id {id}")
    if counts.open:
        found = "pending"
    elif counts.oldest_failed is not None:
        found = "failed"
    else:
        found = "done"
    return {"state": found, "failed_task": counts.oldest_failed,
            "tasks_done": counts.done, "tasks_pending": counts.open}
