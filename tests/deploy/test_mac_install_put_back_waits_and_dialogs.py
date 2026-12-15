"""The Mac install: the search for another launch agent of its labels, the
variables an update carries over, the old program put back, the wait for
Theophilus to stop, a Workspace gone since the install, the line about
macOS's dialogs, the sign-in's answer, a folder that holds the home
folder, and the consents on an update. Each runs against a home folder of
its own, with a Recorder for its System (mac_support.py)."""

import os
import plistlib
import signal
from pathlib import Path

import pytest

import deployment
from deployment import LABEL, Paths
from mac_support import Command, Recorder, install, remove, snapshot


def load(path: Path) -> dict:
    with open(path, "rb") as file:
        return plistlib.load(file)


def running(home: Path) -> dict:
    paths = Paths(home)
    return {LABEL: str(paths.plist(LABEL)),
            "local.theophilus.awake": str(paths.plist(
                "local.theophilus.awake"))}


# The search for another launch agent of one of its labels.


def test_a_file_it_cannot_read_in_the_systems_folder_is_passed_over(
        home, repo, recorder, tmp_path):
    """A file of the system's own folder of launch agents may be readable by
    root alone, as a vendor's often is, and stopping on it would stop every
    install on that Mac. Only the user's own folder stops the install on a
    file it cannot read."""
    system = tmp_path / "Library" / "LaunchAgents"
    system.mkdir(parents=True)
    vendor = system / "com.example.helper.plist"
    vendor.write_bytes(plistlib.dumps({"Label": "com.example.helper"}))
    vendor.chmod(0o000)
    try:
        rec = recorder(other_folders=(system,))
        assert install(rec, repo) == 0, rec.warned
    finally:
        vendor.chmod(0o644)


def edit_installed(home: Path, **variables) -> None:
    """Changes the installed launch agent's variables by hand, its mark
    kept."""
    plist = Paths(home).plist(LABEL)
    agent = load(plist)
    agent["EnvironmentVariables"].update(variables)
    plist.write_bytes(plistlib.dumps(agent))


def unchanged(home, repo, rec, *flags):
    """Runs the install, and gives its one line once it has stopped with
    nothing changed."""
    before = snapshot(home)
    assert install(rec, repo, *flags) == 1
    assert snapshot(home) == before
    assert rec.changes() == []
    assert len(rec.warned) == 1
    return rec.warned[0]


# The variables an update carries over.


@pytest.mark.parametrize("name, value, says", [
    ("PATH=/tmp/elsewhere:/usr/bin", "x",
     "In ~/Library/LaunchAgents/local.theophilus.plist, the variable name "
     "'PATH=/tmp/elsewhere:/usr/bin' is not valid. Remove that variable, "
     "then run this again."),
    ("THEOPHILUS_MODEL", 7,
     "In ~/Library/LaunchAgents/local.theophilus.plist, THEOPHILUS_MODEL is "
     "not text. Write it as text, then run this again."),
], ids=["a name", "a value"])
def test_a_variable_launchd_cannot_give_stops_an_update_with_one_line(
        home, repo, recorder, name, value, says):
    assert install(recorder(), repo) == 0
    edit_installed(home, **{name: value})
    rec = recorder(signed_in=True, loaded=running(home))
    assert unchanged(home, repo, rec) == says


@pytest.mark.parametrize("port", ["eighty", "70000", "-1"])
def test_a_carried_port_the_composition_root_would_refuse_is_said_in_one_line(
        home, repo, recorder, port):
    assert install(recorder(), repo) == 0
    edit_installed(home, THEOPHILUS_PORT=port)
    rec = recorder(signed_in=True, loaded=running(home))
    assert unchanged(home, repo, rec) == (
        f"In ~/Library/LaunchAgents/local.theophilus.plist, THEOPHILUS_PORT "
        f"is {port!r}, and a port is a whole number from 0 to 65535. Correct "
        f"it, then run this again.")


