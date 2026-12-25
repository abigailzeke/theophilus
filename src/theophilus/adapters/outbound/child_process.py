"""The runner that starts the provider's program as a child process, and
ends it.

It is the Runner of claude_code.py, which says what a run is asked for.
Each run is started under a keeper of its own (run_keeper.py), a small
process that starts the program and holds the reading end of a pipe, the
lifeline, whose other end is held here. Ending a run, for whatever reason,
is closing that end, and the keeper does the rest: nothing here signals a
run. One byte written before it closes has the keeper end the run gently.
The system closes the end too when this process dies, whatever killed it,
so a server that dies leaves no run behind it.

The keeper tells, by another pipe, that the program has started, or why it
could not be, and its exit code once it has ended. From then on nobody
else who still holds the run's input, output or standard error is waited
for: a process that the program left behind can hold all three. What the
program wrote before its end is read all the same.

A keeper that is itself killed by SIGKILL ends nothing: its program goes on,
and nobody can say how the run ended, so the run is told as lost."""

import contextlib
import fcntl
import io
import os
import select
import subprocess
import sys
import termios
import threading
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path

KEEPER = Path(__file__).with_name("run_keeper.py")

# Seconds a program has to exit once it is told to, before it is killed.
# Claude Code ends the shell commands it runs in that time, which are in
# process groups of their own. Of these, how many it has after SIGINT, where
# its run is ended gently, before SIGTERM: five times what Claude Code took,
# 0.52 to 0.56 s.
GRACE = 10
INTERRUPT = 3

# What is written to a lifeline to have its run ended gently: one byte,
# whichever it is.
GENTLY = b"\1"

# Why something of a run may be at work still: its keeper ended without
# telling of its end, or not all that a program which had to be killed had
# started could be listed.
KEEPER_LOST = "keeper_lost"
NOT_LISTED = "not_listed"

# The most read of a pipe at once: what a pipe holds on either system.
PIPE_HOLDS = 65536


class ChildProcessRunner:
    """The Runner that starts the program as a child process, under a keeper
    of its own.

    program is the command the arguments follow, and env the environment,
    or this process's own when None. lock is a file that each run's keeper
    holds a shared lock on until the run has ended, so that whoever takes it
    whole knows that no run is left; None is for no lock. While somebody
    holds it whole no run starts, and start raises OSError with EBUSY. grace
    is how many seconds the program has to exit once it is told to, and
    interrupt how many of them it has after SIGINT."""

    def __init__(self, program: Sequence[str] = ("claude",),
                 env: Mapping[str, str] | None = None, *,
                 lock: Path | None = None, grace: float = GRACE,
                 interrupt: float = INTERRUPT) -> None:
        self.program = tuple(program)
        self.env = dict(env) if env is not None else None
        self.lock = lock
        self.grace = grace
        self.interrupt = interrupt

    def start(self, args: Sequence[str], input: str,
              cwd: str | None) -> "_ChildRun":
        held, lifeline = _pipe()
        report, told = _pipe()
        # The keeper has its own copy of the two ends that are its.
        with held, told:
            try:
                keeper = subprocess.Popen(
                    [sys.executable, "-I", "-S", KEEPER,
                     str(held.fileno()), str(told.fileno()),
                     str(self.interrupt), str(self.grace),
                     str(os.getpgrp()),
                     "" if self.lock is None else self.lock,
                     os.curdir if cwd is None else cwd,
                     *self.program, *args], bufsize=0,
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE, env=self.env,
                    pass_fds=(held.fileno(), told.fileno()),
                    start_new_session=True)
            except BaseException:
                lifeline.close()
                report.close()
                raise
        started = report.read(1)
        if started == b"\0":
            return _ChildRun(keeper, lifeline, report, input)
        with keeper, lifeline, report:
            if not started:
                raise OSError("its keeper ended before it could start it")
            raise OSError(started[0], os.strerror(started[0]))


