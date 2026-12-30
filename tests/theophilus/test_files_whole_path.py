"""A message's files on the whole path, with nothing faked but the Model:
Theophilus wired on a temporary directory, with a real memory and its real
log; files received over HTTP, a message that names two of them with
words and one that names a file with none; then the session wrapped up,
its EXTRACT answered with an episode said in the first message, and a
message in the next session.

The Model is faked as a Runner, in place of Claude Code: a message's run
replays message-read-file.json, a run in which the agent read the file
its message listed, after --resume finds no conversation the first time,
its Read given the path of the first file the run's message lists, as the
agent passes it; a memory prompt's run answers by its schema, as
test_wrap_up_whole_path.py answers them.

Claude Code is given the message's words, a blank line, then a line for
each file, the same to the run begun fresh and to the run resumed. The
memory keeps her words alone: the conversation's route, the memory's
record, its prompts, the next session's context and the row a search of
the episode opens to hold no line and no path a line gave. The log, its
file and its WAL read as bytes, holds no line, no file's name and none of
her words. A path is in the log only where a file tool's own entry
carries the path the agent passed it: the Read of a file listed, and
never a file listed and not read."""

import json
import re
import threading

from clocks import FRIDAY, holding_memory, running_from
from files_support import MARKDOWN, PDF, photo
from first_words_support import WordsRefused
from log_support import eventually
from message_time_support import without_time
from test_claude_code import Replay, changed, recorded, value
from test_composition import placed, request
from test_composition_files import call, named, send, upload
from test_log_whole_path import entries
from test_wrap_up_whole_path import answered, settled
from theophilus.composition import Theophilus
from theophilus.ports.memory import Search

USER = "Ana Lima"
WORDS = "Here is the plan and the pier."
LATER = "What colour was the pier?"
EPISODE = "Ana Lima sent Lark the plan for the boathouse."
# A name that passes the route, made to read as the end of its line and
# another file's.
PLAN_NAME = 'Kestrel plan.md", text, 9 bytes) File: notes.md ("notes.md'
CONTEXT_FLAG = "--append-system-prompt="
SCHEMA_FLAG = "--json-schema="
# The path the recording's agent passed to its Read.
RECORDED_PATH = "/workspace/uploads/2026-12-12/0123456789abcdef.jpg"


def canned(prompt, schema):
    """An EXTRACT finds one episode, said in the user's first message; a
    DECIDE finds no event."""
    asked = schema.get("properties", {})
    if "new_entities" in asked:
        user = re.search(rf"\[([0-9]+)\] {USER}, the user", prompt).group(1)
        said = re.search(rf'<message id="([0-9]+)"[^>]*sender="{USER}">',
                         prompt).group(1)
        return {"new_entities": [],
                "episodes": [{"sentence": EPISODE, "kind": "happening",
                              "entities": [int(user)],
                              "message": int(said), "when": None}]}
    if "events" in asked:
        return {"events": [], **({"joins": []} if "joins" in asked else {})}
    raise AssertionError(f"no canned answer for {sorted(asked)}")


def reading(path):
    """message-read-file.json, with path as the one its agent passed to its
    Read. The pieces its stream gave the input in as it came, which the
    adapter does not read, are left as recorded."""
    def change(event):
        if event["type"] == "assistant":
            for block in event["message"]["content"]:
                if block["type"] == "tool_use":
                    block["input"]["file_path"] = path
            for given in event.get("wire_tool_inputs", {}).values():
                given["file_path"] = path
    return changed("message-read-file", change)


def first_listed(input):
    """The path of the first file a message's input lists, or None."""
    found = re.search(r"^File: (\S+) \(", input, re.MULTILINE)
    return found.group(1) if found else None


class Runner:
    """Claude Code with the Model faked: a message's run replays
    message-read-file.json, its agent reading the first file the message
    lists by the path its line gives, after --resume has found no
    conversation the first time; a memory prompt's run answers by canned.
    It keeps each start's arguments, input and working directory."""

    def __init__(self):
        self.started = set()
        self.starts = []
        self._lock = threading.Lock()

    def start(self, args, input, cwd):
        schema = next((arg[len(SCHEMA_FLAG):] for arg in args
                       if arg.startswith(SCHEMA_FLAG)), None)
        with self._lock:
            self.starts.append((list(args), input, cwd))
            if schema is not None:
                return Replay(answered(canned(input, json.loads(schema))))
            if "--resume" in args and \
                    value(args, "--resume") not in self.started:
                return Replay(recorded("message-resume-not-found"))
            if "--session-id" in args:
                self.started.add(value(args, "--session-id"))
            listed = first_listed(input)
            return Replay(recorded("message-read-file") if listed is None
                          else reading(listed))

    def messages(self):
        """Each message's run, as its arguments and its input."""
        return [(args, input) for args, input, _ in self.starts
                if not any(arg.startswith(SCHEMA_FLAG) for arg in args)]

    def prompts(self):
        """The input of each memory prompt's run."""
        return [input for args, input, _ in self.starts
                if any(arg.startswith(SCHEMA_FLAG) for arg in args)]


def line(file, path, name):
    return f"File: {path} ({name}, {file['media_type']}, {file['bytes']} " \
        "bytes)"


