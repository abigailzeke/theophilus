"""The keeper of a run: what it ends and what it leaves, over the runner that
starts it, with small programs that stand in for Claude Code and for what
Claude Code starts (stand_in.py). Every process of a test names the test's
own folder, so a run is gone when no process does."""

import errno
import os
import signal
import subprocess
import threading
import time
from types import SimpleNamespace

import pytest

from log_support import eventually
from run_support import at_work, folder, gone, held_whole, stand_in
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
    given = ["3", "4", "3", "10", "4242", "", ".", "claude"]
    if alone:
        run_keeper.main(given)
        assert did == ["started", errno.ENOENT]
    else:
        with pytest.raises(SystemExit) as refused:
            run_keeper.main(given)
        assert "in a session of its own" in str(refused.value)
        assert did == []


class Hung:
    """A program that has not exited in its time, as Popen has it, and what
    the keeper that ends it did: each signal, by what it went to, and what
    it told the server. No signal is sent: os.kill and os.killpg are
    replaced. ps gives each of listings in turn, and the last again: its
    output, or what running it raises. Each takes takes seconds, on a clock
    of the test's own. With exits, it exits just as its time has run
    out."""

    PID = 500
    SERVER = 4242

    def __init__(self, monkeypatch, *listings, exits=False, takes=0):
        self.did = []
        self.exits = exits
        self.listed = 0
        self.seconds = 0
        self.pid, self.returncode = self.PID, None
        self.own = os.getpgrp()

        def lists(command, timeout, **given):
            assert command == run_keeper.PS
            listing = listings[min(self.listed, len(listings) - 1)]
            self.listed += 1
            self.seconds += min(takes, timeout)
            if takes > timeout:
                raise subprocess.TimeoutExpired(command, timeout)
            if isinstance(listing, Exception):
                raise listing
            return subprocess.CompletedProcess(command, 0, listing)

        monkeypatch.setattr(subprocess, "run", lists)
        monkeypatch.setattr(run_keeper, "time",
                            SimpleNamespace(monotonic=lambda: self.seconds))
        monkeypatch.setattr(os, "kill", lambda process, number:
                            self.did.append((process, number)))
        monkeypatch.setattr(os, "killpg", lambda group, number:
                            self.did.append((-group, number)))
        report, told = os.pipe()
        run_keeper._end(self, None, 0, self.SERVER, told)
        os.close(told)
        self.told = os.read(report, 16)
        os.close(report)

    def wait(self, seconds):
        raise subprocess.TimeoutExpired("claude", seconds)

    def send_signal(self, number):
        # Popen looks first, and sends nothing to a program that has exited.
        if self.exits:
            self.returncode = -signal.SIGTERM
        else:
            os.kill(self.pid, number)

    def kill(self):
        self.send_signal(signal.SIGKILL)

    def killed(self):
        """What was sent SIGKILL, in order, a group below 0, but for the
        program and the keeper's own group, which always are, last."""
        killed = [to for to, number in self.did if number == signal.SIGKILL]
        assert killed[-2:] == [self.PID, -self.own]
        return killed[:-2]


# When what ps lists began, as ps writes it, and a second later.
BEGAN, LATER = "Fri Dec 25 12:20:13 2026", "Fri Dec 25 12:20:14 2026"

# What ps lists of a run: the keeper, the program in its group, and a shell
# command in a group of its own.
OWN = os.getpgrp()
LISTED = (f"  400     1 {OWN} {BEGAN}    \n  500   400 {OWN} {BEGAN}    \n"
          f" 7001   500  7001 {BEGAN}    \n").encode()


def test_a_whole_listing_is_told_as_one(monkeypatch):
    hung = Hung(monkeypatch, LISTED)
    assert hung.killed() == [-7001]
    assert hung.told == bytes([128 + signal.SIGKILL])


def test_a_program_that_exits_at_the_last_moment_is_not_looked_below(
        monkeypatch):
    # Its process's ID may be another's by then.
    hung = Hung(monkeypatch, LISTED, exits=True)
    assert hung.listed == 0
    assert hung.did == [(-hung.own, signal.SIGTERM),
                        (-hung.own, signal.SIGKILL)]
    assert hung.told == bytes([128 + signal.SIGTERM])


