"""For the whole-path tests written before First words: confirming the names
with an empty memory starts the agent's first words, whose run would take the
first recording a test's runner holds for the user's first message.
WordsRefused refuses that run, as a provider that cannot be started does, so
that First words fails, nothing is recorded, and the test goes on from the
user's first message as it was written: the case in which the user's message is
still taken, recorded once and answered. Every other run, and every attribute,
is the runner's own.

A run is the first words' when it is started with no tools, by --tools
with an empty value, and asks for no JSON Schema, as a memory prompt
does."""

import threading
import time

SCHEMA_FLAG = "--json-schema="


def words_run(args):
    """Whether a run's arguments are those of a run with no tools that is
    not a memory prompt: the agent's first words."""
    args = list(args)
    return "--tools" in args and args.index("--tools") + 1 < len(args) and \
        args[args.index("--tools") + 1] == "" and \
        not any(arg.startswith(SCHEMA_FLAG) for arg in args)


class WordsRefused:
    """runner, but for the run of the agent's first words, which it
    refuses with OSError, and counts."""

    def __init__(self, runner):
        object.__setattr__(self, "runner", runner)
        object.__setattr__(self, "refused", 0)

    def start(self, args, input, cwd):
        if words_run(args):
            object.__setattr__(self, "refused", self.refused + 1)
            raise OSError("the run of the agent's first words is refused "
                          "here")
        return self.runner.start(args, input, cwd)

    def __getattr__(self, name):
        return getattr(self.runner, name)

    def __setattr__(self, name, value):
        setattr(self.runner, name, value)


def first_words_ended(theophilus, seconds=10):
    """Waits until no first words are being written, and gives whether
    none are."""
    ends = time.monotonic() + seconds
    while time.monotonic() < ends:
        if theophilus.api.first.writing() is None:
            return True
        time.sleep(0.02)
    return False


def waits_begun(server):
    """A semaphore released each time a message begins to wait for the first
    words that an API server is writing now."""
    writing, begun = server.first.writing(), threading.Semaphore(0)

    def wait(timeout, wait=writing.wait):
        begun.release()
        return wait(timeout)

    writing.wait = wait
    return begun
