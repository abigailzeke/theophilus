"""The Chat turn with a message's files, against the fakes of the Memory and
Provider ports: the message recorded with its attachments and submitted
with them, words of white space alone kept as none, a file the memory
cannot attach refused before anything is submitted, a turn begun clean,
and the reply recorded with the files presented in its turn, with or
without words."""

from datetime import timedelta
from functools import partial

import pytest

from fakes import FakeMemory, FakeProvider
from test_chat_turn import AT, CONTEXT, LARK_AND_ANA, REPLY, Logged, turn
from theophilus.ports.memory import Attachment, AttachmentRefused, Message
from theophilus.ports.provider import Attached, Reply, Submission, \
    Unavailable
from theophilus.use_cases.chat_turn import FileNotKept, MessageRefused

PIER = Attachment("0123456789abcdef", "sent",
                  "uploads/2026-12-10/0123456789abcdef.jpg", "pier.jpg",
                  "image/jpeg", 48213, AT, width=640, height=480)
PLAN = Attachment("1123456789abcdef", "sent",
                  "uploads/2026-12-10/1123456789abcdef.md", "plan.md",
                  "text/markdown", 912, AT)


def presented(id, path, turn="m-1"):
    return Attachment(id, "presented", path, path.rpartition("/")[2],
                      "text/markdown", 40, AT, turn=turn)


@pytest.fixture
def memory():
    made = FakeMemory(context=CONTEXT)
    made.record_attachment(PIER)
    made.record_attachment(PLAN)
    return made


class Presenting:
    """A provider whose agent presents files as it runs, as slice D's tool
    will: each recorded for the turn in flight, then the reply given."""

    def __init__(self, memory, replies, presents=()):
        self.memory = memory
        self.provider = FakeProvider(replies)
        self.presents = list(presents)
        self.submissions = self.provider.submissions

    def submit(self, submission, on_text=None):
        for each in self.presents.pop(0) if self.presents else ():
            self.memory.record_attachment(each)
        return self.provider.submit(submission, on_text)


def test_a_message_is_recorded_with_its_files_and_submitted_with_them(
        memory):
    provider = FakeProvider([REPLY])
    reply = turn(memory, provider)("Look at these.", "m-1",
                                   (PLAN.id, PIER.id))
    assert reply == REPLY
    user, agent = memory.messages
    assert [attachment.id for attachment in user.attachments] == \
        [PLAN.id, PIER.id]
    assert agent.attachments == ()
    assert memory.read_messages(2)[1].attachments == (PLAN, PIER)
    [submission] = provider.submissions
    assert submission.attachments == (
        Attached(PLAN.path, "plan.md", "text/markdown", 912),
        Attached(PIER.path, "pier.jpg", "image/jpeg", 48213))
    assert submission.text == "Look at these."


def test_each_file_is_kept_before_its_message_is_recorded(memory):
    """A stop between the two leaves a file too many, and none that a message
    carries and nothing keeps. One the message may not carry is not kept."""
    kept = []

    def keep(path):
        assert memory.messages == []
        kept.append(path)

    answer = partial(turn(memory, FakeProvider([REPLY])), keep=keep)
    with pytest.raises(AttachmentRefused):
        answer("Here.", "m-0", (PIER.id, "2123456789abcdef"))
    assert kept == []
    answer("Look at these.", "m-1", (PLAN.id, PIER.id))
    assert kept == [PLAN.path, PIER.path]


def test_a_message_whose_file_cannot_be_kept_is_neither_recorded_nor_sent(
        memory):
    provider = FakeProvider([REPLY])
    refusing = [PermissionError(13, "not allowed", "/a/secret/place")]

    def keep(path):
        if path == PIER.path and refusing:
            raise refusing.pop()

    answer = partial(turn(memory, provider), keep=keep)
    with pytest.raises(FileNotKept) as raised:
        answer("Look at these.", "m-1", (PLAN.id, PIER.id))
    assert "secret" not in str(raised.value)
    assert (memory.messages, provider.submissions) == ([], [])
    # Sent again once it can be, it is taken.
    assert answer("Look at these.", "m-1", (PLAN.id, PIER.id)) == REPLY


