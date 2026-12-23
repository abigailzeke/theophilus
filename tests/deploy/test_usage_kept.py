"""The account's latest usage across an update: it is kept in the
Settings' directory, so on a Mac an install over an install leaves it as
it was, and in Docker it lies in the volume theophilus-data, which outlives
the container and the image. The file is written and read by the server's
own adapter; the install runs against a home folder of its own, and the
Docker files are read as text."""

import plistlib
import re
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

from deployment import AWAKE_LABEL, LABEL, Paths
from mac_support import install
from test_docker_small import DOCKERFILE, VOLUMES, block
from theophilus.adapters.outbound.usage_file import UsageFile
from theophilus.ports.provider import Usage

USAGE = Usage(604800, 0.37, datetime(2026, 12, 21, 1, tzinfo=timezone.utc))


def test_an_update_on_a_mac_leaves_the_usage_as_it_was(home, repo, recorder):
    assert install(recorder(), repo) == 0
    paths = Paths(home)
    with open(paths.plist(LABEL), "rb") as file:
        variables = plistlib.load(file)["EnvironmentVariables"]
    store = UsageFile(Path(variables["THEOPHILUS_SETTINGS_DIR"]))
    store.save(USAGE)
    before = store.path.read_bytes()
    rec = recorder(signed_in=True, loaded={
        label: str(paths.plist(label)) for label in (LABEL, AWAKE_LABEL)})
    assert install(rec, repo) == 0, rec.warned
    assert store.path.read_bytes() == before
    assert store.read() == USAGE


def test_in_docker_the_usage_lies_in_the_data_volume():
    [settings] = re.findall(r"THEOPHILUS_SETTINGS_DIR=(\S+)", DOCKERFILE)
    mounted = PurePosixPath(VOLUMES["theophilus-data"])
    assert f"- theophilus-data:{mounted}" in block("volumes")
    assert mounted in PurePosixPath(settings).parents
