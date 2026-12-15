"""DECIDE through the door: what it is given, its schema, what a valid output
stores, an output with no event, a segment whose episodes were all
replaced, and each rule of its check, with the reason read back."""

import json

import jsonschema
import pytest
from session_fixtures import (
    AGENT,
    BAD_DECIDE,
    S1,
    S1_MARKET_WITH_QUILL,
    S2,
    S3,
    USER,
    Ent,
    Ep,
    Pair,
    episode,
)
from shared_support import at
from rollup_support import Dated, Said, joined, written
from consolidation_runner import (
    beside,
    as_output,
    consolidate,
    listed,
    no_words_in_the_error,
    none_selected,
    reasons,
    resolve,
    section,
    task_input,
)

from mindpalace.prompts import render


@pytest.fixture
def running(palace):
    """S1 consolidated, and S2's DECIDE running."""
    consolidate(palace, S1)
    consolidation, _, task = consolidate(palace, S2, until="decide 1")
    return consolidation, task


def complete(palace, task, output, session=S2):
    return palace.complete_task(task.id,
                                as_output(palace, session.id, output))


def stored(palace):
    return {table: palace._query(f"SELECT * FROM {table} ORDER BY id")
            for table in ("events", "event_changes", "relationships")} | {
        "joined": palace._query("SELECT id, event FROM episodes"),
        "tasks": palace._query("SELECT id FROM tasks")}


# What it is given.

S2_EPISODES = (
    '<episode id="6" time="Tuesday 8 December 2026, 19:40" '
    'kind="happening" concerns="Jonah Price [2]">\n'
    "Jonah Price has had a stomach ache since the afternoon.\n"
    "</episode>\n\n"
    '<episode id="7" time="Tuesday 8 December 2026" kind="happening" '
    'concerns="Jonah Price [2], Marta Kovač [4]">\n'
    "Jonah Price met his neighbour Marta Kovač, who lives at number "
    "12.\n</episode>\n\n"
    '<episode id="8" time="Tuesday 8 December 2026, 19:45" '
    'kind="happening" concerns="Marta Kovač [4]">\n'
    "Marta Kovač runs the bakery on Mill Lane.\n</episode>\n\n"
    '<episode id="9" time="Tuesday 8 December 2026" kind="happening" '
    'concerns="Jonah Price [2], Marta Kovač [4]">\n'
    "Marta Kovač brought a loaf round to Jonah Price.\n</episode>")


def test_the_prompt_is_its_template_with_episodes_profiles_and_events(
        palace, running):
    _, task = running
    [(jonah,)] = palace._query("SELECT profile FROM entities WHERE id = 2")
    assert jonah.startswith("## Facts")
    assert task.prompt == render(
        "decide", episodes=S2_EPISODES,
        profiles=f'<profile entity="2" name="Jonah Price" role="the user">\n'
                 f"{jonah}\n</profile>\n\n"
                 '<profile entity="4" name="Marta Kovač">\n(Empty: nothing '
                 "has been recorded in this profile yet.)\n</profile>",
        events_so_far="(None.)")


def test_it_is_given_its_segments_episodes_with_times_kinds_and_entities(
        palace, running):
    _, task = running
    assert section(task.prompt, "episodes") == S2_EPISODES


def test_it_is_given_only_the_profiles_of_the_entities_concerned(
        palace, running):
    _, task = running
    profiles = section(task.prompt, "profiles")
    # Quill, Fenwick and their relationships are not concerned, and Jonah
    # Price and Marta Kovač have no relationship yet.
    assert "Fenwick [3]" not in profiles and "Quill" not in profiles
    assert '<profile pair="' not in profiles


def test_an_event_of_an_earlier_consolidation_is_not_an_event_so_far(
        palace, running):
    # S1's event changed Jonah Price's profile, which S2's DECIDE is given:
    # the profile includes it already.
    _, task = running
    assert section(task.prompt, "events_so_far") == "(None.)"


def test_it_is_given_the_relationships_among_the_entities_concerned(
        palace):
    # In S3's second segment, Jonah Price and Marta Kovač have one.
    consolidate(palace, S1)
    consolidate(palace, S2)
    _, _, task = consolidate(palace, S3, none_selected, until="decide 2")
    profiles = section(task.prompt, "profiles")
    [(pair,)] = palace._query(
        "SELECT profile FROM relationships WHERE id = 3")
    assert pair.startswith("## Facts")
    assert profiles.endswith(
        '<profile pair="2 4" names="Jonah Price [2] and Marta Kovač [4]">\n'
        f"{pair}\n</profile>")
    assert '<profile pair="1 2"' not in profiles
    assert '<profile pair="2 3"' not in profiles


