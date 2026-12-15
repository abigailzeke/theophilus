"""Whole consolidations that resolve a correction, through the door, with
the fixtures' outputs standing in for the model: S3, whose correction puts
right the month of a move, and S5 of correction_session_fixtures.py, in
which Jonah Price puts right the house number of his neighbour, recorded
in an episode whose event changed two profiles. After each, the older
episode and its event are replaced, the profiles rewritten and the
periods marked stale, every read gives the new and never the old, and the
next rollup requests write them again; then
a stop at each step, an output refused twice and retried, hostile answers
to the selection, every output fitting its schema, and what the
selection's prompt gives against its sample, select_blocks.txt."""

import json
from datetime import date, datetime
from pathlib import Path

import jsonschema
import pytest
from session_fixtures import CET, S1, S2, S3, USER, Ep
from correction_session_fixtures import (
    CORRECTION,
    D8_REBUILT,
    REBUILT,
    RIGHT_EVENT,
    S5,
    S5_STEPS,
    WRONG,
    WRONG_EVENT,
)
from rollup_period_fixtures import AFTER_THE_YEAR, SUMMARIES
from consolidation_runner import (
    consolidate,
    fixture,
    listed,
    reasons,
    resolve,
    section,
    step_name,
)
from correction_support import (
    good_output,
    no_words_in_the_error,
    one,
    stale,
    summarised,
    updates,
)
from rollup_support import rolled_up, run

from mindpalace import MindPalace

SAMPLE = Path(__file__).with_name("select_blocks.txt")

# When the three sessions are consolidated, and when S5 is.
DECEMBER = datetime(2026, 12, 10, 23, 0, tzinfo=CET)
JANUARY = datetime(2027, 1, 7, 20, 0, tzinfo=CET)

# S3 with its correction resolved: Fenwick, whose index line dated the
# move, is rewritten too.
S3_STEPS = ["extract 1", "select 1", "decide 1", "extract 2", "decide 2",
            f"update {USER}", "update Fenwick", "update Marta Kovač",
            f"update {USER} & Fenwick", f"update {USER} & Marta Kovač"]

TABLES = ("episodes", "episode_entities", "events", "event_changes",
          "entities", "relationships", "patterns", "pattern_episodes",
          "summaries")

# The old wording of the meeting, which the episode, the event and the
# profiles held before S5's correction.
OLD = "who lives at number 12"

def consolidated(palace):
    """The three sessions consolidated, S3 with its correction resolved,
    and the clock at S5's evening."""
    palace._clock = lambda: DECEMBER
    for session in (S1, S2):
        consolidate(palace, session)
    consolidation, _, _ = consolidate(palace, S3)
    assert palace.consolidation(consolidation)["state"] == "done"
    palace._clock = lambda: JANUARY
    return palace


def snapshot(palace):
    """The record and the profiles; a row of profile history is compared
    without its id, which follows the order of the UPDATEs."""
    found = {table: palace._query(f"SELECT * FROM {table} ORDER BY 1, 2")
             for table in TABLES}
    found["profile_history"] = sorted(
        (row[1:] for row in palace._query("SELECT * FROM profile_history")),
        key=repr)
    return found


@pytest.fixture
def ready(palace):
    return consolidated(palace)


@pytest.fixture
def corrected(ready):
    """S5 consolidated after every period of the three sessions is
    summarised through the door, with the outputs of
    rollup_period_fixtures.py, so that the day S5 puts right is one
    already summarised."""
    # Seven summaries, before each day's its pass, which adds nothing, and
    # before the week's its pattern step, which finds none.
    assert len(rolled_up(ready, "year", AFTER_THE_YEAR, SUMMARIES)) == 11
    ready._clock = lambda: JANUARY
    consolidation, trace, _ = consolidate(ready, S5)
    assert ready.consolidation(consolidation)["state"] == "done"
    ready.trace = trace
    ready.s5 = consolidation
    return ready


@pytest.fixture
def ids(corrected):
    """The rows of S5's correction, by what they are."""
    palace = corrected
    return {
        "correction": one(palace, "SELECT id FROM episodes "
                          "WHERE sentence = ?", CORRECTION),
        "wrong": one(palace, "SELECT id FROM episodes WHERE sentence = ?",
                     WRONG),
        "loaf": one(palace, "SELECT id FROM episodes "
                    "WHERE instr(sentence, 'brought a loaf')"),
        "wrong_event": one(palace, "SELECT id FROM events WHERE text = ?",
                           WRONG_EVENT),
        "right_event": one(palace, "SELECT id FROM events WHERE text = ?",
                           RIGHT_EVENT),
    }


