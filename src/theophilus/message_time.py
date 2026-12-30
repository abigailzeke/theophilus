"""What the agent is told of the time of a message of the user's, so that it
can tell when "in an hour" is.

It is told beside the message, and never in the session's context, which says
which day is today and is the same for as long as the session lasts. The time
is the one that the message was taken at, by the server's clock, which a
message that is sent again keeps. Its offset stands with it, by which the
agent writes a time of day whole, and which is the clock's own also where the
clocks have changed since the session began."""

from datetime import datetime

from theophilus.added import ADDED


def told(taken: datetime) -> str:
    """Return what the agent is told of taken, an aware datetime: the time as
    its own clock shows it, to the minute, with the weekday and the offset
    from UTC."""
    offset = taken.isoformat(timespec="minutes")[-len("+00:00"):]
    return (f"{ADDED} The local time of this message is {taken:%A} "
            f"{taken.day} {taken:%B %Y, %H:%M}, UTC{offset}.")