def test_it_is_given_the_events_this_consolidation_wrote_for_its_profiles(
        palace):
    # S3's first segment changed Jonah Price, and Jonah Price's
    # relationship with Fenwick, which the second's DECIDE is not given,
    # and is named with the change all the same.
    consolidate(palace, S1)
    consolidate(palace, S2)
    _, _, task = consolidate(palace, S3, none_selected, until="decide 2")
    assert section(task.prompt, "events_so_far") == (
        '<event id="4" time="February 2026" changes="Jonah Price [2]; '
        'Jonah Price [2] and Fenwick [3]">\n'
        "Jonah Price moved to Fenwick in February 2026, not in March 2026 "
        "as recorded before.\n</event>")


def test_the_events_so_far_are_given_in_the_order_they_happened(palace):
    palace.set_parties(AGENT, USER)
    for minute, text in enumerate(("I hurt my knee. " * 30,
                                   "My sister moved away. " * 30,
                                   "My knee is better. " * 30)):
        palace.record_message("s-1", at(2026, 12, 7, 18, minute), "user",
                              text)
    palace.set_settings({"segment_tokens": 200})
    palace.begin_consolidation("s-1")
    dated = ("2026-12-01", "2026-11-01", "2026-12-07")
    for segment, date in enumerate(dated, start=1):
        extract = palace.next_task()
        palace.complete_task(extract.id, json.dumps({
            "new_entities": [], "episodes": [episode(
                f"Jonah Price did a thing {segment}.", [2], segment,
                date)]}))
        decide = palace.next_task()
        if segment == 3:
            break
        palace.complete_task(decide.id, json.dumps({"events": [{
            "text": f"Jonah Price changed {segment}.",
            "episodes": [segment], "entities": [2], "pairs": []}]}))
    events = section(decide.prompt, "events_so_far")
    assert [line.split('"')[1] for line in events.splitlines()
            if line.startswith("<event")] == ["2", "1"]


def test_the_schema_names_its_episodes_and_entities(palace, running):
    _, task = running
    event = task.schema["properties"]["events"]["items"]["properties"]
    assert event["episodes"]["items"]["enum"] == [6, 7, 8, 9]
    assert event["entities"]["items"]["enum"] == [2, 4]
    assert event["pairs"]["items"]["items"]["enum"] == [2, 4]
    jsonschema.Draft202012Validator.check_schema(task.schema)
    jsonschema.validate(resolve(palace, S2.id, S2.decide[0]), task.schema)


# What a valid output stores.

def test_a_valid_output_stores_events_their_changes_and_their_episodes(
        palace, running):
    _, task = running
    assert complete(palace, task, S2.decide[0]) is True
    assert palace._query(
        "SELECT id, starts, ends, period_kind, period_first_day, text, task "
        "FROM events WHERE id > 1") == [
        (2, "2026-12-08T04:00:00.000+01:00", "2026-12-09T04:00:00.000+01:00",
         "day", "2026-12-08",
         "Jonah Price met his neighbour Marta Kovač, who lives at number "
         "12, on 8 December 2026, and she brought a loaf round.", task.id),
        (3, "2026-12-08T19:45:00.000+01:00", "2026-12-08T19:45:00.000+01:00",
         "day", "2026-12-08",
         "Marta Kovač runs the bakery on Mill Lane.",
         task.id)]
    # The stomach ache passes, and joins no event.
    assert palace._query(
        "SELECT id, event FROM episodes WHERE id >= 6") == [
        (6, None), (7, 2), (8, 3), (9, 2)]
    assert palace._query(
        "SELECT event, entity, relationship FROM event_changes "
        "WHERE event > 1 ORDER BY id") == [
        (2, 4, None), (2, None, 3), (3, 4, None)]
    # The pair had no relationship, so this task made one, the lower id
    # first.
    assert palace._query(
        "SELECT id, entity_a, entity_b, profile, task FROM relationships "
        "WHERE id = 3") == [(3, 2, 4, "", task.id)]
    # Then an UPDATE for each changed profile, entities first.
    pending = palace.tasks("pending")
    assert [task_input(palace, row["id"]) for row in reversed(pending)] == [
        ("update", {"entity": 4, "through": 3}),
        ("update", {"relationship": 3, "through": 2})]
    assert palace._query("SELECT DISTINCT parent FROM tasks "
                         "WHERE state = 'pending'") == [(task.id,)]


