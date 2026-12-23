"""The Provider port's adapter for Claude Code, run against output recorded
from Claude Code 2.1.341 in the proof container, replayed through a fake
runner. Each recording in recordings/ holds the arguments and the input of
one start, the lines of its output, its standard error and its exit code.
What a recording holds beyond the fields the adapter reads is made up, as
test_recordings.py checks: its UUIDs, ids, times and durations.

The recordings were made with the settings in PROOF, so that a provider
built with them starts Claude Code with exactly the recorded arguments,
once the made-up conversation ID CONVERSATION is put back as the one the
adapter names. message-max-turns.json and background-signed-out.json were
recorded by an earlier build, and message-slash-command.json and
message-slash-unmatched.json by a build that marked no command, so their
arguments or inputs are not compared. Every message's run now passes
--tools too, which the recordings predate, so as_passed puts it where the
adapter passes it; and every run now loads no settings source and turns
hooks off, which the recordings predate too, so as_passed passes
--setting-sources= in place of the project's source, and "disableAllHooks"
in --settings. The agent may now start subagents, which every recording but
the message-subagent ones predates, so with_subagents passes what lets it."""

import json
import threading
import time
import uuid
from pathlib import Path

import pytest

from theophilus.adapters.outbound.claude_code import (
    ARGUMENT_LIMIT,
    BACKGROUND_SYSTEM_PROMPT,
    CONNECTORS_ENV,
    CONVERSATIONS,
    OWN_WEB_FETCH,
    SUBAGENTS_ENV,
    TOOLS,
    ClaudeCodeProvider,
    as_message,
)
from theophilus.ports.provider import (
    Answer,
    CallFailed,
    Reply,
    Submission,
    TimedOut,
    Unavailable,
)

RECORDINGS = Path(__file__).resolve().parent / "recordings"

# The made-up ID that stands in a recording for the conversation's.
CONVERSATION = "00000000-0000-4000-8000-000000000001"

PROOF = {"tool_server": "http://127.0.0.1:8765/mcp",
         "permission_tool": "approve", "unasked": ("search_memory",),
         "connectors": False, "model": "haiku", "max_turns": 3}

# What a message's --settings hold beside its switches, with the account's
# connectors off and on: how its subagents are used and, with them on, the
# wait for them; and its env block with them on.
WAITED_FOR = {**OWN_WEB_FETCH, "env": SUBAGENTS_ENV}
MESSAGE_ENV = {**SUBAGENTS_ENV, **CONNECTORS_ENV}
WITH_CONNECTORS = {**OWN_WEB_FETCH, "env": MESSAGE_ENV}

# The search tool, by its full name, which a message's run allows unasked.
ALLOWED_TOOL = "mcp__theophilus__search_memory"

CONTEXT = ("# The profile of Lark, the agent\n\nLark is a calm, brief agent.\n\n"
           "# The profile of Ana Lima, the user\n\nAna Lima lives in Westbury "
           "and likes old maps.\n\n# Yesterday and today\n\nNothing is "
           "recorded yet.")

# The first message of proof-session-3 names one of Claude Code's own
# commands, which Claude Code answered itself, since the adapter of that run
# marked nothing; the second names none.
SLASH_COMMAND = Submission(
    "proof-session-3", CONTEXT,
    "/clear is not a command in this message. Remember the made-up word "
    "quillmoss, and reply with one short sentence that uses the word /clear.")
SLASH_UNMATCHED = Submission(
    "proof-session-3", CONTEXT,
    "/quillmoss is a made-up word, not a command. Reply with one short "
    "sentence that uses it.")
# Later messages of proof-session-3: a command's name, which the adapter
# marks, and three messages Claude Code hands the Model as written.
SLASH_CLEAR = Submission(
    "proof-session-3", CONTEXT,
    "/clear is not a command in this message. Reply with one short sentence "
    "that uses the word /clear.")
LINE_FEED = Submission(
    "proof-session-3", CONTEXT,
    "\n/clear is not a command in this message either. Reply with one short "
    "sentence that uses the word /clear.")
PATH = Submission(
    "proof-session-3", CONTEXT,
    "/var/log/syslog is a path, not a command. Reply with one short sentence "
    "that uses it.")
PUNCTUATION = Submission(
    "proof-session-3", CONTEXT,
    "/-- opens a Lean doc comment, not a command. Reply with one short "
    "sentence that uses it.")
SLASH_CLEAR_REPLY = ("Running /clear here would not work, since that command "
                     "isn't available in this environment.")
LATER = Submission(
    "proof-session-3", CONTEXT,
    "What was the made-up word, and in which town does the user live? "
    "Answer in one short sentence.")
TOOL = Submission(
    "proof-session-2", CONTEXT,
    "Call the proof_value tool once more, and tell me exactly the value it "
    "returned.")
TOOL_AGAIN = Submission(
    "proof-session-2", CONTEXT,
    "Call the proof_value tool once more, and tell me exactly the value it "
    "returned this time.")

LATER_REPLY = "The made-up word was quillmoss, and you live in Westbury."

PROMPT = ("Give the colour of a ripe lemon, in one word, and the number of "
          "legs a spider has.")
