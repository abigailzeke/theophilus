"""DECIDE of a segment whose corrections were resolved, through the door:
what it is given of each replaced episode, the event that episode belongs
to now and that event's followers; what code checks of an event that
replaces one; what it stores, at what time, and what it marks stale; a
denial; a correction with nothing selected; corrections of corrections,
in one segment and across consolidations; and every template of a
correction rendered strictly.

Each test builds the earlier record through the door, one consolidation
at a time, and then drives the correction's session task by task, with
the model's outputs written in the test."""

from datetime import date
from importlib import resources

import pytest
from consolidation_runner import reasons, section
from correction_support import (
    JONAH,
    an_event,
    answer,
    at,
    correction,
    decided,
    happening,
    one,
    prepared,
    said,
    stale,
    summarise,
    take,
    updates,
)

from mindpalace import prompts

FENWICK, MARTA = 3, 4

BLUE_VAN = ("Jonah Price moved to Fenwick on 1 December 2026 in a blue van, "
            "not a red one as recorded before, and Marta Kovač helped him.")


@pytest.fixture
def ready(palace):
    return prepared(palace)


@pytest.fixture
def opened(ready):
    """An event of three episodes that changed Marta Kovač [4] and the
    relationship of Jonah Price and Fenwick [3], replaced once already by a
    correction of one of them; then a correction of another, selected, and
    its segment's DECIDE running."""
    _, _, [moved, helped, van] = said(ready, "s-0", [
        happening("Jonah Price moved to Fenwick.", [JONAH, "Fenwick"],
                  time=at(12, 1)),
        happening("Marta Kovač helped Jonah Price move.",
                  ["Marta Kovač", JONAH], time=at(12, 2)),
        happening("Jonah Price hired a red van.", time=at(12, 2, 13))],
        at(12, 2, 14))
    [first] = decided(ready, [an_event(
        "Jonah Price moved to Fenwick on 1 December 2026 in a red van, and "
        "Marta Kovač helped him.", [moved, helped, van], entities=[MARTA],
        pairs=[(JONAH, FENWICK)])])
    _, _, [blue] = said(ready, "s-1", [correction(
        "Jonah Price hired a blue van, not a red one.")], at(12, 4))
    [second] = decided(ready, [an_event(
        BLUE_VAN, [blue], entities=[MARTA], pairs=[(JONAH, FENWICK)],
        replaces=first)], selections={blue: van})
    consolidation, _, [fix, cold] = said(ready, "s-c", [
        correction("Jonah Price moved to Fenwick on 2 December 2026, not on "
                   "1 December 2026."),
        happening("Jonah Price has a cold.")], at(12, 15, 20))
    assert answer(ready, take(ready, "select"), {"answer": moved})
    task = take(ready, "decide")
    return task, dict(moved=moved, helped=helped, van=van, blue=blue,
                      first=first, second=second, fix=fix, cold=cold,
                      consolidation=consolidation)


def fenwick(palace):
    """The relationship of Jonah Price and Fenwick."""
    return one(palace, "SELECT id FROM relationships WHERE entity_a = 2 "
               "AND entity_b = 3")


def replacing(ids, **change):
    return an_event(
        "Jonah Price moved to Fenwick on 2 December 2026, not on 1 December "
        "2026 as recorded before, in a blue van, and Marta Kovač helped "
        "him.", [ids["fix"]], entities=[MARTA], pairs=[(JONAH, FENWICK)],
        replaces=ids["second"]) | change


def replaced_by(palace, event):
    return one(palace, "SELECT replaced_by FROM events WHERE id = ?", event)


# What DECIDE is given.

