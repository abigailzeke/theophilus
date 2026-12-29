"""The composition root: the one place that wires the service, and its
commands.

  python -m palace serve   runs the service until SIGTERM or SIGINT
  python -m palace check   exits 0 when the clients' keys can be used, the
                           driver is one that can open a memory and the
                           service answers, and tells of the faults it met in
                           the settings
  python -m palace restore <record> <version>
                           makes an earlier version of a moment or of an
                           event, by its ID, or of the instructions current
                           again

Every command needs PALACE_DIR, which names the service's folder, and is the
one module that reads the environment. A command exits with 2 when it is
given wrong and with 1 when it fails.

serve takes the folder's lock, makes the keys of the two clients that are
absent, binds the endpoint and starts to answer. Only then does it open the
memory, so that a memory that takes long to open, or does not, still leaves
an endpoint that says so. A file that another process holds is tried again
until it opens. A run of the consolidation that a stop cut off goes on by
itself once it has. serve ends at once when another service holds the folder,
when a client's key is refused, which the service's log then tells, or when
the endpoint cannot be bound.

restore writes straight to the memory's file, in the same way whether the
service runs or not, and takes no part in the folder's lock. It makes no
folder, no key and no memory, upgrades none, and leaves no line in the
service's log. What it prints holds nothing of what a version says. A moment
and an event are restored by the service's own Python alone, since another may
have other rules for the index of a search, and the instructions, which are in
none, by any."""

import argparse
import ipaddress
import os
import signal
import sys
import threading
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path

from palace import keys
from palace.core import versions
from palace.core.choices import Choices
from palace.core.consolidation import Consolidation, functions
from palace.core.failures import Failure
from palace.core.limits import ProfileTokens
from palace.core.log_entries import LogEntries
from palace.core.memory import Memory
from palace.folder import Folder, FolderRefused
from palace.inbound.mcp_check import answers
from palace.inbound.mcp_server import PATH, McpServer, tell
from palace.inbound.tools import Core
from palace.names import CODE, PRODUCT, release
from palace.outbound.claude_code import ClaudeCode
from palace.outbound.sqlite import SqliteDatabase, driver
from palace.ports.db import (
    IN_USE,
    KEY_MISSING,
    KEY_REFUSED,
    StorageUnavailable,
)
from palace.ports.provider import Provider
from palace.service_log import ServiceLog
from palace.settings import VARIABLE, Fault, Settings, SettingsReader

DIR = "PALACE_DIR"

FAILED = 1
GIVEN_WRONG = 2

# Seconds between two tries at opening a memory that another process holds.
_AGAIN = 1.0


class _ClientRefused(Exception):
    """The key of a client, "host" or "agent", is refused."""

    def __init__(self, client: str, refused: keys.KeyRefused) -> None:
        super().__init__(str(refused))
        self.client = client
        self.why = refused.why


def main(argv: Sequence[str] | None = None,
         environ: Mapping[str, str] = os.environ) -> int:
    parser = argparse.ArgumentParser(
        prog=f"python -m {CODE}",
        description=f"{PRODUCT}, the memory service. {DIR} names its folder.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve", help="run the service")
    commands.add_parser("check", help="exit 0 when the service answers")
    restoring = commands.add_parser(
        "restore", help="make an earlier version current again")
    restoring.add_argument("record", type=_record, help="the ID of a moment "
                           "or of an event, such as moment:3 or event:12, or "
                           "instructions")
    restoring.add_argument("version", type=_number, help="the number of the "
                           "version, from 1")
    given = parser.parse_args(argv)
    if not environ.get(DIR):
        return _ended(f"{DIR} is not set. It names the folder {PRODUCT} "
                      f"keeps everything in.", GIVEN_WRONG)
    folder = Folder(Path(environ[DIR]))
    if given.command == "restore":
        return restore(folder, given.record, given.version)
    return {"serve": serve, "check": check}[given.command](folder, environ)


def serve(folder: Folder, environ: Mapping[str, str]) -> int:
    """Run the service until it is told to stop."""
    try:
        folder.make()
        lock = folder.lock()
    except FolderRefused as refused:
        return _ended(str(refused), FAILED)
    if lock is None:
        return _ended(f"{folder.path}: another service is running on this "
                      f"folder.", FAILED)
    try:
        return _serve(folder, environ)
    finally:
        os.close(lock)


