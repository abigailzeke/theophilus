"""User settings: the class that reads and writes the Settings file.

The Settings file is kept in a directory of its own, apart from the
Workspace. It holds the user's settings, the MCP server list and the
grants.

- The names: the user's and the agent's, each saved only once the user
  confirms it, through Naming. Until then the agent's name is a default
  label the App shows and the file never holds.
- every_shell_command: true while the setting that allows every shell
  command is on. Written only while it is on, and off when absent, so a
  file written before it still reads.
- models: for each role of the Provider port's ROLES that the user gave a
  model, the model's name, as {"conversation": "opus"}. A role it does not
  hold, or holds as null, is "Default", the user's choice of none; null
  is never written. Written only while it holds a role; when absent, every
  role is "Default", so a file written before it still reads and is not
  rewritten until the user changes something. A model's name is 1 to
  MODEL_NAME_LENGTH printable ASCII characters with no space, not
  starting with "-", so it is never read as an argument of its own.
- connectors: the account's connectors as the user chose them, true or
  false. Written only once the user has chosen, so until then the
  deployment's value stands, and a file written before it still reads.
- paced_bubbles: whether the App pauses between a reply's messages, true
  or false. Written only once the user has chosen; until then it is on,
  and a file written before it still reads.
- The MCP server list, which the Provider port reads through User
  settings: a list of JSON objects, stored and returned as given. It is
  changed one server at a time, under the file's lock. add_mcp_server
  appends one unless a server of the list has its name, trimmed and in
  any case; remove_mcp_server removes the one of a name. Each entry is
  kept as given, so an environment variable's value is written once and
  read back only by the provider's adapter, which hands the list to the
  provider.
- The grants, which Guardrails reads and saves through it: a list of
  JSON objects, each of a fixed shape for its kind, checked when the file
  is read. A grant holds its ID, its tool, and its subject under the field
  its kind names:

  {"id", "tool": "Bash", "family"}    a family of commands
  {"id", "tool": "Write", "path"}     the file at one path
  {"id", "tool": "Edit", "path"}
  {"id", "tool": "Read", "path"}
  {"id", "tool": "WebFetch", "host"}  one host
  {"id", "tool": "WebSearch"}         the tool
  {"id", "tool": "mcp__<s>__<t>"}     a tool of an External MCP server

  An ID is 32 hexadecimal digits, made at random when the grant is
  saved, and the grant is removed by it. A grant of an unknown shape is
  kept in the file as is, and covers nothing. Adding and removing grants
  read and write the file under its lock, so two answers given at once
  both survive, and a grant whose tool and subject are already saved is
  not saved twice.
- Any other key, such as one that a later version wrote or one mistyped
  by hand: Settings holds it under unknown, nothing reads it, and every
  save writes it back as it is, of whatever shape.

The file is JSON with a version number, readable by its owner only, and
written whole and atomically (theophilus.whole_file). A missing file reads
as settings with no names. A file that cannot be read as settings raises
SettingsUnreadable, which names the file, and the key at fault where one
is, and is never written over.

A key added here leaves the version as it is, since an earlier version
reads past it and keeps it. VERSION rises, and an earlier version refuses
the file whole, for a key that must not be passed over, as one that narrows
what the agent may do, and for a change to what a known key holds."""

import json
import re
import secrets
import threading
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from theophilus.claude_code_tools import (
    MCP_TOOL,
    NO_NAME,
    SUBJECT_FIELDS,
    name_problem,
)
from theophilus.ports.memory import Parties
from theophilus.ports.provider import ROLES
from theophilus.whole_file import write_whole

# The Settings file's name, in the directory it is kept in.
FILE_NAME = "settings.json"

# The version of the file's shape this module reads and writes.
VERSION = 1

# The agent's name until the user confirms one: a label for the App, never
# saved.
DEFAULT_AGENT_NAME = "Theo"

