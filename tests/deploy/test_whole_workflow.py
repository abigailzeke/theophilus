"""The workflow that runs the whole of the tests on GitHub: that a set that
fails, or is cut off, fails its job, with its own count and its exit code
kept and what failed said first; and that no set of tests/ is left out of
it. Its two scripts are run here as a job runs them, on commands made up for
the test."""

import os
import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
GITHUB = REPO / ".github"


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


def test_a_job_that_ran_no_set_fails(job, tmp_path):
    (tmp_path / "results").mkdir()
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


def test_every_set_of_tests_is_run():
    workflow = (GITHUB / "workflows" / "whole.yml").read_text()
    named = re.search(r"^ +sets: \[(.+)\]$", workflow, re.MULTILINE)[1]
    sets = {folder.name for folder in (REPO / "tests").iterdir()
            if folder.is_dir() and any(folder.glob("test_*.py"))}
    assert set(re.split(r",? ", named)) == sets
