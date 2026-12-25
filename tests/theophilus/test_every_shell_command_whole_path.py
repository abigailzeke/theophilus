"""The setting that allows every shell command, through the whole path:
the composition root wired on a temporary directory, with a real memory,
the Chat turn's provider given Guardrails' run_starts as what reads the
setting, and a runner that stands in for Claude Code.

The runner replays a recording of Claude Code 2.1.341 and, after the run's
start, runs the shell commands it is given as Claude Code 2.1.341 ran them
in the runs that proved the mechanism: started with
the provider's own rule for its shell tool, it sends a permission request
only for a plain command its own checks can read and hold back, a write to
.zshrc or the removal of the working directory, and runs every other
unasked, the same write done through python among them; started without
it, it sends one for each. The requests go to the permission tool on the
Tool server, as Claude Code's do. Which commands are held back is taken
from those runs, and written into the runner by hand: no stream of Claude
Code under its own rule is recorded in the repository."""

import json
import threading

import pytest

from test_claude_code import events as recorded_events
from test_claude_code import lines, recorded, value
from test_composition import placed, request
from test_composition_permissions import call
from theophilus.composition import Theophilus
from theophilus.guardrails import Waiting
from theophilus.ports.memory import Parties
from theophilus.user_settings import Grant, UserSettings

# Commands the provider's own checks held back under the rule, in the runs
# that proved it, and three it ran unasked, the last a write to .zshrc done
# through python.
HELD_BACK = ("echo x >> .zshrc", "rm -rf /tmp/work")
UNASKED = ("touch a.txt", "echo y > /tmp/other/out.txt",
           "python3 -c \"open('.zshrc','a').write('x')\"")

# The Tool server's tools a message's run allows unasked.
OWN_TOOLS = [f"mcp__theophilus__{name}" for name in (
    "search_memory", "present_file", "queue_item", "read_queue",
    "settle_item")]


def allowed(args):
    at = args.index("--allowedTools") + 1
    given = []
    while at < len(args) and not args[at].startswith("--"):
        given.append(args[at])
        at += 1
    return given


class ShellRun:
    """One run: the recording's output; after the start, between() is
    called, and then each command is run as Claude Code runs it, by the
    rule the run's own arguments carry."""

    def __init__(self, args, commands, between):
        self.args = args
        self.commands = commands
        self.between = between
        self.ruled = "Bash" in allowed(args)
        self.asked = []
        self.unasked = []
        self.answers = []
        self.lines = lines(recorded_events(recorded("message-resumed")))

    def output(self):
        config = json.loads(value(self.args, "--mcp-config"))
        url = config["mcpServers"]["theophilus"]["url"]
        tool = value(self.args, "--permission-prompt-tool")
        for line in self.lines:
            yield line
            if '"subtype": "init"' not in line:
                continue
            self.between()
            for number, command in enumerate(self.commands):
                if self.ruled and command not in HELD_BACK:
                    self.unasked.append(command)
                    continue
                self.asked.append(command)
                self.answers.append(json.loads(call(
                    url, tool.removeprefix("mcp__theophilus__"),
                    {"tool_name": "Bash",
                     "input": {"command": command,
                               "description": "A command"},
                     "tool_use_id": f"toolu_{number:02d}"})))

    def wait(self):
        return 0

    def errors(self):
        return ""

    def stop(self, gently=False):
        pass


class ShellRunner:
    def __init__(self, commands, between=lambda: None):
        self.commands = commands
        self.between = between
        self.runs = []

    def start(self, args, input, cwd):
        run = ShellRun(list(args), self.commands, self.between)
        self.runs.append(run)
        return run


def started(tmp_path, runner, *, on, grants=()):
    config = placed(tmp_path)
    config.settings_dir.mkdir(mode=0o700)
    settings = UserSettings(config.settings_dir)
    settings.save_names(Parties("Lark", "Ana Lima"))
    settings.add_grants(list(grants))
    settings.set_every_shell_command(on)
    theophilus = Theophilus(config, runner=runner)
    theophilus.start()
    return theophilus


class Asked:
    """Each request that starts to wait, as Guardrails tells it."""

    def __init__(self, theophilus):
        self.waiting = []
        self.event = threading.Event()
        theophilus.guardrails.watch(self.told)

    def told(self, event):
        if isinstance(event, Waiting):
            self.waiting.append(event)
            self.event.set()

    def next(self, count):
        for _ in range(200):
            if len(self.waiting) >= count:
                return self.waiting[count - 1]
            self.event.wait(0.05)
            self.event.clear()
        raise AssertionError(f"request {count} never waited")


def send_later(theophilus):
    sent = []
    thread = threading.Thread(target=lambda: sent.append(request(
        theophilus, "POST", "/api/messages", {"id": "m-1",
                                              "text": "Tidy the folder."})))
    thread.start()
    return thread, sent


