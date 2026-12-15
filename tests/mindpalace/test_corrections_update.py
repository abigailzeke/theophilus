"""UPDATE after a consolidation that resolved a correction, through the
door: which profiles are rewritten; what each is given, each event it took
in that has been replaced since with the event that replaces it now, and
each episode of its entity that a correction replaced, with the
correction; a profile left with nothing standing, stored empty; and the
last event each profile includes once it is rewritten.

Each test builds the earlier record through the door, one consolidation
at a time, and then drives the correction's session task by task, with
the model's outputs written in the test."""

from datetime import timedelta

import pytest
from consolidation_runner import section, task_input
from correction_support import (
    JONAH,
    an_event,
    answer,
    at,
    correction,
    decided,
    entity,
    happening,
    one,
    prepared,
    recorded,
    said,
    take,
    updates,
)

FENWICK, MARTA = 3, 4

BLUE_VAN = ("Jonah Price moved to Fenwick on 1 December 2026 in a blue van, "
            "not a red one as recorded before, and Marta Kovač helped him.")

MOVED_ON_THE_2ND = (
    "Jonah Price moved to Fenwick on 2 December 2026, not on 1 December "
    "2026 as recorded before, in a blue van, and Marta Kovač helped him.")

MARCH_LINE = "The town Jonah Price moved to in March 2026."


@pytest.fixture
def ready(palace):
    return prepared(palace)


def through(palace, table, id):
    return one(palace, f"SELECT profile_through FROM {table} WHERE id = ?",
               id)


def fenwick(palace):
    """The relationship of Jonah Price and Fenwick."""
    return one(palace, "SELECT id FROM relationships WHERE entity_a = 2 "
               "AND entity_b = 3")


@pytest.fixture
def replaced(ready):
    """An event of three episodes that changed Marta Kovač [4] and the
    relationship of Jonah Price and Fenwick [3], replaced once already by a
    correction of one of them, and each profile it changed taking in that
    replacement; then a correction of another, whose DECIDE replaces the
    event again, naming Marta Kovač alone."""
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
    consolidation, _, [fix] = said(ready, "s-c", [correction(
        "Jonah Price moved to Fenwick on 2 December 2026, not on 1 December "
        "2026.")], at(12, 15, 20))
    assert answer(ready, take(ready, "select"), {"answer": moved})
    assert answer(ready, take(ready, "decide"), {"events": [an_event(
        MOVED_ON_THE_2ND, [fix], entities=[MARTA], replaces=second)]})
    new = one(ready, "SELECT replaced_by FROM events WHERE id = ?", second)
    return dict(moved=moved, fix=fix, first=first, second=second, new=new,
                consolidation=consolidation)


# Which profiles are rewritten.

def test_every_profile_the_replaced_event_changed_is_updated(ready,
                                                             replaced):
    # Marta Kovač, whom the replacement names, and the pair, which it does
    # not, each through the replacement; Jonah Price and Fenwick, whom the
    # replaced episode concerns, with no event: entities first, then
    # relationships, each by id.
    assert updates(ready, replaced["consolidation"]) == [
        {"entity": JONAH, "through": None},
        {"entity": FENWICK, "through": None},
        {"entity": MARTA, "through": replaced["new"]},
        {"relationship": fenwick(ready), "through": replaced["new"]}]


# A replaced event.