@pytest.mark.parametrize("listing", [
    LISTED[:-8], LISTED[:-1], b"", b"\n",
    LISTED.replace(f" 7001 {BEGAN}".encode(), b" 7001"),
    b"  PID  PPID  PGID STARTED\n" + LISTED,
    LISTED.replace(b"  500 ", b"  501 "),
    subprocess.CalledProcessError(1, "ps"),
    subprocess.TimeoutExpired("ps", 2), FileNotFoundError("ps")],
    ids=["cut in a start", "with no last line end", "empty", "a line end",
         "short of a column", "with a header", "without the program",
         "failed", "too slow", "no ps"])
def test_a_listing_that_cannot_be_trusted_ends_the_keepers_group_and_is_told(
        monkeypatch, listing):
    hung = Hung(monkeypatch, listing)
    assert hung.killed() == []
    assert hung.told == bytes([128 + signal.SIGKILL, 1])


def rows(*listed):
    """A listing of rows, each a process, its parent, its group and, where
    it is not BEGAN, when it began."""
    return "".join(f"{process} {parent} {group} {(*began, BEGAN)[0]}\n"
                   for process, parent, group, *began in listed).encode()


KEPT = (400, 1, OWN), (500, 400, OWN)


def test_what_is_started_while_a_listing_is_read_is_found_by_the_next(
        monkeypatch):
    first = rows(*KEPT, (600, 500, 600))
    second = rows(*KEPT, (600, 500, 600), (700, 600, 700), (601, 500, OWN))
    hung = Hung(monkeypatch, first, second)
    # Each is suspended before the next listing, and none is killed before
    # the last, which found nothing new.
    assert hung.listed == 3
    assert [each for each in hung.did if each[1] == signal.SIGSTOP] == [
        (500, signal.SIGSTOP), (600, signal.SIGSTOP),
        *sorted([(601, signal.SIGSTOP), (700, signal.SIGSTOP)])]
    # A group below another first: the system wakes a suspended group whose
    # last parent has ended.
    assert hung.killed() == [-700, -600]
    assert hung.told == bytes([128 + signal.SIGKILL])


def test_what_lost_its_parent_between_two_listings_is_killed_with_the_rest(
        monkeypatch):
    # 600 has ended, so nothing leads to 700 from the program any more.
    hung = Hung(monkeypatch,
                rows(*KEPT, (600, 500, 600), (700, 600, 700)),
                rows(*KEPT, (700, 1, 700), (800, 700, 800)))
    assert hung.killed() == [-800, -700]
    assert (700, signal.SIGCONT) not in hung.did
    assert hung.told == bytes([128 + signal.SIGKILL])


STRANGER = (600, 900, 600, LATER)


def test_an_id_that_was_used_again_is_let_go_on_and_told_while_it_is_listed(
        monkeypatch):
    # 600 had ended, and is a stranger's by the second listing.
    hung = Hung(monkeypatch, rows(*KEPT, (600, 500, 600), (700, 500, 700)),
                rows(*KEPT, STRANGER, (700, 500, 700)))
    assert hung.killed() == [-700]
    assert [number for to, number in hung.did if to == 600] == \
        [signal.SIGSTOP, signal.SIGCONT]
    # It may be the run's own after all, with a start that ps gives anew.
    assert hung.told == bytes([128 + signal.SIGKILL, 1])


def test_a_stranger_that_the_last_listing_does_not_hold_is_not_told(
        monkeypatch):
    more = (700, 500, 700)
    hung = Hung(monkeypatch, rows(*KEPT, (600, 500, 600)),
                rows(*KEPT, STRANGER, more), rows(*KEPT, more))
    assert hung.killed() == [-700]
    assert hung.told == bytes([128 + signal.SIGKILL])


def test_an_id_that_the_run_itself_used_again_is_suspended_anew(monkeypatch):
    hung = Hung(monkeypatch, rows(*KEPT, (600, 500, 600)),
                rows(*KEPT, (600, 500, 600, LATER)))
    assert [number for to, number in hung.did if to == 600] == \
        [signal.SIGSTOP, signal.SIGSTOP]
    assert hung.killed() == [-600]
    assert hung.told == bytes([128 + signal.SIGKILL])


def test_the_listings_have_an_end_and_what_they_found_is_killed(monkeypatch):
    # Each finds one more: whatever starts them is never suspended.
    listings = [rows(*KEPT, *((process, 500, process)
                              for process in range(600, 601 + count)))
                for count in range(50)]
    hung = Hung(monkeypatch, *listings)
    assert hung.listed == run_keeper.LISTINGS
    assert sorted(hung.killed(), reverse=True) == \
        [-process for process in range(600, 600 + run_keeper.LISTINGS)]
    assert hung.told == bytes([128 + signal.SIGKILL, 1])


