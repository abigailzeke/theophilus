"""Guardrails and what it allows without asking, beside the grants: the Tool
server's tools the agent calls unasked, given as one set, and a Write or an
Edit under the Workspace's outputs/ folder, decided by its real path from
the Workspace's own, never from the folder's, so that a link anywhere on
the way leads out of it and asks. Each such decision is a Decided of its
own word, and nothing waits."""

import os

import pytest

from theophilus.guardrails import (
    DECIDED_BY,
    NO_TURN,
    NOT_CALLABLE,
    OUTPUTS_WRITE,
    OWN_TOOL,
    STOPPED,
    Decided,
    Guardrails,
    allow,
    deny,
    outputs_write,
)
from theophilus.ports.files import OUTPUTS
from theophilus.tool_server import UNASKED
from theophilus.user_settings import Grant, UserSettings

OWN = "mcp__theophilus__"
SEARCH = OWN + "search_memory"
PRESENT = OWN + "present_file"


class Kit:
    def __init__(self, directory, **given):
        self.root = directory
        self.workspace = directory / "Workspace"
        (self.workspace / OUTPUTS).mkdir(parents=True, exist_ok=True)
        (directory / "Settings").mkdir(exist_ok=True)
        self.settings = UserSettings(directory / "Settings")
        self.events = []
        self.guardrails = Guardrails(
            self.settings, own_tools=OWN,
            turn_limit=600, **{"unasked": (SEARCH, PRESENT),
                               "workspace": self.workspace, **given})
        self.guardrails.watch(self.events.append)

    def ask(self, tool, input):
        return self.guardrails.request(tool, input, "toolu_1")


@pytest.fixture
def kit(tmp_path):
    return Kit(tmp_path)


def write(path, **more):
    return {"file_path": str(path), "content": "The week.", **more}


def edit(path):
    return {"file_path": str(path), "old_string": "a", "new_string": "b"}


def decided(asked):
    """Why a request was decided at once, and its answer; or None for one
    that waits."""
    if not isinstance(asked, Decided):
        return None
    return asked.by, asked.wait(0)


# The Tool server's tools called unasked.


def test_each_tool_called_unasked_is_allowed_and_no_other_own_tool(kit):
    assert decided(kit.ask(SEARCH, {"words": "boat"})) == (OWN_TOOL, allow())
    assert decided(kit.ask(PRESENT, {"path": "outputs/plan.md"})) == (
        OWN_TOOL, allow())
    for name in (OWN + "approve", OWN + "present_files", OWN + "other"):
        assert decided(kit.ask(name, {})) == ("not_callable",
                                              deny(NOT_CALLABLE))
    assert kit.events == []


def test_its_set_is_always_given_and_an_empty_one_calls_none(tmp_path):
    with pytest.raises(TypeError):
        Guardrails(UserSettings(tmp_path), own_tools=OWN, turn_limit=600)
    kit = Kit(tmp_path, unasked=())
    assert kit.guardrails.unasked == frozenset()
    for name in (SEARCH, PRESENT):
        assert decided(kit.ask(name, {}))[0] == "not_callable"


def test_the_set_composition_gives_is_the_tool_servers_own():
    assert tuple(OWN + name for name in UNASKED) == (
        SEARCH, PRESENT, OWN + "queue_item", OWN + "read_queue",
        OWN + "settle_item")


def test_a_tool_of_another_server_cannot_be_called_unasked(tmp_path):
    for unasked in ((SEARCH, "mcp__fares__check"), (PRESENT, 7)):
        with pytest.raises(ValueError):
            Kit(tmp_path, unasked=unasked)


# A Write or an Edit under outputs/.


@pytest.mark.parametrize("tool, given", [("Write", write), ("Edit", edit)])
@pytest.mark.parametrize("where", ["plan.md", "2026/december/plan.md",
                                   "a file with spaces.md"])
def test_under_outputs_it_is_allowed_with_no_turn_and_nothing_waits(
        kit, tool, given, where):
    asked = kit.ask(tool, given(kit.workspace / OUTPUTS / where))
    assert decided(asked) == (OUTPUTS_WRITE, allow())
    assert kit.guardrails.waiting() == () and kit.events == []


def test_it_has_a_word_of_its_own_among_the_decisions():
    assert OUTPUTS_WRITE == "outputs" and OUTPUTS_WRITE in DECIDED_BY


@pytest.mark.parametrize("case", [
    "relative", "a dot part", "a dot-dot part", "two slashes",
    "a trailing slash", "the folder itself", "beside it", "a sibling named "
    "like it", "the Workspace itself", "a field it does not know", "a read",
    "a shell command"])
