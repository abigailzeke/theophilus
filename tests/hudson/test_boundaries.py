"""The boundaries of Hudson, read from the source with ast.

  theophilus, palace,      none is imported by hudson, and none imports it
  mindpalace
  ports                    the standard library
  core                     the standard library, the core and the ports
  inbound                  the SDK and what it brings, itself, the core and
                           the names
  outbound                 each adapter its own package, the ports and its
                           own driver, and no adapter another
  the smaller parts        the standard library, and for keys whole_file
  composition              every part. It is imported by the entry point
                           alone, and alone reads the environment
  the driver               sqlcipher3, in one module alone

An import made by a call is read as any other when the source names its
module, and breaks the rule when it does not."""

import ast
import re
import sys
import tomllib
from importlib import metadata
from pathlib import Path

import pytest
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

REPOSITORY = Path(__file__).resolve().parents[2]
SOURCE = REPOSITORY / "src"
DRIVER = "hudson.outbound.sqlite.driver"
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


HUDSON = modules("hudson")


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
                yield inside if inside in HUDSON else module
        elif isinstance(node, ast.Call) and getattr(
                node.func, "attr", getattr(node.func, "id", None)) in CALLS:
            first = node.args[0] if node.args else None
            yield first.value if isinstance(first, ast.Constant) else None


def _under(name, *packages):
    return any(name == each or name.startswith(f"{each}.")
               for each in packages)


def brought_by(distribution):
    """The top names of what a distribution and all that it needs install."""
    wanted, seen = [distribution], set()
    while wanted:
        name = re.match(r"[\w.-]+", wanted.pop())[0].lower().replace("_", "-")
        if name not in seen:
            try:
                needs = metadata.requires(name) or []
            except metadata.PackageNotFoundError:
                continue  # For another system, or an extra that is not had.
            seen.add(name)
            wanted += [each for each in needs if "extra ==" not in each]
    return {top for top, names in metadata.packages_distributions().items()
            if {name.lower().replace("_", "-") for name in names} & seen}


SDK = brought_by("mcp")

# What each part may import of the package.
MAY = {
    "hudson.ports": (),
    "hudson.core": ("hudson.core", "hudson.ports"),
    "hudson.inbound": ("hudson.inbound", "hudson.core", "hudson.names"),
    "hudson.outbound": (),
    "hudson.outbound.sqlite": ("hudson.outbound.sqlite", "hudson.ports"),
    "hudson.names": (), "hudson.whole_file": (), "hudson.folder": (),
    "hudson.passing": (),
    "hudson.log": (), "hudson.keys": ("hudson.whole_file",),
    "hudson.__main__": ("hudson.composition",),
}


def broken(name, source):
    """Each way a module of hudson breaks a boundary."""
    found = []
    for module in imports(name, source):
        top = module and module.split(".")[0]
        if module is None:
            may = False
        elif top == "hudson":
            may = name == "hudson.composition" or any(
                _under(name, part) and _under(module, *allowed)
                for part, allowed in MAY.items())
        elif top == "sqlcipher3":
            may = name == DRIVER
        elif top in ("sqlite3", "_sqlite3"):
            may = False
        else:
            may = top in sys.stdlib_module_names or \
                top in SDK and _under(name, "hudson.inbound")
        if not may:
            found.append(f"{name} imports {module}")
    return found


def reads_the_environment(source):
    return any(getattr(node, "attr", None) in ENVIRONMENT
               or isinstance(node, ast.alias) and node.name in ENVIRONMENT
               for node in ast.walk(ast.parse(source)))


def test_the_parts_the_rules_name_are_there():
    assert {*MAY, DRIVER, "hudson.composition", "hudson.ports.store",
            "hudson.core.tool", "hudson.core.passages",
            "hudson.core.scratch_pad", "hudson.core.schedule",
            "hudson.inbound.operations", "hudson.inbound.panels",
            "hudson.inbound.changes",
            "hudson.inbound.gate", "hudson.inbound.http",
            "hudson.inbound.arriving",
            "hudson.inbound.check", "hudson.outbound.sqlite.schema"
            } <= set(HUDSON)
    assert {"mcp", "mcp_types", "uvicorn", "starlette", "jsonschema", "anyio",
            "httpx2"} <= SDK
    assert not {"sqlcipher3", "pytest", "theophilus"} & SDK