def test_all_the_listings_together_have_three_seconds(monkeypatch):
    # The third is given what is left of the three, and not two.
    listings = [rows(*KEPT, *((process, 500, process)
                              for process in range(600, 601 + count)))
                for count in range(50)]
    hung = Hung(monkeypatch, *listings, takes=1.25)
    assert (hung.listed, hung.seconds) == (3, 3)
    assert sorted(hung.killed()) == [-601, -600]
    assert hung.told == bytes([128 + signal.SIGKILL, 1])


def test_a_later_listing_that_fails_leaves_nothing_suspended(monkeypatch):
    hung = Hung(monkeypatch, rows(*KEPT, (600, 500, 600)), b"")
    assert hung.killed() == [-600]
    assert hung.told == bytes([128 + signal.SIGKILL, 1])


@pytest.mark.parametrize("process", [0, 1, -1])
def test_no_signal_is_ever_sent_to_a_process_that_is_not_a_runs(monkeypatch,
                                                                process):
    sent = []
    monkeypatch.setattr(os, "kill", lambda *given: sent.append(given))
    run_keeper._signal_process(process, signal.SIGSTOP)
    assert sent == []


@pytest.mark.parametrize("gone", [ProcessLookupError, PermissionError],
                         ids=["as Linux says it", "as macOS may"])
def test_a_process_or_a_group_that_is_gone_is_passed_over(monkeypatch, gone):
    sent = []

    def sends(*given):
        sent.append(given)
        raise gone

    for name in ("kill", "killpg"):
        monkeypatch.setattr(os, name, sends)
    run_keeper._signal_process(500, signal.SIGSTOP)
    run_keeper._signal_group(600, signal.SIGKILL, server=4242)
    assert sent == [(500, signal.SIGSTOP), (600, signal.SIGKILL)]


# Ending a run.


def noting(folder, *ignored, **given):
    """A run of the program that notes its signals, once it and its child
    can."""
    run = started(folder, "notes", "program", *ignored, **given)
    lines = run.output()
    assert [next(lines) for _ in range(2)] == ["here"] * 2
    return run


def noted(folder):
    return sorted((folder / "noted").read_text().splitlines())


@pytest.mark.parametrize("gently, ignored, signals", [
    (True, [], ["program SIGINT"]),
    (False, [], ["child SIGTERM", "program SIGTERM"]),
    (True, ["SIGINT"], ["child SIGTERM", "program SIGINT",
                        "program SIGTERM"])],
    ids=["gently", "by the close alone", "gently, and it ignores SIGINT"])
def test_a_gentle_end_is_sigint_to_the_program_alone_and_then_the_close(
        folder, gently, ignored, signals):
    run = noting(folder, *ignored, interrupt=1)
    run.stop(gently)
    assert run.wait() == 0
    assert noted(folder) == signals
    assert gone(folder)


def test_a_program_that_ignores_both_signals_is_gone_within_the_one_budget(
        folder):
    run = noting(folder, "SIGINT", "SIGTERM", interrupt=1, grace=1.5)
    began = time.monotonic()
    run.stop(True)
    assert run.wait() == 128 + signal.SIGKILL
    # Not the second after SIGINT and then the whole of the other.
    assert 1.4 < time.monotonic() - began < 2.4
    assert noted(folder) == ["child SIGTERM", "program SIGINT",
                             "program SIGTERM"]
    assert gone(folder)


@pytest.mark.parametrize("first, signals", [
    (True, ["program SIGINT"]),
    (False, ["child SIGTERM", "program SIGTERM"])],
    ids=["gently first", "the close first"])
def test_of_two_ends_of_a_run_the_first_decides(folder, first, signals):
    run = noting(folder, interrupt=1)
    run.stop(first)
    run.stop(not first)
    assert run.wait() == 0
    assert noted(folder) == signals


def test_the_byte_and_the_close_are_one_act(folder):
    """Two threads end one run: the second closes nothing while the first
    still writes, since its byte would go to whatever had the lifeline's
    number next."""
    run = started(folder, "stays")
    lifeline, did, writing = run._lifeline, [], threading.Event()

    class Slow:
        closed = False

        def write(self, data):
            writing.set()
            time.sleep(0.3)
            did.append(data)

        def close(self):
            self.closed = True
            did.append("closed")

    run._lifeline = Slow()
    first = threading.Thread(target=run.stop, args=(True,))
    first.start()
    assert writing.wait(5)
    run.stop()
    first.join(5)
    assert did[1] == "closed" and len(did[0]) == 1
    lifeline.close()
    assert run.wait() == 128 + signal.SIGTERM


