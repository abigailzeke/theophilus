"""The keeper of one run: a small process that starts the provider's program
and ends it.

child_process.py starts one for each run, by this file's path, in a session
of its own, so that it leads its process group:

  python -I -S run_keeper.py LIFELINE REPORT INTERRUPT GRACE SERVER LOCK
                             FOLDER PROGRAM [ARGUMENT ...]

  LIFELINE  the descriptor of a pipe's reading end, whose other end the
            server alone holds. It closes by the server's choice or by its
            death, whatever killed it, and the run is then ended. One byte
            before it closes has the run ended gently
  REPORT    the descriptor of a pipe's writing end, which takes a few bytes: 0
            once the program has started, or the number of the error that
            kept it from starting; then its exit code, once it has ended;
            and then UNLISTED, where not all that it had started could be
            listed, so that some of it may be left
  INTERRUPT the seconds of GRACE that the program has to exit after
            SIGINT, where the run is ended gently
  GRACE     the seconds the program has to exit once its run is ended,
            whatever it was sent
  SERVER    the server's own process group, which is never signalled
  LOCK      a file that the keeper holds a shared lock on for its whole
            life, made when missing; empty for none. Where somebody else
            holds it whole, the program is not started, and the error is
            EBUSY
  FOLDER    the program's working directory

The program has the keeper's process group, its environment, and its input,
output and standard error, which the keeper lets go of once the program has
started. It has neither pipe, nor the lock.

The keeper stays until the run has ended. SIGTERM, SIGINT and SIGHUP do not
end it, whether they come to it alone or to the whole group, and where it
fails itself, it ends the run first. A program that ends by itself has
nothing ended after it.

A run is ended so: SIGTERM to the group, and GRACE seconds at most for the
program to exit; then SIGKILL to what is left of the group, the keeper with
it. One that is ended gently has SIGINT first, to the program alone, which
Claude Code answers by keeping what it was writing, and SIGTERM only where
it has not exited INTERRUPT seconds later.

A program that has not exited in GRACE seconds is suspended first, with
every process below it, listed by ps, and the group of each is killed, since
a signal to its own group reaches none that is in another; and it is killed
itself, wherever it has gone. All the listings together have LISTED_IN_ALL
seconds, so a run is over that long after GRACE at the latest. A process
that has detached itself from the program's tree is out of reach, unless a
listing found it there before.

It is a program of the standard library alone, and does nothing when it is
imported. Outside a session of its own it starts nothing, and says why:
the group that it ends would be somebody else's."""

import contextlib
import errno
import fcntl
import os
import select
import signal
import subprocess
import sys
import time
from typing import NamedTuple

# Every process, with its parent, its process group and when it started.
# Each column has an -o of its own, since ps takes what follows an = for
# that column's header, a comma among it (POSIX, ps). The = gives the column
# no header. lstart is not in POSIX, and macOS and Linux both have it: whole
# seconds, in words with spaces between them that follow the locale, so it
# comes last and is only ever compared with another of the same keeper's.
PS = ("/bin/ps", "-A", "-o", "pid=", "-o", "ppid=", "-o", "pgid=",
      "-o", "lstart=")

# Seconds a listing may take before it counts as failed, how many may be
# made of one run, and the seconds that all of them have together.
LISTED_WITHIN = 2
LISTINGS = 10
LISTED_IN_ALL = 3

# What the report ends with where not all of a run could be listed.
UNLISTED = 1


class Listed(NamedTuple):
    """A process as a listing has it. With its ID, when it started says
    which process it is, since an ID is used again."""
    parent: int
    group: int
    started: bytes


