"""The packages that are fetched, in three lists: those Theophilus and Hudson
run with; those that build the project's wheel and stay in neither install; and
those that the tests alone need, which no install takes. Each stands at one
version for each machine that an install accepts, the newest that has a wheel
for it, with the SHA-256 of its wheels. A list holds every package that
pyproject.toml asks for, and that these need, on each of these machines, and no
other. An install takes each of the first two by itself. The third is taken with
both, and holds what they lack. What each package needs, which versions there
are, and which wheel has which hash, is what PyPI said as the lists were made,
in recordings/packages.json. Nothing is fetched, and nothing is installed but
by the image's own commands, from the wheels that THEOPHILUS_WHEELHOUSE has."""

import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
from packaging.version import Version

import deployment
from mac_support import (
    REPO,
    WHEELHOUSE,
    install,
    locked,
    needs_wheelhouse,
    versions_for,
)

sys.path.insert(0, str(REPO / "deploy"))

import requirements  # noqa: E402
from requirements import MACHINES, needed  # noqa: E402

PYPROJECT = tomllib.loads((REPO / "pyproject.toml").read_text())
PROJECT = PYPROJECT["project"]
# The Dockerfile, each of its commands on one line.
DOCKERFILE = re.sub(r"\s*\\\n\s*", " ", (
    REPO / "deploy" / "docker" / "Dockerfile").read_text())
RECORD = json.loads((Path(__file__).parent / "recordings" /
                     "packages.json").read_text())

RUNNING, BUILDING, TESTING = (
    "requirements.txt", "build-requirements.txt", "test-requirements.txt")
ASKED = {RUNNING: PROJECT["dependencies"],
         BUILDING: PYPROJECT["build-system"]["requires"],
         TESTING: PROJECT["optional-dependencies"]["dev"]}
# The lists that each is installed with.
BESIDE = {RUNNING: (), BUILDING: (), TESTING: (RUNNING, BUILDING)}

each_list = pytest.mark.parametrize("name", ASKED)


def installed(name, machine):
    """The packages that a machine has once a list is installed as it is
    installed, each at its version."""
    return {package: version for each in (*BESIDE[name], name)
            for package, version in versions_for(
                locked(each), machine.markers).items()}


def has_wheel(machine, package):
    return any(map(machine.takes, RECORD[package]["wheels"]))


@each_list
def test_each_package_is_named_with_the_hashes_of_its_machines_wheels(name):
    listed = locked(name)
    names = [each.name for each, _ in listed]
    assert names and names == sorted(names)
    for each, hashes in listed:
        machines = [machine for machine in MACHINES if each.marker is None or
                    each.marker.evaluate(machine.markers)]
        wheels = RECORD[f"{each.name}{each.specifier}"]["wheels"]
        assert hashes == [
            f"sha256:{sha}" for wheel, sha in wheels.items()
            if any(machine.takes(wheel) for machine in machines)], each


@pytest.mark.parametrize("name, package", [
    (name, package) for name in ASKED
    for package in sorted({each.name for each, _ in locked(name)})])
def test_a_package_stands_at_the_newest_version_each_machine_has_a_wheel_for(
        name, package):
    """Of the versions that what asks for the package accepts."""
    for machine in MACHINES:
        versions = installed(name, machine)
        accepted = needed(ASKED[name], versions, machine, RECORD)[package]
        assert versions[package] == max(accepted.filter(
            each.partition("==")[2] for each in RECORD
            if each.startswith(f"{package}==") and has_wheel(machine, each)),
            key=Version), machine


@pytest.fixture
def recorded(monkeypatch):
    """What makes the lists, given what PyPI said in the place of PyPI, and of
    each package a version that is not released yet."""
    monkeypatch.setattr(requirements, "said_of", RECORD.__getitem__)
    monkeypatch.setattr(requirements, "versions_of", lambda package: [
        *(each.partition("==")[2] for each in RECORD
          if each.startswith(f"{package}==")), "9999.0rc1"])
    return requirements


@each_list
def test_a_list_is_as_it_is_made_again_from_what_pypi_said(name, recorded):
    listed = (REPO / "deploy" / name).read_text()
    assert recorded.made_again(listed).text == listed


def test_a_version_that_is_written_is_never_another_in_the_list(
        recorded, monkeypatch):
    with pytest.raises(ValueError, match="no wheel of mcp==99.0 for any"):
        recorded.made_again("mcp==99.0")
    monkeypatch.setattr(recorded, "versions_of", lambda package: ["1.0"])
    monkeypatch.setattr(recorded, "said_of", lambda package: {
        "needs": [], "wheels": {"mcp-1.0-py3-none-macosx_11_0_arm64.whl": ""}})
    with pytest.raises(ValueError, match="or before, for these: .*x86_64"):
        recorded.made_again("mcp==1.0")


