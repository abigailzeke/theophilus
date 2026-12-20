"""The App's dependencies, in web/node_modules, and its lockfile.

Before the App is built, npm ci installs the App's dependencies whenever
web/node_modules does not hold the ones web/package-lock.json lists: when it
is missing, when it holds those of an earlier lockfile, as in a copy
updated since npm last installed them, and when it holds no record of what
npm installed in it. When it already holds them, npm ci is not run, and
nothing is downloaded. The install reads npm's own record of what it
installed, web/node_modules/.package-lock.json, against the lockfile, and
says in a line which it found, and why; a dry run says the same line."""

import json
import os
from pathlib import Path

import pytest

import deployment
from mac_support import (
    LAUNCHER,
    DryRecorder,
    copy_repository,
    install,
    snapshot,
)

MISSING = ("web/node_modules is missing, so npm will install the App's "
           "dependencies.")
NO_RECORD = ("web/node_modules has no record of what npm installed in it, "
             "so npm will install the App's dependencies.")
OTHER = ("web/node_modules does not hold the App's dependencies as "
         "web/package-lock.json lists them, so npm will install them.")
HELD = ("web/node_modules already holds the App's dependencies as "
        "web/package-lock.json lists them, so npm will not install them "
        "again.")
LINES = (MISSING, NO_RECORD, OTHER, HELD)

# A lockfile of the App, in small: two packages, and three optional ones
# of a platform each, one for each kind of Mac and one for Linux, which npm
# installs only on its own platform.
ARM64 = "node_modules/@rolldown/binding-darwin-arm64"
INTEL = "node_modules/@rolldown/binding-darwin-x64"
LINUX = "node_modules/@rolldown/binding-linux-x64-gnu"
LOCKED = {
    "": {"name": "theophilus-app", "version": "0.1.5",
         "devDependencies": {"vite": "8.4.2", "reka-ui": "2.12.0"}},
    "node_modules/vite": {"version": "8.4.2", "integrity": "sha512-vite842",
                          "dev": True},
    "node_modules/reka-ui": {"version": "2.12.0",
                             "integrity": "sha512-reka2120"},
    ARM64: {"version": "1.0.0", "integrity": "sha512-darwin-arm64",
            "dev": True, "optional": True, "os": ["darwin"],
            "cpu": ["arm64"]},
    INTEL: {"version": "1.0.0", "integrity": "sha512-darwin-x64",
            "dev": True, "optional": True, "os": ["darwin"], "cpu": ["x64"]},
    LINUX: {"version": "1.0.0", "integrity": "sha512-linux", "dev": True,
            "optional": True, "os": ["linux"], "cpu": ["x64"]},
}
# What npm leaves out on each kind of Mac, by platform.machine()'s name.
LEFT_OUT = {"arm64": {INTEL, LINUX}, "x86_64": {ARM64, LINUX}}

# The lockfile of an earlier App: an earlier vite, no reka-ui, and a
# package the App no longer needs.
EARLIER = {
    "": {"name": "theophilus-app", "version": "0.1.0",
         "devDependencies": {"vite": "7.1.0"}},
    "node_modules/vite": {"version": "7.1.0", "integrity": "sha512-vite710",
                          "dev": True},
    "node_modules/esbuild": {"version": "0.25.0",
                             "integrity": "sha512-esbuild", "dev": True},
    "node_modules/@rolldown/binding-darwin-arm64": {
        "version": "1.0.0", "integrity": "sha512-darwin", "dev": True,
        "optional": True, "os": ["darwin"], "cpu": ["arm64"]},
}


def with_npm(home: Path) -> str:
    """A PATH on which npm is found."""
    npm = home / "node" / "bin" / "npm"
    npm.parent.mkdir(parents=True)
    npm.write_text("#!/bin/sh\nexit 99\n")
    npm.chmod(0o755)
    return f"{npm.parent}:{home / LAUNCHER.parent}:/usr/bin:/bin"


def lock(repo: Path, packages: dict) -> None:
    """Writes web/package-lock.json, listing packages."""
    (repo / "web" / "package-lock.json").write_text(json.dumps(
        {"name": "theophilus-app", "version": packages[""]["version"],
         "lockfileVersion": 3, "requires": True, "packages": packages},
        indent=2))