def test_a_run_whose_keeper_is_gone_is_ended_gently_with_no_error(folder):
    run = started(folder, "stays")
    os.kill(run._keeper.pid, signal.SIGKILL)
    run._keeper.wait()
    run.stop(True)
    with pytest.raises(ChildProcessError, match="^keeper_lost$"):
        run.wait()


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


@pytest.mark.parametrize("role", [
    "starts_groups", "with_a_child_that_starts_groups",
    "with_a_group_that_starts_groups"])
def test_what_goes_on_starting_groups_as_it_is_ended_leaves_none(folder,
                                                                 role):
    run = started(folder, role, grace=0.3)
    lines = run.output()
    assert next(lines) == "here"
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


# A keeper that is changed, and one of which one step fails, once the program
# has started.
CHANGED = """
import importlib.util, sys
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("run_keeper", {keeper!r})
keeper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(keeper)
{change}
keeper.main(sys.argv[1:])
"""
FAILING = CHANGED.replace("{change}", """def fails(*_, **given):
    raise {error}
keeper.{step} = fails""")


@pytest.mark.parametrize("step", ["_let_go", "_asked"])
def test_a_keeper_that_fails_ends_its_run_first(folder, monkeypatch, step):
    failing = folder / "failing_keeper.py"
    failing.write_text(FAILING.format(keeper=run_keeper.__file__, step=step,
                                      error="RuntimeError"))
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
    # A known limit: nobody is left to end it, and the server signals no run.
    run.stop()
    assert len(at_work(folder)) == 1


def test_the_server_is_told_that_not_all_of_a_run_could_be_listed(
        folder, monkeypatch):
    unlisted = folder / "unlisted_keeper.py"
    unlisted.write_text(FAILING.format(keeper=run_keeper.__file__,
                                       step="subprocess.run",
                                       error="OSError"))
    monkeypatch.setattr(child_process, "KEEPER", unlisted)
    run = started(folder, "deaf_with_a_tree", grace=0.3)
    lines = run.output()
    assert [next(lines) for _ in range(3)] == ["here"] * 3
    run.stop()
    assert list(lines) == []
    with pytest.raises(ChildProcessError, match="^not_listed$"):
        run.wait()
    # The two in groups of their own are left, and no other.
    assert eventually(lambda: len(at_work(folder)) == 2)


def test_a_listing_that_hangs_is_given_up_after_two_seconds(folder,
                                                           monkeypatch):
    hanging = folder / "hanging_keeper.py"
    hanging.write_text(CHANGED.format(
        keeper=run_keeper.__file__,
        change=f"keeper.PS = {stand_in(folder, 'deaf')}"))
    monkeypatch.setattr(child_process, "KEEPER", hanging)
    run = started(folder, "deaf_with_a_tree", grace=0.3)
    lines = run.output()
    assert [next(lines) for _ in range(3)] == ["here"] * 3
    began = time.monotonic()
    run.stop()
    with pytest.raises(ChildProcessError, match="^not_listed$"):
        run.wait()
    assert 2.2 < time.monotonic() - began < 3.2
    # The listing is gone, and the two in groups of their own are left.
    assert eventually(lambda: len(at_work(folder)) == 2)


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


def test_an_output_that_the_program_closes_is_held_open_by_nobody(folder):
    began = time.monotonic()
    run = started(folder, "lets_go_of_its_output")
    assert list(run.output()) == ["here"]
    assert time.monotonic() - began < 3
    # The program has not ended, nor its keeper.
    assert len(at_work(folder)) == 2
    assert run.wait() == 0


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


def test_a_run_whose_lock_somebody_holds_whole_is_refused_as_busy(folder):
    lock = folder / "runs.lock"
    with held_whole(lock):
        with pytest.raises(OSError) as refused:
            started(folder, "stays", lock=lock)
    # Not flock's own number, which a system out of processes gives too.
    assert refused.value.errno == errno.EBUSY
    assert gone(folder)


def test_a_run_whose_descriptors_are_over_1023_is_read_to_its_end(high,
                                                                  folder):
    run = started(folder, "leaves_one_detached", "quiet",
                  input="x" * 1_000_000)
    assert run._lifeline.fileno() > FLOOR and run._report.fileno() > FLOOR
    assert len(list(run.output())) == 100
    assert run.wait() == 0