def test_decide_is_given_the_replaced_episode_its_event_now_and_followers(
        opened):
    task, ids = opened
    # The event the episode belongs to now is the one that replaced its
    # own: the line of replacements is followed. The replacing event kept
    # the time of the event it replaced, since its correction stated no
    # date.
    assert section(task.prompt, "corrections") == (
        f'<replaced_episode id="{ids["moved"]}" time="Tuesday 1 December '
        f'2026, 12:00" replaced_by="{ids["fix"]}" event="{ids["second"]}">\n'
        "Jonah Price moved to Fenwick.\n</replaced_episode>\n\n"
        f'<open_event id="{ids["second"]}" time="Wednesday 2 December 2026, '
        '13:00" changes="Marta Kovač [4]; Jonah Price [2] and Fenwick [3]" '
        f'opened_by="{ids["fix"]}">\n{BLUE_VAN}\n</open_event>\n\n'
        f'<follower id="{ids["helped"]}" event="{ids["second"]}" '
        'time="Wednesday 2 December 2026, 12:00">\n'
        "Marta Kovač helped Jonah Price move.\n</follower>\n\n"
        f'<follower id="{ids["blue"]}" event="{ids["second"]}" '
        'time="Friday 4 December 2026, 12:00">\n'
        "Jonah Price hired a blue van, not a red one.\n</follower>")
    # The profiles the event changed join those of the episodes.
    profiles = section(task.prompt, "profiles")
    assert '<profile entity="2"' in profiles
    assert '<profile entity="4" name="Marta Kovač">' in profiles
    assert '<profile pair="2 3" names="Jonah Price [2] and Fenwick [3]">' \
        in profiles
    assert '<profile entity="3"' not in profiles
    # A replaced episode is given only as what a correction replaced.
    assert f'id="{ids["moved"]}"' not in section(task.prompt, "episodes")
    properties = task.schema["properties"]["events"]["items"]["properties"]
    assert properties["replaces"] == {"anyOf": [
        {"type": "integer", "enum": [ids["second"]]}, {"type": "null"}]}
    assert properties["pairs"]["items"]["items"] == {
        "type": "integer", "enum": [JONAH, FENWICK, MARTA]}
    # The instructions come before the input, and the input last.
    assert task.prompt.index("# Corrections resolved") < task.prompt.index(
        "# The episodes") < task.prompt.index("# The corrections") < \
        task.prompt.index("\n\nNow return ")


def test_with_no_correction_resolved_an_event_has_no_replaces(ready):
    _, _, [hall] = said(ready, "s-0", [
        happening("Jonah Price sang at the hall.")], at(12, 3))
    [event] = decided(ready, [an_event("Jonah Price sang at the hall.",
                                       [hall], entities=[JONAH])])
    _, _, [fix] = said(ready, "s-c", [correction(
        "Jonah Price sang at the church, not at the hall.")],
        at(12, 15, 20))
    assert answer(ready, take(ready, "select"), {"answer": "none"})
    task = take(ready, "decide")
    assert "<corrections>" not in task.prompt
    output = an_event("Jonah Price sang at the church.", [fix],
                      entities=[JONAH], replaces=event)
    assert not answer(ready, task, {"events": [output]})
    assert reasons(ready, task.id) == [
        'events[0] has "replaces", which is not one of its keys, "text", '
        '"episodes", "entities" and "pairs"; leave it out']


# What it stores.

def test_a_replacing_event_is_stored_and_its_followers_follow_it(
        ready, opened):
    task, ids = opened
    assert answer(ready, task, {"events": [replacing(ids)]})
    [(new, replaces, starts, ends, kind, first_day)] = ready._query(
        "SELECT id, replaces, starts, ends, period_kind, period_first_day "
        "FROM events WHERE task = ?", (task.id,))
    assert replaces == ids["second"]
    assert replaced_by(ready, ids["second"]) == new
    # It keeps the range of the event it replaces, not the correction's,
    # which is the moment of its message and states no time.
    assert (starts, ends, kind, first_day) == (
        "2026-12-02T13:00:00.000+01:00", "2026-12-02T13:00:00.000+01:00",
        "day", "2026-12-02")
    # The correction joins it; the followers keep the events they joined,
    # and belong to it now.
    assert ready._query(
        "SELECT id, event FROM episodes WHERE id IN (?, ?, ?) ORDER BY id",
        (ids["helped"], ids["blue"], ids["fix"])) == [
        (ids["helped"], ids["first"]), (ids["blue"], ids["second"]),
        (ids["fix"], new)]
    decided(ready)
    said(ready, "s-d", [correction(
        "Sam Okoye helped Jonah Price move, not Marta Kovač.",
        ["Sam Okoye", JONAH, MARTA])], at(12, 16, 20))
    assert answer(ready, take(ready, "select"), {"answer": ids["helped"]})
    given = section(take(ready, "decide").prompt, "corrections")
    assert f'event="{new}"' in given and f'<open_event id="{new}"' in given
    assert [line.split('"')[1] for line in given.splitlines()
            if line.startswith("<follower")] == [
        str(ids["blue"]), str(ids["fix"])]