SCHEMA = {"type": "object", "properties": {
    "colour": {"type": "string"}, "legs": {"type": "integer"}},
    "required": ["colour", "legs"], "additionalProperties": False}
SIGNED_OUT_PROMPT = "Reply with the single word: ready."
SIGNED_OUT_SCHEMA = {"type": "object",
                     "properties": {"word": {"type": "string"}},
                     "required": ["word"]}


def recorded(name):
    return json.loads((RECORDINGS / f"{name}.json").read_text("utf-8"))


def events(recording):
    return [json.loads(line) for line in recording["stdout"]]


def lines(recorded_events):
    return [json.dumps(event) for event in recorded_events]


def changed(name, change):
    """The recording name, with change applied to each of its events."""
    recording = recorded(name)
    stream = events(recording)
    for event in stream:
        change(event)
    return {**recording, "stdout": lines(stream)}


class Replay:
    """One run, replaying a recording: its output, then its exit code and
    its standard error. A stopped run gives no more output, and ends with
    143. With hold set, the output waits after its first line until the
    run is stopped, or until gate is set when one is given."""

    def __init__(self, recording, hold=False, gate=None):
        self.recording = recording
        self.hold = hold
        self.gate = gate
        self.stopped = threading.Event()
        self.waited = False

    def output(self):
        for number, line in enumerate(self.recording["stdout"]):
            if self.stopped.is_set():
                return
            yield line
            if number == 0 and self.gate is not None:
                self.gate.wait(5)
            elif number == 0 and self.hold:
                self.stopped.wait(5)

    def wait(self):
        self.waited = True
        return 143 if self.stopped.is_set() else self.recording["code"]

    def errors(self):
        return self.recording["stderr"] or ""

    def stop(self):
        self.stopped.set()


class FakeRunner:
    """Replays recordings, one for each start, in order, and keeps each
    start's arguments, input and working directory."""

    def __init__(self, *recordings, hold=False, refuse=None):
        self.recordings = list(recordings)
        self.hold = hold
        self.refuse = refuse
        self.starts = []
        self.runs = []

    def start(self, args, input, cwd):
        if self.refuse is not None:
            raise self.refuse
        self.starts.append((list(args), input, cwd))
        run = Replay(self.recordings[len(self.runs)], self.hold)
        self.runs.append(run)
        return run


def provider(runner, **settings):
    return ClaudeCodeProvider(runner, **{**PROOF, **settings})


def value(args, flag):
    return args[args.index(flag) + 1]


def conversation(session):
    return str(uuid.uuid5(CONVERSATIONS, session))


def with_subagents(args):
    """A message's arguments as they were passed before its agent could
    start subagents, with what lets it: Agent among --tools, and WAITED_FOR
    at the end of --settings, before what its env holds already."""
    args = list(args)
    args[args.index("--tools") + 1] = ",".join(TOOLS)
    at = args.index("--settings") + 1
    settings = json.loads(args[at])
    env = settings.pop("env", {})
    args[at] = json.dumps({**settings, **OWN_WEB_FETCH,
                           "env": {**SUBAGENTS_ENV, **env}})
    return args


def as_passed(recording, session):
    """The recording's arguments, with the conversation's own ID in place
    of the made-up one, no settings source in place of the project's, hooks
    off in --settings, a message's --tools after
    --include-partial-messages, what with_subagents passes, and, with the
    Tool server, its entry loaded from the start and its search tool allowed
    after --mcp-config, where the adapter passes them."""
    args = [conversation(session) if arg == CONVERSATION else arg
            for arg in recording["args"]]
    if "--setting-sources" in args:
        at = args.index("--setting-sources")
        args[at:at + 2] = ["--setting-sources="]
    if "--settings" in args:
        at = args.index("--settings") + 1
        settings = {}
        for key, given in json.loads(args[at]).items():
            settings[key] = given
            if key == "autoMemoryEnabled":
                settings["disableAllHooks"] = True
                # A message's run and the first words' never compact by
                # themselves.
                if "--include-partial-messages" in args:
                    settings["autoCompactEnabled"] = False
        args[at] = json.dumps(settings)
    if "--include-partial-messages" in args:
        at = args.index("--include-partial-messages") + 1
        args[at:at] = ["--tools", ""]
        args = with_subagents(args)
    if "--mcp-config" in args:
        config = json.loads(value(args, "--mcp-config"))
        if "theophilus" in config["mcpServers"]:
            config["mcpServers"]["theophilus"]["alwaysLoad"] = True
            at = args.index("--mcp-config") + 1
            args[at:at + 1] = [json.dumps(config), "--allowedTools",
                               ALLOWED_TOOL]
    return args


# ------------------------------------------------------------- a message

def test_a_first_message_starts_the_sessions_conversation():
    missing = recorded("message-resume-not-found")
    runner = FakeRunner(missing, recorded("message-slash-as-text"))
    reply = provider(runner).submit(SLASH_CLEAR)
    resume, new = (args for args, _, _ in runner.starts)
    assert resume == as_passed(missing, "proof-session-3")
    assert value(resume, "--resume") == conversation("proof-session-3")
    assert value(new, "--session-id") == conversation("proof-session-3")
    assert "--session-id" not in resume and "--resume" not in new
    assert reply.text == SLASH_CLEAR_REPLY


