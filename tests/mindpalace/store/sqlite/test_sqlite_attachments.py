"""The SQLite adapter's own part in attachments: a message with no words
is kept in the messages table, whose rule that a text is not empty stands,
as one fixed text of white space that no other message is given, and read
back as the empty text inside the adapter alone; every read of
messages, a page of them among them, is one statement, with each
message's attachments; and the attachments that wait for their message
are read through an index of their own, and not by a scan of all there
have been."""

from datetime import datetime, timedelta, timezone

import pytest

from mindpalace.errors import WriteRefusedError
from mindpalace.store.sqlite import driver, record, schema

NOON = datetime(2026, 12, 7, 12, 0, tzinfo=timezone(timedelta(hours=8)))


def said(unit, text, n=0, sender="user"):
    return unit.add_message("s", NOON + timedelta(minutes=n), sender, text,
                            None, f"c-{n}" if sender == "user" else None)


def test_no_words_are_kept_as_one_fixed_white_space_and_read_back_empty(
        store):
    assert record.NO_WORDS and not record.NO_WORDS.strip()
    with store.write() as unit:
        id = said(unit, "")
        said(unit, " Words, with white space round them. ", 1)
    assert store.inspect("SELECT text FROM messages ORDER BY id") == [
        (record.NO_WORDS,), (" Words, with white space round them. ",)]
    with store.read() as unit:
        assert unit.messages([id])[0].text == ""
    # The check on the table stands: the empty text itself is refused.
    with pytest.raises(WriteRefusedError, match=r"\(messages_text\)$"):
        with store.write() as unit, driver.translated():
            unit._rows("INSERT INTO messages (session, time, sender, text) "
                       "VALUES ('s', '2026-12-07T12:00:00.000+08:00', "
                       "'user', '')")


@pytest.mark.parametrize("text", [
    record.NO_WORDS, "  ", "\t\n", "\r\x0b\x0c", "\u3000", "\u00a0\u2003"],
    ids=["no-words", "spaces", "tab-and-line", "breaks", "ideographic",
         "no-break-and-em"])
def test_a_text_of_white_space_alone_is_refused_as_never_kept(store, text):
    with pytest.raises(WriteRefusedError) as refused:
        with store.write() as unit:
            said(unit, text)
    assert str(refused.value) == (
        f"{schema.ADAPTER_RULES['messages_words']} (messages_words)")
    assert store.inspect("SELECT count(*) FROM messages") == [(0,)]


def statements(store, read):
    """The statements one read runs, each as SQLite traces it, with what
    the read gives."""
    seen = []
    with store.read() as unit:
        store._connection.set_trace_callback(seen.append)
        try:
            given = read(unit)
        finally:
            store._connection.set_trace_callback(None)
    return seen, given


@pytest.mark.parametrize("read", [
    lambda unit: unit.latest_messages(100),
    lambda unit: unit.latest_messages(3, before=6),
    lambda unit: unit.session_messages("s"),
    lambda unit: unit.messages(range(1, 9)),
    lambda unit: unit.message_by_conversation_id("c-2"),
], ids=["latest", "a-page-before", "session", "by-ids", "by-conversation-id"])
def test_every_read_of_messages_is_one_statement_with_their_attachments(
        store, read):
    with store.write() as unit:
        for n in range(4):
            for each in ("a", "b"):
                unit.add_attachment(f"f-{n}{each}", "sent", None,
                                    f"uploads/f-{n}{each}.jpg", "Quay.jpg",
                                    "image/jpeg", 10, 4, 3, NOON)
            unit.join_message([f"f-{n}b", f"f-{n}a"], said(unit, "Look.",
                                                           2 * n))
            said(unit, "Seen.", 2 * n + 1, "agent")
    seen, given = statements(store, read)
    assert len(seen) == 1 and seen[0].lstrip().upper().startswith("SELECT")
    given = given if isinstance(given, tuple) else (given,)
    assert given and all(
        [a.id for a in message.attachments] == (
            [f"f-{message.id // 2}b", f"f-{message.id // 2}a"]
            if message.sender == "user" else [])
        for message in given)


@pytest.mark.parametrize("read, plan", [
    (lambda unit: unit.turn_attachments("c-1"),
     ["SEARCH attachments USING INDEX attachments_unattached (turn=?)"]),
    (lambda unit: unit.unattached_attachments(NOON + timedelta(days=1)),
     ["SCAN attachments USING INDEX attachments_unattached",
      "USE TEMP B-TREE FOR ORDER BY"]),
], ids=["a-turns", "the-old"])
def test_the_unattached_are_read_through_their_own_index(store, read, plan):
    # Each read's own statement, as SQLite traces it with its values,
    # planned on a table whose attached rows outnumber the rest.
    with store.write() as unit:
        id = said(unit, "Look.")
        for n in range(200):
            unit.add_attachment(f"f-{n}", "sent", None, f"uploads/f-{n}.jpg",
                                "Quay.jpg", "image/jpeg", 10, None, None,
                                NOON)
        unit.join_message([f"f-{n}" for n in range(199)], id)
        unit.add_attachment("p-1", "presented", "c-1", "outputs/notes.md",
                            "notes.md", "text/markdown", 10, None, None, NOON)
    [statement], given = statements(store, read)
    assert [attachment.id for attachment in given] == (
        ["p-1"] if "turn" in plan[0] else ["f-199", "p-1"])
    with store.read() as unit:
        assert [row[-1] for row in unit._rows(
            f"EXPLAIN QUERY PLAN {statement}")] == plan
