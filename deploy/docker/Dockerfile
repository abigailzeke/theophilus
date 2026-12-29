# syntax=docker/dockerfile:1
#
# The image of both containers, Theophilus's and Hudson's, each under one
# unprivileged account, theo, which runs the server and Claude Code in the
# first, and Hudson in the second. Built from the repository's root, through
# Dockerfile.dockerignore beside this file:
#
#   docker compose -f deploy/docker/compose.yaml up -d --build

ARG PYTHON_IMAGE=python:3.14.11-slim-trixie
ARG NODE_IMAGE=node:24.24.0-trixie-slim

# The App, built from its source by its lockfile into the package's
# app_files folder, as on a Mac.
FROM ${NODE_IMAGE} AS app
WORKDIR /build/web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build && test -f /build/src/theophilus/app_files/index.html

# The project's wheel, with the App's files packed into it. The packages that
# build it are a list of their own, each refused unless its SHA-256 is the one
# listed, and stay in this stage: pip fetches no other for the build, which
# fails here where one is asked for that the list does not name.
FROM ${PYTHON_IMAGE} AS wheel
WORKDIR /build
COPY deploy/build-requirements.txt ./
RUN pip install --no-cache-dir --disable-pip-version-check \
        --root-user-action=ignore --require-hashes --only-binary :all: \
        -r build-requirements.txt
COPY pyproject.toml README.md ./
COPY src ./src
COPY --from=app /build/src/theophilus/app_files ./src/theophilus/app_files
RUN pip wheel --no-cache-dir --no-deps --no-build-isolation \
        --check-build-dependencies --disable-pip-version-check \
        --wheel-dir /wheel .

# Claude Code's release signing key, refused unless its primary key has the
# fingerprint the provider's documentation gives. The fingerprint of an
# OpenPGP version 4 key is the SHA-1 of 0x99, the public key packet's
# length in two octets, and the packet's body (RFC 4880, 12.2).
FROM ${PYTHON_IMAGE} AS provider-key
ARG CLAUDE_CODE_FINGERPRINT=31DDDE24DDFAB679F42D7BD2BAA929FF1A7ECACE
RUN <<'CHECK' python3 -I -
import base64, hashlib, os, sys, urllib.request

URL = "https://downloads.claude.ai/keys/claude-code.asc"
armored = urllib.request.urlopen(URL, timeout=60).read().decode("ascii")
lines = armored.strip().splitlines()
body = lines[lines.index("") + 1:]
data = base64.b64decode("".join(line for line in body
                                if not line.startswith(("=", "-----"))))
first = data[0]
if first & 0x40:
    tag, size, at = first & 0x3F, data[1], 2
    if 192 <= size < 224:
        size, at = ((size - 192) << 8) + data[2] + 192, 3
    elif size == 255:
        size, at = int.from_bytes(data[2:6], "big"), 6
else:
    tag, kind = (first >> 2) & 0x0F, first & 0x03
    width = (1, 2, 4)[kind]
    size, at = int.from_bytes(data[1:1 + width], "big"), 1 + width
packet = data[at:at + size]
if tag != 6 or packet[0] != 4:
    sys.exit("Claude Code's signing key is not an OpenPGP version 4 key.")
found = hashlib.sha1(b"\x99" + size.to_bytes(2, "big") + packet)
found = found.hexdigest().upper()
if found != os.environ["CLAUDE_CODE_FINGERPRINT"]:
    sys.exit(f"Claude Code's signing key is {found}, not "
             f"{os.environ['CLAUDE_CODE_FINGERPRINT']}.")
with open("/claude-code.asc", "w") as kept:
    kept.write(armored)
CHECK

FROM ${NODE_IMAGE} AS node

FROM ${PYTHON_IMAGE}

