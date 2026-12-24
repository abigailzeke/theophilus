"""What the tests of a run's end share: a run of a role of stand_in.py, the
processes of a test that are still there, and their end, whatever the test
came to."""

import contextlib
import fcntl
import os
import signal
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from log_support import eventually

STAND_IN = Path(__file__).resolve().parent / "stand_in.py"


def stand_in(folder, *role):
    """The command that runs a role of stand_in.py for the test whose own
    folder that is."""
    return (sys.executable, str(STAND_IN), str(folder), *role)


def at_work(folder):
    """The ID of every process that names folder in its command line: the
    keepers of a test's runs, the runs, and what they started."""
    listed = subprocess.run(
        ["/bin/ps", "-A", "-ww", "-o", "pid=", "-o", "command="],
        capture_output=True, check=True).stdout
    return [int(line.split()[0]) for line in listed.splitlines()
            if os.fsencode(folder) in line]


def gone(folder, seconds=2.0):
    """Whether every process of the test ends within seconds."""
    return bool(eventually(lambda: not at_work(folder), seconds))


@contextlib.contextmanager
def held_whole(lock):
    """Hold a runs' lock whole, as nothing of Theophilus's does for longer
    than a moment. It is let go after three seconds at the latest, so that
    what waits for it without limit fails its test and does not hang it."""
    with open(lock, "a") as file:
        fcntl.flock(file, fcntl.LOCK_EX)
        letting_go = threading.Timer(3, fcntl.flock, (file, fcntl.LOCK_UN))
        letting_go.start()
        try:
            yield
        finally:
            letting_go.cancel()
            letting_go.join()


@pytest.fixture
def folder(tmp_path):
    """tmp_path, every process of which is killed as the test ends, by its
    ID, so that a test that fails leaves none either."""
    yield tmp_path
    while left := at_work(tmp_path):
        for process in left:
            with contextlib.suppress(ProcessLookupError):
                os.kill(process, signal.SIGKILL)
