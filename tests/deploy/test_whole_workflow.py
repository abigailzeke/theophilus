"""The workflow that runs the whole of the tests on GitHub: that a set that
fails, or is cut off, fails its job, with its own count and its exit code
kept and what failed said first; that a commit that is green already is not
run again; that a push to main starts it, with no job and no step turned off
and no failure let pass; and that no test, no Python and no drive is left out
of it. Its scripts are run here as a job runs them, on commands made up for
the test."""

import json
import os
import re
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
GITHUB = REPO / ".github"
WORKFLOW = (GITHUB / "workflows" / "whole.yml").read_text()
SCRIPTS = json.loads((REPO / "web" / "package.json").read_text())["scripts"]


@pytest.fixture
def job(tmp_path):
    """Runs a script of the workflow's, in a job of the test's own."""
    environ = {**os.environ, "JOB": "a job",
               "RESULTS": str(tmp_path / "results"),
               "GITHUB_STEP_SUMMARY": str(tmp_path / "summary.md")}

    def run(script, *arguments):
        return subprocess.run([str(GITHUB / script), *arguments],
                              env=environ, capture_output=True, text=True)
    return run


def ran(job, name, says, code=0):
    done = job("set.sh", name, "sh", "-c", 'printf "%s\n" "$0"; exit "$1"',
               says, str(code))
    assert done.returncode == 0, done.stderr


def test_a_job_whose_every_set_ended_with_0_passes(job, tmp_path):
    ran(job, "theophilus", "7 passed, 1 skipped in 0.12s")
    assert job("verdict.sh").returncode == 0
    assert "| theophilus | 7 passed, 1 skipped in 0.12s | 0 |" in \
        (tmp_path / "summary.md").read_text()


def test_a_set_that_failed_fails_its_job_and_keeps_its_log(job, tmp_path):
    ran(job, "theophilus", "2 failed, 5 passed in 0.12s", code=1)
    ran(job, "evals", "3 passed in 0.12s")
    done = job("verdict.sh")
    assert done.returncode == 1
    assert "| theophilus | 2 failed, 5 passed in 0.12s | 1 |" in \
        (tmp_path / "summary.md").read_text()
    results = tmp_path / "results"
    assert (results / "theophilus.exit").read_text() == "1\n"
    assert (results / "theophilus.log").read_text() == \
        "2 failed, 5 passed in 0.12s\n"


def test_a_job_that_ran_no_set_fails(job):
    # As where an install failed: set.sh, which makes the folder, never ran.
    done = job("verdict.sh")
    assert done.returncode == 1
    assert "::error::no set ran" in done.stdout


def test_a_set_that_was_cut_off_is_named_and_fails_its_job(job, tmp_path):
    ran(job, "evals", "3 passed in 0.12s")
    # What set.sh leaves of a set that it does not see the end of.
    (tmp_path / "results" / "theophilus.log").write_text("....\n")
    done = job("verdict.sh")
    assert done.returncode == 1
    assert "| theophilus |  | cut off |  |" in \
        (tmp_path / "summary.md").read_text()
    assert "::error::theophilus was cut off before its end" in done.stdout


@pytest.mark.parametrize("says", [
    "FAILED tests/evals/test_a.py::test_b - assert 1 == 2",
    "ERROR tests/evals/test_a.py::test_b - OSError: no such file",
    "FAIL: phone, light: the ring is seen (1.20)",
    "AssertionError [ERR_ASSERTION]: a name stands whole",
    " FAIL  tests/unit/a.test.ts > a name > stands whole",
    "src/App.vue(3,7): error TS2322: Type 'string' is not a number.",
    "error during build:",
], ids=["pytest, a test", "pytest, an error", "a drive, a check",
        "a drive that stopped", "vitest", "the type check", "the build"])
