"""The Docker deployment's files, read as text: two containers of one image,
Theophilus's and Hudson's. Theophilus's port alone is published, on the
loopback address and at the number the server listens on, the volumes keep
their names and mount points, the containers run as theo, and every image and
Claude Code are pinned. Nothing is built, and of what the build runs two
commands alone are run here: the one that puts what Hudson keeps into the list
of the services, and the last read of that list."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from zoneinfo import available_timezones

import pytest

from deployment import CLIENTS, ENDPOINT, SERVICES
from hudson import composition
from theophilus.module_list import modules_in

DOCKER = Path(__file__).resolve().parents[2] / "deploy" / "docker"
COMPOSE = (DOCKER / "compose.yaml").read_text()
DOCKERFILE = (DOCKER / "Dockerfile").read_text()
DOCS = DOCKER.parents[1] / "docs"
PAGE = (DOCS / "docker.md").read_text()
HUDSONS_PAGE = (DOCS / "hudson.md").read_text()
# What tells Theophilus of Hudson, in the image.
MODULES = json.loads((DOCKER / "modules.json").read_text())

VOLUMES = {"theophilus-data": "/var/lib/theophilus",
           "theophilus-sign-in": "/home/theo/.claude",
           "theophilus-workspace": "/workspace",
           "hudson-data": "/var/lib/hudson",
           "hudson-clients": "/var/lib/hudson/clients"}

# How each container mounts them: Theophilus has the clients' keys of
# Hudson's to read, and nothing else of it.
MOUNTS = {"theophilus": {"theophilus-data": "", "theophilus-sign-in": "",
                         "theophilus-workspace": "", "hudson-clients": ":ro"},
          "hudson": {"hudson-data": "", "hudson-clients": ""}}

# The services, each by its name with the lines under it, and the top-level
# volumes after them.
UNDER, TOP_VOLUMES = COMPOSE.split("\nvolumes:\n")
UNDER = dict(re.findall(r"^  (\S+):\n((?:(?:    .*)?\n)+)",
                        UNDER.split("\nservices:\n")[1] + "\n", re.M))
SERVICE, HUDSON = UNDER["theophilus"], UNDER["hudson"]

# The one line that publishes Hudson's port, once it is on.
PUBLISHES = 'ports: ["127.0.0.1:8644:8644"]'

# A port's number: a number, or a variable with its default.
NUMBER = r"(?:\d+|\$\{\w+:-\d+\})"
LOOPBACK_PORT = re.compile(rf'- "127\.0\.0\.1:({NUMBER}):({NUMBER})"')


def block(name: str, text: str = SERVICE) -> list[str]:
    """The lines of a YAML mapping's or list's entry at key name, until
    the next line indented no deeper than the key, without the comments."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if re.fullmatch(rf"{name}:(?: &\w+)?", line.strip()):
            depth = len(line) - len(line.lstrip())
            found = []
            for following in lines[index + 1:]:
                if following.strip() and \
                        len(following) - len(following.lstrip()) <= depth:
                    break
                if following.strip() and \
                        not following.strip().startswith("#"):
                    found.append(following.strip())
            return found
    raise AssertionError(f"no {name}: in compose.yaml")


def test_the_two_services_are_theophilus_and_hudson():
    assert list(UNDER) == ["theophilus", "hudson"]
    assert re.findall(r"^  (\S+):$", COMPOSE.split("\nvolumes:\n")[0],
                      re.M) == ["theophilus", "hudson"]


def test_every_published_port_is_on_the_loopback_address_alone():
    ports = block("ports")
    assert ports
    assert all(LOOPBACK_PORT.fullmatch(port) for port in ports), ports


def test_hudsons_port_is_not_published_unless_the_user_asks():
    assert re.findall(r"^ *ports:.*$", COMPOSE, re.M) == ["    ports:"]
    assert "EXPOSE 8642\n" in DOCKERFILE and DOCKERFILE.count("EXPOSE") == 1


@pytest.mark.parametrize("told, says", [
    (HUDSONS_PAGE, r"Remove the `(.)` before `(\w+)` under `hudson`"),
    (re.sub(r"\n *# ", " ", HUDSON), r"take away the (.) before (\w+)")],
    ids=["page", "compose file"])
def test_hudsons_port_is_published_by_doing_just_what_is_said(told, says):
    """By taking away the one sign that is named, and nothing beside it."""
    [(sign, key)] = re.findall(says, told)
    [off] = [line for line in HUDSON.splitlines()
             if re.match(rf" *{sign} *{key}:", line)]
    assert off.replace(sign, "", 1) == f"    {PUBLISHES}"


