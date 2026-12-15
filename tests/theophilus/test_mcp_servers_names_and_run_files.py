"""The MCP servers of the user's own: their names, how each is shown, the
files a run is given, the file they are offered from, and a command as
one program.

1. A server's name is refused, by the form's Connections and by the server,
   and a list entry so named is left out of a run with a warning, when its
   name folded as Claude Code folds it in its tools' names, every
   character outside A-Z, a-z, 0-9, "_" and "-" made "_", begins
   "claude_ai" in any case or is the Tool server's, or holds "__".
2. Of a server, every read gives its name, its kind, and of a program its
   command's last path component and how many arguments it has, or of a
   URL its scheme and its host: never an argument, a path, a port or a
   user.
3. A message's run is given its MCP servers, and every run the session
   context, by files the user alone can read, in a folder of the
   adapter's own, never by an argument; each is removed when the run ends,
   however it ends, and what a crash left is cleared at start.
4. The Claude Code file is read only when it is an ordinary file, found by
   a check that never waits, of at most its cap.
6. A command that holds a space and is not an absolute path is refused.
"""

import json
import os
import stat
import threading
import time

import pytest

from fakes import FakeLog
from test_claude_code import (
    LATER,
    FakeRunner,
    provider,
    recorded,
    value,
)
from test_claude_code_connectors import SEEN, with_servers
from test_composition import placed, started  # noqa: F401
from test_composition import request as composition_request
from theophilus.adapters.outbound import claude_code_servers
from theophilus.adapters.outbound.claude_code import (
    CONTEXT_FILE_FLAG,
    CONTEXT_FLAG,
    clear_run_files,
)
from theophilus.adapters.outbound.claude_code_servers import (
    ClaudeCodeServers,
)
from theophilus.claude_code_tools import (
    NAMED_LIKE_A_CONNECTOR,
    NAMED_LIKE_THE_TOOL_SERVER,
    NAMED_WITH_TWO_UNDERSCORES,
    name_problem,
)
from theophilus.composition import configuration
from theophilus.connections import (
    TOLD,
    ConnectionRefused,
    Connections,
    program_name,
    shown,
)
from theophilus.ports.provider import Submission, Unavailable
from theophilus.recording import Recorder
from theophilus.user_settings import UserSettings

MARKER = "TEST-MARKER-41c9e2"
WORDS = Submission("first-words-session", "The session context.",
                   "Write your first words.", tools=False)


def made(tmp_path, found=None):
    (tmp_path / "settings").mkdir(mode=0o700)
    settings = UserSettings(tmp_path / "settings")
    return Connections(settings, found=found,
                       deployment=True), settings


def refused(call, *args):
    with pytest.raises(ConnectionRefused) as caught:
        call(*args)
    return caught.value


# ----------------------------------- 1. a name, by its folded form

@pytest.mark.parametrize("name, kind", [
    ("claude_ai_Gmail", "name_connector"),
    ("CLAUDE_AI", "name_connector"),
    ("claude ai Gmail", "name_connector"),
    ("claude:ai", "name_connector"),
    (" claude_ai-mail ", "name_connector"),
    ("a__b", "name_underscores"),
    ("q__w", "name_underscores"),
    ("__mail", "name_underscores"),
    ("mail__", "name_underscores"),
    ("a._b", "name_underscores"),
])
def test_a_name_is_refused_by_its_folded_form(tmp_path, name, kind):
    connections, settings = made(tmp_path)
    for add in (lambda: connections.add_url(name, "https://x.example/m"),
                lambda: connections.add_program(name, "uvx", [], {})):
        error = refused(add)
        assert (error.kind, error.field, str(error)) == \
            (kind, "name", TOLD[kind][1])
    assert settings.read().mcp_servers == []


@pytest.mark.parametrize("name", ["claude-ai", "claudeai", "my_claude_ai",
                                  "a_b", "a-_-b", "theophilus2", "_a_"])