def test_anything_else_is_decided_as_before(kit, case):
    folder = kit.workspace / OUTPUTS
    tool, input = {
        "relative": ("Write", write(f"{OUTPUTS}/plan.md")),
        "a dot part": ("Write", write(f"{folder}/./plan.md")),
        "a dot-dot part": ("Write", write(f"{folder}/../{OUTPUTS}/plan.md")),
        "two slashes": ("Write", write(f"{folder}//plan.md")),
        "a trailing slash": ("Write", write(f"{folder}/plan/")),
        "the folder itself": ("Write", write(folder)),
        "beside it": ("Write", write(kit.workspace / "plan.md")),
        "a sibling named like it": ("Write", write(
            kit.workspace / f"{OUTPUTS}-old" / "plan.md")),
        "the Workspace itself": ("Edit", edit(kit.workspace)),
        "a field it does not know": ("Write", write(folder / "plan.md",
                                                    mode="append")),
        "a read": ("Read", {"file_path": str(folder / "plan.md")}),
        "a shell command": ("Bash", {"command": f"touch {folder}/plan.md"}),
    }[case]
    assert decided(kit.ask(tool, input)) == ("no_turn", deny(NO_TURN))


def test_with_no_workspace_given_nothing_is_allowed_so(tmp_path):
    kit = Kit(tmp_path, workspace=None)
    asked = kit.ask("Write", write(kit.workspace / OUTPUTS / "plan.md"))
    assert decided(asked) == ("no_turn", deny(NO_TURN))


def test_once_stopped_it_is_denied_as_everything_is(kit):
    kit.guardrails.stop()
    asked = kit.ask("Write", write(kit.workspace / OUTPUTS / "plan.md"))
    assert decided(asked)[0] == STOPPED


def test_in_a_turn_the_rest_still_asks(kit):
    with kit.guardrails.turn():
        allowed = kit.ask("Write", write(kit.workspace / OUTPUTS / "a.md"))
        asked = kit.ask("Write", write(kit.workspace / "a.md"))
        assert decided(allowed) == (OUTPUTS_WRITE, allow())
        assert decided(asked) is None
        assert [each.input["file_path"] for each in
                kit.guardrails.waiting()] == [str(kit.workspace / "a.md")]


# Links: the real path, from the Workspace's real path.


def test_outputs_as_a_link_out_of_the_workspace_asks(kit, tmp_path):
    elsewhere = tmp_path / "Elsewhere"
    elsewhere.mkdir()
    (kit.workspace / OUTPUTS).rmdir()
    os.symlink(elsewhere, kit.workspace / OUTPUTS)
    asked = kit.ask("Write", write(kit.workspace / OUTPUTS / "plan.md"))
    assert decided(asked) == ("no_turn", deny(NO_TURN))


def test_outputs_as_a_link_to_another_folder_inside_asks_too(kit):
    (kit.workspace / "notes").mkdir()
    (kit.workspace / OUTPUTS).rmdir()
    os.symlink(kit.workspace / "notes", kit.workspace / OUTPUTS)
    asked = kit.ask("Write", write(kit.workspace / OUTPUTS / "plan.md"))
    assert decided(asked) == ("no_turn", deny(NO_TURN))


def test_a_file_under_outputs_that_links_out_asks(kit, tmp_path):
    (tmp_path / "Settings.json").write_text("{}")
    os.symlink(tmp_path / "Settings.json",
               kit.workspace / OUTPUTS / "settings.md")
    asked = kit.ask("Edit", edit(kit.workspace / OUTPUTS / "settings.md"))
    assert decided(asked) == ("no_turn", deny(NO_TURN))


def test_a_folder_under_outputs_that_links_out_asks(kit, tmp_path):
    (tmp_path / "Out").mkdir()
    os.symlink(tmp_path / "Out", kit.workspace / OUTPUTS / "out")
    asked = kit.ask("Write", write(kit.workspace / OUTPUTS / "out" / "a.md"))
    assert decided(asked) == ("no_turn", deny(NO_TURN))


def test_a_workspace_reached_by_a_link_is_the_folder_it_leads_to(tmp_path):
    kit = Kit(tmp_path)
    os.symlink(kit.workspace, tmp_path / "Linked")
    given = Kit.__new__(Kit)
    given.guardrails = Guardrails(
        UserSettings(tmp_path / "Settings"), own_tools=OWN,
        unasked=(SEARCH,), turn_limit=600, workspace=tmp_path / "Linked")
    for path in (tmp_path / "Linked" / OUTPUTS / "a.md",
                 kit.workspace / OUTPUTS / "a.md"):
        assert decided(given.guardrails.request(
            "Write", write(path)))[0] == OUTPUTS_WRITE


def test_the_rule_by_itself(tmp_path):
    workspace = str(tmp_path)
    inside = str(tmp_path / OUTPUTS / "a.md")
    assert outputs_write("Write", write(inside), workspace)
    assert outputs_write("Edit", edit(inside), workspace)
    assert not outputs_write("Read", {"file_path": inside}, workspace)
    assert not outputs_write("Write", {"content": "x"}, workspace)
    assert not outputs_write("Write", {"file_path": 7}, workspace)


def test_a_grant_still_covers_what_it_covers_elsewhere(kit):
    path = str(kit.workspace / "plan.md")
    kit.settings.add_grants([Grant("Write", path)])
    assert decided(kit.ask("Write", write(path))) == ("grant", allow())
