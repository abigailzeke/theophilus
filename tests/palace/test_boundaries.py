"""The boundaries of the memory service, read from the source with ast.

  theophilus, mindpalace   neither is imported by palace, and neither
                           imports it
  ports                    the standard library, and other ports
  core                     the standard library, the core and the ports
  inbound                  the standard library, itself, the core and the
                           names
  outbound                 each adapter the standard library, itself and the
                           ports, and no adapter another; and the
                           database's alone, in the module that is its face,
                           whole_file, for the copy of a memory
  the smaller parts        the standard library, and of the package only
                           whole_file, for keys, the settings and the
                           service's log, and the ports, for these last two,
                           which are adapters of theirs
  composition              imported by the entry point alone, and the one
                           module that reads the environment
  the driver               sqlcipher3, the one package from outside the
                           standard library, in one module alone
  the protocol             known to inbound alone, but for the one flag by
                           which Claude Code is given no server of it
  the functions of a run   named by no adapter, which is given the name of one
                           where it is asked about it

An import made by a call is read as any other when the source names its
module, and breaks the rule when it does not."""

import ast
import re
import sys
import tomllib
from pathlib import Path

import pytest

from palace.core.consolidation import functions

REPOSITORY = Path(__file__).resolve().parents[2]
SOURCE = REPOSITORY / "src"
DRIVER = "palace.outbound.sqlite.driver"
CALLS = {"import_module", "__import__"}
ENVIRONMENT = {"environ", "environb", "getenv", "getenvb"}


def modules(package):
    """Every module of a package, by its dotted name, with its source."""
    found = {}
    for path in sorted((SOURCE / package).rglob("*.py")):
        parts = path.relative_to(SOURCE).with_suffix("").parts
        name = ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
        found[name] = path.read_text(encoding="utf-8")
    return found


PALACE = modules("palace")


def imports(name, source):
    """Each module that the source of a module imports, by its dotted name,
    or None for an import by a call that does not name it."""
    base = name.split(".")
    if not (SOURCE / Path(*base)).is_dir():
        base = base[:-1]
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            above = base[:len(base) - node.level + 1] if node.level else []
            module = ".".join([*above, *filter(None, [node.module])])
            for alias in node.names:
                inside = f"{module}.{alias.name}"
                yield inside if inside in PALACE else module
        elif isinstance(node, ast.Call) and getattr(
                node.func, "attr", getattr(node.func, "id", None)) in CALLS:
            first = node.args[0] if node.args else None
            yield first.value if isinstance(first, ast.Constant) else None


def _under(name, *packages):
    return any(name == each or name.startswith(f"{each}.")
               for each in packages)


# What each part may import of the package.
MAY = {
    "palace.ports": ("palace.ports",),
    "palace.core": ("palace.core", "palace.ports"),
    "palace.inbound": ("palace.inbound", "palace.core", "palace.names"),
    "palace.outbound": (),
    "palace.outbound.sqlite": ("palace.outbound.sqlite", "palace.ports"),
    "palace.outbound.claude_code": ("palace.outbound.claude_code",
                                    "palace.ports"),
    "palace.names": (), "palace.whole_file": (), "palace.folder": (),
    "palace.settings": ("palace.whole_file", "palace.ports"),
    "palace.keys": ("palace.whole_file",),
    "palace.service_log": ("palace.whole_file", "palace.ports"),
    "palace.__main__": ("palace.composition",),
}

# What one module may import beside, and none under it.
ALONE = {"palace.outbound.sqlite": ("palace.whole_file",)}


def broken(name, source):
    """Each way a module of palace breaks a boundary."""
    found = []
    for module in imports(name, source):
        where = f"{name} imports {module}"
        if module is None:
            found.append(f"{name} imports what it does not name")
        elif module.split(".")[0] == "palace":
            if name != "palace.composition" and not any(
                    _under(name, part) and _under(module, *may)
                    for part, may in MAY.items()) and not _under(
                        module, *ALONE.get(name, ())):
                found.append(where)
        elif module.split(".")[0] == "sqlcipher3":
            if name != DRIVER:
                found.append(where)
        elif module.split(".")[0] not in sys.stdlib_module_names or \
                module.split(".")[0] in ("sqlite3", "_sqlite3"):
            found.append(where)
    return found


