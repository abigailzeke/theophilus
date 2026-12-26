"""The composition root: the one place that wires the service, and its
commands.

  python -m hudson serve   runs the service until SIGTERM or SIGINT
  python -m hudson check   says whether the service answers the agent's key
                           and can use its store, and exits with 0 when it
                           does both, with 1 when it does not answer, and
                           with 3 when it answers and cannot use its store
  python -m hudson keeps   says on standard output, in one sentence, what
                           the service keeps for the user, by what its tools
                           define, for whoever tells an agent of it. The
                           service need not run, and its folder is not read
  python -m hudson backup <folder>
                           writes a copy of the store into a folder, under a
                           name with the time, or with - to standard output
  python -m hudson restore <file>
                           puts a copy in the store's place, or with - what
                           standard input gives

It is the one module that reads the environment:

  HUDSON_DIR       the folder that holds everything. Every command needs it
  HUDSON_ADDRESS   where the endpoint listens, 127.0.0.1 by default
  HUDSON_PORT      8644 by default. 0 is one that the system gives, which
                   the log's line of the start tells
  HUDSON_HOSTS     further values of Host it answers to, with commas between

A command exits with 2 when it is given wrong and with 1 when it fails, and
says why on standard error: serve as a line of its log, and any other in
plain words.

serve makes the folder, takes its lock, makes the agent's key and the host's
when they are absent, and begins to answer. Only then does it open the store,
so that a store that takes long to open, or does not, still leaves an endpoint
that says so. A file that another process holds is tried again until it opens,
and any other that did not open is tried at the next call. serve ends at once
when another service holds the folder, when the folder is open to others,
when the agent's key or a definition of a collection is refused, or when the
port cannot be had. Where the host's key is refused, or is the agent's own,
the log says so and nothing is served to the host, and the agent has its
operations all the same.

A change of what a panel shows is told to the host that listens, once it is
kept. A stop ends the streams of those first, so that the host knows of it,
and then takes no more requests, waits for those under way and closes the
store.

check is told what the last use of the store came to, at once. Where that is a
reason why it cannot be used, the service opens the store again beside the
answer, so that the next check knows of what was put right meanwhile.

backup copies the store as it is at one moment, while the service runs or
not. The copy has its name, or goes out, only once it is whole. restore needs
the service stopped, and proves a copy before anything is moved for it. The
last number that each tool gave goes from the store that was there into the
copy, so that none is given again, and where no store that can be read was
there the command says so. What is left of one that was killed is cleared by
the next that works in the same folder: for a restore, and for a backup that
goes out, that is the service's own, where serve clears it too."""

import argparse
import contextlib
import ipaddress
import os
import shutil
import signal
import sys
import threading
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Any, BinaryIO

from hudson import keys
from hudson.core.collecting import Collections
from hudson.core.collection import Collection
from hudson.core.definitions import Definition, DefinitionRefused, shipped
from hudson.core.once import Once
from hudson.core.scratch_pad import ScratchPad
from hudson.core.tool import Tool
from hudson.folder import Folder, FolderRefused
from hudson.inbound.changes import Changes
from hudson.inbound.check import NoAnswer, found
from hudson.inbound.http import Endpoint
from hudson.inbound.operations import agent_server
from hudson.inbound.panels import host_server
from hudson.log import Log
from hudson.names import CODE, PRODUCT, release
from hudson.outbound.sqlite import (
    SqliteStore,
    begin,
    begun,
    cleared,
    copied,
    give_up,
    last_numbers,
    proved,
    put_in_place,
    raised,
)
from hudson.passing import clear, passing, settle
from hudson.ports.store import FAILED as NONE_OF_THE_OTHERS
from hudson.ports.store import (
    DISK_FULL,
    FILE_MISSING,
    IN_USE,
    KEY_MISSING,
    KEY_REFUSED,
    OPENING,
    REASONS,
    StoreUnavailable,
)

DIR = "HUDSON_DIR"
ADDRESS = "HUDSON_ADDRESS"
PORT = "HUDSON_PORT"
HOSTS = "HUDSON_HOSTS"

FAILED = 1
GIVEN_WRONG = 2
NO_STORE = 3

# What stands for standard input or output in the place of a path.
_STREAM = "-"

# Seconds that a request has to come whole.
DEADLINE = 10.0

# Seconds between two tries at opening a store that another process holds.
_AGAIN = 1.0

# The scratch pad's part of the store. A collection's is its own ID.
_PAD = "scratch-pad"

_STOPS = {signal.SIGTERM, signal.SIGINT}


class _Ended(Exception):
    """A command cannot do what it is for. The message says why."""

    def __init__(self, said: str, code: int = FAILED) -> None:
        super().__init__(said)
        self.code = code