def test_update_is_given_each_replaced_event_with_its_replacement(
        ready, replaced):
    ids = replaced
    # Jonah Price and Fenwick come first, with the replaced episode alone.
    for _ in range(2):
        update = take(ready, "update")
        assert "<replacements>" not in update.prompt
        assert answer(ready, update, recorded(update))
    marta = take(ready, "update")
    assert section(marta.prompt, "replacements") == (
        f'<old_event id="{ids["second"]}" time="Wednesday 2 December 2026, '
        f'13:00" replaced_by="{ids["new"]}">\n{BLUE_VAN}\n</old_event>\n\n'
        f'<new_event id="{ids["new"]}" time="Wednesday 2 December 2026, '
        f'13:00" replaces="{ids["second"]}">\n{MOVED_ON_THE_2ND}\n'
        "</new_event>")
    assert "Nothing else changes." in marta.prompt
    assert section(marta.prompt, "events") == (
        f'<event id="{ids["new"]}" time="Wednesday 2 December 2026, '
        f'13:00">\n{MOVED_ON_THE_2ND}\n</event>')
    # The instructions come before the input, and the input last.
    assert marta.prompt.index("# Events replaced since") < \
        marta.prompt.index("# The profile to rewrite") < \
        marta.prompt.index("# The events replaced") < \
        marta.prompt.index("\n\nNow return ")
    assert answer(ready, marta, {
        "facts": ["Marta Kovač helped Jonah Price move to Fenwick on 2 "
                  "December 2026."], "state": [], "essence": [],
        "index_line": "Jonah Price's neighbour."})
    assert through(ready, "entities", MARTA) == ids["new"]
    # The pair, which the replacement does not name, is given the
    # replacement alone, and no event of its own; the replacement counts
    # as taken in.
    pair = take(ready, "update")
    assert section(pair.prompt, "events") == "(None.)"
    assert f'<old_event id="{ids["second"]}"' in section(pair.prompt,
                                                         "replacements")
    assert answer(ready, pair, {
        "facts": ["Jonah Price lives in Fenwick."], "state": [],
        "essence": [], "for_each_other": [], "index_line": "Home."})
    assert through(ready, "relationships", fenwick(ready)) == ids["new"]
    assert ready.next_task() is None


def test_a_replacement_is_given_once(ready, replaced):
    decided(ready)
    # A later consolidation that changes Marta Kovač again is not given
    # the replacement a second time.
    _, _, [bread] = said(ready, "s-d", [happening(
        "Marta Kovač said that she bakes on Sundays.", [MARTA])],
        at(12, 16, 20))
    assert answer(ready, take(ready, "decide"), {"events": [an_event(
        "Marta Kovač said that she bakes on Sundays.", [bread],
        entities=[MARTA])]})
    update = take(ready, "update")
    assert task_input(ready, update.id)[1]["entity"] == MARTA
    assert "<replacements>" not in update.prompt
    assert "Events replaced since" not in update.prompt


def test_a_profile_a_denial_leaves_nothing_standing_in_is_stored_empty(
        ready):
    # Biscuit's profile rested on the one event the denial replaces, and
    # the replacement names Jonah Price alone: nothing in Biscuit's profile
    # stands, and it is stored empty, with its row of history.
    _, _, [cat] = said(ready, "s-0", [happening(
        "Jonah Price has a cat called Biscuit.",
        [JONAH, "Biscuit"])], at(12, 3))
    biscuit = entity(ready, "Biscuit")
    [event] = decided(ready, [an_event("Jonah Price has a cat called "
                                       "Biscuit.", [cat],
                                       entities=[biscuit])])
    before = one(ready, "SELECT profile FROM entities WHERE id = ?",
                 biscuit)
    assert before.startswith("## Facts")
    _, _, [fix] = said(ready, "s-c", [correction(
        "Jonah Price never had a cat called Biscuit, though it "
        "was recorded that he had.")], at(12, 15, 20))
    assert answer(ready, take(ready, "select"), {"answer": cat})
    assert answer(ready, take(ready, "decide"), {"events": [an_event(
        "Jonah Price never had a cat called Biscuit, though it was "
        "recorded that he had.", [fix],
        entities=[JONAH], replaces=event)]})
    empty = {"facts": [], "state": [], "essence": [],
             "index_line": "A cat's name, Biscuit."}
    jonah = take(ready, "update")
    assert answer(ready, jonah, empty | {"facts": [
        "Jonah Price never had a cat."]})
    update = take(ready, "update")
    assert task_input(ready, update.id)[1]["entity"] == biscuit
    assert "every part is returned empty" in update.prompt
    assert answer(ready, update, empty)
    new = one(ready, "SELECT replaced_by FROM events WHERE id = ?", event)
    assert ready._query("SELECT profile, index_line, profile_through "
                        "FROM entities WHERE id = ?", (biscuit,)) == [
        ("", "A cat's name, Biscuit.", new)]
    assert ready._query("SELECT text FROM profile_history WHERE entity = ? "
                        "ORDER BY id DESC LIMIT 1", (biscuit,)) == [(before,)]
    assert ready.next_task() is None


