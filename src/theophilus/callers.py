"""Whose each tool call of a message's run is: the agent's own, or a
subagent's.

A subagent has the tools of its run, and its call reaches the Tool server in
the same form as the agent's. The run's stream tells the two apart: it gives
each call by its ID, and with a subagent's the subagent's own. The
composition root tells Callers of each call as the stream gives it, and what
serves a tool asks by the ID that its request carries.

The request may come before the stream's line of the same call is read, so
an ID not told of yet is waited for, WAIT seconds at most. A call with no
ID, or with one the run never gave, is nobody's: a request made by the
agent's shell is one. This module knows no other of the package."""

import threading

# Seconds an ID that the stream has not given is waited for. Claude Code
# writes a call to the stream just before it makes it: in the runs of 2.1.357
# that proved this, its line was read 2 ms before the request came.
WAIT = 5.0


class Callers:
    """The calls of the latest message's run, each by its ID.

    wait: seconds an ID not told of yet is waited for."""

    def __init__(self, wait: float = WAIT) -> None:
        self._wait = wait
        self._told = threading.Condition()
        # Whether each call is the agent's own.
        self._calls: dict[str, bool] = {}

    def run_started(self) -> None:
        """Forget the calls of the run before."""
        with self._told:
            self._calls.clear()

    def called(self, call: str, subagent: str | None) -> None:
        """Keep whose call is. subagent is the ID of the subagent that made
        it, empty where the stream gave none, or None for the agent's
        own."""
        with self._told:
            self._calls[call] = subagent is None
            self._told.notify_all()

    def agents_own(self, call: str | None) -> bool | None:
        """Whether call is the agent's own: False for a subagent's, and None
        where it cannot be told."""
        if call is None:
            return None
        with self._told:
            self._told.wait_for(lambda: call in self._calls, self._wait)
            return self._calls.get(call)
