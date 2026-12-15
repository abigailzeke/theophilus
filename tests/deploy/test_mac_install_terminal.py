"""The install and the terminal it is run in (docs/theophilus.md, 7.1). An
interactive shell makes its own process group the terminal's foreground
one, and zsh, which runs the last command of -c in its own place, does not
give it back: the install's next question would then stop the install, as
"suspended (tty input)". So the login shell is run in a session of its
own, where it has no terminal to take."""

import os
import pty
import subprocess
import sys

import pytest

import deployment
from mac_support import DEPLOY, DryRecorder, install

ZSH = "/bin/zsh"

# Run with a terminal of its own: takes it as its controlling terminal,
# runs an interactive login shell through the install's own seam, and says
# whether its process group is still the terminal's foreground one.
ASKS = """
import fcntl, os, sys, termios
sys.path.insert(0, sys.argv[1])
import deployment
fcntl.ioctl(0, termios.TIOCSCTTY, 0)
before = os.tcgetpgrp(0) == os.getpgrp()
done = deployment.System().run(
    [sys.argv[2], "-l", "-i", "-c", "/usr/bin/true"],
    env={"HOME": sys.argv[3], "TERM": "dumb"}, probe=True, timeout=30,
    detached=sys.argv[4] == "detached")
after = os.tcgetpgrp(0) == os.getpgrp()
print(f"code={done.code} before={before} after={after}", flush=True)
"""


def in_a_terminal(home, how: str) -> str:
    """What ASKS prints, run with a new terminal as its own."""
    (home / ".zshrc").write_text("")
    leader, terminal = pty.openpty()
    try:
        ran = subprocess.Popen(
            [sys.executable, "-c", ASKS, DEPLOY, ZSH, str(home), how],
            stdin=terminal, stdout=terminal, stderr=terminal,
            start_new_session=True)
    finally:
        os.close(terminal)
    printed = b""
    try:
        while True:
            try:
                piece = os.read(leader, 4096)
            except OSError:
                break
            if not piece:
                break
            printed += piece
    finally:
        os.close(leader)
        ran.wait(timeout=60)
    return printed.decode(errors="replace")


@pytest.mark.skipif(not os.access(ZSH, os.X_OK), reason="no /bin/zsh here")
def test_a_detached_login_shell_leaves_the_terminal_with_the_install(
        tmp_path):
    printed = in_a_terminal(tmp_path, "detached")
    assert "code=0 before=True after=True" in printed, printed


def test_the_install_runs_the_login_shell_detached_and_nothing_else(
        home, repo, recorder):
    rec = recorder()
    assert install(rec, repo) == 0
    shells = [command for command in rec.commands
              if command.kind == "login shell"]
    assert shells and all(command.detached for command in shells)
    assert [command.kind for command in rec.commands
            if command.detached and command.kind != "login shell"] == []


def test_a_dry_run_runs_the_login_shell_detached_too(home, repo,
                                                      built_wheel):
    rec = DryRecorder(home)
    assert install(rec, repo, "--dry-run") == 0
    shells = [command for command in rec.commands
              if command.kind == "login shell"]
    assert shells and all(command.detached for command in shells)


# What the person reads at the terminal.


def test_one_line_before_the_first_question_says_how_to_answer(
        home, repo, recorder):
    rec = recorder(interactive=True, typed=["", "", "", "n", "n", "n", "n"])
    assert deployment.install_main([], system=rec, repo=repo) == 0, \
        rec.warned
    assert rec.said.count(deployment.HINT) == 1
    assert all(asked.endswith("? [~/Theophilus] ") or
               asked.endswith("? [yes] ") or asked.endswith("? [none] ")
               for asked in rec.asked), rec.asked


def test_an_install_that_asks_nothing_says_nothing_of_answering(
        home, repo, recorder):
    rec = recorder()
    assert install(rec, repo) == 0
    assert deployment.HINT not in rec.said


def test_a_dry_run_opens_by_saying_that_it_changes_nothing(home, repo,
                                                           built_wheel):
    rec = DryRecorder(home)
    assert install(rec, repo, "--dry-run") == 0
    assert tuple(rec.said[:2]) == deployment.DRY_RUN
    assert rec.said[2] == "Installing Theophilus on this Mac, for your user account."