def test_a_name_whose_folded_form_is_neither_is_taken(tmp_path, name):
    connections, settings = made(tmp_path)
    connections.add_url(name, "https://x.example/mcp")
    assert [entry["name"] for entry in settings.read().mcp_servers] == [name]


def test_a_found_server_so_named_is_not_offered_nor_copied(tmp_path):
    found = {"q__w": {"command": "uvx"}, "claude ai x": {"command": "uvx"},
             "recipes": {"command": "uvx"}}
    connections, _ = made(tmp_path, found=lambda: found)
    assert [each["name"] for each in connections.found()] == ["recipes"]
    for name in ("q__w", "claude ai x"):
        assert refused(connections.copy, name).kind == "not_offered"


@pytest.mark.parametrize("name, reason", [
    ("claude.ai Gmail", NAMED_LIKE_A_CONNECTOR),
    ("claude_ai_Gmail", NAMED_LIKE_A_CONNECTOR),
    ("Claude AI Calendar", NAMED_LIKE_A_CONNECTOR),
    (" claude_ai ", NAMED_LIKE_A_CONNECTOR),
    ("Theophilus", NAMED_LIKE_THE_TOOL_SERVER),
    ("q__w", NAMED_WITH_TWO_UNDERSCORES),
    ("a._b", NAMED_WITH_TWO_UNDERSCORES),
    ("fares", None), ("my claude.ai mirror", None), ("claude-ai", None),
])
def test_why_a_list_entry_is_left_out(name, reason):
    assert name_problem(name) == reason


def test_a_list_entry_so_named_is_left_out_with_a_warning():
    log = FakeLog()
    recorder = Recorder(log)
    listed = [{"name": "claude_ai_Gmail", "type": "http",
               "url": "https://x.example/mcp"},
              {"name": "q__w", "type": "http", "url": "https://y.example"},
              {"name": "fares", "type": "http", "url": "https://z.example"}]
    runner = FakeRunner(with_servers(recorded("message-resumed"), SEEN))
    reply = provider(runner, connectors=True, mcp_servers=lambda: listed,
                     on_activity=recorder.activity).submit(LATER)
    assert reply.text
    [(args, _, _)] = runner.starts
    assert set(json.loads(value(args, "--mcp-config"))["mcpServers"]) == \
        {"fares", "theophilus"}
    skips = [(entry.level, dict(entry.fields)) for entry in log.entries
             if (entry.component, entry.name) ==
             ("provider", "server_skipped")]
    assert skips == [
        ("warning", {"server": "claude_ai_Gmail",
                     "reason": "named_like_a_connector"}),
        ("warning", {"server": "q__w",
                     "reason": "named_with_two_underscores"})]


# ------------------------------- 2. no argument, path, port or user

def test_a_program_is_shown_by_its_commands_last_part_and_a_count():
    seen = shown({"name": "mail", "type": "stdio",
                  "command": f"/opt/{MARKER}/bin/workspace-mcp",
                  "args": ["--api-key", MARKER, f"--dir=/x/{MARKER}"],
                  "env": {"KEY": MARKER}})
    assert seen == {"name": "mail", "kind": "program",
                    "command": "workspace-mcp", "arguments": 3,
                    "scheme": None, "host": None, "env": ["KEY"]}
    assert MARKER not in json.dumps(seen)


def test_a_url_is_shown_by_its_scheme_and_host_alone():
    seen = shown({"name": "board", "type": "http",
                  "url": f"https://{MARKER}:{MARKER}@Board.Example:8443/"
                         f"{MARKER}/mcp?k={MARKER}#{MARKER}",
                  "headers": {f"X-{MARKER}": MARKER}})
    assert seen == {"name": "board", "kind": "url", "command": None,
                    "arguments": None, "scheme": "https",
                    "host": "board.example", "env": []}
    assert MARKER not in json.dumps(seen)
    assert "8443" not in json.dumps(seen)