# A corrected episode.

@pytest.fixture
def moved(ready):
    """Fenwick [3], met with an index line and no profile; the move to it,
    dated March, in an event that changed Jonah Price; a correction that
    dates it February, selected, and its replacing event stored."""
    _, _, [moved] = said(ready, "s-0", [happening(
        "Jonah Price moved to Fenwick.", [JONAH, "Fenwick"],
        time="2026-03")], at(12, 3), lines={"Fenwick": MARCH_LINE})
    [event] = decided(ready, [an_event(
        "Jonah Price moved to Fenwick in March 2026.", [moved],
        entities=[JONAH])])
    consolidation, _, [fix] = said(ready, "s-c", [correction(
        "Jonah Price moved to Fenwick in February 2026, not in March 2026.",
        [JONAH, FENWICK], time="2026-02")], at(12, 15, 20))
    assert answer(ready, take(ready, "select"), {"answer": moved})
    assert answer(ready, take(ready, "decide"), {"events": [an_event(
        "Jonah Price moved to Fenwick in February 2026, not in March 2026 "
        "as recorded before.", [fix], entities=[JONAH], replaces=event)]})
    new = one(ready, "SELECT replaced_by FROM events WHERE id = ?", event)
    return dict(moved=moved, fix=fix, event=event, new=new,
                consolidation=consolidation)


def test_every_entity_a_replaced_episode_concerns_is_updated(ready, moved):
    # Jonah Price, whose profile the replaced event changed, and Fenwick,
    # which no event changed: each once, after the last segment.
    assert updates(ready, moved["consolidation"]) == [
        {"entity": JONAH, "through": moved["new"]},
        {"entity": FENWICK, "through": None}]


def test_each_is_given_the_replaced_episode_with_its_correction(ready,
                                                                moved):
    given = (
        f'<old_episode id="{moved["moved"]}" time="March 2026" '
        f'replaced_by="{moved["fix"]}">\n'
        "Jonah Price moved to Fenwick.\n</old_episode>\n\n"
        f'<correction id="{moved["fix"]}" time="February 2026" '
        f'replaces="{moved["moved"]}">\n'
        "Jonah Price moved to Fenwick in February 2026, not in March 2026."
        "\n</correction>")
    jonah = take(ready, "update")
    assert section(jonah.prompt, "corrections") == given
    assert f'<old_event id="{moved["event"]}"' in section(jonah.prompt,
                                                          "replacements")
    # The instructions come before the input, and the input last.
    assert jonah.prompt.index("# Events replaced since") < \
        jonah.prompt.index("# Episodes corrected since") < \
        jonah.prompt.index("# The profile to rewrite") < \
        jonah.prompt.index("# The events replaced") < \
        jonah.prompt.index("# The episodes corrected") < \
        jonah.prompt.index("\n\nNow return ")
    assert answer(ready, jonah, {
        "facts": ["Jonah Price moved to Fenwick in February 2026."],
        "state": [], "essence": [],
        "index_line": "Jonah Price, who moved to Fenwick in February 2026."})
    assert through(ready, "entities", JONAH) == moved["new"]
    fenwick_update = take(ready, "update")
    assert section(fenwick_update.prompt, "events") == "(None.)"
    assert "<replacements>" not in fenwick_update.prompt
    assert section(fenwick_update.prompt, "corrections") == given
    assert f"Index line: {MARCH_LINE}" in fenwick_update.prompt