def test_what_failed_is_said_before_the_end_of_any_log(job, says):
    # More lines after it than the end of a log is printed by.
    after = "\n".join(f"passed: {number}" for number in range(100))
    ran(job, "a-set", f"{says}\n{after}", code=1)
    ran(job, "b-set", "FAIL: the last\n1 failed", code=1)
    lines = job("verdict.sh").stdout.splitlines()
    ends = lines.index("::group::The end of a-set.log")
    assert lines[ends - 4:ends] == ["::error::a-set failed", says,
                                    "::error::b-set failed", "FAIL: the last"]


def test_the_pictures_of_a_set_are_kept_where_it_failed_alone(job, tmp_path):
    for name, code in (("green", 0), ("red", 1)):
        job("set.sh", name, "sh", "-c", 'touch "$E2E_SHOTS/a.png"; exit "$0"',
            str(code))
    pictures = tmp_path / "results" / "pictures"
    assert [str(path.relative_to(pictures))
            for path in pictures.rglob("*.png")] == ["red/a.png"]


@pytest.mark.parametrize("says, count", [
    ("      Tests  1 failed | 6 passed (7)", "1 failed | 6 passed (7)"),
    ("10 of 10 passed", "10 of 10 passed"),
    ("pass: a tab opened\nall passed", "all passed"),
    ("passed: phone-light\npassed: phone-dark", "2 passed"),
    ("skipped: a glass: no GPU\nxfailed: a word: faint\n1 passed, 0 failed",
     "1 passed, 0 failed, 1 skipped, 1 xfailed"),
    ("built in 400ms", ""),
], ids=["vitest", "a drive, of so many", "a drive, all", "a drive, by its "
        "lines", "a drive, some skipped and some expected", "no count"])
def test_the_count_is_the_set_s_own(job, tmp_path, says, count):
    ran(job, "a-set", says)
    assert (tmp_path / "results" / "a-set.count").read_text() == f"{count}\n"


@pytest.fixture
def asked(tmp_path):
    """Runs the step that asks whether the commit is green already, as the
    workflow has it, against a gh of the test's own: gives how it ended, what
    gh was asked, and the step's output."""
    step = textwrap.dedent(re.search(
        r"- id: asked\n.*?run: \|\n(.*?)\n\n", WORKFLOW, re.DOTALL)[1])
    gh = tmp_path / "bin" / "gh"
    gh.parent.mkdir()
    gh.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$ASKED"\n'
                  'printf "%s" "$FOUND"\nexit "$CODE"\n')
    gh.chmod(0o755)

    def run(found="", code=0):
        output = tmp_path / "output"
        output.write_text("")
        done = subprocess.run(
            ["bash", "-e", "-c", step], capture_output=True, text=True, env={
                **os.environ, "PATH": f"{gh.parent}:{os.environ['PATH']}",
                "ASKED": str(tmp_path / "asked"), "FOUND": found,
                "CODE": str(code), "GITHUB_OUTPUT": str(output),
                "GITHUB_STEP_SUMMARY": str(tmp_path / "summary.md"),
                "GITHUB_REPOSITORY": "ana/boat", "GITHUB_SHA": "abc123"})
        return done, (tmp_path / "asked").read_text(), output.read_text()
    return run


def test_a_commit_that_is_green_already_names_its_run_and_says_so(
        asked, tmp_path):
    done, query, output = asked(found="https://github.example/runs/7")
    assert done.returncode == 0
    assert "repos/ana/boat/actions/workflows/whole.yml/runs" \
        "?head_sha=abc123&status=success" in query
    assert output == "run=https://github.example/runs/7\n"
    assert "https://github.example/runs/7" in \
        (tmp_path / "summary.md").read_text()


def test_a_commit_that_is_not_green_is_run(asked):
    done, _, output = asked()
    assert done.returncode == 0 and output == "run=\n"


def test_a_question_that_github_does_not_answer_fails_the_run(asked):
    done, _, output = asked(code=1)
    assert done.returncode != 0 and output == ""


def job_of(name):
    """The text of one job of the workflow."""
    return re.search(rf"^  {name}:\n(.*?)(?=^  \S|\Z)", WORKFLOW,
                     re.MULTILINE | re.DOTALL)[1]


