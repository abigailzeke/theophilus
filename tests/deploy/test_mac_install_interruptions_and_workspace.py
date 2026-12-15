"""The Mac install: an update that stops half way, the consents job, the
dry run, the Workspace, and what the install never guesses. Each runs
against a home folder of its own, with a Recorder for its System
(mac_support.py). Nothing of the real Mac is touched."""

import os
import plistlib
from pathlib import Path

import pytest

import deployment
from mac_support import (
    Command,
    DryRecorder,
    Recorder,
    install,
    kind,
    put_data,
    remove,
)
from deployment import AWAKE_LABEL, CONSENTS_LABEL, LABEL, Paths


def load(path: Path) -> dict:
    with open(path, "rb") as file:
        return plistlib.load(file)


def running(home: Path) -> dict:
    paths = Paths(home)
    return {LABEL: str(paths.plist(LABEL)),
            AWAKE_LABEL: str(paths.plist(AWAKE_LABEL))}


class Interrupted(Recorder):
    """A Recorder whose person presses Ctrl-C while the command of the kind
    given runs."""

    def __init__(self, home, at, **given):
        super().__init__(home, **given)
        self.at = at

    def run(self, command, **given):
        argv = [str(part) for part in command]
        if kind(argv) == self.at:
            self.commands.append(Command(argv, None, None, False))
            if self.at == "pip install":
                # pip had begun: the new program is there, half made.
                (Paths(self.home).program / "half").write_text("half")
            raise KeyboardInterrupt
        return super().run(command, **given)


class Unanswered(Recorder):
    """A Recorder whose consents job is still waiting on macOS's dialogs
    when the person presses Ctrl-C."""

    def consents_job(self, arguments):
        pass

    def sleep(self, seconds):
        raise KeyboardInterrupt


class StatusUnanswered(Recorder):
    """A Recorder whose Claude Code does not answer auth status in time,
    as when the login keychain cannot be reached."""

    def run(self, command, **given):
        argv = [str(part) for part in command]
        if kind(argv) == "claude auth status":
            self.commands.append(Command(argv, given.get("env"), None,
                                         True))
            return deployment.Done(124, "", "", timed_out=True)
        return super().run(command, **given)


# An update that stops half way.


def test_ctrl_c_while_the_program_is_installed_puts_the_old_one_back_and_starts_it(
        home, repo, recorder, built_wheel):
    """The install's own line says the program "takes a minute", so a
    person may well press Ctrl-C in it. The old program is not put back:
    Theophilus stays stopped, and its launch agent names a program that is
    half made, which launchd starts at the next login, fails, and starts
    again every 30 seconds."""
    assert install(recorder(), repo) == 0
    paths = Paths(home)
    (paths.program / "the old program").write_text("old")
    rec = Interrupted(home, "pip install", signed_in=True,
                      loaded=running(home), wheel=built_wheel)
    assert install(rec, repo) == 130
    assert (paths.program / "the old program").is_file()
    assert not (paths.program / "half").exists()
    assert not os.path.lexists(paths.previous)
    assert LABEL in rec.loaded


def test_a_failed_update_starts_again_the_awake_agent_it_stopped(
        home, repo, recorder):
    """A failed update starts again Theophilus's own launch agent, but not
    the awake one it booted out with it, so the Mac is no longer kept
    awake until the next login."""
    assert install(recorder(), repo) == 0
    rec = recorder(signed_in=True, loaded=running(home),
                   fail={"pip install": 1})
    assert install(rec, repo) == 1
    assert rec.loaded == running(home)


# The consents job is gone afterwards, whatever happened.


def test_ctrl_c_while_the_consents_are_asked_leaves_no_consents_job(
        home, repo, built_wheel):
    """The install waits up to ten minutes for macOS's dialogs, with no
    line that says it waits. Ctrl-C there leaves the one-off job loaded,
    and its plist in ~/Library/LaunchAgents, where launchd runs it again at
    every login, against a script the install has removed."""
    paths = Paths(home)
    rec = Unanswered(home, wheel=built_wheel)
    assert install(rec, repo) == 130
    assert not os.path.lexists(paths.plist(CONSENTS_LABEL))
    assert CONSENTS_LABEL not in rec.loaded


# A dry run changes nothing.