def test_the_replaced_events_period_is_marked_stale(ready, key):
    _, _, [moved] = said(ready, "s-0", [happening(
        "Jonah Price moved to Fenwick.", [JONAH, "Fenwick"],
        time=at(12, 1))], at(12, 1))
    [event] = decided(ready, [an_event(
        "Jonah Price moved to Fenwick on 1 December 2026.", [moved],
        entities=[JONAH])])
    _, _, [fix] = said(ready, "s-c", [correction(
        "Jonah Price moved to Fenwick in November 2026, not on 1 December "
        "2026.", [JONAH, FENWICK], time="2026-11")],
        at(12, 15, 20))
    assert answer(ready, take(ready, "select"), {"answer": moved})
    # Written after the selection, which marked the moved episode's day.
    summarise(ready, key, [("day", date(2026, 12, 1)),
                           ("month", date(2026, 11, 2))])
    assert answer(ready, take(ready, "decide"), {"events": [an_event(
        "Jonah Price moved to Fenwick in November 2026, not on 1 December "
        "2026 as recorded before.", [fix], entities=[JONAH],
        replaces=event)]})
    # The replacing event's month, and the replaced event's day, which
    # nothing else written here falls in.
    assert stale(ready) == {("day", date(2026, 12, 1)),
                            ("month", date(2026, 11, 2))}


def test_every_profile_the_older_event_changed_is_updated(ready, opened):
    task, ids = opened
    # The replacement names Marta Kovač alone; the pair is rewritten all
    # the same. Jonah Price and Fenwick, whom the replaced episode
    # concerns, are updated too, with no event of their own.
    assert answer(ready, task, {"events": [replacing(ids, pairs=[])]})
    new = replaced_by(ready, ids["second"])
    assert updates(ready, ids["consolidation"]) == [
        {"entity": JONAH, "through": None},
        {"entity": FENWICK, "through": None},
        {"entity": MARTA, "through": new},
        {"relationship": fenwick(ready), "through": new}]


# What code checks of an event that replaces another.

REPLACING = {
    "an event that is not open": (
        lambda ids: [replacing(ids, replaces=ids["first"])],
        "replaces names {first}, which is not the ID of an open event in "
        "<corrections>"),
    "an event replaced twice": (
        lambda ids: [replacing(ids), replacing(
            ids, episodes=[ids["cold"]], text="Jonah Price has a cold.")],
        "supersedes event {second}, which events[0] supersedes too"),
    "no event replacing it": (
        lambda ids: [replacing(ids, replaces=None)],
        "event {second} in <corrections> is open, and no event supersedes "
        "it"),
    "the correction left out": (
        lambda ids: [replacing(ids, episodes=[ids["cold"]])],
        "must name among its episodes episode {fix}, the correction that "
        "opened it"),
    "a follower named again": (
        lambda ids: [replacing(ids, episodes=[ids["fix"], ids["helped"]])],
        "names {helped}, which is not the ID of an episode in <episodes>"),
    "a replaced episode named": (
        lambda ids: [replacing(ids, episodes=[ids["fix"], ids["moved"]])],
        "names {moved}, which is not the ID of an episode in <episodes>"),
    "a pair of no profile given": (
        lambda ids: [replacing(ids, pairs=[[FENWICK, MARTA]])],
        "both must be IDs of entities with a profile"),
}


@pytest.mark.parametrize("case", REPLACING)
def test_what_code_checks_of_a_replacing_event(ready, opened, case):
    task, ids = opened
    events, reason = REPLACING[case]
    assert not answer(ready, task, {"events": events(ids)})
    assert any(reason.format(**ids) in found
               for found in reasons(ready, task.id)), reasons(ready, task.id)
    assert replaced_by(ready, ids["second"]) is None


