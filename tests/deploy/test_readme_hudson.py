"""What the readme says of Hudson, run as it is written there: its commands
for a copy, for each of the two deployments, and its use from Claude Code,
line by line by a shell, over Hudson itself, installed in a home folder of the
test's own. Stand-ins take the place of launchctl, of docker, which runs what
it is given to run in Hudson's container, and of claude, which says what it
was given. No container is reached."""

import os
import plistlib
import re
import shutil
import socket
import subprocess
import sys
import time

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

# Stands in for docker: runs what it is given to run in Hudson's container,
# with the container's places read as those of the installed program, and by
# exec only while Hudson runs there. Two things that it is asked for a Mac has
# no program of, and it does them itself: Compose's copy out of a container,
# which runs or not, by the file's own mode, and GNU's install, which gives a
# file that is in the way a number.
DOCKER = """#!{python}
import itertools, os, pathlib, shutil, sys
given, places = sys.argv[1:], {places!r}
stopped = pathlib.Path(__file__).with_name("stopped")
def here(part):
    for there, place in places.items():
        if part.startswith(there):
            return place + part.removeprefix(there)
    return part
if given[:3] != ["compose", "-f", "deploy/docker/compose.yaml"]:
    sys.exit(64)
match given[3:]:
    case ["stop", "hudson"]:
        stopped.touch()
    case ["start", "hudson"]:
        stopped.unlink()
    case ["cp", place, to] if place.startswith("hudson:"):
        shutil.copy(here(place.removeprefix("hudson:")), to)
    case ["exec", "-T", "hudson", *_] if stopped.exists():
        sys.exit('service "hudson" is not running')
    case ["run", "--rm", "-T", "hudson", "install", "-m", mode,
          "--backup=numbered", "/dev/stdin", place]:
        to = here(place)
        if os.path.exists(to):
            os.rename(to, next(name for name in (
                f"{{to}}.~{{number}}~" for number in itertools.count(1))
                if not os.path.exists(name)))
        with open(os.open(to, os.O_WRONLY | os.O_CREAT, int(mode, 8)),
                  "wb") as file:
            shutil.copyfileobj(sys.stdin.buffer, file)
    case ["exec", "-T", "hudson", *command] | [
            "run", "--rm", "-T", "hudson", *command]:
        program, *rest = map(here, command)
        os.execve(program if "/" in program else "/bin/" + program,
                  [program, *rest], {{"HUDSON_DIR": places["/var/lib/hudson"]}})
    case _:
        sys.exit(64)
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
    program(programs, "docker", DOCKER.format(python=sys.executable, places={
        "/opt/theophilus/bin/python": str(paths.python),
        VOLUMES["hudson-data"]: str(kept)}))
    rec = Launching(home, HUDSON, signed_in=True, loaded=running(home),
                    real_wheel=True)

    def answers():
        return deployment.Install(rec, repo, None).checked(
            HUDSON, variables).code == 0

    def run(lines, named=None, may_fail=False):
        """Runs a block's lines, each once the last has ended, with Hudson
        stopped, or started until it can use its store, where one says so,
        and gives what they print."""
        said, told = "", ""
        for line in lines:
            if re.match(r"(export )?\w+=", line):
                told += f"{line}\n"
                continue
            if "bootout" in line or line.endswith("stop hudson"):
                # Or it was stopped before.
                assert rec.stop() in (0, None)
            for given, name in (named or {}).items():
                line = line.replace(given, name)
            done = subprocess.run(
                ["/bin/sh", "-c", told + line], cwd=here, timeout=60,
                capture_output=True, text=True, env={
                    "PATH": f"{programs}{os.pathsep}{os.defpath}",
                    "HOME": str(home)})
            assert may_fail or done.returncode == 0, (line, done.stderr)
            said += done.stdout
            if "bootstrap" in line or line.endswith("start hudson"):
                rec.start()
                assert answers()
        return said

    def aside():
        return sorted(kept.glob("hudson.replaced-*.db"))

    [mac_use, docker_use, mac_copy, mac_restore, docker_copy, docker_key,
     docker_put_back, docker_restore] = BLOCKS
    stop, *_, start = docker_restore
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
        assert len(aside()) == 1

        # In Docker, each copy is another file, and there is none of a Hudson
        # that is stopped. All of them lie in the home folder.
        run(docker_copy)
        [copy] = home.glob("hudson-*")
        before = snapshot(copy)
        time.sleep(1)  # A copy is named by the second.
        run(docker_copy)
        assert len(list(home.glob("hudson-*"))) == 2
        run([stop])
        time.sleep(1)
        run(docker_copy, may_fail=True)
        assert len(list(home.glob("hudson-*"))) == 2
        assert snapshot(copy) == before and copy.stat().st_size > 0
        run([start])
        store_key = kept / "keys" / "hudson.key"
        was = store_key.read_text()
        run(docker_key)
        [key] = home.glob("hudson-*.key")
        assert key.read_text() == was and key.stat().st_mode & 0o777 == 0o600

        # Into volumes that are new, whose key is another.
        run([stop])
        shutil.rmtree(kept)
        run([start])
        new = store_key.read_text()
        assert new != was
        names = {re.search(rf"hudson-\S+\.{kind}", " ".join(block))[0]: name
                 for kind, block, name in (("key", docker_put_back, key.name),
                                           ("db", docker_restore, copy.name))}
        run(docker_put_back, names)
        assert store_key.with_name("hudson.key.~1~").read_text() == new
        run(docker_restore, names)
        assert len(aside()) == 1
        assert store_key.read_text() == was
        assert snapshot(copy) == before and list(here.iterdir()) == []
    finally:
        rec.stop()


def test_the_readme_publishes_hudsons_port_as_the_compose_file_does():
    [line] = re.findall(r"^    #(ports: .*)$", COMPOSE, re.M)
    assert f"127.0.0.1:{HUDSON.port}:" in line
    assert "Remove the `#` before `ports` under `hudson`" in PART
