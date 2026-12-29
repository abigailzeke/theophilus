"""modules.json, which an install writes and Theophilus reads once: the
services installed with it, each with its ID, its title, its address and the
folder of its clients' keys, and with a sentence of what it keeps where it has
one. A file with a fault that leaves nothing to rest on gives no module at
all, by one word for why; and a module whose ID the rule
of names refuses, or whose keys' folder can be no path, is left out by itself,
which is told by its ID and a word for why, with the others left standing.
Every ID, title and address here is drawn at random."""

import json

import pytest

from module_support import drawn, entry_of
from theophilus.module_list import Module, ModulesRefused, modules_in
from theophilus.plain_text import LINE_LENGTH


@pytest.fixture
def path(tmp_path):
    return tmp_path / "modules.json"


def listed(path, *entries, version=1, **members):
    path.write_text(json.dumps(
        {"version": version, "modules": list(entries), **members}))
    return path


def nobody_is_left_out(id, reason):
    raise AssertionError(f"{id} was left out: {reason}")


def test_each_module_is_read_whole_in_the_order_of_the_list(path):
    entries = [entry_of(clients=f"/keys/{at}") for at in range(3)]
    assert modules_in(listed(path, *entries), nobody_is_left_out) == tuple(
        Module(each["id"], each["title"], each["address"], each["clients"])
        for each in entries)


def test_a_module_may_say_what_it_keeps_in_a_sentence(path):
    said = f"The {drawn()} keeps the user's {drawn()}."
    longest = "x" * LINE_LENGTH
    assert [each.keeps for each in modules_in(listed(
        path, entry_of(keeps=said), entry_of(), entry_of(keeps=longest)),
        nobody_is_left_out)] == [said, "", longest]


def test_a_list_of_none_has_none(path):
    assert modules_in(listed(path), nobody_is_left_out) == ()


def test_what_a_later_release_adds_to_an_entry_or_the_file_is_read_past(path):
    entry = entry_of()
    [module] = modules_in(
        listed(path, {**entry, drawn(): 1}, **{drawn(): []}),
        nobody_is_left_out)
    assert module.id == entry["id"]


def refused(path):
    with pytest.raises(ModulesRefused) as error:
        modules_in(path, nobody_is_left_out)
    assert str(error.value) == error.value.reason
    return error.value.reason


def test_a_file_that_is_missing_is_refused(path):
    assert refused(path) == "missing"


@pytest.mark.parametrize("held", [
    b"", b"{", b"\xff\xfe", b"[]", b"null", b'{"modules": []}',
    b'{"version": 1}', b'{"version": 0, "modules": []}',
    b'{"version": "1", "modules": []}', b'{"version": true, "modules": []}',
    b'{"version": 1, "modules": {}}', b'{"version": 1, "modules": [1]}',
    b"[" * 200_000],
    ids=["empty", "cut short", "no text", "a list", "null", "no version",
         "no modules", "version 0", "a version that is text",
         "a version that is true", "modules that are no list",
         "a module that is no object", "one nested without end"])
def test_a_file_that_is_no_list_of_modules_cannot_be_read(path, held):
    path.write_bytes(held)
    assert refused(path) == "cannot_read"


@pytest.mark.parametrize("member", ["title", "address", "clients"])
@pytest.mark.parametrize("held", [None, "", "  ", 1, ["x"]])
def test_a_module_that_lacks_what_it_is_reached_by_cannot_be_read(
        path, member, held):
    assert refused(listed(path, entry_of(), {
        **entry_of(), member: held})) == "cannot_read"
    lacking = entry_of()
    del lacking[member]
    assert refused(listed(path, lacking)) == "cannot_read"


@pytest.mark.parametrize("member", ["title", "keeps"])
@pytest.mark.parametrize("held", [
    None, "", "  ", 1, ["x"], "one\ntwo", "one\u2028two", "one\n", "\ud83d x",
    "x \udc80", "x" * (LINE_LENGTH + 1)],
    ids=["null", "empty", "blank", "a number", "a list", "two lines",
         "two by a separator", "a line's end", "the first half of a pair",
         "the second half", "one too long"])
def test_what_the_agent_reads_of_a_module_is_a_line_or_cannot_be_read(
        path, member, held):
    """Half of a surrogate pair among it, which JSON can write and UTF-8
    cannot: it would end the message that the agent is told of it with."""
    assert refused(listed(path, entry_of(), {
        **entry_of(), member: held})) == "cannot_read"


def test_a_file_that_the_system_does_not_let_be_read_cannot_be_read(path):
    path.mkdir()
    assert refused(path) == "cannot_read"


def test_a_file_of_a_newer_version_is_refused_whatever_else_it_holds(path):
    path.write_text('{"version": 2, "services": []}')
    assert refused(path) == "newer_version"


def test_one_id_named_twice_is_refused(path):
    one = entry_of()
    assert refused(listed(path, one, entry_of(), {
        **entry_of(), "id": one["id"]})) == "named_twice"


@pytest.mark.parametrize("one, other", [
    ("Lamp", "lamp"), ("lamp-oil", " lamp-oil "), ("lamp.oil", "lamp_oil"),
    ("straße", "STRASSE")])
def test_two_ids_that_a_tools_name_cannot_tell_apart_are_one_id(
        path, one, other):
    assert refused(listed(path, {**entry_of(), "id": one},
                          {**entry_of(), "id": other})) == "named_twice"


@pytest.mark.parametrize("id, reason", [
    ("two__underscores", "named_with_two_underscores"),
    ("two..dots", "named_with_two_underscores"),
    ("theophilus", "named_like_the_tool_server"),
    ("Theophilus", "named_like_the_tool_server"),
    ("claude.ai Lamp", "named_like_a_connector"),
    ("  ", "no_name"), (None, "no_name"), (7, "no_name")])
def test_a_module_whose_id_is_refused_is_left_out_by_itself_and_told_once(
        path, id, reason):
    before, after = entry_of(), entry_of()
    told = []
    modules = modules_in(listed(path, before, {**entry_of(), "id": id},
                                after), lambda *left: told.append(left))
    assert [each.id for each in modules] == [before["id"], after["id"]]
    assert told == [(id, reason)]


@pytest.mark.parametrize("folder", ["/keys/\0", "/keys/\ud83d",
                                    "/keys/\ude00"],
                         ids=["a NUL", "the first half of a pair",
                              "the second half"])
def test_a_module_whose_keys_can_be_at_no_path_is_left_out_by_itself(
        path, folder):
    """While whatever a path can be is taken as it is, and is there or not: the
    last of these is how a name that is no text is written, which Linux can
    have."""
    stand = [entry_of(clients=each) for each in (
        "no such", "/two\nlines", "/läs/\U0001f511", "/\udc80")]
    none, told = entry_of(clients=folder), []
    modules = modules_in(listed(path, *stand[:2], none, *stand[2:]),
                         lambda *left: told.append(left))
    assert [(each.id, each.clients) for each in modules] == [
        (each["id"], each["clients"]) for each in stand]
    assert told == [(none["id"], "no_path")]
