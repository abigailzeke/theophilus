"""The self-description: the text of what the agent can do in this version,
and of how it writes, which ships with the package and opens every
session's context, ahead of the memory's parts, in the Chat turn and in
First words alike, whatever the provider. It is short, in the second
person, and says only what the code does: each of its claims is held here
to the part of the code that makes it true, so that a claim the code stops
making true fails a test."""

import inspect
import pkgutil
import re
import secrets
from datetime import datetime, timedelta, timezone
from functools import partial
from importlib import import_module, resources
from pathlib import Path

import pytest

from dataclasses import replace

from fakes import FakeMemory, FakeProvider, FakeSecretStore
from test_claude_code import LATER, FakeRunner, recorded
from test_composition import placed
from theophilus import ports
from theophilus.adapters import outbound
from theophilus.adapters.inbound.api_server import ROUTES
from theophilus.adapters.outbound.claude_code import (
    CONTEXT_FLAG,
    TOOLS,
    ClaudeCodeProvider,
)
from theophilus.adapters.outbound.mind_palace import MindPalaceMemory
from theophilus.claude_code_tools import TOOL_SERVER, tool_prefix
from theophilus.composition import PERMISSION_TOOL, Theophilus
from theophilus.guardrails import OUTPUTS_WRITE, Decided, allow
from theophilus.ports.files import OUTPUTS, UPLOADS
from theophilus.ports.memory import (
    ContextPart,
    Message,
    Parties,
    SessionContext,
)
from theophilus.ports.provider import Attached, Reply
from theophilus.ports.secret_store import MemoryKey
from theophilus.queue_tools import QUEUE_TOOL, QUEUE_TOOLS, SETTLE_TOOL
from theophilus.quotes import Quotes, Row
from theophilus.tool_server import PRESENT_TOOL, SEARCH_TOOL, UNASKED
from theophilus.use_cases import chat_turn as chat_turn_module
from theophilus.use_cases import first_words as first_words_module
from theophilus.use_cases.chat_turn import chat_turn, self_description

AT = datetime(2026, 12, 12, 18, 5, tzinfo=timezone(timedelta(hours=8)))
LARK_AND_ANA = Parties("Lark", "Ana Lima")
REPLY = Reply("Good evening, Ana Lima. I am Lark.", 9000, 200000)

DESCRIPTION = self_description()
HEADING = "# What you can do in this version of Theophilus"
# Its two paragraphs: what the agent can do, and how it writes.
CAN, WRITES = DESCRIPTION.split("\n\n")[1:]

CONTEXT = SessionContext((
    ContextPart("agent", "stable", "# The profile of Lark\n\nLark is calm."),
    ContextPart("recent", "changing", "# Recent messages\n\nNone yet.")))


# The text itself.


def test_it_ships_with_the_package_beside_the_use_cases():
    shipped = resources.files("theophilus.use_cases") / "self_description.txt"
    assert shipped.is_file()
    assert DESCRIPTION == shipped.read_text(encoding="utf-8").rstrip("\n")


def test_its_two_paragraphs_are_under_199_words_and_47():
    assert len(f"{HEADING}\n\n{CAN}".split()) < 199
    assert len(WRITES.split()) < 47


def test_it_opens_with_a_heading_of_its_own_as_the_memorys_parts_do():
    assert DESCRIPTION == f"{HEADING}\n\n{CAN}\n\n{WRITES}"
    assert "\n" not in CAN and "\n" not in WRITES


def test_it_is_in_the_second_person_and_plain():
    assert CAN.startswith("You are the agent")
    assert re.search(r"\bYou can\b", CAN)
    assert WRITES.startswith("You are writing")
    for paragraph in (CAN, WRITES):
        assert not re.search(r"\b(I|we|our|my)\b", paragraph)
        assert "*" not in paragraph and "`" not in paragraph


def test_the_chat_turn_and_first_words_read_one_text():
    assert first_words_module.self_description() == DESCRIPTION
    assert chat_turn_module.SELF_DESCRIPTION == \
        first_words_module.SELF_DESCRIPTION


# Its place: first, ahead of the memory's parts, in every session.


def turn(memory, provider):
    sessions = iter(f"new-{number}" for number in range(1, 9))
    return partial(chat_turn, memory=memory, provider=provider,
                   names=lambda: LARK_AND_ANA,
                   new_session=lambda: next(sessions), clock=lambda: AT)


def test_it_comes_first_in_a_messages_context_ahead_of_the_memorys_parts():
    provider = FakeProvider([REPLY])
    turn(FakeMemory(context=CONTEXT), provider)("Good evening.", "m-1")
    assert provider.submissions[0].context == (
        f"{DESCRIPTION}\n\n# The profile of Lark\n\nLark is calm.\n\n"
        "# Recent messages\n\nNone yet.")


