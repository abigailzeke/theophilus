"""Whose each tool call of a message's run is (theophilus.callers): the
agent's own, a subagent's or nobody's, by its ID, and how long one that the
stream has not given is waited for. Every ID is made up."""

import threading
import time

from theophilus.callers import WAIT, Callers


def test_a_call_is_whose_the_stream_said_it_is():
    callers = Callers(wait=0)
    callers.called("toolu_made01", None)
    callers.called("toolu_made02", "agent_made01")
    # One whose subagent has no ID is a subagent's all the same.
    callers.called("toolu_made03", "")
    assert [callers.agents_own(f"toolu_made0{number}")
            for number in (1, 2, 3, 4)] == [True, False, False, None]


def test_a_call_asked_of_before_the_stream_gives_it_is_waited_for():
    for subagent, own in ((None, True), ("agent_made01", False)):
        callers, answers = Callers(wait=20), []
        asking = threading.Thread(target=lambda: answers.append(
            callers.agents_own("toolu_made01")))
        asking.start()
        callers.called("toolu_made02", None)
        asking.join(0.2)
        assert asking.is_alive() and not answers
        callers.called("toolu_made01", subagent)
        asking.join(10)
        assert answers == [own]


def test_one_never_given_is_waited_for_no_longer_than_that():
    assert WAIT == 5.0
    began = time.monotonic()
    assert Callers(wait=0.3).agents_own("toolu_made01") is None
    assert 0.3 <= time.monotonic() - began < 5


def test_a_call_with_no_id_is_nobodys_at_once():
    began = time.monotonic()
    assert Callers(wait=20).agents_own(None) is None
    assert time.monotonic() - began < 5


def test_a_run_that_starts_forgets_the_calls_of_the_one_before():
    callers = Callers(wait=0)
    callers.called("toolu_made01", None)
    callers.run_started()
    assert callers.agents_own("toolu_made01") is None