def test_every_module_has_a_rule():
    """But the package itself, which imports nothing, and the composition
    root, which may import any part."""
    assert [name for name in HUDSON if not _under(name, *MAY)] == \
        ["hudson", "hudson.composition"]
    assert list(imports("hudson", HUDSON["hudson"])) == []


@pytest.mark.parametrize("name", sorted(HUDSON))
def test_each_module_keeps_the_boundaries(name):
    assert broken(name, HUDSON[name]) == []


@pytest.mark.parametrize("other", ["theophilus", "mindpalace", "palace"])
def test_neither_imports_the_other(other):
    others = modules(other)
    assert len(others) > 10
    assert [name for name, source in others.items()
            for module in imports(name, source)
            if module and _under(module, "hudson")] == []
    assert [name for name, source in HUDSON.items()
            for module in imports(name, source)
            if module and _under(module, other)] == []


def test_the_environment_is_read_by_the_composition_root_alone():
    assert [name for name, source in HUDSON.items()
            if reads_the_environment(source)] == ["hudson.composition"]


def _strings(source):
    """Every string of a source that is not a docstring."""
    tree = ast.parse(source)
    told = {id(node.value) for node in ast.walk(tree)
            if isinstance(node, ast.Expr)}
    return [node.value for node in ast.walk(tree)
            if isinstance(node, ast.Constant) and id(node) not in told
            and isinstance(node.value, str)]


def test_the_products_name_comes_from_one_constant():
    assert [name for name, source in HUDSON.items()
            for text in _strings(source) if "Hudson" in text] == \
        ["hudson.names"]


@pytest.mark.parametrize("name, source", [
    ("hudson.core.scratch_pad", "from hudson.outbound import sqlite"),
    ("hudson.core.scratch_pad", "from ..inbound import operations"),
    ("hudson.core.scratch_pad", "from hudson.names import PRODUCT"),
    ("hudson.core.scratch_pad", "from hudson.log import Log"),
    ("hudson.core.scratch_pad", "import mcp"),
    ("hudson.core.scratch_pad", "import jsonschema"),
    ("hudson.core.scratch_pad", "import sqlite3"),
    ("hudson.core.scratch_pad", "import sqlcipher3"),
    ("hudson.core.scratch_pad", "__import__(name)"),
    ("hudson.core.tool", "import importlib\n"
                         "importlib.import_module('sqlcipher3')"),
    ("hudson.ports.store", "from hudson.core import tool"),
    ("hudson.ports.store", "import pydantic"),
    ("hudson.inbound.operations", "from hudson.ports import store"),
    ("hudson.inbound.operations", "from hudson.outbound import sqlite"),
    ("hudson.inbound.operations", "from hudson.log import Log"),
    ("hudson.inbound.panels", "from hudson.ports.store import REASONS"),
    ("hudson.inbound.panels", "from hudson.composition import serve"),
    ("hudson.inbound.changes", "from hudson.outbound import sqlite"),
    ("hudson.inbound.http", "import flask"),
    ("hudson.outbound.sqlite", "from hudson.core import scratch_pad"),
    ("hudson.outbound.sqlite", "from hudson.whole_file import write_whole"),
    ("hudson.outbound.sqlite", "from sqlcipher3 import dbapi2"),
    ("hudson.outbound.sqlite", "import httpx2"),
    ("hudson.outbound.covers", "from hudson.outbound import sqlite"),
    ("hudson.keys", "from hudson.folder import Folder"),
    ("hudson.folder", "from hudson.keys import read_key"),
    ("hudson.log", "import uvicorn"),
    ("hudson.folder", "from hudson.composition import main"),
    ("hudson.composition", "import theophilus.http_guard"),
    ("hudson.composition", "from palace.keys import read_key"),
    ("hudson.composition", "from mindpalace import MindPalace"),
    ("hudson.composition", "import mcp"),
    ("hudson", "from hudson.core import tool")])