def test_a_dry_run_gives_claude_code_no_configuration_folder_it_did_not_make(
        home, repo):
    """A dry run makes no folder, yet on a Mac with nothing installed it
    runs the real Claude Code, auth status, with CLAUDE_CONFIG_DIR naming
    Theophilus's Provider folder, which does not exist. What Claude Code
    writes there on its first start in a new folder is not proved here: the
    test holds the dry run to giving it no folder that is not there."""
    rec = DryRecorder(home)
    assert install(rec, repo, "--dry-run") == 0, rec.warned
    for command in rec.commands:
        folder = (command.env or {}).get("CLAUDE_CONFIG_DIR")
        if folder is not None:
            assert os.path.isdir(folder), command.argv


# The Workspace.


def test_a_workspace_given_by_a_relative_name_is_not_put_in_the_copy(
        home, repo, recorder, monkeypatch):
    """A person runs the install from the copy of the repository, and a
    Workspace answered as "Agent Files" is made inside that copy, which
    they may delete once Theophilus is installed, with the agent's files
    in it."""
    monkeypatch.chdir(repo)
    install(recorder(), repo, "--workspace", "Agent Files")
    assert not (repo / "Agent Files").exists()


@pytest.mark.parametrize("how", ["dot-dot", "link"])
def test_a_workspace_inside_theophilus_own_folders_by_another_path_stops_it(
        home, repo, recorder, how):
    """The check is made on the path as typed. With "~/x/.." or a link,
    the Workspace is Theophilus's Memory folder, which a removal with a yes
    deletes. An absolute path with ".." is made whole and caught; a path
    from "~/" is not."""
    assert install(recorder(), repo) == 0
    paths = Paths(home)
    if how == "dot-dot":
        given = "~/Theophilus/../Library/Application Support/Theophilus/Memory"
    else:
        (home / "Agent").symlink_to(paths.memory)
        given = "~/Agent"
    rec = recorder(signed_in=True, loaded=running(home))
    assert install(rec, repo, "--workspace", given) == 1
    assert load(paths.plist(LABEL))["EnvironmentVariables"][
        "THEOPHILUS_WORKSPACE"] == str(paths.default_workspace)


def test_a_removal_with_a_yes_never_removes_the_workspace_the_agent_names(
        home, repo, recorder):
    """The removal deletes what Theophilus keeps on a yes without looking
    at where the launch agent puts the Workspace. With the Workspace inside
    the Memory folder, as the install lets "~/Agent", a link, put it, the
    Workspace goes with the memory."""
    assert install(recorder(), repo) == 0
    put_data(home)
    paths = Paths(home)
    workspace = paths.memory / "Workspace"
    workspace.mkdir()
    (workspace / "Florence.md").write_text("# Five days in Florence\n")
    agent = load(paths.plist(LABEL))
    agent["EnvironmentVariables"]["THEOPHILUS_WORKSPACE"] = str(workspace)
    paths.plist(LABEL).write_bytes(plistlib.dumps(agent))
    rec = recorder(signed_in=True, loaded=running(home))
    remove(rec, "--data", "yes")
    assert (workspace / "Florence.md").read_text() == \
        "# Five days in Florence\n"


# The install never guesses.


def test_a_launch_agent_of_its_label_in_another_file_stops_it(
        home, repo, recorder):
    """The install looks for a launch agent of its labels only at its own
    file and among the loaded ones. Another file in ~/Library/LaunchAgents
    with the label local.theophilus, not loaded now, is loaded by launchd
    at the next login beside the install's, and one of the two is not
    started."""
    paths = Paths(home)
    paths.agents.mkdir(parents=True)
    (paths.agents / "theophilus.plist").write_bytes(plistlib.dumps({
        "Label": LABEL, "ProgramArguments": ["/usr/bin/true"],
        "RunAtLoad": True}))
    rec = recorder()
    assert install(rec, repo) == 1
    assert rec.changes() == []


def test_an_update_whose_sign_in_check_does_not_answer_does_not_sign_in_again(
        home, repo, recorder, built_wheel):
    """On an update the Provider folder holds the agent's sign-in. An auth
    status that did not answer is read as signed out, and the install
    starts a new sign-in over it, in a browser, with no time limit, where
    it should stop and say so: over SSH, say, where the login keychain is
    locked."""
    assert install(recorder(), repo) == 0
    put_data(home)
    rec = StatusUnanswered(home, signed_in=True, loaded=running(home),
                           wheel=built_wheel)
    install(rec, repo)
    assert "claude auth login" not in rec.kinds()