def test_an_event_takes_the_range_of_the_latest_episode_it_rests_on(
        palace, running):
    _, task = running
    output = {"events": [
        # A day, a day and a moment that evening: the moment starts last.
        {"text": "Jonah Price met Marta Kovač.",
         "episodes": [Ep("runs the bakery"), Ep("met his neighbour"),
                      Ep("stomach ache")],
         "entities": [Ent(USER)], "pairs": []},
        # One episode, the whole of 8 December: its range is the event's.
        {"text": "Marta Kovač brought a loaf.",
         "episodes": [Ep("brought a loaf")], "entities": [],
         "pairs": [Pair("Marta Kovač", USER)]}]}
    assert complete(palace, task, output) is True
    assert palace._query("SELECT starts, ends, period_kind, "
                         "period_first_day FROM events "
                         "WHERE id > 1 ORDER BY id") == [
        ("2026-12-08T19:45:00.000+01:00", "2026-12-08T19:45:00.000+01:00",
         "day", "2026-12-08"),
        ("2026-12-08T04:00:00.000+01:00", "2026-12-09T04:00:00.000+01:00",
         "day", "2026-12-08")]


def ranged(palace, table="events"):
    return palace._query(
        f"SELECT starts, ends, period_kind, period_first_day FROM {table} "
        "ORDER BY id")


def test_an_event_that_rests_on_a_weekend_alone_belongs_to_its_week(palace):
    # Told on Monday 7 December 2026 of the weekend before, which is in
    # the week of Monday 30 November.
    written(palace, Dated("Jonah Price walked the canal path.",
                          {"from": "2026-12-05", "to": "2026-12-06"},
                          told=at(2026, 12, 7, 9)),
            events=[joined("Jonah Price walked the canal path to Hobb's "
                           "Lock.", "Jonah Price walked the canal path.")])
    assert ranged(palace) == ranged(palace, "episodes") == [
        ("2026-12-05T04:00:00.000+08:00", "2026-12-07T04:00:00.000+08:00",
         "week", "2026-11-30")]


def test_an_event_of_a_weekend_and_a_moment_takes_the_moment_which_starts_last(
        palace):
    # The latest episode is found by the start of its range, so the
    # moment of the telling, on Monday, gives the event its range, and the
    # event belongs to that day and not to the week before.
    written(palace,
            Said("Jonah Price likes the canal path.",
                 at(2026, 12, 7, 9, 5)),
            Dated("Jonah Price walked the canal path.",
                  {"from": "2026-12-05", "to": "2026-12-06"},
                  told=at(2026, 12, 7, 9)),
            events=[joined("Jonah Price walks the canal path.",
                           "Jonah Price walked the canal path.",
                           "Jonah Price likes the canal path.")])
    assert ranged(palace) == [
        ("2026-12-07T09:05:00.000+08:00", "2026-12-07T09:05:00.000+08:00",
         "day", "2026-12-07")]


def test_of_two_episodes_that_start_together_the_later_by_id_gives_the_range(
        palace):
    # Both start as Saturday 5 December starts: the weekend, written
    # first, and that Saturday alone. The end of a range plays no part.
    written(palace,
            Dated("Jonah Price walked the canal path.",
                  {"from": "2026-12-05", "to": "2026-12-06"},
                  told=at(2026, 12, 7, 9)),
            Dated("Jonah Price reached Hobb's Lock.", "2026-12-05",
                  told=at(2026, 12, 7, 9, 5)),
            events=[joined("Jonah Price walked to Hobb's Lock.",
                           "Jonah Price walked the canal path.",
                           "Jonah Price reached Hobb's Lock.")])
    assert ranged(palace) == [
        ("2026-12-05T04:00:00.000+08:00", "2026-12-06T04:00:00.000+08:00",
         "day", "2026-12-05")]


def test_a_pair_names_one_relationship_whichever_way_round(palace, running):
    _, task = running
    output = {"events": [
        {"text": "Jonah Price met Marta Kovač.",
         "episodes": [Ep("met his neighbour")], "entities": [],
         "pairs": [Pair("Marta Kovač", USER)]},
        {"text": "Marta Kovač brought a loaf round.",
         "episodes": [Ep("brought a loaf")], "entities": [],
         "pairs": [Pair(USER, "Marta Kovač")]}]}
    assert complete(palace, task, output) is True
    assert palace._query("SELECT id, entity_a, entity_b FROM relationships "
                         "ORDER BY id") == [(1, 1, 2), (2, 2, 3), (3, 2, 4)]
    assert palace._query("SELECT relationship FROM event_changes "
                         "WHERE event > 1 ORDER BY id") == [(3,), (3,)]


def test_a_relationship_held_is_taken_and_not_made_again(palace):
    # Quill and Jonah Price have theirs from set_parties.
    def answer(task, name):
        if name == "extract 1":
            return S1_MARKET_WITH_QUILL
        if name == "decide 1":
            return {"events": [{
                "text": "Jonah Price took up Quill's idea of the Saturday "
                        "market.",
                "episodes": [Ep("try the Saturday market")], "entities": [],
                "pairs": [Pair(USER, AGENT)]}]}
        if name.startswith("update"):
            return {"facts": ["Quill helps Jonah Price."], "state": [],
                    "essence": [], "for_each_other": [],
                    "index_line": "Assistant and user."}
        return None

    consolidate(palace, S1, answer)
    assert palace._query("SELECT count(*) FROM relationships") == [(1,)]
    assert palace._query("SELECT relationship FROM event_changes") == [(1,)]