def reads_the_environment(source):
    return any(getattr(node, "attr", None) in ENVIRONMENT
               or isinstance(node, ast.alias) and node.name in ENVIRONMENT
               for node in ast.walk(ast.parse(source)))


def test_the_parts_the_rules_name_are_there():
    assert {*MAY, DRIVER, "palace.composition", "palace.__main__",
            "palace.names", "palace.ports.db", "palace.ports.log",
            "palace.ports.words", "palace.ports.provider",
            "palace.ports.settings", "palace.core.memory",
            "palace.outbound.claude_code",
            "palace.inbound.mcp_server"} <= set(PALACE)


def test_every_module_has_a_rule():
    """But the package itself, which imports nothing, and the composition
    root, which may import anything."""
    assert [name for name in PALACE if not _under(name, *MAY)] == \
        ["palace", "palace.composition"]
    assert list(imports("palace", PALACE["palace"])) == []


@pytest.mark.parametrize("name", sorted(PALACE))
def test_each_module_keeps_the_boundaries(name):
    assert broken(name, PALACE[name]) == []


@pytest.mark.parametrize("other", ["theophilus", "mindpalace"])
def test_neither_imports_the_other(other):
    others = modules(other)
    assert len(others) > 10
    assert [name for name, source in others.items()
            for module in imports(name, source)
            if module and _under(module, "palace")] == []
    assert [name for name, source in PALACE.items()
            for module in imports(name, source)
            if module and _under(module, other)] == []


def test_a_run_has_one_way_to_a_model():
    """So that what it does with every answer it does once, whatever was
    asked."""
    assert [name for name, source in PALACE.items()
            if ".complete(" in source] == ["palace.core.running"]


def test_the_environment_is_read_by_the_composition_root_alone():
    assert [name for name, source in PALACE.items()
            if reads_the_environment(source)] == ["palace.composition"]


# The words of the protocol, and the one module that has one of them in the
# name of a flag, which is not looked at there.
PROTOCOL = ("jsonrpc", "json-rpc", "2026-07-28", "tools/call", "mcp-",
            "modelcontextprotocol")
FLAG = {"palace.outbound.claude_code": '"--strict-mcp-config"'}


def knows_the_protocol(name, source):
    source = source.replace(FLAG.get(name, "\0"), "", 1).lower()
    return any(word in source for word in PROTOCOL)


def test_the_protocol_is_known_to_the_inbound_part_alone():
    assert [name for name, source in PALACE.items()
            if knows_the_protocol(name, source)
            and not _under(name, "palace.inbound")] == []


@pytest.mark.parametrize("name, source", [
    ("palace.outbound.claude_code", '"Mcp-Name"'),
    ("palace.outbound.claude_code",
     '"--strict-mcp-config" "--strict-mcp-config"'),
    ("palace.outbound.claude_code", '"--strict-mcp-config=x"'),
    ("palace.outbound.claude_code.child", '"--strict-mcp-config"'),
    ("palace.core.memory", '"--strict-mcp-config"')])
def test_the_flag_hides_no_other_word_of_the_protocol(name, source):
    assert knows_the_protocol(name, source)
    assert not knows_the_protocol("palace.outbound.claude_code",
                                  '"--strict-mcp-config"')


def _strings(source):
    """Every string of a source that is not a docstring."""
    tree = ast.parse(source)
    told = {id(node.value) for node in ast.walk(tree)
            if isinstance(node, ast.Expr)}
    return [node.value for node in ast.walk(tree)
            if isinstance(node, ast.Constant) and id(node) not in told
            and isinstance(node.value, str)]


# What the functions of a run call their steps.
NAMES = {name for each in functions(1, None) for name in each.names}
FUNCTIONS = re.compile("|".join(rf"\b{name}\b" for name in NAMES))


def names_a_function(source):
    return any(map(FUNCTIONS.search, _strings(source)))


def test_no_adapter_names_a_function_of_a_run():
    assert [name for name, source in PALACE.items() if
            _under(name, "palace.outbound") and names_a_function(source)] == []


