"""The Mac install: the consents, at the first install and on an update
only when asked for; the names a phone reaches the Mac by; what an update
keeps; the login shell, LANG and control characters; a launch agent of its
labels in the system's own folder; the sign-in; and the removal, which
keeps the Workspace. Each runs against a home folder of its own, with a
Recorder for its System (mac_support.py)."""

import os
import plistlib
from pathlib import Path

import pytest

import deployment
from mac_support import (
    Recorder,
    install,
    make_home,
    put_data,
    remove,
    snapshot,
)
from deployment import AWAKE_LABEL, CONSENTS_LABEL, LABEL, Paths


def load(path: Path) -> dict:
    with open(path, "rb") as file:
        return plistlib.load(file)


def variables(home: Path) -> dict:
    return load(Paths(home).plist(LABEL))["EnvironmentVariables"]


def running(home: Path) -> dict:
    paths = Paths(home)
    return {LABEL: str(paths.plist(LABEL)),
            AWAKE_LABEL: str(paths.plist(AWAKE_LABEL))}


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


@pytest.fixture
def installed(home, repo, recorder):
    """Theophilus installed and running, with what it keeps in place."""
    assert install(recorder(), repo) == 0
    put_data(home)
    return running(home)


# The consents: at the first install, and on an update only when asked for.


def test_an_update_asks_for_no_consents_and_says_when_and_how_to(
        home, repo, recorder, installed):
    rec = recorder(signed_in=True, loaded=installed)
    assert install(rec, repo) == 0, rec.warned
    assert not any(line.startswith("Let your agent") for line in rec.said)
    assert [kind for kind in rec.kinds() if "consents" in kind] == [
        "launchctl print local.theophilus.consents"]
    name = os.path.basename(os.path.realpath(Paths(home).python))
    assert (f"An update does not ask for macOS consents again. After {name} "
            f"is updated, run this install again with --consents.") in \
        rec.said


@pytest.mark.parametrize("flags", [("--consents",), ("--safari", "yes")])
def test_an_update_asks_for_the_consents_when_a_flag_asks_for_them(
        home, repo, recorder, installed, flags):
    rec = recorder(signed_in=True, loaded=installed)
    assert install(rec, repo, *flags) == 0, rec.warned
    assert "launchctl bootstrap local.theophilus.consents.plist" in \
        rec.kinds()
    assert "  Safari: allowed." in rec.said


def test_an_update_keeps_a_workspace_in_documents_without_asking_again(
        home, repo, recorder):
    """The consent for Documents was asked for when that Workspace was
    installed; an update that does not ask for the consents again keeps it,
    and one that moves the Workspace into Desktop stops."""
    first = recorder()
    assert install(first, repo, "--workspace", "~/Documents/Agent") == 0
    rec = recorder(signed_in=True, loaded=first.loaded)
    assert install(rec, repo) == 0, rec.warned
    assert variables(home)["THEOPHILUS_WORKSPACE"] == \
        str(home / "Documents" / "Agent")
    moved = recorder(signed_in=True, loaded=rec.loaded)
    assert install(moved, repo, "--workspace", "~/Desktop/Agent") == 1
    assert moved.warned[0].startswith("The Workspace is inside your Desktop "
                                      "folder")


def test_a_consents_wait_interrupted_on_an_update_leaves_theophilus_running(
        home, repo, built_wheel, installed):
    class Interrupted(Recorder):
        def consents_job(self, arguments):
            pass

        def sleep(self, seconds):
            raise KeyboardInterrupt

    rec = Interrupted(home, signed_in=True, loaded=installed,
                      wheel=built_wheel)
    assert install(rec, repo, "--consents") == 130
    assert rec.loaded == running(home)
    assert not os.path.lexists(Paths(home).plist(CONSENTS_LABEL))
    assert rec.warned == ["Stopped. Run this again to finish."]


# The names a phone reaches the Mac by.


