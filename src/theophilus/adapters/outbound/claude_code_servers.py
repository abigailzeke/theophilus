"""Reads the MCP servers of a Claude Code configuration file's user scope,
which the settings screen offers to copy into the MCP server list
(docs/theophilus.md, 5.1 and 7.1.4). An outbound adapter: Claude Code's
own file, read in Claude Code's own shape.

Claude Code keeps the user scope's servers in its configuration file,
~/.claude.json by default, under the top-level key "mcpServers", each by
its name (code.claude.com/docs/en/mcp, "MCP installation scopes"). A
folder's servers, under "projects", are not read. Which file is read is
the deployment's choice: Theophilus knows nothing of the machine's
accounts or their home folders.

The file is read when asked, never written, and read whole. It is read
only when it is an ordinary file of at most LIMIT bytes, links followed.
stat, which never waits on it, finds what it is before it is opened, and
the open never waits, so a FIFO, a device, a directory, or a link to one
returns None without being read. A file that is missing, cannot be read,
is not JSON, or holds no object where one is expected returns None too,
and nothing fails.

A server is returned only when Claude Code would take its entry as it
stands in a run's --mcp-config, in another environment and under another
configuration directory:

- a program, "stdio", with its command and, if any, its arguments and
  environment variables;
- a remote server, "http", "streamable-http", "sse" or "ws", with its URL
  and, if any, its headers and headers helper;
- each with its timeout and alwaysLoad, if any, and no other field.

Left out: an entry of another type, such as "sdk", which Claude Code
skips (the same page); an entry with a field Claude Code does not
document, such as "oauth", whose sign-in the user's own Claude Code
keeps; and an entry whose values hold an environment variable's
expansion, "${", which Theophilus's runs would expand in another
environment, or not at all."""

import json
import os
import stat
from pathlib import Path
from typing import Any

# The most bytes of the file that are read.
LIMIT = 16 * 1024 * 1024

# The key of the user's servers in the file.
USER_SERVERS = "mcpServers"

# The types of an entry, and the fields each type may hold.
PROGRAM_TYPES = frozenset({"stdio"})
REMOTE_TYPES = frozenset({"http", "streamable-http", "sse", "ws"})
COMMON = frozenset({"type", "timeout", "alwaysLoad"})
PROGRAM_FIELDS = COMMON | {"command", "args", "env"}
REMOTE_FIELDS = COMMON | {"url", "headers", "headersHelper"}

# What begins an environment variable's expansion in an entry.
EXPANSION = "${"


class ClaudeCodeServers:
    """The servers of the user scope in the Claude Code configuration file
    at path."""

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)

    def read(self) -> dict[str, dict[str, Any]] | None:
        """Return each server of the file's user scope that Claude Code
        would take as it stands, by name, with its entry as the file holds
        it, in the file's order. None when the file cannot be read as Claude
        Code's configuration."""
        data = _read_json(self.path)
        if not isinstance(data, dict):
            return None
        servers = data.get(USER_SERVERS, {})
        if not isinstance(servers, dict):
            return None
        return {name: dict(entry) for name, entry in servers.items()
                if isinstance(name, str) and taken_as_it_stands(entry)}


def taken_as_it_stands(entry: Any) -> bool:
    """Whether entry is a server's entry that Claude Code takes as it
    stands, in a run's --mcp-config, with no expansion."""
    if not isinstance(entry, dict):
        return False
    kind = entry.get("type", "stdio")
    if not _common(entry):
        return False
    if kind in PROGRAM_TYPES:
        return set(entry) <= PROGRAM_FIELDS and \
            _text(entry.get("command")) and \
            _texts(entry.get("args", [])) and \
            _table(entry.get("env", {}))
    if kind in REMOTE_TYPES:
        return set(entry) <= REMOTE_FIELDS and \
            _text(entry.get("url")) and \
            _table(entry.get("headers", {})) and \
            ("headersHelper" not in entry or _text(entry["headersHelper"]))
    return False


def _common(entry: dict[str, Any]) -> bool:
    timeout = entry.get("timeout", 1)
    always = entry.get("alwaysLoad", False)
    return isinstance(entry.get("type", "stdio"), str) and \
        type(timeout) is int and timeout > 0 and isinstance(always, bool)


def _text(value: Any) -> bool:
    """Whether value is a string with something in it, no NUL and no
    expansion."""
    return isinstance(value, str) and bool(value.strip()) and \
        "\x00" not in value and EXPANSION not in value


def _texts(value: Any) -> bool:
    return isinstance(value, list) and all(
        isinstance(each, str) and "\x00" not in each and
        EXPANSION not in each for each in value)


def _table(value: Any) -> bool:
    return isinstance(value, dict) and all(
        isinstance(name, str) and name and isinstance(each, str) and
        "\x00" not in each and EXPANSION not in each
        for name, each in value.items())


def _ordinary(found: os.stat_result) -> bool:
    """Whether what stat found is an ordinary file of at most LIMIT
    bytes."""
    return stat.S_ISREG(found.st_mode) and found.st_size <= LIMIT


def _read_json(path: Path) -> Any:
    """Return the JSON an ordinary file of at most LIMIT bytes holds, or
    None.

    stat finds what path is, links followed, before it is opened; it is
    opened without waiting, then checked again by its descriptor, so
    nothing else is ever read or waited on."""
    try:
        if not _ordinary(os.stat(path)):
            return None
        descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK |
                             os.O_NOCTTY | os.O_CLOEXEC)
    except (OSError, ValueError):
        return None
    try:
        with os.fdopen(descriptor, "rb") as file:
            if not _ordinary(os.fstat(file.fileno())):
                return None
            data = file.read(LIMIT + 1)
    except OSError:
        return None
    if len(data) > LIMIT:
        return None
    try:
        return json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        return None
