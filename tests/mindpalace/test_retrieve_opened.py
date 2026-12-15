"""retrieve by of: a row given earlier, opened one level finer. An entity
opens to its events; a relationship to its whole profile, then its
events; an event to its live episodes and those of the events it
replaced; an episode to the message it was said in, as one row with its
time, its sender by name and its text; a day to its events and episodes; a
week to its days; a month and a year to their own rows, then their weeks
or months. Nothing is finer than a message."""

import pytest
from session_fixtures import (
    AGENT,
    USER,
    Ent,
    Msg,
    Session,
    episode,
)
from consolidation_runner import consolidate
from retrieval_support import (  # noqa: F401
    NEIGHBOURS_TEXT,
    at,
    crowd,
    ids,
    world,
)

from mindpalace import NotFoundError, Row


def test_an_entity_opens_to_its_events_newest_first(world):
    assert ids(world.palace.retrieve(of="entity:3")) == [
        f"event:{world.bakery_event}", f"event:{world.met_event}"]
    assert ids(world.palace.retrieve(of="entity:2")) == [
        f"event:{world.pottery_event}", f"event:{world.moved_event}"]
    # An entity no event changed opens to nothing.
    assert world.palace.retrieve(of="entity:4") == []


def test_a_relationship_opens_to_its_whole_profile_then_its_events(world):
    neighbours = f"relationship:{world.neighbours}"
    # By entity a relationship is its index line alone.
    [line] = [row for row in world.palace.retrieve(entity="Marta")
              if row.id == neighbours]
    assert line.text == ("Jonah Price [2] and Marta Kovač [3] — Neighbours "
                         "on Orchard Row.")
    found = world.palace.retrieve(of=neighbours)
    assert found == [
        Row(neighbours, "relationship", None,
            f"{line.text}\n\n{NEIGHBOURS_TEXT}"),
        Row(f"event:{world.met_event}", "event", None,
            "(Tuesday 8 December 2026) Jonah Price met his neighbour Marta "
            "Kovač on 8 December 2026.")]
    assert world.palace.retrieve(of=neighbours, before=neighbours) == \
        found[1:]
    assert world.palace.retrieve(of="relationship:1") == [
        Row("relationship:1", "relationship", None,
            "Quill [1] and Jonah Price [2]\n\n(Empty: nothing has been "
            "recorded in this profile yet.)")]


def test_an_event_opens_to_its_episodes(world):
    assert world.palace.retrieve(of=f"event:{world.moved_event}") == [
        Row(f"episode:{world.moved}", "episode", None,
            "(March 2026) Jonah Price moved to Fenwick.")]
    assert world.palace.retrieve(of=f"event:{world.bakery_event}") == [
        Row(f"episode:{world.bakery}", "episode", at(8, 19, 45),
            "Marta Kovač runs the bakery on Mill Lane.")]


def test_an_event_of_several_episodes_opens_to_them_as_they_happened(
        world):
    sentences = ["Jonah Price bought a kiln.", "Jonah Price fired a pot.",
                 "Jonah Price glazed the pot."]
    found, [event] = crowd(world.palace, sentences,
                           events=[("Jonah Price made his first pot.",
                                    list(reversed(sentences)))])
    assert ids(world.palace.retrieve(of=f"event:{event}")) == [
        f"episode:{id}" for id in found]


def test_a_day_opens_to_its_events_then_its_episodes(world):
    assert ids(world.palace.retrieve(of="day:20261207")) == [
        f"episode:{world.apple}", f"episode:{world.staff}"]
    assert ids(world.palace.retrieve(of="day:20261208")) == [
        f"event:{world.met_event}", f"event:{world.bakery_event}",
        f"episode:{world.ache}"]
    assert world.palace.retrieve(of="day:20261209") == []


def test_a_week_a_month_and_a_year_open_one_level_finer(world):
    day, more = world.palace.retrieve(of="week:20261207", limit=2)
    assert day == Row("day:20261207", "day", None,
                      "Monday 7 December 2026: no summary yet; 2 episodes "
                      "that belong to no event are recorded.")
    assert more.kind == "more"
    assert ids(world.palace.retrieve(of="month:202612")) == ["week:20261207"]
    assert ids(world.palace.retrieve(of="year:2026")) == [
        "month:202603", "month:202612"]
    # A period that holds nothing opens to nothing.
    for of in ("year:1990", "month:202611", "week:20261214",
               "day:20261211"):
        assert world.palace.retrieve(of=of) == [], of