@pytest.mark.parametrize("source, names", [
    ("f\"SELECT {a} WHERE function = 'extract' AND b\"", True),
    ("at = 'decide_event'", True), ("at = 'update_entity_profile'", True),
    ("a = 'json_extract(b)'", False),
    ("def a():\n    'What extract does.'", False)])
def test_a_function_that_is_named_in_a_statement_is_found(source, names):
    assert names_a_function(source) is names


def test_each_step_of_a_run_has_a_prompt_and_no_prompt_is_of_any_other():
    assert {path.stem for path in (SOURCE / "palace/core/prompts").glob(
        "*.md")} == NAMES


def test_the_name_of_each_function_of_a_run_comes_from_one_constant():
    """In the module that knows its steps."""
    assert sorted((text, name) for name, source in PALACE.items()
                  for text in _strings(source)
                  if FUNCTIONS.fullmatch(text)) == [
        ("decide", "palace.core.decided"),
        ("decide_event", "palace.core.decided"),
        ("extract", "palace.core.segments"),
        ("update_entity_profile", "palace.core.updating"),
        ("update_relationship_profile", "palace.core.updating")]


def test_the_products_name_comes_from_one_constant():
    assert [name for name, source in PALACE.items()
            for text in _strings(source) if "Mind Palace" in text] == \
        ["palace.names"]


@pytest.mark.parametrize("name, source", [
    ("palace.core.memory", "from palace.outbound.sqlite import driver"),
    ("palace.core.memory", "from palace.inbound import tools"),
    ("palace.core.memory", "from ..inbound import tools"),
    ("palace.core.memory", "import palace.names"),
    ("palace.core.memory", "from palace.service_log import ServiceLog"),
    ("palace.core.memory", "from palace.whole_file import write_whole"),
    ("palace.outbound.sqlite", "from palace.core.words import words"),
    ("palace.outbound.sqlite", "from palace.keys import read_key"),
    ("palace.outbound.sqlite",
     "from palace.outbound.claude_code import child"),
    ("palace.outbound.claude_code",
     "from palace.outbound.sqlite import driver"),
    ("palace.outbound.claude_code",
     "from palace.settings import SettingsReader"),
    ("palace.outbound.claude_code.child",
     "from palace.whole_file import write_whole"),
    ("palace.core.choices", "from palace.settings import SettingsReader"),
    ("palace.core.choices", "from palace.outbound import claude_code"),
    ("palace.core.log_entries",
     "from palace.service_log import ServiceLog"),
    ("palace.ports.provider", "from palace.settings import MODEL_NAME"),
    ("palace.outbound.sqlite.driver", "import palace.whole_file"),
    ("palace.outbound.provider", "from palace.whole_file import write_whole"),
    ("palace.ports.words", "from palace.core import words"),
    ("palace.service_log", "from palace.settings import SettingsReader"),
    ("palace.core.memory", "import sqlcipher3"),
    ("palace.core.memory", "import sqlite3"),
    ("palace.core.memory", "import yaml"),
    ("palace.core.memory", "import theophilus.http_guard"),
    ("palace.core.memory", "from mindpalace import MindPalace"),
    ("palace.core.memory", "import importlib\n"
                           "importlib.import_module('sqlcipher3')"),
    ("palace.core.memory", "__import__(name)"),
    ("palace.ports.db", "from palace.core import limits"),
    ("palace.inbound.tools", "from palace.outbound import sqlite"),
    ("palace.outbound.sqlite", "from palace.core import times"),
    ("palace.outbound.sqlite.search", "from sqlcipher3 import dbapi2"),
    ("palace.settings", "from palace.composition import main"),
    ("palace.settings", "from palace.core import limits"),
    ("palace.keys", "from palace.inbound import mcp_server"),
    ("palace.folder", "from palace.keys import read_key"),
    ("palace.service_log", "from palace.core.json_text import written"),
    ("palace.whole_file", "import palace.names"),
    ("palace", "from palace.core import memory")])
def test_an_import_that_breaks_a_boundary_is_found(name, source):
    assert len(broken(name, source)) == 1


def test_the_package_is_in_the_wheel():
    project = tomllib.loads((REPOSITORY / "pyproject.toml").read_text())
    assert "src/palace" in project["tool"]["hatch"]["build"]["targets"][
        "wheel"]["packages"]