def test_it_comes_first_in_every_session_built_by_the_real_memory(tmp_path):
    memory = MindPalaceMemory(
        tmp_path / "memory", FakeSecretStore(MemoryKey(secrets.token_hex(32))))
    try:
        memory.set_parties(LARK_AND_ANA)
        provider = FakeProvider([REPLY, REPLY])
        answer = turn(memory, provider)
        answer("Good evening.", "m-1")
        memory.begin_consolidation(memory.open_session())
        answer("Good morning.", "m-2")
        first, second = provider.submissions
        assert first.session != second.session
        for submitted in (first, second):
            built = memory.build_context(submitted.session)
            assert submitted.context == "\n\n".join(
                [DESCRIPTION, *(part.text for part in built.parts)])
            assert submitted.context.startswith(f"{HEADING}\n\n")
            # The memory's first part, the agent's profile, follows it.
            assert submitted.context[len(DESCRIPTION):].startswith("\n\n# ")
    finally:
        memory.close()


# Each claim, held to the code that makes it true.


def test_it_claims_only_the_tools_a_messages_run_is_given():
    assert "read and write files in the Workspace" in DESCRIPTION
    assert {"Read", "Write", "Edit"} <= set(TOOLS)
    assert "run shell commands" in DESCRIPTION
    assert "Bash" in TOOLS
    assert "search and fetch web pages" in DESCRIPTION
    assert {"WebSearch", "WebFetch"} <= set(TOOLS)


@pytest.fixture
def started(tmp_path):
    made = Theophilus(placed(tmp_path), runner=FakeRunner())
    made.start()
    yield made
    made.stop()


def test_it_claims_the_memorys_search_and_the_permissions_as_wired(started):
    assert "You can search the memory" in DESCRIPTION
    assert started.provider.inner.unasked == UNASKED
    assert "some ask the user's permission first" in DESCRIPTION
    assert started.provider.inner.permission_tool == PERMISSION_TOOL
    assert started.api.permissions is not None


def test_it_claims_the_two_ways_the_memory_is_updated(started):
    # "Update now" is the App's control, which calls /api/new-session.
    assert ("It is updated when a day starts or with Update now."
            in DESCRIPTION)
    assert "/api/new-session" in ROUTES and started.scheduler is not None


def test_it_asks_for_the_memory_to_be_explained_only_when_asked():
    assert ("What the memory holds is below: speak from it as what you "
            "remember, and explain the memory only when asked."
            in DESCRIPTION)


def test_it_names_no_control_the_app_does_not_have():
    assert "New session" not in DESCRIPTION
    assert "wrapped up" not in DESCRIPTION


def test_it_claims_the_files_a_user_sends_as_the_adapter_lists_them():
    # The tools that read and write them are held by
    # test_it_claims_only_the_tools_a_messages_run_is_given, and the
    # Workspace as the run's working directory by
    # test_it_names_the_workspace_as_theophilus_folder_and_never_the_users.
    assert ("Files the user sends are listed with the message, each by its "
            "path in the Workspace: read each with the Read tool before "
            "answering; write what you make for the user under outputs/ in "
            "the Workspace, and present each file with present_file.") \
        in DESCRIPTION
    # A file the user sends reaches the server by POST /api/files alone, is
    # kept under uploads/ in the Workspace and is served by its ID; the
    # routes of the files under outputs/ list, serve and delete what the
    # agent wrote there, and take none in.
    assert {route: methods for route, methods in ROUTES.items()
            if re.search(r"\bfile|upload|output", route)} == {
        "/api/files": ("POST",), "/api/files/<id>": ("GET",),
        "/api/outputs": ("GET",), "/api/outputs/<path>": ("GET", "DELETE")}
    # The adapter lists it after the message's words, by that path, and
    # runs the message as it runs the same words with no file.
    pier = Attached(f"{UPLOADS}/2026-12-12/0123456789abcdef.jpg", "pier.jpg",
                    "image/jpeg", 48213)
    runs = []
    for attachments in ((), (pier,)):
        runner = FakeRunner(recorded("message-resumed"))
        ClaudeCodeProvider(runner, workspace="/workspace").submit(
            replace(LATER, attachments=attachments))
        runs.append(runner.starts)
    [(args, words, cwd)], [(with_args, with_words, with_cwd)] = runs
    assert (with_args, with_cwd) == (args, cwd) == (with_args, "/workspace")
    assert with_words == f"{words}\n\nFile: {pier.path} (\"pier.jpg\", " \
        "image/jpeg, 48213 bytes)"


