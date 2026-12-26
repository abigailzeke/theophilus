"""The boundaries of the package, read from the source with ast:

  use case    imports the standard library
              and the ports alone, so no
              adapter and no third-party
              library
  port        imports the standard library
              and other ports alone
  mindpalace  imported by the Memory port's
              adapter and the composition
              root alone
  mcp         the MCP SDK, with what it
              brings, imported by the Module
              server port's adapter alone
  hudson      a service beside Theophilus,
              imported by no module
  adapters    imported by the composition
              root alone: no other module
              imports anything under
              theophilus.adapters, its
              packages included, or the
              package theophilus itself,
              which holds them
  adapter     imports no other adapter
  composition imported by the package's
              entry point alone

A use case is a module of theophilus.use_cases, a port a module of
theophilus.ports, and an adapter a module of theophilus.adapters.inbound or
theophilus.adapters.outbound. The composition root is
theophilus.composition, and the package's entry point theophilus.__main__,
which `python -m theophilus` runs. An import made by a call, through
importlib.import_module or __import__, is read as any other when the source
names its module, and breaks the rule when it does not, since what it
reaches cannot be read. Nothing of the package is imported to read it: the
files read are those beside these tests."""

import ast
import importlib
import sys
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[2] / "src"
ROOT = "theophilus"

USE_CASES = f"{ROOT}.use_cases"
PORTS = f"{ROOT}.ports"
ADAPTER_PACKAGE = f"{ROOT}.adapters"
ADAPTERS = (f"{ADAPTER_PACKAGE}.inbound", f"{ADAPTER_PACKAGE}.outbound")
MEMORY_ADAPTER = f"{ROOT}.adapters.outbound.mind_palace"
MODULES_ADAPTER = f"{ROOT}.adapters.outbound.mcp_modules"
COMPOSITION_ROOT = f"{ROOT}.composition"
ENTRY_POINT = f"{ROOT}.__main__"
MIND_PALACE = "mindpalace"
HUDSON = "hudson"
SDK = {"mcp", "mcp_types", "httpx2", "anyio"}

IMPORTING_CALLS = {"import_module", "__import__"}


def modules():
    """Every module of the package, by its dotted name."""
    found = {}
    for path in sorted((SOURCE / ROOT).rglob("*.py")):
        parts = path.relative_to(SOURCE).with_suffix("").parts
        if parts[-1] == "__init__":
            parts = parts[:-1]
        found[".".join(parts)] = path
    return found


KNOWN = modules()


def below(name, prefix):
    return name.startswith(prefix + ".")


def is_use_case(name):
    return below(name, USE_CASES)


def is_adapter(name):
    return any(below(name, prefix) for prefix in ADAPTERS)


def is_port(name):
    return name == PORTS or below(name, PORTS)


def reaches_adapters(name):
    """Whether an import of name reaches the adapters: a module under
    theophilus.adapters, one of its packages, or the package theophilus,
    which holds them."""
    return name in (ROOT, ADAPTER_PACKAGE) or below(name, ADAPTER_PACKAGE)


def is_standard(name):
    return name.split(".")[0] in sys.stdlib_module_names


def reached(dotted):
    """What an import of a dotted name reaches: the module of the package
    it names, or the nearest package above it, or another package by its
    top-level name."""
    if dotted.split(".")[0] != ROOT:
        return dotted.split(".")[0]
    while dotted not in KNOWN and "." in dotted:
        dotted = dotted.rpartition(".")[0]
    return dotted


def resolved(package, level, module):
    """The dotted name that a relative import, level packages up from
    package, reaches."""
    if level == 0:
        return module
    base = package.split(".")
    base = base[:len(base) - (level - 1)]
    return ".".join(base + ([module] if module else []))


def imports(name, source):
    """Each module the source of the module name imports, as reached; None
    for an import by a call whose module the source does not name."""
    path = KNOWN.get(name)
    package = name if path is not None and path.name == "__init__.py" \
        else name.rpartition(".")[0]
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield reached(alias.name)
        elif isinstance(node, ast.ImportFrom):
            module = resolved(package, node.level, node.module)
            if module.split(".")[0] != ROOT:
                yield module.split(".")[0]
                continue
            for alias in node.names:
                yield reached(f"{module}.{alias.name}")
        elif isinstance(node, ast.Call) and _importing(node.func):
            first = node.args[0] if node.args else None
            if isinstance(first, ast.Constant) and \
                    isinstance(first.value, str) and \
                    not first.value.startswith("."):
                yield reached(first.value)
            else:
                yield None


def _importing(function):
    name = function.attr if isinstance(function, ast.Attribute) else \
        function.id if isinstance(function, ast.Name) else None
    return name in IMPORTING_CALLS