def test_theophilus_calls_hudson_at_the_one_port_that_it_listens_on():
    port = composition._settings({composition.DIR: "/"}).port
    assert MODULES == {"version": 1, "modules": [{
        "id": SERVICES[0].package, "title": SERVICES[0].title,
        "address": f"http://hudson:{port}{ENDPOINT}",
        "clients": f"{VOLUMES['hudson-data']}/{CLIENTS}"}]}
    assert VOLUMES["hudson-clients"] == MODULES["modules"][0]["clients"]
    given = block("environment", HUDSON)
    assert f"HUDSON_HOSTS: hudson:{port}" in given
    assert f'"127.0.0.1:{port}:{port}"' in PUBLISHES
    assert not any("HUDSON_PORT" in line for line in given)
    # Where the image says that the list is, is where it is copied to.
    [to] = re.findall(r"^COPY .*deploy/docker/modules\.json (\S+)$",
                      DOCKERFILE, re.M)
    assert f"THEOPHILUS_MODULES={to} " in DOCKERFILE


def the_sentence_put_in(place):
    """Run the image's own command that puts into the list at place what each
    service says that it keeps, with the Python and the code of this test in
    the place of the image's."""
    [(given, code)] = re.findall(
        r"^RUN HUDSON_DIR=\S+ \\\n +/opt/theophilus/bin/python -I - (\S+) "
        r"<<'KEEPS'\n(.*?)^KEEPS$", DOCKERFILE, re.M | re.S)
    assert f"THEOPHILUS_MODULES={given} " in DOCKERFILE
    # -I keeps PYTHONPATH from being read, and the image has no need of it.
    assert code.count('"-I", ') == 1
    return subprocess.run(
        [sys.executable, "-", str(place)], text=True, capture_output=True,
        input=code.replace('"-I", ', ""),
        env={**os.environ, "HUDSON_DIR": "/nowhere",
             "PYTHONPATH": str(DOCKER.parents[1] / "src")})


def test_the_build_puts_into_the_list_what_hudson_says_that_it_keeps(
        tmp_path, capsys):
    """And neither the list nor the Dockerfile has the words."""
    assert composition.main(["keeps"], {composition.DIR: "/nowhere"}) == 0
    says = capsys.readouterr().out.strip()
    assert "keeps" not in MODULES["modules"][0]
    place = tmp_path / "modules.json"
    place.write_text((DOCKER / "modules.json").read_text())
    place.chmod(0o644)
    done = the_sentence_put_in(place)
    assert (done.returncode, done.stdout, done.stderr) == (0, "", "")
    assert json.loads(place.read_text()) == {"version": 1, "modules": [
        {**MODULES["modules"][0], "keeps": says}]}
    assert place.stat().st_mode & 0o777 == 0o644
    [module] = modules_in(place, lambda *left: pytest.fail(str(left)))
    assert module.keeps == says


def test_the_build_stops_where_a_service_does_not_say_what_it_keeps(
        tmp_path):
    place = tmp_path / "modules.json"
    before = json.dumps({"version": 1, "modules": [{"id": "nobody_s"}]})
    place.write_text(before)
    assert the_sentence_put_in(place).returncode != 0
    assert place.read_text() == before


def test_the_build_stops_where_theo_cannot_read_the_list(tmp_path):
    """By a read of it once the build is theo, where the image says it is."""
    [read] = re.findall(r"^RUN (.*)$",
                        DOCKERFILE.split("\nUSER theo:theo\n")[1], re.M)
    place = tmp_path / "theophilus" / "modules.json"

    def reads():
        return subprocess.run(
            ["/bin/sh", "-c", read], capture_output=True,
            env={"THEOPHILUS_MODULES": str(place)}).returncode == 0
    place.parent.mkdir()
    assert not reads()
    place.write_text("{}")
    assert reads()
    # As COPY makes a folder that is not there, by the file's own mode.
    place.parent.chmod(0o644)
    try:
        assert not reads()
    finally:
        place.parent.chmod(0o755)