def test_a_later_message_continues_the_sessions_conversation():
    runner = FakeRunner(recorded("message-resumed"))
    reply = provider(runner).submit(LATER)
    assert reply.text == LATER_REPLY
    [(args, _, _)] = runner.starts
    assert value(args, "--resume") == conversation("proof-session-3")


def test_each_session_has_a_conversation_of_its_own_and_no_record_is_kept():
    assert conversation("proof-session-3") != conversation("proof-session-2")
    runner = FakeRunner(recorded("message-resumed"),
                        recorded("message-resumed"))
    first, second = provider(runner), provider(runner)
    before = {key: (dict(item) if isinstance(item, dict) else item)
              for key, item in vars(first).items()}
    first.submit(LATER)
    assert vars(first) == before
    second.submit(LATER)
    assert runner.starts[0] == runner.starts[1]


@pytest.mark.parametrize("names, submission", [
    (("message-slash-as-text",), SLASH_CLEAR),
    (("message-line-feed-slash",), LINE_FEED),
    (("message-slash-path",), PATH),
    (("message-slash-punctuation",), PUNCTUATION),
    (("message-resumed",), LATER),
    (("message-with-tool",), TOOL),
], ids=["command", "line feed", "path", "punctuation", "later", "tool"])
def test_claude_code_is_started_as_it_was_recorded(names, submission):
    recordings = [recorded(name) for name in names]
    runner = FakeRunner(*recordings)
    provider(runner).submit(submission)
    assert [(args, input) for args, input, _ in runner.starts] == \
        [(as_passed(each, submission.session), each["input"])
         for each in recordings]


# ------------------------------------------------- a message, not a command

def test_a_command_reaches_the_agent_as_a_message_marked_by_a_space():
    pieces = []
    runner = FakeRunner(recorded("message-slash-as-text"))
    reply = provider(runner).submit(SLASH_CLEAR, pieces.append)
    [(_, input, _)] = runner.starts
    assert input == " " + SLASH_CLEAR.text
    assert reply.text == SLASH_CLEAR_REPLY
    assert "".join(pieces) == reply.text


@pytest.mark.parametrize("submission, name, reply", [
    (LINE_FEED, "message-line-feed-slash",
     "Typing /clear in this session does nothing, because that command "
     "isn't available here."),
    (PATH, "message-slash-path",
     "Each boot writes its kernel messages to /var/log/syslog, where you can "
     "trace what happened."),
    (PUNCTUATION, "message-slash-punctuation",
     "Lean doc comments begin with /-- and end with -/, so you can write "
     "`/-- Adds two naturals. -/` above a definition."),
], ids=["line feed", "path", "punctuation"])
def test_what_claude_code_takes_as_text_is_passed_as_written(
        submission, name, reply):
    runner = FakeRunner(recorded(name))
    assert provider(runner).submit(submission).text == reply
    [(_, input, _)] = runner.starts
    assert input == submission.text


def test_a_name_claude_code_does_not_know_is_marked_too():
    runner = FakeRunner(recorded("message-slash-unmatched"))
    reply = provider(runner).submit(SLASH_UNMATCHED)
    [(args, input, _)] = runner.starts
    assert input == " " + SLASH_UNMATCHED.text
    assert "--disable-slash-commands" in args
    assert reply.text == ("The quillmoss drifted past the old map, quiet as "
                          "the rain on Westbury's slate roofs.")


@pytest.mark.parametrize("text, given", [
    ("/clear the board", " /clear the board"),
    ("/model opus", " /model opus"),
    ("/quillmoss", " /quillmoss"),
    ("/var/log/syslog is full", "/var/log/syslog is full"),
    ("/-- a doc comment", "/-- a doc comment"),
    ("/.hidden", "/.hidden"),
    ("\n/clear", "\n/clear"),
    (" /clear", " /clear"),
    ("Please /clear it", "Please /clear it"),
    ("/", "/"),
    ("/ clear", "/ clear"),
    ("", ""),
])
def test_only_what_claude_code_reads_as_a_command_is_marked(text, given):
    assert as_message(text) == given


def test_a_memory_prompt_that_reads_as_a_command_is_marked_too():
    runner = FakeRunner(recorded("background"))
    provider(runner).background("/compact this", SCHEMA)
    [(_, input, _)] = runner.starts
    assert input == " /compact this"


# ----------------------------------------- what Claude Code says on its own

def test_a_run_claude_code_answered_itself_is_no_reply():
    pieces = []
    runner = FakeRunner(recorded("message-slash-command"))
    with pytest.raises(Unavailable) as refused:
        provider(runner).submit(SLASH_COMMAND, pieces.append)
    assert str(refused.value) == ("Claude Code answered the message itself, "
                                  "and the Model was not called")
    assert pieces == []
    assert len(runner.starts) == 1


def test_no_turn_alone_says_claude_code_answered_itself():
    def change(event):
        event.pop("local_command_outcome", None)

    with pytest.raises(Unavailable, match="answered the message itself"):
        provider(FakeRunner(changed("message-slash-command", change))
                 ).submit(SLASH_COMMAND)


