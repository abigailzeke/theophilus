"""The composition root: the one place that wires the service, and its
commands.

  python -m palace serve   runs the service until SIGTERM or SIGINT
  python -m palace check   exits 0 when the service answers

Every command needs PALACE_DIR, which names the service's folder, and is the
one module that reads the environment. A command exits with 2 when it is
given wrong and with 1 when it fails.

serve takes the folder's lock, makes the keys of the two clients that are
absent, binds the endpoint and starts to answer. Only then does it open the
memory, so that a memory that takes long to open, or does not, still leaves
an endpoint that says so. It ends at once when another service holds the
folder, when a client's key is refused, or when the endpoint cannot be
bound."""

import argparse
import ipaddress
import os
import signal
import sys
import threading
from collections.abc import Mapping, Sequence
from pathlib import Path

from palace import keys
from palace.core.memory import Memory
from palace.folder import Folder, FolderRefused
from palace.inbound.mcp_check import answers
from palace.inbound.mcp_server import PATH, McpServer
from palace.names import CODE, PRODUCT, release
from palace.outbound.sqlite import SqliteDatabase
from palace.ports.db import KEY_MISSING, KEY_REFUSED, StorageUnavailable
from palace.service_log import ServiceLog
from palace.settings import Settings, SettingsReader

DIR = "PALACE_DIR"

FAILED = 1
GIVEN_WRONG = 2


def main(argv: Sequence[str] | None = None,
         environ: Mapping[str, str] = os.environ) -> int:
    parser = argparse.ArgumentParser(
        prog=f"python -m {CODE}",
        description=f"{PRODUCT}, the memory service. {DIR} names its folder.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve", help="run the service")
    commands.add_parser("check", help="exit 0 when the service answers")
    command = parser.parse_args(argv).command
    if not environ.get(DIR):
        return _ended(f"{DIR} is not set. It names the folder {PRODUCT} "
                      f"keeps everything in.", GIVEN_WRONG)
    folder = Folder(Path(environ[DIR]))
    settings = SettingsReader(folder.settings, environ)
    return {"serve": serve, "check": check}[command](folder, settings)


def serve(folder: Folder, settings: SettingsReader) -> int:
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
        return _serve(folder, settings)
    finally:
        os.close(lock)


def check(folder: Folder, settings: SettingsReader) -> int:
    """Exit 0 when the service answers the agent's key."""
    try:
        key = keys.read_key(folder.agent_key)
    except keys.KeyRefused as refused:
        return _ended(str(refused), FAILED)
    read = settings.read()
    if not answers(_reached(read.address), read.port, key):
        return _ended(f"{PRODUCT} does not answer at port {read.port}.",
                      FAILED)
    print(f"{PRODUCT} answers.")
    return 0


def _serve(folder: Folder, settings: SettingsReader) -> int:
    read = settings.read()
    for fault in read.faults:
        _say(fault)
    log = ServiceLog(folder.log)
    database = SqliteDatabase(folder.database, lambda: _memory_key(folder))
    stopping = threading.Event()
    for each in (signal.SIGTERM, signal.SIGINT):
        signal.signal(each, lambda *_: stopping.set())
    try:
        server = _server(folder, settings, read, database)
    except (keys.KeyRefused, OSError) as error:
        return _ended(str(error) if isinstance(error, keys.KeyRefused) else
                      f"{read.address}, port {read.port}: the endpoint "
                      f"cannot be opened ({error.strerror}).", FAILED)
    server.start()
    print(f"{PRODUCT} answers at http://{_shown(read.address)}:{read.port}"
          f"{PATH}", flush=True)
    opened = _opened(database)
    log.add("started", release=release(), memory_opened=opened)
    stopping.wait()
    server.stop()
    database.close()
    log.add("stopped", release=release(), memory_opened=opened)
    return 0


def _server(folder: Folder, settings: SettingsReader, read: Settings,
            database: SqliteDatabase) -> McpServer:
    host_key = keys.client_key(folder.host_key)
    agent_key = keys.client_key(folder.agent_key)
    if host_key == agent_key:
        raise keys.KeyRefused(folder.agent_key,
                              "the host's key and the agent's are the same")
    # The hour a day starts is read each time it is needed, since it takes
    # effect at once.
    memory = Memory(database, lambda: settings.read().day_start_hour)
    return McpServer(memory, host_key=host_key, agent_key=agent_key,
                     address=read.address, port=read.port, hosts=read.hosts,
                     release=release())


def _memory_key(folder: Folder) -> str:
    try:
        return keys.memory_key(folder.memory_key, folder.database)
    except keys.KeyRefused as refused:
        raise StorageUnavailable(
            KEY_REFUSED if folder.memory_key.exists() else KEY_MISSING,
            refused.reason) from refused


def _opened(database: SqliteDatabase) -> bool:
    """Open the memory, and return whether it opened."""
    try:
        database.open()
        return True
    except StorageUnavailable as error:
        _say(f"The memory did not open: {error}. The service answers without "
             f"it. Put right what is wrong, and start the service again.")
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
