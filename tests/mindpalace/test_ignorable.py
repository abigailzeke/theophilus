"""The table of characters that show nothing is a rule of its own, in a
leaf module at the package's root that imports nothing of the package:
the prompts break a tag or a heading past them, and the names find a name
made of them, each reading the one table, and neither reaching into the
other for it."""

import ast
import importlib
from pathlib import Path

import mindpalace
from mindpalace.logic.names import shows_nothing
from mindpalace.prompts import break_structure

PACKAGE = Path(mindpalace.__file__).resolve().parent


def imported(path):
    """Every module a source imports, as it names it, a relative one with
    its dots."""
    found = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            found.append("." * node.level + (node.module or ""))
    return found


def leaf():
    return importlib.import_module("mindpalace.ignorable")


def test_the_table_is_a_leaf_module_that_imports_nothing_of_the_package():
    path = Path(leaf().__file__)
    assert path.parent == PACKAGE
    assert [name for name in imported(path) if name.startswith(".")
            or name.split(".")[0] == "mindpalace"] == []
    assert leaf().IGNORABLE
    assert all(low <= high for low, high in leaf().IGNORABLE)


def test_the_names_take_the_table_from_the_leaf_and_nothing_of_prompts():
    sources = imported(PACKAGE / "logic" / "names.py")
    assert "..ignorable" in sources
    assert [name for name in sources
            if name in ("..", "..prompts")] == []


def test_the_prompts_take_the_table_from_the_leaf():
    assert "..ignorable" in imported(PACKAGE / "prompts" / "__init__.py")


def test_each_range_is_read_alike_by_both_rules():
    for low, high in leaf().IGNORABLE:
        for character in {chr(low), chr(high)}:
            assert shows_nothing(character)
            assert break_structure(f"<{character}/message>") == \
                f"<\\{character}/message>"
            assert break_structure(f"{character}# x") == f"{character}\\# x"
