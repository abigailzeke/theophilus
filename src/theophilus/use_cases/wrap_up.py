"""Wrap-up: the function that closes a session (docs/theophilus.md, 5.1
and 5.3).

It requests the session's wrap-up from the Memory port, by
begin_consolidation, and nothing else. The memory closes the session to
new messages and queues its consolidation's first task, which the Worker
runs. It returns once the session is closed, not once its consolidation
is done. A session with no message stays open, and a session already
wrapped up queues nothing more, as the memory decides.

The caller decides:

- which session to close;
- who requested it, which the memory keeps with the session: "user" for
  the API server, at the user's "Update now", and "schedule" for the
  Scheduler;
- waking the Worker, and keeping a turn in flight from being cut short:
  the Scheduler and the API server call it holding the lock a message's
  turn holds.

Once the session is closed, the change is announced through the Notices
port, as a session's.

Design: docs/theophilus.md 5.3 and 6.2.3; docs/mind-palace.md 6.1.1."""

from typing import Literal

from theophilus.ports.memory import Memory
from theophilus.ports.notices import SESSION, UNHEARD, Notices


def wrap_up(session: str, *, memory: Memory,
            notices: Notices = UNHEARD,
            requested_by: Literal["user", "schedule"] | None = None) -> None:
    """Close the session at requested_by's request, which the memory keeps
    with it, and announce it to notices."""
    if requested_by is None:
        memory.begin_consolidation(session)
    else:
        memory.begin_consolidation(session, requested_by=requested_by)
    notices.announce(SESSION)
