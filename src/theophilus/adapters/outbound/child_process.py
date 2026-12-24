"""The runner that starts the provider's program as a child process. It is
the Runner of claude_code.py, which says what a run is asked for."""

import os
import signal
import subprocess
import threading
from collections.abc import Iterator, Mapping, Sequence


class ChildProcessRunner:
    """The Runner that starts the program as a child process, in a process
    group of its own.

    program is the command the arguments follow, and env the environment,
    or this process's own when None."""

    def __init__(self, program: Sequence[str] = ("claude",),
                 env: Mapping[str, str] | None = None) -> None:
        self.program = tuple(program)
        self.env = dict(env) if env is not None else None

    def start(self, args: Sequence[str], input: str,
              cwd: str | None) -> "_ChildRun":
        process = subprocess.Popen(
            [*self.program, *args], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=cwd,
            env=self.env, start_new_session=True)
        return _ChildRun(process, input)


class _ChildRun:
    # Seconds a run has to end after SIGTERM before it is killed.
    GRACE = 5

    def __init__(self, process: subprocess.Popen, input: str) -> None:
        self._process = process
        self._stderr: list[bytes] = []
        self._writer = threading.Thread(target=self._write, args=(input,),
                                        daemon=True)
        self._reader = threading.Thread(target=self._read_errors,
                                        daemon=True)
        self._writer.start()
        self._reader.start()

    def _write(self, input):
        try:
            self._process.stdin.write(input.encode("utf-8"))
        except OSError:
            pass
        finally:
            try:
                self._process.stdin.close()
            except OSError:
                pass

    def _read_errors(self):
        for chunk in iter(lambda: self._process.stderr.read(65536), b""):
            self._stderr.append(chunk)

    def output(self) -> Iterator[str]:
        for line in self._process.stdout:
            yield line.decode("utf-8", "replace").rstrip("\r\n")

    def wait(self) -> int:
        code = self._process.wait()
        self._reader.join()
        self._writer.join()
        self._process.stdout.close()
        self._process.stderr.close()
        return 128 - code if code < 0 else code

    def errors(self) -> str:
        return b"".join(self._stderr).decode("utf-8", "replace")

    def stop(self) -> None:
        if self._process.poll() is not None:
            return
        try:
            os.killpg(self._process.pid, signal.SIGTERM)
            self._process.wait(self.GRACE)
        except ProcessLookupError:
            return
        except subprocess.TimeoutExpired:
            try:
                os.killpg(self._process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
