"""The modules: the services installed with Theophilus whose operations its
agent has, as the install lists them in a file, modules.json. It writes the
file and starts Theophilus after, so it is read once, as Theophilus starts,
and never written here.

The file is one JSON object, with its version, VERSION, and its modules, each
an object with an ID, a title, the address of its MCP endpoint and the folder
that holds its clients' keys; and, where the module says one, a sentence of
what it keeps for the user. The agent reads the title and that sentence, so
each is a line, by plain_text's rule. Any other member, which a later release
may add, is read past. A fault that leaves nothing to rest on refuses the
whole file, as ModulesRefused, by a word: it is missing, it cannot be read as
this, it is of a newer version, or it names one ID twice, two that no tool's
name tells apart among them.

A module's ID is its server's name in a run, so it is held to the rule that
every such name is, claude_code_tools.name_problem. One that is refused leaves
that module out by itself: left_out is told of it, by the ID as the file has
it and by that rule's word, and the others stand."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path
from typing import Any

from theophilus.claude_code_tools import name_problem, one_server
from theophilus.plain_text import is_line

# The version of the file's shape that this module reads.
VERSION = 1

# Why a file gives no module.
MISSING = "missing"
CANNOT_READ = "cannot_read"
NEWER_VERSION = "newer_version"
NAMED_TWICE = "named_twice"


class ModulesRefused(Exception):
    """The file gives no module. reason is one of the words above."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class Module:
    """A service installed with Theophilus. id is its name in a run, title
    what it is called where a user or the agent reads of it, address its MCP
    endpoint, clients the folder that holds its clients' keys, and keeps a
    sentence of what it keeps for the user, or the empty text for none."""
    id: str
    title: str
    address: str
    clients: str
    keeps: str = ""


def modules_in(path: Path,
               left_out: Callable[[Any, str], None]) -> tuple[Module, ...]:
    """Return the modules that the file at path lists, in its order, but for
    each whose ID is refused, of which left_out is told. Raises
    ModulesRefused where the file gives none."""
    listed = _listed(path)
    ids = [each.id for each in listed if isinstance(each.id, str)]
    if any(one_server(one, other) for one, other in combinations(ids, 2)):
        raise ModulesRefused(NAMED_TWICE)
    modules = []
    for module in listed:
        reason = name_problem(module.id)
        if reason is None:
            modules.append(module)
        else:
            left_out(module.id, reason)
    return tuple(modules)


def _listed(path: Path) -> list[Module]:
    """Return every module the file names, whatever its ID."""
    try:
        data = json.loads(Path(path).read_bytes().decode("utf-8"))
    except FileNotFoundError:
        raise ModulesRefused(MISSING) from None
    except (OSError, ValueError, RecursionError):
        raise ModulesRefused(CANNOT_READ) from None
    version = data.get("version") if isinstance(data, dict) else None
    if type(version) is int and version > VERSION:
        raise ModulesRefused(NEWER_VERSION)
    entries = data.get("modules") if type(version) is int and \
        version == VERSION else None
    if not isinstance(entries, list) or \
            not all(isinstance(entry, dict) for entry in entries):
        raise ModulesRefused(CANNOT_READ)
    return [Module(
        entry.get("id"), _line(entry, "title"), _text(entry, "address"),
        _text(entry, "clients"),
        _line(entry, "keeps") if "keeps" in entry else "")
        for entry in entries]


def _line(entry: dict[str, Any], member: str) -> str:
    held = entry.get(member)
    if not is_line(held):
        raise ModulesRefused(CANNOT_READ)
    return held


def _text(entry: dict[str, Any], member: str) -> str:
    held = entry.get(member)
    if not isinstance(held, str) or not held.strip():
        raise ModulesRefused(CANNOT_READ)
    return held