def test_an_import_that_breaks_a_boundary_is_found(name, source):
    assert len(broken(name, source)) == 1


# What each module of the core may import of the rest, but for the types and
# the words of core.tool.
OF_THE_CORE = {
    "hudson.core.tool": {"hudson.ports.store"},
    "hudson.core.once": {"hudson.ports.store"},
    "hudson.core.text": set(),
    "hudson.core.passages": set(),
    "hudson.core.fields": {"hudson.core.text"},
    "hudson.core.definitions": {"hudson.core.fields", "hudson.core.text"},
    "hudson.core.schedule": set(),
    "hudson.core.collection": {
        "hudson.core.definitions", "hudson.core.fields", "hudson.core.once",
        "hudson.core.passages", "hudson.core.schedule", "hudson.core.text",
        "hudson.ports.store"},
    "hudson.core.collecting": {"hudson.core.collection", "hudson.core.once",
                               "hudson.core.schedule"},
    "hudson.core.scratch_pad": {"hudson.core.once", "hudson.core.passages",
                                "hudson.core.text", "hudson.ports.store"},
}


def test_each_module_of_the_core_knows_no_more_of_it_than_it_may():
    assert {name for name in HUDSON if _under(name, "hudson.core")} == \
        {"hudson.core", *OF_THE_CORE}
    for name, may in OF_THE_CORE.items():
        assert {module for module in imports(name, HUDSON[name])
                if _under(module, "hudson")} <= {"hudson.core.tool", *may}


def test_the_package_is_in_the_wheel_and_these_run_on_the_pinned_sdk():
    project = tomllib.loads((REPOSITORY / "pyproject.toml").read_text())
    assert "src/hudson" in project["tool"]["hatch"]["build"]["targets"][
        "wheel"]["packages"]
    assert f"mcp=={metadata.version('mcp')}" in \
        project["project"]["dependencies"]


def listed():
    """The packages that an install takes on this machine, each with its
    version, by the list of them that both installs have."""
    path = REPOSITORY / "deploy" / "requirements.txt"
    named = [Requirement(line.removesuffix(" \\"))
             for line in path.read_text().splitlines() if line[:1].isalnum()]
    return {each.name: str(each.specifier).removeprefix("==")
            for each in named if not each.marker or each.marker.evaluate()}


# What brings an environment level with the list, run in it from the
# repository's root.
LEVEL = "pip install --require-hashes --only-binary :all: " \
    "-r deploy/requirements.txt"


def here(name):
    """The version of a package that these run on, or None where it is not
    there."""
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def test_these_run_on_the_packages_that_an_install_takes():
    """All that the list names is here, at the versions it names, and every
    package that Hudson's code imports is in the list."""
    versions = listed()
    assert {name: here(name) for name in versions} == versions, (
        f"This environment is not level with the list. From the repository's "
        f"root, run: {LEVEL}")
    given = metadata.packages_distributions()
    brought = {module.split(".")[0] for name, source in HUDSON.items()
               for module in imports(name, source)
               } - sys.stdlib_module_names - {"hudson"}
    imported = {canonicalize_name(each) for top in brought
                for each in given[top]}
    assert {"mcp", "sqlcipher3", "uvicorn"} <= imported <= set(versions)


@pytest.mark.parametrize("found", ["0.0.1", None],
                         ids=["at another version", "not there"])
def test_an_environment_that_is_not_level_is_told_what_brings_it_level(
        monkeypatch, found):
    """By the command that the architecture page has for it."""
    version = metadata.version

    def but_for_one(name):
        if name != "uvicorn":
            return version(name)
        if found is None:
            raise metadata.PackageNotFoundError(name)
        return found
    monkeypatch.setattr(metadata, "version", but_for_one)
    with pytest.raises(AssertionError, match=f"run: {re.escape(LEVEL)}"):
        test_these_run_on_the_packages_that_an_install_takes()
    assert f"`{LEVEL}`" in (REPOSITORY / "ARCHITECTURE.md").read_text()
