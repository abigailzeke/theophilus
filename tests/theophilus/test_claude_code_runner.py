"""The runner that starts the provider's program directly as a child
process, run against small Python programs that stand in for it."""

import os
import signal
import sys
import time

import pytest

from theophilus.adapters.outbound.child_process import ChildProcessRunner
from theophilus.adapters.outbound.claude_code import ClaudeCodeProvider
from theophilus.ports.provider import Submission, Unavailable


def program(code):
    """A runner whose program runs code, with the run's arguments in
    sys.argv[1:]."""
    return ChildProcessRunner((sys.executable, "-c", code))


def test_output_comes_line_by_line_as_it_is_written(tmp_path):
    go = tmp_path / "go"
    run = program(
        "import os, sys, time\n"
        "print('one', flush=True)\n"
        "end = time.monotonic() + 5\n"
        "while not os.path.exists(sys.argv[1]) and time.monotonic() < end:\n"
        "    time.sleep(0.01)\n"
        "print('two' if os.path.exists(sys.argv[1]) else 'late', flush=True)\n"
    ).start([str(go)], "", None)
    lines = run.output()
    assert next(lines) == "one"
    go.touch()
    assert list(lines) == ["two"]
    assert run.wait() == 0


def test_the_input_is_given_and_then_closed():
    run = program("import sys\nprint(sys.stdin.read().upper())").start(
        [], "quillmoss\n", None)
    assert list(run.output()) == ["QUILLMOSS", ""]
    assert run.wait() == 0


def test_a_large_input_and_output_do_not_block_each_other():
    run = program("import sys\n"
                  "data = sys.stdin.read()\n"
                  "sys.stderr.write('e' * 200000)\n"
                  "print(len(data))").start([], "x" * 1_000_000, None)
    assert list(run.output()) == ["1000000"]
    assert run.wait() == 0
    assert len(run.errors()) == 200000


def test_the_arguments_follow_the_program():
    run = program("import sys\nprint(sys.argv[1:])").start(
        ["-p", "--tools", ""], "", None)
    assert list(run.output()) == ["['-p', '--tools', '']"]
    run.wait()


def test_the_exit_code_and_the_standard_error_are_given():
    run = program("import sys\nsys.stderr.write('No conversation found\\n')\n"
                  "sys.exit(3)").start([], "", None)
    assert list(run.output()) == []
    assert run.wait() == 3
    assert run.errors() == "No conversation found\n"


def test_the_run_is_in_its_working_directory(tmp_path):
    run = program("import os\nprint(os.getcwd())").start([], "",
                                                         str(tmp_path))
    assert list(run.output()) == [os.path.realpath(tmp_path)]
    run.wait()


def test_stop_ends_the_run_and_its_children():
    run = program(
        "import subprocess, sys, time\n"
        "child = subprocess.Popen([sys.executable, '-c', "
        "'import time; time.sleep(60)'])\n"
        "print(child.pid, flush=True)\n"
        "time.sleep(60)").start([], "", None)
    lines = run.output()
    child = int(next(lines))
    started = time.monotonic()
    run.stop()
    assert list(lines) == []
    assert run.wait() == 128 + signal.SIGTERM
    assert time.monotonic() - started < 5
    for _ in range(100):
        try:
            os.kill(child, 0)
        except ProcessLookupError:
            break
        time.sleep(0.02)
    else:
        pytest.fail("the run's child was left running")


def test_a_run_that_ignores_sigterm_is_killed(monkeypatch):
    from theophilus.adapters.outbound import child_process
    monkeypatch.setattr(child_process._ChildRun, "GRACE", 0.2)
    run = program("import signal, time\n"
                  "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
                  "print('ready', flush=True)\n"
                  "time.sleep(60)").start([], "", None)
    lines = run.output()
    assert next(lines) == "ready"
    run.stop()
    assert run.wait() == 128 + signal.SIGKILL


def test_stop_after_the_end_does_nothing():
    run = program("print('done')").start([], "", None)
    assert list(run.output()) == ["done"]
    assert run.wait() == 0
    run.stop()
    assert run.wait() == 0


def test_a_program_that_is_absent_cannot_be_started(tmp_path):
    with pytest.raises(OSError):
        ChildProcessRunner((str(tmp_path / "claude"),)).start([], "", None)


def test_the_provider_is_unavailable_when_its_program_is_absent(tmp_path):
    chosen = ClaudeCodeProvider(
        ChildProcessRunner((str(tmp_path / "claude"),)),
        tool_server="http://127.0.0.1:8765/mcp", permission_tool="approve")
    with pytest.raises(Unavailable):
        chosen.submit(Submission("s-1", "", "Hello."))
    with pytest.raises(Unavailable):
        chosen.background("prompt", {"type": "object"})