@pytest.mark.parametrize("command, seen", [
    ("uvx", "uvx"), ("/usr/local/bin/uvx", "uvx"), ("./run.sh", "run.sh"),
    ("/opt/server/", "server"), ("/", None),
    ("/Applications/My App/bin/my server", "my server"),
])
def test_a_commands_last_path_component(command, seen):
    assert program_name(command) == seen


def test_what_is_found_is_shown_in_the_same_manner(tmp_path):
    found = {"mail": {"command": f"/opt/{MARKER}/uvx",
                      "args": [MARKER, MARKER], "env": {"K": MARKER}},
             "board": {"type": "http",
                       "url": f"https://u:{MARKER}@board.example/{MARKER}",
                       "headers": {"Authorization": MARKER}}}
    connections, _ = made(tmp_path, found=lambda: found)
    assert connections.found() == [
        {"name": "mail", "kind": "program", "command": "uvx",
         "arguments": 2, "scheme": None, "host": None},
        {"name": "board", "kind": "url", "command": None, "arguments": None,
         "scheme": "https", "host": "board.example"}]


# ------------------------- 3. the servers and the context by private files

class ReadingRunner(FakeRunner):
    """A fake runner that, as each run starts, reads every file of the
    run's folder, with its mode, as Claude Code would find them."""

    def __init__(self, folder, *recordings, **given):
        super().__init__(*recordings, **given)
        self.folder = folder
        self.found = []

    def start(self, args, input, cwd):
        self.found.append({
            name: (stat.S_IMODE(os.lstat(self.folder / name).st_mode),
                   (self.folder / name).read_text())
            for name in sorted(os.listdir(self.folder))})
        return super().start(args, input, cwd)


def secret_servers():
    return [{"name": "mail", "type": "stdio", "command": "uvx",
             "args": ["--key", MARKER], "env": {"KEY": MARKER}}]


def test_a_messages_servers_and_context_reach_it_by_private_files(tmp_path):
    folder = tmp_path / "runs"
    folder.mkdir(mode=0o700)
    runner = ReadingRunner(folder, recorded("message-resumed"))
    provider(runner, mcp_servers=secret_servers,
             run_files=str(folder)).submit(LATER)
    [(args, _, _)] = runner.starts
    path = value(args, "--mcp-config")
    assert os.path.dirname(path) == str(folder)
    context = value(args, CONTEXT_FILE_FLAG)
    assert os.path.dirname(context) == str(folder)
    assert not any(arg.startswith(CONTEXT_FLAG) for arg in args)
    assert all(MARKER not in arg and LATER.context not in arg
               for arg in args)
    [files] = runner.found
    assert files[os.path.basename(path)][0] == 0o600
    given = json.loads(files[os.path.basename(path)][1])["mcpServers"]
    assert given["mail"]["env"] == {"KEY": MARKER}
    assert set(given) == {"mail", "theophilus"}
    assert files[os.path.basename(context)] == (0o600, LATER.context)
    assert len(files) == 2
    # Removed as the run ended.
    assert os.listdir(folder) == []


def test_the_first_words_context_reaches_them_by_a_private_file(tmp_path):
    folder = tmp_path / "runs"
    folder.mkdir(mode=0o700)
    runner = ReadingRunner(folder, recorded("message-resumed"))
    provider(runner, run_files=str(folder)).submit(WORDS)
    [(args, _, _)] = runner.starts
    assert "--mcp-config" not in args
    [files] = runner.found
    assert list(files.values()) == [(0o600, WORDS.context)]
    assert value(args, CONTEXT_FILE_FLAG).endswith(next(iter(files)))
    assert os.listdir(folder) == []