def check(folder: Folder, environ: Mapping[str, str]) -> int:
    """Exit 0 when the service answers the agent's key. What is wrong is
    told as a start tells it: the faults of the settings, which end nothing;
    then a client's key that is refused, which is why the service does not
    start; and then a driver that can open no memory, without which the service
    answers, and does nothing that it is for.

    A service that was running before a slip in the settings goes on with the
    port it had, and is looked for here at the one a start would take."""
    read = SettingsReader(folder.settings, environ).read()
    _faults_said(read.faults)
    try:
        _, agent_key = _client_keys(folder, keys.read_key)
        driver.ready()
    except _ClientRefused as refused:
        return _ended(str(refused), FAILED)
    except StorageUnavailable as error:
        return _ended(f"The memory is unavailable: {error}.", FAILED)
    if not answers(_reached(read.address), read.port, agent_key):
        return _ended(f"{PRODUCT} does not answer at port {read.port}.",
                      FAILED)
    print(f"{PRODUCT} answers.")
    return 0


def restore(folder: Folder, record: str, version: int) -> int:
    """Make a version of a record current again."""
    database = SqliteDatabase(folder.database, lambda: _memory_key(
        folder, keys.read_key))
    try:
        folder.look()
        # What is not there is refused before the file is opened to write.
        database.open_as_it_is(
            lambda unit: versions.found(unit, record, version))
        try:
            current, written = versions.restore(
                database, lambda: datetime.now(UTC), record, version)
        finally:
            database.close()
    except FolderRefused as refused:
        return _ended(str(refused), FAILED)
    except StorageUnavailable as error:
        return _ended(f"The memory is unavailable: {error}. Nothing was "
                      f"restored.", FAILED)
    except Failure as failure:
        return _ended(failure.message, FAILED)
    print(f"{record}: version {current} was written, equal to version "
          f"{version}, and is the current one." if written else
          f"{record}: the current version, {current}, is equal to version "
          f"{version} already. Nothing was written.")
    return 0


def _record(text: str) -> str:
    if not versions.may_be_restored(text):
        raise argparse.ArgumentTypeError(
            "it is the ID of a moment or of an event, such as moment:3 or "
            "event:12, or instructions")
    return text


def _number(text: str) -> int:
    if not (text.isascii() and text.isdigit() and text.strip("0")):
        raise argparse.ArgumentTypeError("it is a whole number from 1")
    return int(text)


def _serve(folder: Folder, environ: Mapping[str, str]) -> int:
    log = ServiceLog(folder.log)
    settings = SettingsReader(folder.settings, environ,
                              lambda faults: _faults_told(log, faults))
    read = settings.read()
    # Whatever starts the service again and again meets the faults of the
    # settings and a refused key each time. A line says so once, until one
    # says that it is over: for a key, that the service has started.
    _faults_told(log, read.faults, starting=True)
    try:
        host_key, agent_key = _client_keys(folder, keys.client_key)
    except _ClientRefused as refused:
        log.add_once("key_refused", "started", client=refused.client,
                     why=refused.why)
        return _ended(str(refused), FAILED)
    database = SqliteDatabase(folder.database, lambda: _memory_key(
        folder, lambda path: keys.memory_key(path, folder.database)))
    # The hour a day starts is read each time it is needed, since it takes
    # effect at once, until the memory keeps one.
    memory = Memory(database, lambda: settings.read().day_start_hour, log)
    providers = _providers(folder, environ, read)
    choices = Choices(settings, providers, log, memory)
    consolidation = Consolidation(database, choices,
                                  functions(read.segment_tokens, ProfileTokens(
                                      agent=read.agent_profile_tokens,
                                      user=read.user_profile_tokens,
                                      parties=read.parties_profile_tokens,
                                      other=read.profile_tokens)), log,
                                  release(), tell)
    stopping = threading.Event()
    # A signal is met by this thread, which may be half-way into its wait and
    # then holds the event's own lock. So another thread sets it.
    for each in (signal.SIGTERM, signal.SIGINT):
        signal.signal(each, lambda *_: threading.Thread(
            target=stopping.set, name="palace-stop").start())
    try:
        server = McpServer(Core(memory, choices, LogEntries(log),
                                consolidation),
                           host_key=host_key, agent_key=agent_key,
                           address=read.address, port=read.port,
                           hosts=read.hosts, release=release())
    except OSError as error:
        return _ended(f"{read.address}, port {read.port}: the endpoint "
                      f"cannot be opened ({error.strerror}).", FAILED)
    _address_told(read)
    server.start()
    print(f"{PRODUCT} answers at http://{_shown(read.address)}:{read.port}"
          f"{PATH}", flush=True)
    opened = _opened(database, stopping)
    if opened:
        consolidation.start()
    log.add("started", release=release(), memory_opened=opened)
    stopping.wait()
    # The run first, so that it takes the end of its call for no failure; then
    # the calls of a model, since what the server waits for may wait for one.
    consolidation.stop()
    for provider in providers.values():
        provider.stop()
    consolidation.join()
    server.stop()
    database.close()
    log.add("stopped", release=release(), memory_opened=opened)
    return 0


