"""Hudson itself, the module that ships, as a process of its own, and
Theophilus over it: the scratch pad is written, read and cleared, and a plan is
kept and removed, by messages alone, with no permission asked; and the planner
is on the dashboard as Hudson gives it, with nothing of a day lost to the check
that every panel passes, follows each message that changes it, and says in
Hudson's own words why its store cannot be used. A stand-in calls Hudson's
operations in Claude Code's place (module_claude.py). This is the one test of
these that knows a module by its name."""

import base64
import json
import os
import subprocess
import sys
import threading

import pytest

from hudson.core.definitions import shipped
from hudson.inbound import operations, panels
from hudson.ports.store import KEY_MISSING, StoreUnavailable
from module_support import drawn, eventually
from test_composition import SOURCE
from test_composition_modules import (  # noqa: F401
    MISSED,
    House,
    board,
    house,
    patient,
    today,
    told,
)
from theophilus.adapters.outbound import mcp_modules


class Hudson:
    """Hudson on a folder, started as an install starts it."""

    def __init__(self, folder):
        self.folder, self.port = folder, 0
        self.process = None

    def start(self, finds="store_opened"):
        """Start it, and wait until its log says what it finds of its
        store."""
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
        eventually(lambda: told(finds))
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


# The planner on the dashboard.


def planner(house, waits=lambda panel: panel["failure"] is None):  # noqa: F811
    """Hudson's one panel, once it is as waits has it."""
    def found():
        panel = board(house.theophilus).get("hudson.planner")
        return panel if panel is not None and waits(panel) else None
    return eventually(found)


def things(panel):
    """What a panel's one day has, by what heads it: each thing's title, when
    it is and whether it is done; or nothing."""
    return {group.get("title"): [
        (each["title"], each.get("time"), each.get("until"),
         each.get("done", False)) for each in group["items"]]
        for block in panel["blocks"] for group in block["groups"]}


def saved(house, title, **given):  # noqa: F811
    """Keep a plan by a message, and give its number."""
    fields = {"title": title, **{key: value for key, value in given.items()
                                 if key != "status"}}
    more = {"status": given["status"]} if "status" in given else {}
    return json.loads(house.send(call(
        "save_to_collection", collection="planner", fields=fields,
        **more)))["number"]


def changed(house, number, **given):  # noqa: F811
    house.send(call("save_to_collection", collection="planner",
                    number=number, **given))


def test_what_is_read_of_a_module_is_what_hudson_writes():
    """By the names of both, since neither imports the other."""
    assert (mcp_modules.EXTENSION, mcp_modules.REVISION,
            mcp_modules.STORE) == (panels.EXTENSION, panels.REVISION,
                                   operations.STORE)


def test_the_planner_is_on_the_dashboard_as_its_definition_shows_it(
        house, hudson, today):  # noqa: F811
    house.write(hudson.entry)
    house.start()
    [shown] = [each.shown for each in shipped() if each.id == "planner"]
    panel = planner(house)
    assert {**panel, "icon": None} == {
        "id": "hudson.planner", "title": "Planner", "mark": "tool",
        "lead": None, "size": "wide", "rows": 3, "tool": "module:hudson",
        "kind": "module", "state": None, "service": "Hudson", "icon": None,
        "empty": ["Nothing planned today.", "Tell Lark what is coming up."],
        "shown": True, "failure": None, "count": None, "as_of": None,
        "blocks": []}
    # Its icon is drawn already as every one is made to be.
    assert base64.b64decode(panel["icon"].partition(",")[2]) == \
        shown.icon.strip()
    assert house.logged("panel_left_out", "panel_icon_refused") == []


def test_a_plan_is_on_the_panel_as_a_message_keeps_moves_ends_and_removes_it(
        house, hudson, today, told):  # noqa: F811
    house.write(hudson.entry)
    house.start()
    planner(house)
    app, title = told(), f"Lunch with {drawn()}"
    number = saved(house, title, when="2027-04-15T12:30+08:00")
    app.panels()
    assert things(planner(house)) == {
        None: [(title, "2027-04-15T12:30+08:00", None, False)]}
    changed(house, number, fields={"when": "2027-04-15T13:00+08:00",
                                   "until": "2027-04-15T14:00+08:00"})
    app.panels()
    moved = (title, "2027-04-15T13:00+08:00", "2027-04-15T14:00+08:00")
    assert things(planner(house)) == {None: [(*moved, False)]}
    changed(house, number, status="done")
    app.panels()
    assert things(planner(house)) == {None: [(*moved, True)]}
    changed(house, number, fields={"when": "2027-04-16", "until": None})
    app.panels()
    assert planner(house)["blocks"] == []
    changed(house, number, fields={"when": "2027-04-15"})
    app.panels()
    assert things(planner(house)) == {
        "No time set": [(title, "2027-04-15", None, True)]}
    house.send(call("remove_from_collection", collection="planner",
                    number=number))
    app.panels()
    assert planner(house)["blocks"] == []


def test_a_whole_day_of_hudsons_passes_the_check_with_nothing_dropped(
        house, hudson, today):  # noqa: F811
    house.write(hudson.entry)
    house.start()
    show, walk, paint = (f"{word} {drawn()}" for word in (
        "Boat show", "Walk", "Paint"))
    saved(house, show, when="2027-04-14T10:00+08:00",
          until="2027-04-16T18:00+08:00")
    saved(house, walk, when="2027-04-15T07:15+02:00", status="done")
    saved(house, paint, when="2027-04-15")
    saved(house, "Dropped", when="2027-04-15", status="dropped")
    panel = planner(house, lambda panel: panel["blocks"] and
                    panel["blocks"][0]["total"] == 3)
    assert things(panel) == {
        None: [(show, "2027-04-14T10:00+08:00", "2027-04-16T18:00+08:00",
                False), (walk, "2027-04-15T07:15+02:00", None, True)],
        "No time set": [(paint, "2027-04-15", None, False)]}
    filled = eventually(lambda: [
        fields for _, _, fields in house.logged("panel_filled")
        if fields["panel"] == "hudson.planner"])
    assert {fields.get("dropped") for fields in filled
            if "reason" not in fields} == {0}


def test_a_store_without_its_key_says_so_in_hudsons_own_sentence(
        house, hudson, today, told):  # noqa: F811
    hudson.stop()
    key = hudson.folder / "keys" / "hudson.key"
    away = key.rename(hudson.folder.parent / "put away.key")
    hudson.start(finds="store_unavailable")
    house.write(hudson.entry)
    house.start()
    panel = planner(house, lambda panel: panel["failure"] is not None)
    said = str(StoreUnavailable(KEY_MISSING))
    assert (panel["failure"], panel["reason"], panel["why"]) == (
        "service_unavailable", "store_unavailable",
        f"{said[0].upper()}{said[1:]}.")
    # Once it is put back the panel is read again with nothing pressed.
    app = told()
    away.rename(key)
    app.panels()
    assert planner(house)["blocks"] == []
