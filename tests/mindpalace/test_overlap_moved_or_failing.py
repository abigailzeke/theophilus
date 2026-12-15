"""The messages before a segment when what decides them changes or fails:
the settings changed between an EXTRACT's prompt and its answer, where the
check works the messages before out again; the database failing as they
are read, for the prompt or for the check; and one session consolidated
whole with the overlap at its smallest, at its default and at its largest,
which store the same rows and differ only in what each prompt gives as
context."""

import json

import pytest
from session_fixtures import episode
from shared_support import at
from consolidation_runner import message_ids, section, tables
from overlap_support import NOTHING, SIX, TOO_LONG, context, recorded

from mindpalace import MindPalace, StorageError
from mindpalace.store.sqlite import SqliteUnit

NOW = at(2026, 12, 10, 23, 0)

SENTENCE = "Jonah Price is tired."


def said_in(message):
    """An output of one episode, said in the message the test names."""
    return json.dumps({"new_entities": [], "episodes": [
        episode(SENTENCE, [2], message)]})


def path(message):
    return f'episodes[0] ("{SENTENCE}").message is {message}, '


def context_reason(message):
    return (path(message) + "a message in <context_messages>, given for "
            "context only; give the ID of the message in <messages> the "
            "episode was said in, or leave the episode out")


def unknown_reason(message):
    return (path(message) + "which is not the ID of a message in "
            "<messages>; give the ID of the message the episode happened or "
            "was said in")


def everything(palace):
    """Every row of every table, in a fixed order."""
    return {table: sorted(palace._query(f"SELECT * FROM {table}"),
                          key=repr)
            for table in tables(palace)}


def episode_times(palace):
    """When each episode starts, each a moment at its message."""
    assert palace._query(
        "SELECT count(*) FROM episodes WHERE starts <> ends") == [(0,)]
    return palace._query("SELECT starts FROM episodes ORDER BY id")


# The settings changed between a prompt and its answer.

@pytest.fixture
def running(palace):
    """Six messages of one size, three to a segment, the overlap two
    messages: the first segment's EXTRACT answered with no episode, and the
    second's running, given messages 2 and 3 for context only. Gives the
    size of a message and the task."""
    size = recorded(palace, SIX)[0]
    palace.set_settings({"segment_tokens": size * 3,
                         "overlap_tokens": size * 2})
    palace.begin_consolidation("s-1")
    first = palace.next_task()
    assert palace.complete_task(first.id, NOTHING) is True
    task = palace.next_task()
    assert (context(task.prompt), message_ids(task.prompt)) == ([2, 3],
                                                                [4, 5, 6])
    return size, task


@pytest.mark.parametrize("changed, named, reason, retried", [
    # Widened: a message of the segment before that the prompt never gave
    # is now given, and is refused as one given for context.
    (lambda size: {"overlap_tokens": size * 3}, 1, context_reason, [1, 2, 3]),
    # Narrowed: a message the prompt gave is no longer given, and is
    # refused as one the prompt does not hold.
    (lambda size: {"overlap_tokens": size}, 2, unknown_reason, [3]),
    # The segment made smaller than the last message before: none is
    # given, and the one the prompt gave is refused as unknown.
    (lambda size: {"segment_tokens": size - 1}, 3, unknown_reason, TOO_LONG),
    # Unset, the overlap follows the segment: a tenth, so one message.
    (lambda size: {"overlap_tokens": None}, 3, context_reason, [3]),
], ids=["widened", "narrowed", "too long", "unset"])
def test_a_change_between_the_prompt_and_its_answer_stores_nothing_from_before(
        palace, running, changed, named, reason, retried):
    size, task = running
    palace.set_settings(changed(size))
    assert palace.complete_task(task.id, said_in(named)) is False
    assert json.loads(palace._query("SELECT reasons FROM tasks WHERE id = ?",
                                    (task.id,))[0][0]) == [reason(named)]
    assert episode_times(palace) == []
    # The next attempt is built by the settings in force, and a message of
    # the segment is taken as it always is.
    again = palace.next_task()
    assert (again.id, again.attempt) == (task.id, 2)
    assert context(again.prompt) == retried
    assert message_ids(again.prompt) == [4, 5, 6]
    assert palace.complete_task(again.id, said_in(4)) is True
    assert episode_times(palace) == [("2026-12-07T18:03:00.000+08:00",)]


@pytest.mark.parametrize("changed", [
    lambda size: {"overlap_tokens": size * 3},
    lambda size: {"overlap_tokens": 1},
    lambda size: {"segment_tokens": 1},
], ids=["widened", "narrowed", "too long"])
def test_a_message_of_the_segment_is_taken_whatever_the_change(
        palace, running, changed):
    size, task = running
    palace.set_settings(changed(size))
    assert palace.complete_task(task.id, said_in(6)) is True
    assert episode_times(palace) == [("2026-12-07T18:05:00.000+08:00",)]


