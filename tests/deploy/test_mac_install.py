"""The install on a Mac, as the user: a first install, an update, an
install that fails or stops half way, the checks that stop it before
anything is changed, the questions, the dry run, the App's build and the
consents. Each runs against a home folder of its own, with a Recorder for
its System (mac_support.py)."""

import getpass
import json
import os
import plistlib
import pwd
import re
import shlex
import socket
import subprocess
from pathlib import Path

import pytest

import deployment
from mac_support import (
    DEPLOY,
    LAUNCHER,
    PLUTIL,
    REPO,
    TARGET,
    UID,
    DryRecorder,
    Recorder,
    copy_repository,
    install,
    locked,
    needs_plutil,
    needs_wheelhouse,
    put_data,
    running,
    snapshot,
    versions_for,
)
from deployment import AWAKE_LABEL, CONSENTS_LABEL, LABEL, Paths

FIRST_INSTALL = [
    "launchctl print local.theophilus",
    "launchctl print local.theophilus.awake",
    "launchctl print local.theophilus.consents",
    "launchctl print local.theophilus.hudson",
    "login shell",
    "locale -a",
    "claude auth login",
    "claude auth status",
    "plutil local.theophilus.hudson.plist",
    "plutil local.theophilus.plist",
    "plutil local.theophilus.awake.plist",
    "venv",
    "pip install to build",
    "pip wheel",
    "pip install",
    "pip install",
    "launchctl bootstrap local.theophilus.hudson.plist",
    "hudson keeps",
    "launchctl bootstrap local.theophilus.plist",
    "launchctl bootstrap local.theophilus.awake.plist",
    "plutil local.theophilus.consents.plist",
    "launchctl bootstrap local.theophilus.consents.plist",
    "launchctl bootout local.theophilus.consents",
    "hudson check",
]


def load(path: Path) -> dict:
    with open(path, "rb") as file:
        return plistlib.load(file)


def mode(path: Path) -> int:
    return path.stat().st_mode & 0o777


# A first install.


def test_a_first_install_issues_its_commands_in_order(home, repo, recorder):
    rec = recorder()
    assert install(rec, repo) == 0, rec.warned
    assert rec.kinds() == FIRST_INSTALL
    assert rec.warned == []
    assert rec.loaded == running(home)
    assert rec.url == "http://127.0.0.1:8642/api/names"


def test_a_first_install_makes_its_folders_each_readable_by_the_user_alone(
        home, repo, recorder):
    assert install(recorder(), repo) == 0
    paths = Paths(home)
    for folder in (paths.support, paths.settings, paths.memory,
                   paths.conversation, paths.key_dir, paths.log,
                   paths.provider, paths.printed, paths.default_workspace):
        assert folder.is_dir(), folder
        assert mode(folder) == 0o700, folder
    assert mode(paths.agents) == 0o755
    assert sorted(os.listdir(paths.agents)) == [
        "local.theophilus.awake.plist", "local.theophilus.hudson.plist",
        "local.theophilus.plist"]
    assert paths.python.is_symlink()
    assert not os.path.lexists(paths.previous)
    # Theophilus's first start makes the keys; the install makes none.
    assert os.listdir(paths.key_dir) == []


def test_the_install_says_each_step_in_one_line_and_the_risk_once(
        home, repo, recorder):
    rec = recorder()
    assert install(rec, repo) == 0
    assert rec.said[:3] == [
        "Installing Theophilus on this Mac, for your user account.",
        deployment.RISK,
        "Checking prerequisites: Python, macOS, Claude Code and your login "
        "shell."]
    assert sum("limited only by the permissions" in line
               for line in rec.said) == 1
    assert rec.said[-4:] == [
        "Theophilus is running. Open http://127.0.0.1:8642 in your browser.",
        "Theophilus uses your login shell's PATH and LANG, read at each "
        "install. If you change either, run this install again.",
        "To remove Theophilus: python3 deploy/mac/remove.py",
        "If Theophilus is not running, run this install again to start it."]
    assert all("\n" not in line for line in rec.said)
    # No line names the home folder whole: it is written as ~.
    assert not any(str(home) in line for line in rec.said)


