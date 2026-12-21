"""An id beyond any a database holds, for every adapter: a read by it finds
no row, and a write that names it is refused, as for any id that names no
row."""

from datetime import date, datetime, timedelta, timezone

import pytest

from mindpalace.errors import WriteRefusedError
from mindpalace.store.port import Naming, Owner

NOON = datetime(2026, 12, 7, 12, 0, tzinfo=timezone(timedelta(hours=8)))
TODAY = ("day", NOON.date())
DAY = timedelta(days=1)
# The week of the weekend before, by its Monday.
WEEK_BEFORE = date(2026, 11, 30)
LARGE = (2**64, -2**64)


@pytest.fixture
def held(store):
    """A message, two entities with their relationship, a consolidation
    and its task, an episode and a correction said in the message, an
    event that changed the first entity, and an episode on each day of the
    weekend before; gives the ids of the entities, the task, the episode,
    the correction, the event, the message and the weekend's episodes."""
    with store.write() as unit:
        message = unit.add_message("s", NOON, "user", "Hello.", None, None)
        first = unit.add_entity("Ada", "ada", (), "", None)
        second = unit.add_entity("Theo", "theo", (), "", None)
        unit.add_relationship(first, second, None)
        consolidation = unit.add_consolidation("s", NOON)
        task = unit.add_task("extract", {}, NOON,
                             consolidation=consolidation)
        episode, correction = (
            unit.add_episode(NOON, NOON, TODAY, "Ada sang.", kind,
                             message, task, [first])
            for kind in ("happening", "correction"))
        event = unit.add_event(NOON, NOON, TODAY, "Ada sang.",
                               task)
        unit.add_change(event, Owner("entity", first))
        weekend = tuple(
            unit.add_episode(when, when, ("day", when.date()), "Ada swam.",
                             "happening", message, task, [])
            for when in (NOON - 2 * DAY, NOON - DAY))
    return (first, second, task, episode, correction, event, message,
            weekend)


@pytest.mark.parametrize("id", LARGE, ids=["above", "below"])
def test_a_read_by_an_id_however_large_finds_no_row(store, held, id):
    with store.read() as unit:
        assert unit.task(id) is None
        assert unit.relationship(id) is None
        assert unit.consolidation_counts(id) is None
        assert unit.task_ids(id) == ()
        assert unit.entities([id]) == ()
        assert unit.messages([id]) == ()
        assert unit.relationships([id]) == ()
        assert unit.latest_messages(10, before=id) == ()
        assert unit.episode(id) is None
        assert unit.event(id) is None
        assert unit.episodes_of_tasks([id]) == ()
        assert unit.events_of_tasks([id]) == ()
        assert unit.episodes_of_events([id]) == ()
        assert unit.changes_of(id) == ()
        assert unit.episodes_concerning(held[4] + 1, [id]) == ()
        assert unit.patterns(None, [id], replaced=True) == ()
        for kind in ("entity", "relationship"):
            assert unit.profile_history(Owner(kind, id)) == ()
            assert unit.events_changing(Owner(kind, id)) == ()


@pytest.mark.parametrize("before, found", [(2**64, True), (-2**64, False)],
                         ids=["above", "below"])
def test_a_bound_however_large_takes_every_row_below_it(
        store, held, before, found):
    episode, correction = held[3], held[4]
    with store.read() as unit:
        assert [e.id for e, _ in unit.episodes_concerning(
            before, [held[0]])] == ([episode, correction] if found else [])
        assert [e.id for e in unit.episodes_overlapping(
                before, NOON, NOON)] == \
            ([episode, correction] if found else [])
        assert [m.id for m in unit.search(
            "episode", ("sang",), before)] == \
            ([episode, correction] if found else [])


WRITES = {
    "save_task": lambda unit, id, held: unit.save_task(
        id, state="running", attempts=0, output=None, error=None,
        reasons=None, usage=None, started=NOON, finished=None),
    "task-parent": lambda unit, id, held: unit.add_task(
        "decide", {}, NOON, parent=id),
    "task-consolidation": lambda unit, id, held: unit.add_task(
        "extract", {}, NOON, consolidation=id),
    "entity-task": lambda unit, id, held: unit.add_entity(
        "Moss", "moss", (), "", id),
    "relationship": lambda unit, id, held: unit.add_relationship(
        held[0], id, None),
    "rename": lambda unit, id, held: unit.rename_entities(
        [Naming(id, "Moss", "moss", ())]),
    "party": lambda unit, id, held: unit.change_settings({"agent": id}),
    "profile-owner": lambda unit, id, held: unit.write_profile(
        Owner("entity", id), "", "", NOON, held[5], held[2]),
    "profile-relationship": lambda unit, id, held: unit.write_profile(
        Owner("relationship", id), "", "", NOON, held[5], held[2]),
    "profile-event": lambda unit, id, held: unit.write_profile(
        Owner("entity", held[0]), "", "", NOON, id, held[2]),
    "profile-task": lambda unit, id, held: unit.write_profile(
        Owner("entity", held[0]), "", "", NOON, held[5], id),
    "episode-message": lambda unit, id, held: unit.add_episode(
        NOON, NOON, TODAY, "Ada sang.", "happening", id, held[2],
        []),
    "episode-task": lambda unit, id, held: unit.add_episode(
        NOON, NOON, TODAY, "Ada sang.", "happening", held[6], id,
        []),
    "episode-entity": lambda unit, id, held: unit.add_episode(
        NOON, NOON, TODAY, "Ada sang.", "happening", held[6],
        held[2], [id]),
    "join-episode": lambda unit, id, held: unit.join_event([id], held[5]),
    "join-event": lambda unit, id, held: unit.join_event([held[3]], id),
    "replace-correction": lambda unit, id, held: unit.replace_episode(
        id, held[3]),
    "replace-older": lambda unit, id, held: unit.replace_episode(
        held[4], id),
    "event-task": lambda unit, id, held: unit.add_event(
        NOON, NOON, TODAY, "Ada sang.", id),
    "event-replaces": lambda unit, id, held: unit.add_event(
        NOON, NOON, TODAY, "Ada sang.", held[2], id),
    "change-event": lambda unit, id, held: unit.add_change(
        id, Owner("entity", held[0])),
    "change-entity": lambda unit, id, held: unit.add_change(
        held[5], Owner("entity", id)),
    "change-relationship": lambda unit, id, held: unit.add_change(
        held[5], Owner("relationship", id)),
    "summary-task": lambda unit, id, held: unit.put_summary(
        "day", NOON.date(), "A day.", NOON, id),
    "pattern-entity": lambda unit, id, held: unit.add_pattern(
        id, WEEK_BEFORE, "Ada sang.", held[7], NOON, held[2]),
    "pattern-episode": lambda unit, id, held: unit.add_pattern(
        held[0], WEEK_BEFORE, "Ada sang.", (*held[7], id), NOON, held[2]),
    "pattern-task": lambda unit, id, held: unit.add_pattern(
        held[0], WEEK_BEFORE, "Ada sang.", held[7], NOON, id),
    "replace-patterns-task": lambda unit, id, held: unit.replace_patterns(
        WEEK_BEFORE, id),
    "attach-message": lambda unit, id, held: unit.join_message((), id),
}


@pytest.mark.parametrize("id", LARGE, ids=["above", "below"])
@pytest.mark.parametrize("write", WRITES)
def test_a_write_that_names_an_id_however_large_is_refused(
        store, held, write, id):
    with pytest.raises(WriteRefusedError):
        with store.write() as unit:
            WRITES[write](unit, id, held)
