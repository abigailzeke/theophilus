"""The install's words: what the install and the removal say where nothing
else asserts it, Ctrl-D at a question, which ends the run with one line
and the exit code of a stop, and the notice of an install whose login
shell's PATH has no pdftoppm.
Each runs against a home folder of its own, with a Recorder for its System
(mac_support.py)."""

import plistlib

import pytest

import deployment
from deployment import LABEL, Paths
from mac_support import (
    LAUNCHER,
    DryRecorder,
    Recorder,
    install,
    make_home,
    snapshot,
)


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


# pdftoppm, looked for on the login shell's PATH, which the launch agent
# gives the server: a notice when it is missing, never a stop or a question.

NOTICE = ("pdftoppm was not found on your login shell's PATH, so your agent "
          "cannot read a PDF by page. To install it: brew install poppler")
RUNNING = "Theophilus is running. Open http://127.0.0.1:8642 in your browser."


def without_pdftoppm(home):
    """A login shell's PATH of Claude Code's folder alone, so that no
    pdftoppm of the machine's own is found on it."""
    return str(home / LAUNCHER.parent)


def with_pdftoppm(home):
    """A login shell's PATH on which pdftoppm is found, in a folder of its
    own as Homebrew's, before Claude Code's."""
    program = home / "homebrew" / "bin" / "pdftoppm"
    program.parent.mkdir(parents=True, exist_ok=True)
    program.write_text("#!/bin/sh\nexit 99\n")
    program.chmod(0o755)
    return f"{program.parent}:{home / LAUNCHER.parent}"


def test_an_install_without_pdftoppm_says_what_the_agent_cannot_do(
        home, repo, recorder):
    rec = recorder(path=without_pdftoppm(home))
    assert install(rec, repo) == 0, rec.warned
    assert rec.warned == []
    assert deployment.NO_PDFTOPPM == NOTICE
    assert rec.said.count(NOTICE) == 1
    assert rec.said[rec.said.index(RUNNING) - 1] == NOTICE


def test_an_install_with_pdftoppm_on_the_launch_agents_path_says_nothing(
        home, repo, recorder):
    rec = recorder(path=with_pdftoppm(home))
    assert install(rec, repo) == 0, rec.warned
    assert not any("pdftoppm" in line or "poppler" in line
                   for line in rec.said + rec.warned)
    with open(Paths(home).plist(LABEL), "rb") as file:
        given = plistlib.load(file)["EnvironmentVariables"]["PATH"]
    assert given == rec.path


def test_an_update_without_pdftoppm_says_it_as_a_first_install_does(
        home, repo, recorder):
    assert install(recorder(path=without_pdftoppm(home)), repo) == 0
    rec = recorder(path=without_pdftoppm(home), signed_in=True,
                   loaded=running(home))
    assert install(rec, repo) == 0, rec.warned
    assert "Stopping Theophilus to replace its program." in rec.said
    assert rec.said.count(NOTICE) == 1
    assert rec.said[rec.said.index(RUNNING) - 1] == NOTICE


def test_the_notice_asks_nothing_and_changes_no_exit_code(
        tmp_path, repo, built_wheel):
    runs = {}
    for name, path_of in (("without", without_pdftoppm),
                          ("with", with_pdftoppm)):
        (tmp_path / name).mkdir()
        home = make_home(tmp_path / name)
        rec = Recorder(home, interactive=True, typed=[""] * 7,
                       path=path_of(home), wheel=built_wheel)
        code = deployment.install_main([], system=rec, repo=repo)
        runs[name] = (code, rec.asked, rec.typed, rec.warned,
                      [line for line in rec.said if line != NOTICE],
                      rec.kinds())
    assert runs["without"] == runs["with"]
    code, asked, left, warned, _, _ = runs["without"]
    assert (code, len(asked), left, warned) == (0, 7, [], [])
