"""read_episode: an episode and the messages it came from, word for word, in
pages that never pass a result's limit."""

import base64
import json

import pytest

from palace.core import cursors
from palace.core.failures import Failure
from support import (
    named,
    pages_of,
    person,
    record,
    said,
    size_of,
    told,
)


def _refused(call, **given):
    with pytest.raises(Failure) as failure:
        call(**given)
    return failure.value.kind, failure.value.message


def _messages(pages):
    return [row for page in pages for row in page["messages"]["rows"]]


def _pages(memory, id="episode:1"):
    """Every page, each held to the limit and with the one episode."""
    pages = [memory.read_episode(id)]
    while cursor := pages[-1]["messages"]["next"]:
        assert len(pages) < 50
        pages.append(memory.read_episode(id, cursor))
    for page in pages:
        assert size_of(page) <= 32_000 and page["messages"]["rows"]
        assert page["episode"] == pages[0]["episode"]
    return pages


def test_an_episode_is_given_with_the_messages_it_came_from(agent, memory,
                                                            database):
    """In the order of the log, as they were recorded, and no other."""
    note = {"name": "plan.pdf", "media_type": "application/pdf"}
    given = [said("1", "We took\nthe \"Petrel\"", attachments=[note]),
             said("2", "Not this", sender="agent", name="Leo"),
             said("3", "It was late", time="2026-12-06T18:15:00.000-05:00")]
    for each in given:
        memory.record_message(**each)
    told(database, "The ferry was late.", messages=(3, 1),
         mentions=("the Petrel",))
    held = agent.call("read_episode", id="episode:1").held
    [listed] = agent.call("list_episodes").held["rows"]
    assert held == {"episode": listed, "messages": {"rows": [{
        "id": f"message:{each['key']}", "time": each["time"],
        "sender": "user", "name": "Ines", "text": each["text"],
        "cut": False, "attachments": each.get("attachments", [])}
        for each in (given[0], given[2])], "next": None}}
    assert held["episode"]["mentions"] == named("the Petrel")


@pytest.mark.parametrize("length, cut", [(8_000, False), (8_001, True),
                                         (100_000, True)])
def test_a_message_longer_than_two_thousand_tokens_is_cut(memory, database,
                                                          length, cut):
    """And read_message gives the whole of it."""
    text = ("ab c" * 25_000)[:length]
    record(memory, text)
    told(database)
    [page] = _pages(memory)
    [row] = page["messages"]["rows"]
    assert (row["text"], row["cut"]) == (text[:8_000], cut)
    first = memory.read_message(row["id"])
    assert "".join(memory.read_message(row["id"], part)["message"]["text"]
                   for part in range(1, first["parts"] + 1)) == text


def test_an_episode_of_more_messages_than_a_page_holds(memory, database):
    texts = [f"Message {place}" for place in range(70)]
    record(memory, *texts)
    told(database, messages=range(70, 0, -1))
    pages = _pages(memory)
    assert [len(page["messages"]["rows"]) for page in pages] == [30, 30, 10]
    assert [row["text"] for row in _messages(pages)] == texts


def test_thirty_messages_just_fill_a_page(memory, database):
    record(memory, *map(str, range(30)))
    told(database, messages=range(1, 31))
    assert len(_pages(memory)) == 1


@pytest.mark.parametrize("character, a_page", [("a", 3), ('"', 1),
                                               ("\x01", 1)])
def test_a_page_ends_before_the_message_that_would_pass_the_limit(
        memory, database, character, a_page):
    """Each is there once, and is cut no sooner than at the page's end."""
    record(memory, *[character * 9_000] * 7)
    told(database, messages=range(1, 8))
    pages = _pages(memory)
    assert {len(page["messages"]["rows"]) for page in pages[:-1]} == {a_page}
    rows = _messages(pages)
    assert [row["id"] for row in rows] == [f"message:{place}"
                                           for place in range(1, 8)]
    assert all(row["cut"] for row in rows)
    if character != "\x01":
        assert all(len(row["text"]) == 8_000 for row in rows)
    else:
        assert all(size_of(page) > 31_900 for page in pages)


def test_the_largest_episode_has_room_for_the_largest_message(memory,
                                                              database):
    """Of twelve names, the two parties' written with six characters for each
    one, beside messages whose names and attachments are all written so. What
    the things are is then given by its beginning, with a mark that says so,
    and never as not known."""
    largest = [{"name": "\x01" * 255, "media_type": "\x01" * 100}] * 10
    # All six from one sender, so that they leave the same room.
    for place in range(7):
        memory.record_message(**said(
            str(place), "\x01" * 9_000, name="\x01" * 200,
            sender="agent" if place < 6 else "user", attachments=largest))
    people = [person(database, f"{place}" + '"' * 199) for place in range(10)]
    for mentions in (0, 5, 10):
        names = [f"{mentions:02}{place}" + "\\" * 197
                 for place in range(mentions)]
        id = told(database, '"' * 500, messages=range(1, 7), about=(
            1, 2, *people[:10 - mentions]), mentions=names,
            things=dict.fromkeys(names, '"' * 100),
            told_from="2026-12-07T10:00", told_to="2026-12-07T11:00")
        pages = _pages(memory, id)
        given = {each["what"] for each in pages[0]["episode"]["mentions"]}
        if mentions == 10:
            [what] = given
            assert what[-1] == "\u2026" and {*what[:-1]} == {'"'}
            assert 30 < len(what) < 100
        else:
            assert given == ({'"' * 100} if mentions else set())
        assert len(pages) == 6
        assert [row["id"] for row in _messages(pages)] == [
            f"message:{place}" for place in range(1, 7)]
        for page in pages:
            [row] = page["messages"]["rows"]
            assert row["text"] and row["cut"] and size_of(page) > 31_900