def test_an_empty_profile_keeps_no_statement_and_takes_its_index_line(
        ready, moved):
    jonah = take(ready, "update")
    assert answer(ready, jonah, recorded(jonah))
    update = take(ready, "update")
    assert answer(ready, update, {
        "facts": [], "state": [], "essence": [],
        "index_line": "The town Jonah Price moved to in February 2026."})
    # It takes in no event, and no event ever changed it: it includes
    # none.
    assert ready._query("SELECT profile, index_line, profile_through "
                        "FROM entities WHERE id = 3") == [
        ("", "The town Jonah Price moved to in February 2026.", None)]
    assert ready._query("SELECT text, event FROM profile_history "
                        "WHERE entity = 3") == [("", None)]
    assert ready.next_task() is None


def test_an_entity_of_a_replaced_episode_of_no_event_is_updated(ready):
    _, _, [hall] = said(ready, "s-0", [happening(
        "Jonah Price sang at the hall with Marta Kovač.",
        [JONAH, "Marta Kovač"])], at(12, 3))
    decided(ready)
    marta = entity(ready, "Marta Kovač")
    said(ready, "s-c", [correction(
        "Jonah Price sang at the church with Marta Kovač, not at the hall.",
        [JONAH, marta])], at(12, 15, 20))
    assert answer(ready, take(ready, "select"), {"answer": hall})
    assert answer(ready, take(ready, "decide"), {"events": []})
    for owner in (JONAH, marta):
        update = take(ready, "update")
        assert task_input(ready, update.id)[1] == {"entity": owner,
                                                   "through": None}
        assert f'<old_episode id="{hall}"' in section(update.prompt,
                                                      "corrections")
        # Neither profile holds a statement, so each may stay empty.
        assert answer(ready, update, {"facts": [], "state": [],
                                      "essence": [], "index_line": "Line."})
    # A later consolidation that changes Marta Kovač is not given the
    # correction again.
    _, _, [bread] = said(ready, "s-d", [happening(
        "Marta Kovač said that she bakes on Sundays.", [marta])],
        at(12, 16, 20))
    assert answer(ready, take(ready, "decide"), {"events": [an_event(
        "Marta Kovač said that she bakes on Sundays.", [bread],
        entities=[marta])]})
    update = take(ready, "update")
    assert "<corrections>" not in update.prompt
    assert "Episodes corrected since" not in update.prompt
    # And an empty profile with an event to take in is refused, as before.
    assert not answer(ready, update, {"facts": [], "state": [],
                                      "essence": [], "index_line": "Line."})


# The last event a profile includes.

def test_an_update_that_takes_in_no_event_keeps_the_last_it_included(
        ready):
    # Jonah Price's profile took in the move; a correction then replaces
    # an episode of his that joined no event, and his UPDATE takes in the
    # correction alone.
    _, _, [moved, hall] = said(ready, "s-0", [
        happening("Jonah Price moved to Fenwick.", [JONAH, "Fenwick"],
                  time="2026-03"),
        happening("Jonah Price sang at the hall.")], at(12, 3))
    [event] = decided(ready, [an_event(
        "Jonah Price moved to Fenwick in March 2026.", [moved],
        entities=[JONAH])])
    assert through(ready, "entities", JONAH) == event
    said(ready, "s-c", [correction(
        "Jonah Price sang at the church, not at the hall.")],
        at(12, 15, 20))
    assert answer(ready, take(ready, "select"), {"answer": hall})
    assert answer(ready, take(ready, "decide"), {"events": []})
    update = take(ready, "update")
    assert task_input(ready, update.id)[1] == {"entity": JONAH,
                                               "through": None}
    assert section(update.prompt, "events") == "(None.)"
    assert answer(ready, update, recorded(update))
    assert through(ready, "entities", JONAH) == event
    assert ready._query("SELECT event FROM profile_history WHERE entity = ? "
                        "ORDER BY id DESC LIMIT 1", (JONAH,)) == [(event,)]