def test_the_launch_agent_is_written_with_every_path_absolute(
        home, repo, recorder):
    assert install(recorder(), repo) == 0
    paths = Paths(home)
    agent = load(paths.plist(LABEL))
    python = str(paths.python)
    assert agent["ProgramArguments"] == [python, "-I", "-m", "theophilus"]
    assert agent["Label"] == LABEL
    assert agent["LimitLoadToSessionType"] == "Aqua"
    assert agent["RunAtLoad"] is True
    assert agent["KeepAlive"] == {"SuccessfulExit": False}
    assert agent["ThrottleInterval"] == 30
    assert agent["ExitTimeOut"] == 120
    assert agent["ProcessType"] == "Interactive"
    assert agent["WorkingDirectory"] == str(paths.support)
    assert agent["StandardOutPath"] == agent["StandardErrorPath"] == \
        str(paths.printed_file)
    variables = agent["EnvironmentVariables"]
    assert variables == {
        "THEOPHILUS_SETTINGS_DIR": str(paths.settings),
        "THEOPHILUS_MEMORY_DIR": str(paths.memory),
        "THEOPHILUS_MEMORY_KEY_FILE": str(paths.key_file),
        "THEOPHILUS_CONVERSATION_DIR": str(paths.support / "Conversation"),
        "THEOPHILUS_CONVERSATION_KEY_FILE": str(
            paths.support / "Key" / "conversation.key"),
        "THEOPHILUS_LOG_DIR": str(paths.log),
        "THEOPHILUS_WORKSPACE": str(paths.default_workspace),
        "THEOPHILUS_PROVIDER_COMMAND": shlex.quote(str(home / LAUNCHER)),
        "CLAUDE_CONFIG_DIR": str(paths.provider),
        "DISABLE_UPDATES": "1",
        "THEOPHILUS_OFFER_SERVERS_FROM": str(home / ".claude.json"),
        "THEOPHILUS_RUN_DIR": str(paths.support / "Runs"),
        "THEOPHILUS_MODULES": str(paths.support / "modules.json"),
        "PATH": f"{home / LAUNCHER.parent}:/usr/bin:/bin:/usr/sbin:/sbin",
        "LANG": "en_GB.UTF-8",
        "THEOPHILUS_INSTALLED_BY": "deploy/mac/install.py",
    }
    for name, value in variables.items():
        if name.endswith(("_DIR", "_FILE", "_WORKSPACE")):
            assert value.startswith("/"), name


def test_claude_code_is_named_by_its_launcher_and_read_whole_from_a_home_with_a_space(
        home, repo, recorder):
    assert install(recorder(), repo) == 0
    given = load(Paths(home).plist(LABEL))["EnvironmentVariables"][
        "THEOPHILUS_PROVIDER_COMMAND"]
    assert " " in str(home)
    # The composition root reads the variable as a command line.
    assert shlex.split(given) == [str(home / LAUNCHER)]
    assert str(TARGET) not in given


def test_lang_is_en_us_utf8_where_the_login_shell_has_none(home, repo,
                                                         recorder):
    assert install(recorder(lang=None), repo) == 0
    assert load(Paths(home).plist(LABEL))["EnvironmentVariables"][
        "LANG"] == "en_US.UTF-8"


def test_the_awake_launch_agent_is_caffeinate_alone_while_it_is_loaded(
        home, repo, recorder):
    rec = recorder()
    assert install(rec, repo) == 0
    paths = Paths(home)
    agent = load(paths.plist(AWAKE_LABEL))
    assert agent["ProgramArguments"] == ["/usr/bin/caffeinate", "-s"]
    assert agent["KeepAlive"] is True
    assert agent["RunAtLoad"] is True
    assert agent["LimitLoadToSessionType"] == "Aqua"
    assert agent["StandardErrorPath"] == str(paths.awake_printed)
    assert ('Starting Theophilus. macOS may notify you that "python" '
            '(Theophilus) and "caffeinate" (keeps the Mac awake) can run in '
            'the background.') in rec.said


@needs_plutil
def test_every_launch_agent_passes_plutil(home, repo, recorder):
    rec = recorder()
    assert install(rec, repo) == 0
    for label in running(home):
        done = subprocess.run([PLUTIL, "-lint",
                               str(Paths(home).plist(label))],
                              capture_output=True, text=True)
        assert done.returncode == 0, done.stdout
    linted = [command for command in rec.commands
              if command.kind.startswith("plutil")]
    assert len(linted) == 4


def test_the_staging_folder_is_removed_once_the_install_ends(
        home, repo, recorder, tmp_path):
    staging = Path(os.environ["TMPDIR"])
    before = set(staging.glob("theophilus-install-*"))
    assert install(recorder(), repo) == 0
    assert set(staging.glob("theophilus-install-*")) == before


# An install over an install: the update.


def test_an_update_leaves_every_byte_of_the_data_as_it_was(home, repo,
                                                          recorder):
    assert install(recorder(), repo) == 0
    places = put_data(home)
    before = snapshot(*places)
    rec = recorder(signed_in=True, loaded=running(home))
    assert install(rec, repo) == 0, rec.warned
    assert snapshot(*places) == before


