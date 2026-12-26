"""The turn: that one holds it at a time, and that what is left for whoever
holds it is done in it, in order, before anybody else has it; at once where
nobody holds it; and never by nobody, whoever comes and goes meanwhile."""

import threading
from functools import partial
from types import SimpleNamespace

import pytest

from theophilus.turn import Turn


@pytest.fixture
def turn():
    return Turn()


def is_held(turn):
    """Whether somebody holds the turn, which is let go of again if not."""
    if not turn.acquire(blocking=False):
        return True
    turn.release()
    return False


def test_one_holds_it_at_a_time(turn):
    assert turn.acquire(blocking=False)
    assert not turn.acquire(blocking=False)
    assert not turn.acquire(timeout=0.01)
    turn.release()
    assert turn.acquire(timeout=0.01)


def test_what_is_left_is_done_by_its_holder_before_it_is_let_go(turn):
    done = []

    def step(name):
        return lambda: done.append((name, threading.get_ident(),
                                    is_held(turn)))
    turn.acquire()
    waiting = threading.Thread(target=lambda: (
        turn.acquire(), done.append("the next"), turn.release()))
    waiting.start()
    leaving = threading.Thread(target=lambda: (turn.leave(step("first")),
                                               turn.leave(step("second"))))
    leaving.start()
    # Whoever leaves it waits for nothing.
    leaving.join(10)
    assert not leaving.is_alive() and done == []
    turn.release()
    waiting.join(10)
    here = threading.get_ident()
    assert done == [("first", here, True), ("second", here, True),
                    "the next"]
    assert not is_held(turn)


def test_with_nobody_in_it_what_is_left_is_done_at_once_and_in_the_turn(turn):
    done = []
    turn.leave(lambda: done.append(is_held(turn)))
    assert done == [True] and not is_held(turn)


def test_what_is_left_while_something_left_is_done_is_done_too(turn):
    done = []
    turn.leave(lambda: (turn.leave(lambda: done.append("inner")),
                        done.append("outer")))
    assert done == ["outer", "inner"] and not is_held(turn)


def test_a_step_that_raises_holds_neither_the_turn_nor_the_others(turn):
    done = []

    def broken():
        raise RuntimeError("a step raises nothing, but for this one")
    turn.acquire()
    turn.leave(broken)
    turn.leave(lambda: done.append("the other"))
    with pytest.raises(RuntimeError):
        turn.release()
    assert done == ["the other"] and not is_held(turn)


def test_the_turn_is_let_go_of_however_much_is_left_in_it(turn):
    done = []
    turn.acquire()
    for number in range(5000):
        turn.leave(partial(done.append, number))
    turn.release()
    assert done == list(range(5000)) and not is_held(turn)


def test_nothing_is_left_for_nobody(turn):
    """Something is left at the one moment it could be: its holder has looked,
    has found nothing, and is about to let the turn go."""
    done, held = [], turn._held
    leaving = threading.Thread(target=lambda: turn.leave(
        lambda: done.append(is_held(turn))))

    def let_go():
        turn._held = held
        leaving.start()
        # Whoever does not wait until the turn is let go of is through by now.
        leaving.join(1)
        held.release()
    turn.acquire()
    turn._held = SimpleNamespace(release=let_go)
    turn.release()
    leaving.join(10)
    assert done == [True] and not is_held(turn)
