"""Through the install and the removal: the launch agent gives Theophilus
a folder of its own beside its others, `Runs` in its support folder, by
THEOPHILUS_RUN_DIR, where each run of
Claude Code is given its MCP servers and the session context by files the
user alone can read. The install writes the variable itself, so an update
writes it again and never carries an old value over; the removal always
removes the folder, which holds nothing once Theophilus has stopped but
what a crash left, whatever the user answers about the data. Each runs
against a home folder of its own, with a Recorder for its System
(mac_support.py)."""

import os
import plistlib

from mac_support import install, put_data, remove
from deployment import LABEL, RUN_DIR, WRITTEN, Paths


def variables(home):
    with open(Paths(home).plist(LABEL), "rb") as file:
        return plistlib.load(file)["EnvironmentVariables"]


def test_the_launch_agent_names_the_runs_folder(home, repo, recorder):
    assert install(recorder(), repo) == 0
    paths = Paths(home)
    assert RUN_DIR == "THEOPHILUS_RUN_DIR"
    assert variables(home)[RUN_DIR] == str(paths.support / "Runs")
    assert paths.runs == paths.support / "Runs"


def test_an_update_writes_it_again_and_carries_no_other_value(
        home, repo, recorder):
    rec = recorder()
    assert install(rec, repo) == 0
    paths = Paths(home)
    with open(paths.plist(LABEL), "rb") as file:
        agent = plistlib.load(file)
    agent["EnvironmentVariables"][RUN_DIR] = "/elsewhere"
    paths.plist(LABEL).write_bytes(plistlib.dumps(agent))
    assert RUN_DIR in WRITTEN
    again = recorder(signed_in=True, loaded=dict(rec.loaded))
    assert install(again, repo) == 0, again.warned
    assert variables(home)[RUN_DIR] == str(paths.runs)


def test_the_removal_removes_the_folder_and_keeps_the_data(home, repo,
                                                           recorder):
    rec = recorder()
    assert install(rec, repo) == 0
    put_data(home)
    paths = Paths(home)
    paths.runs.mkdir(mode=0o700)
    (paths.runs / ("servers-" + "a" * 32 + ".json")).write_text("{}")
    removing = recorder(signed_in=True, loaded=dict(rec.loaded))
    assert remove(removing) == 0, removing.warned
    assert not os.path.lexists(paths.runs)
    assert os.path.lexists(paths.settings)


def test_the_removal_with_the_data_leaves_no_support_folder(home, repo,
                                                            recorder):
    rec = recorder()
    assert install(rec, repo) == 0
    paths = Paths(home)
    paths.runs.mkdir(mode=0o700)
    removing = recorder(signed_in=True, loaded=dict(rec.loaded))
    assert remove(removing, "--data", "yes", "--sign-in", "yes") == 0
    assert not os.path.lexists(paths.support)
