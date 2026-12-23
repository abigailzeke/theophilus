"""The Provider port's adapter for Claude Code, for what a submission opens
a conversation with: it follows the message's words and its files after a
blank line, in the run that begins the session's conversation and in no
other. A run Claude Code found no conversation for is the one it began.
Replayed through the fake runner of test_claude_code.py."""

from dataclasses import replace

import pytest

from test_claude_code import LATER, FakeRunner, provider, recorded
from test_claude_code_files import PIER
from theophilus.adapters.outbound.claude_code import as_message, opened
from theophilus.ports.provider import CallFailed, Submission, Unavailable

OPENING = ("Open in the work queue: item 2 (review): Is this map ready to "
           "print?\nOpen in the work queue: item 3 (answer): Which night?")
FIRST = replace(LATER, opening=OPENING)
MISSING = "message-resume-not-found"


def given(submission, *names):
    """The input of each start of the adapter's run of submission."""
    runner = FakeRunner(*(recorded(name) for name in names))
    provider(runner).submit(submission)
    return [input for _, input, _ in runner.starts]


def test_the_message_that_begins_a_conversation_is_followed_by_it():
    tried, begun = given(FIRST, MISSING, "message-resumed")
    assert tried == LATER.text
    assert begun == f"{LATER.text}\n\n{OPENING}"


def test_a_message_of_a_conversation_begun_is_given_its_words_alone():
    assert given(FIRST, "message-resumed") == [LATER.text]


def test_it_comes_after_the_files_the_message_carries():
    sent = replace(FIRST, attachments=(PIER,))
    tried, begun = given(sent, MISSING, "message-resumed")
    assert tried.startswith(f"{LATER.text}\n\nFile: {PIER.path}")
    assert begun == f"{tried}\n\n{OPENING}"


def test_with_nothing_to_open_with_the_message_is_as_it_is():
    assert Submission("s", "", "Words.").opening == ""
    assert given(LATER, MISSING, "message-resumed") == [LATER.text] * 2
    assert opened("Words.\n", "") == "Words.\n"


def test_words_that_read_as_a_command_are_still_marked_as_a_message():
    tried, begun = given(replace(FIRST, text="/clear"), MISSING,
                         "message-resumed")
    assert tried == as_message("/clear") != "/clear"
    assert begun == f"{tried}\n\n{OPENING}"


def test_a_message_that_never_reached_the_model_is_told_it_again():
    # The run that failed left no conversation, so the next begins it.
    runner = FakeRunner(recorded(MISSING), recorded(MISSING),
                        recorded(MISSING), recorded("message-resumed"))
    made = provider(runner)
    with pytest.raises((Unavailable, CallFailed)):
        made.submit(FIRST)
    made.submit(FIRST)
    assert [input.endswith(OPENING) for _, input, _ in runner.starts] == [
        False, True, False, True]