@pytest.mark.parametrize("address, url", [
    ("100.101.102.103", "http://100.101.102.103:9000"),
    ("fd7a:115c:a1e0::1", "http://[fd7a:115c:a1e0::1]:9000"),
    ("0.0.0.0", "http://127.0.0.1:9000"),
    ("::", "http://127.0.0.1:9000"),
])
def test_the_last_check_and_the_link_name_the_address_the_launch_agent_names(
        home, repo, recorder, address, url):
    assert install(recorder(), repo) == 0
    edit_installed(home, THEOPHILUS_ADDRESS=address, THEOPHILUS_PORT="9000")
    rec = recorder(signed_in=True, loaded=running(home))
    assert install(rec, repo) == 0, rec.warned
    assert rec.url == f"{url}/api/names"
    assert f"Theophilus is running. Open {url} in your browser." in rec.said


# The old program put back.


def test_a_half_made_program_left_aside_is_removed_by_the_next_run(
        home, repo, recorder):
    """A half-made program renamed aside, and not yet removed when the
    install was stopped, is removed by the next install and by the
    removal."""
    assert install(recorder(), repo) == 0
    paths = Paths(home)
    paths.discarded.mkdir()
    (paths.discarded / "half").write_text("half")
    rec = recorder(signed_in=True, loaded=running(home))
    assert install(rec, repo) == 0, rec.warned
    assert not paths.discarded.exists()
    paths.discarded.mkdir()
    assert remove(recorder(signed_in=True, loaded=rec.loaded)) == 0
    assert not paths.discarded.exists()


def test_ctrl_c_is_ignored_while_the_old_program_is_put_back(
        home, repo, recorder, built_wheel):
    """While the old program is put back, SIGINT is ignored, and its own
    handler is given back afterwards."""
    seen = []

    class Failing(Recorder):
        def move(self, source, target):
            seen.append(signal.getsignal(signal.SIGINT))
            super().move(source, target)

    assert install(recorder(), repo) == 0
    before = signal.getsignal(signal.SIGINT)
    rec = Failing(home, signed_in=True, loaded=running(home),
                  wheel=built_wheel, fail={"pip install": 1})
    assert install(rec, repo) == 1
    # The first move sets the old program aside before the build; the
    # put-back's moves come after, with SIGINT ignored.
    assert seen[1:] and all(handler == signal.SIG_IGN
                            for handler in seen[1:])
    assert signal.getsignal(signal.SIGINT) == before


# An update that ends while it waits for Theophilus to stop.


class SlowToStop(Recorder):
    """A Recorder whose Theophilus is still listed by launchd after its
    bootout, as while its orderly stop runs."""

    def launchctl(self, argv):
        if argv[1] == "bootout" and argv[2].endswith("/" + LABEL):
            return deployment.Done(0)
        return super().launchctl(argv)


def test_the_wait_for_theophilus_to_stop_is_said_and_its_end_says_what_to_do(
        home, repo, recorder, built_wheel):
    assert install(recorder(), repo) == 0
    rec = SlowToStop(home, signed_in=True, loaded=running(home),
                     wheel=built_wheel)
    assert install(rec, repo) == 1
    said = rec.said
    assert said.index("Stopping Theophilus to replace its program.") < \
        said.index("Waiting up to 2 minutes for Theophilus to finish what it "
                   "is doing.")
    assert rec.warned == ["Theophilus did not stop within 135 seconds. Wait "
                          "a minute, then run this again."]
    assert "Keeping the Mac awake on power again." in said
    assert "  Theophilus is still stopping. Run this install again in a "\
        "minute to start it." in said
    # Theophilus, still listed, is not started a second time.
    assert rec.kinds().count("launchctl bootstrap local.theophilus.plist") \
        == 0


def test_no_wait_is_said_when_theophilus_has_stopped_at_once(
        home, repo, recorder):
    assert install(recorder(), repo) == 0
    rec = recorder(signed_in=True, loaded=running(home))
    assert install(rec, repo) == 0
    assert not any(line.startswith("Waiting up to 2 minutes for Theophilus")
                   for line in rec.said)


# A Workspace gone since the install.


def test_an_update_whose_workspace_is_gone_stops_and_makes_none(
        home, repo, recorder):
    assert install(recorder(), repo) == 0
    paths = Paths(home)
    paths.default_workspace.rename(home / "Moved")
    rec = recorder(signed_in=True, loaded=running(home))
    assert unchanged(home, repo, rec) == (
        "Your agent's Workspace, ~/Theophilus, is missing. Put it back, or "
        "give its new location with --workspace, then run this again.")
    assert not paths.default_workspace.exists()
    moved = recorder(signed_in=True, loaded=running(home))
    assert install(moved, repo, "--workspace", "~/Moved") == 0, moved.warned
    assert load(paths.plist(LABEL))["EnvironmentVariables"][
        "THEOPHILUS_WORKSPACE"] == str(home / "Moved")