def test_an_update_from_before_the_conversations_record_places_it(
        home, repo, recorder):
    assert install(recorder(), repo) == 0
    paths = Paths(home)
    # As an earlier version's install left it.
    paths.conversation.rmdir()
    agent = load(paths.plist(LABEL))
    placed = {name: agent["EnvironmentVariables"].pop(name) for name in (
        "THEOPHILUS_CONVERSATION_DIR", "THEOPHILUS_CONVERSATION_KEY_FILE")}
    paths.plist(LABEL).write_bytes(plistlib.dumps(agent))
    rec = recorder(signed_in=True, loaded=running(home))
    assert install(rec, repo) == 0, rec.warned
    assert mode(paths.conversation) == 0o700
    given = load(paths.plist(LABEL))["EnvironmentVariables"]
    assert {name: given[name] for name in placed} == placed
    # It is the server's to make: the install puts nothing in it.
    assert os.listdir(paths.conversation) == []


def test_an_update_stops_theophilus_replaces_the_program_and_starts_it(
        home, repo, recorder):
    assert install(recorder(), repo) == 0
    paths = Paths(home)
    (paths.program / "the old program").write_text("old")
    rec = recorder(signed_in=True, loaded=running(home))
    assert install(rec, repo) == 0, rec.warned
    kinds = rec.kinds()
    assert "claude auth login" not in kinds
    assert kinds.index("launchctl bootout local.theophilus") < \
        kinds.index("venv")
    assert kinds.index("launchctl bootout local.theophilus.awake") < \
        kinds.index("venv")
    assert kinds[-3:] == ["launchctl bootstrap local.theophilus.plist",
                          "launchctl bootstrap local.theophilus.awake.plist",
                          "hudson check"]
    assert not (paths.program / "the old program").exists()
    assert not os.path.lexists(paths.previous)
    assert rec.loaded == running(home)
    assert "Stopping Theophilus to replace its program." in rec.said
    assert "Theophilus is already signed in to Claude Code." in rec.said
    assert "Theophilus's folders are already in ~/Library/Application " \
        "Support/Theophilus." in rec.said


def test_an_update_keeps_the_workspace_and_the_awake_setting_installed(
        home, repo, recorder):
    assert install(recorder(), repo, "--workspace", "~/Agent Files",
                   "--awake", "no") == 0
    rec = recorder(signed_in=True, loaded={LABEL: str(Paths(home).plist(
        LABEL))})
    assert install(rec, repo) == 0, rec.warned
    agent = load(Paths(home).plist(LABEL))
    assert agent["EnvironmentVariables"]["THEOPHILUS_WORKSPACE"] == \
        str(home / "Agent Files")
    assert not os.path.lexists(Paths(home).plist(AWAKE_LABEL))
    assert ("Where should your agent Workspace be (the folder where the "
            "agent keeps its files)? ~/Agent Files (default)") in rec.said


def test_an_update_that_turns_awake_off_stops_and_removes_its_agent(
        home, repo, recorder):
    assert install(recorder(), repo) == 0
    rec = recorder(signed_in=True, loaded=running(home))
    assert install(rec, repo, "--awake", "no") == 0, rec.warned
    assert "launchctl bootout local.theophilus.awake" in rec.kinds()
    assert "launchctl bootstrap local.theophilus.awake.plist" not in \
        rec.kinds()
    assert not os.path.lexists(Paths(home).plist(AWAKE_LABEL))
    assert rec.loaded == {label: plist for label, plist in
                          running(home).items() if label != AWAKE_LABEL}


# An install that fails.


@pytest.mark.parametrize("step, says", [
    ("venv", "Creating Theophilus's program with Python 3.14.0 failed (see "
     "the output above). Run this again, or use another Python from 3.11 to "
     "3.15. "),
    ("pip install to build", "Building Theophilus failed"),
    ("pip wheel", "Building Theophilus failed"),
    ("pip install", "Installing Theophilus's program failed"),
])
def test_a_failed_update_puts_back_the_program_and_starts_it_again(
        home, repo, recorder, step, says):
    assert install(recorder(), repo) == 0
    paths = Paths(home)
    (paths.program / "the old program").write_text("old")
    places = put_data(home)
    before = snapshot(*places, paths.program, paths.agents)
    rec = recorder(signed_in=True, loaded=running(home), fail={step: 1})
    assert install(rec, repo) == 1
    assert len(rec.warned) == 1
    assert rec.warned[0].startswith(says)
    assert rec.warned[0].endswith("Theophilus and its data are "
                                  "unchanged.")
    assert snapshot(*places, paths.program, paths.agents) == before
    assert not os.path.lexists(paths.previous)
    assert rec.kinds()[-2:] == [
        "launchctl bootstrap local.theophilus.plist",
        "launchctl bootstrap local.theophilus.awake.plist"]
    assert rec.loaded == running(home)
    assert "Starting Theophilus again." in rec.said


