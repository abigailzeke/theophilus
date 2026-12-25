"""The removal: it always removes the program and every launch agent; the
memory with its key, the settings, what a service keeps and the log go only on
the user's yes, and so does the sign-in; the Workspace is never touched. Each
runs against a home folder with Theophilus installed by the install itself,
with a Recorder for its System (mac_support.py)."""

import os
import plistlib

import pytest

import deployment
from mac_support import (
    DryRecorder,
    install,
    put_data,
    remove,
    snapshot,
)
from deployment import AWAKE_LABEL, CONSENTS_LABEL, LABEL, Paths


@pytest.fixture
def installed(home, repo, recorder):
    """Theophilus installed, started, and run for a while: gives the places
    of what it keeps, the sign-in and the Workspace, and launchd's loaded
    agents."""
    rec = recorder()
    assert install(rec, repo) == 0
    places = put_data(home)
    return places, dict(rec.loaded)


def test_removing_with_both_answers_no_keeps_every_byte_of_the_data(
        home, recorder, installed):
    places, loaded = installed
    before = snapshot(*places)
    rec = recorder(signed_in=True, loaded=loaded)
    assert remove(rec) == 0, rec.warned
    assert snapshot(*places) == before
    paths = Paths(home)
    assert not os.path.lexists(paths.program)
    for label in (LABEL, AWAKE_LABEL, CONSENTS_LABEL):
        assert not os.path.lexists(paths.plist(label))
    assert rec.loaded == {}
    assert "claude auth logout" not in rec.kinds()


def test_removing_stops_every_launch_agent_before_it_removes_anything(
        home, recorder, installed):
    _, loaded = installed
    rec = recorder(signed_in=True, loaded=loaded)
    assert remove(rec) == 0
    assert [kind for kind in rec.kinds() if "bootout" in kind] == [
        "launchctl bootout local.theophilus",
        "launchctl bootout local.theophilus.awake",
        "launchctl bootout local.theophilus.hudson"]
    assert rec.changes()[0].kind == "launchctl bootout local.theophilus"


def test_removing_says_what_it_keeps_that_the_workspace_stays_and_the_consents(
        home, recorder, installed):
    _, loaded = installed
    name = os.path.basename(os.path.realpath(Paths(home).python))
    rec = recorder(signed_in=True, loaded=loaded)
    assert remove(rec) == 0
    assert rec.said == [
        "Removing Theophilus from this Mac.",
        "Checking what is installed.",
        "Also remove Theophilus's data (the memory and the conversation, "
        "each with its key, the settings, what Hudson keeps "
        "and the log)? no (default)",
        "Sign Theophilus out of Claude Code and remove its sign-in? no "
        "(default)",
        "Stopping Theophilus.",
        "Stopping Hudson.",
        "Removing Theophilus's login items.",
        "Removing Theophilus's program.",
        "Keeping Theophilus's data in ~/Library/Application Support/"
        "Theophilus.",
        "Keeping Theophilus's sign-in to Claude Code in ~/Library/"
        "Application Support/Theophilus/Provider.",
        "Your agent's Workspace, ~/Theophilus, is left as it is.",
        f"macOS keeps the consents it gave {name}. To remove them, use "
        f"System Settings > Privacy & Security.",
        "Theophilus has been removed."]


def test_a_yes_for_what_theophilus_keeps_removes_it_and_nothing_else(
        home, recorder, installed):
    places, loaded = installed
    paths = Paths(home)
    kept = snapshot(paths.provider, paths.default_workspace)
    rec = recorder(signed_in=True, loaded=loaded)
    assert remove(rec, "--data", "yes") == 0, rec.warned
    for place in paths.kept:
        assert not os.path.lexists(place), place
    assert snapshot(paths.provider, paths.default_workspace) == kept
    assert "Removing Theophilus's data." in rec.said


def test_a_yes_for_the_sign_in_signs_out_and_removes_it_and_nothing_else(
        home, recorder, installed):
    places, loaded = installed
    paths = Paths(home)
    others = [place for place in places if place != paths.provider]
    kept = snapshot(*others)
    rec = recorder(signed_in=True, loaded=loaded)
    assert remove(rec, "--sign-in", "yes") == 0, rec.warned
    logout = next(command for command in rec.commands
                  if command.kind == "claude auth logout")
    assert logout.argv[0] == str(home / ".local" / "bin" / "claude")
    assert logout.env["CLAUDE_CONFIG_DIR"] == str(paths.provider)
    assert rec.signed is False
    assert not os.path.lexists(paths.provider)
    assert snapshot(*others) == kept
    kinds = rec.kinds()
    assert kinds.index("launchctl bootout local.theophilus") < \
        kinds.index("claude auth logout")


