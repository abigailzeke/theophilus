"""A small program that stands in for Claude Code, and for what Claude Code
starts. It is run, and never imported, as

  python stand_in.py FOLDER ROLE [ARGUMENT ...]

ROLE is one of the functions below. FOLDER is the test's own: every process
of a test names it in its command line, so that run_support.py tells them
from every other on the machine, and what a program starts is found again
whatever became of the program. None of them lasts longer than a minute."""

import contextlib
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

FOLDER = Path(sys.argv[1])
RECORDINGS = Path(__file__).resolve().parent / "recordings"


def say(line):
    print(line, flush=True)


def child(role, *arguments, **given):
    subprocess.Popen([sys.executable, __file__, str(FOLDER), role,
                      *arguments], **given)


def stays():
    say("here")
    time.sleep(60)


def deaf():
    """Stays, and ignores SIGTERM."""
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    stays()


def with_a_deaf_child():
    """Ends at SIGTERM, which its child, in its own group, ignores."""
    child("deaf")
    time.sleep(60)


def notes():
    """Notes each SIGINT and SIGTERM it gets in FOLDER/noted, by its name,
    its first argument, and ends 0.3 seconds after the first that its other
    arguments do not name. The one named program has a child in its group
    that notes the same of itself and ends at neither."""
    name, *ignored = sys.argv[3:]

    def note(number, _):
        number = signal.Signals(number).name
        with open(FOLDER / "noted", "a") as noted:
            noted.write(f"{name} {number}\n")
        if number not in ignored:
            time.sleep(0.3)
            os._exit(0)

    for number in (signal.SIGINT, signal.SIGTERM):
        signal.signal(number, note)
    if name == "program":
        child("notes", "child", "SIGINT", "SIGTERM")
    say("here")
    while True:
        time.sleep(60)


def deaf_with_a_tree():
    """Ignores SIGTERM, with a child and a grandchild each in a process
    group of its own, as Claude Code's shell commands are."""
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    child("with_a_child", process_group=0)
    stays()


def in_a_session_of_its_own():
    """Leaves the keeper's group, with a child that stays in it."""
    child("deaf")
    os.setsid()
    stays()


def with_a_child():
    child("stays", process_group=0)
    stays()


def starts_groups():
    """Ignores SIGTERM, and starts a child in a group of its own every ten
    milliseconds, for as long as three seconds, and then stays."""
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    sleeps = FOLDER / "sleeps"
    with contextlib.suppress(FileExistsError):
        sleeps.symlink_to("/bin/sleep")
    say("here")
    for _ in range(300):
        subprocess.Popen([str(sleeps), "60"], process_group=0,
                         stdout=subprocess.DEVNULL)
        time.sleep(0.01)
    time.sleep(60)


def with_a_child_that_starts_groups():
    """Ignores SIGTERM, with a child in its own group that starts them."""
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    child("starts_groups")
    time.sleep(60)


def with_a_group_that_starts_groups():
    """Ignores SIGTERM, with a child in another group that starts them."""
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    child("starts_groups", process_group=0)
    time.sleep(60)


def server():
    """A server with one run under way, whose lines it says again."""
    from theophilus.adapters.outbound.child_process import ChildProcessRunner
    run = ChildProcessRunner(
        (sys.executable, __file__, str(FOLDER)), grace=0.3).start(
        ["deaf_with_a_tree"], "", None)
    for line in run.output():
        say(line)


def ends_by_itself():
    """Ends with 3, and leaves a child in its group."""
    child("stays", stdout=subprocess.DEVNULL)
    sys.exit(3)


def leaves_one_detached():
    """Says a hundred lines and ends, once a child of a session of its own,
    which holds the input, the output and the standard error, has begun. The
    child stays."""
    child(sys.argv[3], start_new_session=True)
    for number in range(100):
        say(f"line {number}")
    while not (FOLDER / "begun").exists():
        time.sleep(0.01)


def lets_go_of_its_output():
    """Closes its output and its standard error, and ends four seconds
    later."""
    say("here")
    with open(os.devnull, "w") as nothing:
        for descriptor in (1, 2):
            os.dup2(nothing.fileno(), descriptor)
    time.sleep(4)


def quiet():
    (FOLDER / "begun").touch()
    time.sleep(60)


def writes_on():
    """Writes without a pause for five seconds, and then stays."""
    ends = time.monotonic() + 5
    while time.monotonic() < ends:
        say("still writing")
        (FOLDER / "begun").touch()
    time.sleep(60)


def tells_its_descriptors():
    """Says which descriptors it has open beside its three, and stays."""
    found = []
    for descriptor in range(3, 256):
        try:
            os.fstat(descriptor)
        except OSError:
            continue
        found.append(descriptor)
    say(json.dumps(found))
    time.sleep(60)


def claude():
    """Claude Code, with the Model behind it, as far as two messages need:
    it knows no conversation, and answers the first message of a new one by
    a recording. It has no first words. While FOLDER holds "hold", it
    answers nothing: it starts a child that ignores SIGTERM, writes its own
    process's ID to "held", and stays."""
    args = sys.argv[3:]
    if args[args.index("--tools") + 1] == "":
        sys.exit(1)
    if (FOLDER / "hold").exists():
        child("deaf")
        (FOLDER / "held").write_text(str(os.getpid()))
        time.sleep(60)
    name = "message-resume-not-found" if "--resume" in args else \
        "message-slash-unmatched"
    recording = json.loads((RECORDINGS / f"{name}.json").read_text("utf-8"))
    for line in recording["stdout"]:
        say(line)
    sys.stderr.write(recording["stderr"] or "")
    sys.exit(recording["code"])


def cut_off():
    """Claude Code, with a conversation that it finds, for a message that is
    ended and those after it. In the first it says a word and makes a call,
    each with half of a surrogate pair in it, and stays until it is ended; it
    answers each other by a recording. What each gave it to read is in
    "read-1", and on."""
    given = sys.stdin.buffer.read()
    number = 1 + len(list(FOLDER.glob("read-*")))
    (FOLDER / f"read-{number}").write_bytes(given)
    recording = json.loads((RECORDINGS / "message-slash-unmatched.json")
                           .read_text("utf-8"))
    if number > 1:
        for line in recording["stdout"]:
            say(line)
        sys.exit(recording["code"])
    say(recording["stdout"][0])
    for event in (
            {"type": "stream_event", "event": {
                "type": "content_block_delta", "delta": {
                    "type": "text_delta", "text": "A boat \ud83d"}}},
            {"type": "assistant", "message": {"content": [{
                "type": "tool_use", "id": "toolu_made01", "name": "Bash",
                "input": {"command": "echo \ud83d"}}]}}):
        say(json.dumps(event))
    time.sleep(60)


if __name__ == "__main__":
    globals()[sys.argv[2]]()