def test_a_message_with_no_files_is_submitted_with_none(memory):
    provider = FakeProvider([REPLY])
    turn(memory, provider)("Book the train.", "m-1")
    assert provider.submissions[0].attachments == ()
    assert Submission("s", "c", "t").attachments == ()


def test_files_are_taken_as_a_list_too(memory):
    provider = FakeProvider([REPLY])
    turn(memory, provider)("Here.", "m-1", files=[PIER.id])
    assert len(provider.submissions[0].attachments) == 1


@pytest.mark.parametrize("text", ["", " ", "\n\t "])
def test_words_of_white_space_alone_with_files_are_kept_as_none(memory,
                                                                 text):
    provider = FakeProvider([REPLY])
    turn(memory, provider)(text, "m-1", (PIER.id,))
    assert memory.messages[0].text == ""
    assert provider.submissions[0].text == ""


@pytest.mark.parametrize("text, files", [
    ("", ()), ("  ", ()), ("Here.", (PIER.id, PIER.id)),
    ("Here.", (PIER.id, 7)), ("Here.", None), ("Here.", PIER.id)],
    ids=["no words and no files", "white space and no files",
         "a file twice", "a file not a string", "files none",
         "files a string"])
def test_a_message_of_another_form_is_refused_before_any_port(text, files):
    memory = FakeMemory()
    log = []
    with pytest.raises(MessageRefused) as refused:
        turn(Logged(memory, "memory", log), FakeProvider([REPLY]))(
            text, "m-1", files)
    assert refused.value.kind == "message_refused" and log == []


@pytest.mark.parametrize("named", [
    "2123456789abcdef", "", "x" * 201, "a\x00b", "\ud800",
    "0123456789ABCDEF", "123456789abcdef"],
    ids=["no such attachment", "empty", "too long", "a nul", "half a pair",
         "upper case", "fifteen digits"])
def test_a_file_the_memory_holds_none_for_is_refused_before_it_is_sent(
        memory, named):
    provider = FakeProvider([REPLY])
    with pytest.raises(AttachmentRefused):
        turn(memory, provider)("Here.", "m-1", (PIER.id, named))
    assert memory.messages == [] and provider.submissions == []
    # Before a session is chosen, so no session's context is built for it.
    assert memory.contexts == []


def test_an_id_not_of_a_files_form_is_never_looked_up(memory):
    # The memory takes an ID of any form; a file's is new_id's alone, as
    # GET /api/files/<id> asks.
    memory.record_attachment(Attachment(
        "pier-photo", "sent", "uploads/2026-12-10/pier-photo.jpg",
        "pier.jpg", "image/jpeg", 10, AT))
    log = []
    with pytest.raises(AttachmentRefused):
        turn(Logged(memory, "memory", log), FakeProvider([REPLY]))(
            "Here.", "m-1", ("pier-photo",))
    assert log == []


def test_a_file_attached_already_is_refused_by_the_memory_before_it_is_sent(
        memory):
    provider = FakeProvider([REPLY, REPLY])
    turn(memory, provider)("Here.", "m-1", (PIER.id,))
    with pytest.raises(AttachmentRefused):
        turn(memory, provider)("Again.", "m-2", (PIER.id,))
    assert len(provider.submissions) == 1 and len(memory.messages) == 2


def test_a_file_the_agent_presented_is_not_hers_to_name(memory):
    agents = memory.record_attachment(presented("2123456789abcdef",
                                                "outputs/plan.md", "m-0"))
    provider = FakeProvider([REPLY])
    with pytest.raises(AttachmentRefused):
        turn(memory, provider)("Yours.", "m-1", (agents.id,))
    assert provider.submissions == []


def test_a_message_sent_again_after_a_failure_is_submitted_with_its_files(
        memory):
    provider = FakeProvider([Unavailable("down"), REPLY])
    answer = turn(memory, provider)
    with pytest.raises(Unavailable):
        answer("Here.", "m-1", (PIER.id,))
    answer("Here.", "m-1", (PIER.id,))
    first, second = provider.submissions
    assert first.attachments == second.attachments != ()
    assert [message.sender for message in memory.messages] == \
        ["user", "agent"]