def test_a_local_command_alone_says_claude_code_answered_itself():
    def change(event):
        if event["type"] == "result":
            event["num_turns"] = 1

    with pytest.raises(Unavailable, match="answered the message itself"):
        provider(FakeRunner(changed("message-slash-command", change))
                 ).submit(SLASH_COMMAND)


def test_a_failed_start_with_no_turn_is_a_failed_call():
    def change(event):
        event.pop("startup_failure_reason")
        event["errors"] = ["Something went wrong."]

    with pytest.raises(CallFailed, match="error_during_execution"):
        provider(FakeRunner(changed("message-resume-not-found", change))
                 ).background(PROMPT, SCHEMA)


def test_a_message_claude_code_made_up_is_no_part_of_the_reply():
    made_up = next(event for event in events(recorded("message-slash-command"))
                   if event["type"] == "assistant")
    made_up.pop("local_command_outcome")
    recording = recorded("message-resumed")
    stream = events(recording)
    pieces = []
    reply = provider(FakeRunner({**recording, "stdout": lines(
        stream[:-1] + [made_up] + stream[-1:])})).submit(LATER, pieces.append)
    assert reply.text == LATER_REPLY
    assert "".join(pieces) == reply.text


def test_the_message_is_the_input_and_the_context_ends_the_system_prompt():
    runner = FakeRunner(recorded("message-resumed"))
    provider(runner).submit(LATER)
    [(args, input, _)] = runner.starts
    assert input == LATER.text
    assert f"--append-system-prompt={CONTEXT}" in args
    assert "-p" in args and LATER.text not in args


def test_a_context_that_starts_like_a_flag_stays_the_context():
    runner = FakeRunner(recorded("message-resumed"))
    provider(runner).submit(Submission("s", "--- a rule\n- a row", "Hi."))
    [(args, _, _)] = runner.starts
    assert "--append-system-prompt=--- a rule\n- a row" in args


def test_an_empty_context_appends_nothing():
    runner = FakeRunner(recorded("message-resumed"))
    provider(runner).submit(Submission("proof-session-3", "", LATER.text))
    [(args, _, _)] = runner.starts
    assert not any(arg.startswith("--append-system-prompt") for arg in args)


def test_a_message_runs_in_the_workspace():
    runner = FakeRunner(recorded("message-resumed"))
    provider(runner, workspace="/workspace").submit(LATER)
    [(_, _, cwd)] = runner.starts
    assert cwd == "/workspace"


# ------------------------------------------------- one session at a time

class GatedRunner:
    """Replays a recording for every start. Each run holds after its first
    line until its gate is set, and the runner keeps, in order, when each
    run started and ended."""

    def __init__(self, recording):
        self.recording = recording
        self.gates = []
        self.log = []
        self.lock = threading.Lock()
        self.started = threading.Semaphore(0)

    def start(self, args, input, cwd):
        gate = threading.Event()
        with self.lock:
            number = len(self.gates)
            self.gates.append(gate)
            self.log.append(("start", number))
        runner = self

        class Logged(Replay):
            def wait(self):
                with runner.lock:
                    runner.log.append(("end", number))
                return super().wait()

        self.started.release()
        return Logged(self.recording, gate=gate)


def submitting(chosen, submission):
    thread = threading.Thread(target=chosen.submit, args=(submission,))
    thread.start()
    return thread


def test_two_messages_of_one_session_never_overlap():
    runner = GatedRunner(recorded("message-resumed"))
    chosen = provider(runner)
    first = submitting(chosen, LATER)
    assert runner.started.acquire(timeout=5)
    second = submitting(chosen, LATER)
    assert not runner.started.acquire(timeout=0.3)
    runner.gates[0].set()
    assert runner.started.acquire(timeout=5)
    runner.gates[1].set()
    first.join(5)
    second.join(5)
    assert runner.log == [("start", 0), ("end", 0), ("start", 1), ("end", 1)]
    assert chosen._sessions == {}


def test_two_sessions_never_wait_for_each_other():
    runner = GatedRunner(recorded("message-resumed"))
    chosen = provider(runner)
    first = submitting(chosen, LATER)
    assert runner.started.acquire(timeout=5)
    second = submitting(chosen, Submission("proof-session-4", CONTEXT,
                                           LATER.text))
    assert runner.started.acquire(timeout=5)
    assert runner.log == [("start", 0), ("start", 1)]
    for gate in runner.gates:
        gate.set()
    first.join(5)
    second.join(5)


def test_a_failed_message_lets_the_next_of_its_session_run():
    runner = FakeRunner(recorded("message-max-turns"),
                        recorded("message-resumed"))
    chosen = provider(runner)
    with pytest.raises(CallFailed):
        chosen.submit(TOOL_AGAIN)
    same = Submission(TOOL_AGAIN.session, CONTEXT, LATER.text)
    assert chosen.submit(same).text == LATER_REPLY
    assert chosen._sessions == {}


# ------------------------------------------------------------ the stream

