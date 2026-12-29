"""A program that stands in the place of claude: it prints what a test tells
it to, and ends, or does not, as the test says. No model is called. The system
ends one that no adapter has ended after some minutes, so that a test that
fails leaves nothing running for long.

StandIn is the test's side of it. Run as a program, this file is the other
side: it does what the plan it is given says, each time that it is started,
and keeps what it was given in a file for the test to read."""

import json
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path


class StandIn:
    """The program at path, in a folder of its own. does gives it a plan:

    events   what it prints, a line each, a string as it is and anything
             else as JSON
    code     the exit code it ends with
    then     what it does in place of ending: "waits" for ever, "floods",
             printing lines without end, or "pours", printing one line that
             has none
    deaf     whether it passes over the request to end
    unread   whether it leaves its standard input unread
    child    a child it starts first, in its own group, which holds its
             output open: "waits", or "deaf", which also passes over the
             request to end
    litter   whether it leaves files in its folder
    extracts whether it answers what a run asks, in place of the events:
             extract with an episode for each message that it is given, which
             says its number; decide with nothing that is one thing;
             decide_event with every join as one; and an update of a profile
             with a paragraph of the facts for each new record, which is its
             line, and with what has changed left out
    lasts    whether those episodes last, so that a profile takes them in: true
             for the user's, or "both" where they are about the agent too
    joins    whether it answers decide with all that it is given as one
             thing
    pairs    whether it answers decide with each two of the new episodes as
             one thing, from the first two on
    theirs   whether it says there that the new episodes change what the user
             and the agent are to each other
    waits    the one function that it answers by waiting for ever
    hangs    the numbers of messages: extract that is given any of these is
             answered so too
    answers  how many calls it answers, of all that were made of it: each
             after these is answered so too
    refuses  the functions whose requests it says are not valid
    bars     texts that no prompt may hold, wherever in it one stands: it
             says that such a request is not valid, as a provider does that
             judges the whole of what it is sent"""

    def __init__(self, folder):
        self.folder = Path(folder)
        self.folder.mkdir()
        self._seen = self.folder / "seen"
        self._seen.mkdir()
        self._plan = self.folder / "plan.json"
        self.path = self.folder / "claude"
        self.path.write_text(
            "#!/bin/sh\n"
            f"exec '{sys.executable}' -I '{__file__}' '{self.folder}' "
            '"$@"\n')
        self.path.chmod(0o755)
        self.does()

    def does(self, *events, **plan):
        new = self._plan.with_suffix(".new")
        new.write_text(json.dumps({"events": events, **plan}))
        new.replace(self._plan)
        return self

    def waits(self):
        """How many have waited that were told to by what they were asked."""
        return len(list(self._seen.glob("*.waits")))

    def starts(self):
        """How many times it was started."""
        return len(list(self._seen.glob("*.json")))

    def asked(self):
        """The processes that were asked to end, whether they did or passed
        over it. One that is killed outright is asked nothing."""
        return [int(path.stem) for path in self._seen.glob("*.asked")]

    def seen(self, count=1):
        """What it was given at each of its starts, once there were so
        many, in the order they came: arguments, environ, folder, inside,
        which is what its folder held, input, process and child."""
        until = time.monotonic() + 30
        while self.starts() < count:
            assert time.monotonic() < until
            time.sleep(0.005)
        found = sorted(self._seen.glob("*.json"),
                       key=lambda path: path.stat().st_mtime_ns)
        assert len(found) == count
        return [json.loads(path.read_text("utf-8")) for path in found]


class Time:
    """The time that passes while an adapter waits, which the test holds. A
    wait ends once what it waits for has come, or once the test says that
    its time is up; asked has the seconds of each."""

    def __init__(self):
        self.asked = []
        self._up = threading.Event()

    def is_up(self):
        self._up.set()

    def wait(self, event, seconds):
        self.asked.append(seconds)
        until = time.monotonic() + 30
        while not event.wait(0.005):
            assert time.monotonic() < until
            if self._up.is_set():
                return False
        return True


def alive(process):
    """Whether there is a process of this number."""
    try:
        os.kill(process, 0)
    except ProcessLookupError:
        return False
    return True


def gone(process):
    """Whether a process is gone, or soon is: the system takes a moment to
    clear one that was killed and whose parent is not the test."""
    until = time.monotonic() + 20
    while alive(process):
        if time.monotonic() > until:
            return False
        time.sleep(0.005)
    return True


# What Claude Code prints of a request that its provider refuses as one that is
# not valid, before it ends with 1.
NOT_VALID = (
    {"type": "system", "subtype": "init", "model": "small"},
    {"type": "assistant", "error": "invalid_request", "message": {}},
    {"type": "result", "subtype": "success", "is_error": True})

# Seconds after which the system ends a program, or a child, that is left.
_LEFT = 180

_CHILD = {"waits": f"import signal; signal.alarm({_LEFT}); signal.pause()",
          "deaf": f"import signal; signal.alarm({_LEFT}); "
                  f"signal.signal(signal.SIGTERM, signal.SIG_IGN); "
                  f"print('begun', file=__import__('sys').stderr, "
                  f"flush=True); signal.pause()"}


def _lines(prompt, tag):
    """The lines of a part of the prompt that begin with a number, each with
    that number."""
    held = prompt.rsplit(f"<{tag}>\n", 1)[1].split(f"\n</{tag}>")[0]
    return [(int(line[1:line.index("]")]), line)
            for line in held.splitlines() if line.startswith("[")]


