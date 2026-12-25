"""Which records are given beside a batch as what may tell of the same, of
those that the searches found, and in what order they fill their room."""

from datetime import date

import pytest

from palace.core import limits
from palace.core.candidates import (
    SEARCHED,
    Found,
    GivenEvent,
    candidate_line,
    chosen,
    sought,
)
from palace.core.lines import size
from records import episode, somebody

ROOM = 100_000
PARTIES = [somebody(1, "Ines", role="user", others=("Nes Marlow",)),
           somebody(2, "Leo", role="agent"), somebody(3, "Mara")]


def _event(number, text="The ferry sank."):
    return GivenEvent(number, False, [date(2026, 12, 1)], None, None, text)


def _read(which):
    """Records by short names, as e5 for the event 5 and l5 for the loose
    episode of that number."""
    return [(_event if name[0] == "e" else episode)(int(name[1:]))
            for name in which.split()]


def _found(events="", loose="", named=""):
    return Found(*map(_read, (events, loose, named)))


def _named(held):
    return " ".join(f"{'e' if isinstance(each, GivenEvent) else 'l'}"
                    f"{each.number}" for each in held)


def _in_their_order(found):
    """The candidates in the order in which they fill the room, seen by one
    more of them fitting at a time."""
    order, before = [], set()
    whole = chosen(found, ROOM)
    for room in range(sum(size(candidate_line(each)) for each in whole) + 1):
        held = set(_named(chosen(found, room)).split())
        assert before <= held and len(held - before) <= 1
        order += held - before
        before = held
    assert before == set(_named(whole).split())
    return " ".join(order)


def _alone(**found):
    return _in_their_order([_found(**found)])


# What they are looked for by.

def test_an_episode_is_looked_for_by_its_words_its_people_and_its_mentions():
    """Whether it is about them or not, and never by a party."""
    told = episode(31, "Nes told Leo that Mara's boat, the Petrel, sank.",
                   entities=(1, 2, 3), subjects=(1,),
                   mentions=("the Petrel",))
    assert sought(told, PARTIES) == (
        ("Mara", "boat", "Petrel", "sank"), (3,), ("the Petrel",))


def test_an_episode_of_common_words_alone_is_looked_for_by_its_names():
    told = episode(31, "Ines said that she was there.", entities=(1, 3))
    assert sought(told, PARTIES) == ((), (3,), ())
    held = chosen([_found(named="e5 l12")], ROOM)
    assert _named(held) == "e5 l12"


# The seven of an episode.

def test_four_are_by_its_words_an_event_and_an_episode_in_turn():
    """An event first, and three by a name."""
    assert _alone(events="e1 e2 e3 e4 e5 e6 e7",
                  loose="l1 l2 l3 l4 l5 l6 l7",
                  named="l21 e22 l23 l24 l25 l26 l27") == (
        "e1 l21 l1 e22 e2 l23 l2")


def test_none_by_a_name_is_among_the_four_by_words():
    """Whichever of the four it is, and one that comes after them by words is
    kept by its name."""
    assert _alone(events="e1 e2 e3", loose="l1 l2 l3",
                  named="l2 e1 e3 l1 e2 l9 e8") == "e1 e3 l1 l9 e2 e8 l2"


@pytest.mark.parametrize("named, order", [
    ("", "e1 l1 e2 l2 e3 l3 e4"), ("l9", "e1 l9 l1 e2 l2 e3 l3"),
    ("l9 e9", "e1 l9 l1 e9 e2 l2 e3"),
    # What a name found is not counted among the words too.
    ("e3", "e1 e3 l1 e2 l2 l3 e4"),
    # An event and an episode of one number are two.
    ("l1 e4", "e1 e4 l1 e2 l2 e3 l3")])
def test_a_place_that_no_name_fills_goes_to_the_words(named, order):
    """And comes last."""
    assert _alone(events="e1 e2 e3 e4", loose="l1 l2 l3 l4",
                  named=named) == order


def test_where_one_kind_is_used_up_the_other_goes_on():
    assert _alone(events="e1", loose="l1 l2 l3 l4") == \
        "e1 l1 l2 l3 l4"
    assert _alone(loose="l1", named="e5") == "l1 e5"


def test_a_place_that_words_do_not_fill_goes_to_no_name():
    assert _alone(events="e1", named="l1 l2 l3 l4 l5") == \
        "e1 l1 l2 l3"


def test_no_search_has_to_find_more_than_seven():
    """More change nothing."""
    assert SEARCHED == limits.BY_WORDS + limits.BY_NAME == 7
    every = " ".join(f"e{n}" for n in range(1, 12))
    for named in ("", "e5 e6 e7", "e1 e2 e3 e4 e8 e9 e10 e11"):
        cut = " ".join(named.split()[:7])
        assert chosen([_found(every, "", named)], ROOM) == chosen(
            [_found(" ".join(every.split()[:7]), "", cut)], ROOM)


# The room.

def test_every_episode_keeps_its_first_before_any_keeps_its_second():
    found = [_found("e1 e2", "l1", "l7 l8"), _found("", "l3 l4", "e5"),
             _found("", "", "l9")]
    assert _in_their_order(found) == (
        "e1 l3 l7 e5 l9 l1 l4 l8 e2")


def test_what_several_episodes_find_is_given_once_at_its_first_place():
    found = [_found("e1 e2", "", "l7"), _found("e2 e1", "l7", "")]
    assert _in_their_order(found) == "e1 e2 l7"


def test_the_first_that_does_not_fit_ends_them_though_one_after_it_would():
    long = _event(2, "x" * 900)
    found = [Found([_event(1), long, _event(3)], [], [])]
    first = size(candidate_line(_event(1)))
    assert chosen(found, first + size(candidate_line(long)) - 1) == (
        _event(1),)
    assert chosen(found, first + size(candidate_line(long))) == (
        _event(1), long)
    assert chosen(found, first - 1) == () and chosen(found, 0) == ()


def test_the_events_are_given_first_and_each_kind_by_its_numbers():
    found = [_found("e9 e1", "l30 l2", "l4")]
    assert _named(chosen(found, ROOM)) == "e1 e9 l2 l4 l30"


def test_a_batch_for_which_nothing_was_found_has_no_candidate():
    assert chosen([Found(), Found()], ROOM) == chosen([], ROOM) == ()
