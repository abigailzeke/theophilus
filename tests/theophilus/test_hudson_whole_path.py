"""Hudson itself, the module that ships, as a process of its own, and
Theophilus over it: the scratch pad is written, read and cleared, and a plan is
kept and removed, by messages alone, with no permission asked. A stand-in
calls Hudson's operations in Claude Code's place (module_claude.py). This is
the one test of these that knows a module by its name."""

import json
import os
import subprocess
import sys
import threading

import pytest

from module_support import drawn, eventually
from test_composition import SOURCE
from test_composition_modules import (  # noqa: F401
    MISSED,
    House,
    house,
    patient,
)


class Hudson:
    """Hudson on a folder, started as an install starts it."""

    def __init__(self, folder):
        self.folder, self.port = folder, 0
        self.process = None

    def start(self):
        lines = []
        self.process = subprocess.Popen(
            [sys.executable, "-m", "hudson", "serve"], stderr=subprocess.PIPE,
            env={**os.environ, "PYTHONPATH": str(SOURCE),
                 "HUDSON_DIR": str(self.folder),
                 "HUDSON_PORT": str(self.port)})
        threading.Thread(target=lambda: lines.extend(self.process.stderr),
                         daemon=True).start()

        def told(kind):
            return [line["facts"] for line in map(json.loads, list(lines))
                    if line["kind"] == kind]
        self.port = eventually(lambda: told("started"))[0]["port"]
        eventually(lambda: told("store_opened"))
        return self

    def stop(self):
        if self.process is not None:
            self.process.terminate()
            self.process.wait(60)
            self.process.stderr.close()
            self.process = None

    @property
    def entry(self):
        return {"id": "hudson", "title": "Hudson",
                "address": f"http://127.0.0.1:{self.port}/mcp",
                "clients": str(self.folder / "clients")}


@pytest.fixture
def hudson(tmp_path):
    made = Hudson(tmp_path / "hudson").start()
    yield made
    made.stop()


def call(tool, **given):
    return {"server": "hudson", "tool": tool, "given": given}


def test_the_page_is_written_read_and_cleared_through_messages(
        house, hudson):  # noqa: F811
    house.write(hudson.entry)
    house.start()
    words = f"Milk and {drawn()}"
    written = json.loads(house.send(call("edit_scratch_pad", add=words)))
    assert json.loads(house.send(call("read_scratch_pad")))["text"] == words
    cleared = json.loads(house.send(call("edit_scratch_pad", whole={
        "text": "", "revision": written["revision"]})))
    assert cleared["was"] == words
    assert json.loads(house.send(call("read_scratch_pad")))["text"] == ""
    # Nothing was put to the user.
    assert eventually(lambda: [
        fields["by"] for _, _, fields in house.logged("decided")]) == [
        "module"] * 4
    assert house.logged("waiting") == []
    # Another start of it is found at the next message, with the page.
    hudson.stop()
    house.send()
    assert f"The tools of Hudson {MISSED}" in house.runs[-1]["text"]
    hudson.start()
    assert json.loads(house.send(call("read_scratch_pad")))["text"] == ""


def test_a_plan_is_kept_and_removed_at_a_message(house, hudson):  # noqa: F811
    house.write(hudson.entry)
    house.start()
    title = f"Lunch with {drawn()}"
    kept = json.loads(house.send(call(
        "save_to_collection", collection="planner",
        fields={"title": title, "when": "2027-02-03"})))
    removed = json.loads(house.send(call(
        "remove_from_collection", collection="planner",
        number=kept["number"])))
    assert title in json.dumps(removed)
    assert house.logged("waiting") == []