def test_no_names_for_a_phone_by_default_write_none(home, repo, recorder):
    rec = recorder()
    assert install(rec, repo) == 0
    assert "THEOPHILUS_HOSTS" not in variables(home)
    assert ("Which addresses will other devices use to open the App, such "
            "as this Mac's Tailscale name (comma-separated, or none)? none "
            "(default)") in rec.said


def test_names_for_a_phone_are_written_and_kept_on_an_update(
        home, repo, recorder):
    first = recorder()
    assert install(first, repo, "--hosts",
                   "Mac.Tail1234.ts.net, 100.64.0.1:8642") == 0
    assert variables(home)["THEOPHILUS_HOSTS"] == \
        "mac.tail1234.ts.net,100.64.0.1:8642"
    rec = recorder(signed_in=True, loaded=first.loaded)
    assert install(rec, repo) == 0
    assert variables(home)["THEOPHILUS_HOSTS"] == \
        "mac.tail1234.ts.net,100.64.0.1:8642"
    clear = recorder(signed_in=True, loaded=rec.loaded)
    assert install(clear, repo, "--hosts", "none") == 0
    assert "THEOPHILUS_HOSTS" not in variables(home)


def test_a_name_a_phone_cannot_reach_stops_it(home, repo, recorder):
    assert unchanged(home, repo, recorder(), "--hosts",
                     "https://mac.example") == (
        "'https://mac.example' is not a valid address. Give addresses such "
        "as mac.tail1234.ts.net, comma-separated, or none.")


# An update keeps what is installed.


def test_an_update_carries_over_what_the_install_does_not_write(
        home, repo, recorder, installed):
    paths = Paths(home)
    agent = load(paths.plist(LABEL))
    agent["EnvironmentVariables"].update({
        "THEOPHILUS_PORT": "9000", "THEOPHILUS_ADDRESS": "127.0.0.1",
        "THEOPHILUS_MODEL": "haiku", "THEOPHILUS_CONNECTORS": "off",
        "PATH": "/old/bin"})
    paths.plist(LABEL).write_bytes(plistlib.dumps(agent))
    rec = recorder(signed_in=True, loaded=installed,
                   path=f"{home / '.local' / 'bin'}:/new/bin")
    assert install(rec, repo) == 0, rec.warned
    now = variables(home)
    assert {name: now[name] for name in (
        "THEOPHILUS_PORT", "THEOPHILUS_ADDRESS", "THEOPHILUS_MODEL",
        "THEOPHILUS_CONNECTORS")} == {
        "THEOPHILUS_PORT": "9000", "THEOPHILUS_ADDRESS": "127.0.0.1",
        "THEOPHILUS_MODEL": "haiku", "THEOPHILUS_CONNECTORS": "off"}
    # What the install finds itself is found again, the PATH among it.
    assert now["PATH"] == f"{home / '.local' / 'bin'}:/new/bin"
    assert rec.url == "http://127.0.0.1:9000/api/names"
    assert "Theophilus is running. Open http://127.0.0.1:9000 in your " \
        "browser." in rec.said


def test_a_carried_variable_with_a_control_character_stops_it(
        home, repo, recorder, installed):
    paths = Paths(home)
    agent = load(paths.plist(LABEL))
    agent["EnvironmentVariables"]["THEOPHILUS_MODEL"] = "hai\nku"
    paths.plist(LABEL).write_bytes(plistlib.dumps(agent))
    rec = recorder(signed_in=True, loaded=installed)
    assert unchanged(home, repo, rec) == (
        "In ~/Library/LaunchAgents/local.theophilus.plist, THEOPHILUS_MODEL "
        "contains a control character. Remove the character, then run this "
        "again.")


# The login shell, LANG and control characters.


def test_a_variable_holding_a_line_break_cannot_give_the_path(
        home, repo, recorder):
    rec = recorder(shell_extra=("NOTE=one\nPATH=/somewhere/else",))
    assert install(rec, repo) == 0, rec.warned
    assert variables(home)["PATH"] == rec.path


