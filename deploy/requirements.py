"""Makes the three lists of packages beside it again, requirements.txt,
build-requirements.txt and test-requirements.txt, from the versions that they
name:

  python deploy/requirements.py

A package stands at one version for each of MACHINES. That is the version
that is written, for every machine that has a wheel of it. For the others the
list names the package again, by a marker, at the newest version before it
that has a wheel for them, and says so. This asks PyPI for the wheels, and
writes the SHA-256 of each that one of those machines can take in the place of
those that were listed. No install runs it.

An install takes each of the first two by itself. The third is installed with
both, and holds what the tests need and the two lack. So a package that one of
the three needs is in one of them, and none of the third is in another. Where
that is not so, this says which package it is and writes nothing.

For another version, or another package, write name==version in its list, on
the first line of the package where it has more, and run this again. What PyPI
says of each package, with what the package needs, from its newest version to
the last that the list names, is kept in
tests/deploy/recordings/packages.json, by which
tests/deploy/test_requirements.py says, with no network, what a list lacks,
what it has too many of, and where PyPI had a newer version.

It needs `packaging`, which build-requirements.txt names."""

import json
import re
import sys
import urllib.request
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import cached_property
from itertools import combinations
from pathlib import Path

from packaging import tags
from packaging.markers import Marker
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "mac"))

from deployment import NEEDED_MACOS, NEEDED_PYTHON, NEWEST_PYTHON  # noqa: E402

# The last is the tests' own, which is installed with the others.
LISTS = (HERE / "requirements.txt", HERE / "build-requirements.txt",
         HERE / "test-requirements.txt")
RECORD = HERE.parent / "tests" / "deploy" / "recordings" / "packages.json"

# The C library of the image's Debian, trixie.
GLIBC = (2, 41)

# A package of a list, as it was written or as this made it: its first version,
# and any other that it stands at, each with the hashes under it.
HASHES = r"(?: \\\n +--hash=\S+)*"
PACKAGE = re.compile(r"^(?P<name>[a-z0-9-]+)==(?P<version>[0-9.]+)(?: ;.*?)?" +
                     HASHES + r"(?:(?:\n#.*)?\n(?P=name)==.*?" + HASHES +
                     ")*$", re.M)


@dataclass(frozen=True)
class Machine:
    """A machine that an install accepts, with the oldest system that it may
    have: system as sys.platform names it, and processor as
    platform.machine() does."""

    system: str
    processor: str
    python: tuple[int, int]

    @cached_property
    def tags(self) -> frozenset[tags.Tag]:
        """What the name of a wheel says of the machines that can take it,
        for this one."""
        if self.system == "darwin":
            platforms = list(tags.mac_platforms((NEEDED_MACOS, 0),
                                                self.processor))
        else:
            platforms = [f"manylinux_{GLIBC[0]}_{minor}_{self.processor}"
                         for minor in range(GLIBC[1], 4, -1)]
        abi = "cp{}{}".format(*self.python)
        return frozenset((*tags.cpython_tags(self.python, [abi], platforms),
                          *tags.compatible_tags(self.python, abi, platforms)))

    @cached_property
    def markers(self) -> dict[str, str]:
        """What a marker reads of this one."""
        return {
            "sys_platform": self.system, "platform_machine": self.processor,
            "platform_system": self.system.capitalize(), "os_name": "posix",
            "python_version": "{}.{}".format(*self.python),
            "python_full_version": "{}.{}.0".format(*self.python),
            "implementation_name": "cpython",
            "platform_python_implementation": "CPython"}

    def takes(self, wheel: str) -> bool:
        return not self.tags.isdisjoint(parse_wheel_filename(wheel)[3])


MACHINES = tuple(
    Machine(system, processor, (NEEDED_PYTHON[0], minor))
    for system, processor in (("darwin", "arm64"), ("darwin", "x86_64"),
                              ("linux", "aarch64"), ("linux", "x86_64"))
    for minor in range(NEEDED_PYTHON[1], NEWEST_PYTHON[1] + 1))

# What a marker of a list asks of a machine.
CONDITIONS = (
    *dict.fromkeys(f'{asked} == "{machine.markers[asked]}"'
                   for asked in ("sys_platform", "platform_machine")
                   for machine in MACHINES),
    *(f'python_version {side} "{NEEDED_PYTHON[0]}.{minor}"'
      for minor in range(NEEDED_PYTHON[1] + 1, NEWEST_PYTHON[1] + 1)
      for side in ("<", ">=")))


def marker_of(machines: set[Machine]) -> str:
    """The shortest marker that is true of these of MACHINES and of no other,
    its conditions joined by one word."""
    true_of = {each: {machine for machine in MACHINES
                      if Marker(each).evaluate(machine.markers)}
               for each in CONDITIONS}
    for count in range(1, len(CONDITIONS) + 1):
        for chosen in combinations(CONDITIONS, count):
            each_true_of = [true_of[each] for each in chosen]
            for word, joined in (("and", set.intersection),
                                 ("or", set.union)):
                if joined(*each_true_of) == machines:
                    return f" {word} ".join(chosen)
    raise ValueError(f"no marker of one word is true of these alone: "
                     f"{machines}")


def versions_of(name: str) -> list[str]:
    """The versions of a package that PyPI has."""
    with urllib.request.urlopen(urllib.request.Request(
            f"https://pypi.org/simple/{name}/",
            headers={"Accept": "application/vnd.pypi.simple.v1+json"}),
            timeout=60) as reply:
        return json.load(reply)["versions"]