def test_the_reply_is_recorded_with_the_files_presented_in_its_turn(memory):
    made = [presented("2123456789abcdef", "outputs/plan.md"),
            presented("3123456789abcdef", "outputs/days.md")]
    provider = Presenting(memory, [REPLY], [made])
    turn(memory, provider)("Write the plan.", "m-1")
    user, agent = memory.messages
    assert agent.text == REPLY.text
    assert [attachment.id for attachment in agent.attachments] == \
        [made[0].id, made[1].id]
    assert memory.turn_attachments("m-1") == ()
    assert memory.read_messages(1)[0].attachments == tuple(made)


@pytest.mark.parametrize("text", ["", "  \n"])
def test_a_reply_of_files_and_no_words_is_recorded_as_the_empty_text(
        memory, text):
    made = [presented("2123456789abcdef", "outputs/plan.md")]
    provider = Presenting(memory, [Reply(text)], [made])
    turn(memory, provider)("Write the plan.", "m-1")
    agent = memory.messages[-1]
    assert (agent.sender, agent.text) == ("agent", "")
    assert [attachment.id for attachment in agent.attachments] == \
        [made[0].id]


def test_a_reply_of_neither_words_nor_files_is_not_recorded(memory):
    turn(memory, FakeProvider([Reply("  ")]))("Here.", "m-1")
    assert [message.sender for message in memory.messages] == ["user"]


def test_a_turn_begins_by_forgetting_what_a_failed_turn_presented(memory):
    # The first turn presents a file and fails; the turn sent again starts
    # clean, and its reply holds only what it presented itself.
    failed = presented("2123456789abcdef", "outputs/draft.md")
    again = presented("3123456789abcdef", "outputs/plan.md")
    provider = Presenting(memory, [Unavailable("down"), REPLY],
                          [[failed], [again]])
    answer = turn(memory, provider)
    with pytest.raises(Unavailable):
        answer("Write the plan.", "m-1")
    assert memory.turn_attachments("m-1") == (failed,)
    answer("Write the plan.", "m-1")
    assert memory.attachment(failed.id) is None
    assert [attachment.id for attachment in
            memory.messages[-1].attachments] == [again.id]


def test_a_turn_forgets_only_its_own_turns_files(memory):
    other = memory.record_attachment(presented("4123456789abcdef",
                                               "outputs/other.md", "m-0"))
    turn(memory, FakeProvider([REPLY]))("Here.", "m-1")
    assert memory.attachment(other.id) == other


def test_a_reply_recorded_in_a_new_session_keeps_its_files(memory):
    made = [presented("2123456789abcdef", "outputs/plan.md")]

    class Closing(Presenting):
        def submit(self, submission, on_text=None):
            reply = super().submit(submission, on_text)
            # A wrap-up closes the session while the provider runs.
            self.memory.begin_consolidation(submission.session)
            return reply
    provider = Closing(memory, [REPLY], [made])
    turn(memory, provider)("Write the plan.", "m-1")
    user, agent = memory.messages
    assert user.session != agent.session
    assert [attachment.id for attachment in agent.attachments] == \
        [made[0].id]


def test_the_message_kept_is_the_users_own_words(memory):
    provider = FakeProvider([REPLY])
    turn(memory, provider)("Look at the pier.", "m-1", (PIER.id,))
    assert memory.messages[0] == Message(
        "new-1", AT, "user", "Look at the pier.", "m-1",
        attachments=(PIER,))
    assert memory.messages[1].time == AT + timedelta(minutes=1)


# Written: told once the reply is written, before its files are read.


def test_written_is_told_the_turn_once_the_reply_is_written_before_its_files(
        memory):
    told = []
    made = presented("2123456789abcdef", "outputs/plan.md")
    late = presented("3123456789abcdef", "outputs/late.md")

    def written(turn_):
        # Every file the run presented is held; then one more is presented
        # before the record, and the record carries it.
        told.append((turn_, [each.id for each in
                             memory.turn_attachments(turn_)]))
        memory.record_attachment(late)

    provider = Presenting(memory, [REPLY], [[made]])
    partial(turn(memory, provider), written=written)("Write the plan.", "m-1")
    assert told == [("m-1", [made.id])]
    assert [each.id for each in memory.messages[-1].attachments] == [
        made.id, late.id]


def test_written_is_not_told_when_the_provider_fails(memory):
    told = []
    with pytest.raises(Unavailable):
        partial(turn(memory, FakeProvider([Unavailable("signed out")])),
                written=told.append)("Write the plan.", "m-1")
    assert told == []
