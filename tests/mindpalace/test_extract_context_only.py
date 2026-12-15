"""EXTRACT's check of a segment read with messages of the segment before it,
given for context only: an episode said in one of them is refused with a
reason of its own, ahead of the reason for a message the prompt never
gave, as any refusal is; and they count for nothing when a date is
checked, which is checked against the day of its own message, one of the
segment's."""

import json
from datetime import datetime, timedelta, timezone

import pytest
from session_fixtures import AGENT, USER, episode
from consolidation_runner import listed, no_words_in_the_error, reasons
from overlap_support import NOTHING, recorded

# Four messages of one size, cut two to a segment: the second segment is
# given message 2, the last of the first, for context only.
FOUR = [f"Message {number}. " + "words " * 20 for number in range(4)]

SENTENCE = "Jonah Price is tired."


def said_in(message, sentence=SENTENCE):
    """An output of one episode, said in the message the test names."""
    return {"new_entities": [], "episodes": [episode(sentence, [2], message)]}


def context_reason(message, position=0, sentence=SENTENCE):
    return (f'episodes[{position}] ("{sentence}").message is {message}, a '
            "message in <context_messages>, given for context only; give "
            "the ID of the message in <messages> the episode was said in, "
            "or leave the episode out")


def unknown_reason(message, position=0, sentence=SENTENCE):
    return (f'episodes[{position}] ("{sentence}").message is {message}, '
            "which is not the ID of a message in <messages>; give the ID of "
            "the message the episode happened or was said in")


def episodes(palace):
    return palace._query("SELECT count(*) FROM episodes")[0][0]


@pytest.fixture
def second(palace):
    """The four messages recorded and their consolidation begun, the first
    segment's EXTRACT answered with no episode: the consolidation, and the
    second segment's EXTRACT, running."""
    sizes = recorded(palace, FOUR)
    assert len(set(sizes)) == 1
    palace.set_settings({"segment_tokens": sizes[0] * 2})
    consolidation = palace.begin_consolidation("s-1")
    first = palace.next_task()
    assert palace.complete_task(first.id, NOTHING) is True
    return consolidation, palace.next_task()


def test_an_episode_said_in_a_message_given_for_context_only_is_refused(
        palace, second):
    _, task = second
    sent = said_in(2)
    assert palace.complete_task(task.id, json.dumps(sent)) is False
    assert reasons(palace, task.id) == [context_reason(2)]
    assert listed(palace, task.id)["attempts"] == 1
    assert episodes(palace) == 0
    no_words_in_the_error(palace, task.id, sent)


def test_the_reason_for_a_context_message_comes_ahead_of_any_other(
        palace, second):
    # Message 2 is given for context only and gets its own reason alone;
    # message 1, of the segment before but not given, and message 9, of
    # no segment, are not in the prompt at all.
    _, task = second
    output = {"new_entities": [], "episodes": [
        episode(SENTENCE, [2], message) for message in (2, 1, 9)]}
    assert palace.complete_task(task.id, json.dumps(output)) is False
    assert reasons(palace, task.id) == [
        context_reason(2), unknown_reason(1, 1), unknown_reason(9, 2)]


@pytest.mark.parametrize("message", [3, 4])
def test_an_episode_said_in_a_message_of_the_segment_is_taken(
        palace, second, message):
    _, task = second
    assert palace.complete_task(task.id, json.dumps(said_in(message))) is True
    said_at = f"2026-12-07T18:{message - 1:02d}:00.000+08:00"
    assert palace._query("SELECT message, starts, ends FROM episodes") == [
        (message, said_at, said_at)]


def test_a_date_told_in_a_message_given_for_context_only_is_refused_too(
        palace, second):
    _, task = second
    output = {"new_entities": [], "episodes": [
        episode(SENTENCE, [2], 2, "2026-12-06")]}
    assert palace.complete_task(task.id, json.dumps(output)) is False
    assert reasons(palace, task.id) == [context_reason(2)]
    assert episodes(palace) == 0


def test_the_schema_names_the_segments_own_messages_alone(palace, second):
    _, task = second
    message = task.schema["properties"]["episodes"]["items"]["properties"][
        "message"]
    assert message["enum"] == [3, 4]


