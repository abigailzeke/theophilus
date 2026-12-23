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

What cannot be used stops nothing. A file that is not one JSON object, a
name that is no setting and a value that does not fit are each a fault, a
sentence that names the file's line or the variable, and the setting is
taken from the next of its places. Nothing here writes the file.

The file is read afresh by each read, so that a setting which takes effect
at once does so without a start."""

import ipaddress
import json
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, NamedTuple

VARIABLE = "PALACE_"

_HOST = re.compile(r"[^\s,/@]+")


@dataclass(frozen=True)
class Settings:
    """The settings as one read found them, and the faults it met."""

    address: str
    port: int
    hosts: tuple[str, ...]
    day_start_hour: int
    faults: tuple[str, ...] = ()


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
    path."""

    def __init__(self, path: Path, environ: Mapping[str, str]) -> None:
        self._path = Path(path)
        self._variables = {
            name: environ[f"{VARIABLE}{name.upper()}"].strip()
            for name in _SETTINGS
            if environ.get(f"{VARIABLE}{name.upper()}", "").strip()}

    def read(self) -> Settings:
        values = {name: each.default for name, each in _SETTINGS.items()}
        faults = self._from_file(values)
        for name, text in self._variables.items():
            setting = _SETTINGS[name]
            try:
                values[name] = setting.taken(setting.written(text))
            except ValueError:
                faults.append(f"{VARIABLE}{name.upper()} is not "
                              f"{setting.is_}.")
        return Settings(**values, faults=tuple(faults))

    def _from_file(self, values: dict[str, Any]) -> list[str]:
        """Put the file's values in values, and return its faults."""
        file = self._path.name
        try:
            text = self._path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return []
        except OSError as error:
            return [f"{file} cannot be read ({error.strerror})."]
        except UnicodeDecodeError:
            return [f"{file} is not text in UTF-8."]
        try:
            held = json.loads(text)
        except json.JSONDecodeError as error:
            return [f"{file}, line {error.lineno}: this is not JSON."]
        except (ValueError, RecursionError):
            return [f"{file} is not JSON that can be read."]
        if not isinstance(held, dict):
            return [f"{file}, line 1: the settings are one JSON object."]
        faults = []
        for name, value in held.items():
            where = f"{file}, line {_line_of(name, text)}"
            if name not in _SETTINGS:
                faults.append(f"{where}: {json.dumps(name)} is no setting.")
                continue
            try:
                values[name] = _SETTINGS[name].taken(value)
            except ValueError:
                faults.append(f"{where}: {name} is not "
                              f"{_SETTINGS[name].is_}.")
        return faults


def _line_of(name: str, text: str) -> int:
    """The line of the file's text that name is on, as a name of its
    object; 1 when it is written in a form that is not found."""
    for written in (json.dumps(name), json.dumps(name, ensure_ascii=False)):
        found = re.search(re.escape(written) + r"\s*:", text)
        if found:
            return text.count("\n", 0, found.start()) + 1
    return 1