def installed(web: Path, packages: dict, record: str = "npm 11",
              machine: str = "arm64") -> None:
    """web/node_modules as npm leaves it once it has installed the packages
    a lockfile lists on the kind of Mac machine names: a folder for each,
    but those of other platforms, and npm's record of them. npm 11 lists
    those in its record as left out (ideallyInert), and npm 10 leaves them
    out of its record."""
    modules = web / "node_modules"
    modules.mkdir(exist_ok=True)
    recorded = {}
    for place, entry in packages.items():
        if not place:
            continue
        if place in LEFT_OUT[machine]:
            if record == "npm 11":
                recorded[place] = {**entry, "ideallyInert": True}
            continue
        (web / place).mkdir(parents=True, exist_ok=True)
        (web / place / "package.json").write_text("{}")
        recorded[place] = entry
    (modules / ".package-lock.json").write_text(json.dumps(
        {"name": "theophilus-app", "lockfileVersion": 3, "requires": True,
         "packages": recorded}, indent=2))


def to_build(tmp_path: Path) -> Path:
    """A copy of the repository whose App is to be built, with LOCKED as
    its lockfile."""
    repo = copy_repository(tmp_path, built=False)
    lock(repo, LOCKED)
    return repo


def updated(tmp_path: Path) -> Path:
    """A copy built from the earlier lockfile, then updated: its App's
    built files are older than its source, and web/node_modules holds the
    earlier lockfile's packages."""
    repo = copy_repository(tmp_path, built=True)
    page = repo / "src" / "theophilus" / "app_files" / "index.html"
    at = page.stat().st_mtime - 3600
    os.utime(page, (at, at))
    installed(repo / "web", EARLIER)
    lock(repo, LOCKED)
    return repo


def npm(rec) -> list[str]:
    return [kind for kind in rec.kinds() if kind.startswith("npm")]


def said_of_packages(rec) -> list[str]:
    return [line for line in rec.said if line in LINES]


def held_as_locked(web: Path) -> bool:
    """Whether npm's record in web/node_modules lists the lockfile's
    packages, as the fake npm ci writes it."""
    record = json.loads((web / "node_modules" /
                         ".package-lock.json").read_text())
    locked = json.loads((web / "package-lock.json").read_text())
    return record["packages"] == {place: entry for place, entry in
                                  locked["packages"].items() if place}


# Installed, and why.


def test_missing_packages_are_installed_before_the_app_is_built(
        home, tmp_path, recorder):
    repo = to_build(tmp_path)
    rec = recorder(path=with_npm(home))
    assert install(rec, repo) == 0, rec.warned
    assert said_of_packages(rec) == [MISSING]
    assert npm(rec) == ["npm ci", "npm run build"]
    command = next(command for command in rec.commands
                   if command.kind == "npm ci")
    assert command.cwd == str(repo / "web")
    assert held_as_locked(repo / "web")


def test_packages_of_an_earlier_lockfile_are_installed_on_an_update(
        home, tmp_path, recorder):
    repo = updated(tmp_path)
    rec = recorder(path=with_npm(home))
    assert install(rec, repo) == 0, rec.warned
    assert said_of_packages(rec) == [OTHER]
    assert npm(rec) == ["npm ci", "npm run build"]
    assert rec.kinds().index("npm run build") < rec.kinds().index("pip wheel")
    assert held_as_locked(repo / "web")


@pytest.mark.parametrize("record", ["npm 11", "npm 10"])
def test_packages_already_as_locked_are_not_installed_again(
        home, tmp_path, recorder, record):
    """An update with no change of packages runs no npm ci, so that it
    needs no network: with npm 11's record, which lists the package of
    another platform as left out, and with npm 10's, which leaves it out."""
    repo = to_build(tmp_path)
    installed(repo / "web", LOCKED, record)
    before = snapshot(repo / "web" / "node_modules")
    rec = recorder(path=with_npm(home))
    assert install(rec, repo) == 0, rec.warned
    assert said_of_packages(rec) == [HELD]
    assert npm(rec) == ["npm run build"]
    assert snapshot(repo / "web" / "node_modules") == before


@pytest.mark.parametrize("record", [None, "", "{\"packages\": [", "[]",
                                    "{\"lockfileVersion\": 3}"],
                         ids=["none", "empty", "cut short", "a list",
                              "no packages"])