def test_a_pair_given_only_by_the_open_event_may_be_named(ready, opened):
    task, ids = opened
    # Fenwick [3] has no profile of its own here, and its pair with Jonah
    # Price may be named all the same.
    assert answer(ready, task, {"events": [replacing(ids)]})
    new = replaced_by(ready, ids["second"])
    assert ready._query("SELECT relationship FROM event_changes "
                        "WHERE event = ? AND relationship IS NOT NULL",
                        (new,)) == [(fenwick(ready),)]


def test_with_no_open_event_replaces_may_only_be_null(ready):
    _, _, [hall] = said(ready, "s-0", [
        happening("Jonah Price sang at the hall.")], at(12, 3))
    decided(ready)
    _, _, [fix] = said(ready, "s-c", [correction(
        "Jonah Price sang at the church, not at the hall.")],
        at(12, 15, 20))
    assert answer(ready, take(ready, "select"), {"answer": hall})
    task = take(ready, "decide")
    assert 'event="none"' in section(task.prompt, "corrections")
    assert "<open_event" not in section(task.prompt, "corrections")
    assert task.schema["properties"]["events"]["items"]["properties"][
        "replaces"] == {"type": "null"}
    event = an_event("Jonah Price sang at the church on 15 December 2026.",
                     [fix], entities=[JONAH])
    assert not answer(ready, task, {"events": [event | {"replaces": 1}]})
    task = take(ready, "decide")
    assert answer(ready, task, {"events": [event | {"replaces": None}]})


# A denial, and nothing selected.

def test_a_denial_still_gives_a_replacing_event(ready):
    _, _, [cat] = said(ready, "s-0", [happening(
        "Jonah Price has a cat called Biscuit.")], at(12, 3))
    [event] = decided(ready, [an_event(
        "Jonah Price has a cat called Biscuit.", [cat],
        entities=[JONAH])])
    _, _, [fix] = said(ready, "s-c", [correction(
        "Jonah Price never had a cat called Biscuit, though it "
        "was recorded that he had.")], at(12, 15, 20))
    assert answer(ready, take(ready, "select"), {"answer": cat})
    task = take(ready, "decide")
    assert "When the correction says that the thing did not happen at all" \
        in task.prompt
    assert answer(ready, task, {"events": [an_event(
        "Jonah Price never had a cat called Biscuit, though it was "
        "recorded that he had.", [fix],
        entities=[JONAH], replaces=event)]})
    assert replaced_by(ready, event) is not None


def test_with_nothing_selected_decide_may_still_make_an_event_of_it(ready):
    said(ready, "s-0", [happening("Jonah Price sang at the hall.")],
         at(12, 3))
    decided(ready)
    _, _, [fix] = said(ready, "s-c", [correction(
        "Jonah Price is a tenor, not a baritone, as recorded before.")],
        at(12, 15, 20))
    assert answer(ready, take(ready, "select"), {"answer": "none"})
    decide = take(ready, "decide")
    assert "<corrections>" not in decide.prompt
    assert answer(ready, decide, {"events": [an_event(
        "Jonah Price is a tenor, not a baritone as recorded before.", [fix],
        entities=[JONAH])]})
    update = take(ready, "update")
    assert "Jonah Price is a tenor" in section(update.prompt, "events")
    assert "<replacements>" not in update.prompt


# Corrections of corrections.

def test_decide_is_not_given_an_episode_replaced_in_its_own_segment(ready):
    _, _, [leeds, _] = said(ready, "s-c", [
        happening("Jonah Price moved to Leeds."),
        correction("Jonah Price moved to York, not to Leeds.")],
        at(12, 15, 20))
    assert answer(ready, take(ready, "select"), {"answer": leeds})
    task = take(ready, "decide")
    assert f'id="{leeds}"' not in section(task.prompt, "episodes")
    assert f'<replaced_episode id="{leeds}"' in section(task.prompt,
                                                        "corrections")
    assert not answer(ready, task, {"events": [an_event(
        "Jonah Price moved to Leeds.", [leeds], entities=[JONAH])]})
    assert f"names {leeds}, which is not the ID of an episode" in \
        reasons(ready, task.id)[0]


