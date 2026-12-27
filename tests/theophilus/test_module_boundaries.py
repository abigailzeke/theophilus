"""What each part that knows of the modules may know of the others, read from
the source as test_dashboard_boundaries.py reads the dashboard's: the list
knows the rule of names and that of a line, the port of a module nothing, that
of its panels the first one's words, the adapters of the two the ports, the
list and the SDK, and what the modules are the port, the list, the tools'
names and the words that begin a line of Theophilus's.
Those words stand in one place. And no code of Theophilus or of the App names
a module, a tool of one or an operation, with those of Hudson, the module that
ships, read from its own code. And the day that Hudson gives in rows is the
block that Theophilus takes, since neither imports the other."""

import ast
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from hudson.composition import _tools
from hudson.core.definitions import shipped
from hudson.core.schedule import HAS, KIND, MOST
from hudson.names import CODE as CODE_NAME
from hudson.names import PRODUCT

from test_boundaries import KNOWN, SDK, imports, is_standard
from theophilus.panel_blocks import KINDS

REPO = Path(__file__).resolve().parents[2]

ADDED = "theophilus.added"
LIST = "theophilus.module_list"
MODULES = "theophilus.modules"
NAMES = "theophilus.claude_code_tools"
PORT = "theophilus.ports.module_server"
PANELS = "theophilus.ports.panel_server"
KEYS = "theophilus.ports.secret_store"
PLAIN_TEXT = "theophilus.plain_text"
ADAPTER = "theophilus.adapters.outbound.mcp_modules"

# Each part, with every module and package it may import.
MAY_KNOW = {
    LIST: {NAMES, PLAIN_TEXT},
    PORT: set(),
    PANELS: {PORT},
    # The SDK, with what it brings: test_boundaries.py has those.
    ADAPTER: {LIST, PORT, PANELS, KEYS, *SDK},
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


# The code of Theophilus, and that of the App, by the folders that hold it.
CODE = {"theophilus": ("src/theophilus", ".py"),
        "the App": ("web/src", ".ts", ".vue", ".css")}


def hudsons():
    """The names of the module that ships, of its tools and of its operations,
    as its own code has them."""
    names = [PRODUCT, CODE_NAME]
    for tool in _tools(SimpleNamespace(part=lambda name: names.append(name))):
        names += [operation.name for operation in tool.operations()]
    for definition in shipped():
        names += [definition.id, definition.title]
    return {name.casefold() for name in names}


def test_the_names_are_read_from_hudsons_own_code():
    assert {"hudson", "scratch-pad", "read_scratch_pad", "planner",
            "read_collection"} <= hudsons()


@pytest.mark.parametrize("code", CODE)
def test_no_code_names_a_module_a_tool_or_an_operation(code):
    """Nor a tool by its name's words, however they are joined."""
    folder, *kinds = CODE[code]
    files = [path for path in sorted((REPO / folder).rglob("*"))
             if path.suffix in kinds and "app_files" not in path.parts]
    assert len(files) > 50
    names = [re.compile(re.sub(r"[-_ ]", "[-_ ]?", name))
             for name in sorted(hudsons())]
    assert {(str(path.relative_to(REPO)), name.pattern) for path in files
            for name in names if name.search(
                path.read_text(encoding="utf-8").casefold())} == set()


def test_the_day_that_hudson_gives_is_the_block_that_theophilus_takes():
    """By what a thing of it may have, and by how many it holds."""
    kind = KINDS[KIND]
    assert (set(HAS), MOST) == (set(kind.fields), kind.most)