# The database failing as the messages before are read.


@pytest.fixture
def failing(monkeypatch):
    """A function that makes one operation of the store fail at its call
    of that number, counted from now, as a full disk would; every other
    call goes through. Gives the calls made."""
    def fail(operation, call):
        original = getattr(SqliteUnit, operation)
        made = []

        def once(self, *args, **kwargs):
            made.append(args)
            if len(made) == call:
                raise StorageError("the database or disk is full")
            return original(self, *args, **kwargs)

        monkeypatch.setattr(SqliteUnit, operation, once)
        return made
    return fail


# The six messages go two to a segment, and each segment's one episode is
# said in the message named here for it.
SAID_IN = {(1, 2): 1, (3, 4): 3, (5, 6): 5}


def answer(task):
    """Each EXTRACT answered with one episode, said in the message SAID_IN
    names for its segment, and each DECIDE with no event."""
    if task.kind == "extract":
        return said_in(SAID_IN[tuple(message_ids(task.prompt))])
    return '{"events": []}'


def begun(palace, overlap=None):
    """Six messages of one size, two to a segment, the overlap as given,
    and their consolidation begun: its id."""
    palace._clock = lambda: NOW
    size = recorded(palace, SIX)[0]
    palace.set_settings({"segment_tokens": size * 2,
                         "overlap_tokens": overlap})
    return palace.begin_consolidation("s-1")


def finished(palace, consolidation):
    """Every task taken and answered: each prompt, in order."""
    prompts = []
    while (task := palace.next_task()) is not None:
        prompts.append(task.prompt)
        assert palace.complete_task(task.id, answer(task)) is True
    assert palace.consolidation(consolidation)["state"] == "done"
    return prompts


@pytest.fixture
def clean(tmp_path, key):
    """The session consolidated whole on a palace of its own, with nothing
    failing: every row and every prompt."""
    work = tmp_path / "clean"
    work.mkdir()
    with MindPalace(work / ".mindpalace", key) as palace:
        prompts = finished(palace, begun(palace))
        return everything(palace), prompts


def up_to_the_second_extract(palace):
    """The first segment's EXTRACT and DECIDE taken and answered, so that
    the second segment's EXTRACT is the next task."""
    consolidation = begun(palace)
    for _ in range(2):
        task = palace.next_task()
        assert palace.complete_task(task.id, answer(task)) is True
    return consolidation


# The second EXTRACT's prompt reads its own segment's messages, then the
# segment before, then the messages it gives for context; its check reads
# its own segment's, then the segment before.
@pytest.mark.parametrize("call", [2, 3],
                         ids=["the segment before", "the messages given"])
def test_a_failure_as_the_prompt_reads_the_messages_before_takes_nothing(
        palace, clean, failing, call):
    consolidation = up_to_the_second_extract(palace)
    before = everything(palace)
    made = failing("messages", call)
    with pytest.raises(StorageError):
        palace.next_task()
    assert len(made) == call
    assert everything(palace) == before
    prompts = finished(palace, consolidation)
    assert prompts == clean[1][2:]
    assert everything(palace) == clean[0]


def test_a_failure_as_the_check_reads_the_messages_before_stores_nothing(
        palace, clean, failing):
    consolidation = up_to_the_second_extract(palace)
    task = palace.next_task()
    before = everything(palace)
    made = failing("messages", 2)
    with pytest.raises(StorageError):
        palace.complete_task(task.id, answer(task))
    assert len(made) == 2
    # Nothing written, and the task running as it was.
    assert everything(palace) == before
    assert palace.complete_task(task.id, answer(task)) is True
    finished(palace, consolidation)
    assert everything(palace) == clean[0]


# One session at three overlaps.

def test_the_overlap_changes_only_what_each_prompt_gives_as_context(
        tmp_path, key):
    found = {}
    for overlap in (1, None, 1_000_000):
        work = tmp_path / f"work-{overlap}"
        work.mkdir()
        with MindPalace(work / ".mindpalace", key) as palace:
            prompts = finished(palace, begun(palace, overlap))
            rows = everything(palace)
        # The settings row holds the overlap itself.
        rows.pop("settings")
        contexts = [context(prompt) for prompt in prompts
                    if "<context_messages>\n" in prompt]
        bare = [prompt.replace(section(prompt, "context_messages"), "…")
                if "<context_messages>\n" in prompt else prompt
                for prompt in prompts]
        found[overlap] = rows, contexts, bare
    one_token, default, largest = found.values()
    assert one_token[1] == default[1] == [
        "(None: this is the first part of the session.)", [2], [4]]
    assert largest[1] == ["(None: this is the first part of the session.)",
                          [1, 2], [3, 4]]
    assert one_token[0] == default[0] == largest[0]
    assert one_token[2] == default[2] == largest[2]
