"""Forgetting: the function that forgets the files no message named in
time, so that neither the memory nor the Workspace keeps them.

  forgetting  Each attachment no message has named within KEPT_FOR of its
              recording is forgotten by the memory; a sent one's file is
              then removed through the Files port, and only when the
              forgetting took, since a message may have attached it in
              between. A presented one's file is the agent's, and stays.
  the sweep   At start, with sweep: then the temporary files of a store
              cut off are cleared, and every file under uploads/ last
              changed more than KEPT_FOR ago that no attachment names is
              removed. That clears what a crash between a forgetting and
              its removal left.

A file under uploads/ is named by the attachment whose ID its name holds,
uploads/<day>/<id>.<extension>, when that attachment's path is the file's.
The time is the clock's, an aware datetime, and what a port raises is
raised. It announces nothing: an attachment no message names is in no
read of the App's."""

from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import PurePosixPath

from theophilus.ports.files import Files, is_id
from theophilus.ports.memory import Memory
from theophilus.ports.notices import UNHEARD, Notices

# How long an attachment waits for its message before it is forgotten.
KEPT_FOR = timedelta(hours=24)


def forgetting(*, memory: Memory, files: Files,
               clock: Callable[[], datetime], sweep: bool = False,
               notices: Notices = UNHEARD) -> int:
    """Forget each attachment recorded more than KEPT_FOR ago that no
    message has named, removing a sent one's file once its forgetting
    took; then, with sweep, sweep uploads/. Returns how many attachments
    were forgotten and files removed by the sweep."""
    older_than = clock() - KEPT_FOR
    done = 0
    for attachment in memory.unattached_attachments(older_than):
        if memory.forget_attachment(attachment.id):
            done += 1
            if attachment.direction == "sent":
                files.remove(attachment.path)
    if sweep:
        done += files.clear_unfinished()
        for stored in files.uploads():
            if stored.changed < older_than and \
                    not _named(memory, stored.path) and \
                    files.remove(stored.path):
                done += 1
    return done


def _named(memory: Memory, path: str) -> bool:
    """Whether an attachment names the file at path."""
    id = PurePosixPath(path).stem
    if not is_id(id):
        return False
    held = memory.attachment(id)
    return held is not None and held.path == path
