"""The recordings hold nothing of the real account or the real runs beyond
what the adapter reads: no e-mail address, no UUID but the made-up ones,
no path under a home, no time but the made-up one, no cost, and no hash
but the made-up ones. The repository is public."""

import json
import re
from pathlib import Path

import pytest

RECORDINGS = Path(__file__).resolve().parent / "recordings"

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
                  r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
MADE_UP_UUID = re.compile(r"00000000-0000-4000-8000-\d{12}")
HOME = re.compile(r"/home/|/Users/|/root/|~/|[A-Za-z]:\\\\Users")
TIME = re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?"
                  r"(?:Z|[+-]\d{2}:?\d{2})?")
MADE_UP_TIME = "2026-01-01T00:00:00.000Z"
# What a run cost, by any name, and a hash of Claude Code's own text.
COST = re.compile(r'"\w*cost_?usd"\s*:\s*([^,}\s]+)', re.IGNORECASE)
HASH = re.compile(r'"\w*hash"\s*:\s*"([^"]*)"', re.IGNORECASE)
MADE_UP_HASH = re.compile(r"hash_recorded\d{2}")


def problems(text):
    """Each thing in text that a recording must not hold."""
    found = [f"an e-mail address: {match}" for match in EMAIL.findall(text)]
    found += [f"a UUID that is not made up: {match}"
              for match in UUID.findall(text)
              if not MADE_UP_UUID.fullmatch(match)]
    found += [f"a path under a home: {match}"
              for match in HOME.findall(text)]
    found += [f"a time that is not made up: {match.group(0)}"
              for match in TIME.finditer(text)
              if match.group(0) != MADE_UP_TIME]
    found += [f"a cost: {match}" for match in COST.findall(text)
              if match != "0"]
    found += [f"a hash that is not made up: {match}"
              for match in HASH.findall(text)
              if not MADE_UP_HASH.fullmatch(match)]
    return found


def everything(recording):
    """Every text a recording holds, its JSON events read whole."""
    texts = [json.dumps(recording["args"]), recording["input"],
             recording["stderr"] or ""]
    for line in recording["stdout"]:
        try:
            texts.append(json.dumps(json.loads(line), ensure_ascii=False))
        except ValueError:
            texts.append(line)
    return "\n".join(texts)


NAMES = sorted(path.stem for path in RECORDINGS.glob("*.json"))


def test_there_are_recordings():
    assert len(NAMES) >= 8


@pytest.mark.parametrize("name", NAMES)
def test_a_recording_holds_nothing_of_the_account_or_the_runs(name):
    recording = json.loads((RECORDINGS / f"{name}.json").read_text("utf-8"))
    assert problems(everything(recording)) == []


@pytest.mark.parametrize("text", [
    "written by ana.lima@example.org",
    '"uuid":"b3fcd138-a5f0-4f54-85d3-852786a3a954"',
    '"memory_paths":{"auto":"/home/agent/.claude/projects/"}',
    "/Users/ana/Documents",
    '"written_at":"2026-12-10T08:11:56.771Z"',
    '"timestamp":"2026-12-10T08:12:36+08:00"',
    '"costUSD":0.0012,"contextWindow":200000',
    '"total_cost_usd": 1.5e-05}',
    '"harnessSectionHash":"00c0ffee00c0ffee"',
], ids=["email", "uuid", "home", "a mac home", "time", "time with offset",
        "a model's cost", "the run's cost", "hash"])
def test_each_kind_of_leak_is_found(text):
    assert problems(text) != []


def test_the_made_up_forms_pass():
    assert problems('"uuid":"00000000-0000-4000-8000-000000000012",'
                    f'"written_at":"{MADE_UP_TIME}","cwd":"/workspace",'
                    '"costUSD":0,"total_cost_usd": 0,'
                    '"harnessSectionHash":"hash_recorded01"') == []
