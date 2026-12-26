"""The folder that HUDSON_DIR names, where the service keeps everything:

  hudson.db       what every tool keeps
  keys/           hudson.key, the store's
  clients/        agent.key, which the agent's client reads, and host.key,
                  which the host's reads
  lock            the file that serve locks for as long as it runs

It is readable by its owner alone. serve makes it when it is absent, in a
folder that exists. One that others can reach is refused."""

import contextlib
import fcntl
import os
import stat
from collections.abc import Iterator
from pathlib import Path

_OPEN_TO_OTHERS = stat.S_IRWXG | stat.S_IRWXO


class FolderRefused(Exception):
    """The folder cannot be used. The message says why, and names it."""


class Folder:
    """The paths of the folder at path."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.store = self.path / "hudson.db"
        self.store_key = self.path / "keys" / "hudson.key"
        self.agent_key = self.path / "clients" / "agent.key"
        self.host_key = self.path / "clients" / "host.key"
        self.lock_file = self.path / "lock"

    def make(self) -> None:
        """Make the folder and the two inside it, each for its owner alone,
        where they are absent."""
        with self._used():
            self.path.mkdir(mode=0o700, exist_ok=True)
            self.look()
            for inside in (self.store_key.parent, self.agent_key.parent):
                inside.mkdir(mode=0o700, exist_ok=True)

    def look(self) -> None:
        """See that the folder is there and is its owner's alone, and change
        nothing. Raises FolderRefused."""
        with self._used():
            if self.path.stat().st_mode & _OPEN_TO_OTHERS:
                raise FolderRefused(
                    f"{self.path}: accounts other than its owner hold "
                    f"permissions on this folder. Take them away with "
                    f"chmod 700, and start again.")

    def lock(self) -> int:
        """Take the folder's lock for as long as this process lives, or
        until the descriptor returned is closed. The system lets go of it
        when the process ends, however it ends, so nothing is left to clear.
        Raises FolderRefused when another process holds it."""
        with self._used():
            descriptor = os.open(self.lock_file, os.O_RDWR | os.O_CREAT,
                                 0o600)
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                os.close(descriptor)
                raise FolderRefused(f"{self.path}: the service is running on "
                                    f"this folder already.") from None
        return descriptor

    @contextlib.contextmanager
    def _used(self) -> Iterator[None]:
        try:
            yield
        except OSError as error:
            raise FolderRefused(f"{self.path}: the folder cannot be used "
                                f"({error.strerror}).") from error
