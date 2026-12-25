"""The two limits of a run (theophilus.run_limits), on a clock that the test
turns: when the silence is due and when the ceiling is, and what a waiting
permission request does to each. That each kind of line that Claude Code
writes is told to the watch is in test_claude_code_ended.py."""

import pytest

from theophilus.ports.provider import SILENT, TIMED_OUT
from theophilus.run_limits import Limits, Watch

MESSAGE = Limits(silence=900, ceiling=3600)


class Turned:
    """A watch over a clock the test turns, with a permission request
    waiting whenever waits is true."""

    def __init__(self, limits=MESSAGE):
        self.at = 5000.0
        self.waits = False
        self.watch = Watch(limits, lambda: self.at, lambda: self.waits)

    def due(self, second):
        """What is due that many seconds after the run began."""
        self.at = 5000.0 + second
        return self.watch.due()

    def heard(self, second):
        self.at = 5000.0 + second
        self.watch.heard()


def test_a_line_restarts_the_silence():
    run = Turned()
    run.heard(800)
    assert run.due(1699) is None
    assert run.due(1700) == SILENT


def test_the_silence_is_due_at_900_seconds_and_not_at_899():
    run = Turned()
    assert run.due(899) is None
    assert run.due(900) == SILENT


def test_a_waiting_request_holds_the_silence_which_begins_anew_once_settled():
    run = Turned()
    run.waits = True
    assert [run.due(second) for second in (600, 900, 2000)] == [None] * 3
    run.waits = False
    assert run.due(2899) is None
    assert run.due(2900) == SILENT


@pytest.mark.parametrize("waits", [False, True])
def test_the_ceiling_is_due_though_a_line_has_just_come_or_a_request_waits(
        waits):
    run = Turned()
    run.waits = waits
    for second in range(0, 3600, 600):
        run.heard(second)
        assert run.due(second) is None
    run.heard(3599)
    assert run.due(3599) is None
    assert run.due(3600) == TIMED_OUT


def test_the_first_words_and_a_memory_prompt_have_no_silence():
    run = Turned(Limits(ceiling=600))
    assert run.due(599) is None
    assert run.due(600) == TIMED_OUT
    assert Turned(Limits()).due(1_000_000) is None


def test_the_seconds_of_a_limit_are_given_by_the_cause_it_is():
    assert (MESSAGE.of(SILENT), MESSAGE.of(TIMED_OUT)) == (900, 3600)
    assert MESSAGE.of("stopped") is None
