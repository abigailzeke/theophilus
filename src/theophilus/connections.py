"""Connections: what the settings screen's Connections group reads and
changes, through User settings.

- The user's own servers, the Settings file's MCP server list. Each is
  shown by its name and its kind, a local program or a URL. A program
  shows its command's last path component, its argument count and its
  environment variables' names; a URL its scheme and host. Nothing else
  of an entry is ever returned: no argument, variable value, header,
  headers helper, or part of a URL but its scheme and host, since an
  argument and a URL's path, user, port, query and fragment can each hold
  a key. An entry is written once, as given, and only the provider's
  adapter reads it whole.
- Adding a server, a local program with its command, arguments and
  environment variables, or a URL; and removing one by name. Each holds
  from the agent's next message, since every message's run reads the
  list as it starts.
- The servers of a Claude Code configuration file's user scope, when the
  deployment names one. Each is offered for copying into the list whole,
  its environment variables included, once, and only when its name could
  be given to a server of the list.
- Whether the account's connectors are on: the user's own choice, kept in
  the Settings file, or the deployment's until the user has chosen.

A server's name is refused for whatever claude_code_tools.name_problem
finds in it, the rule by which the provider's adapter leaves a server out
of a run: no name, a name like a connector's or the Tool server's, one that
is the ID of a module, a service installed with Theophilus, or "__" once
folded. A server of the list is shown with whatever keeps it out so, as one
that was there before a module with its name. A new one's name must also
differ from every other server's in the list, trimmed and in any case. It is
1 to NAME_LENGTH letters, digits, hyphens and underscores, the characters
Claude Code's own server names use, so a tool of it is named
mcp__<name>__<tool> exactly as written.
Every refusal is a ConnectionRefused, with its kind, the field it is
about, and one sentence that never holds the input."""

import re
import threading
from collections.abc import Callable, Collection, Mapping, Sequence
from typing import Any
from urllib.parse import urlsplit

from theophilus.claude_code_tools import (
    NAMED_LIKE_A_CONNECTOR,
    NAMED_LIKE_A_MODULE,
    NAMED_LIKE_THE_TOOL_SERVER,
    NAMED_WITH_TWO_UNDERSCORES,
    NO_NAME,
    name_problem,
)
from theophilus.user_settings import same_name

# A server's name: letters, digits, hyphens and underscores.
NAME_LENGTH = 64
NAME = re.compile(rf"[A-Za-z0-9_-]{{1,{NAME_LENGTH}}}")

# Limits: a program's command and each argument; the argument count; an
# environment variable's name, its value's length, and their count.
COMMAND_LENGTH = 4096
ARGUMENT_LENGTH = 4096
ARGUMENTS = 256
VARIABLE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,255}")
VALUE_LENGTH = 32768
VARIABLES = 256

# A URL's longest length, and its schemes.
URL_LENGTH = 2048
URL_SCHEMES = ("http", "https")

# The kinds of a server, as the settings screen names them.
PROGRAM = "program"
URL = "url"

# Claude Code's types for a local program's entry, and for a remote one's.
PROGRAM_TYPES = (None, "stdio")
REMOTE_TYPES = ("http", "streamable-http", "sse", "ws")

# Control characters, which no command or URL holds; and the space, which
# a command holds only within an absolute path. Claude Code starts the
# command as one program, and splits nothing of it.
CONTROL = re.compile(r"[\x00-\x1f\x7f]")
SPACE = re.compile(r"\s")

# What the user is told of each refusal: its kind, the field it is about,
# and its sentence.
TOLD = {
    "name_missing": ("name", "Enter a name."),
    "name_connector": ("name", "A name that begins with “claude.ai” or "
                               "“claude_ai” is reserved for your Claude "
                               "account’s connectors."),
    "name_tool_server": ("name", "The name “theophilus” is reserved for "
                                 "Theophilus’s own tools."),
    "name_module": ("name", "This name is reserved for a service installed "
                            "with Theophilus."),
    "name_underscores": ("name", "A name cannot contain two underscores in "
                                 "a row."),
    "name_form": ("name", f"A name is 1 to {NAME_LENGTH} letters, digits, "
                          f"hyphens or underscores, with no spaces."),
    "name_taken": ("name", "Another connection has this name."),
    "command_missing": ("command", "Enter the command that starts the "
                                   "program."),
    "command_form": ("command", f"A command is one line of at most "
                                f"{COMMAND_LENGTH:,} characters."),
    "command_spaces": ("command", "Put the program alone in Command, and "
                                  "the rest in Arguments."),
    "args_form": ("args", f"At most {ARGUMENTS} arguments, each of at most "
                          f"{ARGUMENT_LENGTH:,} characters."),
    "env_form": ("env", "Each environment variable is NAME=value: a name of "
                        "letters, digits and underscores that does not begin "
                        "with a digit, each name once."),
    "url_form": ("url", "Enter a URL that begins with https:// or http://."),
    "not_offered": (None, "That server is no longer offered."),
}

