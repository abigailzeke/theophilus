"""The single-container Docker deployment's files, read as text: the port
is published on the loopback address alone and at the number the server
listens on, the volumes keep their names and mount points, the container
runs as theo, and every image and Claude Code are pinned. Nothing is
built and nothing is run."""

import re
from pathlib import Path

import pytest

DOCKER = Path(__file__).resolve().parents[2] / "deploy" / "docker"
COMPOSE = (DOCKER / "compose.yaml").read_text()
DOCKERFILE = (DOCKER / "Dockerfile").read_text()
README = (DOCKER.parents[1] / "README.md").read_text()

VOLUMES = {"theophilus-data": "/var/lib/theophilus",
           "theophilus-sign-in": "/home/theo/.claude",
           "theophilus-workspace": "/workspace"}

# The services, and the top-level volumes after them.
SERVICE, TOP_VOLUMES = COMPOSE.split("\nvolumes:\n")

# A port's number: a number, or a variable with its default.
NUMBER = r"(?:\d+|\$\{\w+:-\d+\})"
LOOPBACK_PORT = re.compile(rf'- "127\.0\.0\.1:({NUMBER}):({NUMBER})"')


def block(name: str, text: str = SERVICE) -> list[str]:
    """The lines of a YAML mapping's or list's entry at key name, until
    the next line indented no deeper than the key."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.strip() == f"{name}:":
            depth = len(line) - len(line.lstrip())
            found = []
            for following in lines[index + 1:]:
                if following.strip() and \
                        len(following) - len(following.lstrip()) <= depth:
                    break
                if following.strip():
                    found.append(following.strip())
            return found
    raise AssertionError(f"no {name}: in compose.yaml")


def test_the_one_service_is_theophilus():
    assert [line for line in SERVICE.splitlines()
            if re.fullmatch(r"  \S+:", line)] == ["  theophilus:"]


def test_every_published_port_is_on_the_loopback_address_alone():
    ports = block("ports")
    assert ports
    assert all(LOOPBACK_PORT.fullmatch(port) for port in ports), ports


def test_the_published_port_is_the_one_the_server_listens_on():
    (port,) = block("ports")
    published, target = LOOPBACK_PORT.fullmatch(port).groups()
    assert published == target == "${THEOPHILUS_PORT:-8642}"
    assert 'THEOPHILUS_PORT: "${THEOPHILUS_PORT:-8642}"' in \
        block("environment")


def test_the_server_is_given_the_other_addresses_it_may_answer_to():
    assert 'THEOPHILUS_HOSTS: "${THEOPHILUS_HOSTS:-}"' in \
        block("environment")


@pytest.mark.parametrize("name,target", VOLUMES.items())
def test_each_volume_is_mounted_where_the_design_puts_it(name, target):
    assert f"- {name}:{target}" in block("volumes", SERVICE)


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


def test_the_volumes_are_the_three_named_ones():
    assert [line.strip() for line in TOP_VOLUMES.splitlines()
            if line.strip()] == [f"{name}:" for name in VOLUMES]


def test_no_folder_of_the_machine_is_mounted():
    mounts = block("volumes", SERVICE)
    assert len(mounts) == len(VOLUMES)
    assert all(not mount.removeprefix("- ").startswith(("/", ".", "~"))
               for mount in mounts), mounts


def test_it_starts_again_unless_it_was_stopped():
    assert "    restart: unless-stopped" in COMPOSE.splitlines()


def test_the_container_has_an_init():
    # What a keeper ends has lost its parent, and becomes the first
    # process's to reap, which the server is not and does not do.
    assert "init: true" in block("theophilus")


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
    assert "import sqlcipher3, theophilus, mindpalace;" in check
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


def test_the_readme_gives_the_commands_in_order():
    order = ["compose.yaml up -d --build",
             "compose.yaml exec theophilus claude auth login",
             "http://127.0.0.1:8642", "compose.yaml down\n",
             "compose.yaml down --volumes"]
    found = [README.find(command) for command in order]
    assert -1 not in found and found == sorted(found), found


def test_the_readme_gives_the_project_and_its_volumes_by_the_compose_name():
    [project] = re.findall(r"^name: (\S+)$", COMPOSE, re.M)
    assert f"the Compose project name `{project}`" in README
    assert f"`{project}_{next(iter(VOLUMES))}`" in README
