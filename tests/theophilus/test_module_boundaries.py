"""What each part that knows of the modules may know of the others, read from
the source as test_dashboard_boundaries.py reads the dashboard's: the list
knows the rule of names alone, the port of a module nothing, its adapter the
ports, the list and the SDK, and what the modules are the port, the list, the
tools' names and the words that begin a line of Theophilus's. Those words
stand in one place."""

import ast

import pytest

from test_boundaries import KNOWN, imports, is_standard

ADDED = "theophilus.added"
LIST = "theophilus.module_list"
MODULES = "theophilus.modules"
NAMES = "theophilus.claude_code_tools"
PORT = "theophilus.ports.module_server"
KEYS = "theophilus.ports.secret_store"
ADAPTER = "theophilus.adapters.outbound.mcp_modules"

# Each part, with every module and package it may import.
MAY_KNOW = {
    LIST: {NAMES},
    PORT: set(),
    ADAPTER: {LIST, PORT, KEYS, "mcp", "mcp_types", "httpx2"},
    ADDED: set(),
    MODULES: {ADDED, LIST, PORT, NAMES},
}


@pytest.mark.parametrize("name", sorted(MAY_KNOW))
def test_each_part_knows_only_what_it_stands_on(name):
    source = KNOWN[name].read_text(encoding="utf-8")
    known = {module for module in imports(name, source)
             if module is None or not is_standard(module)}
    assert known <= MAY_KNOW[name]


def texts(name):
    """Each text that the code of a module holds, with one that is written in
    pieces whole, and with what stands in a formatted one left out."""
    for node in ast.walk(ast.parse(KNOWN[name].read_text(encoding="utf-8"))):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            yield node.value


def test_the_words_that_begin_an_added_line_stand_in_one_place():
    [words] = [text for text in texts(ADDED) if text.endswith("the user.")
               and "\n" not in text]
    assert [name for name in sorted(KNOWN)
            if any(words in text for text in texts(name))] == [ADDED]
