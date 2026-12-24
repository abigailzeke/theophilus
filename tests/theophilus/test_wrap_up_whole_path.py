"""The whole path of a wrap-up, with nothing faked but the Model: the
composition root on a temporary directory, a real memory with the key its
first start makes, a made-up conversation over HTTP, "New session", the
Worker running the consolidation's tasks to done on canned answers, shaped
as Mind Palace's own tests shape them, and a new session whose context
holds what the first one said. Then two starts at once on one directory.

The Model is faked as a Runner, in place of Claude Code: a message's run
replays recordings of Claude Code, and a memory prompt's run answers by
the schema it is given, in the event stream of a recording of a memory
prompt."""

import json
import re
import threading
import time

import mindpalace
from clocks import FRIDAY, NOON, holding_memory, palace_of, running_from
from first_words_support import WordsRefused
from test_claude_code import Replay, changed, conversation, recorded, value
from test_composition import environment, placed, request
from theophilus.composition import StartRefused, Theophilus, configuration

USER, AGENT = "Ana Lima", "Lark"
FIRST = "My sister Wren keeps bees in Harrowgate."
SECOND = "She sells the honey at the Saturday market."
LATER = "What does my sister keep?"

EPISODE = "Ana Lima's sister Wren keeps bees in Harrowgate."
WREN = "Ana Lima's sister, who keeps bees in Harrowgate."
SUMMARY = "Ana Lima told Lark that her sister Wren keeps bees in Harrowgate."

CONTEXT_FLAG = "--append-system-prompt="
SCHEMA_FLAG = "--json-schema="


def canned(prompt, schema):
    """The Model's answer to a memory prompt, by the answer its schema
    asks for: an EXTRACT finds one episode, said in the user's first
    message, and one new entity; a DECIDE, and a day's pass, find no
    event; a day's summary is one sentence. Each is shaped as Mind
    Palace's own fixtures shape it."""
    asked = schema.get("properties", {})
    if "new_entities" in asked:
        user = re.search(rf"\[([0-9]+)\] {USER}, the user", prompt).group(1)
        said = re.search(rf'<message id="([0-9]+)"[^>]*sender="{USER}">\s*'
                         rf"{re.escape(FIRST)}", prompt).group(1)
        return {"new_entities": [{"name": "Wren", "aliases": [],
                                  "index_line": WREN}],
                "episodes": [{"sentence": EPISODE, "kind": "happening",
                              "entities": [int(user), "Wren"],
                              "message": int(said), "when": None}]}
    if "events" in asked:
        return {"events": [], **({"joins": []} if "joins" in asked else {})}
    if "summary" in asked:
        return {"summary": SUMMARY}
    raise AssertionError(f"no canned answer for {sorted(asked)}")


def answered(output):
    """The recording of a memory prompt, with output as its answer."""
    def change(event):
        if event.get("type") == "result":
            event["structured_output"] = output
            event["result"] = json.dumps(output)
    return changed("background", change)


class ModelRunner:
    """Claude Code with the Model behind it, faked: a memory prompt's run
    answers what canned gives for its schema; a message's run replays a
    recording, the reply of a first message for a conversation it has not
    started, after --resume finds none, and the reply of a later one for a
    conversation it has. With hold, a memory prompt's run waits after its
    first line until it is stopped; with gate, a message's run waits so
    until gate is set. It keeps each start's arguments, input and working
    directory, and each run."""

    def __init__(self, answer=canned, hold=False, gate=None):
        self.answer = answer
        self.hold = hold
        self.gate = gate
        self.started = set()
        self.starts = []
        self.runs = []
        self.prompted = threading.Event()
        self._lock = threading.Lock()

    def start(self, args, input, cwd):
        schema = next((arg[len(SCHEMA_FLAG):] for arg in args
                       if arg.startswith(SCHEMA_FLAG)), None)
        with self._lock:
            self.starts.append((list(args), input, cwd))
            if schema is not None:
                run = Replay(answered(self.answer(input, json.loads(schema))),
                             hold=self.hold)
                self.prompted.set()
            elif "--resume" in args:
                run = Replay(recorded(
                    "message-resumed" if value(args, "--resume") in
                    self.started else "message-resume-not-found"),
                    gate=self.gate)
            else:
                self.started.add(value(args, "--session-id"))
                run = Replay(recorded("message-slash-unmatched"),
                             gate=self.gate)
            self.runs.append(run)
        return run

    def messages(self):
        """The arguments of each message's run, in order."""
        return [args for args, _, _ in self.starts
                if not any(arg.startswith(SCHEMA_FLAG) for arg in args)]

    def prompts(self):
        """The arguments and the working directory of each memory prompt's
        run, in order."""
        return [(args, cwd) for args, _, cwd in self.starts
                if any(arg.startswith(SCHEMA_FLAG) for arg in args)]


def tasks(theophilus):
    """The memory's tasks, oldest first, each by its kind and its state,
    read through Mind Palace's own listing."""
    return [(task["kind"], task["state"])
            for task in reversed(palace_of(theophilus).tasks())]


def settled(theophilus, wanted, seconds=20):
    """Waits until the memory's tasks are those wanted, and gives them, once
    the App's record has what the memory took last."""
    ends = time.monotonic() + seconds
    while time.monotonic() < ends:
        if tasks(theophilus) == wanted:
            break
        time.sleep(0.05)
    # Held through a write of the memory and of the record after it.
    with theophilus.memory.inner._lock:
        return tasks(theophilus)