def test_hudson_is_a_container_of_the_same_build_with_a_command_of_its_own():
    assert block("build") == ["context: ../..",
                              "dockerfile: deploy/docker/Dockerfile"]
    assert "    build: &build\n" in SERVICE
    lines = block("hudson", COMPOSE)
    assert "build: *build" in lines
    assert 'command: ["/opt/theophilus/bin/python", "-I", "-m", "hudson", ' \
        '"serve"]' in lines
    assert block("environment", HUDSON) == [
        "HUDSON_DIR: /var/lib/hudson", "HUDSON_ADDRESS: 0.0.0.0",
        "HUDSON_HOSTS: hudson:8644", 'TZ: "${TZ:-Etc/UTC}"']


def test_each_container_takes_the_time_zone_that_the_page_has_the_user_set():
    """The one of .env, by the page's own sample of a line in it: the agent
    is told the offset of Theophilus's clock, and writes a plan's time by
    it."""
    [(name, zone)] = re.findall(
        r"a line such as `(\w+)=(\S+)` in `deploy/docker/\.env`", PAGE)
    assert zone in available_timezones()
    for under in (SERVICE, HUDSON):
        assert f'{name}: "${{{name}:-Etc/UTC}}"' in block(
            "environment", under)
    assert f"| `{name}` | `Etc/UTC` | Your own time zone" in PAGE


def test_hudson_may_do_no_more_than_it_needs():
    lines = block("hudson", COMPOSE)
    for line in ("init: true", "restart: unless-stopped", "pids_limit: 128",
                 "stop_grace_period: 20s", "logging: *logging"):
        assert line in lines, line
    assert block("cap_drop", HUDSON) == ["- ALL"]
    assert block("security_opt", HUDSON) == ["- no-new-privileges:true"]
    assert "    logging: &logging\n" in SERVICE


def test_each_container_is_healthy_by_its_own_check():
    assert block("healthcheck", HUDSON)[0] == (
        'test: ["CMD", "/opt/theophilus/bin/python", "-I", "-m", "hudson", '
        '"check"]')
    # The image's own is Theophilus's.
    assert "healthcheck:" not in SERVICE
    [image] = re.findall(r"^HEALTHCHECK .*\\\n +CMD (.*)$", DOCKERFILE, re.M)
    assert "THEOPHILUS_PORT" in image


def test_neither_container_waits_for_the_other():
    assert "depends_on" not in COMPOSE


def test_the_published_port_is_the_one_the_server_listens_on():
    (port,) = block("ports")
    published, target = LOOPBACK_PORT.fullmatch(port).groups()
    assert published == target == "${THEOPHILUS_PORT:-8642}"
    assert 'THEOPHILUS_PORT: "${THEOPHILUS_PORT:-8642}"' in \
        block("environment")


def test_the_server_is_given_the_other_addresses_it_may_answer_to():
    assert 'THEOPHILUS_HOSTS: "${THEOPHILUS_HOSTS:-}"' in \
        block("environment")


@pytest.mark.parametrize("service", MOUNTS)
def test_each_volume_is_mounted_where_the_design_puts_it(service):
    assert block("volumes", UNDER[service]) == [
        f"- {name}:{VOLUMES[name]}{how}"
        for name, how in MOUNTS[service].items()]


def test_each_volume_takes_its_owner_and_its_mode_from_the_image():
    [made] = re.findall(r"install -d -o theo -g theo -m 0700 (.*)$",
                        re.sub(r"\s*\\\n\s*", " ", DOCKERFILE), re.M)
    assert set(VOLUMES.values()) <= set(made.split())


@pytest.mark.parametrize("name,place", [
    ("THEOPHILUS_MEMORY_DIR", "memory"),
    ("THEOPHILUS_MEMORY_KEY_FILE", "key/memory.key"),
    ("THEOPHILUS_CONVERSATION_DIR", "conversation"),
    ("THEOPHILUS_CONVERSATION_KEY_FILE", "key/conversation.key")])
def test_the_memory_the_conversation_and_their_keys_lie_in_the_datas_volume(
        name, place):
    [given] = re.findall(rf"^(?:ENV|   ) {name}=(\S+)(?: \\)?$", DOCKERFILE,
                         re.M)
    assert given == f"{VOLUMES['theophilus-data']}/{place}"


def test_the_volumes_are_the_five_named_ones():
    assert [line.strip() for line in TOP_VOLUMES.splitlines()
            if line.strip()] == [f"{name}:" for name in VOLUMES]


def test_no_folder_of_the_machine_is_mounted():
    mounts = [mount for text in UNDER.values()
              for mount in block("volumes", text)]
    assert {mount.removeprefix("- ").split(":")[0]
            for mount in mounts} == set(VOLUMES)
    assert all(not mount.removeprefix("- ").startswith(("/", ".", "~"))
               for mount in mounts), mounts