# From Debian's own repository: poppler's pdftoppm, which Claude Code's
# Read renders a PDF's pages with, since without it a Read of a PDF by page
# fails, whatever its length; and procps's ps, by which the keeper of a run
# finds what a hung Claude Code had started, to end it too.
RUN apt-get update \
    && apt-get install -y --no-install-recommends poppler-utils procps \
    && rm -rf /var/lib/apt/lists/* \
    && test -x /bin/ps \
    && test -x /usr/bin/pdftoppm

# The version of Claude Code the Claude Code adapter has been run with.
ARG CLAUDE_CODE_VERSION=2.1.357

# Claude Code from the provider's signed apt repository, unmodified, at
# /usr/bin/claude. Only that repository's index is read: the package needs
# nothing beyond libc6, and the base image already holds the zone files and
# the CA certificates. The package is fetched in ranges of 8 MiB, each over
# a connection of its own, into apt's cache, where apt checks it against the
# repository's signed index before it installs it, since one long download
# over a container's network can slow to a crawl.
COPY --from=provider-key /claude-code.asc /etc/apt/keyrings/claude-code.asc
RUN <<'INSTALL' bash
set -euo pipefail
echo "deb [signed-by=/etc/apt/keyrings/claude-code.asc] https://downloads.claude.ai/claude-code/apt/latest latest main" \
    > /etc/apt/sources.list.d/claude-code.list
apt-get update -o Dir::Etc::sourcelist=sources.list.d/claude-code.list \
    -o Dir::Etc::sourceparts=- -o APT::Get::List-Cleanup=0
package="$(apt-cache madison claude-code | awk -v want="$CLAUDE_CODE_VERSION-" \
    'index($3, want) == 1 { print $3; exit }')"
if [ -z "$package" ]; then
    echo "Claude Code $CLAUDE_CODE_VERSION is no longer in the provider's apt repository: set CLAUDE_CODE_VERSION in deploy/docker/Dockerfile to a version it lists." >&2
    exit 1
fi
apt-get install --print-uris -qq --no-install-recommends "claude-code=$package" \
    > /tmp/archives
python3 -I - /tmp/archives /var/cache/apt/archives <<'FETCH'
import re, sys, urllib.request

CHUNK = 8 << 20
listed, folder = sys.argv[1:]
for line in open(listed):
    found = re.match(r"'([^']+)' (\S+) (\d+) ", line)
    if not found:
        continue
    url, name, size = found.group(1), found.group(2), int(found.group(3))
    with open(f"{folder}/{name}", "wb") as archive:
        for start in range(0, size, CHUNK):
            end = min(start + CHUNK, size) - 1
            for attempt in range(5):
                request = urllib.request.Request(
                    url, headers={"Range": f"bytes={start}-{end}"})
                try:
                    with urllib.request.urlopen(request, timeout=60) as reply:
                        data = reply.read()
                except OSError:
                    continue
                if len(data) == end - start + 1:
                    break
            else:
                sys.exit(f"{url} could not be fetched")
            archive.write(data)
FETCH
apt-get install -y --no-install-recommends "claude-code=$package"
rm -rf /var/lib/apt/lists/* /tmp/archives
claude --version
INSTALL

# Node, with npm and npx, for the MCP servers that run as local programs.
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx \
    && node --version && npm --version

# The packages Theophilus and Hudson run with, from the one list of both
# installs, each refused unless its SHA-256 is one listed. In a layer of their
# own, below the program's, which changes with every version.
COPY deploy/requirements.txt /tmp/requirements.txt
RUN python -m venv /opt/theophilus \
    && /opt/theophilus/bin/pip install --no-cache-dir \
        --disable-pip-version-check --require-hashes --only-binary :all: \
        -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt

# The program, Theophilus's and Hudson's, owned by root, its modules compiled
# as pip installs them, since theo cannot write beside them. The memory reads
# a page of messages with an aggregate that takes an ORDER BY, which SQLite
# has from 3.44.0: a sqlcipher3 with an older SQLite fails the build here, and
# not the memory's first read; and so does a package that the program asks for
# and the list does not name, by pip's own check.
COPY --from=wheel /wheel /tmp/wheel
RUN /opt/theophilus/bin/pip install --no-cache-dir \
        --disable-pip-version-check --no-deps /tmp/wheel/theophilus-*.whl \
    && rm -rf /tmp/wheel \
    && /opt/theophilus/bin/pip check \
    && /opt/theophilus/bin/python -c "import sqlcipher3, theophilus, mindpalace, hudson.composition; \
ordered = sqlcipher3.connect(':memory:').execute( \
'SELECT json_group_array(value ORDER BY value DESC) FROM json_each(?)', \
('[2, 3, 1]',)).fetchone()[0]; \
assert ordered == '[3,2,1]', ordered"

# What tells Theophilus of Hudson, by the name and the port that compose.yaml
# gives its container, and then with the sentence of what it keeps, which each
# service's own package says, and without which the build fails here. The
# list's folder is made first, since COPY would give it the file's mode, by
# which theo could not enter it.
RUN install -d -m 0755 /etc/theophilus
COPY --chmod=0644 deploy/docker/modules.json /etc/theophilus/modules.json
RUN HUDSON_DIR=/var/lib/hudson \
    /opt/theophilus/bin/python -I - /etc/theophilus/modules.json <<'KEEPS'
import json, pathlib, subprocess, sys

place = pathlib.Path(sys.argv[1])
listed = json.loads(place.read_text("utf-8"))
for module in listed["modules"]:
    module["keeps"] = subprocess.run(
        [sys.executable, "-I", "-m", module["id"], "keeps"], check=True,
        stdout=subprocess.PIPE, text=True).stdout.strip()
place.write_text(json.dumps(listed, indent=2) + "\n", "utf-8")
KEEPS

# The account and the folders its volumes are mounted on. A new named
# volume takes its owner and mode from the folder it is first mounted on.
RUN groupadd --gid 10002 theo \
    && useradd --uid 10002 --gid theo --home-dir /home/theo --no-create-home \
        --shell /bin/bash theo \
    && install -d -o theo -g theo -m 0700 \
        /home/theo /home/theo/.claude /var/lib/theophilus /workspace \
        /var/lib/hudson /var/lib/hudson/clients

# Where Theophilus keeps its files, read by the composition root; and Claude
# Code's configuration directory, which holds the sign-in and .claude.json
# alike, so that both are in the sign-in's volume.
ENV THEOPHILUS_SETTINGS_DIR=/var/lib/theophilus/settings \
    THEOPHILUS_MEMORY_DIR=/var/lib/theophilus/memory \
    THEOPHILUS_MEMORY_KEY_FILE=/var/lib/theophilus/key/memory.key \
    THEOPHILUS_CONVERSATION_DIR=/var/lib/theophilus/conversation \
    THEOPHILUS_CONVERSATION_KEY_FILE=/var/lib/theophilus/key/conversation.key \
    THEOPHILUS_LOG_DIR=/var/lib/theophilus/log \
    THEOPHILUS_RUN_DIR=/var/lib/theophilus/runs \
    THEOPHILUS_MODULES=/etc/theophilus/modules.json \
    THEOPHILUS_WORKSPACE=/workspace \
    THEOPHILUS_ADDRESS=0.0.0.0 \
    THEOPHILUS_PORT=8642 \
    THEOPHILUS_PROVIDER_COMMAND=/usr/bin/claude \
    CLAUDE_CONFIG_DIR=/home/theo/.claude \
    DISABLE_UPDATES=1 \
    LANG=C.UTF-8 \
    HOME=/home/theo

USER theo:theo
WORKDIR /home/theo
EXPOSE 8642

# Theophilus reads the list of the services as theo: one that theo cannot read
# fails the build here.
RUN cat "$THEOPHILUS_MODULES" > /dev/null

# Theophilus's: a TCP connection to the API server's port, which makes no
# request and so adds nothing to the log. Hudson's is in compose.yaml.
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD ["/opt/theophilus/bin/python", "-I", "-c", "import os, socket; socket.create_connection(('127.0.0.1', int(os.environ['THEOPHILUS_PORT'])), 5).close()"]

CMD ["/opt/theophilus/bin/python", "-I", "-m", "theophilus"]
