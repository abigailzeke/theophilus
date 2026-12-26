"""The subagents of the latest message's run that started any, held for
whoever shows them, which is the dashboard's panel of them
(theophilus.own_data) and GET /api/subagents: LatestSubagents.

The provider hands over the whole list each time anything of it changes.
What is held is the last one handed over, in the process alone, with the
session it belongs to, so there is none until a run has started a subagent,
and none after a restart. The list of a run that has ended stays until a
later run starts one, each of its subagents ended by then. Each change is
announced as "subagents", after it is held, and an announcement that fails
never fails the holding.

A subagent's title and step are the Model's own words. Each is made one
line of plain text (theophilus.plain_text) as it is held; and nothing of
either is announced or logged."""

import threading
from collections.abc import Sequence
from dataclasses import replace

from theophilus.plain_text import one_line
from theophilus.ports.notices import SUBAGENTS, Notices
from theophilus.ports.provider import Subagent


class LatestSubagents:
    """The latest list of subagents, and the session it belongs to.

    notices: the Notices port each change is announced to."""

    def __init__(self, notices: Notices) -> None:
        self._notices = notices
        self._lock = threading.Lock()
        self._held: tuple[str | None, tuple[Subagent, ...]] = (None, ())

    def hold(self, session: str, subagents: Sequence[Subagent]) -> None:
        """Keep subagents, those of session's run, as the latest."""
        shown = tuple(replace(each, title=one_line(each.title),
                              step=one_line(each.step or "") or None)
                      for each in subagents)
        with self._lock:
            self._held = (session, shown)
        try:
            self._notices.announce(SUBAGENTS)
        except Exception:
            pass

    def read(self) -> tuple[str | None, tuple[Subagent, ...]]:
        """Return the session and its subagents, in the order they started;
        None and none before any."""
        with self._lock:
            return self._held
