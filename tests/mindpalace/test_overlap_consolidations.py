"""Whole consolidations of a session cut into three segments, through the
door, from the first message recorded to the last profile written, with
outputs written by hand standing in for the model. The first segment ends
with the message that names the user's sister-in-law in full, and the
second opens with a pronoun for her: read with that message for context
only, the second segment's EXTRACT names her, by the entity the first
made or as a new entity of its own, and records nothing from the message
given for context, which no episode can name as the message it was said
in."""

import pytest
from session_fixtures import (
    AGENT,
    USER,
    Ent,
    Ep,
    Msg,
    episode,
    profile,
)
from shared_support import at
from consolidation_runner import (
    Several,
    answers,
    drive,
    message_ids,
    section,
)
from overlap_support import FIRST_PART, NOTHING, context, rendered, tokens

SISTER = "Dana Whitlock"

# (minute, sender, text): the first segment ends where she is named, and
# the second opens with "she".
MESSAGES = [
    (0, "user", "Long shift at the depot, the vans were late again."),
    (1, "agent", "That sounds tiring. How was the rest of your day?"),
    (5, "user", f"My sister-in-law, {SISTER}, rang while I was cooking."),
    (6, "user", "She resigned from the hospital today, after eleven years "
                "there."),
    (7, "agent", "That's a big step. How is she feeling about it?"),
    (10, "user", "Relieved, she said. She starts at a clinic in Fenwick in "
                 "January."),
    (12, "user", "Anyway, I'm off to bed. Goodnight!"),
    (12, "agent", "Goodnight, Jonah."),
]

SEGMENTS = [[1, 2, 3], [4, 5, 6], [7, 8]]

VANS = episode("The vans at Jonah Price's depot were late again.",
               [Ent(USER)], Msg("vans were late"))

# Told in the first segment, where she is a new entity, named by her name.
PHONED = episode(f"{SISTER}, the sister-in-law of Jonah Price, phoned him.",
                 [Ent(USER), SISTER], Msg(f"{SISTER}, rang"), "2026-12-07")

RESIGNED = episode(f"{SISTER} resigned from the hospital after eleven "
                   "years there.", [Ent(SISTER)], Msg("She resigned"),
                   "2026-12-07")

CLINIC = episode(f"{SISTER} starts at a clinic in Fenwick in January 2027.",
                 [Ent(SISTER)], Msg("clinic in Fenwick"))

NEW_SISTER = {"name": SISTER, "aliases": ["Dana"],
              "index_line": "Jonah Price's sister-in-law."}


def decided(text, words):
    return {"events": [{"text": text, "episodes": [Ep(words)],
                        "entities": [Ent(SISTER)], "pairs": []}]}


SECOND_DECIDE = decided(f"{SISTER} resigned from the hospital on 7 December "
                        "2026, after eleven years there.", "resigned")

UPDATE = profile(
    facts=[f"{SISTER} is Jonah Price's sister-in-law.",
           f"{SISTER} resigned from the hospital on 7 December 2026, after "
           "eleven years there."],
    index_line="Jonah Price's sister-in-law.")


@pytest.fixture
def begun(palace):
    """The session recorded, cut into its three segments by the segment
    size, with the overlap at its default, and its consolidation begun:
    its id."""
    palace.set_parties(AGENT, USER)
    sizes = []
    for id, (minute, sender, text) in enumerate(MESSAGES, start=1):
        palace.record_message("s-1", at(2026, 12, 7, 18, minute), sender,
                              text)
        sizes.append(tokens(rendered(
            id, minute, text, sender=AGENT if sender == "agent" else USER)))
    segment = max(sum(sizes[0:3]), sum(sizes[3:6]), sum(sizes[6:8]))
    assert sum(sizes[0:4]) > segment and sum(sizes[3:7]) > segment
    # A tenth of the segment fits no whole message: one is given.
    assert segment // 10 < min(sizes)
    palace.set_settings({"segment_tokens": segment})
    return palace.begin_consolidation("s-1")


def run(palace, consolidation, outputs):
    """Drives the consolidation with the outputs given by step: the trace,
    and the prompt of each attempt of each step taken."""
    prompts = {}
    given = answers(outputs)

    def answer(task, name):
        prompts[(name, task.attempt)] = task.prompt
        return given(task, name)

    trace, _ = drive(palace, consolidation, answer, "s-1")
    return trace, prompts


def one(palace, sql, *parameters):
    [row] = palace._query(sql, parameters)
    return row


def sisters(palace):
    """The entities of her name, each with the task that made it."""
    return palace._query("SELECT id, task FROM entities WHERE name_key = ?",
                         (SISTER.lower(),))


def concerns(palace, words):
    """The names of the entities the one episode holding the words
    concerns."""
    return [name for (name,) in palace._query(
        "SELECT entities.name FROM episodes "
        "JOIN episode_entities ON episode_entities.episode = episodes.id "
        "JOIN entities ON entities.id = episode_entities.entity "
        "WHERE instr(episodes.sentence, ?) ORDER BY entities.id", (words,))]


def task_of(palace, kind, segment):
    [(id,)] = palace._query(
        "SELECT id FROM tasks WHERE kind = ? AND "
        "json_extract(input, '$.segment') = ?", (kind, segment))
    return id