# A line replaced more than once in one consolidation.

def two_segments(palace, name, first, second, when):
    """Records a session whose first message fills a segment of its own,
    and a second message after it, and begins its consolidation. Gives the
    consolidation and the ids of the two messages."""
    palace.set_settings({"segment_tokens": 150})
    messages = [
        palace.record_message(name, when, "user", first * 30).id,
        palace.record_message(name, when + timedelta(minutes=1), "user",
                              second).id]
    return palace.begin_consolidation(name), messages


def extracted(palace, sentence, message):
    """Takes the next EXTRACT and answers it with one correction of the
    user's, said in the message given, at its moment. Gives the
    correction's id."""
    task = take(palace, "extract")
    assert answer(palace, task, {"new_entities": [], "episodes": [{
        "sentence": sentence, "kind": "correction", "entities": [JONAH],
        "message": message, "when": None}]})
    return one(palace, "SELECT id FROM episodes WHERE task = ?", task.id)


def test_a_profile_is_carried_to_the_live_end_of_a_line_replaced_twice(
        ready):
    # The meeting changed Jonah Price and Marta Kovač. One session puts its
    # place right twice, in two segments, and neither replacing event
    # changes Marta Kovač: her profile is given the meeting with the second
    # replacement, never with the first, which no longer stands.
    _, _, [met, hall] = said(ready, "s-0", [
        happening("Jonah Price met Marta Kovač.", [JONAH, "Marta Kovač"]),
        happening("Jonah Price met her at the hall.")], at(12, 3))
    marta = entity(ready, "Marta Kovač")
    [meeting] = decided(ready, [an_event(
        "Jonah Price met Marta Kovač at the hall.", [met, hall],
        entities=[JONAH, marta])])
    assert through(ready, "entities", marta) == meeting
    consolidation, [first, second] = two_segments(
        ready, "s-c", "It was the church, not the hall. ",
        "No, the pub, not the church.", at(12, 15, 20))
    church = extracted(ready, "Jonah Price met her at the church, not at "
                              "the hall.", first)
    assert answer(ready, take(ready, "select"), {"answer": hall})
    assert answer(ready, take(ready, "decide"), {"events": [an_event(
        "Jonah Price met Marta Kovač at the church.", [church],
        entities=[JONAH], replaces=meeting)]})
    at_church = one(ready, "SELECT replaced_by FROM events WHERE id = ?",
                    meeting)
    pub = extracted(ready, "Jonah Price met her at the pub, not at the "
                           "church.", second)
    assert answer(ready, take(ready, "select"), {"answer": church})
    assert answer(ready, take(ready, "decide"), {"events": [an_event(
        "Jonah Price met Marta Kovač at the pub.", [pub], entities=[JONAH],
        replaces=at_church)]})
    at_pub = one(ready, "SELECT replaced_by FROM events WHERE id = ?",
                 at_church)
    assert updates(ready, consolidation) == [
        {"entity": JONAH, "through": at_pub},
        {"entity": marta, "through": at_pub}]
    jonah = take(ready, "update")
    assert answer(ready, jonah, recorded(jonah))
    hers = take(ready, "update")
    assert section(hers.prompt, "replacements") == (
        f'<old_event id="{meeting}" time="Thursday 3 December 2026, '
        f'12:00" replaced_by="{at_pub}">\n'
        "Jonah Price met Marta Kovač at the hall.\n</old_event>\n\n"
        f'<new_event id="{at_pub}" time="Thursday 3 December 2026, 12:00" '
        f'replaces="{meeting}">\n'
        "Jonah Price met Marta Kovač at the pub.\n</new_event>")
    assert "at the church." not in hers.prompt.rsplit("<subject>", 1)[1]
    assert answer(ready, hers, recorded(hers))
    assert through(ready, "entities", marta) == at_pub