# The first job asks whether the commit is green already, and the others test.
ASKING, *TESTING = re.findall(
    r"^  ([\w-]+):$", WORKFLOW.partition("\njobs:\n")[2], re.MULTILINE)


def test_a_push_to_main_starts_it_whatever_the_push_changes():
    assert ("\non:\n  push:\n    branches: [main, '**-main']\n"
            "  workflow_dispatch:\n\n") in WORKFLOW


def test_a_job_is_turned_off_by_a_commit_that_is_green_already_alone():
    def conditions(name):
        return re.findall(r"\bif:\s*(.+)", job_of(name))

    assert conditions(ASKING) == ["github.event_name == 'push'"]
    for name in TESTING:
        of_the_job, *of_its_steps = conditions(name)
        assert of_the_job == "needs.green.outputs.run == ''"
        assert set(of_its_steps) <= {"always()"}


def test_no_failure_is_let_pass():
    assert "continue-on-error" not in WORKFLOW
    # What fails a job is its verdict, since set.sh ends with 0.
    assert "        run: .github/verdict.sh\n" in WORKFLOW
    for name in TESTING:
        assert re.search(r"^      - [&*]verdict$", job_of(name), re.MULTILINE)


def test_no_job_is_left_out_of_a_matrix():
    assert "exclude" not in WORKFLOW


def holding(pattern, files):
    """Those of these files of the repository that hold a line of this
    pattern, whatever they are named and however deep they lie."""
    return set(subprocess.run(
        ["git", "grep", "--untracked", "-lE", pattern, "--", files],
        cwd=REPO, check=True, capture_output=True, text=True
    ).stdout.splitlines())


def test_every_python_test_is_found_by_a_set_that_is_run():
    python = job_of("python")
    sets = re.search(r"^ +sets: \[(.+)\]$", python, re.MULTILINE)[1]
    # A step that runs tests is held whole, here and below, so that a line of
    # it that is turned off is seen.
    assert """
      - name: The sets
        run: |
          for set in ${{ matrix.sets }}; do
            .github/set.sh "$set" python -m pytest -p no:cacheprovider -q -ra "tests/$set"
          done
      - &verdict
""" in python
    command = re.search(r'set\.sh "\$set" python (.+)$', python,
                        re.MULTILINE)[1]
    # The command is run here with one of the test's own, which would hide it.
    assert "PYTEST_ADDOPTS" not in WORKFLOW
    found = set()
    for name in re.split(r",? ", sets):
        # The job's own command, told to say what it would run and run none.
        done = subprocess.run(
            ["bash", "-c", f'"{sys.executable}" {command}'], cwd=REPO,
            capture_output=True, text=True, env={
                **os.environ, "set": name,
                "PYTEST_ADDOPTS": "--collect-only --rootdir=. --color=no"})
        assert done.returncode == 0, done.stdout + done.stderr
        # Where it is told to leave some of them out it says "5/7 tests".
        assert re.search(r"^\d+ tests? collected", done.stdout, re.MULTILINE)
        found |= set(re.findall(r"^(tests/.+?\.py)::", done.stdout,
                                re.MULTILINE))
    assert holding("^ *(async )?def test", "*.py") - found == set()