def test_the_reply_streams_as_it_is_produced():
    recording = recorded("message-slash-unmatched")
    deltas = [event["event"]["delta"]["text"] for event in events(recording)
              if event["type"] == "stream_event"
              and event["event"].get("delta", {}).get("type") == "text_delta"]
    pieces = []
    reply = provider(FakeRunner(recording)).submit(SLASH_UNMATCHED,
                                                   pieces.append)
    assert pieces == deltas and len(pieces) > 10
    assert "".join(pieces) == reply.text


def test_pieces_come_before_the_run_ends():
    seen = []
    runner = FakeRunner(recorded("message-resumed"))
    provider(runner).submit(LATER, lambda piece:
                            seen.append(runner.runs[0].waited))
    assert seen and not any(seen)


def test_blocks_of_text_are_set_apart_in_the_stream_and_the_reply():
    recording = recorded("message-resumed")
    stream = events(recording)
    start = next(i for i, event in enumerate(stream)
                 if event["type"] == "stream_event"
                 and event["event"]["type"] == "content_block_start"
                 and event["event"]["content_block"]["type"] == "text")
    stop = next(i for i, event in enumerate(stream)
                if i > start and event["type"] == "stream_event"
                and event["event"]["type"] == "content_block_stop")
    block = stream[start:stop + 1]
    doubled = {**recording,
               "stdout": lines(stream[:stop + 1] + block + stream[stop + 1:])}
    pieces = []
    reply = provider(FakeRunner(doubled)).submit(LATER, pieces.append)
    assert reply.text == LATER_REPLY + "\n\n" + LATER_REPLY
    assert "".join(pieces) == reply.text


def test_a_piece_that_cannot_be_taken_stops_the_run_and_is_raised():
    class Gone(Exception):
        pass

    def refuse(piece):
        raise Gone(piece)

    runner = FakeRunner(recorded("message-resumed"))
    with pytest.raises(Gone):
        provider(runner).submit(LATER, refuse)
    [run] = runner.runs
    assert run.stopped.is_set() and run.waited


def test_a_subagents_text_is_no_part_of_the_reply():
    recording = recorded("message-resumed")
    stream = events(recording)
    theirs = []
    for event in stream:
        if event["type"] in ("assistant", "stream_event"):
            copy = json.loads(json.dumps(event))
            copy["parent_tool_use_id"] = "toolu_recorded99"
            for block in (copy.get("message") or {}).get("content", []):
                if block.get("type") == "text":
                    block["text"] = "A subagent's words."
            delta = (copy.get("event") or {}).get("delta") or {}
            if delta.get("type") == "text_delta":
                delta["text"] = "A subagent's words."
            theirs.append(copy)
    pieces = []
    reply = provider(FakeRunner({**recording, "stdout": lines(
        stream[:1] + theirs + stream[1:])})).submit(LATER, pieces.append)
    assert reply.text == LATER_REPLY
    assert "".join(pieces) == reply.text


def test_a_reply_with_tool_calls_gives_only_the_agents_text():
    pieces = []
    reply = provider(FakeRunner(recorded("message-with-tool"))).submit(
        TOOL, pieces.append)
    assert reply.text == "The tool returned exactly: `lantern-3d594d5624ad`"
    assert "".join(pieces) == reply.text


# ------------------------------------------------------- the context bar

def test_the_reply_carries_what_the_context_bar_needs():
    reply = provider(FakeRunner(recorded("message-slash-unmatched"))).submit(
        SLASH_UNMATCHED)
    # The one call's input, 2 + 23,752 written to the cache, and its
    # output, 164, as its message_delta reports them.
    assert (reply.context_tokens, reply.context_window) == \
        (2 + 23752 + 164, 1_000_000)


def test_the_context_is_that_of_the_last_call_not_the_runs_sum():
    recording = recorded("message-with-tool")
    reply = provider(FakeRunner(recording)).submit(TOOL)
    assert reply.context_tokens == 2 + 77 + 21888 + 25
    usage = events(recording)[-1]["usage"]
    summed = sum(usage[key] for key in (
        "input_tokens", "cache_creation_input_tokens",
        "cache_read_input_tokens", "output_tokens"))
    assert summed > reply.context_tokens


def test_without_a_delta_the_context_comes_from_the_assistant_message():
    recording = recorded("message-resumed")
    stream = [event for event in events(recording)
              if event["type"] != "stream_event"]
    reply = provider(FakeRunner({**recording, "stdout": lines(stream)})
                     ).submit(LATER)
    usage = next(event["message"]["usage"] for event in stream
                 if event["type"] == "assistant")
    assert reply.context_tokens == usage["input_tokens"] + \
        usage["cache_creation_input_tokens"] + \
        usage["cache_read_input_tokens"] + usage["output_tokens"]
    assert reply.context_window == 1_000_000


def test_numbers_the_provider_did_not_report_are_none():
    recording = recorded("message-resumed")
    stream = []
    for event in events(recording):
        if event["type"] == "stream_event":
            continue
        if event["type"] == "assistant":
            event["message"].pop("usage")
        if event["type"] == "result":
            event.pop("modelUsage")
        stream.append(event)
    reply = provider(FakeRunner({**recording, "stdout": lines(stream)})
                     ).submit(LATER)
    assert reply == Reply(LATER_REPLY, None, None)


