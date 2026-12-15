"""SELECT through the door: each correction of a segment resolved in turn,
between its EXTRACT and its DECIDE; its candidates, found three ways and
ranked, thirty to a page and three pages at most; its prompt and schema;
what each answer does; a selection whose correction or candidates went
before it was taken; what a selection writes; and a stop or a fault on
the way.

Each test builds the earlier record through the door, one consolidation
at a time, and then drives the correction's session task by task, with
the model's outputs written in the test."""

import json
from datetime import date

import pytest
from consolidation_runner import listed, section, task_input
from correction_support import (
    JONAH,
    an_event,
    answer,
    at,
    candidates,
    correction,
    decided,
    happening,
    one,
    parent,
    prepared,
    said,
    stale,
    summarised,
    take,
)

from mindpalace.logic import selection
from mindpalace.prompts import render


@pytest.fixture
def ready(palace):
    return prepared(palace)


def replaces(palace, episode):
    return one(palace, "SELECT replaces FROM episodes WHERE id = ?", episode)


def walks(palace, count):
    """An earlier session of count walks of the user's, each at its own
    minute of Thursday 3 December 2026, from 09:00."""
    _, _, ids = said(palace, "s-0", [
        happening(f"Jonah Price walked {number} miles.",
                  time=at(12, 3, 9 + number // 60, number % 60))
        for number in range(count)], at(12, 3, 9))
    decided(palace)
    return ids


def never_walked(palace):
    return said(palace, "s-c", [correction(
        "Jonah Price never walked, as recorded before.")], at(12, 15, 20))


# The order.

def test_each_correction_of_a_segment_is_selected_in_turn_then_decided(
        ready):
    _, _, [hall, five] = said(ready, "s-0", [
        happening("Jonah Price sang at the hall."),
        happening("Jonah Price ran 5k.")], at(12, 3))
    decided(ready)
    _, extract, [church, walk, ten] = said(ready, "s-c", [
        correction("Jonah Price sang at the church, not at the hall."),
        happening("Jonah Price walked to the depot."),
        correction("Jonah Price ran 10k, not 5k.")], at(12, 15, 20))
    first = take(ready, "select")
    input = task_input(ready, first.id)[1]
    assert (input["correction"], input["extract"], input["page"],
            input["shown"], parent(ready, first)) == (
        church, extract.id, 1, [], extract.id)
    assert answer(ready, first, {"answer": hall})
    second = take(ready, "select")
    input = task_input(ready, second.id)[1]
    assert (input["correction"], input["page"], parent(ready, second)) == (
        ten, 1, first.id)
    assert answer(ready, second, {"answer": five})
    decide = take(ready, "decide")
    assert task_input(ready, decide.id)[1]["extract"] == extract.id
    assert parent(ready, decide) == second.id
    # The walk is among DECIDE's episodes; the two replaced are not.
    episodes = section(decide.prompt, "episodes")
    assert f'id="{walk}"' in episodes
    assert f'id="{hall}"' not in episodes and f'id="{five}"' not in episodes


def test_a_segment_with_no_correction_goes_from_extract_to_decide(ready):
    said(ready, "s-0", [happening("Jonah Price sang at the hall.")],
         at(12, 3))
    decided(ready)
    _, extract, _ = said(ready, "s-h", [
        happening("Jonah Price walked to the depot.")], at(12, 15, 20))
    decide = take(ready, "decide")
    assert parent(ready, decide) == extract.id
    assert "Corrections resolved" not in decide.prompt
    assert "replaces" not in json.dumps(decide.schema)


def test_a_correction_with_no_candidate_at_all_has_no_selection(ready):
    # The first thing the memory ever holds: nothing earlier to replace.
    _, extract, [fix] = said(ready, "s-0", [correction(
        "Jonah Price sang at the church, not at the hall.")],
        at(12, 15, 20))
    decide = take(ready, "decide")
    assert parent(ready, decide) == extract.id
    assert [row for row in ready.tasks() if row["kind"] == "select"] == []
    assert replaces(ready, fix) is None


# The candidates.

def test_the_candidates_are_thirty_to_a_page(ready):
    walks(ready, 35)
    never_walked(ready)
    task = take(ready, "select")
    assert len(candidates(task)) == 30
    assert 'A further page can be asked for with "next"' in task.prompt


def test_the_candidates_are_live_episodes_recorded_before_the_correction(
        ready):
    _, _, [live, wrong] = said(ready, "s-0", [
        happening("Jonah Price sang at the hall."),
        happening("Jonah Price sang at the depot.")], at(12, 3))
    decided(ready)
    _, _, [fixed] = said(ready, "s-1", [correction(
        "Jonah Price sang at the pub, not at the depot.")], at(12, 4))
    decided(ready, selections={fixed: wrong})
    _, _, [before, fix, after] = said(ready, "s-c", [
        happening("Jonah Price sang at the hall again."),
        correction("Jonah Price sang at the church, not at the hall."),
        happening("Jonah Price sings at the hall on Fridays.")],
        at(12, 15, 20))
    task = take(ready, "select")
    assert set(candidates(task)) == {live, fixed, before}
    # Never the correction itself, one replaced, or one recorded after.
    assert not {fix, wrong, after} & set(candidates(task))


def test_candidates_are_found_by_entity_words_and_period_and_ranked(ready):
    # The correction concerns Fenwick, says "lido", and states May.
    _, _, [gala, june, swam, walked, baked, again, _] = said(ready, "s-0", [
        happening("Fenwick's lido held a gala.", ["Fenwick"],
                  time=at(5, 20)),
        happening("Fenwick's lido opened in June 2026.", ["Fenwick"],
                  time="2026-06"),
        happening("Jonah Price swam at the lido.", time=at(12, 2)),
        happening("Marta Kovač walked.", ["Fenwick"], time=at(12, 2)),
        happening("Jonah Price baked.", time=at(5, 10)),
        happening("Jonah Price baked again.", time=at(5, 11)),
        happening("Jonah Price cycled.", time=at(12, 2))], at(12, 3))
    decided(ready)
    said(ready, "s-c", [correction(
        "Fenwick's lido opened in May 2026, not in June 2026.", ["Fenwick"],
        time="2026-05")], at(12, 15, 20))
    # Found three ways, then two, then one: by words, ranked by how well
    # they match, then by entities shared, then the latest first. The
    # cycling is found by none of the three ways.
    assert candidates(take(ready, "select")) == [
        gala, june, swam, walked, again, baked]


# Candidates found by the time a correction states: those whose range
# overlaps its own. Each earlier row here concerns Fenwick alone and
# shares no word with the correction, so that nothing else finds it.

def lido(palace, *rows):
    """An earlier session, told on Monday 7 December 2026, of rows about
    Fenwick's lido, each a sentence and its "when"; gives their ids."""
    _, _, ids = said(palace, "s-0", [
        happening(sentence, ["Fenwick"], time=when)
        for sentence, when in rows], at(12, 7, 9))
    decided(palace)
    return ids


def baked(palace, when):
    """A correction about the user's baking with this "when", told on 15
    December."""
    return said(palace, "s-c", [correction(
        "Jonah Price baked then, not as recorded before.", time=when)],
        at(12, 15, 20))


WEEKEND = {"from": "2026-12-05", "to": "2026-12-06"}


@pytest.mark.parametrize("when", ["2026-12-05", "2026-12-06"],
                         ids=["Saturday", "Sunday"])
def test_a_weekend_is_found_by_a_correction_dated_to_either_of_its_days(
        ready, when):
    weekend, _, _ = lido(
        ready, ("Fenwick's lido was shut.", WEEKEND),
        ("Fenwick's lido was drained.", "2026-12-04"),
        ("Fenwick's lido was filled.", "2026-12-07"))
    baked(ready, when)
    assert candidates(take(ready, "select")) == [weekend]


def test_a_range_ends_as_the_next_day_starts_and_is_not_found_from_it(
        ready):
    lido(ready, ("Fenwick's lido was shut.", WEEKEND),
         ("Fenwick's lido was drained.", "2026-12-04"))
    # Tuesday 8 December overlaps neither, so the correction has no
    # candidate at all, and no selection.
    baked(ready, "2026-12-08")
    take(ready, "decide")


def test_a_correction_over_several_days_finds_what_any_of_them_holds(ready):
    # From Saturday 5 to Monday 7 December 2026.
    found = lido(
        ready,
        ("Fenwick's lido was drained.", "2026-12-04"),
        ("Fenwick's lido was shut.", WEEKEND),
        ("Fenwick's lido was swept.", "2026-12-06T11:30"),
        ("Fenwick's lido was filled.", "2026-12-07"),
        ("Fenwick's lido was painted.", "2026-12"),
        ("Fenwick's lido was busy.", "2026"),
        ("Fenwick's lido was mended.",
         {"from": "2026-11-30", "to": "2026-12-05"}),
        ("Fenwick's lido was inspected.", None))
    drained, shut, swept, filled, painted, busy, mended, inspected = found
    baked(ready, {"from": "2026-12-05", "to": "2026-12-07"})
    # Every row but Friday's: each found one way, the latest first. The
    # inspection was told at 09:00 on Monday, a moment inside the range.
    assert candidates(take(ready, "select")) == [
        inspected, mended, busy, painted, filled, swept, shut]
    assert drained not in found[1:]


def test_a_correction_that_states_a_time_of_day_finds_what_holds_that_moment(
        ready):
    found = lido(
        ready,
        ("Fenwick's lido was shut.", WEEKEND),
        ("Fenwick's lido was swept.", "2026-12-06T11:30"),
        ("Fenwick's lido was mopped.", "2026-12-06T11:31"),
        ("Fenwick's lido was drained.", "2026-12-05"),
        ("Fenwick's lido was painted.", "2026-12"))
    shut, swept, _, _, painted = found
    baked(ready, "2026-12-06T11:30")
    assert candidates(take(ready, "select")) == [painted, swept, shut]


def test_a_correction_at_the_moment_of_its_message_finds_none_by_time(ready):
    # It states no time, so the rows of the day it was said on are not
    # its candidates.
    _, _, [same_day] = said(ready, "s-0", [happening(
        "Fenwick's lido was shut.", ["Fenwick"], time="2026-12-15")],
        at(12, 15, 9))
    decided(ready)
    baked(ready, None)
    take(ready, "decide")
    assert replaces(ready, same_day + 1) is None


def test_the_prompt_words_each_range_in_its_form(ready):
    shut, swept, filled, painted, mended = lido(
        ready,
        ("Fenwick's lido was shut.", WEEKEND),
        ("Fenwick's lido was swept.", "2026-12-06T11:30"),
        ("Fenwick's lido was filled.", "2026-12-06"),
        ("Fenwick's lido was painted.", "2026-12"),
        ("Fenwick's lido was mended.",
         {"from": "2026-11-28", "to": "2026-12-06"}))
    _, _, [fix] = baked(ready, WEEKEND)
    task = take(ready, "select")
    assert section(task.prompt, "correction") == (
        f'<episode id="{fix}" time="5 to 6 December 2026" '
        'concerns="Jonah Price [2]">\n'
        "Jonah Price baked then, not as recorded before.\n</episode>")
    assert section(task.prompt, "candidates") == "\n\n".join(
        f'<episode id="{id}" time="{time}">\n{sentence}\n</episode>'
        for id, time, sentence in [
            (mended, "28 November to 6 December 2026",
             "Fenwick's lido was mended."),
            (painted, "December 2026", "Fenwick's lido was painted."),
            (filled, "Sunday 6 December 2026", "Fenwick's lido was filled."),
            (swept, "Sunday 6 December 2026, 11:30",
             "Fenwick's lido was swept."),
            (shut, "5 to 6 December 2026", "Fenwick's lido was shut.")])


# The prompt and the schema.

def test_the_prompt_gives_the_correction_its_candidates_and_its_page(
        ready):
    _, _, [moved, met] = said(ready, "s-0", [
        happening("Jonah Price moved to Fenwick.", [JONAH, "Fenwick"],
                  time="2026-03"),
        happening("Jonah Price met Marta Kovač.", [JONAH, "Marta Kovač"],
                  time=at(12, 8, 19, 45))], at(12, 8, 20))
    decided(ready)
    _, _, [fix] = said(ready, "s-c", [correction(
        "Jonah Price moved to Fenwick in February 2026, not in March 2026.",
        [JONAH, "Fenwick"], time="2026-02")], at(12, 15, 20))
    task = take(ready, "select")
    # The template, rendered strictly with the three places bound.
    assert task.prompt == render(
        "select",
        correction=f'<episode id="{fix}" time="February 2026" '
                   'concerns="Jonah Price [2], Fenwick [3]">\n'
                   "Jonah Price moved to Fenwick in February 2026, not in "
                   "March 2026.\n</episode>",
        candidates=f'<episode id="{moved}" time="March 2026">\n'
                   "Jonah Price moved to Fenwick.\n</episode>\n\n"
                   f'<episode id="{met}" time="Tuesday 8 December 2026, '
                   '19:45">\nJonah Price met Marta Kovač.\n</episode>',
        page="Page 1 of at most 3. This is the last page: the memory holds "
             "no further episode to show.")
    assert task.schema["properties"]["answer"]["anyOf"] == [
        {"type": "integer", "enum": [moved, met]},
        {"type": "string", "enum": ["none"]}]


def test_the_answer_is_an_id_on_the_page_next_or_none(ready):
    walks(ready, 35)
    never_walked(ready)
    task = take(ready, "select")
    assert task.schema == {
        "type": "object",
        "properties": {"answer": {"anyOf": [
            {"type": "integer", "enum": candidates(task)},
            {"type": "string", "enum": ["next", "none"]}]}},
        "required": ["answer"], "additionalProperties": False}
    # The prompt asks for the one episode that states the wrong thing, the
    # latest of several, and never one that is merely related.
    for words in ("states the very thing that the correction says is wrong",
                  "choose the latest", "Never choose an episode because it "
                  "is related", "Give one ID, never two"):
        assert words in task.prompt


# What each answer does.

def test_an_id_makes_the_correction_replace_that_episode_once(ready):
    _, _, [hall, _] = said(ready, "s-0", [
        happening("Jonah Price sang at the hall."),
        happening("Jonah Price sang at the pub.")], at(12, 3))
    decided(ready)
    _, _, [fix] = said(ready, "s-c", [correction(
        "Jonah Price sang at the church, not at the hall.")],
        at(12, 15, 20))
    assert answer(ready, take(ready, "select"), {"answer": hall})
    assert replaces(ready, fix) == hall
    assert one(ready, "SELECT replaced_by FROM episodes WHERE id = ?",
               hall) == fix
    decided(ready)
    # A later correction is never offered the replaced episode, and is
    # offered the correction that replaced it.
    said(ready, "s-d", [correction(
        "Jonah Price sang at the chapel, not at the hall.")],
        at(12, 16, 20))
    later = candidates(take(ready, "select"))
    assert fix in later and hall not in later


def test_three_pages_at_most_then_nothing_is_replaced(ready):
    walks(ready, 100)
    _, extract, [fix] = never_walked(ready)
    shown = []
    for page in (1, 2, 3):
        task = take(ready, "select")
        assert task_input(ready, task.id)[1]["page"] == page
        assert task_input(ready, task.id)[1]["shown"] == shown
        # Each page leaves out what the pages before it showed.
        assert not set(candidates(task)) & set(shown)
        shown += candidates(task)
        assert answer(ready, task, {"answer": "next"})
    # The third page offered no next, and its "next" ends the selection.
    assert task.schema["properties"]["answer"]["anyOf"][1]["enum"] == [
        "none"]
    assert "Page 3 of at most 3. This is the last page." in task.prompt
    assert len(shown) == 90
    decide = take(ready, "decide")
    assert task_input(ready, decide.id)[1]["extract"] == extract.id
    # The correction replaces nothing, and DECIDE is given it like any
    # other episode, with no section of corrections.
    assert replaces(ready, fix) is None
    assert f'<episode id="{fix}"' in section(decide.prompt, "episodes")
    assert "Corrections resolved" not in decide.prompt
    assert "replaces" not in json.dumps(decide.schema)


def test_an_answer_of_none_ends_it(ready):
    walks(ready, 70)
    _, _, [fix] = never_walked(ready)
    assert answer(ready, take(ready, "select"), {"answer": "none"})
    take(ready, "decide")
    assert replaces(ready, fix) is None
    assert len([row for row in ready.tasks()
                if row["kind"] == "select"]) == 1


def test_a_next_with_no_page_left_ends_it(ready):
    walks(ready, 40)
    never_walked(ready)
    assert answer(ready, take(ready, "select"), {"answer": "next"})
    second = take(ready, "select")
    assert len(candidates(second)) == 10
    assert "This is the last page: the memory holds no further episode" \
        in second.prompt
    # Asked for all the same, there is no next page.
    assert answer(ready, second, {"answer": "next"})
    take(ready, "decide")


def test_a_correction_costs_one_to_three_calls_more(ready):
    ids = walks(ready, 70)
    first, _, _ = said(ready, "s-a", [correction(
        "Jonah Price walked 3 miles, not 2 miles.")], at(12, 15, 20))
    assert answer(ready, take(ready, "select"), {"answer": ids[2]})
    decided(ready)
    second, _, _ = said(ready, "s-b", [correction(
        "Jonah Price never swam, as recorded before.")], at(12, 16, 20))
    for _ in range(3):
        assert answer(ready, take(ready, "select"), {"answer": "next"})
    decided(ready)
    calls = [len([row for row in ready.tasks() if row["kind"] == "select"
                  and row["consolidation"] == consolidation])
             for consolidation in (first, second)]
    assert calls == [1, 3]


# A selection whose correction or candidates went before it was taken.

def fail_twice(palace, task):
    palace.fail_task(task.id, "the provider is down")
    again = palace.next_task()
    assert again.id == task.id
    palace.fail_task(again.id, "the provider is down")


def test_a_selection_whose_candidates_went_meanwhile_ends_with_no_call(
        ready):
    _, _, [hall] = said(ready, "s-0", [
        happening("Jonah Price sang at the hall.")], at(12, 3))
    decided(ready)
    _, _, [church] = said(ready, "s-a", [correction(
        "Jonah Price sang at the church, not at the hall.")],
        at(12, 15, 20))
    waiting = take(ready, "select")
    fail_twice(ready, waiting)
    # Another consolidation's correction replaces the only candidate
    # before the selection is taken again.
    _, _, [pub] = said(ready, "s-b", [correction(
        "Jonah Price sang at the pub, not at the hall.")], at(12, 15, 21))
    decided(ready, selections={pub: hall})
    ready.retry_task(waiting.id)
    decide = take(ready, "decide")
    assert parent(ready, decide) == waiting.id
    row = listed(ready, waiting.id)
    assert (row["state"], row["error"], row["attempts"]) == ("done", None,
                                                             0)
    assert one(ready, "SELECT output FROM tasks WHERE id = ?",
               waiting.id) is None
    assert replaces(ready, church) is None


def test_a_selection_whose_correction_was_replaced_meanwhile_ends(ready):
    said(ready, "s-0", [happening("Jonah Price sang at the hall.")],
         at(12, 3))
    decided(ready)
    first, _, [church] = said(ready, "s-a", [correction(
        "Jonah Price sang at the church, not at the hall.")],
        at(12, 15, 20))
    waiting = take(ready, "select")
    fail_twice(ready, waiting)
    # Another consolidation's correction replaces the correction itself.
    _, _, [pub] = said(ready, "s-b", [correction(
        "Jonah Price sang at the pub, not at the church.")], at(12, 15, 21))
    decided(ready, selections={pub: church})
    ready.retry_task(waiting.id)
    # The selection, and the DECIDE of a segment with no live episode
    # left, are done with no call, and the consolidation with them.
    assert ready.next_task() is None
    assert ready.consolidation(first) == {
        "state": "done", "failed_task": None, "tasks_done": 3,
        "tasks_pending": 0}
    assert ready._query(
        "SELECT kind, output FROM tasks WHERE consolidation = ? "
        "AND kind <> 'extract'", (first,)) == [("select", None),
                                              ("decide", None)]


# What a selection writes.

@pytest.mark.parametrize("in_an_event", [False, True],
                         ids=["of no event", "in an event"])
def test_a_selection_marks_the_replaced_episodes_period_stale_and_no_more(
        ready, in_an_event):
    _, _, [hall, _, _] = said(ready, "s-0", [
        happening("Jonah Price sang at the hall.", time=at(12, 8)),
        happening("Jonah Price walked to the canal.", time=at(12, 9)),
        happening("Jonah Price wrote a letter.", time=at(12, 15, 10))],
        at(12, 8))
    decided(ready, [an_event("Jonah Price sang at the hall on 8 December "
                             "2026.", [hall], entities=[JONAH])]
            if in_an_event else ())
    summarised(ready)
    _, _, [fix] = said(ready, "s-c", [correction(
        "Jonah Price sang at the church, not at the hall.")],
        at(12, 15, 20))
    # EXTRACT marked the correction's own day, with what is above it.
    marked = {("day", date(2026, 12, 15)), ("week", date(2026, 12, 14)),
              ("month", date(2026, 12, 7)), ("year", date(2026, 1, 5))}
    assert stale(ready) == marked
    record = {table: ready._query(f"SELECT * FROM {table}") for table in (
        "events", "event_changes", "entities", "relationships",
        "profile_history")}
    assert answer(ready, take(ready, "select"), {"answer": hall})
    assert replaces(ready, fix) == hall
    assert one(ready, "SELECT replaced_by FROM episodes WHERE id = ?",
               hall) == fix
    # The selection marked the replaced episode's day and its week.
    assert stale(ready) == marked | {("day", date(2026, 12, 8)),
                                     ("week", date(2026, 12, 7))}
    # No event and no profile changed.
    assert {table: ready._query(f"SELECT * FROM {table}")
            for table in record} == record


def test_a_replaced_episode_of_a_week_marks_its_week_and_no_day(ready):
    # The weekend of 5 and 6 December 2026 belongs to the week of Monday
    # 30 November, and so to November. A row of that Saturday gives its day
    # a summary, which the weekend's row does not reach.
    _, _, [weekend, _] = said(ready, "s-0", [
        happening("Jonah Price walked the canal path.",
                  time={"from": "2026-12-05", "to": "2026-12-06"}),
        happening("Jonah Price bought boots.", time="2026-12-05")],
        at(12, 7, 9))
    decided(ready)
    summarised(ready)
    said(ready, "s-c", [correction(
        "Jonah Price walked the canal path on 12 December 2026, not on the "
        "weekend before.", time="2026-12-12")], at(12, 15, 20))
    # EXTRACT marked the year alone: nothing of the week of 7 December
    # was summarised.
    assert stale(ready) == {("year", date(2026, 1, 5))}
    assert answer(ready, take(ready, "select"), {"answer": weekend})
    assert stale(ready) == {("year", date(2026, 1, 5)),
                            ("week", date(2026, 11, 30)),
                            ("month", date(2026, 11, 2))}


def test_a_replaced_episode_of_a_month_marks_its_month(ready):
    # A row of Monday 2 March gives its day and its week a summary, which
    # a row of March as a whole does not reach.
    _, _, [moved, _] = said(ready, "s-0", [
        happening("Jonah Price moved to Fenwick.", [JONAH, "Fenwick"],
                  time="2026-03"),
        happening("Jonah Price packed boxes.", time=at(3, 2))], at(12, 3))
    decided(ready)
    summarised(ready)
    said(ready, "s-c", [correction(
        "Jonah Price moved to Fenwick in February 2026, not in March 2026.",
        [JONAH, "Fenwick"], time="2026-02")], at(12, 15, 20))
    # EXTRACT marked February, which has no summary, and the year.
    assert stale(ready) == {("year", date(2026, 1, 5))}
    assert answer(ready, take(ready, "select"), {"answer": moved})
    assert stale(ready) == {("year", date(2026, 1, 5)),
                            ("month", date(2026, 3, 2))}


# A stop, and a fault.

def test_a_stop_between_pages_takes_up_the_same_page_again(ready):
    walks(ready, 70)
    never_walked(ready)
    assert answer(ready, take(ready, "select"), {"answer": "next"})
    second = take(ready, "select")
    # The process stops with the second page in flight.
    assert ready.recover_tasks() == 1
    again = take(ready, "select")
    assert again.id == second.id and again.prompt == second.prompt
    assert candidates(again) == candidates(second)
    assert answer(ready, again, {"answer": candidates(again)[0]})
    take(ready, "decide")


def test_a_fault_in_the_selections_code_fails_it_and_retry_resumes(
        ready, monkeypatch):
    _, _, [hall] = said(ready, "s-0", [
        happening("Jonah Price sang at the hall.")], at(12, 3))
    decided(ready)

    def broken(*arguments, **keywords):
        raise RuntimeError("no page today")

    monkeypatch.setattr(selection, "page", broken)
    said(ready, "s-c", [correction(
        "Jonah Price sang at the church, not at the hall.")],
        at(12, 15, 20))
    assert ready.next_task() is None
    [failed] = ready.tasks(state="failed")
    assert (failed["kind"], failed["attempts"], failed["error"]) == (
        "select", 0, "the prompt could not be built: RuntimeError")
    monkeypatch.undo()
    ready.retry_task(failed["id"])
    assert answer(ready, take(ready, "select"), {"answer": hall})
    take(ready, "decide")
