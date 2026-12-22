"""The file board: each file the agent presents, carried to the stream of
the reply it is presented with.

The Tool server's present_file publishes each file it presents, as the
memory holds its attachment, under its turn: the conversation ID of the
user's message being answered. The stream of that message's reply
watches its own turn, and sends each file as it comes. A file is given to
every watcher of its turn, at once, on the publisher's thread, in the
order published, and to no other watcher; one published for a turn nobody
watches goes nowhere. What a watcher raises is dropped, and the presenting
goes on. Once unwatch has returned, its watcher is given nothing more, so
a stream that unwatches before its last event writes no file after it.

The board holds no file: only who watches which turn."""

import threading
from collections.abc import Callable

from theophilus.ports.memory import Attachment


class FileBoard:
    """The board each presented file is published to, by its turn."""

    def __init__(self) -> None:
        # Held while a file is given to its watchers, so that unwatch waits
        # for a file being given.
        self._lock = threading.Lock()
        self._watchers: dict[str, list[Callable[[Attachment], None]]] = {}

    def publish(self, turn: str, attachment: Attachment) -> None:
        """Give attachment to every watcher of turn."""
        with self._lock:
            for watcher in list(self._watchers.get(turn, ())):
                try:
                    watcher(attachment)
                except Exception:
                    pass

    def watch(self, turn: str, watcher: Callable[[Attachment], None]
              ) -> Callable[[], None]:
        """Give watcher each file published for turn from now on, and
        return unwatch, which stops it."""
        with self._lock:
            self._watchers.setdefault(turn, []).append(watcher)

        def unwatch() -> None:
            with self._lock:
                held = self._watchers.get(turn, [])
                if watcher in held:
                    held.remove(watcher)
                if not held:
                    self._watchers.pop(turn, None)
        return unwatch