# A correction followed to the live end of its line.

HALL = "Jonah Price met Marta Kovač at the hall."
CHURCH = "Jonah Price was at the church, not the hall."
PUB = "Jonah Price was at the pub, not the church."


def the_line(met, church, pub, met_at, church_at, pub_at):
    """The corrections section of a line of three: the meeting, corrected
    to the church, corrected in turn to the pub."""
    return (
        f'<old_episode id="{met}" time="{met_at}" replaced_by="{church}">\n'
        f"{HALL}\n</old_episode>\n\n"
        f'<correction id="{church}" time="{church_at}" replaces="{met}">\n'
        f"{CHURCH}\n</correction>\n\n"
        f'<old_episode id="{church}" time="{church_at}" '
        f'replaced_by="{pub}">\n{CHURCH}\n</old_episode>\n\n'
        f'<correction id="{pub}" time="{pub_at}" replaces="{church}">\n'
        f"{PUB}\n</correction>")


def the_meeting(palace):
    """The meeting at the hall, which concerns Jonah Price and Marta
    Kovač, recorded and decided with no event. Gives its id."""
    _, _, [met] = said(palace, "s-0", [
        happening(HALL, [JONAH, "Marta Kovač"])], at(12, 3))
    decided(palace)
    return met


def consolidation_of(palace, task):
    return one(palace, "SELECT consolidation FROM tasks WHERE id = ?",
               task.id)


def test_an_entity_the_first_of_a_line_alone_concerns_sees_all_of_it(
        ready):
    # One session corrects the meeting, then corrects the correction; both
    # corrections concern Jonah Price alone. Marta Kovač, whom the meeting
    # alone concerns, is given the whole line, as Jonah Price is.
    met = the_meeting(ready)
    marta = entity(ready, "Marta Kovač")
    _, _, [church, pub] = said(ready, "s-c", [
        correction(CHURCH), correction(PUB)], at(12, 15, 20))
    assert answer(ready, take(ready, "select"), {"answer": met})
    assert answer(ready, take(ready, "select"), {"answer": church})
    assert answer(ready, take(ready, "decide"), {"events": []})
    line = the_line(met, church, pub, "Thursday 3 December 2026, 12:00",
                    "Tuesday 15 December 2026, 20:00",
                    "Tuesday 15 December 2026, 20:00")
    for owner in (JONAH, marta):
        update = take(ready, "update")
        assert task_input(ready, update.id)[1]["entity"] == owner
        assert section(update.prompt, "corrections") == line
        assert answer(ready, update, recorded(update))
    assert ready.next_task() is None


def two_sessions(palace, segments):
    """The meeting; then a session of one segment or two that corrects it
    to the church, its first message filling a segment of its own, and a
    later session of one that corrects the church to the pub, each begun
    in turn, each EXTRACT answered and each selection made. Gives the ids
    of the meeting, the two corrections and the two consolidations."""
    met = the_meeting(palace)
    palace.set_settings({"segment_tokens": 150})
    words = ["It was the church, not the hall. " * 30, "Thanks!"]
    a_messages = [palace.record_message(
        "s-a", at(12, 7, 18, minute), "user", text).id
        for minute, text in enumerate(words[:segments])]
    b_message = palace.record_message("s-b", at(12, 8, 18), "user",
                                      "It was the pub, not the church.").id
    a = palace.begin_consolidation("s-a")
    b = palace.begin_consolidation("s-b")
    church = extracted(palace, CHURCH, a_messages[0])
    pub = extracted(palace, PUB, b_message)
    # The earlier session's selection takes the meeting, and the later's
    # its correction.
    assert answer(palace, take(palace, "select"), {"answer": met})
    assert answer(palace, take(palace, "select"), {"answer": church})
    return met, church, pub, a, b


