"""The packages both installs fetch, in two lists: those Theophilus and
Hudson run with, and those that build the project's wheel and stay in neither
install. Each is named at one version with the SHA-256 of its wheels. A list
holds every package that pyproject.toml asks for, and that these need, on each
machine that an install accepts, and no other. What each package needs, and
which wheel has which hash, is what PyPI said as the lists were made, in
recordings/packages.json. Nothing is fetched and nothing is installed."""

import json
import re
import sys
import tomllib
from pathlib import Path

import pytest
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

import deployment
from install import NEEDED
from mac_support import REPO, install

sys.path.insert(0, str(REPO / "deploy"))

from requirements import MACHINES  # noqa: E402

PYPROJECT = tomllib.loads((REPO / "pyproject.toml").read_text())
PROJECT = PYPROJECT["project"]
# The Dockerfile, each of its commands on one line.
DOCKERFILE = re.sub(r"\s*\\\n\s*", " ", (
    REPO / "deploy" / "docker" / "Dockerfile").read_text())
RECORD = json.loads((Path(__file__).parent / "recordings" /
                     "packages.json").read_text())

RUNNING, BUILDING = "requirements.txt", "build-requirements.txt"
ASKED = {RUNNING: PROJECT["dependencies"],
         BUILDING: PYPROJECT["build-system"]["requires"]}

each_list = pytest.mark.parametrize("name", ASKED)


def locked(name):
    """The packages of a list, each with its hashes."""
    listed = (REPO / "deploy" / name).read_text()
    return {re.match(r"[a-z0-9-]+==[0-9.]+(?= )", entry)[0]:
            re.findall(r"--hash=(\S+)", entry)
            for entry in re.sub(r"^#.*\n", "", listed, flags=re.M).replace(
                " \\\n", " ").splitlines()}


def needed(asked, listed, machine):
    """The packages of a list that a machine needs for what is asked of it,
    each by its name and version. Fails for one that the list lacks, or has at
    a version that what needs it refuses."""
    versions = dict(package.split("==") for package in listed)
    markers = {
        "sys_platform": machine.system, "platform_machine": machine.processor,
        "platform_system": machine.system.capitalize(), "os_name": "posix",
        "python_version": "{}.{}".format(*machine.python),
        "python_full_version": "{}.{}.0".format(*machine.python),
        "implementation_name": "cpython",
        "platform_python_implementation": "CPython"}
    met, waiting = set(), [(Requirement(each), "") for each in asked]
    while waiting:
        wants, extra = waiting.pop()
        if (wants, extra) in met or wants.marker and \
                not wants.marker.evaluate({**markers, "extra": extra}):
            continue
        met.add((wants, extra))
        name = canonicalize_name(wants.name)
        assert name in versions, f"{wants} is not in the list"
        assert wants.specifier.contains(versions[name]), wants
        waiting += [(Requirement(need), of) for of in ("", *wants.extras)
                    for need in RECORD[f"{name}=={versions[name]}"]["needs"]]
    return {f"{name}=={versions[name]}" for name in {
        canonicalize_name(wants.name) for wants, _ in met}}


@each_list
def test_each_package_is_named_at_one_version_with_its_wheels_hashes(name):
    listed = locked(name)
    names = [package.partition("==")[0] for package in listed]
    assert names and names == sorted(set(names))
    for package, hashes in listed.items():
        assert hashes == [f"sha256:{each}" for each in
                          RECORD[package]["wheels"].values()], package


def test_the_machines_are_those_that_an_install_accepts():
    assert deployment.NEEDED_PYTHON == NEEDED == (3, 11)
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
    listed = locked(name)
    assert set().union(*(needed(ASKED[name], listed, machine)
                         for machine in MACHINES)) == set(listed)


def test_the_project_asks_for_one_version_of_each_package():
    assert set(PROJECT["dependencies"]) <= set(locked(RUNNING))


@each_list
def test_a_list_has_a_wheel_of_each_package_for_every_machine(name):
    listed = locked(name)
    for machine in MACHINES:
        for package in needed(ASKED[name], listed, machine):
            assert any(map(machine.takes, RECORD[package]["wheels"])), (
                package, machine)


def test_the_record_is_of_the_two_lists_alone():
    assert set(RECORD) == {*locked(RUNNING), *locked(BUILDING)}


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