def test_both_starts_of_a_conversation_begun_anew_read_one_files(tmp_path):
    folder = tmp_path / "runs"
    folder.mkdir(mode=0o700)
    runner = ReadingRunner(folder, recorded("message-resume-not-found"),
                           recorded("message-slash-as-text"))
    provider(runner, mcp_servers=secret_servers,
             run_files=str(folder)).submit(LATER)
    first, second = [args for args, _, _ in runner.starts]
    assert value(first, "--mcp-config") == value(second, "--mcp-config")
    assert runner.found[0] == runner.found[1]
    assert os.listdir(folder) == []


def test_the_files_are_removed_however_the_run_ends(tmp_path):
    folder = tmp_path / "runs"
    folder.mkdir(mode=0o700)
    # A run that cannot be started.
    with pytest.raises(Unavailable):
        provider(FakeRunner(refuse=OSError(2, "No such file")),
                 mcp_servers=secret_servers,
                 run_files=str(folder)).submit(LATER)
    assert os.listdir(folder) == []

    # A run whose output breaks off.
    class Broken(FakeRunner):
        def start(self, args, input, cwd):
            run = super().start(args, input, cwd)

            def output():
                yield next(iter(run.recording["stdout"]))
                raise RuntimeError("the pipe broke")
            run.output = output
            return run
    with pytest.raises(RuntimeError):
        provider(Broken(recorded("message-resumed")),
                 mcp_servers=secret_servers,
                 run_files=str(folder)).submit(LATER)
    assert os.listdir(folder) == []


def test_a_folder_that_cannot_be_written_starts_nothing(tmp_path):
    runner = FakeRunner(recorded("message-resumed"))
    with pytest.raises(Unavailable) as caught:
        provider(runner, mcp_servers=secret_servers,
                 run_files=str(tmp_path / "missing")).submit(LATER)
    assert caught.value.reason == "not_started"
    assert runner.starts == []
    assert MARKER not in str(caught.value)


def test_with_no_folder_they_are_arguments_as_before():
    runner = FakeRunner(recorded("message-resumed"))
    provider(runner, mcp_servers=secret_servers).submit(LATER)
    [(args, _, _)] = runner.starts
    assert json.loads(value(args, "--mcp-config"))["mcpServers"]["mail"]
    assert f"{CONTEXT_FLAG}{LATER.context}" in args
    assert CONTEXT_FILE_FLAG not in args


def test_what_a_crash_left_is_cleared_and_nothing_else(tmp_path):
    folder = tmp_path / "runs"
    folder.mkdir()
    left = ["servers-" + "a" * 32 + ".json", "context-" + "0" * 32 + ".txt"]
    kept = ["notes.txt", "servers-1.json", "context-" + "A" * 32 + ".txt"]
    for name in left + kept:
        (folder / name).write_text(MARKER)
    (folder / ("servers-" + "b" * 32 + ".json")).mkdir()
    assert clear_run_files(str(folder)) == 2
    assert sorted(os.listdir(folder)) == sorted(
        kept + ["servers-" + "b" * 32 + ".json"])
    assert clear_run_files(str(tmp_path / "none")) == 0


def test_the_folder_is_the_deployments_to_give(tmp_path):
    from test_composition import environment
    assert configuration(environment(tmp_path)).run_dir is None
    given = configuration(environment(
        tmp_path, THEOPHILUS_RUN_DIR=str(tmp_path / "runs")))
    assert given.run_dir == tmp_path / "runs"


def test_theophilus_makes_the_folder_clears_it_and_gives_it_to_a_run(
        tmp_path, started):
    folder = tmp_path / "runs"
    folder.mkdir()
    crashed = folder / ("servers-" + "c" * 32 + ".json")
    crashed.write_text(MARKER)
    other = folder / "kept.txt"
    other.write_text("kept")
    runner = ReadingRunner(folder, with_servers(recorded("message-resumed"),
                                                SEEN))
    from first_words_support import WordsRefused
    theophilus = started(placed(tmp_path,
                                THEOPHILUS_RUN_DIR=str(folder)),
                         runner=WordsRefused(runner))
    assert not crashed.exists()
    assert other.read_text() == "kept"
    composition_request(theophilus, "PUT", "/api/names",
                        {"agent": "Lark", "user": "Ana"})
    status, stream = composition_request(
        theophilus, "POST", "/api/messages", {"id": "m-1", "text": "Hello."})
    assert stream[-1][0] == "reply"
    [(args, _, _)] = runner.starts
    assert os.path.dirname(value(args, "--mcp-config")) == str(folder)
    assert sorted(os.listdir(folder)) == ["kept.txt"]


