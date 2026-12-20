"""The App's built files and the App's source.

A copy of the repository that is updated after its App was built holds built
files older than the App's source. The install then builds the App again, so
that the App installed is the one the copy holds, and never an earlier one."""

import os
from pathlib import Path

from mac_support import LAUNCHER, copy_repository, install, snapshot

ALREADY = "The App is already built in this copy."
CHANGED = "The App's source has changed since the App was built."
BUILDING = "Building the App with npm, which takes a minute."


def unchanged(home, repo, rec) -> str:
    """Runs the install, and gives its one line once it has stopped with
    nothing changed."""
    before = snapshot(home)
    assert install(rec, repo) == 1
    assert snapshot(home) == before
    assert rec.changes() == []
    assert len(rec.warned) == 1
    return rec.warned[0]


def with_npm(home: Path) -> str:
    """A PATH on which npm is found."""
    npm = home / "node" / "bin" / "npm"
    npm.parent.mkdir(parents=True)
    npm.write_text("#!/bin/sh\nexit 99\n")
    npm.chmod(0o755)
    return f"{npm.parent}:{home / LAUNCHER.parent}:/usr/bin:/bin"


def page_of(repo: Path) -> Path:
    return repo / "src" / "theophilus" / "app_files" / "index.html"


def changed(path: Path, seconds: float) -> None:
    """Sets the time path was last changed to seconds from now."""
    at = path.stat().st_mtime + seconds
    os.utime(path, (at, at))


def source(repo: Path, *parts: str) -> Path:
    """A file under web/, made with its folders."""
    path = repo.joinpath("web", *parts)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("export const W = {}\n")
    return path


def test_built_files_older_than_the_apps_source_are_built_again(
        home, tmp_path, recorder):
    repo = copy_repository(tmp_path, built=True)
    changed(page_of(repo), -3600)
    source(repo, "src", "lib", "words.ts")
    before = page_of(repo).stat().st_mtime
    rec = recorder(path=with_npm(home))
    assert install(rec, repo) == 0, rec.warned
    kinds = rec.kinds()
    assert "npm run build" in kinds
    assert kinds.index("npm run build") < kinds.index("pip wheel")
    assert ALREADY not in rec.said
    assert rec.said.index(CHANGED) < rec.said.index(BUILDING)
    assert page_of(repo).stat().st_mtime > before


def test_built_files_newer_than_the_apps_source_are_kept(
        home, tmp_path, recorder):
    repo = copy_repository(tmp_path, built=True)
    changed(source(repo, "src", "lib", "words.ts"), -3600)
    changed(repo / "web" / "package.json", -3600)
    changed(repo / "web" / "package-lock.json", -3600)
    rec = recorder(path=with_npm(home))
    assert install(rec, repo) == 0, rec.warned
    assert not [kind for kind in rec.kinds() if kind.startswith("npm")]
    assert ALREADY in rec.said
    assert CHANGED not in rec.said


def test_built_files_older_than_the_source_stop_it_where_npm_is_not_found(
        home, tmp_path, recorder):
    repo = copy_repository(tmp_path, built=True)
    changed(page_of(repo), -3600)
    source(repo, "src", "lib", "words.ts")
    assert unchanged(home, repo, recorder()) == (
        "The App's source has changed since the App was built, and npm was "
        "not found on your login shell's PATH. Install Node 20.19, or 22.12 "
        "or later, then run this again.")


def test_what_npm_and_a_build_leave_in_web_is_not_the_apps_source(
        home, tmp_path, recorder):
    repo = copy_repository(tmp_path, built=True)
    changed(repo / "web" / "package.json", -3600)
    changed(repo / "web" / "package-lock.json", -3600)
    changed(page_of(repo), -1800)
    source(repo, "node_modules", "vite", "index.js")
    source(repo, "dist", "index.html")
    rec = recorder(path=with_npm(home))
    assert install(rec, repo) == 0, rec.warned
    assert not [kind for kind in rec.kinds() if kind.startswith("npm")]
    assert ALREADY in rec.said


def test_a_copy_with_built_files_and_no_source_keeps_them(
        home, tmp_path, recorder):
    repo = copy_repository(tmp_path, built=True)
    (repo / "web" / "package.json").unlink()
    (repo / "web" / "package-lock.json").unlink()
    (repo / "web").rmdir()
    rec = recorder()
    assert install(rec, repo) == 0, rec.warned
    assert ALREADY in rec.said
