"""The service's settings.

Each is taken from its variable, else from settings.json in the service's
folder, else from its default. A variable is the setting's name in capitals
after PALACE_, and one set to nothing counts as unset. The file is one flat
object by the settings' names, with JSON's own types; as a variable, hosts
is separated by commas.

  address          where the endpoint listens, an IP address
  port             the port it listens on
  hosts            further values of Host it answers to, each a host or a
                   host:port
  day_start_hour   the hour a day starts, from 0 to 23

What cannot be used stops nothing, and changes nothing. A file that is not
one JSON object, a name that is no setting and a value that does not fit are
each a Fault, and whatever of the file cannot be used leaves the value that
is running, which at a start is the default. A variable that does not fit
leaves what the file says. Nothing here writes the file.

The file is looked at by each read and read again when it has changed, so
that a setting which takes effect at once does so without a start."""

import ipaddress
import json
import os
import re
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, NamedTuple

VARIABLE = "PALACE_"

_HOST = re.compile(r"[^\s,/@]+")


UNREADABLE = "unreadable"
DAMAGED = "damaged"
UNKNOWN_NAME = "unknown_name"
DOES_NOT_FIT = "does_not_fit"


@dataclass(frozen=True)
class Fault:
    """Something of the settings that cannot be used. why is one of the
    words above and said is a sentence. line is the file's, and setting
    names the one that is meant, each None when there is none."""

    why: str
    said: str
    line: int | None = None
    setting: str | None = None


@dataclass(frozen=True)
class Settings:
    """The settings that hold, and the faults of the variables and of the
    file as it is."""

    address: str
    port: int
    hosts: tuple[str, ...]
    day_start_hour: int
    faults: tuple[Fault, ...] = ()


class _Setting(NamedTuple):
    """How one setting is read: its default, what it is in words, what
    takes a value of the file, and what turns a variable's text into one.
    Either raises ValueError for a value that does not fit."""

    default: Any
    is_: str
    taken: Callable[[Any], Any]
    written: Callable[[str], Any]


def _whole(least: int, most: int) -> Callable[[Any], int]:
    def taken(value: Any) -> int:
        if type(value) is not int or not least <= value <= most:
            raise ValueError
        return value
    return taken


def _digits(text: str) -> int:
    if not re.fullmatch(r"[0-9]{1,9}", text):
        raise ValueError
    return int(text)


def _address(value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError
    return str(ipaddress.ip_address(value))


def _hosts(value: Any) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(
            isinstance(host, str) and _HOST.fullmatch(host)
            for host in value):
        raise ValueError
    return tuple(value)


_SETTINGS = {
    "address": _Setting("127.0.0.1", "an IP address", _address, str),
    "port": _Setting(8643, "a whole number from 1 to 65535",
                     _whole(1, 65535), _digits),
    "hosts": _Setting((), "a list of hosts, each a host or a host:port",
                      _hosts, lambda text: [host.strip() for host in
                                            text.split(",")]),
    "day_start_hour": _Setting(4, "a whole number from 0 to 23",
                               _whole(0, 23), _digits),
}


class SettingsReader:
    """Reads the settings from the environment's variables and the file at
    path. The settings it gives carry their faults. told is given those
    that are left each time that the file has changed since the first read,
    when it has any or a change took one away: none at all, once all is
    mended."""

    def __init__(self, path: Path, environ: Mapping[str, str],
                 told: Callable[[tuple[Fault, ...]], None] =
                 lambda faults: None) -> None:
        self._path = Path(path)
        self._told = told
        self._guard = threading.Lock()
        self._variables = {
            name: environ[f"{VARIABLE}{name.upper()}"].strip()
            for name in _SETTINGS
            if environ.get(f"{VARIABLE}{name.upper()}", "").strip()}
        # The settings of the last read, and the file's state at it.
        self._running: Settings | None = None
        self._seen: Any = None

    def read(self) -> Settings:
        with self._guard:
            seen = self._state()
            if self._running is None or seen != self._seen:
                running = {name: getattr(self._running, name, each.default)
                           for name, each in _SETTINGS.items()}
                values, faults = self._from_file(running)
                variables = self._from_variables(values)
                before, self._seen = self._running, seen
                self._running = Settings(
                    **values, faults=(*faults, *variables))
                if before and (faults or
                               before.faults != self._running.faults):
                    self._told(self._running.faults)
            return self._running

    def _state(self) -> Any:
        """What changes whenever the file does, looked at before the file is
        read, so that a change during the read is seen by the next."""
        try:
            found = os.stat(self._path)
        except OSError as error:
            return error.errno
        return (found.st_ino, found.st_size, found.st_mtime_ns,
                found.st_ctime_ns)

    def _from_variables(self, values: dict[str, Any]) -> list[Fault]:
        """Put the variables' values in values, and return their faults."""
        faults = []
        for name, text in self._variables.items():
            setting = _SETTINGS[name]
            try:
                values[name] = setting.taken(setting.written(text))
            except ValueError:
                faults.append(Fault(
                    DOES_NOT_FIT, f"{VARIABLE}{name.upper()} is not "
                                  f"{setting.is_}.", setting=name))
        return faults

    def _from_file(self, running: dict[str, Any]
                   ) -> tuple[dict[str, Any], list[Fault]]:
        """The values the file gives, with the default of what it leaves
        out and the running value of what it gives wrongly, and its
        faults."""
        file = self._path.name
        defaults = {name: each.default for name, each in _SETTINGS.items()}
        try:
            text = self._path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return defaults, []
        except OSError as error:
            return running, [Fault(UNREADABLE, f"{file} cannot be read "
                                               f"({error.strerror}).")]
        except UnicodeDecodeError:
            return running, [Fault(DAMAGED, f"{file} is not text in UTF-8.")]
        try:
            held = json.loads(text)
        except json.JSONDecodeError as error:
            return running, [Fault(
                DAMAGED, f"{file}, line {error.lineno}: this is not JSON.",
                error.lineno)]
        except (ValueError, RecursionError):
            return running, [Fault(DAMAGED, f"{file} is not JSON that can "
                                            f"be read.")]
        if not isinstance(held, dict):
            return running, [Fault(
                DAMAGED, f"{file}, line 1: the settings are one JSON "
                         f"object.", 1)]
        values, faults = defaults, []
        for name, value in held.items():
            line = _line_of(name, text)
            where = f"{file}, line {line}"
            if name not in _SETTINGS:
                faults.append(Fault(
                    UNKNOWN_NAME,
                    f"{where}: {json.dumps(name)} is no setting.", line))
                continue
            try:
                values[name] = _SETTINGS[name].taken(value)
            except ValueError:
                values[name] = running[name]
                faults.append(Fault(
                    DOES_NOT_FIT,
                    f"{where}: {name} is not {_SETTINGS[name].is_}.", line,
                    name))
        return values, faults


def _line_of(name: str, text: str) -> int:
    """The line of the file's text that name is on, as a name of its
    object; 1 when it is written in a form that is not found."""
    for written in (json.dumps(name), json.dumps(name, ensure_ascii=False)):
        found = re.search(re.escape(written) + r"\s*:", text)
        if found:
            return text.count("\n", 0, found.start()) + 1
    return 1