def test_a_new_folder_is_made_readable_by_its_owner_alone(tmp_path,
                                                         started):
    folder = tmp_path / "deep" / "runs"
    started(placed(tmp_path, THEOPHILUS_RUN_DIR=str(folder)),
            runner=FakeRunner())
    assert stat.S_IMODE(os.stat(folder).st_mode) == 0o700


# ---------------------------- 4. an ordinary file, found without waiting

def test_a_link_to_a_fifo_reads_as_none_without_waiting(tmp_path):
    fifo = tmp_path / "fifo"
    os.mkfifo(fifo)
    link = tmp_path / "claude.json"
    link.symlink_to(fifo)
    read = []
    reader = threading.Thread(target=lambda: read.append(
        ClaudeCodeServers(link).read()), daemon=True)
    reader.start()
    reader.join(3)
    held = reader.is_alive()
    if held:
        os.close(os.open(fifo, os.O_WRONLY | os.O_NONBLOCK))
        reader.join(3)
    assert not held
    assert read == [None]


@pytest.mark.parametrize("what", ["directory", "link to a directory",
                                  "device"])
def test_anything_but_an_ordinary_file_reads_as_none(tmp_path, what):
    if what == "device":
        path = "/dev/null"
    elif what == "directory":
        path = tmp_path
    else:
        path = tmp_path / "claude.json"
        path.symlink_to(tmp_path, target_is_directory=True)
    assert ClaudeCodeServers(path).read() is None


def test_a_file_over_the_cap_is_never_opened(tmp_path, monkeypatch):
    path = tmp_path / "claude.json"
    with open(path, "wb") as file:
        file.truncate(claude_code_servers.LIMIT + 1)
    opened = []
    real = os.open
    monkeypatch.setattr(claude_code_servers.os, "open",
                        lambda *given: opened.append(given) or real(*given))
    began = time.monotonic()
    assert ClaudeCodeServers(path).read() is None
    assert opened == []
    assert time.monotonic() - began < 1


def test_an_ordinary_file_is_opened_without_waiting(tmp_path, monkeypatch):
    path = tmp_path / "claude.json"
    path.write_text(json.dumps({"mcpServers": {"m": {"command": "uvx"}}}))
    flags = []
    real = os.open
    monkeypatch.setattr(claude_code_servers.os, "open",
                        lambda name, flag, *more: flags.append(flag) or
                        real(name, flag, *more))
    assert ClaudeCodeServers(path).read() == {"m": {"command": "uvx"}}
    assert flags and all(flag & os.O_NONBLOCK for flag in flags)


# --------------------------------------------- 6. a command is one program

@pytest.mark.parametrize("command", ["npx -y some-server", "uvx  mail",
                                     "my server", " npx x "])
def test_a_command_with_a_space_that_is_no_absolute_path_is_refused(
        tmp_path, command):
    connections, settings = made(tmp_path)
    error = refused(connections.add_program, "n", command, [], {})
    assert (error.kind, error.field, str(error)) == \
        ("command_spaces", "command", TOLD["command_spaces"][1])
    assert settings.read().mcp_servers == []


@pytest.mark.parametrize("command", ["/Applications/My App/bin/server",
                                     " /opt/a b/c ", "uvx", "./run.sh"])
def test_an_absolute_path_with_a_space_or_a_bare_program_is_taken(
        tmp_path, command):
    connections, settings = made(tmp_path)
    connections.add_program("n", command, [], {})
    assert settings.read().mcp_servers[0]["command"] == command