def test_a_correction_of_a_correction_in_one_segment_opens_the_first_event(
        ready):
    _, _, [hall] = said(ready, "s-0", [
        happening("Jonah Price sang at the hall.")], at(12, 3))
    [event] = decided(ready, [an_event("Jonah Price sang at the hall.",
                                       [hall], entities=[JONAH])])
    _, _, [church, pub] = said(ready, "s-c", [
        correction("Jonah Price sang at the church, not at the hall."),
        correction("Jonah Price sang at the pub, not at the church.")],
        at(12, 15, 20))
    assert answer(ready, take(ready, "select"), {"answer": hall})
    assert answer(ready, take(ready, "select"), {"answer": church})
    task = take(ready, "decide")
    given = section(task.prompt, "corrections")
    # The church is replaced, and is no longer among the episodes; the pub
    # opens the event the church would have.
    assert f'<replaced_episode id="{church}"' in given
    assert f'<open_event id="{event}"' in given and \
        f'opened_by="{pub}"' in given
    assert f'id="{church}"' not in section(task.prompt, "episodes")
    assert answer(ready, task, {"events": [an_event(
        "Jonah Price sang at the pub.", [pub], entities=[JONAH],
        replaces=event)]})


def test_a_correction_of_a_correction_across_consolidations(ready):
    _, _, [hall] = said(ready, "s-0", [
        happening("Jonah Price sang at the hall.")], at(12, 3))
    [first] = decided(ready, [an_event("Jonah Price sang at the hall.",
                                       [hall], entities=[JONAH])])
    _, _, [church] = said(ready, "s-c", [correction(
        "Jonah Price sang at the church, not at the hall.")],
        at(12, 15, 20))
    [second] = decided(ready, [an_event(
        "Jonah Price sang at the church.", [church], entities=[JONAH],
        replaces=first)], selections={church: hall})
    _, _, [pub] = said(ready, "s-d", [correction(
        "Jonah Price sang at the pub, not at the church.")], at(12, 16, 20))
    select = take(ready, "select")
    # The hall is replaced and no candidate; the church correction is.
    assert church in select.schema["properties"]["answer"]["anyOf"][0][
        "enum"]
    assert hall not in select.schema["properties"]["answer"]["anyOf"][0][
        "enum"]
    assert answer(ready, select, {"answer": church})
    task = take(ready, "decide")
    assert f'<open_event id="{second}"' in section(task.prompt,
                                                   "corrections")
    assert answer(ready, task, {"events": [an_event(
        "Jonah Price sang at the pub.", [pub], entities=[JONAH],
        replaces=second)]})
    third = replaced_by(ready, second)
    # The user's profile took in the second, and is given it with the
    # third.
    update = take(ready, "update")
    assert f'<old_event id="{second}"' in section(update.prompt,
                                                  "replacements")
    assert f'<new_event id="{third}"' in section(update.prompt,
                                                 "replacements")


def test_an_episode_belongs_to_the_event_at_the_end_of_its_replacements(
        ready):
    # The songs follow the event they joined through two replacements, and
    # a correction of them opens the last.
    _, _, [hall, songs] = said(ready, "s-0", [
        happening("Jonah Price sang at the hall."),
        happening("Jonah Price sang five songs.")], at(12, 3))
    [first] = decided(ready, [an_event(
        "Jonah Price sang five songs at the hall.", [hall, songs],
        entities=[JONAH])])
    _, _, [church] = said(ready, "s-c", [correction(
        "Jonah Price sang at the church, not at the hall.")],
        at(12, 15, 20))
    [second] = decided(ready, [an_event(
        "Jonah Price sang five songs at the church.", [church],
        entities=[JONAH], replaces=first)], selections={church: hall})
    _, _, [pub] = said(ready, "s-d", [correction(
        "Jonah Price sang at the pub, not at the church.")], at(12, 16, 20))
    [third] = decided(ready, [an_event(
        "Jonah Price sang five songs at the pub.", [pub], entities=[JONAH],
        replaces=second)], selections={pub: church})
    _, _, [six] = said(ready, "s-e", [correction(
        "Jonah Price sang six songs, not five.")], at(12, 17, 20))
    assert answer(ready, take(ready, "select"), {"answer": songs})
    given = section(take(ready, "decide").prompt, "corrections")
    assert given.startswith(
        f'<replaced_episode id="{songs}" time="Thursday 3 December 2026, '
        f'12:00" replaced_by="{six}" event="{third}">')
    assert f'<open_event id="{third}"' in given
    assert one(ready, "SELECT event FROM episodes WHERE id = ?",
               songs) == first