@pytest.fixture
def uninterrupted(tmp_path, key):
    """What S5 leaves when nothing goes wrong."""
    work = tmp_path / "uninterrupted"
    work.mkdir()
    with MindPalace(work / ".mindpalace", key) as palace:
        consolidated(palace)
        consolidate(palace, S5)
        return snapshot(palace)


# S3.

def test_s3_replaces_the_move_and_its_event_and_rewrites_fenwick(palace):
    palace._clock = lambda: DECEMBER
    consolidate(palace, S1)
    consolidate(palace, S2)
    consolidation, trace, _ = consolidate(palace, S3)
    assert trace == [(name, "pending") for name in S3_STEPS[:-1]] + [
        (S3_STEPS[-1], "done")]
    moved = one(palace, "SELECT id FROM episodes "
                "WHERE sentence = 'Jonah Price moved to Fenwick.'")
    fix = one(palace, "SELECT id FROM episodes "
              "WHERE instr(sentence, 'in February 2026')")
    assert palace._query("SELECT id, replaces, replaced_by FROM episodes "
                         "WHERE id IN (?, ?) ORDER BY id", (moved, fix)) == [
        (moved, None, fix), (fix, moved, None)]
    # The replacing event takes the month the correction states.
    assert palace._query(
        "SELECT id, replaces, replaced_by, starts, ends, period_kind, "
        "period_first_day FROM events WHERE id IN (1, 4) ORDER BY id") == [
        (1, None, 4, "2026-03-01T04:00:00.000+01:00",
         "2026-04-01T04:00:00.000+01:00", "month", "2026-03-02"),
        (4, 1, None, "2026-02-01T04:00:00.000+01:00",
         "2026-03-01T04:00:00.000+01:00", "month", "2026-02-02")]
    # The user's profile through the last event of the consolidation that
    # changed it; Fenwick's with no event, which the replaced move
    # concerns; the pair's through the replacement.
    assert updates(palace, consolidation) == [
        {"entity": 2, "through": 5}, {"entity": 3, "through": None},
        {"entity": 4, "through": 6}, {"relationship": 2, "through": 4},
        {"relationship": 3, "through": 6}]
    # Fenwick's profile stays empty, and its index line takes the month.
    assert palace._query("SELECT profile, index_line, profile_through "
                         "FROM entities WHERE id = 3") == [
        ("", "The town Jonah Price moved to in February 2026.", None)]
    assert palace._query("SELECT profile_through FROM relationships "
                         "WHERE id = 2") == [(4,)]


# S5, whole.

def test_the_correction_is_resolved_between_its_extract_and_its_decide(
        corrected):
    assert corrected.trace == [(name, "pending") for name in S5_STEPS[:-1]] \
        + [(S5_STEPS[-1], "done")]
    # The selection is one task, one call, its answer the episode.
    [select] = [task for task in corrected.tasks() if task["kind"] ==
                "select" and task["consolidation"] == corrected.s5]
    assert select["state"] == "done" and select["attempts"] == 0


def test_the_older_episode_and_its_event_are_replaced(corrected, ids):
    assert corrected._query(
        "SELECT id, replaces, replaced_by FROM episodes WHERE id IN (?, ?) "
        "ORDER BY id", (ids["wrong"], ids["correction"])) == [
        (ids["wrong"], None, ids["correction"]),
        (ids["correction"], ids["wrong"], None)]
    # The correction states the day of the meeting, which the replacing
    # event takes.
    whole_day = ("2026-12-08T04:00:00.000+01:00",
                 "2026-12-09T04:00:00.000+01:00", "2026-12-08")
    assert corrected._query(
        "SELECT id, replaces, replaced_by, starts, ends, period_first_day "
        "FROM events WHERE id IN (?, ?) ORDER BY id",
        (ids["wrong_event"], ids["right_event"])) == [
        (ids["wrong_event"], None, ids["right_event"], *whole_day),
        (ids["right_event"], ids["wrong_event"], None, *whole_day)]
    # The loaf keeps the event it first joined, and follows it to its
    # replacement; the correction joined the replacement.
    assert one(corrected, "SELECT event FROM episodes WHERE id = ?",
               ids["loaf"]) == ids["wrong_event"]
    assert one(corrected, "SELECT event FROM episodes WHERE id = ?",
               ids["correction"]) == ids["right_event"]
    # The episode said after the correction changed nothing.
    assert one(corrected, "SELECT event FROM episodes "
               "WHERE instr(sentence, 'busy since')") is None