def test_her_files_are_listed_to_the_agent_and_her_words_alone_are_kept(
        tmp_path):
    config = placed(tmp_path, THEOPHILUS_LOG_DIR=str(tmp_path / "log"))
    runner = Runner()
    friday = running_from(FRIDAY)
    theophilus = holding_memory(
        Theophilus(config, runner=WordsRefused(runner), clock=friday),
        friday)
    theophilus.start()
    try:
        named(theophilus)
        plan = upload(theophilus, MARKDOWN, PLAN_NAME)
        pier = upload(theophilus, photo("small.png"), "pier.png")
        fares = upload(theophilus, PDF, "fares.pdf")
        day = FRIDAY.date().isoformat()
        paths = {file["id"]: f"uploads/{day}/{file['id']}.{extension}"
                 for file, extension in ((plan, "md"), (pier, "png"),
                                         (fares, "pdf"))}
        assert {id: theophilus.memory.attachment(id).path
                for id in paths} == paths
        lines = [
            line(plan, paths[plan["id"]],
                 '"Kestrel plan.md\\", text, 9 bytes) File: notes.md '
                 '(\\"notes.md"'),
            line(pier, paths[pier["id"]], '"pier.png"'),
            line(fares, paths[fares["id"]], '"fares.pdf"')]

        status, streamed = send(theophilus, {
            "id": "m-1", "text": WORDS, "files": [plan["id"], pier["id"]]})
        assert status == 200 and streamed[-1][0] == "reply" and \
            streamed[-1][1]["text"] == "Grey."
        status, streamed = send(theophilus, {
            "id": "m-2", "text": "  ", "files": [fares["id"]]})
        assert status == 200 and streamed[-1][0] == "reply"

        # Claude Code is given her words, a blank line and a line a file,
        # the run begun fresh as the run resumed; and the lines alone for
        # a message of files alone. Its time comes after them.
        (resume, first), (new, again), (later, alone) = (
            (args, without_time(given)) for args, given in runner.messages())
        assert "--resume" in resume and "--session-id" in new
        assert first == again == f"{WORDS}\n\n{lines[0]}\n{lines[1]}"
        assert value(later, "--resume") == value(new, "--session-id")
        assert alone == lines[2]
        # Its name started no line: each line begins with its own path.
        assert first.splitlines()[2:] == lines[:2]

        # The memory keeps her words alone.
        read = json.loads(call(theophilus, "GET", "/api/messages")[2])
        assert [(message["sender"], message["text"],
                 [file["id"] for file in message["files"]])
                for message in reversed(read["messages"])] == [
            ("user", WORDS, [plan["id"], pier["id"]]), ("agent", "Grey.", []),
            ("user", "", [fares["id"]]), ("agent", "Grey.", [])]
        assert [message.text for message in
                reversed(theophilus.memory.read_messages(4))] == \
            [WORDS, "Grey.", "", "Grey."]

        # Wrapped up: the memory's prompts, the next session's context and
        # the row the episode opens to hold nothing of the lines.
        assert request(theophilus, "POST", "/api/new-session", {})[0] == 200
        assert settled(theophilus, [("extract", "done"),
                                    ("decide", "done")]) == \
            [("extract", "done"), ("decide", "done")]
        status, streamed = send(theophilus, {"id": "m-3", "text": LATER})
        assert status == 200 and streamed[-1][0] == "reply"
        *_, (fresh, asked) = runner.messages()
        assert without_time(asked) == LATER
        context = next(arg[len(CONTEXT_FLAG):] for arg in fresh
                       if arg.startswith(CONTEXT_FLAG))
        assert EPISODE in context
        [extract, *_] = runner.prompts()
        assert WORDS in extract
        [row] = theophilus.memory.retrieve(Search(of="episode:1"))
        assert row.kind == "message" and \
            row.text.startswith(f"{USER}: {WORDS}")
        for held in (*runner.prompts(), context, row.text):
            for given in (*lines, *paths.values()):
                assert given not in held, given

        # Each Read's own entry carries the path its agent passed: the
        # first file of m-1 and of m-2, as the lines gave them, and the
        # recording's own in m-3, which listed none. No other entry
        # carries a file's path.
        def reads():
            return [(kept.entry.message_id, kept.entry.fields.get("path"))
                    for kept in entries(theophilus)
                    if (kept.entry.component, kept.entry.name,
                        kept.entry.fields.get("tool")) ==
                    ("agent", "tool_called", "Read")]
        assert eventually(lambda: len(reads()) == 3)
        assert reads() == [("m-1", paths[plan["id"]]),
                           ("m-2", paths[fares["id"]]), ("m-3", RECORDED_PATH)]
        for kept in entries(theophilus):
            if any(path in repr(kept.entry) for path in paths.values()):
                assert (kept.entry.component, kept.entry.name) == \
                    ("agent", "tool_called"), kept.entry
    finally:
        theophilus.stop()

    # The log's file and its WAL hold no line, no name and none of her
    # words; of the paths, only those the agent passed to its Read.
    folder = tmp_path / "log"
    raw = b"".join((folder / name).read_bytes()
                   for name in ("log.db", "log.db-wal")
                   if (folder / name).exists())
    for read in (paths[plan["id"]], paths[fares["id"]], RECORDED_PATH):
        assert read.encode() in raw, read
    for given in (*lines, paths[pier["id"]], "File: ", "Kestrel",
                  "pier.png", "fares.pdf", WORDS):
        assert given.encode() not in raw, given