def test_what_it_says_the_agent_cannot_do_yet_has_no_part_in_the_code(
        started):
    assert ("Theophilus gives no way yet to set reminders, send "
            "notifications, or write to the user unprompted after the first "
            "message.") in DESCRIPTION
    # No tool that schedules, and no Notifier port: the Notice port tells
    # an open App to read again, and sends no notification.
    assert list(started.tools.table) == [SEARCH_TOOL, PRESENT_TOOL,
                                         *QUEUE_TOOLS, PERMISSION_TOOL]
    assert not any(tool in TOOLS for tool in ("CronCreate", "ScheduleWakeup",
                                              "PushNotification"))
    port_modules = {path.stem for path in
                    Path(ports.__file__).parent.glob("*.py")}
    assert port_modules == {"__init__", "conversation", "files", "log",
                            "memory", "module_server", "notices",
                            "panel_server", "provider", "secret_store",
                            "usage_store"}


def test_the_folder_it_says_to_write_under_is_the_one_a_write_is_allowed_in(
        started):
    # The folder by its one constant: the sentence names it, and Guardrails
    # allows a Write in it, under the Workspace the run works in, unasked,
    # and in no other.
    assert (f"write what you make for the user under {OUTPUTS}/ in the "
            f"Workspace, and present each file with {PRESENT_TOOL}.") \
        in DESCRIPTION
    workspace = Path(started.provider.inner.workspace)
    folder = workspace / OUTPUTS

    def decided(path):
        asked = started.guardrails.request(
            "Write", {"file_path": str(path), "content": "The week."})
        return asked.by if isinstance(asked, Decided) else None

    allowed = started.guardrails.request(
        "Edit", {"file_path": str(folder / "plan.md"), "old_string": "a",
                 "new_string": "b"})
    assert isinstance(allowed, Decided) and allowed.result == allow()
    assert decided(folder / "plan.md") == OUTPUTS_WRITE
    assert decided(folder / "2026" / "plan.md") == OUTPUTS_WRITE
    for other in (workspace / f"{OUTPUTS}x" / "plan.md",
                  workspace / "plan.md", workspace.parent / OUTPUTS / "x.md"):
        assert decided(other) != OUTPUTS_WRITE
    # The tool it names is served, and called unasked.
    assert PRESENT_TOOL in started.tools.table
    assert PRESENT_TOOL in started.provider.inner.unasked
    assert tool_prefix(TOOL_SERVER) + PRESENT_TOOL in \
        started.guardrails.unasked


def test_it_sends_what_can_wait_to_the_queue_by_the_tools_it_names(started):
    assert (f"Put questions that can wait in the user's work queue with "
            f"{QUEUE_TOOL}, and settle each with {SETTLE_TOOL} once it is "
            f"answered.") in DESCRIPTION
    # Each is served, and called unasked; and the queue is a panel the user
    # is shown.
    for name in (QUEUE_TOOL, SETTLE_TOOL):
        assert name in started.tools.table
        assert name in started.provider.inner.unasked
        assert tool_prefix(TOOL_SERVER) + name in started.guardrails.unasked
    [queue] = [panel for panel in started.dashboard.read()["panels"]
               if panel["title"] == "Work queue"]
    assert queue["shown"] and queue["failure"] is None


def test_it_says_whose_a_quoted_lines_words_are_only_where_that_is_told():
    assert ("present each file with present_file. A line beginning with > is "
            "quoted; where Theophilus names a dashboard item, the words are "
            "that item's, not the user's. Put questions") in DESCRIPTION
    provider = FakeProvider([REPLY, REPLY])
    quotes = Quotes({"queue": Row(lambda things, message, at: {
        number: True for number in things}, True)}, {"queue": "Work queue"})
    answer = partial(turn(FakeMemory(), provider), hear=quotes.hear)
    text = "> Which night suits dinner with Nina?\nTuesday at 20:00"
    answer(text, "m-1", quotes=quotes.read(
        [{"panel": "queue", "number": 4, "revision": 1}]))
    answer(text, "m-2")
    asked, own = provider.submissions
    # The words reach the agent as the text has them, and the server marks
    # none of them: what names the item stands after them, as Theophilus's.
    assert asked.text == own.text == text
    assert asked.quoting == ("Added by Theophilus, not written by the user. "
                             "This message quotes:\nWork queue, item 4")
    # A line that the user began with the mark himself is told to be nobody
    # else's.
    assert own.quoting == ""


def test_it_says_nine_sentences_of_what_the_agent_can_do_each_held_here():
    said = re.split(r"(?<=\.)\s+", CAN)
    openings = ("You are the agent of Theophilus, version 1",
                "Every message is kept.", "What the memory holds is below",
                "It is updated when a day starts",
                "You can search the memory", "Files the user sends",
                "A line beginning with > is quoted",
                "Put questions that can wait",
                "Theophilus gives no way yet")
    assert len(said) == len(openings)
    assert all(sentence.startswith(opening)
               for sentence, opening in zip(said, openings))


