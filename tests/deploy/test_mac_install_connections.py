"""Through the install: the launch agent gives
Theophilus the user's own Claude Code configuration file, `~/.claude.json`,
by THEOPHILUS_OFFER_SERVERS_FROM, so that the settings screen offers the
user's own MCP servers to copy. The install writes the variable itself,
so an update writes it again from the home folder, and never carries over
a value of the installed one; it reads and writes nothing of the file.
Each runs against a home folder of its own, with a Recorder for its System
(mac_support.py)."""

import json
import plistlib
from pathlib import Path

import pytest

from mac_support import install
from deployment import AWAKE_LABEL, LABEL, OFFER_SERVERS_FROM, WRITTEN, Paths


@pytest.fixture
def installed(home, repo, recorder):
    """Theophilus installed and running."""
    assert install(recorder(), repo) == 0
    paths = Paths(home)
    return {LABEL: str(paths.plist(LABEL)),
            AWAKE_LABEL: str(paths.plist(AWAKE_LABEL))}


def variables(home: Path) -> dict:
    with open(Paths(home).plist(LABEL), "rb") as file:
        return plistlib.load(file)["EnvironmentVariables"]


def test_the_launch_agent_names_the_users_own_claude_code_file(
        home, repo, recorder):
    assert install(recorder(), repo) == 0
    assert variables(home)[OFFER_SERVERS_FROM] == str(home / ".claude.json")
    assert OFFER_SERVERS_FROM == "THEOPHILUS_OFFER_SERVERS_FROM"


def test_an_update_writes_it_again_and_carries_no_other_value(
        home, repo, recorder, installed):
    paths = Paths(home)
    with open(paths.plist(LABEL), "rb") as file:
        agent = plistlib.load(file)
    agent["EnvironmentVariables"][OFFER_SERVERS_FROM] = "/elsewhere.json"
    paths.plist(LABEL).write_bytes(plistlib.dumps(agent))
    assert OFFER_SERVERS_FROM in WRITTEN
    rec = recorder(signed_in=True, loaded=installed)
    assert install(rec, repo) == 0, rec.warned
    assert variables(home)[OFFER_SERVERS_FROM] == str(home / ".claude.json")


def test_the_file_is_neither_read_nor_written_by_the_install(home, repo,
                                                            recorder):
    file = home / ".claude.json"
    file.write_text(json.dumps({"mcpServers": {"m": {"command": "x"}}}))
    before = (file.read_bytes(), file.stat().st_mtime_ns)
    assert install(recorder(), repo) == 0
    assert (file.read_bytes(), file.stat().st_mtime_ns) == before


def test_with_no_file_the_install_still_names_it(home, repo, recorder):
    assert not (home / ".claude.json").exists()
    assert install(recorder(), repo) == 0
    assert variables(home)[OFFER_SERVERS_FROM] == str(home / ".claude.json")
    assert not (home / ".claude.json").exists()