def not_for_this_mac(listed):
    return listed + (f"zstd-for-another==1.0 \\\n    --hash=sha256:{'0' * 64}"
                     f"\n")


def another_hash(listed):
    """The hash of one package's wheel for this Mac is another's."""
    return re.sub(r"(?m)(^h11==.*\n +--hash=sha256:)\w+", rf"\g<1>{'0' * 64}",
                  listed)


@needs_wheelhouse
@pytest.mark.parametrize("wrong, pip_says", [
    (not_for_this_mac,
     "No matching distribution found for zstd-for-another==1.0"),
    (another_hash, "THESE PACKAGES DO NOT MATCH THE HASHES")],
    ids=["no wheel", "another hash"])
def test_a_package_that_pip_refuses_is_told_and_the_program_put_back(
        home, repo, recorder, wrong, pip_says):
    assert install(recorder(), repo) == 0
    paths = Paths(home)
    (paths.program / "the old program").write_text("old")
    before = snapshot(paths.program, paths.agents)
    listed = repo / "deploy" / "requirements.txt"
    listed.write_text(wrong(listed.read_text()))
    rec = recorder(signed_in=True, loaded=running(home), real_wheel=True)
    assert install(rec, repo) == 1
    assert pip_says in rec.outputs[-1]
    assert rec.warned == [
        "Installing Theophilus's program failed (see pip's output above). If "
        "pip could not connect, check your network connection, then run this "
        "again. If a hash did not match, the package that pip was sent is not "
        "the one Theophilus was tested with, and was not installed: run this "
        "again on another network. If pip found no build of a package for "
        "your Python, use another Python from 3.11 to 3.15. Theophilus and "
        "its data are unchanged."]
    assert snapshot(paths.program, paths.agents) == before
    assert rec.loaded == running(home)


def test_a_failed_first_install_leaves_no_program_and_no_launch_agent(
        home, repo, recorder):
    rec = recorder(fail={"pip install": 1})
    assert install(rec, repo) == 1
    paths = Paths(home)
    assert not os.path.lexists(paths.program)
    assert not os.path.lexists(paths.previous)
    assert os.listdir(paths.agents) == []
    assert rec.loaded == {}


def test_a_launch_agent_macos_does_not_start_says_where_to_look(
        home, repo, recorder):
    rec = recorder(fail={"launchctl bootstrap local.theophilus.plist": 5})
    assert install(rec, repo) == 1
    assert rec.warned == [
        "macOS did not start Theophilus (launchctl bootstrap "
        "local.theophilus.plist failed). " + deployment.LOGIN_ITEMS]


def test_theophilus_that_does_not_answer_points_at_its_printed_lines(
        home, repo, recorder):
    rec = recorder(answering=False)
    assert install(rec, repo) == 1
    assert rec.warned == [
        "Theophilus did not respond within a minute. Read its last lines in "
        "~/Library/Logs/Theophilus/theophilus.log."]


# An install that stopped half way is run again.


def test_a_sign_in_that_did_not_finish_is_tried_again_and_nothing_twice(
        home, repo, recorder):
    first = recorder(fail={"claude auth login": 1})
    assert install(first, repo) == 1
    assert first.warned == ["The sign-in to Claude Code did not finish. Run "
                            "this again to sign in."]
    assert "venv" not in first.kinds()
    second = recorder()
    assert install(second, repo) == 0, second.warned
    assert second.kinds().count("claude auth login") == 1
    assert "Theophilus's folders are already in ~/Library/Application " \
        "Support/Theophilus." in second.said
    assert "Your agent's Workspace, ~/Theophilus, already exists." in \
        second.said


def test_a_program_left_half_made_is_made_again_from_the_whole_one(
        home, repo, recorder):
    assert install(recorder(), repo) == 0
    paths = Paths(home)
    # An earlier update stopped after it moved the program aside and began
    # the new one.
    paths.program.rename(paths.previous)
    paths.program.mkdir()
    (paths.program / "half").write_text("half")
    rec = recorder(signed_in=True)
    assert install(rec, repo) == 0, rec.warned
    assert not os.path.lexists(paths.previous)
    assert not (paths.program / "half").exists()
    assert paths.python.is_symlink()


def test_a_start_that_failed_is_done_on_the_next_run(home, repo, recorder):
    first = recorder(fail={"launchctl bootstrap local.theophilus.plist": 5})
    assert install(first, repo) == 1
    second = recorder(signed_in=True)
    assert install(second, repo) == 0, second.warned
    assert second.loaded == running(home)


# The install never guesses.


def unchanged(home, repo, rec, *flags):
    """Runs the install, and gives its one line once it has stopped with
    nothing changed: no file in the home folder, and no command run but
    those that change nothing."""
    before = snapshot(home)
    assert install(rec, repo, *flags) == 1
    assert snapshot(home) == before
    assert rec.changes() == []
    assert len(rec.warned) == 1
    return rec.warned[0]


