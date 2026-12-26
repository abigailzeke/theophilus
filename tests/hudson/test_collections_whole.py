"""The whole path of a collection, as a user has it: one more file in
collections/, python -m hudson in a process of its own, and the SDK's client.
Its words and what is kept of it are drawn at random, and no code changes."""

import asyncio
import base64
import json
import os
import random
import signal

import pytest

from support import (
    CALL,
    EDIT,
    READ,
    Listening,
    Service,
    a_word,
    as_it_lies,
    drawn,
    drawn_line,
    made_up,
    message,
    seeds,
    sent_and_left,
    until,
)

READ_ALL = "read_collection"
SAVE = "save_to_collection"
REMOVE = "remove_from_collection"
MARK = "xanthippe"
THE_DAY = "2026-12-26"


@pytest.fixture
def ships(source):
    """Has a definition ship, and gives where its file is."""
    def ships(made):
        return made.put_into(source / "hudson" / "core" / "collections")
    return ships


@pytest.fixture
def its_service(tmp_path, source):
    """The service, from the copy of the source."""
    service = Service(tmp_path / "hudson", str(source))
    yield service
    service.end(signal.SIGKILL)


@pytest.mark.parametrize("seed", seeds(2))
@pytest.mark.parametrize("how", [signal.SIGTERM, signal.SIGKILL])
def test_two_more_collections_are_two_more_files(its_service, ships, how,
                                                 seed):
    """Each listed, saved to, read by page, by day, by status and by words,
    changed and removed, and as it was after a restart."""
    chance = random.Random(seed)
    both = made_up(chance), made_up(chance)
    for made in both:
        ships(made)
    agent = its_service.start().agent
    listed = {each["id"]: each
              for each in agent.call(READ_ALL)["collections"]}
    before = {}
    for made in both:
        of, there = {"collection": made.id}, listed[made.id]
        assert there["holds"] == made.data["kept"]["holds"]
        assert f"- {made.id}: {there['holds']}" in \
            agent.operations()[SAVE].description
        word = a_word()
        fields = {made.name: f"{word} {drawn_line(seed, 40)}",
                  made.prose: f"{MARK} {drawn(seed + 1, 3_000)}",
                  made.start: f"{THE_DAY}T09:30+08:00"}
        assert agent.call(SAVE, {**of, "fields": fields})["number"] == 1
        agent.call(SAVE, {**of, "fields": {made.name: "another"},
                          "status": made.statuses[1]})
        for asked in ({"day": THE_DAY}, {"words": f"{word.upper()} {MARK}"},
                      {"status": made.statuses[0]}):
            [item] = agent.call(READ_ALL, {**of, **asked})["items"]
            assert item["number"] == 1 and item["prose"] == [made.prose]
            assert MARK not in json.dumps(item)
        assert agent.call(READ_ALL, {**of, "number": 1})["item"][
            "fields"] == fields
        changed = agent.call(SAVE, {
            **of, "number": 1, "status": made.statuses[1],
            "fields": {made.start: None},
            "edits": [{"field": made.prose, "old": MARK, "new": word}]})
        assert changed["was"]["fields"][made.prose] == fields[made.prose]
        assert agent.call(READ_ALL, {**of, "day": THE_DAY}) == {"items": []}
        agent.call(REMOVE, {**of, "number": 2})
        [each] = agent.call(READ_ALL, of)["items"]
        assert each == changed["item"]
        before[made.id] = agent.call(READ_ALL, {**of, "number": 1})

    assert its_service.end(how) == (0 if how is signal.SIGTERM else -how)
    agent = its_service.start().agent
    for made in both:
        of = {"collection": made.id}
        assert agent.call(READ_ALL, {**of, "number": 1}) == before[made.id]
        assert agent.call(SAVE, {**of, "fields": {made.name: "x"}})[
            "number"] == 3