def test_an_episode_opens_to_the_message_it_was_said_in(world):
    # Said at its message: the row's time is the message's, and its text
    # the sender by name and the message's words.
    assert world.palace.retrieve(of=f"episode:{world.apple}") == [
        Row("message:1", "message", at(7, 12, 30),
            "Jonah Price: Had an apple at lunch.")]
    # Known to a day or a month: the row is still the message that told
    # it, at the time it was sent, and not at the time of what it told.
    assert world.palace.retrieve(of=f"episode:{world.met}") == [
        Row("message:4", "message", at(8, 19, 45),
            "Jonah Price: Marta runs the bakery on Mill Lane, by the way. "
            "We met this morning.")]
    assert world.palace.retrieve(of=f"episode:{world.moved}") == [
        Row("message:2", "message", at(7, 18, 5),
            "Jonah Price: The depot is short-staffed again. I moved to "
            "Fenwick in March, by the way.")]
    # Two episodes said in one message open to the same row, and an
    # episode that joined an event opens as any other does.
    assert world.palace.retrieve(of=f"episode:{world.bakery}") == \
        world.palace.retrieve(of=f"episode:{world.met}")
    with pytest.raises(NotFoundError, match="no episode has the ID"):
        world.palace.retrieve(of="episode:999")


def test_an_episode_of_the_agents_words_opens_to_the_agents_message(world):
    reminder = at(12, 8, 0)
    consolidate(world.palace, Session(
        id="w-reminder", segment_tokens=None,
        messages=[(reminder, "agent", "Good morning.\nThe Saturday market "
                   "on Mill Lane opens at nine.", "market-reminder"),
                  (at(12, 8, 5), "user", "Thanks.", None)],
        extract=[{"new_entities": [], "episodes": [episode(
            "Quill told Jonah Price that the Saturday market on Mill Lane "
            "opens at nine.", [Ent(AGENT), Ent(USER)],
            Msg("opens at nine"))]}],
        decide=[{"events": []}], update={}))
    [told] = [row for row in world.palace.retrieve(date="2026-12-12")
              if row.kind == "episode"]
    assert world.palace.retrieve(of=told.id) == [
        Row("message:7", "message", reminder,
            "Quill: Good morning.\nThe Saturday market on Mill Lane opens "
            "at nine.")]


def test_a_sender_is_named_as_the_party_is_named_now(world):
    world.palace.set_parties(AGENT, "Jonah Q. Price")
    [row] = world.palace.retrieve(of=f"episode:{world.apple}")
    assert row.text == "Jonah Q. Price: Had an apple at lunch."


def test_an_opened_episode_is_a_list_of_one_row(world):
    of = f"episode:{world.apple}"
    assert ids(world.palace.retrieve(of=of, limit=2)) == ["message:1"]
    # Its one row given as before, nothing comes after it; another
    # message is no row of the list.
    assert world.palace.retrieve(of=of, before="message:1") == []
    with pytest.raises(ValueError) as raised:
        world.palace.retrieve(of=of, before="message:2")
    assert str(raised.value) == (
        "before is message:2, which is not a row of this retrieval; give "
        "the ID of the more row of an earlier call with the same of")
    with pytest.raises(NotFoundError, match="no message has the ID"):
        world.palace.retrieve(of=of, before="message:999")


def test_nothing_is_finer_than_a_message(world):
    with pytest.raises(ValueError) as raised:
        world.palace.retrieve(of="message:1")
    assert str(raised.value) == ("of is message:1, a message, and nothing "
                                 "is finer than a message")
    with pytest.raises(NotFoundError, match="no message has the ID "
                                            "message:999"):
        world.palace.retrieve(of="message:999")


def test_an_id_written_with_leading_zeros_names_its_row(world):
    assert world.palace.retrieve(of=f"event:000{world.moved_event}") == \
        world.palace.retrieve(of=f"event:{world.moved_event}")
    assert ids(world.palace.retrieve(of="entity:0003")) == [
        f"event:{world.bakery_event}", f"event:{world.met_event}"]