# The keys of the file, each always written.
KEYS = ("version", "names", "mcp_servers", "grants")

# The key of the setting that allows every shell command: written only
# while it is on, and off when absent.
EVERY_SHELL_COMMAND = "every_shell_command"

# The key of the user's chosen models, written only while it holds one,
# and the shape of a model's name: printable ASCII with no space, not
# starting with "-".
MODELS = "models"
MODEL_NAME_LENGTH = 200
MODEL_NAME = re.compile(rf"[!-,.-~][!-~]{{0,{MODEL_NAME_LENGTH - 1}}}")

# The key of the account's connectors as the user chose them: written only
# once the user has chosen, and absent until then.
CONNECTORS = "connectors"

# The key of the pause between a reply's messages: written only once the
# user has chosen, and on until then.
PACED_BUBBLES = "paced_bubbles"

# The keys written only while they hold something.
OPTIONAL_KEYS = frozenset({EVERY_SHELL_COMMAND, MODELS, CONNECTORS,
                           PACED_BUBBLES})

# A grant's ID: 128 random bits, as 32 hexadecimal digits.
GRANT_ID = re.compile(r"[0-9a-f]{32}")


class SettingsUnreadable(Exception):
    """The Settings file cannot be read as settings. The message names the
    file and the reason, and the file is left as it is."""

    def __init__(self, path: Path, reason: str) -> None:
        super().__init__(f"{path}: {reason}")
        self.path = path


@dataclass(frozen=True)
class Grant:
    """A grant: a tool, and its subject (a family, a path or a host), or
    None when the subject is the tool itself. id is the saved grant's own,
    and None for an unsaved grant, such as one on offer."""
    tool: str
    subject: str | None = None
    id: str | None = None

    @property
    def key(self) -> tuple[str, str | None]:
        """Return what the grant names, its ID aside: (tool, subject)."""
        return self.tool, self.subject

    def shape(self) -> dict[str, str]:
        """Return the grant as the file holds it: its ID if any, its tool,
        and its subject under the field its kind names."""
        shaped = {} if self.id is None else {"id": self.id}
        shaped["tool"] = self.tool
        named = SUBJECT_FIELDS.get(self.tool)
        if named is not None:
            shaped[named] = self.subject
        return shaped


@dataclass(frozen=True)
class Settings:
    """The settings as the file holds them.

    names: the two confirmed names, or None until the user confirms them.
    mcp_servers, grants: as JSON objects. every_shell_command: whether that
    setting is on. models: the user's chosen model for each role that has
    one, by role. connectors: whether the account's connectors are on, as
    the user chose, or None until the user has chosen. paced_bubbles:
    whether the App pauses between a reply's messages, the same. unknown:
    each key of the file that is not known here, with what it holds."""
    names: Parties | None = None
    mcp_servers: list[dict[str, Any]] = field(default_factory=list)
    grants: list[dict[str, Any]] = field(default_factory=list)
    every_shell_command: bool = False
    models: dict[str, str] = field(default_factory=dict)
    connectors: bool | None = None
    paced_bubbles: bool | None = None
    unknown: dict[str, Any] = field(default_factory=dict)

    @property
    def paces_bubbles(self) -> bool:
        """Whether the App pauses between a reply's messages: as the user
        chose, and on until the user has chosen."""
        return self.paced_bubbles is not False

    def model(self, role: str) -> str | None:
        """Return the user's chosen model's name for role, or None for
        "Default"."""
        return self.models.get(role)

    @property
    def agent_label(self) -> str:
        """The agent's name as the App fills it in: the confirmed name, or
        the default until the user confirms one."""
        return DEFAULT_AGENT_NAME if self.names is None else self.names.agent

    @property
    def saved_grants(self) -> tuple[Grant, ...]:
        """The grants of a known shape, in the file's order. Any other
        covers nothing, and is left out."""
        return tuple(grant for grant in map(grant_of, self.grants)
                     if grant is not None)


