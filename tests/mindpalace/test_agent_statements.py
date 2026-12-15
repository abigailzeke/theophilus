"""What the agent states joins no event, and no pattern rests on it.

DECIDE, the day's pass and the week's pattern step are not given an
episode whose message the agent sent: its id is not in the prompt's
episodes or in the schema's enum, and an output that names it is refused
like any other ID not given. A step left with nothing it may act on is
done with no call. Everything runs through the door, with the fixtures'
sessions, where Quill is the agent."""

import json

import day_pass_support as day
import pattern_support as week
from session_fixtures import (
    AGENT,
    S1,
    USER,
    Ent,
    Ep,
    Ev,
    Msg,
    Pair,
    Session,
    at,
    episode,
    profile,
)
from consolidation_runner import (
    as_output,
    consolidate,
    reasons,
    resolve,
    section,
)
from rollup_support import run

# S1's one episode of a message the agent sent.
LIST = "a list of cheap things"

# The day's pass and the week's pattern step: their fixture episode of a
# message the agent sent.
RESTED = "should be rested"
BEST_KIND = "best kind"


def sent(palace, value, session=None):
    return as_output(palace, session, value)


def episode_id(palace, words, session=None):
    return resolve(palace, session, Ep(words))


def event_of(palace, id):
    [(event,)] = palace._query("SELECT event FROM episodes WHERE id = ?",
                               (id,))
    return event


def refused(task_reasons, id):
    """Whether a reason refuses the id as no episode given."""
    return any(f"names {id}, which is not the ID of an episode" in reason
               for reason in task_reasons)


def enum_of(schema, *path):
    for key in path:
        schema = schema[key]
    return schema["enum"]


# DECIDE.

def test_decide_is_not_given_an_episode_the_agent_stated(palace):
    _, _, task = consolidate(palace, S1, until="decide 1")
    agents = episode_id(palace, LIST, S1.id)
    episodes = section(task.prompt, "episodes")
    assert f'<episode id="{agents}"' not in episodes
    assert episodes.count("<episode id=") == 4
    # Quill's profile was given only for the agent's episode.
    assert 'role="the agent"' not in section(task.prompt, "profiles")
    enum = enum_of(task.schema, "properties", "events", "items",
                   "properties", "episodes", "items")
    assert agents not in enum and len(enum) == 4


def test_decide_refuses_an_event_resting_on_an_episode_the_agent_stated(
        palace):
    _, _, task = consolidate(palace, S1, until="decide 1")
    agents = episode_id(palace, LIST, S1.id)
    output = {"events": [
        {"text": "Quill made Jonah Price a list.",
         "episodes": [Ep(LIST)], "entities": [Ent(USER)],
         "pairs": [Pair(USER, AGENT)]}]}
    assert palace.complete_task(task.id, sent(palace, output, S1.id)) \
        is False
    assert event_of(palace, agents) is None
    assert palace._query("SELECT count(*) FROM events") == [(0,)]
    assert refused(reasons(palace, task.id), agents)


# A session whose one episode the agent stated.
AGENT_ALONE = Session(
    id="s-agent-alone",
    segment_tokens=None,
    messages=[
        (at(9, 9, 0), "user", "Morning, Quill.", None),
        (at(9, 9, 1), "agent", "Morning, Jonah. The Saturday market on Mill "
         "Lane opens at nine.", None),
    ],
    extract=[{"new_entities": [], "episodes": [
        episode("Quill told Jonah Price that the Saturday market on Mill "
                "Lane opens at nine.", [Ent(AGENT), Ent(USER)],
                Msg("opens at nine"))]}],
    decide=[{"events": [
        {"text": "The Saturday market on Mill Lane opens at nine.",
         "episodes": [Ep("opens at nine")], "entities": [Ent(USER)],
         "pairs": []}]}],
    update={USER: profile(facts=["The Saturday market opens at nine."],
                          index_line="Jonah Price.")},
)


def test_a_segment_whose_episodes_the_agent_stated_is_decided_with_no_call(
        palace):
    consolidation, trace, _ = consolidate(palace, AGENT_ALONE)
    assert [name for name, _ in trace] == ["extract 1"]
    assert palace.consolidation(consolidation)["state"] == "done"
    [decide] = [task for task in palace.tasks() if task["kind"] == "decide"]
    assert (decide["state"], decide["started"]) == ("done", None)
    assert palace._query("SELECT count(*) FROM events") == [(0,)]