def said_of(package: str) -> dict:
    """What PyPI says of a package at a version: what it needs, and the
    SHA-256 of each wheel that one of MACHINES can take, by its name, without
    those that were withdrawn."""
    name, _, version = package.partition("==")
    with urllib.request.urlopen(f"https://pypi.org/pypi/{name}/{version}/json",
                                timeout=60) as reply:
        said = json.load(reply)
    wheels = {file["filename"]: file["digests"]["sha256"]
              for file in said["urls"]
              if file["packagetype"] == "bdist_wheel" and not file["yanked"]}
    return {"needs": said["info"]["requires_dist"] or [],
            "wheels": {wheel: wheels[wheel] for wheel in sorted(wheels)
                       if any(machine.takes(wheel) for machine in MACHINES)}}


def standing(name: str, written: str
             ) -> tuple[dict[str, set[Machine]], dict[str, dict]]:
    """The versions that a package stands at, from the one that is written,
    each with the machines that it is for; and what PyPI says of each version
    from the newest to the last of these. One that comes before its release is
    none."""
    stands, said, waiting = {}, {}, set(MACHINES)
    released = [each for each in versions_of(name)
                if not Version(each).is_prerelease]
    for version in sorted(released, key=Version, reverse=True):
        package = f"{name}=={version}"
        said[package] = said_of(package)
        if Version(version) > Version(written):
            continue
        takers = {machine for machine in waiting
                  if any(map(machine.takes, said[package]["wheels"]))}
        if takers:
            stands[package] = takers
            waiting -= takers
        if not waiting:
            break
    if f"{name}=={written}" not in stands:
        raise ValueError(f"PyPI has no wheel of {name}=={written} for any "
                         "machine")
    if waiting:
        raise ValueError(f"PyPI has no wheel of {name}, at {written} or "
                         f"before, for these: {waiting}")
    return stands, said


def lines_of(stands: dict[str, set[Machine]], said: dict[str, dict]) -> str:
    """The lines of a list for a package, by the versions it stands at: for
    each after the first, why it stands at that one too."""
    first = next(iter(stands)).partition("==")[2]
    entries = []
    for package, machines in stands.items():
        marker = f" ; {marker_of(machines)}" if len(stands) > 1 else ""
        entries.append(" \\\n    ".join((package + marker, *(
            f"--hash=sha256:{sha}"
            for wheel, sha in said[package]["wheels"].items()
            if any(machine.takes(wheel) for machine in machines)))))
    return (f"\n# {first} has no wheel for these machines, and this is the "
            "newest that has.\n").join(entries)


@dataclass(frozen=True)
class Made:
    """A list as PyPI's answers make it."""

    text: str
    # What it names for each machine: each package, at its version.
    names: dict[Machine, dict[str, str]]
    # What PyPI said.
    record: dict[str, dict]


def made_again(listed: str) -> Made:
    names, record = {machine: {} for machine in MACHINES}, {}

    def package(found: re.Match) -> str:
        stands, said = standing(found["name"], found["version"])
        record.update(said)
        for each, machines in stands.items():
            for machine in machines:
                names[machine][found["name"]] = each.partition("==")[2]
        return lines_of(stands, said)
    return Made(PACKAGE.sub(package, listed), names, record)


def needed(asked: Iterable[str], versions: Mapping[str, str],
           machine: Machine, record: Mapping[str, dict]
           ) -> dict[str, SpecifierSet]:
    """The packages that a machine needs for what is asked of it, each with
    all that is asked of its version, by what PyPI said of each. versions are
    those that the lists name for it: one that is needed and is not among
    them, or is there at a version that what needs it refuses, is an error."""
    met, waiting = set(), [(Requirement(each), "") for each in asked]
    while waiting:
        wants, extra = waiting.pop()
        if (wants, extra) in met or wants.marker and \
                not wants.marker.evaluate({**machine.markers, "extra": extra}):
            continue
        met.add((wants, extra))
        name = canonicalize_name(wants.name)
        if name not in versions:
            raise ValueError(f"{wants} is needed, and is in no list, for "
                             f"{machine}")
        if not wants.specifier.contains(versions[name]):
            raise ValueError(f"{wants} is needed, and the lists have "
                             f"{versions[name]}, for {machine}")
        waiting += [(Requirement(need), of) for of in ("", *wants.extras)
                    for need in record[f"{name}=={versions[name]}"]["needs"]]
    accepted = {}
    for wants, _ in met:
        name = canonicalize_name(wants.name)
        accepted[name] = accepted.get(name, SpecifierSet()) & wants.specifier
    return accepted


def hold(lists: Mapping[Path, Made], record: Mapping[str, dict]) -> None:
    """That no package of the last of the lists is in another of them, and
    that all of them together have every package that one of them needs. A
    ValueError says which is not so."""
    *others, tests = lists
    for machine in MACHINES:
        for other in others:
            for name in lists[tests].names[machine]:
                if name in lists[other].names[machine]:
                    raise ValueError(f"{name} is in {tests.name} and in "
                                     f"{other.name}")
        versions = {name: version for made in lists.values()
                    for name, version in made.names[machine].items()}
        needed(versions, versions, machine, record)


def main() -> None:
    lists = {path: made_again(path.read_text()) for path in LISTS}
    record = {package: said for made in lists.values()
              for package, said in made.record.items()}
    hold(lists, record)
    for path, made in lists.items():
        path.write_text(made.text)
    RECORD.parent.mkdir(exist_ok=True)
    RECORD.write_text(json.dumps(record, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
