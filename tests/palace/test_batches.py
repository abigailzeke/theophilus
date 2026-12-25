"""How new episodes are put together into what one call of decide is asked
about, and how a batch is cut in two."""

import pytest

from palace.core.batches import batches, halves, part_of
from records import episode


def _told(*counts, first=1):
    """The episodes of messages, one after another, each of which gives so
    many."""
    held, number = [], 100 * first
    for message, count in enumerate(counts, first):
        for _ in range(count):
            number += 1
            held.append(episode(number, messages=(message,)))
    return held


def _messages(batch):
    """Of how many episodes each message is in a batch, by its number."""
    held = {}
    for each in batch:
        held[each.messages[0]] = held.get(each.messages[0], 0) + 1
    return held


@pytest.mark.parametrize("count, sizes", [
    (0, []), (1, [1]), (30, [30]), (31, [30, 1]), (61, [30, 30, 1])])
def test_a_batch_is_at_most_thirty_episodes(count, sizes):
    told = _told(*[1] * count)
    held = batches(told)
    assert [len(each) for each in held] == sizes
    assert [each for batch in held for each in batch] == told


def test_the_episodes_of_one_message_are_in_one_batch():
    """One whose episodes cross the thirtieth begins the next batch."""
    assert list(map(_messages, batches(_told(28, 3, 1)))) == [
        {1: 28}, {2: 3, 3: 1}]
    assert list(map(_messages, batches(_told(28, 2, 1)))) == [
        {1: 28, 2: 2}, {3: 1}]


def test_a_message_that_gives_more_than_a_batch_is_parted():
    """Its first thirty are a batch, and what follows goes on after the
    rest."""
    assert list(map(_messages, batches(_told(2, 40, 5)))) == [
        {1: 2}, {2: 30}, {2: 10, 3: 5}]


@pytest.mark.parametrize("count, parts", [
    (30, [None]), (31, [1, 2]), (75, [1, 2, 3])])
def test_a_batch_knows_which_part_of_a_long_message_it_begins(count, parts):
    told = _told(count)
    assert [part_of(told, batch[0]) for batch in batches(told)] == parts


def test_a_batch_is_in_the_order_of_the_log_and_not_in_that_of_writing():
    """Each episode by the first message that it comes from."""
    told = [episode(3, messages=(4,)), episode(1, messages=(5, 6)),
            episode(2, messages=(4, 9)), episode(4, messages=(1,))]
    [batch] = batches(told)
    assert [each.number for each in batch] == [4, 2, 3, 1]


def test_what_was_read_late_is_in_no_batch_with_the_runs_own():
    """And comes first."""
    late, own = _told(2, 1), _told(3, 1, first=8)
    assert batches(own, late) == [tuple(late), tuple(own)]
    assert batches([], late) == [tuple(late)] and batches(own) == [
        tuple(own)]


def test_what_is_left_of_a_batch_is_in_no_batch_with_anything_else():
    """Though there is room beside it, before it and after it."""
    told = _told(1, 1, 1, 1, 1)
    left = {each.number: "a batch" for each in told[1:3]}
    assert batches(told, begun=lambda each: left.get(each.number)) == [
        tuple(told[:1]), tuple(told[1:3]), tuple(told[3:])]


def test_a_batch_is_cut_in_two_between_two_messages():
    """At the middle one, and each half again."""
    [batch] = batches(_told(1, 4, 2, 3, 1))
    first, second = halves(batch)
    assert (_messages(first), _messages(second)) == (
        {1: 1, 2: 4}, {3: 2, 4: 3, 5: 1})
    assert first + second == batch
    assert [list(map(_messages, halves(half)))
            for half in (first, second)] == [
        [{1: 1}, {2: 4}], [{3: 2}, {4: 3, 5: 1}]]


def test_the_episodes_of_one_message_are_not_cut():
    [batch] = batches(_told(30))
    assert halves(batch) == ()