# After S1, a correction the agent states of a row S1's event rests on.
AGENT_CORRECTS = Session(
    id="s-agent-corrects",
    segment_tokens=None,
    messages=[
        (at(9, 9, 0), "user", "I'm off to the market on Saturday.", None),
        (at(9, 9, 1), "agent", "Lovely. By my notes you moved to Fenwick in "
         "February, not March.", None),
    ],
    extract=[{"new_entities": [], "episodes": [
        episode("Jonah Price is going to the Saturday market.", [Ent(USER)],
                Msg("off to the market")),
        episode("Quill told Jonah Price that he moved to Fenwick in "
                "February 2026, not in March 2026.",
                [Ent(AGENT), Ent(USER), Ent("Fenwick")],
                Msg("By my notes"), kind="correction")]}],
    select={"in February 2026": [
        {"answer": Ep("Jonah Price moved to Fenwick.")}]},
    decide=[{"events": []}],
    update={USER: profile(facts=["Jonah Price moved to Fenwick in March "
                                 "2026."], index_line="Jonah Price."),
            "Fenwick": profile(facts=["Jonah Price moved to Fenwick."],
                               index_line="The town Jonah Price moved to.")},
)


def test_a_correction_the_agent_stated_opens_no_event_for_decide(palace):
    # The correction is the agent's claim, so DECIDE is not asked to
    # supersede the event the corrected row rests on, which would make the
    # claim join an event: it is given the user's episode alone.
    consolidate(palace, S1)
    [(moved,)] = palace._query(
        "SELECT id FROM events WHERE text LIKE 'Jonah Price moved%'")
    prompts = {}

    def kept(task, name):
        prompts[name] = task.prompt

    consolidation, _, _ = consolidate(palace, AGENT_CORRECTS, kept)
    assert "<corrections>" not in prompts["decide 1"]
    assert section(prompts["decide 1"], "episodes").count(
        "<episode id=") == 1
    assert palace.consolidation(consolidation)["state"] == "done"
    assert palace._query("SELECT replaced_by FROM events WHERE id = ?",
                         (moved,)) == [(None,)]
    assert palace._query("SELECT event FROM episodes "
                         "WHERE kind = 'correction'") == [(None,)]


# The day's pass.

def test_the_days_pass_is_not_given_an_episode_the_agent_stated(palace):
    day.the_day(palace)
    task = day.pass_running(palace)
    agents = episode_id(palace, RESTED)
    episodes = section(task.prompt, "episodes")
    assert f'<episode id="{agents}"' not in episodes
    assert episodes.count("<episode id=") == 5
    for path in (("events", "items", "properties", "episodes", "items"),
                 ("joins", "items", "properties", "episode")):
        enum = enum_of(task.schema, "properties", *path)
        assert agents not in enum and len(enum) == 5


def test_the_days_pass_refuses_a_further_event_resting_on_one(palace):
    day.the_day(palace)
    task = day.pass_running(palace)
    agents = episode_id(palace, RESTED)
    output = {"events": [
        {"text": "Jonah Price's knee hurt on his run, and Quill told him to "
                 "rest it.",
         "episodes": [Ep("knee hurt on his morning run"),
                      Ep(RESTED)],
         "entities": [Ent(USER)], "pairs": []}], "joins": []}
    assert palace.complete_task(task.id, sent(palace, output)) is False
    assert event_of(palace, agents) is None
    assert refused(reasons(palace, task.id), agents)


def test_the_days_pass_refuses_a_join_of_one(palace):
    day.the_day(palace)
    task = day.pass_running(palace)
    agents = episode_id(palace, RESTED)
    output = {"events": [], "joins": [
        {"episode": Ep(RESTED), "event": Ev("has entered the Fenwick 10k")}]}
    assert palace.complete_task(task.id, sent(palace, output)) is False
    assert event_of(palace, agents) is None
    assert refused(reasons(palace, task.id), agents)