@pytest.fixture
def lists(tmp_path, recorded, monkeypatch):
    """The three lists and the record in a folder of the test's own, which the
    script is given in the place of the repository's."""
    paths = {name: tmp_path / name for name in ASKED}
    for name, path in paths.items():
        path.write_bytes((REPO / "deploy" / name).read_bytes())
    monkeypatch.setattr(recorded, "LISTS", tuple(paths.values()))
    monkeypatch.setattr(recorded, "RECORD", tmp_path / "kept" / "record.json")
    return paths


def entry(package):
    """The lines of a list for a package that stands at one version."""
    return "".join(f"{each.name}{each.specifier} \\\n    " + " \\\n    ".join(
        f"--hash={sha}" for sha in hashes) + "\n"
        for name in ASKED for each, hashes in locked(name)
        if each.name == package)


@pytest.mark.parametrize("lacks, package", [
    (RUNNING, "idna"), (BUILDING, "pathspec"), (TESTING, "iniconfig")])
def test_a_package_that_is_needed_and_in_no_list_is_named_and_nothing_written(
        lists, recorded, lacks, package):
    before = lists[lacks].read_text()
    assert before.count(entry(package)) == 1
    lists[lacks].write_text(before.replace(entry(package), ""))
    written = {path: path.read_bytes() for path in lists.values()}
    with pytest.raises(ValueError, match=f"{package}.* is in no list"):
        recorded.main()
    assert {path: path.read_bytes() for path in lists.values()} == written
    assert not recorded.RECORD.exists()


@pytest.mark.parametrize("other, package", [
    (RUNNING, "idna"), (BUILDING, "packaging")])
def test_a_package_of_another_list_in_the_tests_is_named_and_nothing_written(
        lists, recorded, other, package):
    with lists[TESTING].open("a") as listed:
        listed.write(entry(package))
    written = {path: path.read_bytes() for path in lists.values()}
    with pytest.raises(ValueError, match=f"{package} is in {TESTING} and in "
                                         f"{other}"):
        recorded.main()
    assert {path: path.read_bytes() for path in lists.values()} == written
    assert not recorded.RECORD.exists()


def test_a_package_may_stand_in_both_lists_that_are_installed_by_themselves(
        lists, recorded):
    with lists[BUILDING].open("a") as listed:
        listed.write(entry("idna"))
    recorded.main()
    assert entry("idna") in lists[BUILDING].read_text()
    assert json.loads(recorded.RECORD.read_text()) == RECORD


def test_the_machines_are_those_that_an_install_accepts():
    assert deployment.NEEDED_PYTHON == (3, 11)
    assert PROJECT["requires-python"] == ">=3.11"
    pythons = {(3, minor) for minor in range(
        deployment.NEEDED_PYTHON[1], deployment.NEWEST_PYTHON[1] + 1)}
    [image] = re.findall(r"^ARG PYTHON_IMAGE=python:(\d+)\.(\d+)\.\d+-slim-"
                         r"trixie$", DOCKERFILE, re.M)
    assert tuple(map(int, image)) in pythons
    assert {(each.system, each.processor, each.python)
            for each in MACHINES} == {
        (system, processor, python) for python in pythons
        for system, processor in (
            ("darwin", "arm64"), ("darwin", "x86_64"),
            ("linux", "aarch64"), ("linux", "x86_64"))}


@each_list
def test_a_list_holds_what_is_asked_for_and_what_it_needs_and_no_other(name):
    listed, used = locked(name), set()
    for machine in MACHINES:
        versions = installed(name, machine)
        used |= {f"{each}=={versions[each]}"
                 for each in needed(ASKED[name], versions, machine, RECORD)}
    beside = {f"{each.name}{each.specifier}"
              for other in BESIDE[name] for each, _ in locked(other)}
    assert used - beside == {
        f"{each.name}{each.specifier}" for each, _ in listed}


def test_the_tests_list_names_no_package_of_the_lists_it_is_installed_with():
    names = {name: {each.name for each, _ in locked(name)} for name in ASKED}
    assert names[TESTING]
    assert names[TESTING].isdisjoint(names[RUNNING] | names[BUILDING])


def test_the_project_asks_for_one_version_of_each_package():
    assert set(PROJECT["dependencies"]) <= {
        str(each) for each, _ in locked(RUNNING)}


@each_list
def test_a_list_has_a_wheel_of_each_package_for_every_machine(name):
    for machine in MACHINES:
        versions = installed(name, machine)
        for each in needed(ASKED[name], versions, machine, RECORD):
            assert has_wheel(machine, f"{each}=={versions[each]}"), (
                each, machine)


def test_the_record_is_of_the_three_lists_alone():
    assert {each.partition("==")[0] for each in RECORD} == {
        each.name for name in ASKED for each, _ in locked(name)}


def test_neither_install_takes_the_tests_list():
    assert RUNNING in DOCKERFILE and TESTING not in DOCKERFILE
    installer = Path(deployment.__file__).read_text()
    assert RUNNING in installer and TESTING not in installer


