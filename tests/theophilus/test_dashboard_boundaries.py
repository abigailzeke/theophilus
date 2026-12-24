"""What each part of the dashboard may know of the others, read from the
source as test_boundaries.py reads the rest: the registry and the blocks
know no other module, a definition knows the blocks alone, the file knows
the interface it is reached by and the writer of a whole file, and the join
knows the three interfaces it joins and none of what is behind them."""

import pytest

from test_boundaries import KNOWN, imports, is_standard

BLOCKS = "theophilus.panel_blocks"
DEFINITIONS = "theophilus.panel_definitions"
REGISTRY = "theophilus.tool_registry"

# Each part, with every module of the package it may import.
MAY_KNOW = {
    REGISTRY: set(),
    BLOCKS: set(),
    DEFINITIONS: {BLOCKS},
    "theophilus.dashboard_file": {"theophilus.dashboard",
                                  "theophilus.whole_file"},
    "theophilus.tool_sources": {REGISTRY, "theophilus.claude_code_tools"},
    "theophilus.own_data": {
        BLOCKS, REGISTRY, "theophilus.outputs",
        "theophilus.ports.conversation", "theophilus.ports.files",
        "theophilus.ports.memory", "theophilus.ports.provider",
        "theophilus.ports.secret_store"},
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