def test_both_yeses_leave_only_the_workspace(home, recorder, installed):
    _, loaded = installed
    paths = Paths(home)
    workspace = snapshot(paths.default_workspace)
    rec = recorder(signed_in=True, loaded=loaded)
    assert remove(rec, "--data", "yes", "--sign-in", "yes") == 0
    assert not os.path.lexists(paths.support)
    assert not os.path.lexists(paths.printed)
    assert snapshot(paths.default_workspace) == workspace


def test_a_workspace_chosen_at_install_is_named_and_kept(home, repo,
                                                        recorder):
    first = recorder()
    assert install(first, repo, "--workspace", "~/Agent Files") == 0
    workspace = home / "Agent Files"
    (workspace / "notes.md").write_text("kept")
    before = snapshot(workspace)
    rec = recorder(signed_in=True, loaded=first.loaded)
    assert remove(rec, "--data", "yes", "--sign-in", "yes") == 0
    assert snapshot(workspace) == before
    assert "Your agent's Workspace, ~/Agent Files, is left as it is." in \
        rec.said


def test_a_removal_that_stopped_half_way_is_finished_by_running_it_again(
        home, recorder, installed):
    places, loaded = installed
    paths = Paths(home)
    # An earlier removal stopped Theophilus and removed its program, with
    # modules.json, and stopped there.
    paths.program.rename(home / "gone")
    paths.modules.rename(home / "gone too")
    before = snapshot(*places)
    rec = recorder(signed_in=True)
    assert remove(rec) == 0, rec.warned
    assert not os.path.lexists(paths.plist(LABEL))
    assert not os.path.lexists(paths.plist(AWAKE_LABEL))
    assert snapshot(*places) == before
    assert "Removing Theophilus's program." not in rec.said


def test_nothing_installed_has_nothing_to_remove(home, recorder):
    rec = recorder()
    before = snapshot(home)
    assert remove(rec) == 0
    assert snapshot(home) == before
    assert rec.said[-1] == ("Theophilus is not installed on this Mac. There "
                            "is nothing to remove.")


def test_a_launch_agent_of_its_label_that_it_did_not_write_stops_it(
        home, recorder):
    agents = Paths(home).agents
    agents.mkdir()
    (agents / "local.theophilus.plist").write_bytes(plistlib.dumps(
        {"Label": LABEL, "ProgramArguments": ["/usr/bin/true"]}))
    rec = recorder()
    before = snapshot(home)
    assert remove(rec, "--data", "yes", "--sign-in", "yes") == 1
    assert snapshot(home) == before
    assert rec.changes() == []
    assert rec.warned == [
        "~/Library/LaunchAgents/local.theophilus.plist already exists, and "
        "the install did not write it. Move it away, then run this again."]


def test_a_sign_in_claude_code_cannot_sign_out_is_removed_and_said(
        home, recorder, installed):
    _, loaded = installed
    paths = Paths(home)
    os.unlink(home / ".local" / "bin" / "claude")
    rec = recorder(signed_in=True, loaded=loaded)
    assert remove(rec, "--sign-in", "yes") == 0, rec.warned
    assert "claude auth logout" not in rec.kinds()
    assert not os.path.lexists(paths.provider)
    assert ("  Claude Code could not sign Theophilus out. Its entry stays in "
            "your keychain, listed under Claude Code in Keychain Access.") in \
        rec.said


def test_each_question_is_asked_with_no_as_its_default(home, recorder,
                                                      installed):
    places, loaded = installed
    before = snapshot(*places)
    rec = recorder(signed_in=True, loaded=loaded, interactive=True,
                   typed=["", ""])
    assert deployment.remove_main([], system=rec) == 0
    assert rec.asked == [
        "Also remove Theophilus's data (the memory and the conversation, "
        "each with its key, the settings, what Hudson keeps "
        "and the log)? [no] ",
        "Sign Theophilus out of Claude Code and remove its sign-in? [no] "]
    assert snapshot(*places) == before


def test_a_dry_run_of_the_removal_changes_nothing(home, built_wheel,
                                                  installed):
    _, loaded = installed
    rec = DryRecorder(home, signed_in=True, loaded=loaded, wheel=built_wheel)
    before = snapshot(home)
    assert remove(rec, "--dry-run", "--data", "yes", "--sign-in",
                  "yes") == 0, rec.warned
    assert snapshot(home) == before
    assert all(command.probe for command in rec.commands)
    said = "\n".join(rec.said)
    for shown in ("  $ /bin/launchctl bootout gui/777/local.theophilus",
                  "  remove ~/Library/LaunchAgents/local.theophilus.plist",
                  "  remove ~/Library/Application Support/Theophilus/Memory",
                  "auth logout"):
        assert shown in said, shown
    assert rec.said[-1] == ("Dry run complete. Nothing was changed. Run "
                            "without --dry-run to remove Theophilus.")