def test_the_profiles_the_older_event_changed_are_rewritten(corrected):
    marta = one(corrected, "SELECT profile FROM entities WHERE id = 4")
    assert "number 14" in marta and "number 12" not in marta
    # The pair's profile gives no number; its index line does.
    for table, id in (("entities", 4), ("relationships", 3)):
        line = one(corrected, f"SELECT index_line FROM {table} "
                   "WHERE id = ?", id)
        assert "number 14" in line and "number 12" not in line, table
    # Each profile kept as it was before, in its history.
    assert "number 12" in corrected._query(
        "SELECT text FROM profile_history WHERE entity = 4 "
        "ORDER BY id DESC LIMIT 1")[0][0]
    assert one(corrected, "SELECT count(*) FROM profile_history "
               "WHERE relationship = 3") == 3
    # The user's profile rested on no event the correction touched, and is
    # rewritten because the replaced episode concerns the user.
    assert [step_name(corrected, task["id"])
            for task in reversed(corrected.tasks())
            if task["kind"] == "update"
            and task["consolidation"] == corrected.s5] == [
        f"update {USER}", "update Marta Kovač",
        f"update {USER} & Marta Kovač"]
    for table in ("entities", "relationships"):
        assert not corrected._query(
            f"SELECT id FROM {table} WHERE instr(profile, ?) "
            "OR instr(index_line, ?)", (OLD, OLD))


def test_the_day_and_what_is_above_it_are_stale(ready):
    summarised(ready)
    before = ready._query("SELECT kind, first_day, text FROM summaries")
    consolidate(ready, S5)
    assert stale(ready) == {
        ("day", date(2026, 12, 8)), ("week", date(2026, 12, 7)),
        ("month", date(2026, 12, 7)), ("year", date(2026, 1, 5))}
    # Marked, not changed: the old text stays until it is rebuilt.
    assert ready._query("SELECT kind, first_day, text FROM summaries") == \
        before


CALLS = [{"entity": "Marta Kovač"}, {"entity": "Marta"}, {"entity": USER},
         {"date": "2026-12-08"}, {"date": "2026-12"}, {"date": "2026"},
         {"words": "number 12"}, {"words": "neighbour number Marta"},
         {"of": "day:20261208"}, {"of": "week:20261207"},
         {"of": "relationship:3"}, {"of": "entity:4"}]


def test_retrieve_by_each_key_gives_the_new_and_never_the_old(
        corrected, ids):
    old = {f"episode:{ids['wrong']}", f"event:{ids['wrong_event']}"}
    new = {f"episode:{ids['correction']}", f"event:{ids['right_event']}"}
    seen = set()
    for arguments in CALLS + [{"of": f"event:{ids['right_event']}"}]:
        found = corrected.retrieve(**arguments)
        assert found, arguments
        assert not {row.id for row in found} & old, arguments
        for row in found:
            assert OLD not in row.text, (arguments, row)
        seen |= {row.id for row in found}
    assert new <= seen
    # By name and by date, the event as it now stands.
    for arguments in ({"entity": "Marta Kovač"}, {"date": "2026-12-08"},
                      {"of": "relationship:3"}):
        assert f"event:{ids['right_event']}" in {
            row.id for row in corrected.retrieve(**arguments)}, arguments
    # The day's summary is stale, so the day gives its rows instead.
    assert "day" not in {row.kind for row in corrected.retrieve(
        date="2026-12-08")}
    with pytest.raises(ValueError, match=(
            f"of is event:{ids['wrong_event']}, which has been superseded by "
            f"event:{ids['right_event']}")):
        corrected.retrieve(of=f"event:{ids['wrong_event']}")


def test_build_context_gives_the_new_and_never_the_old(corrected, ids):
    # A session that starts on Wednesday 9 December: yesterday is the day
    # of the meeting.
    parts = corrected.build_context("s-9", datetime(2026, 12, 9, 20, 0,
                                                    tzinfo=CET))
    days = parts[5].text
    assert f"[event:{ids['right_event']}] {RIGHT_EVENT}" in days
    assert f"event:{ids['wrong_event']}" not in days
    index = parts[3].text
    assert "Marta Kovač (also: Marta) — Jonah Price's neighbour at number 14" \
        in index
    # One that starts on Sunday 13 December has the day among its five.
    later = corrected.build_context("s-10", datetime(2026, 12, 13, 20, 0,
                                                     tzinfo=CET))
    assert "Tuesday 8 December 2026: its summary is out of date; 2 events " \
        "and 1 episode that belongs to no event are recorded." in \
        later[4].text
    # The messages are the conversation as it was, and hold the old
    # number; nothing the memory derived does.
    for part in parts[:6] + later[:6]:
        assert OLD not in part.text, part.name


