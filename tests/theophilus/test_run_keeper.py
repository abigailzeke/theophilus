"""The keeper of a run: what it ends and what it leaves, over the runner that
starts it, with small programs that stand in for Claude Code and for what
Claude Code starts (stand_in.py). Every process of a test names the test's
own folder, so a run is gone when no process does."""

import errno
import os
import signal
import subprocess
import time

import pytest

from log_support import eventually
from run_support import at_work, folder, gone, stand_in
from test_api_server_notices_high_descriptor import FLOOR, high
from test_composition import SOURCE
from theophilus.adapters.outbound import child_process, run_keeper
from theophilus.adapters.outbound.child_process import ChildProcessRunner


def started(folder, *role, input="", **given):
    """A run of a role of stand_in.py."""
    return ChildProcessRunner(stand_in(folder), **given).start(
        role, input, None)


# The groups that are never signalled.


@pytest.mark.parametrize("group", [0, 1, -1, 4242],
                         ids=["the caller's own", "1", "below 0",
                              "the server's"])
def test_no_signal_is_ever_sent_to_a_group_that_is_not_a_runs(monkeypatch,
                                                              group):
    sent = []
    monkeypatch.setattr(os, "killpg", lambda *given: sent.append(given))
    run_keeper._signal_group(group, signal.SIGTERM, server=4242)
    assert sent == []
    run_keeper._signal_group(4243, signal.SIGTERM, server=4242)
    assert sent == [(4243, signal.SIGTERM)]


@pytest.mark.parametrize("alone", [False, True],
                         ids=["in another's session", "in its own"])
def test_a_keeper_outside_a_session_of_its_own_starts_nothing(
        monkeypatch, alone):
    """Run here, and not as a keeper: whatever starts or signals a process
    is replaced."""
    did = []

    def starts(*given, **more):
        did.append("started")
        raise FileNotFoundError(errno.ENOENT, "not there")

    monkeypatch.setattr(subprocess, "Popen", starts)
    for name in ("kill", "killpg"):
        monkeypatch.setattr(os, name, lambda *given: did.append(given))
    monkeypatch.setattr(run_keeper, "_caught", lambda *numbers: None)
    monkeypatch.setattr(run_keeper, "_tell",
                        lambda report, number: did.append(number))
    monkeypatch.setattr(os, "getsid",
                        lambda _: os.getpid() if alone else os.getppid())
    given = ["3", "4", "10", "4242", "", ".", "claude"]
    if alone:
        run_keeper.main(given)
        assert did == ["started", errno.ENOENT]
    else:
        with pytest.raises(SystemExit) as refused:
            run_keeper.main(given)
        assert "in a session of its own" in str(refused.value)
        assert did == []


# Ending a run.


def test_what_a_program_that_exits_at_once_left_in_its_group_is_gone(folder):
    run = started(folder, "with_a_deaf_child")
    lines = run.output()
    assert next(lines) == "here"
    run.stop()
    assert list(lines) == []
    assert run.wait() == 128 + signal.SIGTERM
    assert gone(folder)


def test_every_descendant_of_a_program_that_does_not_exit_is_gone(folder):
    run = started(folder, "deaf_with_a_tree", grace=0.3)
    lines = run.output()
    assert [next(lines) for _ in range(3)] == ["here"] * 3
    run.stop()
    assert list(lines) == []
    assert run.wait() == 128 + signal.SIGKILL
    assert gone(folder)


def test_a_program_that_has_left_the_keepers_group_is_gone(folder):
    run = started(folder, "in_a_session_of_its_own", grace=0.3)
    lines = run.output()
    assert [next(lines) for _ in range(2)] == ["here"] * 2
    run.stop()
    assert list(lines) == []
    assert run.wait() == 128 + signal.SIGKILL
    assert gone(folder)


def test_nothing_of_a_run_is_left_once_its_server_is_killed(folder):
    server = subprocess.Popen(
        stand_in(folder, "server"), stdout=subprocess.PIPE, text=True,
        env={**os.environ, "PYTHONPATH": str(SOURCE)})
    with server:
        assert [server.stdout.readline() for _ in range(3)] == \
            ["here\n"] * 3
        server.send_signal(signal.SIGKILL)
        assert server.wait(10) == -signal.SIGKILL
    assert gone(folder, 5)


def test_a_program_dies_of_sigterm_and_has_no_descriptor_of_its_keepers(
        folder):
    run = started(folder, "tells_its_descriptors", grace=2)
    lines = run.output()
    assert next(lines) == "[]"
    run.stop()
    assert list(lines) == []
    assert run.wait() == 128 + signal.SIGTERM


@pytest.mark.parametrize("number", [
    signal.SIGTERM, signal.SIGINT, signal.SIGHUP], ids=lambda each: each.name)
