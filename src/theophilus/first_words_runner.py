"""The runner of First words, which the API server makes.

It starts the agent's first words when they are due, on a thread of its
own, holding the turn, and keeps what they write for whoever watches or
waits. GET /api/first-words in the API server documents the stream."""

import threading
from collections.abc import Callable
from typing import Any, Protocol

from theophilus.ports import notices as noticed
from theophilus.ports.memory import Message, Parties
from theophilus.ports.provider import Reply, Stop
from theophilus.turn import Turn
from theophilus.use_cases.first_words import FIRST_WORDS, NamesChanged

# Seconds after First words failed before it may start again.
FIRST_WORDS_PAUSE = 60


class Parts(Protocol):
    """What the runner reads, at each use: First words, the confirmed
    names, the newest messages as the memory holds them, the turn, and a
    monotonic clock."""

    first_words: Callable[..., Reply | None]
    names: Callable[[], Parties | None]
    remembered: Callable[[int], tuple[Message, ...]]
    turn: Turn
    seconds: Callable[[], float]


class FirstWordsRunner:
    """First words, as the API server runs it.

    Started when due, on a thread of its own, holding the turn from before
    it asks the memory until its words are recorded or it has failed. One
    run at a time, and none within FIRST_WORDS_PAUSE seconds of a failed
    one. It keeps the run in flight and the time of the last failure, and
    nothing that says the first words were said: only the memory knows.

    parts is the API server. The runner reads each of its Parts from it
    at the moment of use, never earlier, so a part replaced on the server
    reaches the runner as it reaches every route. names and remembered
    decide whether First words is due. hold keeps a reply's two context
    numbers by the conversation ID of the message it answered, and
    announce announces a notice. told returns the data of the "error"
    event the first words end with, for a kind the runner names; failure
    does the same for what First words raised, recording it when it is
    unexpected."""

    def __init__(self, parts: Parts, *,
                 hold: Callable[[str, int | None, int | None], None],
                 announce: Callable[[str], None],
                 told: Callable[[str], dict[str, str]],
                 failure: Callable[[BaseException], dict[str, str]]
                 ) -> None:
        self.parts = parts
        self.hold = hold
        self.announce = announce
        self.told = told
        self.failure = failure
        self._lock = threading.Lock()
        self._writing: Writing | None = None
        self._failed_at: float | None = None

    def writing(self) -> "Writing | None":
        """Return the first words being written, or None."""
        with self._lock:
            return self._writing

    def start(self) -> bool:
        """Start First words if due, and return whether the first words are
        being written once it returns.

        Due means: both names confirmed, no message in the memory, none
        being written, none failed within FIRST_WORDS_PAUSE seconds, and
        the turn free. Never raises: what cannot be read starts nothing."""
        parts = self.parts
        with self._lock:
            if self._writing is not None:
                return True
            if self._failed_at is not None and \
                    parts.seconds() - self._failed_at < FIRST_WORDS_PAUSE:
                return False
            try:
                if parts.names() is None or parts.remembered(1):
                    return False
            except Exception:
                return False
            if not parts.turn.acquire(blocking=False):
                return False
            writing = self._writing = Writing()
        try:
            threading.Thread(target=self._run, args=(writing,),
                             name="first-words", daemon=True).start()
        except BaseException:
            self._ended(writing, ("error", self.told("failed")), failed=True)
            return False
        return True

    def _run(self, writing: "Writing") -> None:
        """Run First words with the turn held, and end what it wrote. While
        a name changes during a run, run it again at once, the turn still
        held."""
        parts = self.parts
        ended: tuple[str, dict[str, Any]] = ("none", {})
        failed = False
        try:
            while True:
                try:
                    reply = parts.first_words(on_text=writing.piece)
                except NamesChanged:
                    # A name changed during the run: what was written is
                    # void, as after a failure, and the words are written
                    # again at once, with no pause and the current names.
                    # The new run is in place before the old one ends, so a
                    # message waiting for the words keeps waiting.
                    fresh = Writing()
                    with self._lock:
                        self._writing = fresh
                    writing.end("error", self.told("names_changed"))
                    writing = fresh
                    continue
                break
            if reply is not None:
                self.hold(FIRST_WORDS, reply.context_tokens,
                          reply.context_window)
                ended = ("reply", {"text": reply.text,
                                   "context_tokens": reply.context_tokens,
                                   "context_window": reply.context_window})
        except BaseException as error:
            failed = True
            ended = ("error", self.failure(error))
        finally:
            self._ended(writing, ended, failed)

    def _ended(self, writing: "Writing", ended: tuple[str, dict[str, Any]],
               failed: bool) -> None:
        """Start the pause after a failure, release the turn, in which each
        message that was stopped while it waited is recorded first, then end
        the first words for every watcher and every message waiting for them.
        """
        with self._lock:
            if failed:
                self._failed_at = self.parts.seconds()
        self.parts.turn.release()
        with self._lock:
            self._writing = None
        self.announce(noticed.REPLY_ENDED)
        writing.end(*ended)


class Writing:
    """The first words being written: the pieces so far, and how they
    ended, for whoever watches or waits. Every piece comes before the end,
    and nothing after it."""

    def __init__(self) -> None:
        self._changed = threading.Condition()
        self._pieces: list[str] = []
        self._end: tuple[str, dict[str, Any]] | None = None

    def piece(self, text: str) -> None:
        with self._changed:
            self._pieces.append(text)
            self._changed.notify_all()

    def end(self, event: str, data: dict[str, Any]) -> None:
        with self._changed:
            self._end = (event, data)
            self._changed.notify_all()

    def wait(self, timeout: float, stop: Stop) -> bool:
        """Wait at most timeout seconds for the end, and no longer once stop
        is set. Returns whether the end came."""
        stop.then(self._look_again)
        with self._changed:
            self._changed.wait_for(lambda: self._end is not None or
                                   stop.cause is not None, timeout)
            return self._end is not None

    def _look_again(self) -> None:
        with self._changed:
            self._changed.notify_all()

    def after(self, sent: int, timeout: float
              ) -> tuple[list[str], tuple[str, dict[str, Any]] | None]:
        """Return the pieces after the first sent, and the end, once there
        is either, or after timeout seconds."""
        with self._changed:
            self._changed.wait_for(lambda: len(self._pieces) > sent or
                                   self._end is not None, timeout)
            return self._pieces[sent:], self._end
