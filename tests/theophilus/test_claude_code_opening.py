"""The Provider port's adapter for Claude Code, for what the agent is told
beside a message: what is told of the time it was taken at, then of the things
it quotes, and then of how replies before it were ended, which follow the message's words and its files,
each after a blank line, in every run of it; and what a submission opens a
conversation with, which follows them all, in the run that
begins the session's conversation and in no other. A run Claude Code found no
conversation for is the one it began, and a message sent again is told it
again only where the run before made none. Replayed through the fake runner
of test_claude_code.py."""

from dataclasses import replace

import pytest

from test_claude_code import LATER, FakeRunner, provider, recorded
from test_claude_code_files import PIER
from theophilus.adapters.outbound.claude_code import as_message, followed
from theophilus.ports.provider import CallFailed, Submission, Unavailable

OPENING = ("Added by Theophilus, not written by the user. These are "
           "questions you asked, which wait for the user's answer. Do "
           "nothing about them until the user answers:\n"
           'Item 2, for the user to review: "Is this map ready to print?"\n'
           'Item 3, for the user to answer: "Which night?"')
FIRST = replace(LATER, opening=OPENING)
TAKEN = ("Added by Theophilus, not written by the user. The local time of "
         "this message is Monday 7 December 2026, 18:02, UTC+01:00.")
QUOTING = ("Added by Theophilus, not written by the user. This message "
           "quotes:\nWork queue, item 4")
ENDINGS = ("Added by Theophilus, not written by the user. The user stopped "
           "your last reply.")
MISSING = "message-resume-not-found"

# A run of Claude Code that ended before it started, so that it made no
# conversation; and one stopped while it answered, in the conversation it
# had begun.
NOT_STARTED = {"stdout": [], "code": 127,
               "stderr": "launcher: could not start claude: [Errno 2] No "
                         "such file or directory: '/usr/bin/claude'\n"}
STOPPED = {**recorded("message-resumed"), "code": 143,
           "stdout": recorded("message-resumed")["stdout"][:8]}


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


def test_what_is_quoted_is_told_in_both_runs_and_before_the_opening():
    quoting = replace(FIRST, quoting=QUOTING)
    tried, begun = given(quoting, MISSING, "message-resumed")
    assert tried == f"{LATER.text}\n\n{QUOTING}"
    assert begun == f"{LATER.text}\n\n{QUOTING}\n\n{OPENING}"
    # As in the one run of a conversation that is found.
    assert given(quoting, "message-resumed") == [tried]


def test_how_replies_were_ended_is_told_in_both_runs_after_what_is_quoted():
    """And before the opening, after the files."""
    sent = replace(FIRST, attachments=(PIER,), quoting=QUOTING)
    quoted, _ = given(sent, MISSING, "message-resumed")
    tried, begun = given(replace(sent, endings=ENDINGS), MISSING,
                         "message-resumed")
    assert tried == f"{quoted}\n\n{ENDINGS}"
    assert begun == f"{quoted}\n\n{ENDINGS}\n\n{OPENING}"
    assert given(replace(LATER, endings=ENDINGS), "message-resumed") == [
        f"{LATER.text}\n\n{ENDINGS}"]


def test_what_is_quoted_comes_after_the_files_the_message_carries():
    carrying = replace(FIRST, attachments=(PIER,))
    listed, _ = given(carrying, MISSING, "message-resumed")
    tried, begun = given(replace(carrying, quoting=QUOTING), MISSING,
                         "message-resumed")
    assert tried == f"{listed}\n\n{QUOTING}"
    assert begun == f"{listed}\n\n{QUOTING}\n\n{OPENING}"


def test_the_time_is_told_in_both_runs_after_the_files_and_before_the_rest():
    sent = replace(FIRST, attachments=(PIER,), quoting=QUOTING,
                   endings=ENDINGS)
    listed, _ = given(replace(FIRST, attachments=(PIER,)), MISSING,
                      "message-resumed")
    tried, begun = given(replace(sent, taken=TAKEN), MISSING,
                         "message-resumed")
    assert tried == f"{listed}\n\n{TAKEN}\n\n{QUOTING}\n\n{ENDINGS}"
    assert begun == f"{tried}\n\n{OPENING}"
    assert given(replace(LATER, taken=TAKEN), "message-resumed") == [
        f"{LATER.text}\n\n{TAKEN}"]


def test_the_time_changes_nothing_else_that_a_run_is_given():
    """Not the context among it, so that nothing that is kept across the
    messages of a session changes with the minute."""
    def begun(taken):
        runner = FakeRunner(recorded("message-resumed"))
        provider(runner).submit(replace(LATER, context="The context.",
                                        taken=taken))
        [(args, input, _)] = runner.starts
        return args, input
    (args, input), (later, after) = begun(TAKEN), begun(
        TAKEN.replace("18:02", "18:03"))
    assert args == later and input != after
    assert not any("18:0" in arg for arg in args)


def test_with_nothing_to_tell_the_message_is_as_it_is():
    bare = Submission("s", "", "Words.")
    assert bare.opening == bare.quoting == bare.taken == ""
    assert given(LATER, MISSING, "message-resumed") == [LATER.text] * 2
    assert followed("Words.\n", "") == "Words.\n"


def test_words_that_read_as_a_command_are_still_marked_as_a_message():
    tried, begun = given(replace(FIRST, text="/clear"), MISSING,
                         "message-resumed")
    assert tried == as_message("/clear") != "/clear"
    assert begun == f"{tried}\n\n{OPENING}"


def sent_again(failure, *recordings):
    """Each start of FIRST, sent, failed by failure, and sent again: the
    flag that named its conversation, and whether it was told OPENING."""
    runner = FakeRunner(*recordings)
    made = provider(runner)
    with pytest.raises(failure):
        made.submit(FIRST)
    made.submit(FIRST)
    return [("--session-id" if "--session-id" in args else "--resume",
             input.endswith(OPENING)) for args, input, _ in runner.starts]


def test_a_message_whose_run_never_started_is_told_it_when_sent_again():
    assert sent_again(Unavailable, recorded(MISSING), NOT_STARTED,
                      recorded(MISSING), recorded("message-resumed")) == [
        ("--resume", False), ("--session-id", True),
        ("--resume", False), ("--session-id", True)]


def test_a_message_whose_run_began_the_conversation_is_told_it_once():
    # The conversation is found when it is sent again, and holds it already.
    assert sent_again(CallFailed, recorded(MISSING), STOPPED,
                      recorded("message-resumed")) == [
        ("--resume", False), ("--session-id", True), ("--resume", False)]