def test_a_node_modules_with_no_record_of_its_own_is_installed(
        home, tmp_path, recorder, record):
    repo = to_build(tmp_path)
    web = repo / "web"
    installed(web, LOCKED)
    if record is None:
        (web / "node_modules" / ".package-lock.json").unlink()
    else:
        (web / "node_modules" / ".package-lock.json").write_text(record)
    rec = recorder(path=with_npm(home))
    assert install(rec, repo) == 0, rec.warned
    assert said_of_packages(rec) == [NO_RECORD]
    assert npm(rec) == ["npm ci", "npm run build"]
    assert held_as_locked(web)


def other_version(web: Path) -> None:
    record = web / "node_modules" / ".package-lock.json"
    content = json.loads(record.read_text())
    content["packages"]["node_modules/vite"]["version"] = "8.4.1"
    record.write_text(json.dumps(content))


def other_integrity(web: Path) -> None:
    record = web / "node_modules" / ".package-lock.json"
    content = json.loads(record.read_text())
    content["packages"]["node_modules/vite"]["integrity"] = "sha512-other"
    record.write_text(json.dumps(content))


def one_more(web: Path) -> None:
    record = web / "node_modules" / ".package-lock.json"
    content = json.loads(record.read_text())
    content["packages"]["node_modules/esbuild"] = {"version": "0.25.0"}
    (web / "node_modules" / "esbuild").mkdir()
    record.write_text(json.dumps(content))


def one_fewer(web: Path) -> None:
    record = web / "node_modules" / ".package-lock.json"
    content = json.loads(record.read_text())
    del content["packages"]["node_modules/reka-ui"]
    record.write_text(json.dumps(content))


def folder_gone(web: Path) -> None:
    (web / "node_modules" / "reka-ui" / "package.json").unlink()
    (web / "node_modules" / "reka-ui").rmdir()


def binding_never_installed(web: Path) -> None:
    """The record and the folders of a lockfile that did not yet list this
    Mac's optional binding, which a later lockfile lists with nothing else
    changed."""
    record = web / "node_modules" / ".package-lock.json"
    content = json.loads(record.read_text())
    del content["packages"][ARM64]
    record.write_text(json.dumps(content))
    (web / ARM64 / "package.json").unlink()
    (web / ARM64).rmdir()


@pytest.mark.parametrize("change", [other_version, other_integrity, one_more,
                                    one_fewer, folder_gone,
                                    binding_never_installed],
                         ids=["another version", "another integrity",
                              "a package the lockfile does not list",
                              "a package the record does not hold",
                              "a package's folder gone",
                              "this Mac's optional package never installed"])
def test_packages_that_are_not_as_locked_are_installed(
        home, tmp_path, recorder, change):
    repo = to_build(tmp_path)
    installed(repo / "web", LOCKED)
    change(repo / "web")
    rec = recorder(path=with_npm(home))
    assert install(rec, repo) == 0, rec.warned
    assert said_of_packages(rec) == [OTHER]
    assert npm(rec) == ["npm ci", "npm run build"]


# The other kind of Mac.


@pytest.mark.parametrize("record", ["npm 11", "npm 10"])
@pytest.mark.parametrize("wrote, reads, held", [
    ("x86_64", "arm64", False), ("arm64", "x86_64", False),
    ("x86_64", "x86_64", True), ("arm64", "arm64", True)],
    ids=["an Intel Mac's, on Apple silicon",
         "Apple silicon's, on an Intel Mac",
         "an Intel Mac's, on it", "Apple silicon's, on it"])
def test_packages_installed_on_the_other_kind_of_mac_are_installed_again(
        home, tmp_path, recorder, record, wrote, reads, held):
    """npm leaves out the packages of another processor on the Mac that
    runs it: npm 11 marks them left out in its record, and npm 10 leaves
    them out of it. A web/node_modules carried to the other kind of Mac,
    as Migration Assistant carries a copy of the repository, lacks the
    packages that Mac needs, and is installed again."""
    repo = to_build(tmp_path)
    installed(repo / "web", LOCKED, record, wrote)
    rec = recorder(path=with_npm(home), machine=reads)
    assert install(rec, repo) == 0, rec.warned
    if held:
        assert said_of_packages(rec) == [HELD]
        assert npm(rec) == ["npm run build"]
    else:
        assert said_of_packages(rec) == [OTHER]
        assert npm(rec) == ["npm ci", "npm run build"]