@pytest.mark.parametrize("seed", seeds(2))
def test_a_collection_that_is_shown_is_read_by_the_host_on_its_day(
        its_service, ships, seed):
    """Two files more, and no code. The agent saves to it, and the host has
    its panel, whose icon is the file's, and what is on its day alone, as it
    is then and after a restart."""
    chance = random.Random(seed)
    made = made_up(chance, shown=True)
    ships(made)
    host, agent = its_service.start().host, its_service.agent
    listed = host.panels()[made.id]
    assert listed.title == made.data["title"]
    assert base64.b64decode(listed.icons[0].src.partition(",")[2]) == \
        made.icon
    of, status = {"collection": made.id}, made.shown[0]
    done = {"done": True} if status in made.done else {}
    names = [f"{a_word()} {drawn_line(seed + place, 40)}"
             for place in range(3)]
    for name, start in zip(names, (f"{THE_DAY}T09:30+08:00", THE_DAY,
                                   "2026-12-27")):
        agent.call(SAVE, {**of, "status": status, "fields": {
            made.name: name, made.start: start, made.prose: MARK}})

    def things(*days):
        return [host.read(made.id, day) for day in days]
    first, second = names[0].strip(), names[1].strip()
    assert things(THE_DAY, "2026-12-25") == [[{
        "kind": "schedule", "day": THE_DAY, "total": 2, "groups": [
            {"items": [{"number": 1, "title": first.replace("\t", " "),
                        "time": f"{THE_DAY}T09:30+08:00", **done}]},
            {"title": made.data["shown"]["as"]["untimed"], "items": [
                {"number": 2, "title": second.replace("\t", " "),
                 "time": THE_DAY, **done}]}]}], []]
    agent.call(SAVE, {**of, "number": 1, "fields": {
        made.start: "2026-12-27T09:30+08:00"}})
    agent.call(REMOVE, {**of, "number": 2})
    after = things(THE_DAY, "2026-12-27")
    assert after[0] == [] and after[1][0]["total"] == 2
    assert its_service.end() == 0
    host = its_service.start().host
    assert things(THE_DAY, "2026-12-27") == after


def test_the_host_is_told_of_no_collection_that_it_cannot_list(its_service,
                                                               ships):
    """Though it asks for the address that one with no panel would have: what
    it hears first is of the one that is shown, which changed after it."""
    kept, shown = made_up(), made_up(shown=True)
    ships(kept)
    ships(shown)
    host, agent = its_service.start().host, its_service.agent
    assert kept.id not in host.panels() and shown.id in host.panels()
    with Listening(host, kept.id, shown.id) as listening:
        for made in kept, kept, shown:
            agent.call(SAVE, {"collection": made.id,
                              "fields": {made.name: "x"}})
        until(lambda: listening.heard)
        assert listening.heard == [f"hudson://panels/{shown.id}"]


# What an icon's file is not to be, and what is said of it.
def fifo(icon):
    icon.unlink()
    os.mkfifo(icon)


def linked(icon):
    icon.rename(icon.with_name("elsewhere"))
    icon.symlink_to(icon.with_name("elsewhere"))


def folder(icon):
    icon.unlink()
    icon.mkdir()


@pytest.mark.parametrize("wrong, says", [
    (fifo, "is not a plain file"), (linked, "is not a plain file"),
    (folder, "is not a plain file"),
    (lambda icon: icon.chmod(0o200), "cannot be read"),
    (lambda icon: icon.write_bytes(b" " * 8_193), "more than 8,192 bytes"),
    (lambda icon: icon.unlink(), "is not beside it")])
def test_an_icon_that_is_no_file_of_the_folder_starts_nothing(
        its_service, ships, wrong, says):
    """And keeps nobody waiting: the start ends, and names the definition and
    what is wrong."""
    made = made_up(shown=True)
    file = ships(made)
    wrong(file.with_name(made.data["shown"]["icon"]))
    done = its_service.run("serve")
    [line] = done.stderr.splitlines()
    why = json.loads(line)["facts"]["why"]
    assert done.returncode == 1
    assert why.startswith(f"{file.name}: shown.icon ") and says in why