def _providers(folder: Folder, environ: Mapping[str, str],
               read: Settings) -> dict[str, Provider]:
    """The providers of this release, by the names that the settings have
    them by. None is given a variable of this service's."""
    theirs = {name: value for name, value in environ.items()
              if not name.startswith(VARIABLE)}
    return {"claude_code": ClaudeCode(read.claude_program,
                                      read.claude_config_dir, theirs,
                                      folder.calls)}


def _faults_told(log: ServiceLog, faults: Sequence[Fault],
                 starting: bool = False) -> None:
    """Tell of what the settings hold that cannot be used, on standard error
    and in the service's log, or tell the log that there is none left."""
    _faults_said(faults)
    refused, mended = "settings_refused", "settings_mended"
    told = [{"why": fault.why, "line": fault.line, "setting": fault.setting}
            for fault in faults]
    if told and starting:
        log.add_once(refused, mended, faults=told)
    elif told:
        log.add(refused, faults=told)
    elif log.stands(refused, mended):
        log.add(mended)


def _faults_said(faults: Sequence[Fault]) -> None:
    for fault in faults:
        _say(fault.said)


def _address_told(read: Settings) -> None:
    """Warn of an address that others can reach."""
    if not ipaddress.ip_address(read.address).is_loopback:
        _say(f"{read.address} is not a loopback address. The keys and the "
             f"messages cross the network to it unencrypted.")


def _client_keys(folder: Folder,
                 key_of: Callable[[Path], str]) -> tuple[str, str]:
    """The host's key and the agent's, each as key_of gives it."""
    held = {}
    for client, path in (("host", folder.host_key),
                         ("agent", folder.agent_key)):
        try:
            held[client] = key_of(path)
            if held["host"] == held.get("agent"):
                raise keys.KeyRefused(
                    path, keys.SAME_AS_HOSTS,
                    "the key is the host's, and each client has its own")
        except keys.KeyRefused as refused:
            raise _ClientRefused(client, refused) from refused
    return held["host"], held["agent"]


def _memory_key(folder: Folder, key_of: Callable[[Path], str]) -> str:
    """The memory's key, as key_of gives it."""
    try:
        return key_of(folder.memory_key)
    except keys.KeyRefused as refused:
        raise StorageUnavailable(
            KEY_MISSING if refused.why == keys.MISSING else KEY_REFUSED,
            refused.reason) from refused


def _opened(database: SqliteDatabase, stopping: threading.Event) -> bool:
    """Open the memory, and return whether it opened. One that another
    process holds is tried again until it opens or the service is to
    stop."""
    waited = False
    while not stopping.is_set():
        try:
            database.open()
            return True
        except StorageUnavailable as error:
            if error.reason != IN_USE:
                _say(f"The memory did not open: {error}. The service answers "
                     f"without it. Put right what is wrong, and start the "
                     f"service again.")
                return False
            if not waited:
                _say(f"The memory is not open yet: {error}. The service "
                     f"answers without it, and tries again until it opens.")
            waited = True
        stopping.wait(_AGAIN)
    return False


def _reached(address: str) -> str:
    """The address a service listening at address is called at: the loopback
    interface's own for one that listens on every interface."""
    at = ipaddress.ip_address(address)
    if not at.is_unspecified:
        return address
    return "127.0.0.1" if at.version == 4 else "::1"


def _shown(address: str) -> str:
    return f"[{address}]" if ":" in address else address


def _say(sentence: str) -> None:
    print(sentence, file=sys.stderr, flush=True)


def _ended(sentence: str, code: int) -> int:
    _say(sentence)
    return code
