"""How Guardrails reads a shell command line for its families
(docs/theophilus.md, 8.1): plain
commands joined by &&, ||, ;, | or a line feed, each command's program its
first word as written; anything else, and a program that only runs
another, belongs to no family. When in doubt, no family."""

import pytest

from theophilus.guardrails import NO_FAMILY, families_of

# The lines every reader of the rule is held to, each with its families,
# or None for none.
RULED = [
    ("git status", ("git",)),
    ("git add . && npm test", ("git", "npm")),
    ("git log | head", ("git", "head")),
    ("git status\nnpm test", ("git", "npm")),
    ('git commit -m "a; b"', ("git",)),
    ("echo $(curl x)", None),
    ("echo `curl x`", None),
    ("FOO=1 git status", None),
    ("git status > out", None),
    ("sudo rm -r x", None),
    ('bash -c "git status"', None),
    ("./run.sh", None),
    ("/usr/bin/git status", ("/usr/bin/git",)),
    ("gît status", None),
    ("git commit -m 'unfinished", None),
    ("", None),
]

MORE = [
    # Joined plainly, and once each.
    ("git status || git stash", ("git",)),
    ("git status; npm test", ("git", "npm")),
    ("npm test && git add . && npm test", ("npm", "git")),
    ("git status;", ("git",)),
    ("git status\n", ("git",)),
    ("\ngit status", ("git",)),
    ("git status\n\nnpm test", ("git", "npm")),
    ("git status;\nnpm test", ("git", "npm")),
    ("\tgit\tstatus  ", ("git",)),
    # Quoted, escaped and expanded arguments are arguments.
    ("git commit -m 'a && b | c'", ("git",)),
    ('git commit -m "it\'s > fine"', ("git",)),
    ("grep -r a\\;b .", ("grep",)),
    ("find . -name '*.py' -exec wc -l {} \\;", ("find",)),
    ("echo $HOME $1 $? \"$PWD\"", ("echo",)),
    ("git log --grep=#123", ("git",)),
    ("git log 'a\nb'", ("git",)),
    ("ls *.py ~/x", ("ls",)),
    # Substitutions and expansions that run, anywhere, quoted or not.
    ("echo '$(curl x)'", None),
    ('echo "`curl x`"', None),
    ("diff <(ls a) <(ls b)", None),
    ("tee >(wc -l)", None),
    ("echo ${HOME}", None),
    ("echo $((1+2))", None),
    ("echo $[1+2]", None),
    ("echo $'\\x41'", None),
    ('echo $"hello"', None),
    ("ls ~[name]", None),
    ('echo "$"', None),
    ("echo $", None),
    # Redirections, a single &, groups, subshells and comments.
    ("git status >> out", None),
    ("git status 2>&1", None),
    ("cat < in", None),
    ("cat <<EOF", None),
    ("npm start &", None),
    ("npm start & git status", None),
    ("git status |& head", None),
    ("(cd x && make)", None),
    ("{ git status; }", None),
    ("f() { rm x; }", None),
    ("git status # and more", None),
    ("ls *(e:'rm x':)", None),
    ("a ;; b", None),
    ("a ;& b", None),
    # A first word that holds what the shell reads.
    ("x=1", None),
    ("git=1 status", None),
    ("$EDITOR file", None),
    ("'git' status", None),
    ('"git" status', None),
    ("\\git status", None),
    ("g*t status", None),
    ("~/bin/tool", None),
    ("[ -f x ]", None),
    ("!git status", None),
    ("%1", None),
    # The shell's own words.
    ("if true; then rm x; fi", None),
    ("for f in *; do rm $f; done", None),
    ("while true; do x; done", None),
    ("time git status", None),
    ("git status && exec rm x", None),
    ("git status | xargs rm", None),
    # Empty commands the shell refuses, a quote left open, a continuation.
    ("; git status", None),
    ("git status &&", None),
    ("git status |", None),
    ("git status &&\nnpm test", None),
    ("git status\n;npm test", None),
    ("   ", None),
    ("\n", None),
    ('git commit -m "a', None),
    ("git commit -m \\\nx", None),
    ('git commit -m "a\\\nb"', None),
    # Characters it does not read.
    ("git status\r", None),
    ("git\x00status", None),
    ("git status\x1b[0m", None),
    ("git \ud800", None),
    ("git status", None),
    ("ｇit status", None),
    # Not a line.
    (None, None),
    (["git", "status"], None),
]


