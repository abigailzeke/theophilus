"""The folder that PALACE_DIR names, where the service keeps everything:

  memory.db       the memory
  memory.before-upgrade.db
                  the memory as it was before its schema was last upgraded
  log.jsonl       the service's log
  lock            the file that serve locks
  settings.json   the settings
  settings.lock   the file that whoever writes the settings locks
  calls/          an empty folder for each call of a model under way that
                  is a process of its own
  keys/           memory.key
  clients/        host.key and agent.key, which the clients read

It is readable by its owner alone. serve makes it when it is absent, in a
folder that exists. One that others can read is refused."""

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
        self.database = self.path / "memory.db"
        self.log = self.path / "log.jsonl"
        self.lock_file = self.path / "lock"
        self.settings = self.path / "settings.json"
        self.calls = self.path / "calls"
        self.memory_key = self.path / "keys" / "memory.key"
        self.host_key = self.path / "clients" / "host.key"
        self.agent_key = self.path / "clients" / "agent.key"

    def make(self) -> None:
        """Make the folder and the two inside it, each for its owner alone,
        where they are absent."""
        with self._used():
            self.path.mkdir(mode=0o700, exist_ok=True)
            self.look()
            for inside in (self.memory_key.parent, self.host_key.parent):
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

    @contextlib.contextmanager
    def _used(self) -> Iterator[None]:
        try:
            yield
        except OSError as error:
            raise FolderRefused(f"{self.path}: the folder cannot be used "
                                f"({error.strerror}).") from error

    def lock(self) -> int | None:
        """Take the folder's lock for as long as this process lives, or
        until the descriptor returned is closed. Returns None when another
        process holds it. The system lets go of it when the process ends,
        however it ends, so nothing is left to clear."""
        try:
            descriptor = os.open(self.lock_file, os.O_RDWR | os.O_CREAT,
                                 0o600)
        except OSError as error:
            raise FolderRefused(f"{self.lock_file}: the lock cannot be "
                                f"opened ({error.strerror}).") from error
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(descriptor)
            return None
        return descriptor