def test_an_earlier_update_after_a_later_one_never_writes_back_an_older_fix(
        ready):
    # The earlier session runs to a second segment, so its UPDATE runs
    # after the later session's, which has taken in the pub. It is given
    # the whole line to the pub, and so cannot write the church back.
    met, church, pub, a, b = two_sessions(ready, 2)
    # The earlier session's first segment has nothing left to decide; the
    # later session's DECIDE replaces nothing, the meeting having no event.
    later = take(ready, "decide")
    assert consolidation_of(ready, later) == b
    assert answer(ready, later, {"events": []})
    assert answer(ready, take(ready, "extract"),
                  {"new_entities": [], "episodes": []})
    first = take(ready, "update")
    assert consolidation_of(ready, first) == b
    assert answer(ready, first, {"facts": ["Jonah Price was at the pub."],
                                 "state": [], "essence": [],
                                 "index_line": "At the pub."})
    earlier = take(ready, "update")
    assert consolidation_of(ready, earlier) == a
    assert ready.consolidation(b)["state"] == "done"
    assert section(earlier.prompt, "corrections") == the_line(
        met, church, pub, "Thursday 3 December 2026, 12:00",
        "Monday 7 December 2026, 18:00", "Tuesday 8 December 2026, 18:00")


def test_a_line_is_followed_to_an_end_a_consolidation_not_finished_wrote(
        ready):
    # The later session has replaced the church, and its own DECIDE has
    # failed, so it has not finished; the earlier session's UPDATE is given
    # the line to the pub all the same.
    met, church, pub, a, b = two_sessions(ready, 1)
    for _ in range(2):
        later = take(ready, "decide")
        assert consolidation_of(ready, later) == b
        assert not answer(ready, later, {"events": "none"})
    assert ready.consolidation(b)["state"] == "failed"
    earlier = take(ready, "update")
    assert consolidation_of(ready, earlier) == a
    assert section(earlier.prompt, "corrections") == the_line(
        met, church, pub, "Thursday 3 December 2026, 12:00",
        "Monday 7 December 2026, 18:00", "Tuesday 8 December 2026, 18:00")


# A line replaced across consolidations.

AT_THE_HALL = "Jonah Price met Marta Kovač at the hall."
AT_THE_CHURCH = "Jonah Price met Marta Kovač at the church."
AT_THE_PUB = "Jonah Price met Marta Kovač at the pub."


def the_meeting_in_an_event(palace):
    """The meeting, which concerns Jonah Price and Marta Kovač, and its
    place, which concerns Jonah Price alone, in one event that changed
    both. Gives the place's episode, Marta Kovač's id and the event."""
    _, _, [met, hall] = said(palace, "s-0", [
        happening("Jonah Price met Marta Kovač.", [JONAH, "Marta Kovač"]),
        happening("Jonah Price met her at the hall.")], at(12, 3))
    marta = entity(palace, "Marta Kovač")
    [meeting] = decided(palace, [an_event(AT_THE_HALL, [met, hall],
                                          entities=[JONAH, marta])])
    return hall, marta, meeting


def the_line_to(meeting, end, text):
    """The replacements section of the meeting replaced, to the end of its
    line."""
    return (
        f'<old_event id="{meeting}" time="Thursday 3 December 2026, '
        f'12:00" replaced_by="{end}">\n{AT_THE_HALL}\n</old_event>\n\n'
        f'<new_event id="{end}" time="Thursday 3 December 2026, 12:00" '
        f'replaces="{meeting}">\n{text}\n</new_event>')