def test_the_next_rollup_requests_write_the_summaries_again(ready):
    rolled_up(ready, "year", AFTER_THE_YEAR, SUMMARIES)
    ready._clock = lambda: JANUARY
    consolidate(ready, S5)
    ready._clock = lambda: datetime(2027, 1, 8, 10, 0, tzinfo=CET)
    assert ready.request_rollup("year") == 6
    prompts = {}
    assert run(ready, SUMMARIES | REBUILT, prompts) == [
        "decide day:20261208", "day:20261208", "pattern week:20261207",
        "week:20261207", "month:202612", "year:2026"]
    # The day is written from its rows as they are now.
    day = prompts["day:20261208"].split("# Its rows")[1]
    assert RIGHT_EVENT in day and WRONG_EVENT not in day
    assert stale(ready) == set()
    assert one(ready, "SELECT text FROM summaries WHERE kind = 'day' "
               "AND first_day = '2026-12-08'") == D8_REBUILT
    assert ready.retrieve(date="2026-12-08")[0].text.endswith(D8_REBUILT)


# A stop, and an output refused twice.

@pytest.mark.parametrize("step", S5_STEPS)
def test_a_stop_at_each_step_is_recovered(directory, key, uninterrupted,
                                          step):
    with MindPalace(directory, key) as palace:
        consolidated(palace)
        consolidation, _, task = consolidate(palace, S5, until=step)
    with MindPalace(directory, key) as palace:
        palace._clock = lambda: JANUARY
        assert palace.consolidation(consolidation)["state"] == "pending"
        assert palace.recover_tasks() == 1
        while (next_task := palace.next_task()) is not None:
            palace.complete_task(next_task.id,
                                 good_output(palace, S5, next_task))
        assert palace.consolidation(consolidation)["state"] == "done"
        assert snapshot(palace) == uninterrupted
        assert listed(palace, task.id)["attempts"] == 0


BAD = {"extract": '{"new_entities": []}', "select": '{"answer": "maybe"}',
       "decide": '{"events": "none"}', "update": '{"facts": []}'}


@pytest.mark.parametrize("step", S5_STEPS)
def test_an_output_refused_twice_fails_its_chain_until_it_is_retried(
        ready, uninterrupted, step):
    left = [2]
    good = fixture(S5)

    def answer(task, name):
        if name == step and left[0]:
            left[0] -= 1
            return BAD[task.kind]
        return good(task, name)

    consolidation, _, _ = consolidate(ready, S5, answer)
    failed = ready.consolidation(consolidation)
    assert failed["state"] == "failed"
    assert step_name(ready, failed["failed_task"]) == step
    ready.retry_task(failed["failed_task"])
    while (task := ready.next_task()) is not None:
        ready.complete_task(task.id, good_output(ready, S5, task))
    assert ready.consolidation(consolidation)["state"] == "done"
    assert snapshot(ready) == uninterrupted


# Hostile answers to the selection.

def hostile(palace, correction):
    """Each answer that must be refused, with words of its reason."""
    moved = one(palace, "SELECT id FROM episodes "
                "WHERE sentence = 'Jonah Price moved to Fenwick.'")
    newer = one(palace, "SELECT id FROM episodes "
                "WHERE instr(sentence, 'busy since')")
    wrong = one(palace, "SELECT id FROM episodes WHERE sentence = ?", WRONG)
    loaf = one(palace, "SELECT id FROM episodes "
               "WHERE instr(sentence, 'brought a loaf')")
    return {
        "an ID not on the page": (
            {"answer": 9_999}, "which is not the ID of an episode in "
                               "<candidates>"),
        "an ID beyond any row": (
            {"answer": 2 ** 70}, "which is not the ID of an episode in "
                                 "<candidates>"),
        "a replaced episode": (
            {"answer": moved}, f"answer is episode {moved}, which has "
                               "already been superseded"),
        "the correction itself": (
            {"answer": correction}, f"answer is {correction}, the "
                                    "correction itself"),
        "a newer episode": (
            {"answer": newer}, f"answer is episode {newer}, recorded after "
                               "the correction"),
        "two IDs": ({"answer": [wrong, loaf]},
                    "more than one episode; a correction supersedes one "
                    "episode"),
        "a word of another meaning": (
            {"answer": "maybe"}, 'it must be the ID of one episode in '
                                 '<candidates>, "next" or "none"'),
        "a key too many": ({"answer": wrong, "also": loaf},
                           'has "also", which is not one of its keys'),
        "no answer": ({}, 'is missing "answer"'),
    }