def test_what_a_thing_is_is_given_whole_beside_every_other_message(
        memory, database):
    """And in the same episode's row wherever else it is given."""
    largest = [{"name": "\x01" * 255, "media_type": "\x01" * 100}] * 9
    memory.record_message(**said("a", "\x01" * 9_000, attachments=largest))
    names = [f"{place}" + '"' * 199 for place in range(10)]
    told(database, '"' * 500, mentions=names,
         things=dict.fromkeys(names, '"' * 100))
    [page] = _pages(memory)
    assert page["episode"] == memory.list_episodes()["rows"][0]
    assert page["episode"]["mentions"] == named(*(
        (name, '"' * 100) for name in names))


def test_a_message_that_just_fits_beside_the_episode_is_given_whole(
        memory, database):
    """And one that is longer by a character is cut, and given all the
    same: no page is left empty."""
    largest = [{"name": "\x01" * 255, "media_type": "\x01" * 100}] * 10

    def texts(*given):
        first = memory.record_message(**said(
            f"{given}", given[0], attachments=largest))["message_id"]
        for text in given[1:]:
            memory.record_message(**said(text, text, attachments=largest))
        number = int(first.split(":")[1])
        return told(database, messages=range(number, number + len(given)))

    # Of characters written as six, and then of quotes, so that the room ends
    # before two thousand tokens do.
    [row] = _messages(_pages(memory, texts("\x01" * 8_000)))
    edge = 6 * len(row["text"]) // 2
    assert row["cut"] is True and edge < 8_000
    rows = _messages(_pages(memory, texts(*(
        '"' * length + "a" * odd for length in range(edge - 6, edge + 6)
        for odd in (0, 1)))))
    assert len(rows) == 24
    assert [row["cut"] for row in rows] == sorted(row["cut"] for row in rows)
    assert {row["cut"] for row in rows} == {False, True}


@pytest.mark.parametrize("id, kind", [
    ("episode:2", "unknown_record"), (f"episode:{2 ** 63}", "unknown_record"),
    ("message:1", "invalid_argument"), ("1", "invalid_argument"),
    ("episode:0", "invalid_argument"), ("episode:01", "invalid_argument")])
def test_an_id_that_no_episode_has_is_refused(memory, database, id, kind):
    record(memory, "a")
    told(database)
    met, message = _refused(memory.read_episode, id=id)
    assert met == kind and "list_episodes" in message


def test_a_cursor_goes_on_with_its_own_episode_alone(memory, database):
    record(memory, *["harbour"] * 40)
    for _ in range(31):
        told(database, messages=range(1, 41))
    cursor = memory.read_episode("episode:1")["messages"]["next"]
    listed = pages_of(memory.list_episodes)[0]["next"]
    for call, given in (
            (memory.read_episode, {"id": "episode:2", "cursor": cursor}),
            (memory.read_episode, {"id": "episode:1", "cursor": listed}),
            (memory.read_episode, {"id": "episode:1",
                                   "cursor": memory.search_text("harbour")[
                                       "next"]}),
            (memory.read_episode, {"id": "episode:1", "cursor": "abc"}),
            (memory.read_episode, {"id": "episode:1",
                                   "cursor": "A" + cursor[1:]}),
            (memory.list_episodes, {"cursor": cursor})):
        assert _refused(call, **given)[0] == "invalid_argument"


@pytest.mark.parametrize("held, found", [
    ([["message", 40, 30]], 10), ([["message", 0, 39]], 1),
    ([["message", 40, 40]], 0), ([["message", 40, 2 ** 63 - 1]], 0),
    ([["message", 40, -1]], None), ([["message", 40, 2 ** 63]], None),
    ([["episode", 40, 1]], None), ([], None)])
def test_what_a_forged_cursor_holds_is_checked(memory, database, held,
                                               found):
    record(memory, *["harbour"] * 40)
    told(database, messages=range(1, 41))
    written = json.dumps(held, separators=(",", ":"))
    digest = cursors._digest(["read_episode", "episode:1"], written)
    forged = base64.urlsafe_b64encode(digest + written.encode()).decode()
    if found is None:
        assert _refused(memory.read_episode, id="episode:1", cursor=forged
                        )[0] == "invalid_argument"
    else:
        page = memory.read_episode("episode:1", forged)["messages"]
        assert (len(page["rows"]), page["next"]) == (found, None)