@pytest.mark.parametrize("entry, arm64, intel", [
    ({"os": ["darwin"], "cpu": ["arm64"]}, True, False),
    ({"os": ["darwin"], "cpu": ["x64"]}, False, True),
    ({"os": ["darwin"]}, True, True),
    ({"os": ["linux"], "cpu": ["x64"]}, False, False),
    ({"os": ["win32"], "cpu": ["arm64"]}, False, False),
    ({"cpu": ["wasm32"]}, False, False),
    ({"cpu": ["arm64", "x64"]}, True, True),
    ({"os": ["!win32"]}, True, True),
    ({"os": ["!darwin"]}, False, False),
    ({"os": ["!win32", "!linux"], "cpu": ["!arm64"]}, False, True),
    ({"os": ["darwin", "!darwin"]}, False, False),
    ({"os": "darwin", "cpu": "arm64"}, True, False),
    ({"os": ["any"], "cpu": ["any"]}, True, True),
    ({"os": [], "cpu": []}, True, True),
    ({"version": "1.0.0", "optional": True}, False, False),
], ids=["darwin arm64", "darwin x64", "darwin, any processor",
        "linux x64", "win32 arm64", "wasm32", "arm64 or x64",
        "not win32", "not darwin", "not win32 nor linux, not arm64",
        "darwin and not darwin", "a name, not a list", "any", "empty lists",
        "names neither"])
def test_a_package_is_for_this_mac_as_npm_reads_its_os_and_cpu(
        entry, arm64, intel):
    assert deployment.for_this_mac(entry, "arm64") is arm64
    assert deployment.for_this_mac(entry, "x86_64") is intel


def test_once_installed_the_packages_are_not_installed_again(
        home, tmp_path, recorder):
    repo = updated(tmp_path)
    path = with_npm(home)
    assert install(recorder(path=path), repo) == 0
    page = repo / "src" / "theophilus" / "app_files" / "index.html"
    at = page.stat().st_mtime - 3600
    os.utime(page, (at, at))
    rec = recorder(path=path, signed_in=True)
    assert install(rec, repo) == 0, rec.warned
    assert said_of_packages(rec) == [HELD]
    assert npm(rec) == ["npm run build"]


def test_an_app_already_built_reads_no_packages(home, tmp_path, recorder):
    repo = copy_repository(tmp_path, built=True)
    for name in ("package.json", "package-lock.json"):
        path = repo / "web" / name
        at = path.stat().st_mtime - 3600
        os.utime(path, (at, at))
    rec = recorder(path=with_npm(home))
    assert install(rec, repo) == 0, rec.warned
    assert said_of_packages(rec) == []
    assert npm(rec) == []


# The dry run.


def missing(tmp_path):
    return to_build(tmp_path)


def no_record(tmp_path):
    repo = to_build(tmp_path)
    installed(repo / "web", LOCKED)
    (repo / "web" / "node_modules" / ".package-lock.json").unlink()
    return repo


def held(tmp_path):
    repo = to_build(tmp_path)
    installed(repo / "web", LOCKED)
    return repo


@pytest.mark.parametrize("state, line, ci", [
    (missing, MISSING, True), (updated, OTHER, True),
    (no_record, NO_RECORD, True), (held, HELD, False)],
    ids=["missing", "an earlier lockfile's", "no record", "as locked"])
def test_a_dry_run_says_whether_the_packages_are_installed_and_why(
        home, tmp_path, state, line, ci):
    repo = state(tmp_path)
    rec = DryRecorder(home, path=with_npm(home))
    before = snapshot(repo)
    assert install(rec, repo, "--dry-run") == 0, rec.warned
    assert snapshot(repo) == before
    assert all(command.probe for command in rec.commands)
    assert said_of_packages(rec) == [line]
    shown = [said for said in rec.said if said.startswith(
        f"  $ (in {repo / 'web'}) ") and "~/node/bin/npm " in said]
    assert [said.rsplit("~/node/bin/npm ", 1)[1] for said in shown] == \
        (["ci", "run build"] if ci else ["run build"])
    # The line is said by the checks, before the questions.
    assert rec.said.index(line) < next(
        index for index, said in enumerate(rec.said)
        if said.startswith("Where should your agent Workspace be"))