def test_a_signal_to_the_keeper_alone_leaves_it_at_its_post(folder, number):
    run = started(folder, "stays")
    lines = run.output()
    assert next(lines) == "here"
    os.kill(run._keeper.pid, number)
    time.sleep(0.3)
    assert len(at_work(folder)) == 2
    run.stop()
    assert list(lines) == []
    assert run.wait() == 128 + signal.SIGTERM
    assert gone(folder)


# A keeper of which one step fails, once the program has started.
FAILING = """
import importlib.util, sys
spec = importlib.util.spec_from_file_location("run_keeper", {keeper!r})
keeper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(keeper)
def fails(*_):
    raise RuntimeError
keeper.{step} = fails
keeper.main(sys.argv[1:])
"""


@pytest.mark.parametrize("step", ["_let_go", "_ends_by_itself"])
def test_a_keeper_that_fails_ends_its_run_first(folder, monkeypatch, step):
    failing = folder / "failing_keeper.py"
    failing.write_text(FAILING.format(keeper=run_keeper.__file__, step=step))
    monkeypatch.setattr(child_process, "KEEPER", failing)
    run = started(folder, "with_a_deaf_child")
    assert run.wait() == 128 + signal.SIGTERM
    assert gone(folder)


def test_a_run_whose_keeper_is_killed_is_lost_and_not_ended(folder):
    run = started(folder, "stays")
    lines = run.output()
    assert next(lines) == "here"
    os.kill(run._keeper.pid, signal.SIGKILL)
    assert list(lines) == []
    for _ in range(2):
        with pytest.raises(ChildProcessError, match="^keeper_lost$"):
            run.wait()
    # A known limit: nobody is left to end it.
    run.stop()
    assert len(at_work(folder)) == 1


def test_a_second_stop_closes_nothing_that_is_somebody_elses(folder):
    run = started(folder, "stays")
    lifeline = run._lifeline.fileno()
    run.stop()
    # Its number is another file's by now.
    with open(os.devnull) as other:
        os.dup2(other.fileno(), lifeline)
    try:
        run.stop()
        assert run.wait() == 128 + signal.SIGTERM
        run.stop()
        os.fstat(lifeline)
    finally:
        os.close(lifeline)


# A program that ends by itself.


def test_a_program_that_ends_by_itself_leaves_its_children_alone(folder):
    run = started(folder, "ends_by_itself")
    assert list(run.output()) == []
    assert run.wait() == 3
    # The keeper has ended too, and the child is left, and stays.
    assert eventually(lambda: len(at_work(folder)) == 1)
    time.sleep(0.3)
    assert len(at_work(folder)) == 1


@pytest.mark.parametrize("child", ["quiet", "writes_on"])
def test_a_detached_child_that_holds_the_output_does_not_hold_the_reply(
        folder, child):
    began = time.monotonic()
    run = started(folder, "leaves_one_detached", child)
    lines = [line for line in run.output() if line.startswith("line ")]
    assert run.wait() == 0
    assert time.monotonic() - began < 4
    assert lines == [f"line {number}" for number in range(100)]


def test_every_line_written_before_the_end_is_given_after_it(folder):
    run = started(folder, "leaves_one_detached", "quiet")
    # The keeper and the program have ended, and the child is left.
    assert eventually(lambda: len(at_work(folder)) == 1)
    assert list(run.output()) == [f"line {number}" for number in range(100)]
    assert run.wait() == 0


def test_an_input_that_is_never_read_does_not_hold_the_end(folder):
    began = time.monotonic()
    run = started(folder, "leaves_one_detached", "quiet",
                  input="x" * 1_000_000)
    assert len(list(run.output())) == 100
    assert run.wait() == 0
    assert time.monotonic() - began < 4


# The start.


@pytest.mark.parametrize("missing, number", [
    ("program", errno.ENOENT), ("folder", errno.ENOENT),
    ("leave", errno.EACCES)])
def test_what_cannot_be_started_is_refused_with_the_errors_own_number(
        folder, missing, number):
    program, cwd = stand_in(folder, "stays"), str(folder)
    if missing == "program":
        program = (str(folder / "claude"),)
    elif missing == "folder":
        cwd = str(folder / "workspace")
    else:
        (folder / "claude").touch(0o600)
        program = (str(folder / "claude"),)
    with pytest.raises(OSError) as refused:
        ChildProcessRunner(program).start([], "", cwd)
    assert (refused.value.errno, refused.value.strerror) == \
        (number, os.strerror(number))
    assert gone(folder)


def test_a_run_whose_descriptors_are_over_1023_is_read_to_its_end(high,
                                                                  folder):
    run = started(folder, "leaves_one_detached", "quiet",
                  input="x" * 1_000_000)
    assert run._lifeline.fileno() > FLOOR and run._report.fileno() > FLOOR
    assert len(list(run.output())) == 100
    assert run.wait() == 0