# The range of a replacing event.

def ranged(palace, event):
    return palace._query(
        "SELECT starts, ends, period_kind, period_first_day FROM events "
        "WHERE id = ?", (event,))


def test_a_replacing_event_takes_the_date_its_correction_states(ready):
    # The move, dated to November, and a flat loved on 9 December, made one
    # event, timed on 9 December; the correction dates the move to
    # October. The replacement takes the correction's range, the whole of
    # October, and so belongs to that month.
    _, _, [moved, flat] = said(ready, "s-0", [
        happening("Jonah Price moved to Fenwick.", [JONAH, "Fenwick"],
                  time="2026-11"),
        happening("Jonah Price loves his flat in Fenwick.",
                  [JONAH, "Fenwick"], time=at(12, 9, 20))], at(12, 9, 20))
    [event] = decided(ready, [an_event(
        "Jonah Price moved to Fenwick in November 2026, and loves his flat "
        "there.", [moved, flat], entities=[JONAH])])
    _, _, [fix] = said(ready, "s-c", [correction(
        "Jonah Price moved to Fenwick in October 2026, not in November "
        "2026.", [JONAH, FENWICK], time="2026-10")],
        at(12, 15, 20))
    assert answer(ready, take(ready, "select"), {"answer": moved})
    assert answer(ready, take(ready, "decide"), {"events": [an_event(
        "Jonah Price moved to Fenwick in October 2026, not in November 2026 "
        "as recorded before, and loves his flat there.", [fix],
        entities=[JONAH], replaces=event)]})
    new = replaced_by(ready, event)
    assert ranged(ready, new) == [
        ("2026-10-01T04:00:00.000+01:00", "2026-11-01T04:00:00.000+01:00",
         "month", "2026-10-05")]


def test_a_correction_at_the_moment_of_its_message_keeps_the_replaced_events_range(
        ready):
    # The move, in November, made an event of November alone; the
    # correction, at the moment of its message on 15 December, names
    # another town and no time. The replacement is still a row of November
    # alone.
    _, _, [moved] = said(ready, "s-0", [happening(
        "Jonah Price moved to Fenwick.", [JONAH, "Fenwick"],
        time="2026-11")], at(12, 3))
    [event] = decided(ready, [an_event(
        "Jonah Price moved to Fenwick in November 2026.", [moved],
        entities=[JONAH])])
    _, _, [fix] = said(ready, "s-c", [correction(
        "Jonah Price moved to Leeds, not to Fenwick.")], at(12, 15, 20))
    assert answer(ready, take(ready, "select"), {"answer": moved})
    assert answer(ready, take(ready, "decide"), {"events": [an_event(
        "Jonah Price moved to Leeds in November 2026, not to Fenwick as "
        "recorded before.", [fix], entities=[JONAH], replaces=event)]})
    new = replaced_by(ready, event)
    assert ranged(ready, new) == ranged(ready, event) == [
        ("2026-11-01T04:00:00.000+01:00", "2026-12-01T04:00:00.000+01:00",
         "month", "2026-11-02")]


def moved_and_corrected(palace, when, sentence="Jonah Price moved to "
                        "Fenwick on another day."):
    """The move, in November, made an event; a correction of it with this
    "when", told at 20:00 on 15 December, resolved and decided. Gives the
    replacing event."""
    _, _, [moved] = said(palace, "s-0", [happening(
        "Jonah Price moved to Fenwick.", [JONAH, "Fenwick"],
        time="2026-11")], at(12, 3))
    [event] = decided(palace, [an_event(
        "Jonah Price moved to Fenwick in November 2026.", [moved],
        entities=[JONAH])])
    _, _, [fix] = said(palace, "s-c", [correction(sentence, time=when)],
                       at(12, 15, 20))
    assert answer(palace, take(palace, "select"), {"answer": moved})
    assert answer(palace, take(palace, "decide"), {"events": [an_event(
        "Jonah Price moved to Fenwick, not as recorded before.", [fix],
        entities=[JONAH], replaces=event)]})
    return replaced_by(palace, event)


