"""The agent's photo as the composition root wires it: kept beside the
Settings file, never in the Workspace or the memory, reached by the API
server alone behind a recording proxy, and never told to the agent
(docs/theophilus.md, 5.1, 7.1.3 and 8.2).

The whole path is Theophilus wired on a temporary directory, as
test_composition.py wires it, with the provider's adapter replaying a
recording of Claude Code: a photo set over HTTP never reaches the
provider's run, its arguments or its input, nor the memory."""

import http.client
import json
import os

from first_words_support import WordsRefused
from test_agent_photo import photo
from test_api_server import events
from test_claude_code import FakeRunner, recorded
from test_composition import placed, started  # noqa: F401
from test_recording_ports import members
from theophilus.agent_photo import FILE_NAME, AgentPhoto, version_of
from theophilus.recording import TABLES

FIRST = "Remember the made-up word quillmoss. Reply in one sentence."


def call(theophilus, method, path, body=None, headers=None):
    connection = http.client.HTTPConnection(*theophilus.api.address,
                                            timeout=20)
    connection.request(method, path, body=body, headers=headers or {})
    response = connection.getresponse()
    data = response.read()
    connection.close()
    return response.status, response.headers, data


def test_every_member_of_the_photo_has_its_describer():
    table = TABLES["agent_photo"]
    assert table.interface is AgentPhoto and table.own
    assert members(AgentPhoto) == sorted(table.members) == \
        ["read", "remove", "save"]


def test_the_photo_is_kept_beside_the_settings_and_nowhere_else(
        tmp_path, started):
    config = placed(tmp_path)
    theophilus = started(config, runner=WordsRefused(FakeRunner()))
    data = photo("small.jpg")
    status, _, body = call(theophilus, "PUT", "/api/agent-photo", data)
    assert (status, json.loads(body)) == (200, {"photo": version_of(data)})
    assert (config.settings_dir / FILE_NAME).read_bytes() == data
    for place in (config.workspace, config.memory_dir):
        for folder, _, files in os.walk(place):
            assert FILE_NAME not in files, folder
            for name in files:
                with open(os.path.join(folder, name), "rb") as file:
                    assert data not in file.read(), name
    status, headers, body = call(theophilus, "GET", "/api/agent-photo")
    assert (status, headers["Content-Type"], body) == \
        (200, "image/jpeg", data)


def test_the_agent_is_told_nothing_of_its_photo(tmp_path, started):
    config = placed(tmp_path)
    runner = WordsRefused(FakeRunner(recorded("message-resumed")))
    theophilus = started(config, runner=runner)
    call(theophilus, "PUT", "/api/names",
         json.dumps({"agent": "Lark", "user": "Ana Lima"}).encode(),
         {"Content-Type": "application/json"})
    data = photo("small.png")
    version = version_of(data)
    status, _, _ = call(theophilus, "PUT", "/api/agent-photo", data)
    assert status == 200
    status, _, body = call(
        theophilus, "POST", "/api/messages",
        json.dumps({"id": "m-1", "text": FIRST}).encode(),
        {"Content-Type": "application/json"})
    assert status == 200
    assert events(body.decode())[-1][0] == "reply"
    [(args, given, cwd)] = runner.starts
    told = "\n".join([*args, given])
    for word in (version, FILE_NAME, "photo", str(config.settings_dir)):
        assert word not in told, word
    for message in theophilus.memory.read_messages(10):
        assert version not in message.text and "photo" not in message.text


def test_a_photo_set_is_in_the_log_with_its_size_and_type_alone(
        tmp_path, started):
    config = placed(tmp_path)
    theophilus = started(config, runner=WordsRefused(FakeRunner()))
    data = photo("small-lossy.webp")
    call(theophilus, "PUT", "/api/agent-photo", data)
    call(theophilus, "DELETE", "/api/agent-photo")
    theophilus.stop()
    from theophilus.adapters.outbound.sqlite_log import SqliteLog
    from theophilus.composition import LOG_FILE
    log = SqliteLog(config.log_directory / LOG_FILE)
    try:
        page = log.read(level="debug", components=frozenset({"agent_photo"}),
                        limit=50)
    finally:
        log.close(2)
    found = [(kept.entry.name, dict(kept.entry.fields))
             for kept in reversed(page.entries)
             if kept.entry.name != "agent_photo.read"]
    assert found == [
        ("agent_photo.save", {"caller": "api_server", "bytes": len(data),
                              "image_type": "image/webp", "width": 9,
                              "height": 11}),
        ("agent_photo.remove", {"caller": "api_server", "removed": True})]