def _function(prompt):
    """What a run of the consolidation asks by this prompt."""
    return next((function for tag, function in (
        ("profile_names", "update_entity_profile"),
        ("profile_line", "update_relationship_profile"),
        ("joins", "decide_event"), ("episodes", "decide"))
        if f"<{tag}>\n" in prompt), "extract")


def _answered(prompt, joins, pairs, lasts, theirs):
    """The events of a run of Claude Code that answers it."""
    function = _function(prompt)
    if function.startswith("update"):
        output = _updated(prompt, function)
    elif function == "decide_event":
        held = prompt.rsplit("<joins>\n", 1)[1].split("\n</joins>")[0]
        output = {"events": [{
            "join": int(line[5:]), "one_thing": True,
            "text": "All that is known of the harbour.", "from": None,
            "to": None} for line in held.splitlines()
            if line.startswith("Join ")]}
    elif function == "decide":
        events = [number for number, _ in _lines(prompt, "earlier_events")]
        events += [int(line.split(", event ")[1].split(":")[0]) for _, line
                   in _lines(prompt, "same_day") if ", event " in line]
        episodes = [number for tag in ("episodes", "earlier_episodes")
                    for number, _ in _lines(prompt, tag)]
        new = [number for number, _ in _lines(prompt, "episodes")]
        output = {"joins": [{"event": None, "episodes": [*pair]} for pair in
                            zip(new[::2], new[1::2])] if pairs else
                  [{"event": next(iter(events), None),
                    "episodes": episodes}] * joins,
                  "relationships": [{
                      "first": 1, "second": 2, "because": [
                          f"episode:{number}" for number in new]}] * theirs,
                  "moments": [], "pending": []}
    else:
        output = _extracted(prompt, lasts)
    return [{"type": "system", "subtype": "init", "model": "small"},
            {"type": "result", "subtype": "success", "is_error": False,
             "num_turns": 2, "structured_output": output,
             "usage": {"input_tokens": 10, "output_tokens": 4}}]


def _updated(prompt, function):
    """What it answers an update with."""
    changed, new = ([line for line in prompt.rsplit(f"<{tag}>\n", 1)[1].split(
        f"\n</{tag}>")[0].splitlines() if line.startswith("[")]
        for tag in ("changed_records", "new_records"))
    named = {"name": None, "other_names": None} if \
        function == "update_entity_profile" else {}
    return {"edits": [{"part": "facts", "find": "",
                       "replace": line.split(": ", 1)[1],
                       "because": [line[1:line.index("]")]]} for line in new],
            **named, "line": None if named else "The two of them.",
            "left_out": sorted({line[1:line.index("]")]
                                for line in changed})}


def _extracted(prompt, lasts):
    """An episode for each message of the prompt."""
    about = [number for number, _ in _lines(prompt, "entities")][
        :2 if lasts == "both" else 1]
    return {"new_entities": [], "episodes": [{
        "text": f"Message {number} told of the harbour.",
        "other_phrasings": [], "kind": "said", "lasting": bool(lasts),
        "said_by": line.split(", ")[1], "from": None, "to": None,
        "entities": about, "new_entities": [],
        "mentions": ["the harbour"], "things": [], "subjects": about,
        "named_subjects": [], "messages": [number]}
        for number, line in _lines(prompt, "messages")]}


def _run(folder, arguments):
    signal.alarm(_LEFT)
    plan = json.loads((folder / "plan.json").read_text())

    def asked(number, frame):
        (folder / "seen" / f"{os.getpid()}.asked").touch()
        if not plan.get("deaf"):
            os._exit(0)

    signal.signal(signal.SIGTERM, asked)
    child = None
    if plan.get("child"):
        started = subprocess.Popen(
            [sys.executable, "-I", "-c", _CHILD[plan["child"]]],
            stdin=subprocess.DEVNULL, stderr=subprocess.PIPE)
        if plan["child"] == "deaf":
            started.stderr.readline()
        child = started.pid
    if plan.get("litter"):
        Path("inside").mkdir()
        Path("inside", "left").write_text("left")
    given = None if plan.get("unread") else \
        sys.stdin.buffer.read().decode("utf-8")
    seen = {"arguments": arguments, "environ": dict(os.environ),
            "folder": os.getcwd(), "inside": os.listdir(), "input": given,
            "process": os.getpid(), "child": child}
    calls = len(list((folder / "seen").glob("*.json")))
    waits = plan.get("extracts") and (
        plan.get("waits") == _function(given) or
        calls >= plan.get("answers", calls + 1) or
        _function(given) == "extract" and any(
            number in plan.get("hangs", ())
            for number, _ in _lines(given, "messages")))
    refuses = plan.get("extracts") and (
        _function(given) in plan.get("refuses", ()) or
        any(text in given for text in plan.get("bars", ())))
    events = plan["events"]
    if plan.get("extracts") and not waits:
        events = NOT_VALID if refuses else \
            _answered(given, *(plan.get(each, False)
                               for each in ("joins", "pairs", "lasts",
                                            "theirs")))
    for event in events:
        print(event if isinstance(event, str) else json.dumps(event),
              flush=True)
    new = folder / "seen" / f"{os.getpid()}.new"
    new.write_text(json.dumps(seen), "utf-8")
    new.rename(new.with_suffix(".json"))
    then = plan.get("then")
    if waits:
        (folder / "seen" / f"{os.getpid()}.waits").touch()
    if waits or then == "waits":
        while True:
            signal.pause()
    while then in ("floods", "pours"):
        sys.stdout.write("and more of it" + "\n" * (then == "floods"))
    os._exit(1 if refuses else plan.get("code", 0))


if __name__ == "__main__":
    _run(Path(sys.argv[1]), sys.argv[2:])
