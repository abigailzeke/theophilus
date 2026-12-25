"""The model provider port's adapter for Claude Code.

A call is one process of the program and one request of its model's: in an
empty folder of its own, with no tool, no MCP server, no saved conversation,
no hook and no settings source, and held to the JSON Schema it is given. The
prompt goes by standard input, since any account on the machine can read a
program's arguments. The process, whatever it started and the folder are gone
once the call is over, however it ends.

The sign-in is the program's own, in its configuration folder. Nothing of the
environment reaches it by which a session of Claude Code round the service,
or a key of the provider's, would change the call.

  child    the process, ended with all that it started
  events   what the program tells of the call

The flags and the settings are those that the prompts of this service were
proved with, on version 2.1.357 (code.claude.com/docs/en/cli-reference)."""

import json
import shutil
import tempfile
import threading
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from palace.outbound.claude_code.child import Child, Wait
from palace.outbound.claude_code.events import Told
from palace.ports.provider import (
    CallFailed,
    Completion,
    DeadlinePassed,
    Model,
    Provider,
    ProviderUnavailable,
)

# The program's aliases, each of which it keeps at the newest version of its
# model, so that the list does not age.
_MODELS = (Model("fable", "Fable"), Model("sonnet", "Sonnet"),
           Model("opus", "Opus"), Model("haiku", "Haiku"))

# The program's own name for the model that the account has by default.
_OWN_MODEL = "default"

# All that the model is told beside the prompt.
_SYSTEM = "Answer the request exactly as it asks."

# No memory of the program's own, no hook, and none of the connectors that the
# account has on claude.ai.
_SETTINGS = {"autoMemoryEnabled": False, "disableAllHooks": True,
             "disableClaudeAiConnectors": True}

# What is kept from the program: how the variables begin that are its own or
# its provider's, and the one by which it tells that an agent runs it.
_ITS_OWN = ("CLAUDE", "ANTHROPIC")
_RUN_BY_AN_AGENT = "AI_AGENT"


class ClaudeCode(Provider):
    """Claude Code as a provider of models.

    program is its name, found on the PATH of environ, or its whole path.
    config_dir is the folder of its sign-in, or None for its own. calls is a
    folder that this adapter alone uses, where each call has its empty one:
    what a service that was killed left there is cleared as this is made.
    wait is how it waits for a call's end."""

    label = "Claude Code"

    def __init__(self, program: str, config_dir: str | None,
                 environ: Mapping[str, str], calls: Path,
                 wait: Wait = threading.Event.wait) -> None:
        self._program = program
        self._passed = {name: value for name, value in environ.items()
                        if not name.startswith(_ITS_OWN)
                        and name != _RUN_BY_AN_AGENT}
        # It does not update itself during a call.
        self._passed["DISABLE_AUTOUPDATER"] = "1"
        if config_dir is not None:
            self._passed["CLAUDE_CONFIG_DIR"] = config_dir
        self._folder = Path(calls)
        self._wait = wait
        # The calls under way, each by what wakes it, and whether any more
        # may begin.
        self._calls: set[threading.Event] = set()
        self._stopped = False
        self._changed = threading.Condition()
        shutil.rmtree(self._folder, ignore_errors=True)

    def ready(self) -> bool:
        return True

    def models(self) -> Sequence[Model]:
        return _MODELS

    def complete(self, function: str, prompt: str, schema: Mapping[str, Any],
                 deadline: float, model: str | None) -> Completion:
        told = Told()
        with self._under_way() as woken, self._empty_folder() as folder:
            try:
                child = Child(self._command(schema, model), folder,
                              self._passed, _as_text(prompt), told.line,
                              woken)
            except OSError as error:
                raise ProviderUnavailable(
                    f"Claude Code cannot be started ({error.strerror})."
                ) from error
            try:
                self._wait(woken, deadline)
                code = child.code
            finally:
                child.end(self._wait)
        if code is None:
            if self._stopped:
                raise CallFailed("The call was ended, since the service is "
                                 "stopping.")
            raise DeadlinePassed("The call was ended at its deadline.")
        return told.completion(code)

    def stop(self) -> None:
        with self._changed:
            self._stopped = True
            for woken in self._calls:
                woken.set()
            self._changed.wait_for(lambda: not self._calls)

    @contextmanager
    def _under_way(self) -> Iterator[threading.Event]:
        """A call for as long as it lasts, by the event that wakes it once
        there is nothing more to wait for."""
        woken = threading.Event()
        with self._changed:
            if self._stopped:
                raise ProviderUnavailable("No call is made, since the "
                                          "service is stopping.")
            self._calls.add(woken)
        try:
            yield woken
        finally:
            with self._changed:
                self._calls.discard(woken)
                self._changed.notify_all()

    @contextmanager
    def _empty_folder(self) -> Iterator[Path]:
        try:
            self._folder.mkdir(mode=0o700, exist_ok=True)
            folder = tempfile.mkdtemp(dir=self._folder)
        except OSError as error:
            raise ProviderUnavailable(
                f"Claude Code cannot be given a folder to run in "
                f"({error.strerror}).") from error
        try:
            yield Path(folder)
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    def _command(self, schema: Mapping[str, Any],
                 model: str | None) -> list[str]:
        return [self._program, "-p", "--output-format", "stream-json",
                "--verbose", "--setting-sources=", "--strict-mcp-config",
                "--disable-slash-commands", "--model", model or _OWN_MODEL,
                "--tools", "", "--no-session-persistence",
                "--settings", json.dumps(_SETTINGS),
                "--system-prompt", _SYSTEM,
                f"--json-schema={json.dumps(schema)}"]


def _as_text(prompt: str) -> str:
    """The prompt as the program hands it on. One that begins with a slash it
    would read as a command of its own, whatever its flags say, and a space
    before it is enough that it does not."""
    return f" {prompt}" if prompt.startswith("/") else prompt