@pytest.mark.parametrize("wrong, told", [
    (lambda data: data["kept"].update(name="nowhere"), "kept.name is not"),
    (lambda data: data.update(id="scratch-pad"), "its own name is not"),
    (None, "another tool's part")])
def test_a_definition_that_is_wrong_starts_nothing_and_is_named(
        its_service, ships, wrong, told):
    made = made_up()
    if wrong is None:
        made.data["id"] = "scratch-pad"
    file = ships(made)
    if wrong is not None:
        wrong(made.data)
        file.write_text(json.dumps(made.data))
    done = its_service.run("serve")
    [line] = done.stderr.splitlines()
    why = json.loads(line)["facts"]["why"]
    assert done.returncode == 1 and file.name in why and told in why
    assert not its_service.store.exists()


def test_nothing_of_an_item_or_an_argument_is_told(service):
    """In standard error, whether it was saved or refused."""
    agent = service.start().agent
    of = {"collection": "planner"}
    agent.call(SAVE, {**of, "fields": {
        "title": f"see {MARK}", "note": f"{MARK}\n{MARK}"}}, call="toolu_1")
    agent.call(SAVE, {**of, "number": 1, "edits": [
        {"field": "note", "old": f"{MARK}\n", "new": f"not {MARK}"}]})
    assert MARK in str(agent.call(READ_ALL, {**of, "words": MARK}))
    for operation, asked in [
            (READ_ALL, {"collection": MARK}), (READ_ALL, {"words": MARK}),
            (READ_ALL, {**of, "cursor": MARK}),
            (READ_ALL, {**of, "status": MARK}),
            (READ_ALL, {**of, "day": MARK}),
            (SAVE, {**of, "fields": {MARK: MARK}}),
            (SAVE, {**of, "fields": {"title": f"{MARK}\n"}}),
            (SAVE, {**of, "fields": {"title": "x", "when": MARK}}),
            (SAVE, {**of, "number": 1, "edits": [
                {"field": "note", "old": f"no {MARK}", "new": MARK}]}),
            (REMOVE, {**of, "number": 9, MARK: MARK})]:
        result = agent.result(operation, asked)
        assert result.is_error and MARK not in str(result.content)
    agent.call(REMOVE, {**of, "number": 1})
    assert service.end() == 0
    assert MARK.encode() not in b"".join(service.written)
    # A removed item is in the file no more, whoever has its key.
    assert MARK.encode() not in as_it_lies(service.store, service.store_key)


def test_an_item_and_the_page_stand_beside_each_other(service):
    agent = service.start().agent
    agent.call(EDIT, {"add": "the page"})
    agent.call(SAVE, {"collection": "planner", "fields": {"title": "x"}})
    agent.call(REMOVE, {"collection": "planner", "number": 1})
    assert agent.call(READ)["text"] == "the page"


def test_a_save_that_is_sent_at_once_or_whose_caller_goes_is_made_once(
        service):
    agent = service.start().agent
    asked = {"collection": "planner", "fields": {"title": "x"}}

    async def together(client):
        return await asyncio.gather(*(client.call_tool(
            SAVE, asked, meta={CALL: "toolu_1"}) for _ in range(6)))
    answers = [each.structured_content for each in agent.ask(together)]
    assert sorted("already" in each for each in answers) == \
        [False] + [True] * 5
    sent_and_left(service.port, message("tools/call", {
        "name": SAVE, "arguments": asked, "_meta": {CALL: "toolu_2"}}),
        service.key)
    # Whether that one came before this or not, the two are one.
    assert agent.call(SAVE, asked, call="toolu_2")["number"] == 2
    items = agent.call(READ_ALL, {"collection": "planner"})["items"]
    assert [each["number"] for each in items] == [2, 1]
