"""A correction the agent states changes no profile and supersedes nothing
the user stated, as nothing else the agent states does; the user's
confirmation of it is the user's own correction, and corrects as any
other. Everything runs through the door, with the fixtures' sessions,
where Quill is the agent; no model is called."""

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
from consolidation_runner import consolidate

# After S1, a correction the agent states of the user's own statement that
# he moved to Fenwick.
AGENT_CORRECTS = Session(
    id="s-agent-corrects-the-user",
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
    update={USER: profile(facts=["Jonah Price moved to Fenwick in February "
                                 "2026."], index_line="Jonah Price."),
            "Fenwick": profile(facts=["Jonah Price moved to Fenwick in "
                                      "February 2026."],
                               index_line="The town Jonah Price moved to.")},
)

USERS_OWN = "Jonah Price moved to Fenwick."


def test_a_correction_the_agent_states_supersedes_no_episode_of_the_users(
        palace):
    consolidate(palace, S1)
    consolidate(palace, AGENT_CORRECTS)
    assert palace._query("SELECT replaced_by FROM episodes "
                         "WHERE sentence = ?", (USERS_OWN,)) == [(None,)]


def test_a_correction_the_agent_states_rewrites_no_profile(palace):
    consolidate(palace, S1)
    prompts = {}

    def kept(task, name):
        prompts[name] = task.prompt

    consolidation, trace, _ = consolidate(palace, AGENT_CORRECTS, kept)
    updates = [name for name, _ in trace if name.startswith("update")]
    assert updates == [], (
        "the agent's claim was given to "
        + ", ".join(updates) + ": "
        + str(["moved to Fenwick in February" in prompts[name]
               for name in updates]))


# The same, and then the user confirms the agent's correction in a message
# of his own.
FEBRUARY = "Jonah Price moved to Fenwick in February"
THE_USER_CONFIRMS = AGENT_CORRECTS._replace(
    id="s-the-user-confirms",
    messages=AGENT_CORRECTS.messages + [
        (at(9, 9, 2), "user", "Oh, you're right, it was February.", None)],
    extract=[{"new_entities": [], "episodes": [
        *AGENT_CORRECTS.extract[0]["episodes"],
        episode("Jonah Price moved to Fenwick in February 2026, not in "
                "March 2026.", [Ent(USER), Ent("Fenwick")],
                Msg("you're right"), "2026-02", kind="correction")]}],
    select={FEBRUARY: [{"answer": Ep(USERS_OWN)}]},
    decide=[{"events": [
        {"text": "Jonah Price moved to Fenwick in February 2026, not in "
                 "March 2026 as recorded before.",
         "episodes": [Ep(FEBRUARY)], "entities": [Ent(USER)],
         "pairs": [Pair(USER, "Fenwick")],
         "replaces": Ev("Jonah Price moved to Fenwick in March 2026.")}]}],
    update={**AGENT_CORRECTS.update,
            f"{USER} & Fenwick": profile(
                facts=["Jonah Price moved to Fenwick in February 2026."],
                for_each_other=[],
                index_line="Jonah Price and Fenwick, the town he moved to "
                           "in February 2026.")},
)


def test_the_users_confirmation_of_it_corrects_as_the_users_own(palace):
    consolidate(palace, S1)
    consolidation, trace, _ = consolidate(palace, THE_USER_CONFIRMS)
    assert palace.consolidation(consolidation)["state"] == "done"
    # SELECT is asked of the user's correction alone.
    assert [name for name, _ in trace if name.startswith("select")] == [
        "select 1"]
    [(agents, agents_replaces, agents_event)] = palace._query(
        "SELECT id, replaces, event FROM episodes WHERE sentence LIKE "
        "'Quill told%'")
    [(users, users_replaces, users_event)] = palace._query(
        "SELECT id, replaces, event FROM episodes WHERE sentence LIKE ?",
        (FEBRUARY + "%",))
    [(own, replaced_by)] = palace._query(
        "SELECT id, replaced_by FROM episodes WHERE sentence = ?",
        (USERS_OWN,))
    # The user's correction supersedes his own earlier statement, and
    # joins the event that supersedes the one it rested on.
    assert (users_replaces, replaced_by) == (own, users)
    [(march, march_replaced_by)] = palace._query(
        "SELECT id, replaced_by FROM events WHERE text LIKE "
        "'%in March 2026.'")
    assert (march_replaced_by, users_event) == (users_event, users_event)
    assert palace._query("SELECT replaces FROM events WHERE id = ?",
                         (users_event,)) == [(march,)]
    # The agent's correction stays an episode.
    assert (agents_replaces, agents_event) == (None, None)
    assert palace._query("SELECT replaced_by FROM episodes WHERE id = ?",
                         (agents,)) == [(None,)]
    assert sorted(name for name, _ in trace
                  if name.startswith("update")) == [
        "update Fenwick", f"update {USER}", f"update {USER} & Fenwick"]