def test_it_names_the_workspace_as_theophilus_folder_and_never_the_users(
        tmp_path, started):
    assert ("the Workspace, a folder Theophilus keeps for the agent's own "
            "files") in DESCRIPTION
    assert not re.search(r"\byour\b", DESCRIPTION, re.IGNORECASE)
    # The Workspace is the folder the deployment gives, made by Theophilus,
    # and the working directory of a message's run.
    workspace = placed(tmp_path).workspace
    assert started.provider.inner.workspace == str(workspace)
    assert workspace.is_dir()


def test_it_ends_what_the_agent_can_do_with_what_there_is_no_way_to_do():
    last = re.split(r"(?<=\.)\s+", CAN)[-1]
    assert last.startswith("Theophilus gives no way yet to ")
    assert "You cannot" not in DESCRIPTION


def test_the_one_message_written_unprompted_is_the_first():
    # The agent writes once before the user
    # has, its first words, and only while the memory holds no message.
    memory = FakeMemory()
    memory.record_message(Message("s-1", AT, "user", "Good evening.", "m-1"))
    provider = FakeProvider([REPLY])
    assert first_words_module.first_words(
        memory=memory, provider=provider, names=lambda: LARK_AND_ANA,
        new_session=lambda: "s-2", clock=lambda: AT) is None
    assert provider.submissions == []
    assert "unprompted after the first message" in DESCRIPTION


def test_every_message_is_kept_as_the_chat_turn_records_them():
    memory = FakeMemory()
    turn(memory, FakeProvider([REPLY]))("Good evening.", "m-1")
    assert [(message.sender, message.text) for message in memory.messages] \
        == [("user", "Good evening."), ("agent", REPLY.text)]
    assert all(isinstance(message, Message) for message in memory.messages)


# How the agent writes: as in a messenger, and the same for every provider.


def test_it_tells_the_agent_to_write_as_in_a_messenger_to_one_person():
    assert re.split(r"(?<=\.)\s+", WRITES) == [
        "You are writing in a messenger, to one person.",
        "Write short messages, with no headings and no tables.",
        "If the work needs headings, a table or length, put it in a file.",
        "For formatting, use only bold, italics, strikethrough, lists, "
        "quotes, code and links, in Markdown."]


def test_how_the_agent_writes_names_no_product():
    # A product's name holds a capital, wherever it stands. The words here
    # that hold one are the first of each sentence, each named, and the one
    # format the App reads a reply's marks in.
    assert re.findall(r"\w*[A-Z]\w*", WRITES) == [
        "You", "Write", "If", "For", "Markdown"]


def given_to_claude_code(use_case):
    """The instructions Claude Code is given by the run a use case makes of
    it: all that is appended to its system prompt."""
    runner = FakeRunner(recorded("message-resume-not-found"),
                        recorded("message-slash-unmatched"))
    use_case(ClaudeCodeProvider(runner, workspace="/workspace"))
    [given] = [arg.removeprefix(CONTEXT_FLAG)
               for arg in runner.starts[-1][0] if arg.startswith(CONTEXT_FLAG)]
    return given


# Each provider's adapter, by its name, and what reads the instructions its
# provider is given.
PROVIDERS = {"ClaudeCodeProvider": given_to_claude_code}

# The two use cases that have the agent write to the user, each given a
# provider alone.
USE_CASES = {
    "chat_turn": lambda provider: turn(
        FakeMemory(context=CONTEXT), provider)("Good evening.", "m-1"),
    "first_words": lambda provider: first_words_module.first_words(
        memory=FakeMemory(context=CONTEXT), provider=provider,
        names=lambda: LARK_AND_ANA, new_session=lambda: "new-1",
        clock=lambda: AT)}


def test_every_provider_that_ships_is_held_to_how_the_agent_writes():
    modules = [import_module(f"{outbound.__name__}.{found.name}")
               for found in pkgutil.iter_modules(outbound.__path__)]
    assert {name for module in modules
            for name, held in inspect.getmembers(module, inspect.isclass)
            if held.__module__ == module.__name__
            and hasattr(held, "submit")} == set(PROVIDERS)


@pytest.mark.parametrize("use_case", USE_CASES)
@pytest.mark.parametrize("provider", PROVIDERS)
def test_a_provider_is_given_how_the_agent_writes_after_what_it_can_do(
        provider, use_case):
    given = PROVIDERS[provider](USE_CASES[use_case])
    assert given == (f"{HEADING}\n\n{CAN}\n\n{WRITES}\n\n"
                     "# The profile of Lark\n\nLark is calm.\n\n"
                     "# Recent messages\n\nNone yet.")