# The line about macOS's dialogs comes before Theophilus starts.


def dialogs_line(rec) -> int | None:
    found = [number for number, line in enumerate(rec.said)
             if line.startswith("macOS may now ask for consents.")]
    return found[0] if found else None


def starting_line(rec) -> int:
    return next(number for number, line in enumerate(rec.said)
                if line.startswith("Starting Theophilus."))


def test_the_dialogs_line_comes_before_the_start_when_consents_are_asked(
        home, repo, recorder):
    rec = recorder()
    assert install(rec, repo) == 0
    number = dialogs_line(rec)
    assert number is not None and number < starting_line(rec)
    name = Path(os.path.realpath(Paths(home).python)).name
    assert rec.said[number] == (
        f"macOS may now ask for consents. Each dialog names {name}, which "
        f"Theophilus uses. Choose Allow.")


def test_the_dialogs_line_comes_for_a_workspace_in_a_protected_folder(
        home, repo, recorder):
    first = recorder()
    assert install(first, repo, "--workspace", "~/Documents/Agent") == 0
    rec = recorder(signed_in=True, loaded=first.loaded)
    assert install(rec, repo) == 0, rec.warned
    number = dialogs_line(rec)
    assert number is not None and number < starting_line(rec)


def test_no_dialogs_line_when_none_can_come(home, repo, recorder):
    first = recorder()
    assert install(first, repo) == 0
    rec = recorder(signed_in=True, loaded=first.loaded)
    assert install(rec, repo) == 0
    assert dialogs_line(rec) is None


# A well-formed answer of signed out counts, whatever the exit code.


@pytest.mark.parametrize("code", [0, 1, 2, 255])
def test_a_signed_out_answer_signs_in_whatever_its_exit_code(
        home, repo, recorder, built_wheel, code):
    class SignedOut(Recorder):
        def run(self, command, **given):
            argv = [str(part) for part in command]
            if argv[1:3] == ["auth", "status"] and not self.signed:
                self.commands.append(Command(argv, given.get("env"), None,
                                             True))
                return deployment.Done(code, '{"loggedIn": false}')
            return super().run(command, **given)

    assert install(recorder(), repo) == 0
    rec = SignedOut(home, signed_in=False, loaded=running(home),
                    wheel=built_wheel)
    assert install(rec, repo) == 0, rec.warned
    assert rec.kinds().count("claude auth login") == 1


# A folder that holds the home folder.


@pytest.mark.parametrize("given", ["parent", "/"])
def test_a_folder_that_holds_the_home_folder_is_refused_as_the_workspace(
        home, repo, recorder, given):
    workspace = str(home.parent) if given == "parent" else "/"
    assert unchanged(home, repo, recorder(), "--workspace", workspace) == (
        "The Workspace cannot contain your home folder. Choose a folder "
        "inside your home folder, such as ~/Theophilus.")


# On an update, a consent flag asks for that consent alone, and --consents
# for each with its question.


def consents_asked(rec) -> list[str]:
    return [line for line in rec.said if line.startswith("Let your agent")]


def test_on_an_update_a_consent_flag_asks_for_that_consent_alone(
        home, repo, recorder):
    first = recorder()
    assert install(first, repo, "--workspace", "~/Documents/Agent") == 0
    rec = recorder(signed_in=True, loaded=first.loaded)
    assert install(rec, repo, "--safari", "yes") == 0, rec.warned
    assert consents_asked(rec) == [
        "Let your agent control Safari? yes (from --safari)"]
    assert [line for line in rec.said if line.endswith(": allowed.")] == [
        "  Safari: allowed."]


def test_on_an_update_consents_asks_for_each_with_its_question(
        home, repo, recorder):
    first = recorder()
    assert install(first, repo) == 0
    rec = recorder(signed_in=True, loaded=first.loaded)
    assert install(rec, repo, "--consents", "--documents", "no") == 0
    assert consents_asked(rec) == [
        "Let your agent control Safari? yes (default)",
        "Let your agent use your Desktop folder? yes (default)",
        "Let your agent use your Documents folder? no (from --documents)",
        "Let your agent use your Downloads folder? yes (default)"]