def test_a_python_older_than_3_11_stops_it(home, repo, recorder):
    assert unchanged(home, repo, recorder(python=(3, 10, 4))) == (
        "Theophilus needs Python 3.11 to 3.15, and this is Python 3.10.4. "
        "Run this with a newer python3.")


def test_a_python_that_a_package_has_no_wheel_for_stops_it(home, repo,
                                                          recorder):
    assert unchanged(home, repo, recorder(python=(3, 16, 0))) == (
        "A package that Theophilus needs has no build for Python 3.16.0. Run "
        "this with a python3 from 3.11 to 3.15.")


def test_a_macos_older_than_13_stops_it(home, repo, recorder):
    assert unchanged(home, repo, recorder(macos="12.7.6")) == (
        "Theophilus needs macOS 13 or later, and this Mac has macOS 12.7.6. "
        "Update macOS, then run this again.")


def test_claude_code_not_found_stops_it(home, repo, recorder):
    assert unchanged(home, repo, recorder(path="/usr/bin:/bin")) == (
        "Claude Code was not found on your login shell's PATH. Install "
        "Claude Code, open a new Terminal window, then run this again.")


def test_a_home_folder_it_cannot_write_stops_it(home, repo, recorder):
    library = home / "Library" / "Application Support"
    library.chmod(0o555)
    try:
        line = unchanged(home, repo, recorder())
    finally:
        library.chmod(0o755)
    assert line == (
        "Theophilus writes to ~/Library/Application Support/Theophilus, and "
        "your user account cannot write to ~/Library/Application Support. "
        "Run this as the user account that owns it.")


@pytest.mark.parametrize("label", [LABEL, AWAKE_LABEL, CONSENTS_LABEL,
                                   "local.theophilus.hudson"])
def test_a_launch_agent_of_its_label_that_it_did_not_write_stops_it(
        home, repo, recorder, label):
    agents = Paths(home).agents
    agents.mkdir()
    (agents / f"{label}.plist").write_bytes(plistlib.dumps(
        {"Label": label, "ProgramArguments": ["/usr/bin/true"]}))
    assert unchanged(home, repo, recorder()) == (
        f"~/Library/LaunchAgents/{label}.plist already exists, and the "
        f"install did not write it. Move it away, then run this again.")


def test_a_launch_agent_of_its_label_loaded_from_elsewhere_stops_it(
        home, repo, recorder):
    rec = recorder(loaded={LABEL: "/Library/LaunchAgents/local.theophilus"
                                  ".plist"})
    assert unchanged(home, repo, rec) == (
        "A login item named local.theophilus is loaded from "
        "/Library/LaunchAgents/local.theophilus.plist. Remove it with "
        "launchctl bootout gui/777/local.theophilus, then run this again.")


def test_an_app_not_built_where_node_is_not_found_stops_it(
        home, tmp_path, recorder):
    repo = copy_repository(tmp_path, built=False)
    assert unchanged(home, repo, recorder()) == (
        "The App needs to be built, and npm was not found on your login "
        "shell's PATH. Install Node 20.19, or 22.12 or later, then run this "
        "again.")


def test_a_folder_that_is_not_a_copy_of_the_repository_stops_it(
        home, tmp_path, recorder):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    assert unchanged(home, elsewhere, recorder()).endswith(
        "is not a copy of Theophilus's repository. Run the install from a "
        "full copy.")


def test_a_login_shell_that_does_not_say_its_path_stops_it(home, repo,
                                                          recorder):
    assert unchanged(home, repo, recorder(fail={"login shell": 1})) == (
        "Your login shell, /bin/zsh, did not report its PATH (exit code 1). "
        "Check that a new Terminal window opens without errors, then run "
        "this again.")


@pytest.mark.parametrize("flags, says", [
    (("--workspace", "~/Documents/Agent", "--documents", "no"),
     "The Workspace is inside your Documents folder, and you did not let "
     "your agent use it. Answer yes for Documents, or choose another "
     "folder."),
    (("--workspace", "~/Library/Application Support/Theophilus/Files"),
     "The Workspace cannot be ~/Library or a folder inside it. Choose "
     "another folder."),
    (("--workspace", "~/notes.txt"),
     "~/notes.txt is not a folder. Choose another folder for the "
     "Workspace."),
    # The home folder, and ~/Library or a folder in it, are refused; any
    # other folder is the user's.
    (("--workspace", "~"),
     "The Workspace cannot be your home folder. Choose a folder inside it, "
     "such as ~/Theophilus."),
    (("--workspace", "~/Library"),
     "The Workspace cannot be ~/Library or a folder inside it. Choose "
     "another folder."),
    (("--workspace", "~/Library/Agent"),
     "The Workspace cannot be ~/Library or a folder inside it. Choose "
     "another folder."),
    (("--workspace", "~/Agent\x07Files"),
     "The Workspace's path contains a control character. Choose another "
     "folder."),
])
def test_a_workspace_it_cannot_use_stops_it(home, repo, recorder, flags,
                                            says):
    (home / "notes.txt").write_text("notes")
    assert unchanged(home, repo, recorder(), *flags) == says


