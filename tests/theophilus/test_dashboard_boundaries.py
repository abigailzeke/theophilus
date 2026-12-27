"""What each part of the dashboard may know of the others, read from the
source as test_boundaries.py reads the rest: the registry, plain text and what
writes an icon anew know no other module, the blocks know plain text alone, a
definition knows those last three, what a message quotes knows the blocks and
the words that begin a line of Theophilus's, the file knows the interface it
is reached by and the writer of a whole file, that of what the modules offered
the writer alone, the modules' panels the ports that they come by and what a
panel is, and the join knows the three interfaces it joins and none of what is
behind them. And what may know of the
work queue: the tools that change it, the panel that shows it, the log that
records it and the root that wires them, so that nothing that decides a
permission reads an item; and what tells whose a call is knows no other module
either."""

import pytest

from test_boundaries import KNOWN, imports, is_standard

ADDED = "theophilus.added"
BLOCKS = "theophilus.panel_blocks"
PLAIN_TEXT = "theophilus.plain_text"
CALLERS = "theophilus.callers"
DEFINITIONS = "theophilus.panel_definitions"
ICON = "theophilus.panel_icon"
OFFERED = "theophilus.offered_file"
QUOTES = "theophilus.quotes"
REGISTRY = "theophilus.tool_registry"
QUEUE = "theophilus.work_queue"
TOOLS = "theophilus.queue_tools"

# Each part, with every module of the package it may import.
MAY_KNOW = {
    REGISTRY: set(),
    PLAIN_TEXT: set(),
    CALLERS: set(),
    ICON: set(),
    BLOCKS: {PLAIN_TEXT},
    DEFINITIONS: {BLOCKS, ICON, PLAIN_TEXT},
    QUOTES: {ADDED, BLOCKS},
    "theophilus.dashboard_file": {"theophilus.dashboard",
                                  "theophilus.whole_file"},
    OFFERED: {"theophilus.whole_file"},
    "theophilus.module_panels": {
        BLOCKS, DEFINITIONS, OFFERED, REGISTRY, "theophilus.module_list",
        "theophilus.ports.module_server", "theophilus.ports.panel_server"},
    "theophilus.tool_sources": {REGISTRY, "theophilus.claude_code_tools"},
    "theophilus.own_data": {
        BLOCKS, PLAIN_TEXT, REGISTRY, "theophilus.file_types",
        "theophilus.outputs", "theophilus.ports.conversation",
        "theophilus.ports.files", "theophilus.ports.memory",
        "theophilus.ports.provider", "theophilus.ports.secret_store", QUEUE},
    QUEUE: {BLOCKS, PLAIN_TEXT, "theophilus.file_types",
            "theophilus.ports.files", "theophilus.whole_file"},
    TOOLS: {ADDED, PLAIN_TEXT, QUEUE, "theophilus.outputs",
            "theophilus.ports.files", "theophilus.ports.notices"},
    "theophilus.dashboard": {BLOCKS, DEFINITIONS, REGISTRY},
}


@pytest.mark.parametrize("name", sorted(MAY_KNOW))
def test_each_part_knows_only_the_interfaces_it_joins(name):
    source = KNOWN[name].read_text(encoding="utf-8")
    known = {module for module in imports(name, source)
             if not is_standard(module)}
    assert known == MAY_KNOW[name]


@pytest.mark.parametrize("name", sorted(KNOWN))
def test_no_other_part_reaches_the_file_or_the_registry(name):
    """The composition root wires them, and the log records the file."""
    source = KNOWN[name].read_text(encoding="utf-8")
    reached = set(imports(name, source))
    if name not in ("theophilus.composition", "theophilus.recording"):
        assert "theophilus.dashboard_file" not in reached
    if name not in ("theophilus.composition", *MAY_KNOW):
        assert REGISTRY not in reached
        assert "theophilus.tool_sources" not in reached


@pytest.mark.parametrize("name", sorted(KNOWN))
def test_the_queue_is_known_to_what_changes_shows_and_records_it(name):
    reached = set(imports(name, KNOWN[name].read_text(encoding="utf-8")))
    if name not in ("theophilus.composition", "theophilus.recording",
                    "theophilus.own_data", TOOLS):
        assert QUEUE not in reached
    if name not in ("theophilus.composition", "theophilus.tool_server"):
        assert TOOLS not in reached
