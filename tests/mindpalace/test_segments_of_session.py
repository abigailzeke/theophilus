"""A session cut into segments when its consolidation begins, seen through
the door: each EXTRACT's prompt gives one segment's messages, and each
task's input carries the segments as lists of message ids. A message is
sized as EXTRACT reads it, header and all, at four characters a token,
rounded up; a segment holds whole messages up to the segment size, and a
message larger than that is a segment by itself."""

import json
from datetime import datetime, timedelta, timezone

import pytest
from shared_support import at
from consolidation_runner import message_ids

AGENT, USER = "Quill", "Jonah Price"

NOTHING = '{"new_entities": [], "episodes": []}'


def rendered(id, minute, text, sender=USER, scheduled=False):
    """A message of 7 December 2026, in Singapore, as EXTRACT reads it."""
    mark = ' scheduled="true"' if scheduled else ""
    return (f'<message id="{id}" time="Monday 7 December 2026, 18:'
            f'{minute:02d}" sender="{sender}"{mark}>\n{text}\n</message>')


def tokens(text):
    return -(-len(text) // 4)


def recorded(palace, texts, named=True, first=0):
    """The texts recorded as the user's in s-1, a minute apart from 18:00
    and the minute first, and each one's size as EXTRACT reads it."""
    if named:
        palace.set_parties(AGENT, USER)
    sizes = []
    for minute, text in enumerate(texts, start=first):
        id = palace.record_message("s-1", at(2026, 12, 7, 18, minute),
                                   "user", text).id
        sizes.append(tokens(rendered(id, minute, text)))
    return sizes


def walked(palace, session="s-1"):
    """Begins the session's consolidation and takes each of its EXTRACTs in
    turn, each answered with no episode: the message ids each prompt gives,
    one list for each segment."""
    consolidation = palace.begin_consolidation(session)
    segments = []
    while (task := palace.next_task()) is not None:
        assert task.kind == "extract"
        segments.append(message_ids(task.prompt))
        assert palace.complete_task(task.id, NOTHING) is True
    assert palace.consolidation(consolidation)["state"] == "done"
    return segments


def inputs(palace, consolidation):
    """Every task's input, in the order they were queued."""
    return [json.loads(input) for (input,) in palace._query(
        "SELECT input FROM tasks WHERE consolidation = ? ORDER BY id",
        (consolidation,))]


SIX = [f"Message {number}. " + "words " * 20 for number in range(6)]


def test_a_session_within_the_segment_size_is_one_segment(palace):
    recorded(palace, SIX)
    assert walked(palace) == [[1, 2, 3, 4, 5, 6]]


def test_the_segment_size_is_a_setting_and_cuts_after_whole_messages(
        palace):
    assert palace.settings()["segment_tokens"] == 15_000
    sizes = recorded(palace, SIX)
    assert len(set(sizes)) == 1
    palace.set_settings({"segment_tokens": sizes[0] * 3 - 1})
    assert walked(palace) == [[1, 2], [3, 4], [5, 6]]


@pytest.mark.parametrize("fits, segments", [
    (1, [[1], [2], [3], [4], [5], [6]]),
    (2, [[1, 2], [3, 4], [5, 6]]),
    (3, [[1, 2, 3], [4, 5, 6]]),
])
def test_messages_that_fill_a_segment_exactly_are_one_segment(
        palace, fits, segments):
    sizes = recorded(palace, SIX)
    palace.set_settings({"segment_tokens": sizes[0] * fits})
    assert walked(palace) == segments


def test_a_message_larger_than_a_segment_is_a_segment_by_itself(palace):
    texts = ["word " * 10, "word " * 400, "word " * 10, "word " * 10]
    sizes = recorded(palace, texts)
    palace.set_settings({"segment_tokens": 300})
    assert sizes[1] > 300 and sizes[2] + sizes[3] <= 300
    consolidation = palace.begin_consolidation("s-1")
    task = palace.next_task()
    assert inputs(palace, consolidation)[0]["segments"] == [
        [1], [2], [3, 4]]
    palace.complete_task(task.id, NOTHING)
    # Never split: the whole of it is in its own segment's prompt.
    larger = palace.next_task()
    assert message_ids(larger.prompt) == [2]
    assert rendered(2, 1, texts[1]) in larger.prompt


def test_a_message_is_sized_with_its_header_rounded_up(palace):
    # Each rendering is one character past a whole number of tokens, so
    # each size is rounded up by three quarters of a token: one token less
    # than the two sizes added would hold them rounded down, and far more
    # than their texts alone.
    texts = ["x" * 195, "y" * 199]
    assert [len(rendered(1, 0, texts[0])) % 4,
            len(rendered(2, 1, texts[1])) % 4] == [1, 1]
    sizes = recorded(palace, texts)
    assert sum(sizes) - 1 > tokens(texts[0]) + tokens(texts[1]) + 20
    palace.set_settings({"segment_tokens": sum(sizes) - 1})
    assert walked(palace) == [[1], [2]]


def test_messages_fill_the_sum_of_their_rounded_sizes(palace):
    texts = ["x" * 195, "y" * 199]
    sizes = recorded(palace, texts)
    palace.set_settings({"segment_tokens": sum(sizes)})
    assert walked(palace) == [[1, 2]]


def test_a_scheduled_message_is_sized_with_its_mark(palace):
    palace.set_parties(AGENT, USER)
    palace.record_message("s-1", at(2026, 12, 7, 18, 0), "agent",
                          "Time to go.", job="reminder")
    palace.record_message("s-1", at(2026, 12, 7, 18, 1), "user", "Going.")
    first = tokens(rendered(1, 0, "Time to go.", AGENT, scheduled=True))
    second = tokens(rendered(2, 1, "Going."))
    palace.set_settings({"segment_tokens": first + second - 1})
    assert walked(palace) == [[1], [2]]


def test_segments_follow_the_order_of_the_conversation_not_of_the_ids(
        palace):
    palace.set_parties(AGENT, USER)
    london = timezone(timedelta(0))
    # Recorded out of order: the second row was sent first, and its time
    # written as text sorts after the first's.
    palace.record_message("s-1", datetime(2026, 12, 7, 18, 5, tzinfo=london),
                          "user", "Second.")
    palace.record_message("s-1", at(2026, 12, 8, 2, 0), "user", "First.")
    assert walked(palace) == [[2, 1]]


def test_only_the_sessions_own_messages_are_cut(palace):
    recorded(palace, SIX[:3])
    palace.record_message("s-2", at(2026, 12, 7, 19, 0), "user", "Other.")
    recorded(palace, SIX[3:], named=False, first=3)
    assert walked(palace) == [[1, 2, 3, 5, 6, 7]]
    assert walked(palace, "s-2") == [[4]]


def test_the_segments_are_fixed_when_the_consolidation_begins(palace):
    sizes = recorded(palace, SIX)
    palace.set_settings({"segment_tokens": sizes[0] * 2})
    consolidation = palace.begin_consolidation("s-1")
    palace.set_settings({"segment_tokens": sizes[0] * 3})
    seen = []
    while (task := palace.next_task()) is not None:
        seen.append(message_ids(task.prompt))
        palace.complete_task(task.id, NOTHING)
    assert seen == [[1, 2], [3, 4], [5, 6]]
    # Each task carries every segment, as lists of message ids, and the
    # number of its own.
    assert inputs(palace, consolidation) == [
        {"segment": number, "segments": [[1, 2], [3, 4], [5, 6]]}
        for number in (1, 2, 3)]


def test_a_party_not_yet_named_is_sized_by_its_role(palace):
    # "the user" is shorter than "Jonah Price": begun before the parties
    # are named, the two messages fit one segment, which they would not
    # by the user's name.
    texts = ["x" * 195, "y" * 199]
    by_role = [tokens(rendered(id, minute, text, sender="the user"))
               for id, minute, text in ((1, 0, texts[0]), (2, 1, texts[1]))]
    by_name = [tokens(rendered(id, minute, text))
               for id, minute, text in ((1, 0, texts[0]), (2, 1, texts[1]))]
    assert sum(by_role) < sum(by_name)
    recorded(palace, texts, named=False)
    palace.set_settings({"segment_tokens": sum(by_role)})
    consolidation = palace.begin_consolidation("s-1")
    assert inputs(palace, consolidation)[0]["segments"] == [[1, 2]]
    # Its EXTRACT is built once they are named, and names the user.
    palace.set_parties(AGENT, USER)
    prompt = palace.next_task().prompt
    assert message_ids(prompt) == [1, 2]
    assert rendered(1, 0, texts[0]) in prompt


def test_by_the_users_name_the_same_messages_are_two_segments(palace):
    texts = ["x" * 195, "y" * 199]
    by_role = [tokens(rendered(id, minute, text, sender="the user"))
               for id, minute, text in ((1, 0, texts[0]), (2, 1, texts[1]))]
    recorded(palace, texts)
    palace.set_settings({"segment_tokens": sum(by_role)})
    assert walked(palace) == [[1], [2]]