@pytest.mark.parametrize("line, families", RULED,
                         ids=[repr(line) for line, _ in RULED])
def test_the_ruled_lines_read_as_ruled(line, families):
    assert families_of(line) == families


@pytest.mark.parametrize("line, families", MORE,
                         ids=[repr(line) for line, _ in MORE])
def test_each_line_reads_with_its_families_or_none(line, families):
    assert families_of(line) == families


@pytest.mark.parametrize("program", sorted(NO_FAMILY - {".", "-"}))
def test_a_program_that_runs_another_belongs_to_no_family(program):
    assert families_of(f"{program} rm x") is None
    assert families_of(f"git status && {program} rm x") is None


def test_the_table_holds_the_runners_ruled_out():
    assert {"sudo", "doas", "env", "command", "exec", "eval", "xargs",
            "nohup", "time", "timeout", "nice", "watch", "source", ".",
            "sh", "bash", "zsh", "dash", "ksh", "fish"} <= NO_FAMILY


def test_a_dot_that_sources_belongs_to_no_family():
    assert families_of(". ./env.sh") is None
    assert families_of("git status; . x") is None


# Builtins that change the shell's state, and programs that run others.

STATE = ["export", "typeset", "declare", "local", "readonly", "integer",
         "float", "set", "setopt", "unsetopt", "emulate", "shopt", "alias",
         "unalias", "hash", "rehash", "enable", "disable", "zmodload",
         "autoload", "functions", "unfunction", "unset", "let", "read",
         "mapfile", "readarray", "trap", "sched", "coproc"]

FOLLOWS = ["repeat", "arch", "xcrun", "sandbox-exec", "taskpolicy",
           "setpriv", "unshare", "chrt", "taskset", "sg", "npx", "uvx",
           "caffeinate", "ionice", "chroot", "runuser", "script"]


@pytest.mark.parametrize("builtin", STATE)
def test_a_builtin_that_changes_the_shells_state_belongs_to_no_family(
        builtin):
    assert builtin in NO_FAMILY
    assert families_of(f"{builtin} X=1 && git status") is None
    assert families_of(f"git status; {builtin} x") is None


@pytest.mark.parametrize("program", FOLLOWS)
def test_a_program_that_only_runs_what_follows_belongs_to_no_family(
        program):
    assert program in NO_FAMILY
    assert families_of(f"{program} git status") is None


@pytest.mark.parametrize("line, families", [
    ("cd src && git status", ("cd", "git")),
    ("pushd src; npm test; popd", ("pushd", "npm", "popd")),
    ("git -c core.pager=cat log", ("git",)),
    ("find . -name x -exec rm {} \\;", ("find",)),
])
def test_what_runs_others_by_its_own_arguments_stays_a_family(line,
                                                              families):
    assert families_of(line) == families


@pytest.mark.parametrize("line, families", [
    ("/usr/bin/git status", ("/usr/bin/git",)),
    ("/opt/homebrew/bin/rg x", ("/opt/homebrew/bin/rg",)),
    ("./run.sh", None),
    ("bin/run", None),
    ("../../bin/rm -r x", None),
    ("tools/./x", None),
    ("/usr/./bin/git status", None),
    ("/usr/../bin/git status", None),
    ("/usr/bin/./git", None),
    ("//usr/bin/git status", None),
    ("/usr//bin/git status", None),
    ("/usr/bin/ status", None),
    ("/ x", None),
    ("git status && ./run.sh", None),
])
def test_a_program_is_a_bare_name_or_an_absolute_path_with_no_dots(
        line, families):
    assert families_of(line) == families


@pytest.mark.parametrize("line", [
    "/usr/bin/env rm -r x", "/bin/bash -c 'rm x'", "/usr/bin/sudo rm x",
    "/usr/bin/xargs rm", "/bin/export X=1",
])
def test_a_path_to_a_program_of_the_table_belongs_to_no_family(line):
    assert families_of(line) is None


@pytest.mark.parametrize("line", [
    "Env rm -r x", "SUDO rm x", "Bash -c x", "/usr/bin/Env rm x",
    "EXPORT X=1", "Npx rimraf x",
])
def test_a_program_of_the_table_in_another_case_belongs_to_no_family(line):
    assert families_of(line) is None