# The kind of refusal for each problem name_problem finds in a name.
NAME_PROBLEMS = {NO_NAME: "name_missing",
                 NAMED_LIKE_A_CONNECTOR: "name_connector",
                 NAMED_LIKE_THE_TOOL_SERVER: "name_tool_server",
                 NAMED_LIKE_A_MODULE: "name_module",
                 NAMED_WITH_TWO_UNDERSCORES: "name_underscores"}


class ConnectionRefused(ValueError):
    """A server refused. kind says why, field which input it concerns, and
    the message is TOLD's sentence, which holds nothing of the input."""

    def __init__(self, kind: str) -> None:
        field, told = TOLD[kind]
        super().__init__(told)
        self.kind = kind
        self.field = field


def connectors_on(settings: Any, deployment: bool) -> bool:
    """Whether the account's connectors are on: the user's choice in
    settings, read now, or deployment until there is one."""
    chosen = settings.read().connectors
    return deployment if chosen is None else chosen is True


def kind_of(entry: Mapping[str, Any]) -> str | None:
    """Return a server's kind by its entry: PROGRAM, URL, or None for an
    entry that is neither."""
    kind = entry.get("type")
    if kind in PROGRAM_TYPES and isinstance(entry.get("command"), str):
        return PROGRAM
    if kind in REMOTE_TYPES and isinstance(entry.get("url"), str):
        return URL
    return None


def summary(entry: Mapping[str, Any]) -> dict[str, Any]:
    """Return what is shown of an entry beside its name and kind.

    For a local program, its command's last path component ("command") and
    its argument count ("arguments"); for a URL, its scheme and host. Each
    is None where it does not apply or cannot be read. Never an argument,
    a path, a port, a user, a query, a fragment, a header or a value."""
    kind = kind_of(entry)
    args = entry.get("args")
    scheme, host = shown_url(entry["url"]) if kind == URL else (None, None)
    return {
        "command": program_name(entry["command"]) if kind == PROGRAM
        else None,
        "arguments": (len(args) if isinstance(args, list) else 0)
        if kind == PROGRAM else None,
        "scheme": scheme,
        "host": host,
    }


def shown(entry: Mapping[str, Any]) -> dict[str, Any]:
    """Return a server of the list as shown: its name, kind and summary,
    and the names of a program's environment variables; never a value."""
    kind = kind_of(entry)
    name = entry.get("name")
    return {
        "name": name if isinstance(name, str) else None,
        "kind": kind,
        **summary(entry),
        "env": _names(entry.get("env")) if kind == PROGRAM else [],
    }


def program_name(command: str) -> str | None:
    """Return a command's last path component, as shown: "uvx" for
    "/usr/local/bin/uvx"; None for one that names none."""
    return command.strip().rstrip("/").rsplit("/", 1)[-1] or None


def shown_url(url: str) -> tuple[str | None, str | None]:
    """Return url's scheme and host as shown, an IPv6 host in brackets;
    None for each when it cannot be read."""
    try:
        parts = urlsplit(url)
        host = parts.hostname
    except ValueError:
        return None, None
    if not parts.scheme or not host:
        return None, None
    return parts.scheme.lower(), f"[{host}]" if ":" in host else host


def _names(table: Any) -> list[str]:
    return [name for name in table if isinstance(name, str)] \
        if isinstance(table, dict) else []


