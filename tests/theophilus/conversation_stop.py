"""Run by test_conversation_record.py in a process of its own, which kills
itself where it is told, as a power cut would: in a fill, between the
memory's write and the record's, or after both.

usage: conversation_stop.py <folder> fill <what> <how many>
       conversation_stop.py <folder> between|after <step>"""

import os
import signal
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

import test_conversation_record as steps  # noqa: E402
from conversation_support import NAMES, Kept  # noqa: E402
from theophilus.conversation_record import KeptMemory  # noqa: E402


def die():
    os.kill(os.getpid(), signal.SIGKILL)


def stopping(things, most):
    """things, with the process killed once most of them were taken."""
    for number, thing in enumerate(things):
        if number == most:
            die()
        yield thing
    die()


class Stopped:
    """A record, with a stop in its fill, or before each of its writes."""

    def __init__(self, record, what, most=0):
        self._record = record
        self._what = what
        self._most = most

    def __getattr__(self, name):
        if self._what == "between" and name in steps.WRITES:
            die()
        return getattr(self._record, name)

    def fill(self, messages, waiting, updates):
        given = {"message": messages, "file": waiting, "update": updates}
        if self._what in given:
            given[self._what] = stopping(given[self._what], self._most)
        if self._what == "committing":
            self._record._opened(making=True).set_trace_callback(
                lambda statement: statement == "COMMIT" and die())
        self._record.fill(*given.values())
        die()


def main(folder, mode, what, most="0"):
    kept = Kept(Path(folder))
    if mode == "fill":
        KeptMemory(kept.palace, Stopped(kept.record, what, int(most)),
                   names=lambda: NAMES).bring_level()
    else:
        record = Stopped(kept.record, None)
        memory = KeptMemory(kept.palace, record, names=lambda: NAMES)
        memory.bring_level()
        record._what = mode
        getattr(steps, what)(memory)
        die()


main(*sys.argv[1:])