def test_a_correction_that_states_a_time_of_day_gives_that_moment(ready):
    # A stated time of day is a moment, and not the moment of its message:
    # the correction states a time, which the replacement takes.
    new = moved_and_corrected(ready, "2026-11-28T16:30")
    assert ranged(ready, new) == [
        ("2026-11-28T16:30:00.000+01:00", "2026-11-28T16:30:00.000+01:00",
         "day", "2026-11-28")]


def test_a_correction_that_states_a_span_of_days_gives_the_span(ready):
    # Saturday 28 and Sunday 29 November 2026, in the week of Monday 23
    # November.
    new = moved_and_corrected(ready, {"from": "2026-11-28",
                                      "to": "2026-11-29"})
    assert ranged(ready, new) == [
        ("2026-11-28T04:00:00.000+01:00", "2026-11-30T04:00:00.000+01:00",
         "week", "2026-11-23")]


def test_a_correction_that_states_the_day_of_its_message_states_a_time(
        ready):
    # The whole of 15 December is not the moment of the message sent that
    # evening.
    new = moved_and_corrected(ready, "2026-12-15")
    assert ranged(ready, new) == [
        ("2026-12-15T04:00:00.000+01:00", "2026-12-16T04:00:00.000+01:00",
         "day", "2026-12-15")]


def test_a_correction_that_states_the_minute_of_its_message_states_none(
        ready):
    # Written as the very minute its message was sent, a stated time is
    # the moment of that message, and tells no more than null does.
    new = moved_and_corrected(ready, "2026-12-15T20:00")
    assert ranged(ready, new) == [
        ("2026-11-01T04:00:00.000+01:00", "2026-12-01T04:00:00.000+01:00",
         "month", "2026-11-02")]


def test_a_span_of_days_is_worded_by_its_first_and_last_in_every_block(
        ready):
    # A weekend made an event; a correction puts it a weekend earlier. The
    # DECIDE and the UPDATE that follow word each range in one form.
    then, earlier = "5 to 6 December 2026", "28 to 29 November 2026"
    _, _, [walked] = said(ready, "s-0", [happening(
        "Jonah Price walked the canal path.",
        time={"from": "2026-12-05", "to": "2026-12-06"})], at(12, 7, 9))
    [event] = decided(ready, [an_event(
        "Jonah Price walked the canal path.", [walked], entities=[JONAH])])
    _, _, [fix] = said(ready, "s-c", [correction(
        "Jonah Price walked the canal path a weekend earlier, not then.",
        time={"from": "2026-11-28", "to": "2026-11-29"})], at(12, 15, 20))
    assert answer(ready, take(ready, "select"), {"answer": walked})
    task = take(ready, "decide")
    assert (f'<episode id="{fix}" time="{earlier}" kind="correction" '
            in section(task.prompt, "episodes"))
    touched = section(task.prompt, "corrections")
    assert (f'<replaced_episode id="{walked}" time="{then}" '
            f'replaced_by="{fix}" event="{event}">') in touched
    assert f'<open_event id="{event}" time="{then}" ' in touched
    assert answer(ready, task, {"events": [an_event(
        "Jonah Price walked the canal path on 28 and 29 November 2026.",
        [fix], entities=[JONAH], replaces=event)]})
    new = replaced_by(ready, event)
    prompt = take(ready, "update").prompt
    for block in (
            f'<old_event id="{event}" time="{then}" replaced_by="{new}">',
            f'<new_event id="{new}" time="{earlier}" replaces="{event}">',
            f'<old_episode id="{walked}" time="{then}" replaced_by="{fix}">',
            f'<correction id="{fix}" time="{earlier}" replaces="{walked}">'):
        assert block in prompt, block