# A day of one episode the user stated and one the agent stated, with no
# event.
ONE_EACH = Session(
    id="d-one-each",
    segment_tokens=None,
    messages=[
        (at(14, 7, 40), "user", "Morning, Quill! My left knee hurt on my run "
         "just now.", None),
        (at(14, 7, 41), "agent", "A knee that hurts on a run should be "
         "rested.", None),
    ],
    extract=[{"new_entities": [], "episodes": [
        episode("Jonah Price's left knee hurt on his morning run.",
                [Ent(USER)], Msg("knee hurt on my run")),
        episode("Quill told Jonah Price that a knee that hurts on a run "
                "should be rested.", [Ent(AGENT), Ent(USER)],
                Msg("should be rested"))]}],
    decide=[{"events": []}],
    update={},
)


def test_a_day_with_one_episode_the_user_stated_and_no_event_has_no_call(
        palace):
    palace._clock = lambda: at(14, 9, 0)
    consolidate(palace, ONE_EACH)
    palace._clock = lambda: day.TUESDAY
    assert palace.request_rollup("day") == 2
    task = palace.next_task()
    assert task.kind == "rollup_day"
    [passed] = [row for row in palace.tasks() if row["kind"] == "decide_day"]
    assert (passed["state"], passed["started"]) == ("done", None)


# The week's pattern step.

def test_the_pattern_step_is_not_given_an_episode_the_agent_stated(palace):
    week.the_week(palace)
    task = week.pattern_running(palace)
    agents = episode_id(palace, BEST_KIND)
    given = section(task.prompt, "events") + section(task.prompt, "episodes")
    assert f'<episode id="{agents}"' not in given
    assert given.count("<episode id=") == 10
    enum = enum_of(task.schema, "properties", "patterns", "items",
                   "properties", "episodes", "items")
    assert agents not in enum and len(enum) == 10


def test_the_pattern_step_refuses_a_pattern_resting_on_one(palace):
    week.the_week(palace)
    task = week.pattern_running(palace)
    agents = episode_id(palace, BEST_KIND)
    output = {"patterns": [
        {"entity": Ent(USER),
         "text": "Jonah Price ran along the canal, as told of two days of "
                 "the week: Monday 14 and Wednesday 16 December 2026.",
         "episodes": [Ep(BEST_KIND), Ep("ran along the canal.")]}]}
    assert palace.complete_task(task.id, sent(palace, output)) is False
    assert palace._query("SELECT count(*) FROM patterns") == [(0,)]
    assert refused(reasons(palace, task.id), agents)


# A week whose episodes the user stated start on one day, and the one the
# agent stated on another.
MONDAY_ALONE = Session(
    id="w-monday-alone",
    segment_tokens=None,
    messages=[(at(14, 7, 40), "user", "I ran along the canal before work.",
               None)],
    extract=[{"new_entities": [], "episodes": [
        episode("Jonah Price ran along the canal before work.", [Ent(USER)],
                Msg("ran along the canal"))]}],
    decide=[{"events": []}],
    update={},
)
TUESDAY_AGENT = Session(
    id="w-tuesday-agent",
    segment_tokens=None,
    messages=[
        (at(15, 7, 40), "user", "Morning, Quill.", None),
        (at(15, 7, 41), "agent", "Morning! Running before breakfast is the "
         "best kind, Jonah.", None),
    ],
    extract=[{"new_entities": [], "episodes": [
        episode("Quill told Jonah Price that running before breakfast is the "
                "best kind.", [Ent(AGENT), Ent(USER)], Msg("best kind"))]}],
    decide=[{"events": []}],
    update={},
)


def test_a_week_whose_users_episodes_start_on_one_day_has_no_call(palace):
    for session, now in ((MONDAY_ALONE, at(14, 8, 0)),
                         (TUESDAY_AGENT, at(15, 8, 0))):
        palace._clock = lambda now=now: now
        consolidate(palace, session)
    palace._clock = lambda: week.AFTER_THE_WEEK
    assert palace.request_rollup("week") == 6
    trace = run(palace)
    assert trace == ["day:20261214", "day:20261215", "week:20261214"]
    [step] = [row for row in palace.tasks() if row["kind"] == "pattern"]
    assert (step["state"], step["started"]) == ("done", None)