def main(arguments: list[str]) -> None:
    """Keep the run that arguments describe, as the module's docstring
    gives them."""
    if os.getsid(0) != os.getpid():
        sys.exit("run_keeper.py was not started: it ends its whole process "
                 "group, so it is only ever started in a session of its own")
    lifeline, report, interrupt, grace, server, lock, folder, *command = \
        arguments
    lifeline, report, server = int(lifeline), int(report), int(server)
    interrupt, grace = float(interrupt), float(grace)
    woken = _caught(signal.SIGTERM, signal.SIGINT, signal.SIGHUP,
                    signal.SIGCHLD)
    try:
        if lock:
            _hold(lock)
        program = subprocess.Popen(command, cwd=folder)
    except OSError as error:
        _tell(report, error.errno)
        return
    # A keeper that fails ends its run as the lifeline's closing does.
    asked: bytes | None = b""
    try:
        _tell(report, 0)
        _let_go()
        asked = _asked(program, lifeline, woken)
    finally:
        if asked is not None:
            _end(program, interrupt if asked else None, grace, server,
                 report)
    _tell(report, _exit_code(program.returncode))


def _hold(lock: str) -> None:
    """Hold a shared lock on the file lock until the keeper has ended.

    Waits for nobody. Where somebody holds it whole, raises OSError with
    EBUSY, and not with flock's own number, which is also a system's that
    can start no more processes."""
    # Never closed, since that would let go of the lock.
    descriptor = os.open(lock, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_SH | fcntl.LOCK_NB)
    except BlockingIOError:
        raise OSError(errno.EBUSY, os.strerror(errno.EBUSY)) from None


def _caught(*numbers: int) -> int:
    """Catch each signal, and return a descriptor that can be read once one
    has come.

    A signal that is caught has its default again in a program that is
    started, where one that is ignored stays ignored in it."""
    woken, wake = os.pipe()
    os.set_blocking(wake, False)
    signal.set_wakeup_fd(wake)
    for number in numbers:
        signal.signal(number, lambda *_: None)
    return woken


def _tell(report: int, *numbers: int) -> None:
    """Give the server each number, if there is still a server."""
    with contextlib.suppress(BrokenPipeError):
        os.write(report, bytes(numbers))


def _let_go() -> None:
    """Leave the run's input, output and standard error to the program."""
    nothing = os.open(os.devnull, os.O_RDWR)
    for descriptor in (0, 1, 2):
        os.dup2(nothing, descriptor)
    os.close(nothing)


def _exit_code(code: int) -> int:
    """The exit code of a program, 128 and the signal's number where a
    signal ended it."""
    return 128 - code if code < 0 else code


def _asked(program: subprocess.Popen, lifeline: int,
           woken: int) -> bytes | None:
    """Wait for program to end, or for the server to have its run ended.

    Returns None where the program ended first, and else what the lifeline
    gives, read once: a byte for a gentle end, or nothing once it has
    closed. A pipe gives what was written to it before it tells that it was
    closed."""
    watched = select.poll()
    watched.register(lifeline, select.POLLIN)
    watched.register(woken, select.POLLIN)
    while program.poll() is None:
        if lifeline in dict(watched.poll()):
            return os.read(lifeline, 1)
        os.read(woken, 512)
    return None


def _end(program: subprocess.Popen, interrupt: float | None, grace: float,
         server: int, report: int) -> None:
    """End the run, the keeper with it: gently, where interrupt is the
    seconds of grace that the program has after SIGINT, and not None."""
    own = os.getpgrp()
    ends = time.monotonic() + grace
    try:
        if interrupt is not None:
            # Sends nothing to a program that has exited meanwhile.
            program.send_signal(signal.SIGINT)
            _exits(program, min(interrupt, grace))
        if program.returncode is None:
            _signal_group(own, signal.SIGTERM, server)
            _exits(program, max(0, ends - time.monotonic()))
        # Sends nothing to a program that has exited after all.
        program.send_signal(signal.SIGSTOP)
        if program.returncode is not None:
            _tell(report, _exit_code(program.returncode))
            return
        tree, whole = _suspended(program.pid)
        # The lowest first, since the system wakes a suspended group whose
        # last parent in its session has ended (POSIX, _exit).
        for group in dict.fromkeys(reversed(tree.values())):
            if group != own:
                _signal_group(group, signal.SIGKILL, server)
        _tell(report, _exit_code(-signal.SIGKILL),
              *(() if whole else (UNLISTED,)))
    finally:
        # The program too, which may have left the group.
        program.kill()
        _signal_group(own, signal.SIGKILL, server)


