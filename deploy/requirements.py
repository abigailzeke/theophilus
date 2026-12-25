"""Makes the two lists of packages beside it again, requirements.txt and
build-requirements.txt, from the versions that they name:

  python deploy/requirements.py

Each list names a package at one version. This asks PyPI for the wheels of
that version, and writes the SHA-256 of each that one of MACHINES can take in
the place of those that were listed. No install runs it.

For another version, or another package, write name==version in its list and
run this again. What PyPI says of each package, with what the package needs,
is kept in tests/deploy/recordings/packages.json, by which
tests/deploy/test_requirements.py says, with no network, what a list lacks and
what it has too many of.

It needs `packaging`, which pytest brings."""

import json
import re
import sys
import urllib.request
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from packaging import tags
from packaging.utils import parse_wheel_filename

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "mac"))

from deployment import NEEDED_MACOS, NEEDED_PYTHON, NEWEST_PYTHON  # noqa: E402

LISTS = (HERE / "requirements.txt", HERE / "build-requirements.txt")
RECORD = HERE.parent / "tests" / "deploy" / "recordings" / "packages.json"

# The C library of the image's Debian, trixie.
GLIBC = (2, 41)

# A package of a list, with the hashes under it.
ENTRY = re.compile(r"^([a-z0-9-]+==[0-9.]+)(?: \\\n +--hash=\S+)*$", re.M)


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

    def takes(self, wheel: str) -> bool:
        return not self.tags.isdisjoint(parse_wheel_filename(wheel)[3])


MACHINES = tuple(
    Machine(system, processor, (NEEDED_PYTHON[0], minor))
    for system, processor in (("darwin", "arm64"), ("darwin", "x86_64"),
                              ("linux", "aarch64"), ("linux", "x86_64"))
    for minor in range(NEEDED_PYTHON[1], NEWEST_PYTHON[1] + 1))


def said_of(package: str) -> dict:
    """What PyPI says of a package at a version: what it needs, and the
    SHA-256 of each wheel that one of MACHINES can take, by its name."""
    name, _, version = package.partition("==")
    with urllib.request.urlopen(f"https://pypi.org/pypi/{name}/{version}/json",
                                timeout=60) as reply:
        said = json.load(reply)
    wheels = {file["filename"]: file["digests"]["sha256"]
              for file in said["urls"] if file["packagetype"] == "bdist_wheel"}
    return {"needs": said["info"]["requires_dist"] or [],
            "wheels": {wheel: wheels[wheel] for wheel in sorted(wheels)
                       if any(machine.takes(wheel) for machine in MACHINES)}}


def main() -> None:
    record = {}
    for listed in LISTS:
        def entry(found: re.Match) -> str:
            package = found[1]
            record[package] = said_of(package)
            return " \\\n    ".join((package, *(
                f"--hash=sha256:{each}"
                for each in record[package]["wheels"].values())))
        listed.write_text(ENTRY.sub(entry, listed.read_text()))
    RECORD.parent.mkdir(exist_ok=True)
    RECORD.write_text(json.dumps(record, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