@dataclass(frozen=True)
class _Settings:
    folder: Folder
    address: str
    port: int
    hosts: tuple[str, ...]


def main(argv: Sequence[str] | None = None,
         environ: Mapping[str, str] = os.environ) -> int:
    parser = argparse.ArgumentParser(
        prog=f"python -m {CODE}",
        description=f"{PRODUCT}, a suite of life tools as a service. {DIR} "
                    f"names its folder.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve", help="run the service")
    commands.add_parser("check", help="exit 0 when the service answers and "
                                      "can use its store")
    commands.add_parser("keeps", help="say what the service keeps for the "
                                      "user")
    commands.add_parser("backup", help="write a copy of the store"
                        ).add_argument("to", help="a folder, or -")
    commands.add_parser("restore", help="put a copy in the store's place"
                        ).add_argument("copy", help="a file, or -")
    given = parser.parse_args(argv)
    try:
        settings = _settings(environ)
        if given.command == "serve":
            serve(settings)
        elif given.command == "check":
            check(settings)
        elif given.command == "keeps":
            keeps(settings)
        elif given.command == "backup":
            backup(settings.folder, given.to)
        else:
            restore(settings.folder, given.copy)
    except _Ended as ended:
        if given.command == "serve":
            Log().add("not_started", why=str(ended))
        else:
            _say(str(ended))
        return ended.code
    return 0


def serve(settings: _Settings) -> None:
    """Run the service until it is told to stop."""
    # The two signals are taken by sigwait alone, in every thread, so that
    # one which comes as the service starts is met once it has. One that is
    # ignored would never come, as whatever started the service may have it.
    signal.pthread_sigmask(signal.SIG_BLOCK, _STOPS)
    for each in _STOPS:
        signal.signal(each, signal.SIG_DFL)
    folder = settings.folder
    with _failing():
        folder.make()
        lock = folder.lock()
    try:
        with _failing():
            clear(folder.path)
            agent_key = keys.made_key(folder.agent_key)
            store = SqliteStore(folder.store, _StoreKey(folder), _now)
            changes = Changes()
            tools = _tools(store, changes.tell)
        log = Log()
        log.take_the_libraries()
        opening = _Opening(store, log)
        servers = {agent_key: agent_server(tools, release(), log,
                                           opening.unusable)}
        host_key = _host_key(folder, agent_key, log)
        if host_key is not None:
            servers[host_key] = host_server(tools, release(), log,
                                            changes.listen)
        endpoint = Endpoint(servers, settings.address, settings.port,
                            DEADLINE, settings.hosts)
        try:
            endpoint.start()
        except OSError as error:
            raise _Ended(f"{settings.address}, port {settings.port}: the "
                         f"endpoint cannot be opened ({error.strerror})."
                         ) from error
        log.add("started", release=release(), address=settings.address,
                port=endpoint.port)
        opening.start()
        signal.sigwait(_STOPS)
        # The streams first, or the endpoint would wait for them, and then cut
        # them off.
        changes.end()
        endpoint.stop()
        opening.stop()
        store.close()
        log.add("stopped")
    finally:
        os.close(lock)


def _host_key(folder: Folder, agent_key: str, log: Log) -> str | None:
    """The host's key, made when it is absent, or None where it is refused or
    is the agent's own, by which nobody could tell the two apart. The log is
    told of that, and nothing else stops for it."""
    try:
        with _failing():
            key = keys.made_key(folder.host_key)
        if key == agent_key:
            raise _Ended(f"{folder.host_key}: the key is the agent's own.")
        return key
    except _Ended as refused:
        log.add("host_key_refused", why=str(refused))
        return None


def _tools(store: SqliteStore, changed: Callable[[str], None] = lambda _: None
           ) -> list[Tool]:
    """The tools there are, each over a part of the store that no other has.
    changed is told of each change of what a panel shows, by the ID that the
    panel has of its collection. A collection with no panel tells nobody."""
    def once(definition: Definition) -> Once:
        part = store.part(definition.id)
        return Once(part) if definition.shown is None else \
            Once(part, partial(changed, definition.id))
    return [ScratchPad(Once(store.part(_PAD))), Collections(
        Collection(definition, once(definition))
        for definition in shipped(taken=[_PAD]))]


def check(settings: _Settings) -> None:
    """See that the service answers the agent's key and can use its store."""
    with _failing():
        key = keys.read_key(settings.folder.agent_key)
    try:
        reason = found(_reached(settings.address), settings.port, key)
    except NoAnswer as error:
        raise _Ended(f"{PRODUCT} does not answer at port {settings.port}."
                     ) from error
    if reason is not None:
        why = REASONS.get(reason, REASONS[NONE_OF_THE_OTHERS])
        raise _Ended(f"{PRODUCT} answers, and cannot use its store: {why}.",
                     NO_STORE)
    _say(f"{PRODUCT} answers.")


