"""The turn: that one holds it at a time, and that what is left for whoever
holds it is done in it, in order, before anybody else has it; at once where
nobody holds it; and never by nobody, whoever comes and goes meanwhile."""

import threading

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


def test_nothing_is_left_for_nobody(turn):
    """As the turn is let go of and something is left at the same moment."""
    done, together = [], threading.Barrier(2)

    def each(act):
        def acting():
            for _ in range(2000):
                together.wait(10)
                act()
                together.wait(10)
        return threading.Thread(target=acting)

    def held():
        if turn.acquire(blocking=False):
            turn.release()
    threads = [each(held), each(lambda: turn.leave(lambda: done.append(1)))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(30)
    assert len(done) == 2000 and not is_held(turn)