# The questions.


def test_each_question_is_answered_by_the_person_with_its_default_on_enter(
        home, repo, recorder):
    rec = recorder(interactive=True,
                   typed=["~/Agent Files", "n", "", "", "no", "", "y"])
    assert deployment.install_main([], system=rec, repo=repo) == 0, \
        rec.warned
    assert rec.asked == [
        "Where should your agent Workspace be (the folder where the agent "
        "keeps its files)? [~/Theophilus] ",
        "Keep the Mac awake whenever it is on power, so Theophilus stays "
        "reachable? [yes] ",
        "Which addresses will other devices use to open the App, such as "
        "this Mac's Tailscale name (comma-separated, or none)? [none] ",
        "Let your agent control Safari? [yes] ",
        "Let your agent use your Desktop folder? [yes] ",
        "Let your agent use your Documents folder? [yes] ",
        "Let your agent use your Downloads folder? [yes] "]
    paths = Paths(home)
    assert load(paths.plist(LABEL))["EnvironmentVariables"][
        "THEOPHILUS_WORKSPACE"] == str(home / "Agent Files")
    assert not os.path.lexists(paths.plist(AWAKE_LABEL))
    # Enter took Safari's and Documents' default, yes.
    assert [line for line in rec.said if line.endswith(": allowed.")] == [
        "  Safari: allowed.", "  Documents: allowed.",
        "  Downloads: allowed."]


def test_a_flag_answers_its_question_and_says_so(home, repo, recorder):
    rec = recorder(interactive=True)
    assert deployment.install_main(
        ["--workspace", "~/W", "--awake", "yes", "--hosts", "none",
         "--safari", "no",
         "--desktop", "no", "--documents", "no", "--downloads", "no"],
        system=rec, repo=repo) == 0, rec.warned
    assert rec.asked == []
    assert ("Where should your agent Workspace be (the folder where the "
            "agent keeps its files)? ~/W (from --workspace)") in rec.said
    assert "Let your agent control Safari? no (from --safari)" in rec.said


# The consents.


def test_the_consents_are_asked_by_a_one_off_job_of_the_programs_python(
        home, repo, recorder):
    rec = recorder(consents={"documents": "not allowed"})
    assert install(rec, repo, "--desktop", "no", "--downloads", "no") == 0
    paths = Paths(home)
    command = next(command for command in rec.commands if command.kind ==
                   "launchctl bootstrap local.theophilus.consents.plist")
    assert command.argv[2:] == [f"gui/{UID}",
                                str(paths.plist(CONSENTS_LABEL))]
    assert not os.path.lexists(paths.plist(CONSENTS_LABEL))
    kinds = rec.kinds()
    # The consents are asked once Theophilus has started, so that an
    # interrupted wait for them leaves it running.
    assert kinds.index("pip install") < \
        kinds.index("launchctl bootstrap local.theophilus.plist") < \
        kinds.index("launchctl bootstrap local.theophilus.consents.plist") < \
        kinds.index("launchctl bootout local.theophilus.consents")
    name = os.path.basename(os.path.realpath(paths.python))
    assert "  Safari: allowed." in rec.said
    assert (f"  Documents: not allowed. You can allow it in System Settings "
            f"> Privacy & Security > Files and Folders, under {name}.") in \
        rec.said
    assert not any("Desktop:" in line for line in rec.said)


def test_the_consents_job_runs_the_same_python_as_theophilus(
        home, repo, built_wheel):
    seen = {}

    class Watching(Recorder):
        def consents_job(self, arguments):
            seen["arguments"] = list(arguments)
            plist = Paths(home).plist(CONSENTS_LABEL)
            seen["agent"] = load(plist)
            super().consents_job(arguments)

    rec = Watching(home, wheel=built_wheel)
    assert install(rec, repo, "--desktop", "no", "--documents", "no",
                   "--downloads", "no") == 0
    paths = Paths(home)
    main = load(paths.plist(LABEL))
    arguments = seen["arguments"]
    assert arguments[0] == main["ProgramArguments"][0] == str(paths.python)
    assert arguments[1] == "-I"
    assert Path(arguments[2]).name == "consents.py"
    assert arguments[4:] == ["safari"]
    assert seen["agent"]["LimitLoadToSessionType"] == "Aqua"
    assert "KeepAlive" not in seen["agent"]


