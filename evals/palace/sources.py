"""Where the answers of a case come from, each as a provider that the
consolidation calls. Recorder keeps what each call gave, for a file that a
Replay then answers from."""

import json
import time
from collections import deque
from pathlib import Path

from palace.ports.provider import (
    Completion,
    NoCompletion,
    Provider,
    ProviderLimited,
)

RECORDED = Path(__file__).parent / "recorded"


# An answer in which there is nothing worth an episode.
NOTHING = {"new_entities": [], "episodes": []}


class Replay(Provider):
    """Answers with these, one after another, and once they are used up with
    then, where it is given. It calls nothing."""

    label = "A recording"

    def __init__(self, answers, then=None):
        self._answers = deque(answers)
        self._then = then

    def ready(self):
        return True

    def models(self):
        return ()

    def complete(self, function, prompt, schema, deadline, model):
        answer = self._answers.popleft() if self._answers else self._then
        if answer is None:
            raise ProviderLimited("The recording has no answer more.")
        return Completion(answer, None, None, None)

    def stop(self):
        pass


class Recorder(Provider):
    """Calls provider with this model, and keeps what each call gave and what
    it cost. No call is made once left is used up, all cases together."""

    def __init__(self, provider, model, left):
        self.label = provider.label
        self.calls = []
        self._provider = provider
        self._model = model
        self._left = left

    def ready(self):
        return self._provider.ready()

    def models(self):
        return self._provider.models()

    def complete(self, function, prompt, schema, deadline, model):
        if self._left[0] < 1:
            raise ProviderLimited("The calls that may be made are made.")
        self._left[0] -= 1
        began, kept = time.monotonic(), {"function": function}
        self.calls.append(kept)
        try:
            given = self._provider.complete(function, prompt, schema,
                                            deadline, self._model)
        except NoCompletion as error:
            kept["error"] = f"{type(error).__name__}: {error}"
            raise
        finally:
            kept["seconds"] = round(time.monotonic() - began, 1)
            kept["prompt_characters"] = len(prompt)
        kept |= {"model": given.model, "tokens": given.tokens and {
            "read": given.tokens.read, "written": given.tokens.written},
            "answer": given.output}
        return given

    def stop(self):
        self._provider.stop()


def answers_of(path):
    """The answers of a recording, in their order."""
    held = json.loads(Path(path).read_text("utf-8"))
    return [call["answer"] for call in held["calls"] if "answer" in call]


def save(path, calls):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"calls": calls}, ensure_ascii=False,
                               indent=1) + "\n", "utf-8")
