"""A provider of the tests' own, which calls no model: it answers each task
with the next output of a recording that a run saved, in the order the
run's tasks asked for them. A saved recording holds the model's text with
the IDs the memory gave, and a fresh memory gives the same IDs again."""

import asyncio
import json
from pathlib import Path


class FromRecording:
    """Given a task's prompt and schema, as the host's provider is, it gives
    the recording's next text and usage, or raises the recording's next
    error, as a coroutine. It keeps every prompt it was given."""

    def __init__(self, path):
        outputs = json.loads(Path(path).read_text(encoding="utf-8"))["outputs"]
        self.entries = [entry for listed in outputs.values()
                        for entry in listed]
        self.prompts = []

    async def __call__(self, prompt, schema):
        await asyncio.sleep(0)
        self.prompts.append(prompt)
        entry = self.entries.pop(0)
        if "error" in entry:
            raise RuntimeError(entry["error"])
        return {"text": entry["text"], "usage": entry.get("usage")}