def test_no_consents_chosen_runs_no_job_and_says_where_they_are_given(
        home, repo, recorder):
    rec = recorder()
    assert install(rec, repo, "--safari", "no", "--desktop", "no",
                   "--documents", "no", "--downloads", "no") == 0
    assert [kind for kind in rec.kinds() if "consents" in kind] == [
        "launchctl print local.theophilus.consents"]
    assert "No macOS consents requested, as you chose." in rec.said
    name = os.path.basename(os.path.realpath(Paths(home).python))
    assert (f"macOS asks for consents again after {name} is updated. Then "
            f"run this install again with --consents.") in rec.said
    assert any(line.startswith("Full Disk Access") and
               os.path.realpath(Paths(home).python) in line
               for line in rec.said)
    assert any(line.startswith("Accessibility") for line in rec.said)
    assert "macOS will ask the first time your agent controls any other " \
        "app." in rec.said


def test_consents_nobody_answers_are_said_and_the_install_goes_on(
        home, repo, built_wheel):
    class Unanswered(Recorder):
        def consents_job(self, arguments):
            pass

    rec = Unanswered(home, wheel=built_wheel)
    assert install(rec, repo) == 0, rec.warned
    assert "  Waiting up to 10 minutes for your answers." in rec.said
    assert "  No answers came within 10 minutes. Run this install again " \
        "with --consents when you are at the Mac." in rec.said
    assert not os.path.lexists(Paths(home).plist(CONSENTS_LABEL))
    assert rec.loaded == running(home)


# The App.


def test_an_app_not_built_is_built_with_npm_in_web(home, tmp_path,
                                                  recorder):
    repo = copy_repository(tmp_path, built=False)
    npm = home / "node" / "bin" / "npm"
    npm.parent.mkdir(parents=True)
    npm.write_text("#!/bin/sh\nexit 99\n")
    npm.chmod(0o755)
    path = f"{npm.parent}:{home / LAUNCHER.parent}:/usr/bin:/bin"
    rec = recorder(path=path)
    assert install(rec, repo) == 0, rec.warned
    builds = [command for command in rec.commands
              if command.kind.startswith("npm")]
    assert [command.kind for command in builds] == ["npm ci",
                                                    "npm run build"]
    for command in builds:
        assert command.argv[0] == str(npm)
        assert command.cwd == str(repo / "web")
        assert command.env["PATH"] == path
    kinds = rec.kinds()
    assert kinds.index("npm run build") < kinds.index("pip wheel")
    assert "Building the App with npm, which takes a minute." in rec.said


def test_a_failed_build_says_only_what_the_install_knows(home, tmp_path,
                                                         recorder):
    """The install finds npm on the login shell's PATH and reads no version
    of Node, so the line of a failed build names none."""
    repo = copy_repository(tmp_path, built=False)
    npm = home / "node" / "bin" / "npm"
    npm.parent.mkdir(parents=True)
    npm.write_text("#!/bin/sh\nexit 99\n")
    npm.chmod(0o755)
    path = f"{npm.parent}:{home / LAUNCHER.parent}:/usr/bin:/bin"
    rec = recorder(path=path, fail={"npm run build": 1})
    assert install(rec, repo) == 1
    assert rec.warned == ["Building the App failed (see npm's output "
                          "above). Fix what it reports, then run this "
                          "again."]
    assert "pip wheel" not in rec.kinds()


# The dry run.


def test_a_dry_run_says_every_step_and_command_and_changes_nothing(
        home, repo, built_wheel):
    rec = DryRecorder(home, wheel=built_wheel)
    before = snapshot(home)
    assert install(rec, repo, "--dry-run") == 0, rec.warned
    assert snapshot(home) == before
    assert all(command.probe for command in rec.commands)
    assert [command.kind for command in rec.commands] == [
        "launchctl print local.theophilus",
        "launchctl print local.theophilus.awake",
        "launchctl print local.theophilus.consents",
        "launchctl print local.theophilus.hudson",
        "login shell", "locale -a"]
    said = "\n".join(rec.said)
    for shown in (
            "  $ /bin/launchctl bootstrap gui/777 ~/Library/LaunchAgents/"
            "local.theophilus.plist",
            "  $ /bin/launchctl bootstrap gui/777 ~/Library/LaunchAgents/"
            "local.theophilus.awake.plist",
            "  create folder ~/Library/Application Support/Theophilus/"
            "Memory (mode 700)",
            "  write ~/Library/LaunchAgents/local.theophilus.plist",
            "CLAUDE_CONFIG_DIR=~/'Library/Application Support/Theophilus/"
            "Provider' ~/.local/bin/claude auth login",
            "-m venv ~/'Library/Application Support/Theophilus/Program'"):
        assert shown in said, shown
    assert "Checking that Theophilus responds at http://127.0.0.1:8642." in \
        rec.said
    assert rec.said[-1] == ("Dry run complete. Nothing was changed. Run "
                            "without --dry-run to install Theophilus.")


