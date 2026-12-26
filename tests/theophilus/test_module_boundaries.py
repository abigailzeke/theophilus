"""What each part that knows of the modules may know of the others, read from
the source as test_dashboard_boundaries.py reads the dashboard's: the list
knows the rule of names alone, the port of a module nothing, and its adapter
the ports, the list and the SDK."""

import pytest

from test_boundaries import KNOWN, imports, is_standard

LIST = "theophilus.module_list"
NAMES = "theophilus.claude_code_tools"
PORT = "theophilus.ports.module_server"
KEYS = "theophilus.ports.secret_store"
ADAPTER = "theophilus.adapters.outbound.mcp_modules"

# Each part, with every module and package it may import.
MAY_KNOW = {
    LIST: {NAMES},
    PORT: set(),
    ADAPTER: {LIST, PORT, KEYS, "mcp", "mcp_types", "httpx2"},
}


@pytest.mark.parametrize("name", sorted(MAY_KNOW))
def test_each_part_knows_only_what_it_stands_on(name):
    source = KNOWN[name].read_text(encoding="utf-8")
    known = {module for module in imports(name, source)
             if module is None or not is_standard(module)}
    assert known <= MAY_KNOW[name]
