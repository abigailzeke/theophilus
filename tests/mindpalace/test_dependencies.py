"""The dependency rule, read from the source with ast.

  logic     the standard library, logic
            itself, the store's port,
            prompts, errors, interface,
            ignorable
  prompts   the standard library,
            ignorable
  port      the standard library,
            errors, interface
  adapter   the standard library, the
            port, errors, interface,
            keys, its own modules; its
            driver in one module alone
  palace    logic, the store's
            registry and port, errors,
            interface, keys
  registry  the port, errors,
            interface, keys; an adapter
            only inside a function, so
            that one is loaded only
            when it is opened
  package   errors, interface, keys,
            palace, logic
  keys      errors
  errors,   the standard library alone
  interface,
  ignorable

No module imports Theophilus or the standard library's sqlite3, or its C
module, or reads the environment, and every module falls under one of
these rules. An import made by a call, through importlib.import_module or
__import__, is read as any other when the source names its module, and
crosses the rule when it does not, since what it reaches cannot be read.
Beside the rule, one check at run time: importing all of logic and the
port leaves every database driver unloaded."""

import ast
import json
import subprocess
import sys
from pathlib import Path

import pytest

import mindpalace

PACKAGE = Path(mindpalace.__file__).resolve().parent
ROOT = "mindpalace"

# The modules each kind of module may import from the package, by kind.
RULES = {
    "package": {"errors", "interface", "keys", "palace", "logic"},
    "palace": {"logic", "registry", "port", "errors", "interface", "keys"},
    "errors": set(),
    "interface": set(),
    "keys": {"errors"},
    "ignorable": set(),
    "logic": {"logic", "port", "prompts", "errors", "interface",
              "ignorable"},
    "prompts": {"prompts", "ignorable"},
    "registry": {"port", "errors", "interface", "keys"},
    "port": {"errors", "interface"},
    "adapter": {"port", "errors", "interface", "keys"},
}

# The only package outside the standard library, and the one module that
# may import it.
DRIVER = ("sqlcipher3", f"{ROOT}.store.sqlite.driver")

FORBIDDEN = ("theophilus", "sqlite3", "_sqlite3")

# The calls that import a module named by their first argument.
IMPORTING_CALLS = {"import_module", "__import__"}

ENVIRONMENT = {"environ", "environb", "getenv", "getenvb"}


def modules():
    """Every module of the package, by its dotted name."""
    found = {}
    for path in sorted(PACKAGE.rglob("*.py")):
        parts = path.relative_to(PACKAGE.parent).with_suffix("").parts
        if parts[-1] == "__init__":
            parts = parts[:-1]
        found[".".join(parts)] = path
    return found


def kind_of(name):
    """The kind of a module of the package, for the rules: an adapter is
    any package under store but the port, with its modules."""
    parts = name.split(".")
    if parts == [ROOT]:
        return "package"
    if parts[1] in ("errors", "interface", "keys", "palace",
                    "ignorable") and len(parts) == 2:
        return parts[1]
    if parts[1] in ("logic", "prompts"):
        return parts[1]
    if parts[1] == "store":
        if len(parts) == 2:
            return "registry"
        return "port" if parts[2:] == ["port"] else "adapter"
    return None


def imports(name, source, known):
    """Each import of a module's source: what it reaches, a module of the
    package by its dotted name or another package by its top-level name,
    or None for an import by a call whose module the source does not
    name; whether it is inside a function; and its line."""
    tree = ast.parse(source)
    package = name if name in known and known[name].name == "__init__.py" \
        else name.rpartition(".")[0]
    deferred = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            deferred.update(id(inner) for inner in ast.walk(node)
                            if inner is not node)
    for node in ast.walk(tree):
        inside = id(node) in deferred
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield _reached(alias.name), inside, node.lineno
        elif isinstance(node, ast.ImportFrom):
            module = _resolved(package, node.level, node.module)
            if module.split(".")[0] != ROOT:
                yield module.split(".")[0], inside, node.lineno
                continue
            for alias in node.names:
                below = f"{module}.{alias.name}"
                yield (below if below in known else module), inside, \
                    node.lineno
        elif isinstance(node, ast.Call) and _imports(node.func):
            yield _called(package, node), inside, node.lineno


def _resolved(package, level, module):
    """The dotted name an import of module reaches, level packages up from
    package; an absolute import when level is 0."""
    if not level:
        return module
    base = package.split(".")
    base = base[:len(base) - level + 1]
    return ".".join(base + ([module] if module else []))


