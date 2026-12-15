"""A start that Theophilus refuses exits with 0, so that a launch agent,
which starts Theophilus again only after it exits with a failure, does not
start it again in a loop for a cause that only the user can put right
(docs/theophilus.md, 7.1.2).

Each start is `python -m theophilus` in a process of its own, with a
provider's program that does not exist, so that no Claude Code is ever
started, and each says why it did not start on standard error."""

import fcntl
import os
import socket
import subprocess
import sys
from pathlib import Path

from theophilus.adapters.outbound.key_file import create_memory_key
from theophilus.composition import LOCK_FILE, MEMORY_DATABASE, REFUSED

SOURCE = Path(__file__).resolve().parents[2] / "src"


def environment(root, **more):
    return {**os.environ,
            "THEOPHILUS_SETTINGS_DIR": str(root / "settings"),
            "THEOPHILUS_MEMORY_DIR": str(root / "memory"),
            "THEOPHILUS_MEMORY_KEY_FILE": str(root / "key" / "memory.key"),
            "THEOPHILUS_WORKSPACE": str(root / "workspace"),
            "THEOPHILUS_PORT": "0",
            "THEOPHILUS_PROVIDER_COMMAND": str(root / "no-such-program"),
            "PYTHONPATH": str(SOURCE), **more}


def start(given):
    return subprocess.run([sys.executable, "-m", "theophilus"], env=given,
                          capture_output=True, text=True, timeout=60)


def test_a_refused_start_is_a_success_for_whatever_starts_it_again():
    assert REFUSED == 0


def test_a_memory_key_another_account_can_read_exits_with_0(tmp_path):
    key = tmp_path / "key" / "memory.key"
    key.parent.mkdir(mode=0o700)
    create_memory_key(key, database=tmp_path / "memory" / MEMORY_DATABASE)
    key.chmod(0o644)
    done = start(environment(tmp_path))
    assert done.returncode == 0, done.stderr
    assert "theophilus: did not start:" in done.stderr
    assert "listening" not in done.stderr


def test_a_key_missing_beside_a_memory_database_exits_with_0(tmp_path):
    memory = tmp_path / "memory"
    memory.mkdir(mode=0o700)
    (memory / MEMORY_DATABASE).write_bytes(b"")
    done = start(environment(tmp_path))
    assert done.returncode == 0, done.stderr
    assert "a memory is never given a new key" in done.stderr


def test_a_memory_another_theophilus_holds_exits_with_0(tmp_path):
    memory = tmp_path / "memory"
    memory.mkdir(mode=0o700)
    held = os.open(memory / LOCK_FILE, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        done = start(environment(tmp_path))
    finally:
        os.close(held)
    assert done.returncode == 0, done.stderr
    assert "another Theophilus is running on the memory" in done.stderr


def test_a_port_another_program_holds_exits_with_0(tmp_path):
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        done = start(environment(
            tmp_path, THEOPHILUS_PORT=str(taken.getsockname()[1])))
    assert done.returncode == 0, done.stderr
    assert "theophilus: did not start:" in done.stderr


def test_a_configuration_that_cannot_be_read_exits_with_0(tmp_path):
    done = start(environment(tmp_path, THEOPHILUS_PORT="eighty"))
    assert done.returncode == 0, done.stderr
    assert "THEOPHILUS_PORT is 'eighty'" in done.stderr
