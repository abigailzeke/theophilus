"""The command keeps: one sentence of what the service keeps for the user, each
thing by what the tool that has it calls it, so that whoever tells an agent of
the service holds none of these words. It needs no service, and no folder."""

import json

import pytest

from hudson import composition
from support import made_up


def said(done):
    """The one line that the command gave, with nothing beside it."""
    assert (done.returncode, done.stderr) == (0, b"")
    line, end = done.stdout.decode().split("\n")
    assert end == ""
    return line


def test_it_says_what_the_tools_that_ship_keep(service):
    line = said(service.run("keeps"))
    assert line == "Hudson keeps the user's Scratch pad and Planner."
    assert not service.folder.exists()


def test_it_says_the_same_while_the_service_runs(service):
    before = said(service.run("keeps"))
    service.start()
    assert said(service.run("keeps")) == before


def test_a_collection_that_is_added_is_said_by_its_title_alone(
        service, source):
    """By one file more, and no line of code."""
    made = made_up()
    (source / "hudson" / "core" / "collections" / f"{made.id}.json"
     ).write_text(json.dumps(made.data))
    line = said(service.run("keeps", PYTHONPATH=str(source)))
    assert made.data["title"] in line and "Planner" in line
    assert made.data["title"] not in said(service.run("keeps"))


@pytest.mark.parametrize("tools, named", [
    ([["Lamp"]], "Lamp"),
    ([["Lamp"], ["Oil"]], "Lamp and Oil"),
    ([["Lamp"], ["Oil", "Two wicks"]], "Lamp, Oil and Two wicks")])
def test_the_things_kept_are_said_as_a_sentence(
        monkeypatch, capsys, tmp_path, tools, named):
    class Keeps:
        def __init__(self, *things):
            self.keeps = lambda: things
    monkeypatch.setattr(composition, "_tools",
                        lambda store: [Keeps(*each) for each in tools])
    assert composition.main(["keeps"], {composition.DIR: str(tmp_path)}) == 0
    assert capsys.readouterr() == (
        f"{composition.PRODUCT} keeps the user's {named}.\n", "")


def test_a_definition_that_is_refused_is_said_and_nothing_is_kept(
        service, source):
    (source / "hudson" / "core" / "collections" / "wrong.json"
     ).write_text("{")
    done = service.run("keeps", PYTHONPATH=str(source))
    assert (done.returncode, done.stdout) == (1, b"")
    assert b"wrong.json" in done.stderr