def _imports(function):
    """Whether a call of this function imports a module by name."""
    if isinstance(function, ast.Name):
        return function.id in IMPORTING_CALLS
    return isinstance(function, ast.Attribute) and \
        function.attr in IMPORTING_CALLS


def _called(package, call):
    """What an importing call reaches, or None when its first argument is
    not a name written in the source."""
    if not call.args or not isinstance(call.args[0], ast.Constant) or \
            not isinstance(call.args[0].value, str):
        return None
    written = call.args[0].value
    level = len(written) - len(written.lstrip("."))
    return _reached(_resolved(package, level, written[level:]))


def _reached(name):
    return name if name.split(".")[0] == ROOT else name.split(".")[0]


def crossings(name, source, known):
    """Each import of a module that crosses the rule, described."""
    kind = kind_of(name)
    found = []
    for target, inside, line in imports(name, source, known):
        if target is None:
            found.append(f"{name}, line {line}: an import by a call names "
                         "no module in the source, and cannot be checked")
            continue
        where = f"{name}, line {line}: {target}"
        if target.split(".")[0] != ROOT:
            if target in FORBIDDEN:
                found.append(f"{where} is never imported")
            elif target == DRIVER[0]:
                if name != DRIVER[1]:
                    found.append(f"{where} is imported in {DRIVER[1]} alone")
            elif target not in sys.stdlib_module_names:
                found.append(f"{where} is outside the standard library")
            continue
        reached = kind_of(target)
        if kind == "adapter" and reached == "adapter" and \
                target.split(".")[2] == name.split(".")[2]:
            continue
        if kind == "registry" and reached == "adapter" and inside:
            continue
        if reached not in RULES.get(kind, ()):
            found.append(f"{where} crosses the rule for {kind}")
    return found


def reads_the_environment(source):
    for node in ast.walk(ast.parse(source)):
        if (isinstance(node, ast.Attribute) and node.attr in ENVIRONMENT
                or isinstance(node, ast.Name) and node.id in ENVIRONMENT
                or isinstance(node, ast.alias)
                and node.name.rpartition(".")[2] in ENVIRONMENT):
            return True
    return False


def test_the_source_read_is_the_package_under_test():
    assert PACKAGE.name == ROOT
    assert (PACKAGE / "__init__.py").samefile(mindpalace.__file__)
    found = modules()
    assert {"mindpalace.store.port", "mindpalace.logic.checking",
            "mindpalace.prompts"} <= set(found)


def test_every_module_falls_under_a_rule():
    assert [name for name in modules() if kind_of(name) not in RULES] == []


def test_no_import_crosses_the_rule():
    known = modules()
    found = [crossing for name, path in known.items()
             for crossing in crossings(name, path.read_text(), known)]
    assert found == []


def test_no_module_imports_theophilus_or_sqlite3():
    known = modules()
    found = {name: target for name, path in known.items()
             for target, _, _ in imports(name, path.read_text(), known)
             if target in FORBIDDEN}
    assert found == {}


def test_no_module_reads_the_environment():
    assert [name for name, path in modules().items()
            if reads_the_environment(path.read_text())] == []


# The rule itself, on sources written for it, against the modules the
# package is planned to hold.
PACKAGES = ("mindpalace", "mindpalace.logic", "mindpalace.prompts",
            "mindpalace.store", "mindpalace.store.sqlite")
PLANNED = {name: Path("__init__.py") for name in PACKAGES} | {
    name: Path(f"{name.rpartition('.')[2]}.py")
    for name in ("mindpalace.errors", "mindpalace.interface",
                 "mindpalace.keys", "mindpalace.palace",
                 "mindpalace.ignorable",
                 "mindpalace.logic.times", "mindpalace.logic.names",
                 "mindpalace.store.port", "mindpalace.store.sqlite.driver",
                 "mindpalace.store.sqlite.record")}


