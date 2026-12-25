"""A stop that comes at any moment ends the server. The main thread meets a
signal between any two of its own steps, so a handler that waited for what
that thread holds, such as the lock of an event, would wait for ever.

Each start is the entry point in a process of its own, with a provider's
program that does not exist, so that no Claude Code is ever started. The
process sends itself the signal at one step of its main thread, counted from
where the server has started, and every step has a start of its own."""

import os
import signal
import subprocess
import sys

import pytest

from test_composition import SOURCE, environment

# usage: STEP [SIGNAL ...] SIGNAL
# The last signal comes at that step, a line, a call or a return, and those
# before it as the server has started, so that the steps of their handler are
# counted too. It prints how many steps the main thread had made when it took
# the stop up, and the signal that it says it was stopped by.
STEPS = """if True:
    import signal, sys
    from theophilus import composition

    at, *before, last = map(int, sys.argv[1:])
    steps = []

    def step(frame, event, value):
        steps.append((frame.f_code, frame.f_lineno))
        if len(steps) == at:
            signal.raise_signal(last)
        return step

    class Theophilus(composition.Theophilus):
        def start(self):
            super().start()
            sys._getframe(1).f_trace = step
            sys.settrace(step)
            for number in before:
                signal.raise_signal(number)

        def stopping(self, number):
            sys.settrace(None)
            main = sys._getframe(1)
            print(steps.index((main.f_code, main.f_lineno)), number)
            super().stopping(number)

    composition.Theophilus = Theophilus
    sys.exit(composition.main())"""


@pytest.mark.parametrize("signals", [
    [signal.SIGTERM], [signal.SIGTERM, signal.SIGINT]],
    ids=["one", "a second close behind"])
def test_a_signal_at_any_step_of_the_main_thread_stops_the_server(tmp_path,
                                                                  signals):
    given = {**os.environ, **environment(tmp_path), "PYTHONPATH": str(SOURCE),
             "THEOPHILUS_PROVIDER_COMMAND": str(tmp_path / "no-such-program")}
    stopped_by = set()
    at = made = 1
    while at <= made:
        done = subprocess.run(
            [sys.executable, "-c", STEPS, str(at),
             *(str(number.value) for number in signals)],
            env=given, capture_output=True, text=True, timeout=60)
        assert done.returncode == 0, done.stderr
        assert done.stderr.endswith("theophilus: stopped\n")
        made, number = map(int, done.stdout.split())
        stopped_by.add(number)
        at += 1
    assert stopped_by == {signals[0]}