def test_a_context_message_is_refused_as_any_output_is_and_then_retried(
        palace, second):
    consolidation, task = second
    sent = json.dumps(said_in(2))
    assert palace.complete_task(task.id, sent) is False
    again = palace.next_task()
    assert (again.id, again.attempt) == (task.id, 2)
    assert again.prompt.endswith(
        "The previous output was refused, for these reasons:\n- "
        f"{context_reason(2)}\nReturn the whole output again, corrected.")
    assert palace.complete_task(again.id, sent) is False
    assert listed(palace, task.id)["state"] == "failed"
    assert palace.consolidation(consolidation)["state"] == "failed"
    palace.retry_task(task.id)
    retried = palace.next_task()
    assert palace.complete_task(retried.id, json.dumps(said_in(3))) is True
    assert episodes(palace) == 1


def test_the_first_segment_is_given_no_message_for_context(palace):
    sizes = recorded(palace, FOUR)
    palace.set_settings({"segment_tokens": sizes[0] * 2})
    palace.begin_consolidation("s-1")
    first = palace.next_task()
    assert palace.complete_task(first.id, json.dumps(said_in(3))) is False
    assert reasons(palace, first.id) == [unknown_reason(3)]


# The day a date is checked against.

TOKYO = timezone(timedelta(hours=9))
LOS_ANGELES = timezone(timedelta(hours=-8))


@pytest.fixture
def flown_west(palace):
    """A session flown west across the Pacific, one message to a segment:
    the first sent in Tokyo on Tuesday 8 December at 10:00, the second an
    hour later by the instant, in Los Angeles at 18:00 on Monday 7
    December, on a clock that shows the day before. Gives the second
    segment's EXTRACT, running, which is given the first message for
    context only, the first segment's answered with an episode of the
    Tuesday."""
    palace.set_parties(AGENT, USER)
    palace.record_message(
        "s-1", datetime(2026, 12, 8, 10, 0, tzinfo=TOKYO), "user",
        "Visited a temple this morning.")
    palace.record_message(
        "s-1", datetime(2026, 12, 7, 18, 0, tzinfo=LOS_ANGELES), "user",
        "Landed in Los Angeles.")
    # Each message is at most 40 tokens, and the two are more.
    palace.set_settings({"segment_tokens": 40})
    palace.begin_consolidation("s-1")
    first = palace.next_task()
    temple = {"new_entities": [], "episodes": [
        episode("Jonah Price visited a temple.", [2], 1, "2026-12-08")]}
    assert palace.complete_task(first.id, json.dumps(temple)) is True
    decide = palace.next_task()
    assert palace.complete_task(decide.id, '{"events": []}') is True
    task = palace.next_task()
    assert task.kind == "extract"
    return task


def test_a_message_given_for_context_does_not_lend_its_day_to_a_date(
        palace, flown_west):
    # By its own clock the Tokyo message belongs to Tuesday 8 December,
    # which the first segment's EXTRACT took; given to the second for
    # context only, as the first reason shows, it does not make that day
    # one a date of the second segment may name: the date is checked
    # against its own message, sent on the Monday.
    output = {"new_entities": [], "episodes": [
        episode("Jonah Price visited a temple.", [2], 1),
        episode("Jonah Price landed in Los Angeles.", [2], 2,
                "2026-12-08")]}
    assert palace.complete_task(flown_west.id, json.dumps(output)) is False
    assert reasons(palace, flown_west.id) == [
        context_reason(1, sentence="Jonah Price visited a temple."),
        'episodes[1] ("Jonah Price landed in Los Angeles.").when is '
        "2026-12-08, after its message, which was sent on Monday 7 December "
        "2026; a thing still to come is recorded as it was stated, with "
        "its date in the sentence and null as its when"]


def test_a_date_takes_the_offset_of_its_own_message_of_the_segment(
        palace, flown_west):
    output = {"new_entities": [], "episodes": [
        episode("Jonah Price landed in Los Angeles.", [2], 2,
                "2026-12-07")]}
    assert palace.complete_task(flown_west.id, json.dumps(output)) is True
    assert palace._query(
        "SELECT starts, ends, period_first_day FROM episodes "
        "ORDER BY id DESC LIMIT 1") == [
        ("2026-12-07T04:00:00.000-08:00", "2026-12-08T04:00:00.000-08:00",
         "2026-12-07")]
