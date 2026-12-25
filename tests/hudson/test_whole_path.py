"""The whole path, as a user has it: python -m hudson in a process of its
own, and the SDK's client, which writes a page, reads it, edits it by
passages, and finds it as it was after a stop and after a kill. The page, its
edits and its words are drawn at random."""

import random
import signal

import pytest

from support import EDIT, READ, drawn, seeds


def an_edit(chance, text, seed):
    """An edit of a passage that is in the text once, and what it leaves."""
    while True:
        start = chance.randrange(len(text))
        old = text[start:start + chance.randint(1, 60)]
        if text.find(old) == start and text.find(old, start + 1) < 0:
            new = drawn(seed, chance.randint(0, 40))
            return {"old": old, "new": new}, \
                text[:start] + new + text[start + len(old):]


@pytest.mark.parametrize("seed", seeds(3))
@pytest.mark.parametrize("how", [signal.SIGTERM, signal.SIGKILL])
def test_a_page_is_written_read_edited_and_there_after_a_restart(
        service, how, seed):
    chance = random.Random(seed)
    agent = service.start().agent
    assert agent.call(READ) == {"text": "", "revision": 0, "changed": None,
                                "room": 20_000}

    page = drawn(seed, chance.randint(200, 9_000))
    assert agent.call(EDIT, {"whole": {"text": page, "revision": 0}}) == {
        "revision": 1, "room": 20_000 - len(page), "was": ""}
    assert agent.call(READ)["text"] == page

    edits, left = [], page
    for number in range(chance.randint(1, 20)):
        edit, left = an_edit(chance, left, seed + number)
        edits.append(edit)
    assert agent.call(EDIT, {"edits": edits}) == {
        "revision": 2, "room": 20_000 - len(left)}

    line = drawn(seed - 1, 30).strip("\n") or "a line"
    assert agent.call(EDIT, {"add": line})["revision"] == 3
    left += ("" if left.endswith("\n") else "\n") + line
    before = agent.call(READ)
    assert (before["text"], before["revision"]) == (left, 3)

    assert service.end(how) == (0 if how is signal.SIGTERM else -how)
    assert service.start().agent.call(READ) == before