def test_a_lang_that_is_not_a_locale_becomes_en_us_utf8_and_is_said(
        home, repo, recorder):
    rec = recorder(lang="UTF-8")
    assert install(rec, repo) == 0
    assert variables(home)["LANG"] == "en_US.UTF-8"
    assert ("Your login shell's LANG, 'UTF-8', is not a locale on this Mac. "
            "Theophilus will use en_US.UTF-8.") in rec.said


def test_a_lang_this_mac_has_is_kept(home, repo, recorder):
    rec = recorder(lang="en_GB.UTF-8")
    assert install(rec, repo) == 0
    assert variables(home)["LANG"] == "en_GB.UTF-8"
    assert not any(line.startswith("Your login shell's LANG") for line in
                   rec.said)


def test_a_path_with_a_control_character_stops_it(home, repo, recorder):
    rec = recorder(path=f"{home / '.local' / 'bin'}:/usr/bin:/odd\x1bbin")
    assert unchanged(home, repo, rec) == (
        "Your login shell's PATH contains a control character. Remove it "
        "from your shell's startup files, then run this again.")


def test_a_home_folder_with_a_control_character_stops_it(tmp_path, repo,
                                                        built_wheel):
    odd = tmp_path / "odd"
    odd.mkdir()
    home = make_home(odd)
    home = home.rename(odd / "Ana\x01Lima")
    rec = Recorder(home, wheel=built_wheel)
    assert unchanged(home, repo, rec) == (
        "Theophilus cannot use a home folder whose path contains a control "
        "character. Run this as a user account whose home folder has a "
        "plain name.")


# A launch agent of its labels in the system's own folder.


def test_a_launch_agent_of_its_label_in_the_systems_folder_stops_it(
        home, repo, recorder, tmp_path):
    system = tmp_path / "Library" / "LaunchAgents"
    system.mkdir(parents=True)
    (system / "theophilus.awake.plist").write_bytes(plistlib.dumps(
        {"Label": AWAKE_LABEL, "ProgramArguments": ["/usr/bin/true"]}))
    rec = recorder(other_folders=(system,))
    assert unchanged(home, repo, rec) == (
        f"{system / 'theophilus.awake.plist'} is a login item named "
        f"{AWAKE_LABEL}, and the install did not write it. Move it away, "
        f"then run this again.")


# The sign-in.


def test_a_signed_out_answer_on_an_update_signs_in_again(
        home, repo, recorder, installed):
    rec = recorder(signed_in=False, loaded=installed)
    assert install(rec, repo) == 0, rec.warned
    assert rec.kinds().count("claude auth login") == 1


def test_a_sign_in_claude_code_does_not_answer_for_stops_it_with_a_line(
        home, repo, recorder, installed):
    rec = recorder(signed_in=True, loaded=installed,
                   fail={"claude auth status": 124})
    assert install(rec, repo) == 1
    assert rec.warned == ["Claude Code did not report whether Theophilus is "
                          "signed in. Run this again in Terminal on the Mac "
                          "itself, not over SSH."]
    assert "claude auth login" not in rec.kinds()
    assert rec.loaded == installed


# The removal keeps the Workspace, and says so.


def test_the_removal_keeps_a_folder_that_holds_the_workspace_and_says_so(
        home, repo, recorder, installed):
    paths = Paths(home)
    workspace = paths.memory / "Workspace"
    workspace.mkdir()
    agent = load(paths.plist(LABEL))
    agent["EnvironmentVariables"]["THEOPHILUS_WORKSPACE"] = str(workspace)
    paths.plist(LABEL).write_bytes(plistlib.dumps(agent))
    rec = recorder(signed_in=True, loaded=installed)
    assert remove(rec, "--data", "yes") == 0
    assert paths.memory.is_dir()
    assert not os.path.lexists(paths.settings)
    assert ("  Keeping ~/Library/Application Support/Theophilus/Memory. Your "
            "agent's Workspace, ~/Library/Application Support/Theophilus/"
            "Memory/Workspace, is inside it or holds it.") in rec.said