def keeps(settings: _Settings) -> None:
    """Say what the service keeps for the user, over a store that is never
    opened."""
    folder = settings.folder
    with _failing():
        tools = _tools(SqliteStore(folder.store, _StoreKey(folder), _now))
    *others, last = (each for tool in tools for each in tool.keeps())
    named = f"{', '.join(others)} and {last}" if others else last
    print(f"{PRODUCT} keeps the user's {named}.")


def backup(folder: Folder, to: str) -> None:
    """Write a copy of the store."""
    with _failing():
        folder.look()
        key = keys.read_key(folder.store_key)
        if to == _STREAM:
            with passing(folder.path) as inside:
                made = inside / folder.store.name
                copied(folder.store, key, made)
                with open(made, "rb") as file:
                    shutil.copyfileobj(file, sys.stdout.buffer)
                sys.stdout.buffer.flush()
        else:
            copy = Path(to) / f"{CODE}-{_stamp()}.db"
            with passing(copy.parent) as inside:
                made = inside / copy.name
                copied(folder.store, key, made)
                settle(made, copy)
            _say(f"{copy}: the copy is written.")
    _say(f"It opens with the key in {folder.store_key} alone, which is not "
         f"in it. Keep a copy of that file too, in another place.")


def restore(folder: Folder, copy: str) -> None:
    """Put a copy in the store's place, and set what is there aside."""
    with _failing():
        folder.look()
        lock = folder.lock()
        try:
            key = keys.read_key(folder.store_key)
            with passing(folder.path) as inside:
                new = inside / folder.store.name
                with _read(copy) as file, open(
                        new, "wb", opener=_for_its_owner) as taken:
                    shutil.copyfileobj(file, taken)
                    taken.flush()
                    os.fsync(taken.fileno())
                proved(new, key)
                numbers = _of_what_goes_aside(last_numbers, folder.store, key)
                raised(new, key, numbers or {})
                _of_what_goes_aside(cleared, folder.store, key)
                aside = folder.store.with_name(
                    f"{CODE}.replaced-{_stamp()}.db")
                if put_in_place(new, folder.store, aside):
                    _say(f"{aside}: what the store was until now.")
        finally:
            os.close(lock)
    if numbers is None:
        _say("No store that could be read was here, so the numbers that were "
             "given since the copy was made may be given again.")
    _say("The copy is in the store's place. Start the service again.")


def _of_what_goes_aside(do: Callable[[Path, str], Any], store: Path,
                        key: str) -> Any:
    """Do a thing to a store that is about to be set aside, and give what it
    gives: its last numbers are asked for, so that none is given again, and
    what is kept of its writes is cleared, which nothing would clear there.
    One that cannot be used for what it is itself, as where it is damaged,
    goes as it lies, and gives None. Raises StoreUnavailable where it is only
    another process or a full disk that stands in the way, which the user can
    end first."""
    try:
        return do(store, key)
    except StoreUnavailable as error:
        if error.reason in (IN_USE, DISK_FULL):
            raise
        return None


def _settings(environ: Mapping[str, str]) -> _Settings:
    if not environ.get(DIR):
        raise _Ended(f"{DIR} is not set. It names the folder {PRODUCT} keeps "
                     f"everything in.", GIVEN_WRONG)
    address = environ.get(ADDRESS) or "127.0.0.1"
    try:
        ipaddress.ip_address(address)
    except ValueError:
        raise _Ended(f"{ADDRESS} is not an IP address.", GIVEN_WRONG
                     ) from None
    port = environ.get(PORT) or "8644"
    if not (port.isascii() and port.isdigit() and int(port) <= 65535):
        raise _Ended(f"{PORT} is not a whole number from 0 to 65535.",
                     GIVEN_WRONG)
    hosts = [host.strip() for host in environ.get(HOSTS, "").split(",")]
    return _Settings(Folder(Path(environ[DIR])), address, int(port),
                     tuple(filter(None, hosts)))