def broken(name, source):
    """Each way the source of the module name breaks a boundary."""
    found = []
    for module in imports(name, source):
        if module is None:
            found.append(f"{name} imports by a call whose module is not "
                         f"named")
            continue
        if module.split(".")[0] == MIND_PALACE and \
                name not in (MEMORY_ADAPTER, COMPOSITION_ROOT):
            found.append(f"{name} imports {MIND_PALACE}")
        if module.split(".")[0] in SDK and name != MODULES_ADAPTER:
            found.append(f"{name} imports {module}")
        if module.split(".")[0] == HUDSON:
            found.append(f"{name} imports {HUDSON}")
        if is_use_case(name) and not (is_standard(module) or
                                      is_port(module)):
            found.append(f"{name}, a use case, imports {module}")
        if is_port(name) and not (is_standard(module) or is_port(module)):
            found.append(f"{name}, a port, imports {module}")
        if name != COMPOSITION_ROOT and reaches_adapters(module):
            found.append(f"{name} imports {module}, which reaches the "
                         f"adapters")
        if is_adapter(name) and is_adapter(module) and module != name:
            found.append(f"{name}, an adapter, imports {module}")
        if module == COMPOSITION_ROOT and name != ENTRY_POINT:
            found.append(f"{name} imports {COMPOSITION_ROOT}, which the "
                         f"entry point alone imports")
    return found


def test_the_parts_the_rules_name_are_found():
    assert {f"{USE_CASES}.chat_turn", f"{USE_CASES}.wrap_up",
            f"{USE_CASES}.memory_task", f"{USE_CASES}.naming",
            f"{PORTS}.memory", f"{PORTS}.provider", f"{PORTS}.secret_store",
            ADAPTER_PACKAGE, ROOT,
            f"{ADAPTERS[0]}.api_server", f"{ADAPTERS[0]}.worker",
            f"{ADAPTERS[1]}.claude_code", MEMORY_ADAPTER, MODULES_ADAPTER,
            COMPOSITION_ROOT} <= set(KNOWN)


@pytest.mark.parametrize("name", sorted(KNOWN))
def test_each_module_keeps_the_boundaries(name):
    assert broken(name, KNOWN[name].read_text(encoding="utf-8")) == []


@pytest.mark.parametrize("name", sorted(KNOWN))
def test_each_module_imports(name):
    importlib.import_module(name)


@pytest.mark.parametrize("name, source", [
    (f"{USE_CASES}.chat_turn",
     f"from {ADAPTERS[1]}.claude_code import ClaudeCodeProvider"),
    (f"{USE_CASES}.chat_turn", f"from {ADAPTERS[1]} import claude_code"),
    (f"{USE_CASES}.chat_turn",
     "from ..adapters.outbound.key_file import KeyFileSecretStore"),
    (f"{USE_CASES}.wrap_up", f"import {ADAPTERS[0]}.scheduler"),
    (f"{USE_CASES}.memory_task", "import flask"),
    (f"{USE_CASES}.memory_task", "from claude_agent_sdk import query"),
    (f"{USE_CASES}.memory_task", f"from {ROOT}.guardrails import Guardrails"),
    (f"{USE_CASES}.wrap_up", "from . import chat_turn"),
    (f"{USE_CASES}.wrap_up", f"import {MIND_PALACE}"),
    (f"{ROOT}.tool_server", f"from {MIND_PALACE} import RETRIEVE_SCHEMA"),
    (f"{ROOT}.tool_server", f"import {MIND_PALACE}.interface"),
    (f"{PORTS}.memory", f"from {MIND_PALACE}.interface import Row"),
    (f"{ADAPTERS[1]}.claude_code", f"import {MIND_PALACE}"),
    (f"{ROOT}.tool_server", "import mcp"),
    (f"{ADAPTERS[1]}.claude_code", "from mcp_types import Tool"),
    (COMPOSITION_ROOT, "from mcp.client import streamable_http"),
    (f"{ROOT}.guardrails", "import httpx2"),
    (COMPOSITION_ROOT, f"from {HUDSON}.names import PRODUCT"),
    (MODULES_ADAPTER, f"import {HUDSON}.keys"),
    (f"{ADAPTERS[0]}.api_server",
     f"from {ADAPTERS[0]}.worker import Worker"),
    (f"{ADAPTERS[0]}.scheduler", "from . import worker"),
    (f"{ADAPTERS[0]}.worker",
     f"from {ADAPTERS[1]}.mind_palace import MindPalaceMemory"),
    (f"{ADAPTERS[1]}.claude_code", "from .key_file import KeyFileSecretStore"),
    (f"{ADAPTERS[1]}.claude_code", "from ..inbound import api_server"),
    (f"{USE_CASES}.chat_turn",
     "import importlib\nimportlib.import_module('flask')"),
    (f"{ADAPTERS[1]}.key_file",
     f"import importlib\nimportlib.import_module('{ADAPTERS[1]}.claude_code')"),
    (f"{ROOT}.guardrails", "name = 'mindpalace'\n__import__(name)"),
    (f"{USE_CASES}.naming", f"from {ROOT}.user_settings import UserSettings"),
    (f"{PORTS}.memory",
     f"from {ADAPTERS[1]}.mind_palace import MindPalaceMemory"),
    (f"{PORTS}.provider", "import flask"),
    (f"{PORTS}.secret_store", f"from {ROOT}.user_settings import UserSettings"),
    (f"{PORTS}.provider", f"from {ROOT}.tool_server import ToolServer"),
    (f"{ADAPTERS[0]}.api_server", f"from {ADAPTER_PACKAGE} import outbound"),
    (f"{ADAPTERS[0]}.scheduler", f"import {ADAPTERS[1]}"),
    (f"{ADAPTERS[1]}.key_file", f"import {ROOT}"),
    (f"{ADAPTERS[1]}.key_file", f"import {ADAPTER_PACKAGE}"),
    (f"{ADAPTERS[1]}.claude_code", "from .. import inbound"),
    (f"{ROOT}.tool_server",
     f"from {ADAPTERS[1]}.mind_palace import MindPalaceMemory"),
    (f"{ROOT}.guardrails", f"from {ADAPTERS[0]}.api_server import ApiServer"),
    (f"{ROOT}.user_settings", "from .adapters.outbound import key_file"),
    (ROOT, "from . import adapters"),
])
def test_a_broken_boundary_is_found(name, source):
    assert broken(name, source) != []