def grant_of(value: Any) -> Grant | None:
    """Return the grant a JSON object of the file holds, or None when its
    shape is unknown.

    A known shape has exactly the keys its kind takes, an ID of 32
    hexadecimal digits, and a tool and subject that are non-empty strings.
    """
    if not isinstance(value, dict):
        return None
    tool = value.get("tool")
    if not isinstance(tool, str):
        return None
    if tool in SUBJECT_FIELDS:
        named = SUBJECT_FIELDS[tool]
    elif MCP_TOOL.fullmatch(tool):
        named = None
    else:
        return None
    keys = {"id", "tool"} | ({named} if named is not None else set())
    ident = value.get("id")
    if set(value) != keys or not isinstance(ident, str) or \
            not GRANT_ID.fullmatch(ident):
        return None
    subject = None if named is None else value[named]
    if named is not None and (not isinstance(subject, str) or not subject):
        return None
    return Grant(tool, subject, ident)


class UserSettings:
    """The Settings file in directory.

    Each save reads the file, changes its own part, and writes the file
    whole. Saves from several threads run one at a time, so none is lost."""

    def __init__(self, directory: Path) -> None:
        self.path = Path(directory) / FILE_NAME
        self._lock = threading.Lock()

    def read(self) -> Settings:
        """Return the settings, or settings with no names and empty lists
        when the file is missing. Raises SettingsUnreadable for a file that
        cannot be read as settings."""
        try:
            text = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return Settings()
        except OSError as error:
            raise SettingsUnreadable(
                self.path, f"cannot be read ({error.strerror})") from error
        except UnicodeDecodeError as error:
            raise SettingsUnreadable(self.path, "is not UTF-8") from error
        try:
            data = json.loads(text, parse_constant=_no_constant)
        except ValueError as error:
            raise SettingsUnreadable(self.path, "is not JSON") from error
        return _settings(data, self.path)

    def save_names(self, parties: Parties) -> None:
        """Save the two confirmed names. Naming calls it once the memory has
        accepted them."""
        if not isinstance(parties, Parties) or \
                not isinstance(parties.agent, str) or \
                not isinstance(parties.user, str):
            raise TypeError("the names are Parties of two strings")
        self._change(names=parties)

    def save_mcp_servers(self, servers: list[dict[str, Any]]) -> None:
        """Save the MCP server list as given."""
        self._change(mcp_servers=_objects(servers, "the MCP server list"))

    def add_mcp_server(self, entry: dict[str, Any]) -> bool:
        """Append entry to the MCP server list, as given, under the file's
        lock, unless a server of the list has the same name, trimmed and in
        any case.

        entry is a JSON object with its server's name under "name". Returns
        whether it was added. Raises, saving nothing, for an entry with no
        name (name_problem's NO_NAME), or one that JSON would not return as
        given."""
        if not isinstance(entry, dict):
            raise TypeError("an MCP server is a JSON object")
        [copy] = _objects([entry], "an MCP server")
        name = copy.get("name")
        if name_problem(name) == NO_NAME:
            raise ValueError("an MCP server has a name")
        with self._lock:
            settings = self.read()
            if any(same_name(item.get("name"), name)
                   for item in settings.mcp_servers):
                return False
            self._write(replace(settings, mcp_servers=[
                *settings.mcp_servers, copy]))
        return True

    def remove_mcp_server(self, name: str) -> bool:
        """Remove every server of the MCP server list named name, exactly as
        written, under the file's lock. Returns whether there was one."""
        with self._lock:
            settings = self.read()
            kept = [item for item in settings.mcp_servers
                    if not (isinstance(name, str) and
                            item.get("name") == name)]
            if len(kept) == len(settings.mcp_servers):
                return False
            self._write(replace(settings, mcp_servers=kept))
        return True

    def set_connectors(self, on: bool) -> None:
        """Turn the account's connectors on or off as the user's own choice,
        which overrides the deployment's from then on."""
        if not isinstance(on, bool):
            raise TypeError("the connectors are on or off: True or False")
        self._change(connectors=on)

    def set_paced_bubbles(self, on: bool) -> None:
        """Turn the pause between a reply's messages on or off, as the
        user's own choice."""
        if not isinstance(on, bool):
            raise TypeError("the pause is on or off: True or False")
        self._change(paced_bubbles=on)

    def save_grants(self, grants: list[dict[str, Any]]) -> None:
        """Save the grants as given."""
        self._change(grants=_objects(grants, "the grants"))

    def add_grants(self, grants: Iterable[Grant]) -> tuple[Grant, ...]:
        """Save each grant whose tool and subject no saved grant names, each
        with an ID of its own, under the file's lock.

        Returns the grants saved, with their IDs. Raises ValueError, saving
        nothing, for a grant that would not read back in a known shape."""
        given = list(grants)
        for grant in given:
            back = grant_of({**grant.shape(), "id": "0" * 32}) \
                if isinstance(grant, Grant) else None
            if back is None or back.key != grant.key:
                raise ValueError(f"{grant!r} is not a grant of a shape "
                                 f"that is known")
        with self._lock:
            settings = self.read()
            held = {grant.key for grant in settings.saved_grants}
            taken = {item.get("id") for item in settings.grants}
            saved = []
            for grant in given:
                if grant.key in held:
                    continue
                ident = secrets.token_hex(16)
                while ident in taken:
                    ident = secrets.token_hex(16)
                taken.add(ident)
                held.add(grant.key)
                saved.append(replace(grant, id=ident))
            if saved:
                self._write(replace(settings, grants=[
                    *settings.grants, *(grant.shape() for grant in saved)]))
        return tuple(saved)

    def remove_grant(self, ident: str) -> bool:
        """Remove the grant whose ID is ident, under the file's lock. Returns
        whether there was one."""
        with self._lock:
            settings = self.read()
            kept = [item for item in settings.grants
                    if not (isinstance(ident, str) and
                            item.get("id") == ident)]
            if len(kept) == len(settings.grants):
                return False
            self._write(replace(settings, grants=kept))
        return True

    def set_every_shell_command(self, on: bool) -> None:
        """Turn the setting that allows every shell command on or off."""
        if not isinstance(on, bool):
            raise TypeError("the setting is on or off: True or False")
        self._change(every_shell_command=on)

    def set_model(self, role: str, model: str | None) -> None:
        """Set role's model, under the file's lock: the named model, or
        "Default" with None.

        Raises ValueError, saving nothing, for a role not in ROLES or a name
        not of a model's shape."""
        if role not in ROLES:
            raise ValueError(f"a role is one of {', '.join(ROLES)}")
        if model is not None and not is_model_name(model):
            raise ValueError("a model's name is 1 to "
                             f"{MODEL_NAME_LENGTH} printable characters with "
                             "no space, the first not '-'")
        with self._lock:
            settings = self.read()
            models = {key: value for key, value in settings.models.items()
                      if key != role}
            if model is not None:
                models[role] = model
            self._write(replace(settings, models={
                key: models[key] for key in ROLES if key in models}))

    def _change(self, **changes: Any) -> None:
        with self._lock:
            self._write(replace(self.read(), **changes))

    def _write(self, settings: Settings) -> None:
        names = None if settings.names is None else \
            {"agent": settings.names.agent, "user": settings.names.user}
        data = {"version": VERSION, "names": names,
                "mcp_servers": settings.mcp_servers,
                "grants": settings.grants}
        if settings.every_shell_command:
            data[EVERY_SHELL_COMMAND] = True
        if settings.models:
            data[MODELS] = dict(settings.models)
        if settings.connectors is not None:
            data[CONNECTORS] = settings.connectors
        if settings.paced_bubbles is not None:
            data[PACED_BUBBLES] = settings.paced_bubbles
        data.update(settings.unknown)
        text = json.dumps(data, indent=2, allow_nan=False) + "\n"
        write_whole(self.path, text.encode("utf-8"))


