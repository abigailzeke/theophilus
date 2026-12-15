"""A session's messages cut into segments, and the last messages of the
segment before given to each segment as context, over messages already
sized."""

import pytest

from mindpalace.logic.segments import Before, Overlap, Sized, cut, overlap


def sized(*tokens, first=1):
    """Messages of these sizes, their ids counted from first."""
    return [Sized(first + position, size)
            for position, size in enumerate(tokens)]


# The cut.

def test_an_empty_session_has_no_segment():
    assert cut([], 10) == []


def test_one_message_is_one_segment():
    assert cut(sized(3), 10) == [[1]]


@pytest.mark.parametrize("tokens, segments", [
    ((10,), [[1]]),
    ((10, 1), [[1], [2]]),
    ((1, 10), [[1], [2]]),
], ids=["alone", "before another", "after another"])
def test_a_message_exactly_a_segments_size_is_a_segment_by_itself(
        tokens, segments):
    assert cut(sized(*tokens), 10) == segments


@pytest.mark.parametrize("tokens, segments", [
    ((25,), [[1]]),
    ((3, 25, 3), [[1], [2], [3]]),
    ((25, 30), [[1], [2]]),
], ids=["alone", "between two", "two in a row"])
def test_a_message_larger_than_a_segment_is_a_segment_by_itself(
        tokens, segments):
    assert cut(sized(*tokens), 10) == segments


def test_a_run_that_fills_a_segment_exactly_ends_it():
    assert cut(sized(4, 6, 1), 10) == [[1, 2], [3]]
    assert cut(sized(1, 1, 1, 1), 2) == [[1, 2], [3, 4]]


def test_each_segment_is_as_long_as_it_can_be_in_conversation_order():
    assert cut(sized(4, 3, 5, 9, 2, 2, 20, 1), 10) == [
        [1, 2], [3], [4], [5, 6], [7], [8]]


def test_every_message_is_in_one_segment_once_and_none_is_split():
    messages = sized(7, 1, 12, 3, 3, 3, 9, 2, first=40)
    segments = cut(messages, 9)
    assert [id for segment in segments for id in segment] == list(range(
        40, 48))
    size = {message.id: message.tokens for message in messages}
    for segment in segments:
        assert len(segment) == 1 or sum(size[id] for id in segment) <= 9


def test_messages_may_be_given_as_pairs_of_id_and_size():
    assert cut([(7, 5), (9, 5), (12, 1)], 10) == [[7, 9], [12]]


# The overlap.

def test_the_first_segment_is_given_nothing_before_it():
    assert overlap(None, 1_500, 15_000) == Overlap(Before.NOTHING, ())


def test_the_last_whole_messages_that_fit_in_the_overlap_are_repeated():
    assert overlap(sized(5, 3, 2, 1), 4, 10) == Overlap(Before.REPEATED,
                                                        (3, 4))


def test_messages_that_fill_the_overlap_exactly_are_all_repeated():
    assert overlap(sized(5, 3, 2), 5, 10) == Overlap(Before.REPEATED, (2, 3))


def test_an_overlap_that_fits_no_whole_message_repeats_the_last_one():
    assert overlap(sized(3, 8), 5, 10) == Overlap(Before.REPEATED, (2,))


def test_an_overlap_larger_than_the_segment_before_repeats_all_of_it():
    assert overlap(sized(2, 3, 4), 100, 10) == Overlap(Before.REPEATED,
                                                       (1, 2, 3))


def test_the_messages_repeated_end_at_the_first_that_does_not_fit():
    assert overlap(sized(1, 50, 2), 10, 100) == Overlap(Before.REPEATED,
                                                        (3,))


def test_a_last_message_larger_than_a_segment_is_not_repeated():
    assert overlap(sized(25), 1_000, 10) == Overlap(Before.TOO_LONG, ())


def test_a_last_message_exactly_a_segments_size_is_repeated():
    assert overlap(sized(10), 1, 10) == Overlap(Before.REPEATED, (1,))


def test_an_overlap_names_its_case_and_its_messages():
    given = overlap(sized(5, 3, 2, 1), 4, 10)
    assert (given.case, given.ids) == (Before.REPEATED, (3, 4))
    assert overlap(None, 4, 10).case is Before.NOTHING
    assert overlap(sized(25), 4, 10).case is Before.TOO_LONG


def test_a_segment_before_with_no_message_is_a_value_error():
    with pytest.raises(ValueError):
        overlap([], 1_500, 15_000)


def test_the_segment_before_may_be_given_as_pairs_of_id_and_size():
    assert overlap([(7, 5), (9, 2)], 4, 10) == Overlap(Before.REPEATED, (9,))


def test_a_session_cut_then_each_segment_given_its_overlap():
    messages = sized(6, 2, 1, 7, 3, 30, 4)
    segments = cut(messages, 10)
    assert segments == [[1, 2, 3], [4, 5], [6], [7]]
    size = {message.id: message for message in messages}
    given = [overlap(None if position == 0 else
                     [size[id] for id in segments[position - 1]], 3, 10)
             for position in range(len(segments))]
    assert given == [Overlap(Before.NOTHING), Overlap(Before.REPEATED, (2, 3)),
                     Overlap(Before.REPEATED, (5,)), Overlap(Before.TOO_LONG)]
