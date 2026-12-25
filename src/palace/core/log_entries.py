"""The service's log of its own work, as a host reads it. It rests on the
log's own file, and never on the database, so that it says why the memory
does not open."""

from typing import Any

from palace.core.failures import STORAGE_UNAVAILABLE, Failure
from palace.core.times import shown_time
from palace.ports.db import StorageUnavailable
from palace.ports.log import Entries


class LogEntries:
    """The entries of log."""

    def __init__(self, log: Entries) -> None:
        self._log = log

    def read_log(self, after: int | None, limit: int) -> dict[str, Any]:
        """At most limit entries, the oldest first: those that follow the
        number after, or for None the newest. next is the after of the call
        that goes on from them, where there is more to give already."""
        try:
            found, more = self._log.entries(after, limit)
        except StorageUnavailable as error:
            raise Failure(STORAGE_UNAVAILABLE,
                          f"The service's log is unavailable: {error}.",
                          error.reason) from error
        return {"entries": [
            {"number": entry.number, "time": shown_time(entry.time),
             "kind": entry.kind, "facts": entry.facts} for entry in found],
            "next": found[-1].number if more else None}