@pytest.mark.parametrize("name, source", [
    ("mindpalace.logic.times", "from ..store import sqlite"),
    ("mindpalace.logic.times", "from ..store.sqlite import record"),
    ("mindpalace.logic.times", "from .. import palace"),
    ("mindpalace.logic.times", "from ..store import open_store"),
    ("mindpalace.logic.times", "from .. import keys"),
    ("mindpalace.logic.times", "import sqlite3"),
    ("mindpalace.logic.times", "import theophilus.core"),
    ("mindpalace.logic.times", "import sqlcipher3"),
    ("mindpalace.logic.times", "import yaml"),
    ("mindpalace.prompts", "from ..logic import text"),
    ("mindpalace.prompts", "from .. import errors"),
    ("mindpalace.store.port", "from ..logic import times"),
    ("mindpalace.store.sqlite.record", "from ...logic import times"),
    ("mindpalace.store.sqlite.record", "from ... import prompts"),
    ("mindpalace.store.sqlite.record", "import sqlcipher3"),
    ("mindpalace.store", "from .sqlite import SqliteStore"),
    ("mindpalace.palace", "from .store.sqlite import SqliteStore"),
    ("mindpalace.errors", "from . import interface"),
    ("mindpalace.ignorable", "from . import errors"),
    ("mindpalace.ignorable", "from .prompts import TAGS"),
    ("mindpalace.store.port", "from ..ignorable import IGNORABLE"),
    ("mindpalace.logic.times", "import _sqlite3"),
    ("mindpalace.store.sqlite.record", "import _sqlite3"),
    ("mindpalace.logic.times",
     "import importlib\nimportlib.import_module('sqlite3')"),
    ("mindpalace.logic.times", "__import__('sqlite3')"),
    ("mindpalace.logic.times", "def later():\n    __import__('sqlcipher3')"),
    ("mindpalace.logic.times", "from importlib import import_module\n"
                               "import_module('..store.sqlite', __package__)"),
    ("mindpalace.palace",
     "import importlib\nimportlib.import_module('mindpalace.store.sqlite')"),
    ("mindpalace.logic.times",
     "import importlib\nname = 'sqlite3'\nimportlib.import_module(name)"),
])
def test_an_import_that_crosses_the_rule_is_found(name, source):
    assert len(crossings(name, source, PLANNED)) == 1


@pytest.mark.parametrize("name, source", [
    ("mindpalace.logic.times", "from ..store.port import Unit"),
    ("mindpalace.logic.times", "from ..store import port"),
    ("mindpalace.logic.times", "from . import names\nfrom .. import prompts"),
    ("mindpalace.logic.times", "from ..errors import NotFoundError"),
    ("mindpalace.store.sqlite.driver", "import sqlcipher3\nfrom .. import port"),
    ("mindpalace.store.sqlite.record", "from . import driver\n"
                                       "from ...keys import check_key"),
    ("mindpalace.store", "def open_store():\n"
                         "    from .sqlite import SqliteStore\n"),
    ("mindpalace.palace", "from .store import open_store\n"
                          "from .store.port import StatementError\n"
                          "from .logic import times"),
    ("mindpalace.store", "import importlib\n"
                         "def open_store():\n"
                         "    importlib.import_module('.sqlite', __package__)"),
    ("mindpalace.logic.times", "import importlib\n"
                               "importlib.import_module('mindpalace.logic')"),
    ("mindpalace", "from .palace import MindPalace\n"
                   "from .logic.times import day_of"),
    ("mindpalace.prompts", "from ..ignorable import IGNORABLE"),
    ("mindpalace.logic.names", "from ..ignorable import IGNORABLE"),
])
def test_an_import_within_the_rule_is_allowed(name, source):
    assert crossings(name, source, PLANNED) == []


@pytest.mark.parametrize("source", [
    "import os\nos.environ['HOME']", "from os import getenv",
    "import os\nos.getenv('HOME')", "from os import environ as e"])
def test_a_read_of_the_environment_is_found(source):
    assert reads_the_environment(source)


def test_a_module_under_no_rule_is_found():
    assert kind_of("mindpalace.helpers") is None
    assert kind_of("mindpalace.keys.more") is None


def test_importing_all_of_logic_and_the_port_loads_no_database_driver():
    """Run in a process of its own, so that nothing this run has imported
    counts."""
    script = f"""
import importlib, json, pkgutil, sys
sys.path.insert(0, {str(PACKAGE.parent)!r})
import mindpalace.logic
names = ["mindpalace.store.port"] + [
    found.name for found in pkgutil.walk_packages(
        mindpalace.logic.__path__, "mindpalace.logic.")]
for name in names:
    importlib.import_module(name)
print(json.dumps({{
    "package": mindpalace.__file__,
    "imported": sorted(names),
    "drivers": sorted(name for name in sys.modules
                      if name.split(".")[0] in ("sqlite3", "_sqlite3",
                                                 "sqlcipher3")),
}}))
"""
    run = subprocess.run([sys.executable, "-I", "-c", script],
                         capture_output=True, text=True, timeout=120)
    assert run.returncode == 0, run.stderr
    found = json.loads(run.stdout)
    assert Path(found["package"]).resolve().parent == PACKAGE
    assert {"mindpalace.store.port", "mindpalace.logic.checking",
            "mindpalace.logic.text"} <= set(found["imported"])
    assert found["drivers"] == []