# ------------------------------------------- the agent's tools and settings

def test_the_tool_server_and_its_permission_tool_are_passed():
    runner = FakeRunner(recorded("message-resumed"))
    provider(runner, tool_server="http://127.0.0.1:9000/mcp",
             permission_tool="decide").submit(LATER)
    [(args, _, _)] = runner.starts
    assert json.loads(value(args, "--mcp-config")) == {"mcpServers": {
        "theophilus": {"type": "http", "url": "http://127.0.0.1:9000/mcp",
                       "alwaysLoad": True}}}
    assert value(args, "--permission-prompt-tool") == \
        "mcp__theophilus__decide"
    assert value(args, "--permission-mode") == "default"


def test_the_mcp_server_list_is_read_before_each_message():
    servers = [[], [{"name": "fares", "type": "http",
                     "url": "https://fares.example/mcp"}]]
    runner = FakeRunner(recorded("message-resumed"),
                        recorded("message-resumed"))
    chosen = provider(runner, mcp_servers=lambda: servers.pop(0))
    chosen.submit(LATER)
    chosen.submit(LATER)
    first, second = (json.loads(value(args, "--mcp-config"))["mcpServers"]
                     for args, _, _ in runner.starts)
    assert list(first) == ["theophilus"]
    assert second == {"fares": {"type": "http",
                                "url": "https://fares.example/mcp"},
                      "theophilus": {"type": "http",
                                     "url": "http://127.0.0.1:8765/mcp",
                                     "alwaysLoad": True}}


def test_the_accounts_connectors_are_available_by_default():
    runner = FakeRunner(recorded("message-resumed"))
    ClaudeCodeProvider(runner, tool_server=PROOF["tool_server"],
                       permission_tool="approve").submit(LATER)
    [(args, _, _)] = runner.starts
    # Waited for as the run starts, and not kept out.
    assert json.loads(value(args, "--settings")) == \
        {"autoMemoryEnabled": False, "disableAllHooks": True,
         "autoCompactEnabled": False, **WITH_CONNECTORS}
    assert not any("disableClaudeAiConnectors" in arg for arg in args)
    assert "--strict-mcp-config" not in args


def test_the_accounts_connectors_are_kept_out_by_the_setting():
    runner = FakeRunner(recorded("message-resumed"))
    provider(runner, connectors=False).submit(LATER)
    [(args, _, _)] = runner.starts
    assert json.loads(value(args, "--settings")) == \
        {"autoMemoryEnabled": False, "disableAllHooks": True,
         "autoCompactEnabled": False, "disableClaudeAiConnectors": True,
         **WAITED_FOR}


@pytest.mark.parametrize("connectors", [True, False])
def test_no_message_loads_plugins_other_servers_commands_or_memory(
        connectors):
    runner = FakeRunner(recorded("message-resumed"))
    provider(runner, connectors=connectors).submit(LATER)
    [(args, _, _)] = runner.starts
    assert "--setting-sources=" in args and "--setting-sources" not in args
    # Held to its own servers with the connectors off alone: no
    # settings source keeps the other servers out either way.
    assert ("--strict-mcp-config" in args) is not connectors
    assert "--disable-slash-commands" in args
    assert args.count("--settings") == 1
    assert json.loads(value(args, "--settings"))["autoMemoryEnabled"] is False


def test_the_model_and_the_turns_are_left_to_claude_code_unless_set():
    runner = FakeRunner(recorded("message-resumed"))
    ClaudeCodeProvider(runner, tool_server=PROOF["tool_server"],
                       permission_tool="approve").submit(LATER)
    [(args, _, _)] = runner.starts
    # With no model, the account's default: test_claude_code_models.py.
    assert value(args, "--model") == "default" and "--max-turns" not in args
    runner = FakeRunner(recorded("message-resumed"))
    provider(runner).submit(LATER)
    [(args, _, _)] = runner.starts
    assert (value(args, "--model"), value(args, "--max-turns")) == \
        ("haiku", "3")


# --------------------------------------------------- the size of an argument

def test_a_context_longer_than_one_argument_is_refused_before_any_start():
    context = "語" * 50_000
    runner = FakeRunner(recorded("message-resumed"))
    with pytest.raises(Unavailable) as refused:
        provider(runner).submit(Submission("s-1", context, "Hi."))
    size = len(f"--append-system-prompt={context}".encode("utf-8")) + 1
    assert size == 150_024
    message = str(refused.value)
    assert "session context" in message
    assert f"{size:,}" in message and f"{ARGUMENT_LIMIT:,}" in message
    assert runner.starts == []