class _ChildRun:
    """One run, by its keeper.

    lifeline is the end of the pipe that ends the run as it closes, and is
    written to and closed in stop alone, under a lock of its own, so that
    the first of two that end the run at once decides how. report
    can be read once the program has ended, whether the keeper gave its exit
    code or died: whatever reads or writes another pipe of the run watches
    it for that, and wait alone reads it, last."""

    def __init__(self, keeper: subprocess.Popen, lifeline: io.FileIO,
                 report: io.FileIO, input: str) -> None:
        self._keeper = keeper
        self._lifeline = lifeline
        self._ending = threading.Lock()
        self._report = report
        self._told: bytes | None = None
        self._stdout, self._stderr = (
            io.BufferedReader(_Written(pipe, report), PIPE_HOLDS)
            for pipe in (keeper.stdout, keeper.stderr))
        self._errors = b""
        self._writer = threading.Thread(target=self._write, args=(input,),
                                        daemon=True)
        self._reader = threading.Thread(target=self._read_errors,
                                        daemon=True)
        self._writer.start()
        self._reader.start()

    def _write(self, input):
        pipe = self._keeper.stdin
        with contextlib.suppress(OSError), pipe:
            # A write that waited could wait for whoever else holds the
            # pipe, once the program has ended.
            os.set_blocking(pipe.fileno(), False)
            left = memoryview(input.encode("utf-8"))
            while left and _before_the_end(pipe, select.POLLOUT,
                                           self._report):
                left = left[pipe.write(left) or 0:]

    def _read_errors(self):
        self._errors = self._stderr.read()

    def output(self) -> Iterator[str]:
        for line in self._stdout:
            yield line.decode("utf-8", "replace").rstrip("\r\n")

    def wait(self) -> int:
        self._reader.join()
        self._writer.join()
        if self._told is None:
            self._told = self._report.read()
            self._keeper.wait()
            for pipe in (self._keeper.stdout, self._keeper.stderr,
                         self._report):
                pipe.close()
            self.stop()
        if not self._told:
            raise ChildProcessError(KEEPER_LOST)
        code, *unlisted = self._told
        if unlisted:
            raise ChildProcessError(NOT_LISTED)
        return code

    def errors(self) -> str:
        return self._errors.decode("utf-8", "replace")

    def stop(self, gently: bool = False) -> None:
        with self._ending:
            if gently and not self._lifeline.closed:
                # The keeper may be gone already, with its run.
                with contextlib.suppress(OSError):
                    self._lifeline.write(GENTLY)
            self._lifeline.close()


class _Written(io.RawIOBase):
    """What a program writes to pipe, until it closes it or has ended,
    whichever is first. report can be read once it has ended."""

    def __init__(self, pipe: io.FileIO, report: io.FileIO) -> None:
        self._pipe = pipe
        self._report = report
        # How much is left to read, once the program has ended: all it
        # wrote is in the pipe by then.
        self._left: int | None = None

    def readable(self) -> bool:
        return True

    def readinto(self, buffer) -> int:
        if self._left is None:
            if _before_the_end(self._pipe, select.POLLIN, self._report):
                return self._pipe.readinto(buffer)
            self._left = int.from_bytes(
                fcntl.ioctl(self._pipe, termios.FIONREAD, bytes(4)),
                sys.byteorder)
        taken = self._pipe.readinto(memoryview(buffer)[:self._left])
        self._left -= taken
        return taken


def _pipe() -> tuple[io.FileIO, io.FileIO]:
    """A new pipe's reading and writing ends, each a file, which closes its
    descriptor once however often it is closed."""
    read, write = os.pipe()
    return open(read, "rb", buffering=0), open(write, "wb", buffering=0)


def _before_the_end(pipe: io.FileIO, event: int, report: io.FileIO) -> bool:
    """Wait until pipe is ready for event, or the program has ended, and
    return whether it has not.

    By poll, which takes a descriptor of any number, where select() takes
    none over 1,023."""
    watched = select.poll()
    watched.register(pipe, event)
    watched.register(report, select.POLLIN)
    return report.fileno() not in dict(watched.poll())
