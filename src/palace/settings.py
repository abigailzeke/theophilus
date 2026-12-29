"""The service's settings, by the settings port.

Each is taken from its variable, else from settings.json in the service's
folder, else from its default. A variable is the setting's name in capitals
after PALACE_, and one set to nothing counts as unset. The file is one
object by the settings' names, with JSON's own types; as a variable, hosts
is separated by commas.

  address            where the endpoint listens, an IP address
  port               the port it listens on
  hosts              further values of Host it answers to, each a host or a
                     host:port
  day_start_hour     the hour a day starts, from 0 to 23, until the memory
                     keeps one of its own, with its first episode
  provider           the provider of the memory's model
  model              the model of that provider, by the name it goes by
                     there, or null for the provider's own
  providers          for each provider, by its name, an object of its address
                     and its model
  claude_program     Claude Code's program, by its name or its whole path
  claude_config_dir  the folder of Claude Code's sign-in, or none for its own
  segment_tokens     the most tokens of a segment, from 500 to 1590
  agent_profile_tokens, user_profile_tokens, parties_profile_tokens,
  profile_tokens     the most tokens of the agent's profile, of the user's, of
                     that of the two together and of any other, each from 500
                     to 7000

A model stands in the file in one place, with its provider, so that each
provider keeps its own, and its variable sets that of whichever provider is
the current one. providers has no variable.

What cannot be used stops nothing, and changes nothing. A file that is not
one JSON object, a name that is no setting and a value that does not fit are
each a Fault, and whatever of the file cannot be used leaves the value that
the file gave last, which at a start is none. A variable that does not fit
leaves what the file says.

The file is looked at by each read and read again when it has changed, so
that a setting which takes effect at once does so without a start.

One function here writes the file, under the lock of the file settings.lock
beside it, which every other process that writes it takes too. It never
writes over a file that has a fault, nor over what somebody who takes no
lock, as a person with an editor, has changed meanwhile."""

import contextlib
import fcntl
import ipaddress
import json
import os
import re
import threading
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, NamedTuple

from palace.ports.files import file_used
from palace.ports.settings import (
    BY_DEFAULT,
    BY_FILE,
    BY_VARIABLE,
    DoesNotFit,
    Setting,
    SettingsUnreadable,
)
from palace.whole_file import write_whole

VARIABLE = "PALACE_"

# The longest name of a model, in characters.
MODEL_NAME = 200

# A host, which half of a surrogate pair is in none of.
_HOST = re.compile(r"[^\s,/@\ud800-\udfff]+")


UNREADABLE = "unreadable"
DAMAGED = "damaged"
UNKNOWN_NAME = "unknown_name"
DOES_NOT_FIT = "does_not_fit"


@dataclass(frozen=True)
class Fault:
    """Something of the settings that cannot be used. why is one of the
    words above and said is a sentence. line is the file's, and setting
    names the one that is meant, each None when there is none. of says
    whether it is a fault of the file or of a variable, by the port's
    words."""

    why: str
    said: str
    line: int | None = None
    setting: str | None = None
    of: str = BY_FILE


@dataclass(frozen=True)
class Settings:
    """The settings that hold, what each is set by, and the faults of the
    variables and of the file as it is."""

    address: str
    port: int
    hosts: tuple[str, ...]
    day_start_hour: int
    provider: str
    model: str | None
    providers: Mapping[str, Mapping[str, Any]]
    claude_program: str
    claude_config_dir: str | None
    segment_tokens: int
    agent_profile_tokens: int
    user_profile_tokens: int
    parties_profile_tokens: int
    profile_tokens: int
    set_by: Mapping[str, str]
    faults: tuple[Fault, ...] = ()

    def setting(self, name: str) -> Setting | None:
        """The setting of a name, or None where the name is no setting's."""
        if name not in _SETTINGS:
            return None
        return Setting(getattr(self, name), _SETTINGS[name].default,
                       self.set_by[name])


class _Setting(NamedTuple):
    """How one setting is read: its default, what it is in words, what
    takes a value of the file, and what turns a variable's text into one,
    None where it has no variable. Either raises ValueError for a value that
    does not fit.

    in_file is false for one that the file does not hold under its own name.
    within has the settings of an object that holds others, by their names,
    each of which is then read by itself."""

    default: Any
    is_: str
    taken: Callable[[Any], Any]
    written: Callable[[str], Any] | None
    in_file: bool = True
    within: Mapping[str, "_Setting"] | None = None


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