# The real program.


def held_by(paths) -> dict[str, str]:
    """The packages that the program holds, each with its version, but pip,
    which Python brings, and Theophilus."""
    held = subprocess.run(
        [str(paths.python), "-I", "-c", "from importlib.metadata import "
         "distributions as held; print(*(f'{each.name}=={each.version}' "
         "for each in held() if each.name not in ('pip', 'theophilus')))"],
        capture_output=True, text=True, timeout=60)
    return {re.sub("[_.]+", "-", name).lower(): version for name, version in (
        each.split("==") for each in held.stdout.split())}


@needs_wheelhouse
def test_the_program_installed_from_the_wheel_built_holds_the_app_and_runs(
        home, repo, recorder):
    rec = recorder(real_wheel=True)
    assert install(rec, repo) == 0, rec.outputs
    paths = Paths(home)
    done = subprocess.run(
        [str(paths.python), "-I", "-c",
         "import pathlib, theophilus, sqlcipher3; print(pathlib.Path("
         "theophilus.__file__).parent / 'app_files' / 'index.html')"],
        capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    page = Path(done.stdout.strip())
    assert page.is_file()
    assert paths.program in page.parents
    # It holds what the list names for this Mac and no more: nothing that
    # built the wheel.
    assert held_by(paths) == versions_for(locked("requirements.txt"))
    # Started with no environment, as launchd would without the launch
    # agent's variables, the program's Theophilus refuses, and exits with 0.
    refused = subprocess.run(
        [str(paths.python), "-I", "-m", "theophilus"],
        env={"PATH": "/usr/bin:/bin", "HOME": str(home)},
        capture_output=True, text=True, timeout=60)
    assert refused.returncode == 0, refused.stderr
    assert "THEOPHILUS_SETTINGS_DIR is not set" in refused.stderr


@needs_wheelhouse
def test_what_the_user_has_on_a_python_path_is_not_taken_for_installed(
        home, repo, recorder, tmp_path):
    """Every package of the two lists is there, at the version listed."""
    theirs = tmp_path / "theirs"
    for name in ("requirements.txt", "build-requirements.txt"):
        for package, version in versions_for(locked(name)).items():
            told = theirs / (f"{package.replace('-', '_')}-{version}"
                             f".dist-info") / "METADATA"
            told.parent.mkdir(parents=True)
            told.write_text(f"Metadata-Version: 2.1\nName: {package}\n"
                            f"Version: {version}\n")
    rec = recorder(real_wheel=True)
    rec.environ["PYTHONPATH"] = str(theirs)
    assert install(rec, repo) == 0, rec.outputs
    assert held_by(Paths(home)) == versions_for(locked("requirements.txt"))


# Nothing names a person or a machine.


# The accounts that GitHub's machines and containers run as. Each is an
# ordinary word and no person's name, so a file may hold it, but never its
# home folder.
SERVICE_ACCOUNTS = {"runner", "root"}


def told(text: str, names: set[str], home: str, machine: str) -> set[str]:
    """What text tells of whoever has it, in capitals or not: a person's
    account by one of its names, the home folder, anybody's on a Mac, or the
    machine. A name of two letters may be any word's, and is not asked."""
    asked = {*names - SERVICE_ACCOUNTS, home, machine,
             os.sep.join(["", "Users", ""])}
    return {each for each in asked
            if len(each) > 2 and each.lower() in text.lower()}


@pytest.mark.parametrize("name, text, tells", [
    ("analima", "Written by AnaLima.", {"analima"}),
    ("analima", "cd {home}/work", {"analima", "{home}"}),
    ("runner", "cd {home}/work", {"{home}"}),
    ("runner", "Vitest is the runner of these.", set()),
    ("root", "owned by root", set())])
def test_a_persons_account_and_any_home_folder_are_told_and_no_service_account(
        name, text, tells):
    # Put together here, since this file is one of those that are read.
    home = os.sep.join(["", "home", name])
    assert told(text.format(home=home), {name}, home, "a-machine") == \
        {each.format(home=home) for each in tells}


def test_no_file_of_the_install_names_a_person_a_home_folder_or_a_machine():
    account = pwd.getpwuid(os.getuid())
    names = {account.pw_name, getpass.getuser()}
    machine = socket.gethostname().split(".")[0]
    folders = [Path(DEPLOY), REPO / "tests" / "deploy"]
    files = [path for folder in folders for path in folder.rglob("*")
             if path.is_file() and "__pycache__" not in path.parts]
    assert files
    for path in files:
        assert not told(path.read_text(), names, account.pw_dir,
                        machine), path