def test_a_context_that_fits_one_argument_is_passed():
    flag = len("--append-system-prompt=")
    room = ARGUMENT_LIMIT - 1 - flag
    context = "語" * (room // 3) + "a" * (room % 3)
    runner = FakeRunner(recorded("message-resumed"))
    provider(runner).submit(Submission("s-1", context, "Hi."))
    [(args, _, _)] = runner.starts
    assert len(args[-3].encode("utf-8")) + 1 == ARGUMENT_LIMIT
    runner = FakeRunner(recorded("message-resumed"))
    with pytest.raises(Unavailable):
        provider(runner).submit(Submission("s-1", context + "a", "Hi."))
    assert runner.starts == []


def test_any_other_argument_too_long_is_refused_by_its_name():
    schema = {"type": "object", "description": "x" * ARGUMENT_LIMIT}
    runner = FakeRunner(recorded("background"))
    with pytest.raises(Unavailable, match="--json-schema"):
        provider(runner).background(PROMPT, schema)
    assert runner.starts == []


def test_a_long_message_is_no_argument():
    runner = FakeRunner(recorded("message-resumed"))
    provider(runner).submit(Submission("s-1", "", "語" * 100_000))
    [(_, input, _)] = runner.starts
    assert len(input) == 100_000


# --------------------------------------------------------- a memory prompt

def test_a_memory_prompt_gives_the_answer_the_schema_describes():
    recording = recorded("background")
    answer = provider(FakeRunner(recording)).background(PROMPT, SCHEMA)
    assert answer == Answer('{"colour":"Yellow","legs":8}',
                            events(recording)[-1]["usage"])


def test_a_memory_prompt_is_one_stateless_call_with_no_tools():
    runner = FakeRunner(recorded("background"))
    provider(runner, connectors=True,
             empty_directory="/run/empty").background(PROMPT, SCHEMA)
    [(args, input, cwd)] = runner.starts
    assert input == PROMPT and PROMPT not in args
    assert cwd == "/run/empty"
    assert value(args, "--tools") == ""
    assert "--no-session-persistence" in args
    assert "--disable-slash-commands" in args
    assert "--strict-mcp-config" in args and "--mcp-config" not in args
    assert json.loads(value(args, "--settings")) == \
        {"autoMemoryEnabled": False, "disableAllHooks": True,
         "disableClaudeAiConnectors": True}
    assert value(args, "--system-prompt") == BACKGROUND_SYSTEM_PROMPT
    assert f"--json-schema={json.dumps(SCHEMA)}" in args
    assert not {"--resume", "--session-id", "--permission-prompt-tool",
                "--include-partial-messages"} & set(args)
    assert not any(arg.startswith("--append-system-prompt") for arg in args)


def test_a_memory_prompt_is_started_as_it_was_recorded():
    recording = recorded("background")
    runner = FakeRunner(recording)
    provider(runner).background(PROMPT, SCHEMA)
    assert runner.starts[0][:2] == (as_passed(recording, "no session"),
                                    recording["input"])


def test_the_structured_answer_is_given_before_the_text():
    def change(event):
        if event["type"] == "result":
            event["result"] = "Here is the answer."

    answer = provider(FakeRunner(changed("background", change))).background(
        PROMPT, SCHEMA)
    assert answer.text == '{"colour":"Yellow","legs":8}'


def test_a_structured_answer_keeps_every_script_as_it_is():
    def change(event):
        if event["type"] == "result":
            event["structured_output"] = {"colour": "amarillo limón",
                                          "legs": 8}

    answer = provider(FakeRunner(changed("background", change))).background(
        PROMPT, SCHEMA)
    assert answer.text == '{"colour":"amarillo limón","legs":8}'


def test_without_a_structured_answer_the_text_is_given():
    def change(event):
        if event["type"] == "result":
            event.pop("structured_output")
            event["result"] = "Yellow, and eight."

    answer = provider(FakeRunner(changed("background", change))).background(
        PROMPT, SCHEMA)
    assert answer.text == "Yellow, and eight."


# ---------------------------------------------------------------- errors

def test_unavailable_when_the_user_is_not_signed_in():
    runner = FakeRunner(recorded("background-signed-out"))
    with pytest.raises(Unavailable, match="authentication_failed"):
        provider(runner).background(SIGNED_OUT_PROMPT, SIGNED_OUT_SCHEMA)


def test_unavailable_when_the_program_is_absent():
    runner = FakeRunner(refuse=FileNotFoundError(2, "No such file or "
                                                    "directory"))
    with pytest.raises(Unavailable):
        provider(runner).submit(LATER)
    with pytest.raises(Unavailable):
        provider(runner).background(PROMPT, SCHEMA)


def test_unavailable_when_the_program_ends_before_it_starts():
    nothing = {"stdout": [], "code": 127,
               "stderr": "launcher: could not start claude: [Errno 2] No "
                         "such file or directory: '/usr/bin/claude'\n"}
    with pytest.raises(Unavailable, match="could not start claude"):
        provider(FakeRunner(nothing)).background(PROMPT, SCHEMA)


def refused(category, status=None):
    """The signed-out recording, with its assistant message's error
    category set to category, and its result's api_error_status to
    status."""
    def change(event):
        if event["type"] == "assistant":
            event["error"] = category
        if event["type"] == "result":
            event["api_error_status"] = status

    return changed("background-signed-out", change)


# model_not_found is a ModelUnavailable, which says so in a sentence of its
# own that names the model: test_claude_code_models.py.
@pytest.mark.parametrize("category", [
    "authentication_failed", "oauth_org_not_allowed", "account_on_hold",
    "billing_error", "rate_limit", "overloaded", "cloud_credential_error"])
def test_unavailable_when_the_call_is_refused_before_the_model(category):
    with pytest.raises(Unavailable, match=category):
        provider(FakeRunner(refused(category))).background(PROMPT, SCHEMA)


@pytest.mark.parametrize("category", [
    "server_error", "invalid_request", "max_output_tokens", "unknown"])
def test_call_failed_when_the_call_was_made_and_failed(category):
    with pytest.raises(CallFailed, match=category):
        provider(FakeRunner(refused(category))).background(PROMPT, SCHEMA)


@pytest.mark.parametrize("status", [401, 403, 429, 529])
def test_unavailable_when_the_result_names_a_refusing_status(status):
    with pytest.raises(Unavailable, match=str(status)):
        provider(FakeRunner(refused(None, status))).background(PROMPT,
                                                               SCHEMA)


def test_unavailable_when_an_overload_ends_the_turn():
    # A 529 that ends the turn: the assistant message carries
    # "server_error", and the result's api_error_status is 529.
    with pytest.raises(Unavailable, match="529"):
        provider(FakeRunner(refused("server_error", 529))).background(
            PROMPT, SCHEMA)


def test_call_failed_when_a_server_error_ends_the_turn():
    with pytest.raises(CallFailed, match="server_error"):
        provider(FakeRunner(refused("server_error", 500))).background(
            PROMPT, SCHEMA)


def test_unavailable_when_claude_code_refuses_to_start():
    def change(event):
        event["startup_failure_reason"] = "cwd_unavailable"
        event["errors"] = ["The working directory can't be read."]

    with pytest.raises(Unavailable, match="cwd_unavailable"):
        provider(FakeRunner(changed("message-resume-not-found", change))
                 ).background(PROMPT, SCHEMA)


def test_call_failed_when_the_turns_run_out_and_it_carries_the_usage():
    recording = recorded("message-max-turns")
    with pytest.raises(CallFailed, match="error_max_turns") as failed:
        provider(FakeRunner(recording), max_turns=1).submit(TOOL_AGAIN)
    assert failed.value.usage == events(recording)[-1]["usage"]


def test_call_failed_when_a_started_run_ends_without_a_result():
    recording = recorded("message-resumed")
    cut = {**recording, "stdout": recording["stdout"][:8], "code": 143}
    with pytest.raises(CallFailed, match="143"):
        provider(FakeRunner(cut)).submit(LATER)


def test_call_failed_when_the_program_fails_after_a_result():
    recording = recorded("message-resumed")
    with pytest.raises(CallFailed, match="exit code 1"):
        provider(FakeRunner({**recording, "code": 1})).submit(LATER)


def test_a_run_longer_than_the_timeout_is_stopped():
    runner = FakeRunner(recorded("message-resumed"), hold=True)
    with pytest.raises(TimedOut, match="stopped after 0.05 seconds") as cut:
        provider(runner, timeout=0.05).submit(LATER)
    assert runner.runs[0].stopped.is_set()
    assert isinstance(cut.value, CallFailed)
    assert (cut.value.reason, cut.value.timed_out_after,
            cut.value.exit_code) == ("timed_out", 0.05, 143)


def test_a_run_that_ends_in_time_is_never_stopped_afterwards():
    runner = FakeRunner(recorded("message-resumed"))
    assert provider(runner, timeout=0.05).submit(LATER).text == LATER_REPLY
    time.sleep(0.15)
    assert not runner.runs[0].stopped.is_set()


def test_no_run_is_stopped_without_a_timeout():
    runner = FakeRunner(recorded("message-resumed"))
    provider(runner).submit(LATER)
    assert not runner.runs[0].stopped.is_set()


# ----------------------------------------------- a conversation not found

def test_a_conversation_not_found_is_known_by_its_words_alone():
    def change(event):
        event.pop("startup_failure_reason")

    runner = FakeRunner(changed("message-resume-not-found", change),
                        recorded("message-slash-as-text"))
    provider(runner).submit(SLASH_CLEAR)
    assert "--session-id" in runner.starts[1][0]


def test_a_conversation_not_found_is_known_by_its_reason_alone():
    def change(event):
        event["errors"] = []

    runner = FakeRunner({**changed("message-resume-not-found", change),
                         "stderr": ""}, recorded("message-slash-as-text"))
    provider(runner).submit(SLASH_CLEAR)
    assert "--session-id" in runner.starts[1][0]


def test_a_run_that_succeeded_never_starts_a_new_conversation():
    recording = {**recorded("message-resumed"),
                 "stderr": "No conversation found with session ID: "
                           "00000000-0000-4000-8000-000000000009\n"}
    runner = FakeRunner(recording)
    assert provider(runner).submit(LATER).text == LATER_REPLY
    assert len(runner.starts) == 1


def test_a_new_conversation_is_started_only_when_none_is_found():
    runner = FakeRunner(recorded("message-max-turns"))
    with pytest.raises(CallFailed):
        provider(runner, max_turns=1).submit(TOOL_AGAIN)
    assert len(runner.starts) == 1
