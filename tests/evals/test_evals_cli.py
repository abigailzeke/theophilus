"""python -m evals: it refuses to call a model without --live, replays
recordings, calls a provider named on the command line, and writes its
report to the terminal and on request to a file. No test here calls a
model: the only provider named is the tests' own, which reads a recording."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from evals import __main__ as command
from evals import cases

ROOT = Path(__file__).resolve().parents[2]
RECORDED = ROOT / "evals" / "recorded"


def test_without_a_flag_it_refuses_to_call_a_model(capsys, scratch,
                                                   monkeypatch):
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    assert command.main(["small-talk"]) == 2
    out, err = capsys.readouterr()
    assert out == ""
    assert "This would call a model" in err and "--live" in err
    assert "Nothing was run" in err
    assert list(scratch.iterdir()) == []


def test_the_command_itself_refuses_without_a_flag(scratch):
    environment = {**os.environ, "TMPDIR": str(scratch)}
    done = subprocess.run([sys.executable, "-m", "evals", "small-talk"],
                          cwd=ROOT, env=environment, capture_output=True,
                          text=True, timeout=60)
    assert done.returncode == 2
    assert "This would call a model" in done.stderr
    assert done.stdout == ""
    assert list(scratch.iterdir()) == []


def test_the_command_replays_every_case_and_every_check_passes(scratch):
    environment = {**os.environ, "TMPDIR": str(scratch)}
    done = subprocess.run(
        [sys.executable, "-m", "evals", "--replay", "evals/recorded"],
        cwd=ROOT, env=environment, capture_output=True, text=True,
        timeout=300)
    assert done.returncode == 0, done.stdout + done.stderr
    [total] = [line for line in done.stdout.splitlines()
               if line.startswith("all ")]
    checks = sum(len(cases.load(name)["checks"]) + 1
                 for name in cases.names())
    assert total.split()[1:3] == [f"{checks}/{checks}", "117"]
    assert "FAIL" not in done.stdout and done.stderr == ""
    assert list(scratch.iterdir()) == []


def test_live_and_replay_together_are_refused(capsys):
    with pytest.raises(SystemExit) as raised:
        command.main(["--live", "a:b", "--replay", "evals/recorded"])
    assert raised.value.code == 2
    assert "not allowed with" in capsys.readouterr().err


def test_an_unknown_case_is_refused(capsys):
    assert command.main(["--replay", "evals/recorded", "no-such-case"]) == 2
    assert "no case is named 'no-such-case'" in capsys.readouterr().err


def test_list_names_every_case_with_its_open_questions(capsys):
    assert command.main(["--list"]) == 0
    out = capsys.readouterr().out
    assert "small-talk:" in out and "padel-in-passing:" in out
    assert "pronoun-across-segments:" in out and "5 calls recorded" in out
    assert "open question:" in out


def test_a_replay_reports_to_the_terminal_and_to_a_file(capsys, tmp_path,
                                                        monkeypatch,
                                                        scratch):
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    monkeypatch.chdir(ROOT)
    report = tmp_path / "report.json"
    text = tmp_path / "report.txt"
    assert command.main(["--replay", "evals/recorded", "small-talk",
                         "times", "--report", str(report)]) == 0
    out = capsys.readouterr().out
    assert "small-talk" in out and "times" in out and "FAIL" not in out
    written = json.loads(report.read_text())
    assert [case["name"] for case in written["cases"]] == ["small-talk",
                                                          "times"]
    assert written["passed"] == written["total"] and written["calls"] == 5
    assert command.main(["--replay", "evals/recorded", "small-talk",
                         "--report", str(text), "--show"]) == 0
    shown = text.read_text()
    assert "what the memory holds" in shown
    assert "task runner:\n    task 1, extract, attempt 1: completed" in shown
    assert list(scratch.iterdir()) == []


def test_a_failed_check_exits_1(capsys, tmp_path, monkeypatch, scratch):
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    bad = tmp_path / "small-talk.json"
    bad.write_text(json.dumps({"case": "small-talk", "outputs": {
        "s1 extract 1": [{"json": {"new_entities": [], "episodes": [
            {"sentence": "Juno Pell said hello to Wren.", "kind": "happening",
             "entities": [{"$entity": "Juno Pell"}],
             "message": {"$message": "just saying hello"},
             "when": None}]}}],
        "s1 decide 1": [{"json": {"events": []}}]}}))
    assert command.main(["--replay", str(bad), "small-talk"]) == 1
    out = capsys.readouterr().out
    assert "FAIL  no-episodes" in out
    assert "Juno Pell said hello to Wren." in out
    assert list(scratch.iterdir()) == []


def test_save_writes_a_recording_that_replays(capsys, tmp_path, monkeypatch,
                                              scratch):
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    monkeypatch.chdir(ROOT)
    saved = tmp_path / "saved"
    assert command.main(["--replay", "evals/recorded", "conditions",
                         "--save", str(saved)]) == 0
    assert (saved / "conditions.json").is_file()
    assert command.main(["--replay", str(saved), "conditions"]) == 0
    assert list(scratch.iterdir()) == []


def test_a_case_with_no_recording_is_refused_with_its_name(capsys, tmp_path,
                                                           scratch,
                                                           monkeypatch):
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    (tmp_path / "times.json").write_bytes(
        (RECORDED / "times.json").read_bytes())
    assert command.main(["--replay", str(tmp_path), "times",
                         "small-talk"]) == 2
    out, err = capsys.readouterr()
    assert out == ""
    assert f"{tmp_path} holds no recording of small-talk: there is no " \
           f"small-talk.json" in err
    assert list(scratch.iterdir()) == []


def test_a_recording_with_no_case_is_refused_with_its_name(capsys, tmp_path,
                                                           scratch,
                                                           monkeypatch):
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    folder = tmp_path / "recorded"
    folder.mkdir()
    for path in RECORDED.glob("*.json"):
        (folder / path.name).write_bytes(path.read_bytes())
    (folder / "retired.json").write_text(json.dumps(
        {"case": "retired", "outputs": {}}))
    assert command.main(["--replay", str(folder)]) == 2
    out, err = capsys.readouterr()
    assert out == ""
    assert f"{folder} holds a recording of no case: retired.json" in err
    # named cases replay from the same folder, which holds theirs
    assert command.main(["--replay", str(folder), "small-talk"]) == 0
    assert list(scratch.iterdir()) == []


def test_a_provider_named_on_the_command_line_runs_the_case(
        capsys, tmp_path, monkeypatch, scratch):
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    monkeypatch.chdir(ROOT)
    saved = tmp_path / "saved"
    assert command.main(["--replay", "evals/recorded", "two-segments",
                         "--save", str(saved)]) == 0
    capsys.readouterr()
    host = tmp_path / "host"
    host.mkdir()
    (host / "models.py").write_text(
        "from provider_support import FromRecording\n\n"
        f"background = FromRecording({str(saved / 'two-segments.json')!r})\n")
    monkeypatch.syspath_prepend(str(host))
    report = tmp_path / "report.json"
    assert command.main(["--live", "models:background", "two-segments",
                         "--report", str(report)]) == 0
    out = capsys.readouterr().out
    assert "live, through the provider models:background" in out
    written = json.loads(report.read_text())
    assert written["calls"] == 6 and written["passed"] == written["total"]
    assert list(scratch.iterdir()) == []


def test_a_case_whose_setting_the_memory_refuses_ends_the_run_refused(
        capsys, tmp_path, monkeypatch, scratch):
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    monkeypatch.chdir(ROOT)
    case = cases.load("small-talk")
    case["settings"] = {"day_start_hour": 5, "segment_tokens": 0}
    broken = tmp_path / "small-talk.json"
    broken.write_text(json.dumps(case))
    report = tmp_path / "report.json"
    assert command.main(["--replay", "evals/recorded", "times", str(broken),
                         "conditions", "--report", str(report)]) == 2
    out, err = capsys.readouterr()
    assert err == ("case small-talk: the memory refuses its setting "
                   "segment_tokens = 0: segment_tokens is a number of "
                   "tokens, from 1 to 1,000,000\n")
    # the case before it is kept and reported
    assert "times" in out and "small-talk" not in out
    assert "conditions" not in out and "FAIL" not in out
    written = json.loads(report.read_text())
    assert [case["name"] for case in written["cases"]] == ["times"]
    assert list(scratch.iterdir()) == []


def test_a_provider_that_is_unavailable_ends_the_run_with_its_own_code(
        capsys, tmp_path, monkeypatch, scratch):
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    host = tmp_path / "host"
    host.mkdir()
    (host / "signed_out.py").write_text(
        "from evals.sources import Unavailable\n\n"
        "answered = []\n\n"
        "def background(prompt, schema):\n"
        "    if answered:\n"
        "        raise Unavailable('the provider is signed out')\n"
        "    answered.append(prompt)\n"
        "    return {'text': '{\"new_entities\": [], \"episodes\": []}'}\n")
    monkeypatch.syspath_prepend(str(host))
    report = tmp_path / "report.json"
    assert command.main(["--live", "signed_out:background", "small-talk",
                         "times", "conditions", "--report",
                         str(report)]) == 3
    out, err = capsys.readouterr()
    assert err == ("the provider signed_out:background was unavailable at "
                   "case times, s1 extract 1: the provider is signed out; "
                   "the run ends there, and the cases before it are "
                   "reported\n")
    # the case before it is reported, and nothing of the case it stopped
    assert "small-talk" in out and "times" not in out
    assert "conditions" not in out and "FAIL" not in out
    written = json.loads(report.read_text())
    assert [case["name"] for case in written["cases"]] == ["small-talk"]
    assert list(scratch.iterdir()) == []


@pytest.mark.parametrize("name, why", [
    ("models", "a provider is named as MODULE:NAME"),
    ("no_such_module_here:background", "cannot be imported"),
    ("json:no_such_name", "names nothing: json has no no_such_name"),
    ("json:__doc__", "is not callable"),
])
def test_a_name_that_is_no_provider_is_refused(capsys, scratch, monkeypatch,
                                               name, why):
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    assert command.main(["--live", name, "small-talk"]) == 2
    out, err = capsys.readouterr()
    assert out == "" and why in err
    assert list(scratch.iterdir()) == []