def _exits(program: subprocess.Popen, seconds: float) -> None:
    """Wait at most seconds for program to exit. Its returncode says whether
    it has."""
    with contextlib.suppress(subprocess.TimeoutExpired):
        program.wait(seconds)


def _suspended(program: int) -> tuple[dict[int, int], bool]:
    """Suspend every process below program, which is suspended already, and
    return its tree, each with its process group, and whether that is all of
    it.

    What starts others may do so while it is listed. So each process found is
    suspended and the listing made again, until one finds nothing new: a
    suspended process starts none and does not end, so that listing holds
    until the tree is killed. One that an earlier listing found and that is
    no longer below program, since its parent has ended, is still of the tree
    where it started when that one did, with what is below it. Any other that
    has its ID is let go on, and the tree is not told as whole while it is
    listed: it is a stranger's, or the same with a start that ps gives
    anew."""
    tree: dict[int, int] = {}
    found: dict[int, bytes] = {}
    let_go: set[int] = set()
    ends = time.monotonic() + LISTED_IN_ALL
    for _ in range(LISTINGS):
        left = ends - time.monotonic()
        if left <= 0:
            break
        try:
            listed = _listed(program, min(LISTED_WITHIN, left))
        except (OSError, subprocess.SubprocessError, ValueError):
            break
        kept = [program, *(
            process for process, started in found.items()
            if process in listed and listed[process].started == started)]
        # One that has its parent among them is found below it.
        tree = _below(listed, [process for process in kept
                               if listed[process].parent not in kept])
        for process in (found.keys() - tree.keys()) & listed.keys():
            _signal_process(process, signal.SIGCONT)
            let_go.add(process)
        new = [process for process in tree if process != program and
               found.get(process) != listed[process].started]
        if not new:
            return tree, not let_go & listed.keys()
        for process in new:
            _signal_process(process, signal.SIGSTOP)
        found = {process: listed[process].started for process in tree
                 if process != program}
    return tree, False


def _listed(program: int, within: float) -> dict[int, Listed]:
    """Every process there is, by its ID, as ps lists them now, within that
    many seconds.

    Raises OSError or SubprocessError where the listing fails, and
    ValueError for one that cannot be trusted: one with a line that is not
    three whole numbers and a start; one whose last line has no end, since a
    line cut short is another's; and one without program, which is there."""
    listing = subprocess.run(PS, stdout=subprocess.PIPE, check=True,
                             timeout=within).stdout
    if not listing.endswith(b"\n"):
        raise ValueError("the listing is cut short")
    listed = {}
    for line in listing.splitlines():
        process, parent, group, started = line.split(None, 3)
        listed[int(process)] = Listed(int(parent), int(group),
                                      started.strip())
    if program not in listed:
        raise ValueError("the listing is not whole")
    return listed


def _below(listed: dict[int, Listed], roots: list[int]) -> dict[int, int]:
    """Each root and every process below it, each after its parent, with its
    process group."""
    children: dict[int, list[int]] = {}
    for process, each in listed.items():
        children.setdefault(each.parent, []).append(process)
    tree, waiting = {}, roots
    while waiting:
        process = waiting.pop()
        tree[process] = listed[process].group
        waiting += children.get(process, ())
    return tree


def _signal_process(process: int, number: int) -> None:
    """Send a signal to one process of the run: never to 1, or to a number
    below it, which stands for a group or for every process there is. One
    that is gone already is passed over."""
    if process <= 1:
        return
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.kill(process, number)


def _signal_group(group: int, number: int, server: int) -> None:
    """Send a signal to a process group of the run.

    Never to 0, which is the caller's own group whichever that is, to 1, or
    to the server's. A group that is gone already is passed over: macOS may
    answer EPERM for one where Linux answers ESRCH."""
    if group <= 1 or group == server:
        return
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(group, number)


if __name__ == "__main__":
    main(sys.argv[1:])