def test_it_starts_again_unless_it_was_stopped():
    assert "    restart: unless-stopped" in COMPOSE.splitlines()


def test_the_container_has_an_init():
    # What a keeper ends has lost its parent, and becomes the first
    # process's to reap, which the server is not and does not do.
    assert "init: true" in block("theophilus", COMPOSE)


def test_the_container_runs_as_theo_and_not_as_root():
    users = re.findall(r"^USER (\S+)$", DOCKERFILE, re.M)
    assert users == ["theo:theo"]
    assert "useradd --uid 10002 --gid theo" in DOCKERFILE


def test_every_base_image_is_pinned_to_a_full_version():
    images = re.findall(r"^ARG \w+_IMAGE=(\S+)$", DOCKERFILE, re.M)
    assert len(images) == 2
    assert all(re.fullmatch(r"[a-z]+:\d+\.\d+\.\d+-[a-z-]+", image)
               for image in images), images
    bases = re.findall(r"^FROM (\S+)", DOCKERFILE, re.M)
    assert set(bases) == {"${PYTHON_IMAGE}", "${NODE_IMAGE}"}


def test_claude_code_is_pinned_and_its_key_is_checked():
    assert re.search(r"^ARG CLAUDE_CODE_VERSION=\d+\.\d+\.\d+$", DOCKERFILE,
                     re.M)
    assert 'want="$CLAUDE_CODE_VERSION-"' in DOCKERFILE
    assert '"claude-code=$package"' in DOCKERFILE
    assert "ARG CLAUDE_CODE_FINGERPRINT=31DDDE24DDFAB679F42D7BD2BAA929FF1A7ECACE" \
        in DOCKERFILE


def test_claude_code_is_a_version_seen_to_print_the_weeks_usage():
    # The App shows the week's usage from an event Claude Code prints. The
    # earliest version a recording shows printing it is 2.1.346, in
    # tests/theophilus/recordings/message-read-file.json.
    [version] = re.findall(r"^ARG CLAUDE_CODE_VERSION=(\S+)$", DOCKERFILE,
                           re.M)
    assert tuple(map(int, version.split("."))) >= (2, 1, 346)


def test_the_build_refuses_a_sqlite_too_old_for_a_page_of_messages():
    # The program's own check after its install runs, at build, the
    # ordered aggregate a page of messages is read with.
    run = re.sub(r"\\\n", "", DOCKERFILE)
    [check] = re.findall(r"/opt/theophilus/bin/python -c (\"[^\"]*\")$", run,
                         re.M)
    assert "import sqlcipher3, theophilus, mindpalace, hudson.composition;" \
        in check
    assert "json_group_array(value ORDER BY value DESC)" in check
    assert "assert ordered == '[3,2,1]'" in check


# pdftoppm for a read of a PDF by page, and ps for the end of a run, by the
# path its keeper calls it by.
@pytest.mark.parametrize("package, program", [
    ("poppler-utils", "/usr/bin/pdftoppm"), ("procps", "/bin/ps")])
def test_the_image_holds_a_program_from_debians_own_repository(package,
                                                               program):
    final = DOCKERFILE.split("\nFROM ${PYTHON_IMAGE}\n")[-1]
    [run] = re.findall(r"^RUN apt-get update .*?pdftoppm$", final,
                       re.M | re.S)
    [installed] = re.findall(
        r"apt-get install -y --no-install-recommends (.*?) \\$", run, re.M)
    assert package in installed.split()
    assert "rm -rf /var/lib/apt/lists/*" in run
    assert f"&& test -x {program}" in run
    assert final.index(run) < final.index("USER theo:theo")


def test_the_sign_in_is_kept_in_its_volume():
    assert "CLAUDE_CONFIG_DIR=/home/theo/.claude" in DOCKERFILE


def test_the_page_gives_the_commands_in_order():
    order = ["compose.yaml up -d --build",
             "compose.yaml exec theophilus claude auth login",
             "http://127.0.0.1:8642", "compose.yaml down\n",
             "compose.yaml down --volumes"]
    found = [PAGE.find(command) for command in order]
    assert -1 not in found and found == sorted(found), found


def test_the_page_gives_the_project_and_its_volumes_by_the_compose_name():
    [project] = re.findall(r"^name: (\S+)$", COMPOSE, re.M)
    assert f"the Compose project name `{project}`" in PAGE
    assert f"`{project}_{next(iter(VOLUMES))}`" in PAGE