def test_of_several_dated_corrections_the_latest_that_opened_it_gives_it(
        ready):
    # Two corrections open one event, each stating a date; a third states a
    # date too, replaced nothing, and is named in the replacement as part
    # of the same change. The replacement takes the range of the latest of
    # the two that opened it, by the start of its range: 5 December starts
    # after December does.
    _, _, [hall, choir] = said(ready, "s-0", [
        happening("Jonah Price sang at the hall.", time=at(12, 3)),
        happening("Jonah Price sang with the choir.", time=at(12, 3, 13))],
        at(12, 3, 14))
    [event] = decided(ready, [an_event(
        "Jonah Price sang at the hall with the choir.", [hall, choir],
        entities=[JONAH])])
    _, _, [church, quartet, encore] = said(ready, "s-c", [
        correction("Jonah Price sang at the church on 5 December 2026, not "
                   "at the hall.", time="2026-12-05"),
        correction("Jonah Price sang with a quartet in December 2026, not "
                   "with the choir.", time="2026-12"),
        correction("Jonah Price sang an encore on 9 December 2026, not "
                   "none.", time="2026-12-09")], at(12, 15, 20))
    assert answer(ready, take(ready, "select"), {"answer": hall})
    assert answer(ready, take(ready, "select"), {"answer": choir})
    assert answer(ready, take(ready, "select"), {"answer": "none"})
    assert answer(ready, take(ready, "decide"), {"events": [an_event(
        "Jonah Price sang at the church with a quartet on 5 December 2026, "
        "and an encore.", [church, quartet, encore], entities=[JONAH],
        replaces=event)]})
    new = replaced_by(ready, event)
    assert ranged(ready, new) == [
        ("2026-12-05T04:00:00.000+01:00", "2026-12-06T04:00:00.000+01:00",
         "day", "2026-12-05")]


def test_an_event_opened_by_two_corrections_is_replaced_once_by_both(
        ready):
    _, _, [hall, five] = said(ready, "s-0", [
        happening("Jonah Price sang at the hall."),
        happening("Jonah Price sang five songs.")], at(12, 3))
    [event] = decided(ready, [an_event(
        "Jonah Price sang five songs at the hall.", [hall, five],
        entities=[JONAH])])
    _, _, [church, six] = said(ready, "s-c", [
        correction("Jonah Price sang at the church, not at the hall."),
        correction("Jonah Price sang six songs, not five.")],
        at(12, 15, 20))
    assert answer(ready, take(ready, "select"), {"answer": hall})
    assert answer(ready, take(ready, "select"), {"answer": five})
    task = take(ready, "decide")
    given = section(task.prompt, "corrections")
    assert given.count(f'<open_event id="{event}"') == 1
    assert f'opened_by="{church}, {six}"' in given
    replacement = an_event("Jonah Price sang six songs at the church.",
                           [church], entities=[JONAH], replaces=event)
    assert not answer(ready, task, {"events": [replacement]})
    assert any(f"episode {six}, the correction that opened it" in reason
               for reason in reasons(ready, task.id))
    task = take(ready, "decide")
    assert answer(ready, task, {"events": [
        replacement | {"episodes": [church, six]}]})
    # The event has no live episode left but the two.
    new = replaced_by(ready, event)
    assert ready._query(
        "SELECT id FROM episodes WHERE replaced_by IS NULL "
        "AND event IN (?, ?) ORDER BY id", (event, new)) == [(church,),
                                                             (six,)]


# Every template of a correction through the strict renderer.

def test_every_template_of_a_correction_is_rendered_strictly(
        ready, opened, monkeypatch):
    task, ids = opened
    filled = []
    fill = prompts.fill

    def spied(template, /, **values):
        filled.append(template)
        return fill(template, **values)

    monkeypatch.setattr(prompts, "fill", spied)
    # The DECIDE is built again, then each UPDATE after it, Jonah Price's
    # with a correction and Marta Kovač's with a replacement, and then a
    # SELECT.
    ready.release_task(task.id, "stopping")
    assert answer(ready, take(ready, "decide"), {"events": [
        replacing(ids)]})
    decided(ready)
    said(ready, "s-d", [correction(
        "Jonah Price sang at the pub, not at the hall.")], at(12, 16, 20))
    take(ready, "select")
    templates = {name: resources.files(prompts).joinpath(
        f"{name}.txt").read_text(encoding="utf-8") for name in (
        "select", "decide_corrections", "decide_corrections_given",
        "update_replaced", "update_replaced_given", "update_corrected",
        "update_corrected_given")}
    assert {name for name, text in templates.items()
            if text in filled} == set(templates)