def test_a_person_named_only_before_the_segment_is_named_by_her_entity(
        palace, begun):
    trace, prompts = run(palace, begun, {
        "extract 1": {"new_entities": [NEW_SISTER],
                      "episodes": [VANS, PHONED]},
        "decide 1": decided(f"{SISTER} phoned Jonah Price on 7 December "
                            "2026.", "phoned"),
        "extract 2": {"new_entities": [], "episodes": [RESIGNED, CLINIC]},
        "decide 2": SECOND_DECIDE,
        "extract 3": NOTHING,
        f"update {SISTER}": UPDATE,
    })
    assert [name for name, _ in trace] == [
        "extract 1", "decide 1", "extract 2", "decide 2", "extract 3",
        f"update {SISTER}"]
    assert palace.consolidation(begun)["state"] == "done"
    # Each EXTRACT is given the last message of the segment before.
    assert [(context(prompts[(f"extract {n}", 1)]),
             message_ids(prompts[(f"extract {n}", 1)])) for n in (1, 2, 3)] \
        == [(FIRST_PART, SEGMENTS[0]), ([3], SEGMENTS[1]), ([6], SEGMENTS[2])]
    # The second sees her name in the message before and in the index, and
    # only "she" in its own messages.
    second = prompts[("extract 2", 1)]
    assert SISTER in section(second, "context_messages")
    assert SISTER not in section(second, "messages")
    assert f"[3] {SISTER} (also: Dana) — Jonah Price's sister-in-law." in \
        section(second, "entity_index")
    # One entity of her, which the first made, and her resignation
    # concerns it.
    assert sisters(palace) == [(3, task_of(palace, "extract", 1))]
    assert concerns(palace, "resigned") == [SISTER]
    # Nothing is recorded twice from the message given for context.
    assert one(palace, "SELECT count(*) FROM episodes WHERE "
               "instr(sentence, 'phoned')") == (1,)
    assert palace._query(
        "SELECT starts, ends FROM episodes WHERE task = ? ORDER BY id",
        (task_of(palace, "extract", 2),)) == [
        ("2026-12-07T04:00:00.000+08:00", "2026-12-08T04:00:00.000+08:00"),
        ("2026-12-07T18:10:00.000+08:00", "2026-12-07T18:10:00.000+08:00")]
    assert one(palace, "SELECT profile FROM entities WHERE id = 3")[0] == (
        "## Facts\n\n"
        f"- {SISTER} is Jonah Price's sister-in-law.\n"
        f"- {SISTER} resigned from the hospital on 7 December 2026, after "
        "eleven years there.\n\n"
        "## State\n\nNothing recorded.\n\n"
        "## Essence\n\nNothing recorded.")


def test_a_person_named_only_before_the_segment_may_be_made_by_it(
        palace, begun):
    # The first segment's EXTRACT left her out; the second makes her, by
    # the name the message before gives her in full.
    trace, prompts = run(palace, begun, {
        "extract 1": {"new_entities": [], "episodes": [VANS]},
        "decide 1": {"events": []},
        "extract 2": {"new_entities": [NEW_SISTER | {
            "index_line": "Jonah Price's sister-in-law, who resigned from "
                          "the hospital."}],
            "episodes": [RESIGNED | {"entities": [SISTER]},
                         CLINIC | {"entities": [SISTER]}]},
        "decide 2": SECOND_DECIDE,
        "extract 3": NOTHING,
        f"update {SISTER}": UPDATE,
    })
    assert palace.consolidation(begun)["state"] == "done"
    assert SISTER not in section(prompts[("extract 2", 1)], "entity_index")
    assert SISTER in section(prompts[("extract 2", 1)], "context_messages")
    assert sisters(palace) == [(3, task_of(palace, "extract", 2))]
    assert concerns(palace, "resigned") == [SISTER]
    assert concerns(palace, "clinic") == [SISTER]
    assert [name for name, _ in trace][-1] == f"update {SISTER}"


def test_an_episode_said_in_the_message_before_is_refused_then_retried(
        palace, begun):
    by_the_message_before = RESIGNED | {"message": Msg(f"{SISTER}, rang")}
    trace, prompts = run(palace, begun, {
        "extract 1": {"new_entities": [NEW_SISTER],
                      "episodes": [VANS, PHONED]},
        "decide 1": decided(f"{SISTER} phoned Jonah Price on 7 December "
                            "2026.", "phoned"),
        "extract 2": Several([
            {"new_entities": [], "episodes": [by_the_message_before,
                                              CLINIC]},
            {"new_entities": [], "episodes": [RESIGNED, CLINIC]}]),
        "decide 2": SECOND_DECIDE,
        "extract 3": NOTHING,
        f"update {SISTER}": UPDATE,
    })
    assert [name for name, _ in trace][:4] == [
        "extract 1", "decide 1", "extract 2", "extract 2"]
    assert palace.consolidation(begun)["state"] == "done"
    retried = prompts[("extract 2", 2)]
    assert retried.startswith(prompts[("extract 2", 1)])
    assert (f'- episodes[0] ("{SISTER} resigned from the hospital after '
            'ele…").message is 3, a message in <context_messages>, given '
            "for context only; give the ID of the message in <messages> the "
            "episode was said in, or leave the episode out\n") in retried
    second = task_of(palace, "extract", 2)
    assert one(palace, "SELECT attempts, state, reasons FROM tasks "
               "WHERE id = ?", second) == (1, "done", None)
    # The refused output stored nothing: the episodes are the retry's.
    assert one(palace, "SELECT count(*) FROM episodes WHERE task = ?",
               second) == (2,)
