"""The keeper of one run: a small process that starts the provider's program
and ends it.

child_process.py starts one for each run, by this file's path, in a session
of its own, so that it leads its process group:

  python -I -S run_keeper.py LIFELINE REPORT GRACE SERVER LOCK FOLDER
                             PROGRAM [ARGUMENT ...]

  LIFELINE  the descriptor of a pipe's reading end, whose other end the
            server alone holds. It closes by the server's choice or by its
            death, whatever killed it, and the run is then ended
  REPORT    the descriptor of a pipe's writing end, which takes two bytes: 0
            once the program has started, or the number of the error that
            kept it from starting; then its exit code, once it has ended
  GRACE     the seconds the program has to exit after SIGTERM
  SERVER    the server's own process group, which is never signalled
  LOCK      a file that the keeper holds a shared lock on for its whole
            life, made when missing; empty for none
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
it. A program that has not exited is suspended first, and the group of each
of its descendants killed, since a signal to its own group reaches none that
is in another; and it is killed itself, wherever it has gone. A process that
has detached itself from the program's tree is out of reach.

It is a program of the standard library alone, and does nothing when it is
imported. Outside a session of its own it starts nothing, and says why:
the group that it ends would be somebody else's."""

import contextlib
import fcntl
import os
import select
import signal
import subprocess
import sys

# Every process, with its parent and its process group. Each column has an
# -o of its own, since ps takes what follows an = for that column's header,
# a comma among it (POSIX, ps). The = gives the column no header.
PS = ("/bin/ps", "-A", "-o", "pid=", "-o", "ppid=", "-o", "pgid=")


def main(arguments: list[str]) -> None:
    """Keep the run that arguments describe, as the module's docstring
    gives them."""
    if os.getsid(0) != os.getpid():
        sys.exit("run_keeper.py was not started: it ends its whole process "
                 "group, so it is only ever started in a session of its own")
    lifeline, report, grace, server, lock, folder, *command = arguments
    lifeline, report, server = int(lifeline), int(report), int(server)
    grace = float(grace)
    woken = _caught(signal.SIGTERM, signal.SIGINT, signal.SIGHUP,
                    signal.SIGCHLD)
    try:
        if lock:
            # Never closed: the lock is held until the keeper has ended.
            fcntl.flock(os.open(lock, os.O_RDWR | os.O_CREAT, 0o600),
                        fcntl.LOCK_SH)
        program = subprocess.Popen(command, cwd=folder)
    except OSError as error:
        _tell(report, error.errno)
        return
    by_itself = False
    try:
        _tell(report, 0)
        _let_go()
        by_itself = _ends_by_itself(program, lifeline, woken)
    finally:
        if not by_itself:
            _end(program, grace, server, report)
    _tell(report, _exit_code(program.returncode))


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


def _tell(report: int, number: int) -> None:
    """Give the server one number, if there is still a server."""
    with contextlib.suppress(BrokenPipeError):
        os.write(report, bytes([number]))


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


def _ends_by_itself(program: subprocess.Popen, lifeline: int,
                    woken: int) -> bool:
    """Wait for program to end or for the lifeline to close, and return
    whether it ended first."""
    watched = select.poll()
    watched.register(lifeline, select.POLLIN)
    watched.register(woken, select.POLLIN)
    while program.poll() is None:
        if lifeline in dict(watched.poll()):
            return False
        os.read(woken, 512)
    return True


def _end(program: subprocess.Popen, grace: float, server: int,
         report: int) -> None:
    """End the run, the keeper with it."""
    own = os.getpgrp()
    try:
        _signal_group(own, signal.SIGTERM, server)
        try:
            code = program.wait(grace)
        except subprocess.TimeoutExpired:
            program.send_signal(signal.SIGSTOP)
            for group in _groups_below(program.pid) - {own}:
                _signal_group(group, signal.SIGKILL, server)
            code = -signal.SIGKILL
        _tell(report, _exit_code(code))
    finally:
        # The program too, which may have left the group.
        program.kill()
        _signal_group(own, signal.SIGKILL, server)


def _groups_below(ancestor: int) -> set[int]:
    """The process group of every descendant of the process ancestor."""
    children: dict[int, list[tuple[int, int]]] = {}
    listed = subprocess.run(PS, stdout=subprocess.PIPE, check=True).stdout
    for line in listed.splitlines():
        process, parent, group = map(int, line.split())
        children.setdefault(parent, []).append((process, group))
    groups, parents = set(), [ancestor]
    while parents:
        for process, group in children.get(parents.pop(), ()):
            groups.add(group)
            parents.append(process)
    return groups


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