def _settings(data: Any, path: Path) -> Settings:
    """Return the settings that data, read from the file at path, holds."""
    if not isinstance(data, dict):
        raise SettingsUnreadable(path, "does not hold a JSON object")
    version = data.get("version")
    if type(version) is not int:
        raise SettingsUnreadable(path, "holds no version number")
    if version != VERSION:
        raise SettingsUnreadable(
            path, f"is at version {version}, and version {VERSION} is the "
                  f"one read here")
    missing = [key for key in KEYS if key not in data]
    if missing:
        raise SettingsUnreadable(
            path, f"does not hold {', '.join(missing)}, and each of "
                  f"{', '.join(KEYS)} is needed")
    every_shell_command = data.get(EVERY_SHELL_COMMAND, False)
    if type(every_shell_command) is not bool:
        raise SettingsUnreadable(
            path, f"holds {EVERY_SHELL_COMMAND} that is not true or false")
    # Either held as null is no choice made, as when the key is absent.
    for key in (CONNECTORS, PACED_BUBBLES):
        if data.get(key) is not None and type(data[key]) is not bool:
            raise SettingsUnreadable(
                path, f"holds {key} that is not true or false")
    models = data.get(MODELS, {})
    if isinstance(models, dict):
        # A role held as null is "Default", as a role the member does not
        # hold is.
        models = {role: name for role, name in models.items()
                  if name is not None}
    if not isinstance(models, dict) or not set(models) <= set(ROLES) or \
            not all(is_model_name(name) for name in models.values()):
        raise SettingsUnreadable(
            path, f"holds {MODELS} that is not an object of roles, each of "
                  f"{', '.join(ROLES)}, with a model's name for each")
    names = data["names"]
    if names is not None:
        if not isinstance(names, dict) or set(names) != {"agent", "user"} \
                or not all(isinstance(name, str) for name in names.values()):
            raise SettingsUnreadable(
                path, "holds names that are not the agent's and the user's, "
                      "each a string")
        names = Parties(agent=names["agent"], user=names["user"])
    for key in ("mcp_servers", "grants"):
        if not _is_objects(data[key]):
            raise SettingsUnreadable(
                path, f"holds {key} that is not a list of JSON objects")
    return Settings(names, data["mcp_servers"], data["grants"],
                    every_shell_command,
                    {role: models[role] for role in ROLES if role in models},
                    data.get(CONNECTORS), data.get(PACED_BUBBLES),
                    {key: value for key, value in data.items()
                     if key not in OPTIONAL_KEYS.union(KEYS)})


def same_name(given: Any, name: str) -> bool:
    """Whether given is a server's name equal to name, trimmed and in any
    case."""
    return isinstance(given, str) and \
        given.strip().casefold() == name.strip().casefold()


def is_model_name(value: Any) -> bool:
    """Whether value has a model name's shape: a string of 1 to
    MODEL_NAME_LENGTH printable ASCII characters with no space, not
    starting with "-"."""
    return isinstance(value, str) and MODEL_NAME.fullmatch(value) is not None


def _is_objects(value: Any) -> bool:
    return isinstance(value, list) and \
        all(isinstance(item, dict) for item in value)


def _objects(value: Any, what: str) -> list[dict[str, Any]]:
    """Return a copy of value, a list of JSON objects that JSON returns
    exactly as given."""
    if not _is_objects(value):
        raise TypeError(f"{what} is a list of JSON objects")
    try:
        copy = json.loads(json.dumps(value, allow_nan=False))
    except (TypeError, ValueError):
        copy = None
    if copy != value:
        raise ValueError(f"{what} holds a value that JSON would not give "
                         f"back as it was given")
    return copy


def _no_constant(name: str) -> None:
    raise ValueError(f"{name} is not JSON")
