"""What the agent is told of its replies that were ended before they were
whole, and of a message that was ended before the agent had begun to reply to
it.

The provider's own conversation does not tell the agent the truth of one:
what the user has read may be missing there, and a call that was cut off may
stand there with a result that says the user rejected it, which the agent
believes unless it is told that the result is wrong. That conversation is
never written by anyone but the provider, so the next message tells the
agent how each was ended, what the user saw of it that may be missing, and
which calls were cut off. It is told with every message until the agent has
replied to one, and then no more: which endings those are, the oldest first,
is the conversation record's to say (the Conversation port's unreplied). A
message whose server was killed as it was answered, and one whose call
failed, leave no ending, and nothing tells the two apart, so what is told of
such a one is true of both.

This module holds the words alone. They are Theophilus's, and what they quote
is not, so each line of that begins with "> "."""

from collections.abc import Callable, Iterator

from theophilus.claude_code_tools import AGENT
from theophilus.ports.conversation import Unreplied
from theophilus.ports.provider import (
    SERVER_STOPPED,
    SILENT,
    TIMED_OUT,
    USER_STOPPED,
    Ending,
)
from theophilus.quotes import ADDED

# How a reply was ended, by its cause: of the agent's last reply, and of any
# before it.
LAST = {
    USER_STOPPED: "The user stopped your last reply.",
    TIMED_OUT: "Your last reply was ended at its time limit, and not by the "
               "user.",
    SILENT: "Your last reply was ended because you had stopped responding, "
            "and not by the user.",
    SERVER_STOPPED: "Your last reply was cut off because the server stopped, "
                    "and not by the user."}
EARLIER = {
    USER_STOPPED: "An earlier reply of yours was stopped by the user.",
    TIMED_OUT: "An earlier reply of yours was ended at its time limit, and "
               "not by the user.",
    SILENT: "An earlier reply of yours was ended because you had stopped "
            "responding, and not by the user.",
    SERVER_STOPPED: "An earlier reply of yours was cut off because the "
                    "server stopped, and not by the user."}
# And by a cause that this version does not know, as a later one may have
# recorded: what is true of any ending.
LAST_ENDED = "Your last reply was ended before it was finished."
EARLIER_ENDED = ("An earlier reply of yours was ended before it was "
                 "finished.")

# How a message was ended that no run had started for, so that there is no
# reply of the agent's to speak of; and what is true of it by any other cause.
# The provider's own conversation may hold the message all the same, so none
# of these says that it did not reach the agent.
UNBEGUN = {
    USER_STOPPED: "The user stopped a message of theirs before you began to "
                  "reply to it.",
    SERVER_STOPPED: "The server stopped before you began to reply to a "
                    "message of the user's."}
NOT_BEGUN = ("A message of the user's was ended before you began to reply to "
             "it.")

# What the user saw of it, and what was cut off, each before the lines of it.
SAW = ("The user saw this part of it, which may be missing from this "
       "conversation:")
CUT = ("This conversation may say that the user rejected these calls. Nobody "
       "rejected them: they were cut off as the reply ended, and may be half "
       "done. {subagents}Check what each completed before you run it again:")
# What is said there where a subagent is among what was cut, which may have
# been before it began.
SUBAGENTS = ("An Agent call below is a subagent that may have started, and "
             "may have done part of its work. The calls that a subagent had "
             "made are listed with the rest. ")

# What is told of a message that has neither a reply nor an ending.
UNFINISHED = ("Your last reply was not finished: the server stopped, or the "
              "call failed. The user may have seen part of it, and a command "
              "that was running may be half done.")


def told(unreplied: Callable[[], Unreplied]) -> str:
    """Return what the agent is told of what unreplied returns: each ending
    by itself, the oldest first, and then that the last reply was never
    finished, where it was not, with a blank line between two; or "" for
    nothing. So the last reply is the newest of these alone, and a message
    that the agent had not begun to reply to has none. What unreplied raises
    is raised."""
    since = unreplied()
    replies = [number for number, ending in enumerate(since.endings)
               if ending.started]
    last = None if since.unfinished or not replies else replies[-1]
    parts = [*(_of(ending, last=number == last)
               for number, ending in enumerate(since.endings)),
             *([UNFINISHED] if since.unfinished else [])]
    return "\n\n".join(f"{ADDED} {part}" for part in parts)


def _of(ending: Ending, last: bool) -> str:
    """What is told of one ending, a line for each thing said: how it was,
    of the last reply or of an earlier one; and a call that was cut by its
    tool, and under it by what the agent knows it."""
    if not ending.started:
        return UNBEGUN.get(ending.cause, NOT_BEGUN)
    lines = [LAST.get(ending.cause, LAST_ENDED) if last else
             EARLIER.get(ending.cause, EARLIER_ENDED)]
    if ending.missing:
        lines += [SAW, *_quoted(ending.missing)]
    if ending.cut:
        lines.append(CUT.format(subagents=SUBAGENTS if any(
            call.tool == AGENT for call in ending.cut) else ""))
        for call in ending.cut:
            lines += [call.tool, *_quoted(call.what or "")]
    return "\n".join(lines)


def _quoted(text: str) -> Iterator[str]:
    """Each line of a text that is not Theophilus's own, however it ends."""
    return (f"> {line}" for line in text.splitlines())
