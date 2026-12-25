"""The workflow that runs the whole of the tests on GitHub: that a set that
fails fails its job, with its own count and its exit code kept, and that no
set of tests/ is left out of it. Its two scripts are run here as a job runs
them, on commands made up for the test."""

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
    done = job("set.sh", name, "sh", "-c", f"echo '{says}'; exit {code}")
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
    assert job("verdict.sh").returncode != 0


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