HOSTILE = ["an ID not on the page", "an ID beyond any row",
           "a replaced episode", "the correction itself", "a newer episode",
           "two IDs", "a word of another meaning", "a key too many",
           "no answer"]


@pytest.mark.parametrize("case", HOSTILE)
def test_a_hostile_answer_is_refused_with_its_reason(ready, case):
    _, _, task = consolidate(ready, S5, until="select 1")
    correction = one(ready, "SELECT id FROM episodes WHERE sentence = ?",
                     CORRECTION)
    output, reason = hostile(ready, correction)[case]
    before = snapshot(ready)
    assert ready.complete_task(task.id, json.dumps(output)) is False
    found = reasons(ready, task.id)
    assert any(reason in found_reason for found_reason in found), found
    assert listed(ready, task.id)["attempts"] == 1
    assert snapshot(ready) == before
    no_words_in_the_error(ready, task.id, output)
    # The next attempt is told why, and the good answer is then stored.
    again = ready.next_task()
    assert again.id == task.id and reason in again.prompt
    assert ready.complete_task(again.id, good_output(ready, S5, again))
    assert one(ready, "SELECT replaces FROM episodes WHERE id = ?",
               correction) == one(ready, "SELECT id FROM episodes "
                                  "WHERE sentence = ?", WRONG)


def test_every_good_output_fits_its_tasks_schema(palace):
    palace._clock = lambda: DECEMBER
    consolidate(palace, S1)
    consolidate(palace, S2)
    checked = []

    def checking(session):
        good = fixture(session)

        def answer(task, name):
            jsonschema.Draft202012Validator.check_schema(task.schema)
            output = good(task, name)
            jsonschema.validate(json.loads(json.dumps(resolve(
                palace, session.id, output))), task.schema)
            checked.append((session.id, task.kind))
            return output
        return answer

    consolidate(palace, S3, checking(S3))
    palace._clock = lambda: JANUARY
    consolidate(palace, S5, checking(S5))
    assert checked == [("s-3", kind) for kind in (
        "extract", "select", "decide", "extract", "decide", "update",
        "update", "update", "update", "update")] + [
        ("s-5", kind) for kind in (
            "extract", "select", "decide", "update", "update", "update")]


# What the selection's prompt gives, kept as a sample.

def selection(palace):
    _, _, task = consolidate(palace, S5, until="select 1")
    return task


RULE = "=" * 40

# The blocks of the prompt that code lays out.
GIVEN = ("correction", "candidates", "page")


def sample(task):
    """What the prompt gives in each of its blocks, and its schema, as
    select_blocks.txt holds them after its header: what code lays
    out, and none of the template's own words."""
    blocks = "\n\n".join(
        f"<{tag}>\n{section(task.prompt, tag)}\n</{tag}>" for tag in GIVEN)
    return f"{blocks}\n\n{RULE}\n\n{json.dumps(task.schema, indent=2)}\n"


def test_the_selection_prompt_gives_the_correction_and_a_page_of_candidates(
        ready):
    task = selection(ready)
    candidates = task.prompt.rsplit("<candidates>\n", 1)[1].split(
        "\n</candidates>", 1)[0]
    # The episode it corrects comes first, and the correction itself, the
    # episodes recorded after it and the episode S3 replaced never come.
    assert candidates.startswith(
        '<episode id="7" time="Tuesday 8 December 2026">\n'
        f"{WRONG}\n</episode>")
    assert CORRECTION not in candidates and "busy since" not in candidates
    assert "Jonah Price moved to Fenwick.\n" not in candidates
    assert "Page 1 of at most 3. This is the last page" in task.prompt
    assert task.schema["properties"]["answer"]["anyOf"][1]["enum"] == [
        "none"]


def test_what_the_selection_prompt_gives_is_the_sample(ready):
    header, rule, carried = SAMPLE.read_text(encoding="utf-8").partition(
        f"{RULE}\n\n")
    assert rule and header.startswith("Carried, as data alone.")
    assert sample(selection(ready)) == carried


def test_the_good_answer_names_a_candidate(ready):
    task = selection(ready)
    answer = resolve(ready, S5.id, {"answer": Ep(WRONG)})["answer"]
    assert answer in task.schema["properties"]["answer"]["anyOf"][0]["enum"]