class Connections:
    """The Connections group's reads and changes, through settings, a User
    settings.

    found, if given, returns the servers a Claude Code configuration file
    offers, by name, or None when it cannot. deployment says whether the
    account's connectors are on until the user has chosen. reserved holds the
    IDs of the modules, which no server of the user's may have for a name."""

    def __init__(self, settings: Any, *,
                 found: Callable[[], Mapping[str, Mapping[str, Any]] | None]
                 | None = None,
                 deployment: bool = True,
                 reserved: Collection[str] = ()) -> None:
        self.settings = settings
        self._found = found
        self.deployment = deployment
        self._reserved = reserved
        # A copy reads the file and writes the list, so copies run one at a
        # time.
        self._copying = threading.Lock()

    # Reads.

    def servers(self) -> list[dict[str, Any]]:
        """Return the list's servers, each as shown, in list order, with
        why every run leaves it out, name_problem's word, or None."""
        return [{**shown(entry), "left_out": name_problem(
            entry.get("name"), self._reserved)}
            for entry in self.settings.read().mcp_servers]

    def connectors(self) -> dict[str, bool | None]:
        """Return whether the account's connectors are on, the user's
        choice (or None), and the deployment's."""
        chosen = self.settings.read().connectors
        return {"on": self.deployment if chosen is None else chosen,
                "chosen": chosen, "deployment": self.deployment}

    def found(self) -> list[dict[str, str]] | None:
        """Return the servers the Claude Code configuration file offers,
        each by name and kind, in the file's order.

        Only those whose names the list would accept now are returned. None
        when no file is given, or it cannot be read."""
        offered = self._offered()
        if offered is None:
            return None
        return [{"name": name, "kind": kind_of(entry) or PROGRAM,
                 **summary(entry)}
                for name, entry in offered.items()]

    def _offered(self) -> dict[str, Mapping[str, Any]] | None:
        if self._found is None:
            return None
        try:
            given = self._found()
        except Exception:
            return None
        if given is None:
            return None
        listed = self.settings.read().mcp_servers
        return {name: entry for name, entry in given.items()
                if isinstance(name, str) and isinstance(entry, Mapping) and
                kind_of(entry) is not None and
                self._name_problem(name, listed) is None}

    # Changes.

    def add_program(self, name: Any, command: Any, args: Any,
                    env: Any) -> None:
        """Add a local program by its name, its command, its arguments (a
        list of strings) and its environment variables (an object of
        strings by name)."""
        self._name_checked(name)
        if not isinstance(command, str) or not command.strip():
            raise ConnectionRefused("command_missing")
        if len(command) > COMMAND_LENGTH or CONTROL.search(command):
            raise ConnectionRefused("command_form")
        if SPACE.search(command.strip()) and \
                not command.strip().startswith("/"):
            raise ConnectionRefused("command_spaces")
        if not isinstance(args, list) or len(args) > ARGUMENTS or \
                not all(isinstance(each, str) and
                        len(each) <= ARGUMENT_LENGTH and "\x00" not in each
                        for each in args):
            raise ConnectionRefused("args_form")
        if not isinstance(env, dict) or len(env) > VARIABLES or \
                not all(isinstance(key, str) and VARIABLE.fullmatch(key) and
                        isinstance(value, str) and
                        len(value) <= VALUE_LENGTH and "\x00" not in value
                        for key, value in env.items()):
            raise ConnectionRefused("env_form")
        entry = {"name": name, "type": "stdio", "command": command,
                 "args": list(args)}
        if env:
            entry["env"] = dict(env)
        self._add(entry)

    def add_url(self, name: Any, url: Any) -> None:
        """Add a server reached at a URL, by its name and URL."""
        self._name_checked(name)
        if not isinstance(url, str) or len(url) > URL_LENGTH or \
                CONTROL.search(url) or " " in url:
            raise ConnectionRefused("url_form")
        try:
            parts = urlsplit(url)
            host = parts.hostname
            parts.port
        except ValueError:
            raise ConnectionRefused("url_form") from None
        if parts.scheme not in URL_SCHEMES or not host:
            raise ConnectionRefused("url_form")
        self._add({"name": name, "type": "http", "url": url})

    def copy(self, name: Any) -> None:
        """Copy the server the Claude Code configuration file offers under
        name into the list, its whole entry as the file holds it now."""
        with self._copying:
            offered = self._offered() or {}
            if not isinstance(name, str) or name not in offered:
                raise ConnectionRefused("not_offered")
            self._add({"name": name, **offered[name]})

    def remove(self, name: str) -> bool:
        """Remove the list's server named name. Returns whether there was
        one."""
        return self.settings.remove_mcp_server(name)

    def set_connectors(self, on: bool) -> None:
        """Turn the account's connectors on or off, as the user's choice."""
        self.settings.set_connectors(on)

    def _add(self, entry: dict[str, Any]) -> None:
        if not self.settings.add_mcp_server(entry):
            raise ConnectionRefused("name_taken")

    def _name_checked(self, name: Any) -> None:
        problem = self._name_problem(
            name, self.settings.read().mcp_servers)
        if problem is not None:
            raise ConnectionRefused(problem)

    def _name_problem(self, name: Any,
                      listed: Sequence[Mapping[str, Any]]) -> str | None:
        """Return what is wrong with name for a new server of the list, by
        kind, given the list now; None when nothing is."""
        problem = name_problem(name, self._reserved)
        if problem is not None:
            return NAME_PROBLEMS[problem]
        if not NAME.fullmatch(name):
            return "name_form"
        if any(same_name(entry.get("name"), name) for entry in listed):
            return "name_taken"
        return None