def said(theophilus, conversation_id, text):
    status, sent = request(theophilus, "POST", "/api/messages",
                           {"id": conversation_id, "text": text})
    assert status == 200 and sent[-1][0] == "reply", sent
    return sent[-1][1]


def context_of(args):
    return next(arg[len(CONTEXT_FLAG):] for arg in args
                if arg.startswith(CONTEXT_FLAG))


def test_a_new_session_starts_from_what_the_session_before_it_said(
        tmp_path):
    config = placed(tmp_path)
    runner = WordsRefused(ModelRunner())
    friday = running_from(FRIDAY)
    theophilus = holding_memory(
        Theophilus(config, runner=runner, clock=friday), friday)
    theophilus.start()
    try:
        assert request(theophilus, "PUT", "/api/names",
                       {"agent": AGENT, "user": USER})[0] == 200
        said(theophilus, "m-1", FIRST)
        said(theophilus, "m-2", SECOND)
        status, read = request(theophilus, "GET", "/api/messages")
        first = read["session"]
        assert len(read["messages"]) == 4

        assert request(theophilus, "POST", "/api/new-session", {}) == \
            (200, {"wrapped_up": first})
        status, read = request(theophilus, "GET", "/api/messages")
        # The session just wrapped up stays in view, among the earlier
        # messages.
        earlier = read.pop("earlier")
        assert (status, read) == \
            (200, {"session": None, "messages": [], "context_tokens": None,
                   "context_window": None, "answering": None,
                   "first_words": False, "behind": False})
        assert [message["session"] for message in earlier["messages"]] == \
            [first] * 4
        assert settled(theophilus, [("extract", "done"),
                                    ("decide", "done")]) == \
            [("extract", "done"), ("decide", "done")]

        said(theophilus, "m-3", LATER)
        status, read = request(theophilus, "GET", "/api/messages")
        later = read["session"]
        assert later != first
        assert [message["text"] for message in read["messages"]][1:] == \
            [LATER]
        # A fresh context in the provider too: the new session's
        # conversation is a new one, which --resume does not find.
        *_, resume, new = runner.messages()
        assert value(resume, "--resume") == value(new, "--session-id") == \
            conversation(later) != conversation(first)
        context = context_of(new)
        assert EPISODE in context and f"Wren — {WREN}" in context
        assert all(EPISODE not in context_of(args)
                   for args in runner.messages()[:-2])
    finally:
        theophilus.stop()
    with mindpalace.MindPalace(config.memory_dir,
                               config.memory_key_file.read_text()) as palace:
        assert [(task["kind"], task["state"], task["attempts"])
                for task in reversed(palace.tasks())] == \
            [("extract", "done", 0), ("decide", "done", 0)]


def test_two_starts_at_once_on_one_directory_one_is_refused(tmp_path):
    config = placed(tmp_path)
    Theophilus(config).stop()
    made, refused = [], []
    barrier = threading.Barrier(2)

    def start():
        theophilus = Theophilus(config, runner=ModelRunner())
        barrier.wait(5)
        try:
            theophilus.start()
        except StartRefused as error:
            refused.append(str(error))
            theophilus.stop()
        else:
            made.append(theophilus)

    starting = [threading.Thread(target=start) for _ in range(2)]
    for thread in starting:
        thread.start()
    for thread in starting:
        thread.join(20)
    try:
        assert len(made) == 1 and len(refused) == 1
        assert str(config.memory_dir) in refused[0]
        assert request(made[0], "GET", "/api/names")[0] == 200
    finally:
        for theophilus in made:
            theophilus.stop()
    again = Theophilus(config, runner=ModelRunner())
    again.start()
    again.stop()


def test_a_day_ended_is_summarised_once_its_session_is_consolidated(
        tmp_path):
    config = placed(tmp_path)
    # Theophilus runs from Wednesday's noon, and the memory, which the
    # Worker's request reads, from the Friday after.
    theophilus = holding_memory(
        Theophilus(config, runner=ModelRunner(),
                   clock=running_from(NOON)),
        running_from(FRIDAY))
    theophilus.start()
    try:
        request(theophilus, "PUT", "/api/names",
                {"agent": AGENT, "user": USER})
        said(theophilus, "m-1", FIRST)
        said(theophilus, "m-2", SECOND)
        request(theophilus, "POST", "/api/new-session", {})
        # Nothing but the Worker's own request after the queue ran empty
        # queues the day: its pass, which finds nothing, then its
        # summary.
        wanted = [("extract", "done"), ("decide", "done"),
                  ("decide_day", "done"), ("rollup_day", "done")]
        assert settled(theophilus, wanted) == wanted
    finally:
        theophilus.stop()


def test_the_entry_point_refuses_a_second_start_on_one_memory(tmp_path):
    import os
    import subprocess
    import sys
    from test_composition import SOURCE, run_entry_point
    first, address = run_entry_point(tmp_path)
    try:
        given = {**os.environ, **environment(tmp_path),
                 "PYTHONPATH": str(SOURCE),
                 "THEOPHILUS_PROVIDER_COMMAND": str(tmp_path / "none")}
        done = subprocess.run([sys.executable, "-m", "theophilus"],
                              env=given, capture_output=True, text=True,
                              timeout=60)
        assert done.returncode == 0
        assert f"another Theophilus is running on the memory in " \
               f"{configuration(given).memory_dir}" in done.stderr
    finally:
        first.terminate()
        first.wait(20)
        first.stderr.close()