@pytest.mark.parametrize("name, source", [
    (f"{ROOT}.guardrails", f"from {COMPOSITION_ROOT} import main"),
    (f"{ROOT}.tool_server", f"import {COMPOSITION_ROOT}"),
    (f"{ROOT}.user_settings", "from . import composition"),
    (f"{ROOT}.user_settings", "from .composition import main"),
    (ROOT, "from .composition import main"),
    (ROOT, f"from {ROOT} import composition"),
    (f"{ADAPTERS[0]}.api_server", f"from {COMPOSITION_ROOT} import main"),
    (f"{ADAPTERS[0]}.worker", "from ... import composition"),
    (f"{ADAPTERS[1]}.key_file", "from ...composition import main"),
    (f"{USE_CASES}.naming", "from ..composition import main"),
    (f"{PORTS}.memory", f"import {COMPOSITION_ROOT}"),
    (f"{ROOT}.guardrails",
     f"import importlib\nimportlib.import_module('{COMPOSITION_ROOT}')"),
    (f"{ROOT}.tool_server", f"__import__('{COMPOSITION_ROOT}')"),
])
def test_a_module_but_the_entry_point_importing_the_root_is_found(name,
                                                                  source):
    assert f"{name} imports {COMPOSITION_ROOT}, which the entry point " \
           f"alone imports" in broken(name, source)


@pytest.mark.parametrize("name, source", [
    (f"{USE_CASES}.chat_turn", f"from {PORTS}.memory import Memory"),
    (f"{USE_CASES}.chat_turn", "from ..ports.provider import Provider"),
    (f"{USE_CASES}.wrap_up", f"from {PORTS} import memory"),
    (f"{USE_CASES}.memory_task",
     "from __future__ import annotations\nfrom dataclasses import dataclass\n"
     "from collections.abc import Callable\nimport typing"),
    (MEMORY_ADAPTER, f"import {MIND_PALACE}\nfrom {PORTS}.memory import Row"),
    (COMPOSITION_ROOT,
     f"from {MIND_PALACE} import MindPalace\n"
     f"from {ADAPTERS[1]}.mind_palace import MindPalaceMemory\n"
     f"from {ADAPTERS[0]}.worker import Worker"),
    (f"{ADAPTERS[1]}.claude_code",
     f"from {ROOT}.guardrails import Guardrails\n"
     f"from {ROOT}.tool_server import ToolServer\n"
     f"from {PORTS}.provider import Reply\nimport subprocess"),
    (f"{ADAPTERS[0]}.api_server",
     f"from {USE_CASES}.chat_turn import chat_turn\nimport flask"),
    (MODULES_ADAPTER,
     f"import mcp\nfrom mcp_types import Tool\n"
     f"from {PORTS}.module_server import Reached"),
    (f"{USE_CASES}.naming",
     f"from collections.abc import Callable\n"
     f"from {PORTS}.memory import Memory, Parties"),
    (f"{PORTS}.provider",
     f"from dataclasses import dataclass\n"
     f"from {PORTS}.memory import SessionContext"),
    (f"{PORTS}.memory", "from typing import Protocol\n"
                        "from .secret_store import MemoryKey"),
    (COMPOSITION_ROOT,
     f"import {ADAPTERS[1]}\nfrom {ADAPTER_PACKAGE} import inbound\n"
     f"import {ROOT}"),
    (f"{ADAPTERS[0]}.api_server", f"from {ROOT} import ports"),
    (ENTRY_POINT, f"from {COMPOSITION_ROOT} import main"),
    (ENTRY_POINT, "from .composition import main"),
    (ENTRY_POINT, "from . import composition"),
])
def test_a_kept_boundary_is_not_found_broken(name, source):
    assert broken(name, source) == []
