"""The boundaries of the log's parts, read from the source with ast as
test_boundaries.py reads the rest: the Log port imports the standard
library alone, and the recording module is imported by the composition
root alone (docs/theophilus.md, 4 and 8.2)."""

import pytest

from test_boundaries import (
    COMPOSITION_ROOT,
    KNOWN,
    PORTS,
    broken,
    imports,
    is_standard,
)

LOG_PORT = f"{PORTS}.log"
RECORDING = "theophilus.recording"


def recording_broken(name, source):
    """Each way the source of the module name imports the recording
    module, when it is not the composition root."""
    return [f"{name} imports {RECORDING}, which the composition root "
            f"alone imports"
            for module in imports(name, source)
            if module == RECORDING and name != COMPOSITION_ROOT]


def test_the_log_port_and_the_recording_module_are_found():
    assert {LOG_PORT, RECORDING} <= set(KNOWN)


def test_the_log_port_imports_the_standard_library_alone():
    source = KNOWN[LOG_PORT].read_text(encoding="utf-8")
    assert all(is_standard(module) for module in imports(LOG_PORT, source))
    assert broken(LOG_PORT, source) == []


@pytest.mark.parametrize("name", sorted(KNOWN))
def test_only_the_composition_root_imports_the_recording_module(name):
    assert recording_broken(name,
                            KNOWN[name].read_text(encoding="utf-8")) == []


@pytest.mark.parametrize("name, source", [
    ("theophilus.adapters.inbound.api_server",
     "from theophilus.recording import Recorder"),
    ("theophilus.guardrails", "from . import recording"),
    ("theophilus.use_cases.chat_turn", "import theophilus.recording"),
    ("theophilus.tool_server", "from .recording import masked"),
])
def test_another_module_importing_the_recording_module_is_found(name,
                                                                source):
    assert recording_broken(name, source) != []


@pytest.mark.parametrize("source", [
    "from theophilus.recording import Recorder",
    "from theophilus.adapters.outbound.sqlite_log import SqliteLog",
    "from theophilus.user_settings import Grant",
])
def test_the_log_port_importing_more_than_the_standard_library_is_found(
        source):
    assert broken(LOG_PORT, source) != []


def test_the_composition_root_may_import_the_recording_module():
    assert recording_broken(COMPOSITION_ROOT,
                            "from theophilus.recording import Recorder") == []
