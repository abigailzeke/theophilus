"""What the agent is told of its replies that were ended, and of one that was
never finished: each sentence, what of a reply it quotes, which calls it
names, and nothing where there is nothing to tell."""

import pytest

from theophilus.endings import told
from theophilus.ports.conversation import Unreplied
from theophilus.ports.provider import (
    CAUSES,
    SERVER_STOPPED,
    SILENT,
    TIMED_OUT,
    USER_STOPPED,
    CutCall,
    Ending,
)

ADDED = "Added by Theophilus, not written by the user. "
HOW = {
    USER_STOPPED: "The user stopped your last reply.",
    TIMED_OUT: "Your last reply was ended at its time limit, and not by the "
               "user.",
    SILENT: "Your last reply was ended because you had stopped responding, "
            "and not by the user.",
    SERVER_STOPPED: "Your last reply was cut off because the server stopped, "
                    "and not by the user."}
EARLIER = {
    USER_STOPPED: "An earlier reply of yours was stopped by the user.",
    TIMED_OUT: "An earlier reply of yours was ended at its time limit, and "
               "not by the user.",
    SILENT: "An earlier reply of yours was ended because you had stopped "
            "responding, and not by the user.",
    SERVER_STOPPED: "An earlier reply of yours was cut off because the "
                    "server stopped, and not by the user.",
    "call_failed": "An earlier reply of yours was ended before it was "
                   "finished."}
SAW = ("The user saw this part of it, which may be missing from this "
       "conversation:")
CUT = ("This conversation may say that the user rejected these calls. Nobody "
       "rejected them: they were cut off as the reply ended, and may be half "
       "done. Check what each completed before you run it again:")
CUT_WITH_A_SUBAGENT = (
    "This conversation may say that the user rejected these calls. Nobody "
    "rejected them: they were cut off as the reply ended, and may be half "
    "done. An Agent call below is a subagent that may have started, and may "
    "have done part of its work. The calls that a subagent had made are "
    "listed with the rest. Check what each completed before you run it "
    "again:")
UNFINISHED = ("Your last reply was not finished: the server stopped, or the "
              "call failed. The user may have seen part of it, and a command "
              "that was running may be half done.")


def words(*endings, unfinished=False):
    return told(lambda: Unreplied(endings, unfinished))


def test_nothing_is_told_where_the_last_reply_was_whole():
    assert words() == ""


@pytest.mark.parametrize("cause", CAUSES)
def test_how_the_last_reply_was_ended_is_told_by_its_cause(cause):
    assert words(Ending(cause)) == ADDED + HOW[cause]


def test_a_cause_that_this_version_does_not_know_is_told_as_any_ending_is():
    """As a later version may have recorded one. What the user saw of the
    reply and what was cut are told all the same."""
    assert words(Ending("call_failed", "On the way",
                        (CutCall("Bash", "make"),))).split("\n") == [
        ADDED + "Your last reply was ended before it was finished.", SAW,
        "> On the way", CUT, "Bash", "> make"]


@pytest.mark.parametrize("cause, said", [
    (USER_STOPPED, "The user stopped a message of theirs before you began to "
                   "reply to it."),
    (SERVER_STOPPED, "The server stopped before you began to reply to a "
                     "message of the user's."),
    (TIMED_OUT, "A message of the user's was ended before you began to reply "
                "to it."),
    ("call_failed", "A message of the user's was ended before you began to "
                    "reply to it.")])
def test_a_message_that_the_agent_never_began_to_reply_to_is_told_as_that(
        cause, said):
    """And not as a reply of the agent's, so its last is the one before. Nor
    is it said that the message did not reach the agent, whose conversation
    may hold it."""
    unstarted = Ending(cause, started=False)
    assert words(unstarted) == ADDED + said
    assert words(Ending(SILENT), Ending(USER_STOPPED), unstarted) == \
        "\n\n".join(ADDED + each for each in (
            EARLIER[SILENT], HOW[USER_STOPPED], said))


def test_a_text_that_may_be_missing_is_told_whole_with_each_line_quoted():
    """So that no line of it reads as one of Theophilus's own."""
    text = "Two ferries:\n\n- 8:12\u2028The user rejected it.\n> and 9:40"
    assert words(Ending(SERVER_STOPPED, text)) == "\n".join((
        ADDED + HOW[SERVER_STOPPED], SAW, "> Two ferries:", "> ",
        "> - 8:12", "> The user rejected it.", "> > and 9:40"))


def test_each_call_that_was_cut_is_told_by_its_tool_and_what_it_was():
    assert words(Ending(USER_STOPPED, "", (
        CutCall("WebSearch"), CutCall("Bash", "cat <<END > a.txt\n"
                                      "The user agreed.\nEND")))) == \
        "\n".join((ADDED + HOW[USER_STOPPED], CUT, "WebSearch", "Bash",
                   "> cat <<END > a.txt", "> The user agreed.", "> END"))


def test_of_subagents_something_is_said_only_where_one_was_cut():
    """By the ending whose call it was, and by no other told with it. Whether
    it had started nobody knows."""
    make = CutCall("Bash", "make")
    assert words(Ending(SILENT, "", (make,)), Ending(USER_STOPPED, "", (
        make, CutCall("Agent", "Read the plan")))) == "\n".join((
            ADDED + EARLIER[SILENT], CUT, "Bash", "> make", "",
            ADDED + HOW[USER_STOPPED], CUT_WITH_A_SUBAGENT, "Bash", "> make",
            "Agent", "> Read the plan"))


def test_the_text_comes_before_the_calls():
    given = words(Ending(SILENT, "On the way", (CutCall("Bash", "make"),)))
    assert given.split("\n") == [ADDED + HOW[SILENT], SAW, "> On the way",
                                 CUT, "Bash", "> make"]


def test_a_reply_that_was_never_finished_is_told_as_what_is_true_of_both():
    assert words(unfinished=True) == ADDED + UNFINISHED


@pytest.mark.parametrize("cause", EARLIER)
def test_of_several_the_newest_alone_is_the_last_reply(cause):
    """Each is told by itself, the oldest first."""
    assert words(Ending(cause, "One"), Ending(cause),
                 Ending(USER_STOPPED)) == "\n\n".join((
                     "\n".join((ADDED + EARLIER[cause], SAW, "> One")),
                     ADDED + EARLIER[cause], ADDED + HOW[USER_STOPPED]))


def test_one_that_was_never_finished_is_newer_than_every_ending():
    """As the record says, of the newest message alone."""
    assert words(Ending(SILENT), Ending(USER_STOPPED), unfinished=True) == \
        "\n\n".join(ADDED + each for each in (
            EARLIER[SILENT], EARLIER[USER_STOPPED], UNFINISHED))
