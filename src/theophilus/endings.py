"""What the agent is told of its replies that were ended before they were
whole.

The provider's own conversation does not tell it the truth of one: what the
user has read may be missing there, and a command that had run for a while
may stand there as one that the user rejected. That conversation is never
written by anyone but the provider, so the next message tells the agent how
its reply was ended, what the user saw of it that may be missing, and which
calls were cut off. It is told with every message until the agent has replied
to one, and then no more: which endings those are is the conversation
record's to say (the Conversation port's unreplied). A message whose server
was killed as it was answered, and one whose call failed, leave no ending,
and nothing tells the two apart, so what is told of such a one is true of
both.

This module holds the words alone. They are Theophilus's, and what they quote
is not, so each line of that begins with "> "."""

from collections.abc import Callable, Iterator

from theophilus.ports.conversation import Unreplied
from theophilus.ports.provider import (
    SERVER_STOPPED,
    SILENT,
    TIMED_OUT,
    USER_STOPPED,
    Ending,
)
from theophilus.quotes import ADDED

# How a reply was ended, by its cause.
HOW = {
    USER_STOPPED: "The user stopped your last reply.",
    TIMED_OUT: "Your last reply was ended at its time limit, and not by the "
               "user.",
    SILENT: "Your last reply was ended because you had stopped responding, "
            "and not by the user.",
    SERVER_STOPPED: "Your last reply was cut off because the server stopped, "
                    "and not by the user."}
# And by a cause that this version does not know, as a later one may have
# recorded: what is true of any ending.
ENDED = "Your last reply was ended before it was finished."

# What the user saw of it, and what was cut off, each before the lines of it.
SAW = ("The user saw this part of it, which may be missing from this "
       "conversation:")
CUT = ("These were cut off before they had finished, and may be half done. "
       "The user did not reject them. Check what each completed before you "
       "run it again:")

# What is told of a message that has neither a reply nor an ending.
UNFINISHED = ("Your last reply was not finished: the server stopped, or the "
              "call failed. The user may have seen part of it, and a command "
              "that was running may be half done.")


def told(unreplied: Callable[[], Unreplied]) -> str:
    """Return what the agent is told of what unreplied returns: each ending
    by itself, the oldest first, and then that the last reply was never
    finished, where it was not, with a blank line between two; or "" for
    nothing. What unreplied raises is raised."""
    since = unreplied()
    parts = [*map(_of, since.endings),
             *([UNFINISHED] if since.unfinished else [])]
    return "\n\n".join(f"{ADDED} {part}" for part in parts)


def _of(ending: Ending) -> str:
    """What is told of one ending, a line for each thing said: a call that
    was cut by its tool, and under it by what the agent knows it."""
    lines = [HOW.get(ending.cause, ENDED)]
    if ending.missing:
        lines += [SAW, *_quoted(ending.missing)]
    if ending.cut:
        lines.append(CUT)
        for call in ending.cut:
            lines += [call.tool, *_quoted(call.what or "")]
    return "\n".join(lines)


def _quoted(text: str) -> Iterator[str]:
    """Each line of a text that is not Theophilus's own, however it ends."""
    return (f"> {line}" for line in text.splitlines())