# What stops it.


def stops(home, repo, rec) -> str:
    before = snapshot(home), snapshot(repo)
    assert install(rec, repo) == 1
    assert (snapshot(home), snapshot(repo)) == before
    assert rec.changes() == []
    assert len(rec.warned) == 1
    return rec.warned[0]


def test_a_missing_lockfile_stops_it(home, tmp_path, recorder):
    repo = to_build(tmp_path)
    (repo / "web" / "package-lock.json").unlink()
    assert stops(home, repo, recorder(path=with_npm(home))) == (
        "This copy of the repository has no web/package-lock.json that the "
        "install can read. Run the install from a full copy.")


def merge_left(text: str) -> str:
    """The lockfile as a merge that stopped on a conflict leaves it, with
    its markers in it."""
    lines = text.splitlines()
    at = next(number for number, line in enumerate(lines)
              if line.strip().startswith('"version": "8.4.2"'))
    return "\n".join(lines[:at] + [
        "<<<<<<< HEAD", lines[at], "=======",
        lines[at].replace("8.4.2", "8.4.3"), ">>>>>>> origin/v0.1.5"] +
        lines[at + 1:]) + "\n"


@pytest.mark.parametrize("change", [
    merge_left, lambda text: text[:len(text) // 2], lambda text: "{}",
    lambda text: "[]"],
    ids=["a merge's markers", "cut short", "no packages", "a list"])
def test_a_lockfile_that_cannot_be_read_stops_it(home, tmp_path, recorder,
                                                 change):
    repo = to_build(tmp_path)
    lockfile = repo / "web" / "package-lock.json"
    lockfile.write_text(change(lockfile.read_text()))
    assert stops(home, repo, recorder(path=with_npm(home))) == (
        "web/package-lock.json cannot be read as npm wrote it. Restore it "
        "from the repository, then run this again.")


def test_a_node_modules_that_is_a_link_and_not_as_locked_stops_it(
        home, tmp_path, recorder):
    """npm ci empties the folder web/node_modules links to, which is not
    the copy's own."""
    repo = to_build(tmp_path)
    shared = tmp_path / "shared"
    shared.mkdir()
    installed(shared, EARLIER)
    (repo / "web" / "node_modules").symlink_to(shared / "node_modules")
    before = snapshot(shared)
    assert stops(home, repo, recorder(path=with_npm(home))) == (
        "web/node_modules is a link to another folder, and does not hold the "
        "App's dependencies as web/package-lock.json lists them. Remove the "
        "link, then run this again.")
    assert snapshot(shared) == before


@pytest.mark.parametrize("record", [None, "{\"packages\": "],
                         ids=["none", "cut short"])
def test_a_node_modules_that_is_a_link_with_no_record_stops_it(
        home, tmp_path, recorder, record):
    """With no record to read, what the folder it links to holds is not
    known, and npm ci would empty it."""
    repo = to_build(tmp_path)
    shared = tmp_path / "shared"
    shared.mkdir()
    installed(shared, LOCKED)
    kept = shared / "node_modules" / ".package-lock.json"
    if record is None:
        kept.unlink()
    else:
        kept.write_text(record)
    (repo / "web" / "node_modules").symlink_to(shared / "node_modules")
    before = snapshot(shared)
    assert stops(home, repo, recorder(path=with_npm(home))) == (
        "web/node_modules is a link to another folder with no record of what "
        "npm installed in it. Remove the link, then run this again.")
    assert snapshot(shared) == before


def test_a_node_modules_that_is_a_link_and_as_locked_is_used_as_it_is(
        home, tmp_path, recorder):
    repo = to_build(tmp_path)
    shared = tmp_path / "shared"
    shared.mkdir()
    installed(shared, LOCKED)
    (repo / "web" / "node_modules").symlink_to(shared / "node_modules")
    rec = recorder(path=with_npm(home))
    assert install(rec, repo) == 0, rec.warned
    assert said_of_packages(rec) == [HELD]
    assert npm(rec) == ["npm run build"]