def test_the_packages_are_those_that_an_install_takes_each_by_its_hash():
    """And so are those that the tests alone need, which are a list too, and
    the folder of wheels that this folder's own tests use. The project itself
    is then installed with nothing fetched."""
    assert """
      - &packages
        name: The project's packages
        run: |
          pip install --quiet --require-hashes --only-binary :all: -r deploy/requirements.txt -r deploy/build-requirements.txt -r deploy/test-requirements.txt
          pip install --quiet --no-index --no-build-isolation --check-build-dependencies '.[dev]'
""" in job_of("python")
    assert """
      - name: zsh, and the wheels for an offline pip
        run: |
          sudo apt-get update --quiet
          sudo apt-get install --quiet --yes zsh
          pip download --quiet --require-hashes --only-binary :all: --dest "$RUNNER_TEMP/wheelhouse" -r deploy/requirements.txt -r deploy/build-requirements.txt
          echo "THEOPHILUS_WHEELHOUSE=$RUNNER_TEMP/wheelhouse" >> "$GITHUB_ENV"
      - name: The sets
""" in job_of("python")
    assert "\n      - *packages\n" in job_of("drives")
    # No other line of the workflow has pip fetch anything.
    assert len(re.findall(r"\bpip\S* (?:install|download|wheel) ",
                          WORKFLOW)) == 3


def test_every_unit_test_is_found_by_vitest():
    web = REPO / "web"
    settings = (web / "vite.config.ts").read_text()
    assert "exclude" not in settings
    include = re.search(r"include: \['(.+)'\]", settings)[1]
    found = {str(path.relative_to(REPO)) for path in web.glob(include)}
    # What takes `it` or `test` from Vitest holds a test.
    assert holding(r"^import \{(.*,)? (it|test)[ ,].*\} from 'vitest'",
                   "web") - found == set()


def test_the_newest_python_is_always_run_and_the_oldest_where_it_is_free():
    oldest = re.search(r'^requires-python = ">=([\d.]+)"$',
                       (REPO / "pyproject.toml").read_text(),
                       re.MULTILINE)[1]
    assert ("python: ${{ fromJSON((!github.event.repository.private || "
            "github.event_name == 'workflow_dispatch') && "
            f"""'["{oldest}", "3.14"]' || '["3.14"]') }}}}\n""") in \
        job_of("python")


def test_the_type_check_the_unit_tests_and_the_build_are_run():
    assert """
      - name: The sets
        working-directory: web
        run: |
          ../.github/set.sh typecheck npm run typecheck
          ../.github/set.sh unit npm test
          ../.github/set.sh build npm run build
      - *verdict
""" in job_of("web")
    # The types of the App, and those of the kit.
    assert SCRIPTS["typecheck"] == \
        "vue-tsc --noEmit && vue-tsc --noEmit -p kit/tsconfig.json"
    assert SCRIPTS["test"] == "vitest run"
    assert SCRIPTS["build"] == "vite build"


def test_every_part_of_the_drives_is_run():
    drives = job_of("drives")
    parts = re.search(r"^ +part: \[(.+)\]$", drives, re.MULTILINE)[1]
    numbers = [int(part) for part in parts.split(", ")]
    assert numbers == list(range(1, len(numbers) + 1))
    assert r"""
      - name: The drives
        working-directory: web
        run: |
          steps=$(node e2e/part.mjs ${{ matrix.part }} ${{ strategy.job-total }})
          while IFS=$'\t' read -r name command; do
            ../.github/set.sh "$name" npx --no-install -c "$command"
          done <<< "$steps"
      - *verdict
""" in drives


# The files of web/e2e that are run by themselves and are no drive: the
# captures of `npm run look`, and what shares the drives out.
NO_DRIVE = {"look.mjs", "part.mjs"}


def test_every_file_of_the_drives_is_in_the_chain_or_is_part_of_one():
    web = REPO / "web"
    drives = web / "e2e"
    files = set(drives.rglob("*.mjs"))
    run = {drives / name
           for name in re.findall(r"node e2e/([\w/-]+\.mjs)", SCRIPTS["e2e"])}
    imported = {(path.parent / name).resolve() for path in files
                for name in re.findall(
                    r"""['"](\.{1,2}/[\w/-]+\.mjs)['"]""", path.read_text())}
    # kit.mjs drives each page of the kit by the steps of the page's name.
    steps = {drives / "kit" / f"{page.stem}.mjs"
             for page in (web / "kit" / "pages").glob("*.vue")}
    assert {str(path.relative_to(drives))
            for path in files - run - imported - steps} == NO_DRIVE
