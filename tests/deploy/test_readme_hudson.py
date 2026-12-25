"""What the readme says of Hudson, run as it is written there: its commands
for a copy, for each of the two deployments, and its use from Claude Code,
line by line by a shell, over Hudson itself, installed in a home folder of the
test's own. Stand-ins take the place of launchctl, of docker, which runs what
it is given to run in Hudson's container, and of claude, which says what it
was given. No container is reached."""

import os
import plistlib
import re
import socket
import subprocess
import sys

import deployment
from deployment import SERVICES, Paths
from mac_support import (
    REPO,
    Launching,
    install,
    needs_wheelhouse,
    running,
    snapshot,
)
from test_docker_small import COMPOSE, MODULES, VOLUMES

HUDSON = SERVICES[0]
README = (REPO / "README.md").read_text(encoding="utf-8")
PART = README.split("\n## Hudson\n")[1].split("\n## ")[0]
BLOCKS = [block.splitlines() for block in
          re.findall(r"```sh\n(.*?)```", PART, re.S)]

COMPOSED = "compose -f deploy/docker/compose.yaml "

# Stands in for docker: runs what it is given to run in Hudson's container,
# with the container's places read as those of the installed program.
DOCKER = """#!{python}
import os, sys
given = " ".join(sys.argv[1:])
for how in ("exec -T hudson ", "run --rm -T hudson "):
    if given.startswith({composed!r} + how):
        parts = given[len({composed!r} + how):].split()
        places = {places!r}
        for there, here in places.items():
            parts = [here + part.removeprefix(there)
                     if part.startswith(there) else part for part in parts]
        os.execve(parts[0] if "/" in parts[0] else "/bin/" + parts[0], parts,
                  {{"HUDSON_DIR": places["/var/lib/hudson"]}})
sys.exit(0 if given in ({composed!r} + "stop hudson",
                        {composed!r} + "start hudson") else 64)
"""


def program(folder, name, text):
    folder.mkdir(exist_ok=True)
    (folder / name).write_text(text)
    (folder / name).chmod(0o755)


def test_the_readme_names_what_hudson_adds_to_each_install():
    docker, mac = (README.split(f"\n## {name}\n")[1].split("\n## ")[0]
                   for name in ("Option 1: Docker",
                                "Option 2: From source on macOS"))
    for volume in VOLUMES:
        assert f"| `{volume}` |" in docker
    for name in (f"`{HUDSON.folder}` (", f"`{HUDSON.log}`",
                 f"`{HUDSON.label}.plist`", "`modules.json`"):
        assert name in mac, name
    # What each part says to run before going back to a version without it.
    assert "`--remove-orphans`" in docker
    assert f"launchctl bootout gui/$(id -u)/{HUDSON.label}\n" \
        f"rm ~/Library/LaunchAgents/{HUDSON.label}.plist\n" in mac
    oldest, newest = deployment.NEEDED_PYTHON, deployment.NEWEST_PYTHON
    assert "Python {}.{} to {}.{};".format(*oldest, *newest) in mac


@needs_wheelhouse
def test_each_command_of_the_readme_for_hudson_does_what_it_says(
        home, repo, recorder, tmp_path):
    with socket.create_server(("127.0.0.1", 0)) as free:
        port = free.getsockname()[1]
    assert install(recorder(), repo) == 0
    paths = Paths(home)
    agent = plistlib.loads(paths.plist(HUDSON.label).read_bytes())
    variables = agent["EnvironmentVariables"]
    variables[HUDSON.port_variable] = str(port)
    paths.plist(HUDSON.label).write_bytes(plistlib.dumps(agent))
    kept = paths.kept_by(HUDSON)
    programs, here = tmp_path / "bin", tmp_path / "here"
    here.mkdir()
    program(programs, "launchctl", "#!/bin/sh\nexit 0\n")
    program(programs, "claude", '#!/bin/sh\nprintf "%s\\n" "$@"\n')
    program(programs, "docker", DOCKER.format(
        python=sys.executable, composed=COMPOSED, places={
            "/opt/theophilus/bin/python": str(paths.python),
            VOLUMES["hudson-data"]: str(kept)}))
    rec = Launching(home, HUDSON, signed_in=True, loaded=running(home),
                    real_wheel=True)

    def run(lines, named=None):
        """Runs a block's lines, each once the last has ended, with Hudson
        stopped and started where one says so, and gives what they print."""
        said, exported = "", ""
        for line in lines:
            if line.startswith("export "):
                exported += f"{line}\n"
                continue
            if "bootout" in line or line.endswith("stop hudson"):
                assert rec.stop() == 0
            for given, name in (named or {}).items():
                line = line.replace(given, name)
            done = subprocess.run(
                ["/bin/sh", "-c", exported + line], cwd=here, timeout=60,
                capture_output=True, text=True, env={
                    "PATH": f"{programs}{os.pathsep}{os.defpath}",
                    "HOME": str(home)})
            assert done.returncode == 0, (line, done.stderr)
            said += done.stdout
            if "bootstrap" in line or line.endswith("start hudson"):
                rec.start()
        return said

    def aside():
        return sorted(kept.glob("hudson.replaced-*.db"))

    def answers():
        return deployment.Install(rec, repo, None).checked(
            HUDSON, variables).code == 0

    [mac_use, docker_use, mac_copy, mac_restore, docker_copy,
     docker_restore] = BLOCKS
    try:
        assert install(rec, repo) == 0, (rec.warned, rec.outputs)
        for _ in range(100):
            if not (kept / "hudson.db").exists():
                rec.sleep(1)
        key = (kept / "clients" / "agent.key").read_text().strip()
        for use in (mac_use, docker_use):
            assert run(use).splitlines() == [
                "mcp", "add", "--transport", "http", MODULES["modules"][0][
                    "id"], f"http://127.0.0.1:{HUDSON.port}/mcp", "--header",
                f"Authorization: Bearer {key}"]

        run(mac_copy)
        [copy] = (home / "Documents").glob("hudson-*.db")
        assert aside() == []
        # With the name of a copy in the place of the readme's.
        [example] = re.findall(r"hudson-\S+\.db", " ".join(mac_restore))
        run(mac_restore, {example: copy.name})
        assert len(aside()) == 1 and answers()

        run(docker_copy)
        assert (here / "hudson-copy.key").read_bytes() == \
            (kept / "keys" / "hudson.key").read_bytes()
        before = snapshot(here)
        for old in aside():
            old.unlink()
        run(docker_restore)
        assert len(aside()) == 1 and snapshot(here) == before
        assert answers()
    finally:
        rec.stop()


def test_the_readme_publishes_hudsons_port_as_the_compose_file_does():
    [line] = re.findall(r"^    # (ports: .*)$", COMPOSE, re.M)
    assert f"127.0.0.1:{HUDSON.port}:" in line
    assert "Remove the `#` before `ports` under `hudson`" in PART
