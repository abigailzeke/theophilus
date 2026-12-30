"""A message's files as the composition root wires them: kept in the
Workspace through the Files port's adapter, behind a recording proxy for
each caller, recorded in the real memory, served after a restart, and
forgotten and cleared at the start after a day.

The whole path is Theophilus wired on a temporary directory, as
test_composition.py wires it, with the provider's adapter replaying a
recording of Claude Code, and a clock moved on for the start after a
day, as a test of the Scheduler moves its clock."""

import http.client
import json
import os
from datetime import datetime, timedelta
from urllib.parse import quote

import pytest

from first_words_support import WordsRefused
from files_support import MARKDOWN, photo
from log_support import eventually
from message_time_support import without_time
from test_api_server import events
from test_claude_code import FakeRunner, recorded
from test_composition import placed, started  # noqa: F401
from theophilus.recording import Recorded


def call(theophilus, method, path, body=None, headers=None):
    connection = http.client.HTTPConnection(*theophilus.api.address,
                                            timeout=20)
    connection.request(method, path, body=body, headers=headers or {})
    response = connection.getresponse()
    data = response.read()
    connection.close()
    return response.status, response.headers, data


def upload(theophilus, data, name):
    status, _, body = call(theophilus, "POST", "/api/files", data,
                           {"X-File-Name": quote(name)})
    assert status == 201, body
    return json.loads(body)


def send(theophilus, body):
    status, _, data = call(theophilus, "POST", "/api/messages",
                           json.dumps(body).encode(),
                           {"Content-Type": "application/json"})
    return status, events(data.decode()) if status == 200 else \
        json.loads(data)


def named(theophilus):
    assert call(theophilus, "PUT", "/api/names",
                json.dumps({"agent": "Lark", "user": "Ana Lima"}).encode(),
                {"Content-Type": "application/json"})[0] == 200


def test_the_files_port_is_reached_through_a_proxy_for_each_caller(
        tmp_path, started):
    theophilus = started(placed(tmp_path), runner=WordsRefused(FakeRunner()))
    assert isinstance(theophilus.api.files, Recorded)
    assert theophilus.api.files.inner.workspace == placed(tmp_path).workspace


def test_a_file_goes_in_with_a_message_and_is_served_after_a_restart(
        tmp_path, started):
    config = placed(tmp_path)
    runner = WordsRefused(FakeRunner(recorded("message-resumed")))
    theophilus = started(config, runner=runner)
    named(theophilus)
    plan = upload(theophilus, MARKDOWN, "plan.md")
    status, streamed = send(theophilus, {"id": "m-1", "text": "Here.",
                                         "files": [plan["id"]]})
    assert status == 200 and streamed[-1][0] == "reply"
    day = datetime.now().astimezone().date().isoformat()
    path = config.workspace / "uploads" / day / f"{plan['id']}.md"
    assert path.read_bytes() == MARKDOWN
    # The provider is given her words, then the file's line.
    [(_, given, _)] = runner.starts
    assert without_time(given) == f'Here.\n\nFile: uploads/{day}/{plan["id"]}.md ' \
        f'("plan.md", text/markdown, {len(MARKDOWN)} bytes)'
    read = json.loads(call(theophilus, "GET", "/api/messages")[2])
    assert [message["files"] for message in read["messages"]] == [[], [plan]]
    theophilus.stop()

    again = started(config, runner=WordsRefused(FakeRunner()))
    status, headers, body = call(again, "GET", f"/api/files/{plan['id']}")
    assert (status, body) == (200, MARKDOWN)
    assert headers["Content-Type"] == "text/plain; charset=utf-8"
    read = json.loads(call(again, "GET", "/api/messages")[2])
    assert read["messages"][-1]["files"] == [plan]


