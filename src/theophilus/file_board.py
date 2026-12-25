"""The file board: each file the agent presents, carried to the stream of
the reply it is presented with.

The Tool server's present_file publishes each file it presents, as the
memory holds its attachment, under its turn: the conversation ID of the
user's message being answered. The stream of that message's reply
watches its own turn. As Guardrails' watchers do, each watcher has a queue
and a thread of its own: publish only queues, never waiting, and the
watcher's thread gives each file to it in the order published. So a
stream whose App is slow to read holds up neither the presenting nor any
other watcher, and the board's lock is never held while a file is given.
A file goes to every watcher of its turn, and to no other; one published
for a turn nobody watches goes nowhere.

The Chat turn closes its turn once the reply is written, before the files
it carries are read for the record: a watcher of a closed turn is given
nothing published after, and a file presented then reaches the reply
only through the record. unwatch delivers what is queued, waiting at most
drain seconds when given, and ends the watcher's thread. When that wait
runs out, the watcher is dropped, as a Guardrails watcher whose queue is
full is: a file being given then is let finish, and nothing is given once
unwatch has returned, so that a stream that unwatches before its reply
writes no file after it. What a watcher raises is dropped, and its thread
goes on: the stream's own watcher records it, and the board holds no log.

The board holds no file: only who watches which turn."""

import queue
import threading
from collections.abc import Callable

from theophilus.ports.memory import Attachment

# Put on a watcher's queue to end its thread.
_END = object()


class FileBoard:
    """The board each presented file is published to, by its turn."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._watchers: dict[str, list[_Watcher]] = {}

    def publish(self, turn: str, attachment: Attachment) -> None:
        """Queue attachment for every watcher of turn, without waiting."""
        with self._lock:
            for watcher in self._watchers.get(turn, ()):
                watcher.queue.put_nowait(attachment)

    def close(self, turn: str) -> None:
        """Give no file published from now on to the watchers of turn.
        Those already queued are still given."""
        with self._lock:
            self._watchers.pop(turn, None)

    def watch(self, turn: str, watcher: Callable[[Attachment], None]
              ) -> Callable[..., bool]:
        """Give watcher each file published for turn from now on, on a
        thread of its own, in order.

        Returns unwatch(drain=None). It gives watcher what is queued, then
        ends the thread, waiting at most drain seconds when drain is given;
        when that wait runs out, it drops the watcher, which is then given
        nothing more once a file being given has returned. Returns whether
        the thread has ended."""
        one = _Watcher(watcher)
        with self._lock:
            self._watchers.setdefault(turn, []).append(one)

        def unwatch(drain: float | None = None) -> bool:
            with self._lock:
                held = self._watchers.get(turn, [])
                if one in held:
                    held.remove(one)
                if not held:
                    self._watchers.pop(turn, None)
            one.queue.put_nowait(_END)
            if drain is not None:
                one.thread.join(drain)
                if one.thread.is_alive():
                    one.drop()
            return not one.thread.is_alive()
        return unwatch


class _Watcher:
    """One watcher, with its queue and the thread that gives it each file
    queued, in order, until it is ended or dropped."""

    def __init__(self, deliver: Callable[[Attachment], None]) -> None:
        self.deliver = deliver
        self.queue: queue.SimpleQueue = queue.SimpleQueue()
        self.dropped = False
        # Held while a file is given, so that drop waits for it.
        self._giving = threading.Lock()
        self.thread = threading.Thread(target=self._run,
                                       name="file-board-watcher",
                                       daemon=True)
        self.thread.start()

    def drop(self) -> None:
        """Give nothing more, once a file being given has returned."""
        # Set before the lock is waited for, since the watcher's thread can
        # take the lock again first, file after file.
        self.dropped = True
        with self._giving:
            pass

    def _run(self) -> None:
        while (attachment := self.queue.get()) is not _END:
            with self._giving:
                if self.dropped:
                    return
                try:
                    self.deliver(attachment)
                except Exception:
                    pass
