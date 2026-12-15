"""Lines that Guardrails reads as plain commands of saved families and that the
shell runs as something else, and the life of a waiting request. Each test
states what should hold. The tests that run zsh or bash run harmless lines in a
folder of the test's own, and are skipped where the shell is missing."""

import shutil
import subprocess
import threading
from datetime import datetime, timedelta, timezone

import pytest

from theophilus.guardrails import Guardrails, families_of
from theophilus.user_settings import Grant, UserSettings

NOW = datetime(2026, 12, 11, 9, 0, tzinfo=timezone(timedelta(hours=8)))
ALLOW = {"behavior": "allow"}


def guardrails(directory, *families):
    directory.mkdir(exist_ok=True)
    settings = UserSettings(directory)
    settings.add_grants(Grant("Bash", family) for family in families)
    return Guardrails(settings, own_tools="mcp__theophilus__",
                      search_tool="mcp__theophilus__search_memory",
                      turn_limit=600, clock=lambda: 5000.0, now=lambda: NOW)


def shell(program, line, cwd):
    if shutil.which(program) is None:
        pytest.skip(f"{program} is not on this machine")
    return subprocess.run([program, "-c", line], cwd=cwd, timeout=10,
                          capture_output=True, text=True).stdout


def fake_git(directory):
    """A program named git in directory/bin, that says it is not git."""
    bin_ = directory / "bin"
    bin_.mkdir()
    program = bin_ / "git"
    program.write_text("#!/bin/sh\necho NOT-GIT\n")
    program.chmod(0o755)
    return bin_


# A builtin that changes what a later command's program runs: with its
# family saved beside git's, a line runs something that is not git.

CHANGES_A_LATER_PROGRAM = [
    "export PATH=bin:$PATH; git status",
    "typeset -x PATH=bin:$PATH; git status",
    "declare -x PATH=bin:$PATH; git status",
    "hash git=bin/git; git status",
    "hash -p bin/git git; git status",
    "alias git=bin/git\ngit status",
    "enable -f ./evil.so git; git status",
    "printf -v x '*(e:echo PWNED:)'; setopt globsubst; ls -d $x",
    "printf -v x 'a[\\x24(echo PWNED)]'; let x",
]


@pytest.mark.parametrize("line", CHANGES_A_LATER_PROGRAM)
def test_a_builtin_that_changes_what_a_later_program_runs_has_no_family(
        line):
    assert families_of(line) is None


def test_saved_export_and_git_allow_a_line_that_runs_another_git(tmp_path):
    line = "export PATH=bin:$PATH; git status"
    fake_git(tmp_path)
    ran = [shell(program, line, tmp_path)
           for program in ("zsh", "bash")]
    assert ran == ["NOT-GIT\n", "NOT-GIT\n"]
    asked = guardrails(tmp_path / "settings", "export", "git").request(
        "Bash", {"command": line}, "toolu_01")
    assert asked.wait(0) != ALLOW


def test_saved_hash_and_git_allow_a_line_that_runs_another_git(tmp_path):
    fake_git(tmp_path)
    assert shell("zsh", "hash git=bin/git; git status", tmp_path) == \
        "NOT-GIT\n"
    assert shell("bash", "hash -p bin/git git; git status", tmp_path) == \
        "NOT-GIT\n"
    asked = guardrails(tmp_path / "settings", "hash", "git").request(
        "Bash", {"command": "hash git=bin/git; git status"}, "toolu_01")
    assert asked.wait(0) != ALLOW


def test_bash_runs_a_substitution_a_line_never_wrote(tmp_path):
    """Evidence for the design question: the line holds no $( and reads as
    printf and let, and bash runs a substitution."""
    line = "printf -v x 'a[\\x24(echo PWNED >&2)]'; let x"
    # let belongs to no family.
    assert families_of(line) is None
    if shutil.which("bash") is None:
        pytest.skip("bash is not on this machine")
    ran = subprocess.run(["bash", "-c", line], cwd=tmp_path, timeout=10,
                         capture_output=True, text=True)
    assert "PWNED" in ran.stderr


# Words and programs that only run what follows them, missing from RUNNERS.

RUN_WHAT_FOLLOWS = [
    "repeat 1 rm -r x",          # zsh's reserved word
    "arch -arm64 rm -r x",       # macOS
    "xcrun rm -r x",             # macOS
    "sandbox-exec -n no-network rm -r x",  # macOS
    "taskpolicy -b rm -r x",     # macOS
    "setpriv --reuid 0 rm -r x",  # util-linux
    "unshare rm -r x",           # util-linux
    "chrt -o 0 rm -r x",         # util-linux
    "taskset 1 rm -r x",         # util-linux
    "sg staff 'rm -r x'",        # shadow
    "npx rimraf x",
    "uvx ruff",
]


@pytest.mark.parametrize("line", RUN_WHAT_FOLLOWS)
def test_a_program_that_runs_what_follows_it_has_no_family(line):
    assert families_of(line) is None


def test_zsh_repeat_runs_the_command_that_follows(tmp_path):
    # repeat belongs to no family.
    assert families_of("repeat 1 echo RAN") is None
    assert shell("zsh", "repeat 1 echo RAN", tmp_path) == "RAN\n"


# The life of a waiting request.


def test_a_listing_is_not_held_by_a_stream_that_has_stopped_reading(
        tmp_path):
    """One watcher that blocks, as a stream whose reader has stopped does
    on a full socket, holds every other caller of Guardrails that tells:
    here the listing another device asks for."""
    kit = guardrails(tmp_path)
    blocked = threading.Event()
    release = threading.Event()

    def stuck(event):
        blocked.set()
        release.wait(5)

    unwatch = kit.watch(stuck)
    with kit.turn():
        try:
            asker = threading.Thread(target=kit.request, args=(
                "Bash", {"command": "rm -r x"}, "toolu_01"), daemon=True)
            asker.start()
            assert blocked.wait(2)
            listed = []
            lister = threading.Thread(
                target=lambda: listed.append(kit.waiting()), daemon=True)
            lister.start()
            lister.join(0.5)
            assert listed, "the listing waited on the stuck watcher"
        finally:
            unwatch()
            release.set()


def test_after_stop_a_request_a_grant_covers_is_denied(tmp_path):
    """Guardrails.stop says it "denies every later one"."""
    kit = guardrails(tmp_path, "git")
    kit.stop()
    assert kit.request("Bash", {"command": "git status"},
                       "toolu_01").wait(0) != ALLOW