def test_a_later_consolidation_carries_each_profile_of_a_line_to_its_end(
        ready):
    # One session puts the place right with an event that changes Jonah
    # Price alone, and Marta Kovač's profile takes that in; a later session
    # puts it right again. Marta Kovač, whom only the line's first event
    # changed, is rewritten to its live end.
    hall, marta, meeting = the_meeting_in_an_event(ready)
    _, _, [church] = said(ready, "s-a", [correction(
        "Jonah Price met her at the church, not at the hall.")],
        at(12, 7, 18))
    [at_church] = decided(ready, [an_event(
        AT_THE_CHURCH, [church], entities=[JONAH], replaces=meeting)],
        selections={church: hall})
    assert through(ready, "entities", marta) == at_church
    consolidation, _, [pub] = said(ready, "s-b", [correction(
        "Jonah Price met her at the pub, not at the church.")],
        at(12, 8, 18))
    assert answer(ready, take(ready, "select"), {"answer": church})
    assert answer(ready, take(ready, "decide"), {"events": [an_event(
        AT_THE_PUB, [pub], entities=[JONAH], replaces=at_church)]})
    at_pub = one(ready, "SELECT replaced_by FROM events WHERE id = ?",
                 at_church)
    assert updates(ready, consolidation) == [
        {"entity": JONAH, "through": at_pub},
        {"entity": marta, "through": at_pub}]
    jonah = take(ready, "update")
    assert answer(ready, jonah, recorded(jonah))
    hers = take(ready, "update")
    assert section(hers.prompt, "replacements") == the_line_to(
        meeting, at_pub, AT_THE_PUB)
    assert answer(ready, hers, recorded(hers))
    assert through(ready, "entities", marta) == at_pub


def test_two_interleaved_consolidations_leave_each_profile_at_the_end(
        ready):
    # Two sessions consolidated side by side each put the place right. The
    # earlier one runs to a second segment, so the later one replaces its
    # event before its UPDATEs run: the earlier one takes Marta Kovač to its
    # own replacement, as far as it reaches, and the later one takes her on
    # to the live end.
    hall, marta, meeting = the_meeting_in_an_event(ready)
    a, [first, second] = two_segments(
        ready, "s-a", "It was the church, not the hall. ",
        "And I had a cold.", at(12, 7, 18))
    church = extracted(ready, "Jonah Price met her at the church, not at "
                              "the hall.", first)
    assert answer(ready, take(ready, "select"), {"answer": hall})
    pub_said = ready.record_message("s-b", at(12, 8, 18), "user",
                                    "It was the pub, not the church.").id
    b = ready.begin_consolidation("s-b")
    assert answer(ready, take(ready, "decide"), {"events": [an_event(
        AT_THE_CHURCH, [church], entities=[JONAH], replaces=meeting)]})
    at_church = one(ready, "SELECT replaced_by FROM events WHERE id = ?",
                    meeting)
    pub = extracted(ready, "Jonah Price met her at the pub, not at the "
                           "church.", pub_said)
    cold = take(ready, "extract")
    assert consolidation_of(ready, cold) == a
    assert answer(ready, cold, {"new_entities": [], "episodes": [{
        "sentence": "Jonah Price had a cold.",
        "kind": "happening", "entities": [JONAH],
        "message": second, "when": None}]})
    assert answer(ready, take(ready, "select"), {"answer": church})
    earlier = take(ready, "decide")
    assert consolidation_of(ready, earlier) == a
    assert answer(ready, earlier, {"events": []})
    later = take(ready, "decide")
    assert consolidation_of(ready, later) == b
    assert answer(ready, later, {"events": [an_event(
        AT_THE_PUB, [pub], entities=[JONAH], replaces=at_church)]})
    at_pub = one(ready, "SELECT replaced_by FROM events WHERE id = ?",
                 at_church)
    assert updates(ready, b) == [{"entity": JONAH, "through": at_pub},
                                 {"entity": marta, "through": at_pub}]
    given = []
    while (update := ready.next_task()) is not None:
        owner = task_input(ready, update.id)[1]["entity"]
        if owner == marta:
            given.append((consolidation_of(ready, update),
                          section(update.prompt, "replacements")))
        assert answer(ready, update, recorded(update))
    assert given == [
        (a, the_line_to(meeting, at_church, AT_THE_CHURCH)),
        (b, the_line_to(meeting, at_pub, AT_THE_PUB))]
    assert through(ready, "entities", marta) == at_pub
