"""The Notices port: the interface through which a use case announces
that something an open App reads has changed.

A notice says only that something of a kind changed, never what, and
carries a growing number. Every open App hears each notice and re-reads,
by the reads it already has, what that kind touches, so the content has
one source: the reads.

  message      a message recorded, the user's or the agent's, or added to
               the conversation the App reads, which had lacked it
  reply_begun  a reply begun: the agent's words are asked for
  reply_ended  a reply ended, its words recorded or not
  permission   a permission request raised, answered or withdrawn
  session      a session wrapped up, by "Update now" or at the start of a
               day, or what the App reads of the sessions brought up to
               date
  names        the names confirmed, or the agent's photo set or removed
  settings     a grant saved or removed, every-shell-command or the pause
               between a reply's messages turned on or off, or a role's
               model chosen
  memory       where a session's consolidation stands, as a memory task
               ends or a session is retried
  servers      the MCP servers a message's run named as it started, kept
               as the latest seen
  subagents    a subagent of a message's run started, on another step, or
               ended
  outputs      a file under outputs/ deleted from the App
  panels       a panel of the dashboard shown, hidden or given another size,
               or the panels put in another order; or what a service installed
               with Theophilus offers, or what a panel of it holds, may have
               changed, or whether it can be read
  queue        an item of the work queue added, changed or settled by the
               agent, or answered by the user; or waiting for the user again,
               as the message that answered it ended with no reply

A change is announced where it is made, after it is made, so a read begun
after its notice arrives holds the change. announce never raises and
never waits on an App: an announcement never fails, slows or holds up a
use case's work."""

from typing import Protocol, runtime_checkable

MESSAGE = "message"
REPLY_BEGUN = "reply_begun"
REPLY_ENDED = "reply_ended"
PERMISSION = "permission"
SESSION = "session"
NAMES = "names"
SETTINGS = "settings"
MEMORY = "memory"
SERVERS = "servers"
SUBAGENTS = "subagents"
OUTPUTS = "outputs"
PANELS = "panels"
QUEUE = "queue"

# Every kind of notice, in the order above.
KINDS = (MESSAGE, REPLY_BEGUN, REPLY_ENDED, PERMISSION, SESSION, NAMES,
         SETTINGS, MEMORY, SERVERS, SUBAGENTS, OUTPUTS, PANELS, QUEUE)


@runtime_checkable
class Notices(Protocol):
    """Announces a change to every open App."""

    def announce(self, kind: str) -> int:
        """Announce a change of kind, one of KINDS, and return the notice's
        number. Never raises, and never waits on an App."""
        ...


class Unheard:
    """Notices that no App hears: what a use case announces to when it is
    given no Notices, as outside the composition root."""

    def announce(self, kind: str) -> int:
        return 0


UNHEARD = Unheard()