def test_no_event_at_all_is_valid_and_queues_no_update(palace, running):
    consolidation, task = running
    assert complete(palace, task, {"events": []}) is True
    assert palace.next_task() is None
    assert palace.consolidation(consolidation)["state"] == "done"
    assert palace._query("SELECT count(*) FROM events") == [(1,)]
    assert palace._query("SELECT count(*) FROM episodes "
                         "WHERE event IS NOT NULL") == [(1,)]


# Each rule of the check, with its reason.

@pytest.mark.parametrize("output, reason", BAD_DECIDE.values(),
                         ids=BAD_DECIDE)
def test_an_invalid_output_is_refused_with_its_reason(
        palace, running, output, reason):
    _, task = running
    before = stored(palace)
    assert complete(palace, task, output) is False
    found = reasons(palace, task.id)
    assert any(reason in found_reason for found_reason in found), found
    assert listed(palace, task.id)["attempts"] == 1
    assert stored(palace) == before
    no_words_in_the_error(palace, task.id, resolve(palace, S2.id, output))


def test_an_episode_already_in_an_event_is_refused(palace, key, running):
    _, task = running
    # Joined by a second store's own write, as no task of the door joins an
    # episode twice.
    with beside(palace, key) as unit:
        unit.join_event([7], 1)
    assert complete(palace, task, S2.decide[0]) is False
    assert reasons(palace, task.id) == [
        'events[0] ("Jonah Price met his neighbour Marta Kovač, who '
        'liv…").episodes names episode 7, which already belongs to an '
        'event']


# A segment whose episodes were all replaced.

def test_a_decide_whose_episodes_were_all_replaced_is_done_with_no_call(
        palace):
    # Two consolidations whose chains run side by side: the second's
    # correction replaces the only episode of the first's first segment,
    # itself a correction, after that segment's DECIDE was queued and
    # before it is taken.
    palace.set_parties(AGENT, USER)
    palace.record_message("s-0", at(2026, 12, 6, 18), "user",
                          "I sang at the hall.")
    palace.begin_consolidation("s-0")
    palace.complete_task(palace.next_task().id, json.dumps({
        "new_entities": [], "episodes": [episode(
            "Jonah Price sang at the hall.", [2], 1)]}))
    palace.complete_task(palace.next_task().id, '{"events": []}')
    for minute, text in enumerate(("It was the church, not the hall. " * 20,
                                   "Thanks!")):
        palace.record_message("s-1", at(2026, 12, 7, 18, minute), "user",
                              text)
    palace.record_message("s-2", at(2026, 12, 8, 18), "user",
                          "It was the pub, not the church.")
    palace.set_settings({"segment_tokens": 150})
    first = palace.begin_consolidation("s-1")
    second = palace.begin_consolidation("s-2")
    church = palace.next_task()
    palace.complete_task(church.id, json.dumps({
        "new_entities": [], "episodes": [episode(
            "Jonah Price sang at the church, not at the hall.", [2],
            2, kind="correction")]}))
    pub = palace.next_task()
    assert task_input(palace, pub.id)[0] == "extract"
    palace.complete_task(pub.id, json.dumps({
        "new_entities": [], "episodes": [episode(
            "Jonah Price sang at the pub, not at the church.", [2],
            4, kind="correction")]}))
    # The first's selection finds nothing, and queues its DECIDE; the
    # second's then replaces the church.
    assert palace.complete_task(palace.next_task().id,
                                '{"answer": "none"}') is True
    assert palace.complete_task(palace.next_task().id,
                                '{"answer": 2}') is True
    taken = palace.next_task()
    # The church's DECIDE was done with no call, and its chain went on to
    # its session's next segment; the pub's DECIDE is handed out.
    assert task_input(palace, taken.id) == ("decide", {
        "segment": 1, "segments": [[4]], "extract": pub.id})
    unneeded = [row for row in palace.tasks() if row["kind"] == "decide"
                and row["consolidation"] == first]
    assert [(row["state"], row["error"], row["attempts"])
            for row in unneeded] == [("done", None, 0)]
    assert palace._query("SELECT output FROM tasks WHERE id = ?",
                         (unneeded[0]["id"],)) == [(None,)]
    assert task_input(palace, palace.tasks("pending")[0]["id"]) == (
        "extract", {"segment": 2, "segments": [[2], [3]]})
    assert palace.consolidation(second)["state"] == "pending"