# What has pip install from a list, and from nothing else.
FROM_THE_LIST = "--require-hashes --only-binary :all:"


def test_the_image_builds_the_wheel_from_its_list_alone_in_a_stage_it_leaves():
    [stage] = re.findall(r"^FROM \$\{PYTHON_IMAGE\} AS wheel\n(.*?)^FROM",
                         DOCKERFILE, re.M | re.S)
    [install, wheel] = re.findall(r"^RUN pip (.*)", stage, re.M)
    assert install.startswith("install ") and FROM_THE_LIST in install
    assert install.endswith(f"-r {BUILDING}")
    assert wheel.startswith("wheel ")
    assert "--no-build-isolation" in wheel and "--no-deps" in wheel
    final = DOCKERFILE.split("\nFROM ${PYTHON_IMAGE}\n")[-1]
    assert re.findall(r"^COPY --from=wheel .*", final, re.M) == [
        "COPY --from=wheel /wheel /tmp/wheel"]
    assert BUILDING not in final


def test_the_image_installs_the_packages_from_the_list_alone():
    installs = re.findall(r"/opt/theophilus/bin/pip install (.*?)(?: &&|$)",
                          DOCKERFILE, re.M)
    assert len(installs) == 2
    assert FROM_THE_LIST in installs[0]
    assert installs[0].endswith("-r /tmp/requirements.txt")
    assert "--no-deps" in installs[1]
    assert installs[1].endswith("theophilus-*.whl")


def image_built(repo, root):
    """Runs what the image builds the wheel by and then the program, in a
    folder in the place of the image, until one of its commands fails, and
    gives that one, with what it said. The packages are the wheelhouse's."""
    commands = re.findall(
        r"^RUN ((?:pip|python -m venv|/opt/theophilus/bin/pip) .*)$",
        DOCKERFILE, re.M)
    assert len(commands) == 4
    subprocess.run([sys.executable, "-m", "venv", root / "python"],
                   check=True, timeout=60)
    # What the build copies to where they run.
    for name, to in ((BUILDING, repo), (RUNNING, root)):
        (to / name).write_bytes((repo / "deploy" / name).read_bytes())
    for command in commands:
        for there, here in ((" /tmp/", f" {root}/"),
                            (" /wheel", f" {root}/wheel"),
                            ("/opt/theophilus", f"{root}/program")):
            command = command.replace(there, here)
        done = subprocess.run(
            ["/bin/sh", "-c", command], cwd=repo, timeout=300, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env={
                "PATH": f"{root / 'python' / 'bin'}{os.pathsep}{os.defpath}",
                "HOME": str(root), "PIP_NO_INDEX": "1",
                "PIP_FIND_LINKS": WHEELHOUSE})
        if done.returncode != 0:
            return command, done.stdout
    return None, ""


@needs_wheelhouse
@pytest.mark.parametrize("asked, stops_at", [
    (None, None), ("requires = [", "pip wheel "),
    ("dependencies = [", "theophilus-*.whl")],
    ids=["all are listed", "one that builds", "one that it runs with"])
def test_a_package_asked_for_that_no_list_names_stops_the_images_build(
        repo, tmp_path, asked, stops_at):
    project = repo / "pyproject.toml"
    if asked is not None:
        text = project.read_text()
        assert text.count(f"\n{asked}") == 1
        project.write_text(text.replace(
            f"\n{asked}", f'\n{asked}"in-no-list", '))
    root = tmp_path / "image"
    root.mkdir()
    stopped, said = image_built(repo, root)
    if stops_at is None:
        assert stopped is None, said
    else:
        assert stopped is not None and stops_at in stopped
        assert "in-no-list" in said


def test_the_mac_builds_the_wheel_from_its_list_alone_outside_the_program(
        home, repo, recorder):
    rec = recorder()
    assert install(rec, repo) == 0, rec.warned
    [fetched] = [command for command in rec.commands
                 if command.kind == "pip install to build"]
    [built] = [command for command in rec.commands
               if command.kind == "pip wheel"]
    assert FROM_THE_LIST in " ".join(fetched.argv)
    assert fetched.argv[-2:] == ["-r", str(repo / "deploy" / BUILDING)]
    into = fetched.argv[fetched.argv.index("--target") + 1]
    assert "--no-build-isolation" in built.argv and \
        "--no-deps" in built.argv
    assert built.env["PYTHONPATH"] == into
    assert not Path(into).is_relative_to(home) and not Path(into).exists()


def test_the_mac_installs_the_packages_from_the_list_alone(repo, recorder):
    rec = recorder()
    assert install(rec, repo) == 0, rec.warned
    listed, program = [command.argv for command in rec.commands
                       if command.kind == "pip install"]
    assert FROM_THE_LIST in " ".join(listed)
    assert listed[-2:] == ["-r", str(repo / "deploy" / RUNNING)]
    assert "--no-deps" in program and program[-1].endswith(".whl")
