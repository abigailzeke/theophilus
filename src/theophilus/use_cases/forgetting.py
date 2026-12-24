"""Forgetting: the function that forgets the files no message named in
time, so that neither the memory nor the Workspace keeps them.

Each attachment no message has named within KEPT_FOR of its recording is
forgotten by the memory. A sent one's file is then removed through the Files
port, and only when the forgetting took, since a message may have attached
it in between. A presented one's file is the agent's, and stays.

A file is removed on what Theophilus knows of it, and never for want of a
word on it. The memory may be a new one, or an older one put back, which
knows nothing of what was sent since. So waits is asked of each attachment
too, which nothing is forgotten without; and the Files port removes none
that a message was ever to carry. A file that no attachment names is left.

The time is the clock's, an aware datetime, and what a port raises is
raised. It announces nothing: an attachment no message names is in no
read of the App's."""

from collections.abc import Callable
from datetime import datetime, timedelta

from theophilus.ports.files import Files
from theophilus.ports.memory import Memory
from theophilus.ports.notices import UNHEARD, Notices

# How long an attachment waits for its message before it is forgotten.
KEPT_FOR = timedelta(hours=24)


def forgetting(*, memory: Memory, files: Files,
               clock: Callable[[], datetime],
               waits: Callable[[str], bool] = lambda id: True,
               notices: Notices = UNHEARD) -> int:
    """Forget each attachment recorded more than KEPT_FOR ago that no
    message has named, removing a sent one's file once its forgetting
    took. waits returns whether the attachment with an ID is known, beyond
    the memory's own word, to wait for its message still. Returns how many
    were forgotten."""
    done = 0
    for attachment in memory.unattached_attachments(clock() - KEPT_FOR):
        if waits(attachment.id) and memory.forget_attachment(attachment.id):
            done += 1
            if attachment.direction == "sent":
                files.remove(attachment.path)
    return done
