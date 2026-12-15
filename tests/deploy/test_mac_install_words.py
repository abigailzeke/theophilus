"""The install's words: what the install and the removal say where nothing
else asserts it, and Ctrl-D at a question, which ends the run with one line
and the exit code of a stop.
Each runs against a home folder of its own, with a Recorder for its System
(mac_support.py)."""

import pytest

import deployment
from deployment import LABEL, Paths
from mac_support import DryRecorder, Recorder, install, snapshot


def running(home):
    paths = Paths(home)
    return {LABEL: str(paths.plist(LABEL)),
            "local.theophilus.awake": str(paths.plist(
                "local.theophilus.awake"))}


class EndsAtAQuestion(Recorder):
    """A Recorder whose person presses Ctrl-D at the first question."""

    def ask(self, prompt):
        self.asked.append(prompt)
        raise EOFError


# Ctrl-D at a question.


def test_ctrl_d_at_an_install_question_stops_it_with_one_line(
        home, repo, built_wheel):
    rec = EndsAtAQuestion(home, interactive=True, wheel=built_wheel)
    before = snapshot(home)
    assert deployment.install_main([], system=rec, repo=repo) == 1
    assert snapshot(home) == before
    assert rec.changes() == []
    assert len(rec.asked) == 1
    assert rec.warned == [
        "No answer was given, and nothing was changed. Run this again to "
        "answer the questions."]


def test_ctrl_d_at_a_removal_question_stops_it_with_one_line(
        home, repo, recorder, built_wheel):
    assert install(recorder(), repo) == 0
    rec = EndsAtAQuestion(home, interactive=True, signed_in=True,
                          loaded=running(home), wheel=built_wheel)
    before = snapshot(home)
    assert deployment.remove_main([], system=rec) == 1
    assert snapshot(home) == before
    assert rec.changes() == []
    assert rec.warned == [deployment.NO_ANSWER]


def test_ctrl_d_ends_the_question_on_a_line_of_its_own(
        tmp_path, monkeypatch, capsys):
    """input() prints no line feed when Ctrl-D ends it, so the line that
    stops the install would follow the question on its line."""
    def ended(prompt):
        print(prompt, end="")
        raise EOFError

    monkeypatch.setattr("builtins.input", ended)
    with pytest.raises(EOFError):
        deployment.System(home=tmp_path).ask("Keep the Mac awake? [yes] ")
    assert capsys.readouterr().out == "Keep the Mac awake? [yes] \n"


# A folder that cannot be written, said once when it is the folder itself.


def test_a_workspace_that_exists_and_cannot_be_written_is_named_once(
        home, repo, recorder):
    workspace = home / "W"
    workspace.mkdir()
    workspace.chmod(0o555)
    try:
        rec = recorder()
        before = snapshot(home)
        assert install(rec, repo, "--workspace", "~/W") == 1
        assert snapshot(home) == before
    finally:
        workspace.chmod(0o755)
    assert rec.changes() == []
    assert rec.warned == [
        "Your user account cannot write to ~/W. Run this as the user account "
        "that owns it."]


# The removal's dry run opens as the install's does.


def test_a_dry_run_of_the_removal_opens_by_saying_that_it_changes_nothing(
        home, repo, recorder, built_wheel):
    assert install(recorder(), repo) == 0
    rec = DryRecorder(home, signed_in=True, loaded=running(home),
                      wheel=built_wheel)
    assert deployment.remove_main(["--defaults", "--dry-run"],
                                  system=rec) == 0, rec.warned
    assert rec.said[:3] == [
        "This is a dry run. Nothing on this Mac will be changed.",
        "It asks the removal's questions, then lists each step with the "
        "changes and commands it would make. Commands marked (reads only) "
        "run now, to check this Mac.",
        "Removing Theophilus from this Mac."]


def test_a_removal_that_is_not_a_dry_run_says_nothing_of_one(
        home, repo, recorder):
    assert install(recorder(), repo) == 0
    rec = recorder(signed_in=True, loaded=running(home))
    assert deployment.remove_main(["--defaults"], system=rec) == 0
    assert rec.said[0] == "Removing Theophilus from this Mac."
    assert not any("dry run" in line.lower() for line in rec.said)