def _object(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError
    return value


def _web_address(value: Any) -> str:
    if not isinstance(value, str) or not re.fullmatch(
            r"https?://[^\s/\ud800-\udfff][^\s\ud800-\udfff]*", value):
        raise ValueError
    return value


def _model(value: Any) -> str | None:
    """The name of a model, which a program may be given as an argument: one
    that it could take for a flag, or for two, is none."""
    if value is not None and not (
            isinstance(value, str) and 1 <= len(value) <= MODEL_NAME and
            value.isprintable() and " " not in value and value[0] != "-"):
        raise ValueError
    return value


def _provider(value: Any) -> str:
    if not isinstance(value, str) or value not in PROVIDERS:
        raise ValueError
    return value


def _path(value: Any) -> str:
    """A whole path, since a program is started in another folder than this
    service's."""
    if not isinstance(value, str) or not os.path.isabs(value) or \
            "\0" in value:
        raise ValueError
    # Raises a ValueError where no path can hold the characters.
    os.fsencode(value).decode("utf-8")
    return value


def _program(value: Any) -> str:
    if isinstance(value, str) and re.fullmatch(r"[\w.+-]+", value) and \
            value[0] != "-":
        return value
    return _path(value)


def _of_a_profile(default: int) -> _Setting:
    """How the most tokens of a profile are read, whosever it is."""
    return _Setting(default, "a whole number from 500 to 7000",
                    _whole(500, 7000), _digits)


_MODEL_IS = (f"the name of a model, of 1 to {MODEL_NAME} characters with no "
             f"space among them and no hyphen before them")

# What a provider's own object may hold.
_OF_A_PROVIDER = {
    "address": _Setting(None, "an address that begins with http:// or "
                              "https://", _web_address, None),
    "model": _Setting(None, _MODEL_IS, _model, None),
}

# The providers of this release, by the names that the file has them by. The
# first is the default.
PROVIDERS = {
    "claude_code": _Setting({}, "an object of a provider's settings",
                            _object, None, within=_OF_A_PROVIDER),
}

_SETTINGS = {
    "address": _Setting("127.0.0.1", "an IP address", _address, str),
    "port": _Setting(8643, "a whole number from 1 to 65535",
                     _whole(1, 65535), _digits),
    "hosts": _Setting((), "a list of hosts, each a host or a host:port",
                      _hosts, lambda text: [host.strip() for host in
                                            text.split(",")]),
    "day_start_hour": _Setting(4, "a whole number from 0 to 23",
                               _whole(0, 23), _digits),
    "provider": _Setting("claude_code", "the name of a provider that this "
                                        "release has", _provider, str),
    "model": _Setting(None, _MODEL_IS, _model, str, in_file=False),
    "providers": _Setting({}, "an object of providers by their names",
                          _object, None, within=PROVIDERS),
    "claude_program": _Setting("claude", "the name of a program or its "
                                         "whole path", _program, str),
    "claude_config_dir": _Setting(None, "the whole path of a folder", _path,
                                  str),
    "segment_tokens": _Setting(1500, "a whole number from 500 to 1590",
                               _whole(500, 1590), _digits),
    "agent_profile_tokens": _of_a_profile(4000),
    "user_profile_tokens": _of_a_profile(4000),
    "parties_profile_tokens": _of_a_profile(6000),
    "profile_tokens": _of_a_profile(2000),
}

_IN_FILE = {name: each for name, each in _SETTINGS.items() if each.in_file}


class _Moved(Exception):
    """Somebody changed the file while it was being written anew."""


class SettingsReader:
    """Reads the settings from the environment's variables and the file at
    path, and changes what the file holds. The settings it gives carry their
    faults. told is given those that are left each time that the file has
    changed since the first read, when it has any or a change took one away:
    none at all, once all is mended."""

    def __init__(self, path: Path, environ: Mapping[str, str],
                 told: Callable[[tuple[Fault, ...]], None] =
                 lambda faults: None) -> None:
        self._path = Path(path)
        self._told = told
        self._guard = threading.Lock()
        self._variables, self._wrong = _from_variables(environ)
        # What the file gave at the last read, by the settings' names, the
        # settings that this made, and the file's state then.
        self._given: dict[str, Any] = {}
        self._running: Settings | None = None
        self._seen: Any = None

    def read(self) -> Settings:
        with self._guard:
            seen = self._state()
            if self._running is None or seen != self._seen:
                _, self._given, faults = self._look(self._given)
                before, self._seen = self._running, seen
                self._running = self._made((*faults, *self._wrong))
                if before and (faults or
                               before.faults != self._running.faults):
                    self._told(self._running.faults)
            return self._running

    def read_whole(self) -> Settings:
        """The settings, where the file has no fault. One of a variable
        refuses nothing, since what the file says then holds."""
        held = self.read()
        _refuse([fault for fault in held.faults if fault.of == BY_FILE])
        return held

    def change(self, changes: Mapping[str, Any]) -> list[str]:
        """Set each of these settings to a value, or for None take it out of
        the file, and return the names of those that this changed."""
        for name, value in changes.items():
            try:
                if value is not None:
                    _SETTINGS[name].taken(value)
            except ValueError:
                raise DoesNotFit(
                    f"{name} is not {_SETTINGS[name].is_}.") from None

        def changed(held: dict[str, Any]) -> list[str]:
            # The model last: it is that of the provider chosen beside it.
            return [name for name in sorted(changes, key="model".__eq__)
                    if _put(held, self._place(name, held), changes[name])]

        return self._rewritten(changed)

    def _place(self, name: str, held: Mapping[str, Any]) -> tuple[str, ...]:
        """Where a setting stands in what the file holds, by the names on the
        way to it."""
        if name != "model":
            return (name,)
        provider = self._variables.get("provider") or held.get(
            "provider", _SETTINGS["provider"].default)
        return ("providers", provider, "model")

    def _rewritten(self, change: Callable[[dict[str, Any]], list[str]]
                   ) -> list[str]:
        """Have change change what the file holds, and write that whole in
        its place, unless it changed nothing. Returns what change does. The
        one writer of the file. Raises SettingsUnreadable for a file with a
        fault, and StorageUnavailable."""
        with file_used("their file cannot be written"), self._locked():
            while True:
                seen = self._state()
                held, _, faults = self._look({})
                _refuse(faults)
                changed = change(held)
                if not changed:
                    return changed

                def still_the_same() -> None:
                    if self._state() != seen:
                        raise _Moved

                # Whoever edits the file by hand takes no lock. What they
                # changed meanwhile is read, and changed in its turn.
                with contextlib.suppress(_Moved):
                    write_whole(self._path, (json.dumps(
                        held, ensure_ascii=False, indent=2) + "\n").encode(
                            "utf-8"), still_the_same)
                    return changed

    @contextlib.contextmanager
    def _locked(self) -> Iterator[None]:
        """Hold the file's lock, waiting for whoever holds it. The system
        lets go of it when the process ends, however it ends."""
        descriptor = os.open(self._path.with_suffix(".lock"),
                             os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX)
            yield
        finally:
            os.close(descriptor)

    def _state(self) -> Any:
        """What changes whenever the file does, looked at before the file is
        read, so that a change during the read is seen by the next."""
        try:
            found = os.stat(self._path)
        except OSError as error:
            return error.errno
        return (found.st_ino, found.st_size, found.st_mtime_ns,
                found.st_ctime_ns)

    def _made(self, faults: tuple[Fault, ...]) -> Settings:
        """The settings, by what the variables and the file give."""
        held = {name: (each.default, BY_DEFAULT)
                for name, each in _SETTINGS.items()}
        for by, given in ((BY_FILE, self._given),
                          (BY_VARIABLE, self._variables)):
            held.update({name: (value, by) for name, value in given.items()})
        of_provider = held["providers"][0].get(held["provider"][0], {})
        if "model" in of_provider and "model" not in self._variables:
            held["model"] = of_provider["model"], BY_FILE
        return Settings(**{name: value for name, (value, _) in held.items()},
                        set_by={name: by for name, (_, by) in held.items()},
                        faults=faults)

    def _look(self, before: dict[str, Any]
              ) -> tuple[dict[str, Any], dict[str, Any], list[Fault]]:
        """What the file holds, as it is; what it gives of the settings, by
        their names, with what it gave before in place of what it gives
        wrongly; and its faults, in the order of its lines."""
        file = self._path.name
        try:
            text = self._path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return {}, {}, []
        except OSError as error:
            return {}, before, [Fault(
                UNREADABLE, f"{file} cannot be read ({error.strerror}).")]
        except UnicodeDecodeError:
            return {}, before, [Fault(DAMAGED,
                                      f"{file} is not text in UTF-8.")]
        try:
            held = json.loads(text)
        except json.JSONDecodeError as error:
            return {}, before, [Fault(
                DAMAGED, f"{file}, line {error.lineno}: this is not JSON.",
                error.lineno)]
        except (ValueError, RecursionError):
            return {}, before, [Fault(DAMAGED, f"{file} is not JSON that can "
                                               f"be read.")]
        if not isinstance(held, dict):
            return {}, before, [Fault(
                DAMAGED, f"{file}, line 1: the settings are one JSON "
                         f"object.", 1)]
        faults: list[Fault] = []

        def refused(why: str, place: tuple[str, ...], said: str) -> None:
            line = _line_of(place, text)
            faults.append(Fault(
                why, f"{file}, line {line}: {said}.", line,
                place[0] if why == DOES_NOT_FIT else None))

        return held, _taken(held, _IN_FILE, before, refused), faults


def _from_variables(environ: Mapping[str, str]
                    ) -> tuple[dict[str, Any], list[Fault]]:
    """What the variables give, by the settings' names, and their faults."""
    given, faults = {}, []
    for name, setting in _SETTINGS.items():
        text = environ.get(f"{VARIABLE}{name.upper()}", "").strip()
        if not text or setting.written is None:
            continue
        try:
            given[name] = setting.taken(setting.written(text))
        except ValueError:
            faults.append(Fault(
                DOES_NOT_FIT, f"{VARIABLE}{name.upper()} is not "
                              f"{setting.is_}.", setting=name,
                of=BY_VARIABLE))
    return given, faults


def _taken(held: Mapping[str, Any], settings: Mapping[str, _Setting],
           before: Mapping[str, Any],
           refused: Callable[[str, tuple[str, ...], str], None],
           inside: tuple[str, ...] = ()) -> dict[str, Any]:
    """What an object of the file gives of these settings, with what it gave
    before in place of what does not fit. refused is told of all that cannot
    be used: why, the names on the way to it, and what is wrong with it."""
    given = {}
    for name, value in held.items():
        place = (*inside, name)
        setting = settings.get(name)
        if setting is None:
            of = f" of {'.'.join(inside)}" if inside else ""
            refused(UNKNOWN_NAME, place,
                    f"{json.dumps(name)} is no setting{of}")
            continue
        try:
            given[name] = setting.taken(value)
        except ValueError:
            refused(DOES_NOT_FIT, place,
                    f"{'.'.join(place)} is not {setting.is_}")
            if name in before:
                given[name] = before[name]
            continue
        if setting.within is not None:
            given[name] = _taken(value, setting.within, before.get(name, {}),
                                 refused, place)
    return given


def _refuse(faults: Sequence[Fault]) -> None:
    """Refuse a file that has faults, by the line of the first."""
    if faults:
        raise SettingsUnreadable(faults[0].line)


def _put(held: dict[str, Any], place: tuple[str, ...], value: Any) -> bool:
    """Set the value at a place of what the file holds, or for None take out
    what is there, and return whether that changed anything."""
    *inside, name = place
    for each in inside:
        if each not in held and value is None:
            return False
        held = held.setdefault(each, {})
    if value is None:
        return held.pop(name, ...) is not ...
    changed = name not in held or held[name] != value
    held[name] = value
    return changed


# What tells where a name of a JSON text stands: its strings, what holds others
# and what ends that, and the colon after a name.
_MARK = re.compile(r'"(?:[^"\\]|\\.)*"|[][{}:]')


def _line_of(place: tuple[str, ...], text: str) -> int:
    """The line of the file's text on which the name at a place stands. Of a
    name that is given twice it is the last, whose value holds."""
    line, inside, name, start = 1, [], None, 0
    for mark in _MARK.finditer(text):
        found = mark[0]
        if found[0] == '"':
            name, start = json.loads(found), mark.start()
        elif found == ":":
            if (*inside[1:], name) == place:
                line = text.count("\n", 0, start) + 1
        elif found in "[{":
            inside.append(name)
        else:
            inside.pop()
    return line