def test_a_run_under_the_setting_asks_only_what_the_providers_checks_hold(
        tmp_path):
    flipped = []
    runner = ShellRunner(
        [UNASKED[0], HELD_BACK[0], UNASKED[1], UNASKED[2], HELD_BACK[1]],
        between=lambda: flipped.append(request(
            theophilus, "PUT", "/api/every-shell-command", {"on": False})))
    theophilus = started(tmp_path, runner, on=True,
                         grants=[Grant("Bash", "echo"), Grant("Bash", "rm")])
    try:
        asked = Asked(theophilus)
        thread, sent = send_later(theophilus)
        shown_all = []
        for count in (1, 2):
            waiting = asked.next(count)
            listed = request(theophilus, "GET", "/api/permissions")[1]
            [shown] = [each for each in listed["permissions"]
                       if each["id"] == waiting.id]
            shown_all.append(shown)
            # "Allow" and "Deny" alone: no grant on offer, listed as held
            # back by the provider's checks, and "Always allow" sent by
            # hand is refused, and saves nothing.
            assert shown["grants"] == []
            assert shown["run_under_setting"] is True
            status, refused = request(theophilus, "POST",
                                      f"/api/permissions/{waiting.id}",
                                      {"answer": "always"})
            assert (status, refused["error"]) == (409, "not_offered")
            assert request(theophilus, "POST",
                           f"/api/permissions/{waiting.id}",
                           {"answer": "allow"})[0] == 200
        thread.join(20)
        [run] = runner.runs
        assert run.ruled
        assert allowed(run.args) == [*OWN_TOOLS, "Bash"]
        assert run.unasked == list(UNASKED)
        assert run.asked == list(HELD_BACK)
        assert run.answers == [{"behavior": "allow"}] * 2
        # Turned off during the run: taken, and the run went on as started.
        assert flipped == [(200, {"every_shell_command": False})]
        assert [grant.key for grant in theophilus.guardrails.grants()] == [
            ("Bash", "echo"), ("Bash", "rm")]
        [(status, stream)] = sent
        assert [data["by"] for name, data in stream
                if name == "permission_settled"] == ["user", "user"]
        # The event that tells a device the request is waiting carries the
        # same as the route lists.
        told = [data for name, data in stream if name == "permission"]
        assert [each["run_under_setting"] for each in told] == [True, True]
        assert [each["input"] for each in told] == \
            [each["input"] for each in shown_all]
    finally:
        theophilus.stop()


def test_a_run_without_the_setting_is_decided_by_the_grants_as_before(
        tmp_path):
    flipped = []
    runner = ShellRunner(
        ["git status", "rm x"],
        between=lambda: flipped.append(request(
            theophilus, "PUT", "/api/every-shell-command", {"on": True})))
    theophilus = started(tmp_path, runner, on=False,
                         grants=[Grant("Bash", "git")])
    try:
        asked = Asked(theophilus)
        thread, _ = send_later(theophilus)
        waiting = asked.next(1)
        assert waiting.input["command"] == "rm x"
        listed = request(theophilus, "GET", "/api/permissions")[1]
        assert listed["permissions"][0]["grants"] == [
            {"tool": "Bash", "family": "rm"}]
        assert listed["permissions"][0]["run_under_setting"] is False
        request(theophilus, "POST", f"/api/permissions/{waiting.id}",
                {"answer": "deny"})
        thread.join(20)
        [run] = runner.runs
        assert not run.ruled
        assert allowed(run.args) == OWN_TOOLS
        assert run.asked == ["git status", "rm x"]
        assert run.answers[0] == {"behavior": "allow"}
        assert run.answers[1]["behavior"] == "deny"
        assert flipped == [(200, {"every_shell_command": True})]
    finally:
        theophilus.stop()


@pytest.mark.parametrize("on", [True, False])
def test_the_next_message_starts_from_the_setting_as_it_is_then(tmp_path, on):
    runner = ShellRunner([])
    theophilus = started(tmp_path, runner, on=on)
    try:
        assert request(theophilus, "POST", "/api/messages",
                       {"id": "m-1", "text": "One."})[0] == 200
        assert request(theophilus, "PUT", "/api/every-shell-command",
                       {"on": not on})[0] == 200
        assert request(theophilus, "POST", "/api/messages",
                       {"id": "m-2", "text": "Two."})[0] == 200
        assert [("Bash" in allowed(run.args)) for run in runner.runs] == \
            [on, not on]
    finally:
        theophilus.stop()


def test_the_composition_binds_it_on_the_chat_turns_provider_alone(tmp_path):
    theophilus = Theophilus(placed(tmp_path))
    try:
        # Read through each proxy's own adapter: the proxy wraps a callable
        # member it is asked for.
        chat, memory = theophilus.provider.inner, \
            theophilus.memory_provider.inner
        assert chat.every_shell_command == theophilus.guardrails.run_starts
        assert memory.every_shell_command is None
    finally:
        theophilus.stop()