@pytest.mark.parametrize("mode", [0o500, 0], ids=oct)
def test_a_message_whose_files_folder_cannot_be_written_says_so_and_waits(
        tmp_path, started, mode):
    config = placed(tmp_path)
    runner = WordsRefused(FakeRunner(recorded("message-resumed")))
    theophilus = started(config, runner=runner)
    named(theophilus)
    plan = upload(theophilus, MARKDOWN, "plan.md")
    message = {"id": "m-1", "text": "Here.", "files": [plan["id"]]}
    [day] = (config.workspace / "uploads").iterdir()
    day.chmod(mode)
    try:
        assert send(theophilus, message) == (200, [("error", {
            "error": "file_not_kept",
            "message": "The folder that holds the message's files cannot be "
                       "written to, so the message was not sent."})])
        # Nothing of it is recorded anywhere, and nothing was submitted.
        assert theophilus.memory.read_messages(1) == ()
        assert theophilus.record.read_messages(1) == ()
        assert runner.starts == []
    finally:
        day.chmod(0o700)
    status, streamed = send(theophilus, message)
    assert (status, streamed[-1][0]) == (200, "reply")
    read = json.loads(call(theophilus, "GET", "/api/messages")[2])
    assert read["messages"][-1]["files"] == [plan]


def test_after_a_day_the_start_forgets_and_clears(tmp_path, started):
    config = placed(tmp_path)
    runner = WordsRefused(FakeRunner(recorded("message-resumed")))
    theophilus = started(config, runner=runner)
    named(theophilus)
    kept = upload(theophilus, MARKDOWN, "plan.md")
    waiting = upload(theophilus, photo("small.png"), "pier.png")
    assert send(theophilus, {"id": "m-1", "text": "",
                             "files": [kept["id"]]})[0] == 200
    theophilus.stop()
    uploads = config.workspace / "uploads"
    day = next(uploads.iterdir())
    # A store that a stop cut off; and a file that nobody knows of, and the
    # agent's own, neither of which is ever removed.
    (day / "2123456789abcdef.txt").write_text("the user's own")
    (day / ".3123456789abcdef.k3j2.part").write_bytes(b"half")
    (config.workspace / "outputs").mkdir()
    (config.workspace / "outputs" / "plan.md").write_text("# Plan")

    a_day_on = timedelta(hours=25)
    again = started(config, runner=WordsRefused(FakeRunner()),
                    clock=lambda: datetime.now().astimezone() + a_day_on)
    assert sorted(os.listdir(day)) == sorted(
        [f"{kept['id']}.md", "2123456789abcdef.txt"])
    assert (config.workspace / "outputs" / "plan.md").exists()
    assert call(again, "GET", f"/api/files/{kept['id']}")[0] == 200
    assert call(again, "GET", f"/api/files/{waiting['id']}")[0] == 404
    assert again.memory.attachment(waiting["id"]) is None
    # A message naming it now is told so.
    status, body = send(again, {"id": "m-2", "text": "And this one.",
                                "files": [waiting["id"]]})
    assert (status, body["error"]) == (400, "unknown_file")
    assert eventually(lambda: [
        (kept_entry.entry.name, kept_entry.entry.fields)
        for kept_entry in again.log.read(
            level="debug", components=frozenset({"scheduler"}),
            limit=200).entries
        if kept_entry.entry.name == "forgot"]) == [("forgot", {"count": 1})]


def test_the_files_calls_are_logged_with_no_name_and_a_refusal_as_a_warning(
        tmp_path, started):
    theophilus = started(placed(tmp_path), runner=WordsRefused(FakeRunner()))
    made = upload(theophilus, MARKDOWN, "Kestrel plan.md")
    status, _, _ = call(theophilus, "POST", "/api/files", b"\x00",
                        {"X-File-Name": "Kestrel.txt"})
    assert status == 415
    assert call(theophilus, "GET", f"/api/files/{made['id']}")[0] == 200

    def entries():
        return [kept.entry for kept in reversed(theophilus.log.read(
            level="debug", components=frozenset({"api_server"}),
            limit=200).entries) if kept.entry.name.startswith("files.")]
    assert eventually(lambda: len(entries()) == 3)
    assert [(entry.name, entry.level, entry.outcome, dict(entry.fields))
            for entry in entries()] == [
        ("files.store", "info", "ok", {}),
        ("files.store", "warning", "FileRefused", {}),
        ("files.open", "debug", "ok", {"present": True})]
    for kept in theophilus.log.read(level="debug", limit=200).entries:
        assert "Kestrel" not in repr(kept.entry)
        assert made["id"] not in repr(kept.entry)