class _StoreKey:
    """The store's key, for a file that is about to be opened.

    Here, and nowhere else, a store that is new is told from one that has
    lost a part. A folder with neither a store nor its key is begun, as long
    as this process has found neither there: once it has, or has begun one,
    a folder with neither has lost both, which is told as a missing file. A
    store that was begun is given a key where it has none yet. Any other has
    its key read and no more, so that a key that is lost is told as missing,
    and a file that is lost, which nobody began, as it is opened. What the
    system refuses of the key, its folder too, is told as the key's."""

    def __init__(self, folder: Folder) -> None:
        self._folder = folder
        self._was_there = False

    def __call__(self) -> str:
        store, key = self._folder.store, self._folder.store_key
        try:
            if _there(store) or keys.there(key):
                self._was_there = True
            elif self._was_there:
                raise StoreUnavailable(FILE_MISSING)
            else:
                begin(store)
            given = _first_key(self._folder) if begun(store) else \
                keys.read_key(key)
            self._was_there = True
            return given
        except keys.KeyRefused as refused:
            if refused.why == keys.NOT_MADE and \
                    not isinstance(refused.__cause__, PermissionError):
                # It is the disk that refused the file, and says why.
                raise refused.__cause__ from None
            raise StoreUnavailable(KEY_MISSING if refused.why == keys.MISSING
                                   else KEY_REFUSED) from refused


def _first_key(folder: Folder) -> str:
    """The key of a store that was begun, made where it has none yet. The
    store is given up where none can be, so that a key which is put back there
    later is taken for a lost store's, and not for its own."""
    try:
        return keys.made_key(folder.store_key)
    except keys.KeyRefused:
        if not keys.there(folder.store_key):
            give_up(folder.store)
        raise


def _there(path: Path) -> bool:
    """Whether anything is at path. Raises the system's own error where it
    does not let that be known, which is not to be taken for a no."""
    try:
        os.lstat(path)
    except FileNotFoundError:
        return False
    return True


class _Opening:
    """The opening of the store, in a thread of its own: as the service
    starts, which the log is told of, and again beside each reading of
    whether the store can be used that gives a reason why it cannot."""

    def __init__(self, store: SqliteStore, log: Log) -> None:
        self._store = store
        self._log = log
        self._stopping = threading.Event()
        self._again = threading.Event()
        self._thread = threading.Thread(target=self._run,
                                        name="hudson-opening")

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        """End it, once the opening under way has ended."""
        self._stopping.set()
        self._again.set()
        self._thread.join()

    def unusable(self) -> str | None:
        """Why the store cannot be used, as its last use has it, or None. It
        waits for nothing, and it is the next reading that knows of what the
        opening beside this one finds."""
        reason = self._store.unusable()
        if reason is not None:
            self._again.set()
        return reason

    def _run(self) -> None:
        self._first()
        while True:
            self._again.wait()
            # Before stopping is asked, or a stop that comes between the two
            # would not be heard.
            self._again.clear()
            if self._stopping.is_set():
                return
            with contextlib.suppress(StoreUnavailable):
                self._store.open()

    def _first(self) -> None:
        """Open the store, and tell whether it opened. One that another
        process holds is tried again until it opens or the service is to
        stop."""
        told = None
        while not self._stopping.is_set():
            try:
                self._store.open()
                self._log.add("store_opened")
                return
            except StoreUnavailable as error:
                if error.reason != told:
                    self._log.add("store_unavailable", reason=error.reason,
                                  why=str(error))
                told = error.reason
                if told not in (IN_USE, OPENING):
                    return
            self._stopping.wait(_AGAIN)


@contextlib.contextmanager
def _failing() -> Iterator[None]:
    """End the command by what the folder, a key, a definition, the store or
    the system refuses."""
    try:
        yield
    except (FolderRefused, keys.KeyRefused, DefinitionRefused) as refused:
        raise _Ended(str(refused)) from refused
    except StoreUnavailable as error:
        raise _Ended(f"Nothing was done, since a file of {PRODUCT}'s store "
                     f"cannot be used: {error}.") from error
    except OSError as error:
        raise _Ended(f"{error.filename or 'The command'}: "
                     f"{error.strerror}.") from error


def _read(copy: str) -> BinaryIO:
    return sys.stdin.buffer if copy == _STREAM else open(copy, "rb")


def _for_its_owner(path: str, flags: int) -> int:
    return os.open(path, flags, 0o600)


def _reached(address: str) -> str:
    """The address that a service listening at address is called at: the
    loopback interface's own for one that listens on every interface."""
    at = ipaddress.ip_address(address)
    if at.is_unspecified:
        at = ipaddress.ip_address("127.0.0.1" if at.version == 4 else "::1")
    return f"[{at}]" if at.version == 6 else str(at)


def _now() -> datetime:
    return datetime.now(UTC)


def _stamp() -> str:
    """The time now, as a file's name has it."""
    return _now().strftime("%Y-%m-%dT%H%M%SZ")


def _say(said: str) -> None:
    print(said, file=sys.stderr, flush=True)
