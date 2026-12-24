"""A child process that is given one text and read line by line, and that is
gone, with whatever it started, once it has been ended.

It leads a process group of its own, which whatever it starts is in too, and
the group is what is ended. A process that leaves the group for one of its
own is out of reach, which nothing that Claude Code starts without tools
does."""

import os
import signal
import subprocess
import threading
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from pathlib import Path

# Seconds that a program has to end by itself once it is asked to, before it
# is killed.
GRACE = 2.0

# The longest line that is read as one, in bytes. A program that prints
# without end, and without a line's end, is then read in pieces, none of
# which is kept.
_LINE = 16 * 1024 * 1024

# Waits for an event for at most so many seconds, and returns whether it was
# set.
Wait = Callable[[threading.Event, float], bool]


class Child:
    """The program that command starts in the folder at cwd, with environ for
    its environment and nothing else of this process's. text is written to
    its standard input, line is given each line that it prints, and what it
    writes to standard error is dropped. woken is set once it has ended.
    Raises OSError when it cannot be started."""

    def __init__(self, command: Sequence[str], cwd: Path,
                 environ: Mapping[str, str], text: str,
                 line: Callable[[bytes], None],
                 woken: threading.Event) -> None:
        # Its exit code, once it has ended.
        self.code: int | None = None
        self._ended = threading.Event()
        self._woken = woken
        self._process = subprocess.Popen(
            command, cwd=cwd, env=dict(environ), stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            start_new_session=True)
        # What it reads and what it prints may each wait for it, and neither
        # may hold up the other, nor the end of the call.
        self._reader = _started(self._read, line)
        _started(self._write, text.encode("utf-8"))
        _started(self._watch)

    def end(self, wait: Wait) -> None:
        """End the program, unless it has, and whatever is left of what it
        started. It is asked first, and killed when it has not ended GRACE
        seconds later. What it had printed has then been read."""
        if not self._ended.is_set():
            self._signal(signal.SIGTERM)
            wait(self._ended, GRACE)
        self._signal(signal.SIGKILL)
        self._ended.wait()
        # All that held its output has ended, unless one of them left the
        # group, and that one is not waited for.
        self._reader.join(GRACE)

    def _signal(self, number: signal.Signals) -> None:
        # Nobody is left in the group, or, as a Mac says it, nobody but the
        # dead.
        with suppress(ProcessLookupError, PermissionError):
            os.killpg(self._process.pid, number)

    def _watch(self) -> None:
        self.code = self._process.wait()
        self._ended.set()
        self._woken.set()

    def _read(self, line: Callable[[bytes], None]) -> None:
        with self._process.stdout as printed:
            for each in iter(lambda: printed.readline(_LINE), b""):
                line(each)

    def _write(self, data: bytes) -> None:
        # A program that ends before it has read it all is no fault.
        with suppress(OSError), self._process.stdin as given:
            given.write(data)


def _started(work: Callable[..., None], *given: object) -> threading.Thread:
    thread = threading.Thread(target=work, args=given, name="palace-child",
                              daemon=True)
    thread.start()
    return thread
