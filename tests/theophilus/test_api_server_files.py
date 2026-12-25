"""A message's files over real HTTP: POST /api/files, which takes a file's
bytes as they arrive and decides its type from them, and GET
/api/files/<id>, which serves them; with the real Files port's adapter
over a Workspace of the test's own and the fake memory behind them.

The files are made for the tests (files_support.py), and none is of
anybody."""

import http.client
import json
import os
import subprocess
import sys
import time
from pathlib import Path
import socket
import stat
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import pytest

from api_server_support import parts
from fakes import FakeLog, FakeMemory
from files_support import CSV, MARKDOWN, PDF, photo, png_of
from log_support import requests_logged
from test_api_server import AT, REPLY, World, events
from theophilus.adapters.inbound import api_server
from theophilus.adapters.inbound.api_server import (
    FILE_REFUSED,
    PHOTO_POLICY,
    ApiServer,
)
from theophilus.adapters.outbound.workspace_files import WorkspaceFiles
from theophilus.file_types import MOST_BYTES, PICTURE_BYTES
from theophilus.ports.memory import Attachment, AttachmentRefused
from theophilus.ports.provider import Unavailable

SOURCE = Path(__file__).resolve().parents[2] / "src"

# The time a file is received at, a day the folder is named for.
RECEIVED = datetime(2026, 12, 12, 23, 59, 30,
                    tzinfo=timezone(timedelta(hours=8)))


class Files(World):
    """The API server of test_api_server.py, with a message's files kept by
    the Files port's adapter in workspace and recorded in the fake memory,
    and a log to read."""

    def __init__(self, workspace, replies=(REPLY, REPLY, REPLY), **server):
        memory = server.pop("memory", None) or FakeMemory()
        self.workspace = workspace
        self.log = FakeLog()
        super().__init__(replies, memory=memory,
                         files=server.pop("files", WorkspaceFiles(workspace)),
                         record_attachment=memory.record_attachment,
                         attachment=memory.attachment,
                         clock=lambda: RECEIVED, log=self.log, **server)

    def upload(self, data, name="pier.jpg", headers=None):
        """Sends a file as the App does, and gives the status, the headers
        and the body."""
        given = {"Content-Type": "application/octet-stream",
                 "X-File-Name": quote(name, safe="")}
        given.update(headers or {})
        return self.request("POST", "/api/files", raw=data, headers=given)

    def uploaded(self, data, name="pier.jpg"):
        status, _, made = self.upload(data, name)
        assert status == 201, made
        return made

    def fetch(self, ident, headers=None):
        """GETs a file, and gives its status, its headers and its raw
        bytes."""
        return self.fetched(f"/api/files/{ident}", headers)

    def fetched(self, path, headers=None):
        """GETs a path, and gives its status, its headers and its raw
        bytes."""
        connection = http.client.HTTPConnection(*self.server.address,
                                                timeout=10)
        connection.request("GET", path, headers=headers or {})
        response = connection.getresponse()
        data = response.read()
        connection.close()
        return response.status, response.headers, data

    def stored(self):
        """Every file under the Workspace, by its path, with its mode: once,
        though it has a second name while it waits for its message."""
        found = {}
        for folder, _, names in os.walk(self.workspace):
            own = {os.lstat(os.path.join(folder, name)).st_ino
                   for name in names if not name.startswith(".")}
            for name in names:
                path = os.path.join(folder, name)
                held = os.lstat(path)
                if not (name.startswith(".") and held.st_ino in own):
                    found[os.path.relpath(path, self.workspace)] = \
                        stat.S_IMODE(held.st_mode)
        return found


@pytest.fixture
def workspace(tmp_path):
    made = tmp_path / "Workspace"
    made.mkdir(mode=0o700)
    return made


@pytest.fixture
def world(workspace):
    made = Files(workspace)
    yield made
    made.server.stop()


def raw(server, head, body=b""):
    """Sends a request written by hand, its Host added, and gives its
    status and its body as JSON."""
    lines = [head[0], f"Host: 127.0.0.1:{server.address[1]}", *head[1:]]
    with socket.create_connection(server.address, timeout=10) as connection:
        connection.sendall("\r\n".join(lines).encode() + b"\r\n\r\n" + body)
        # All is sent: a body shorter than its length ends here.
        connection.shutdown(socket.SHUT_WR)
        received = b""
        while chunk := connection.recv(65536):
            received += chunk
    top, _, rest = received.partition(b"\r\n\r\n")
    return int(top.split()[1]), json.loads(rest)


def obj(made, name, kind, size, width=None, height=None):
    return {"id": made["id"], "name": name, "media_type": kind,
            "bytes": size, "width": width, "height": height,
            "direction": "sent"}


# Receiving a file.


@pytest.mark.parametrize("data, name, kind, extension, sides", [
    (photo("small.jpg"), "IMG_0001.jpg", "image/jpeg", "jpg", (9, 11)),
    (photo("small.png"), "pier.png", "image/png", "png", (9, 11)),
    (photo("small-lossy.webp"), "pier.webp", "image/webp", "webp", (9, 11)),
    (PDF, "fares.pdf", "application/pdf", "pdf", None),
    (MARKDOWN, "plan.md", "text/markdown", "md", None),
    (CSV, "days.csv", "text/csv", "csv", None),
    (b"Walk to the end.\n", "notes", "text/plain", "txt", None)],
    ids=["jpeg", "png", "webp", "pdf", "markdown", "csv", "text"])
def test_a_file_is_received_stored_and_recorded_as_its_bytes_say(
        world, data, name, kind, extension, sides):
    status, headers, made = world.upload(data, name)
    width, height = sides or (None, None)
    assert status == 201
    assert headers["Content-Type"] == "application/json"
    assert made == obj(made, name, kind, len(data), width, height)
    assert len(made["id"]) == 16 and int(made["id"], 16) >= 0
    path = f"uploads/2026-12-12/{made['id']}.{extension}"
    assert world.stored() == {path: 0o600}
    assert (world.workspace / path).read_bytes() == data
    assert world.memory.attachment(made["id"]) == Attachment(
        made["id"], "sent", path, name, kind, len(data), RECEIVED,
        width=width, height=height)
    assert world.memory.messages == []


def test_the_stated_type_is_never_read(world):
    made = world.uploaded(b"Walk to the end.", "pier.jpg")
    assert made["media_type"] == "text/plain"
    status, _, made = world.upload(photo("small.png"), "notes.txt",
                                   headers={"Content-Type": "text/plain"})
    assert (status, made["media_type"]) == (201, "image/png")


def test_a_name_is_kept_as_it_was_given(world):
    name = "Café (1) — l'été*.md"
    made = world.uploaded(MARKDOWN, name)
    assert made["name"] == name
    assert world.memory.attachment(made["id"]).name == name


def test_each_file_has_an_id_of_its_own(world):
    ids = {world.uploaded(MARKDOWN, "plan.md")["id"] for _ in range(5)}
    assert len(ids) == 5 and len(world.stored()) == 5


@pytest.mark.parametrize("size", [MOST_BYTES], ids=["20 MiB"])
def test_a_file_of_the_limit_is_taken(world, size):
    made = world.uploaded(b"a" * size, "long.txt")
    assert made["bytes"] == size


def test_a_picture_of_eight_mib_is_taken_and_one_byte_more_is_not(world):
    made = world.uploaded(png_of(PICTURE_BYTES), "pier.png")
    assert (made["bytes"], made["width"]) == (PICTURE_BYTES, 9)
    status, _, refused = world.upload(png_of(PICTURE_BYTES + 1), "pier.png")
    assert (status, refused["error"]) == (413, "too_large")
    assert len(world.stored()) == 1


# Refusals.


def refused(world, data, name="pier.jpg", headers=None):
    status, _, body = world.upload(data, name, headers)
    assert set(body) == {"error", "message"}
    assert world.stored() == {} and world.memory.attachments == []
    return status, body["error"]


@pytest.mark.parametrize("data, wanted", [
    (photo("wide-4097.png"), (422, "too_many_pixels")),
    (photo("high-4097.jpg"), (422, "too_many_pixels")),
    (photo("wide-4097.webp"), (422, "too_many_pixels")),
    (photo("small.jpg")[:-2], (422, "unreadable")),
    (photo("small.png") + b"tail", (422, "unreadable")),
    (b"GIF89a" + bytes(range(256)), (415, "unsupported_type")),
    (b"Hello\x00there", (415, "unsupported_type")),
    (b"caf\xe9", (415, "unsupported_type")),
    (b"<svg xmlns='http://www.w3.org/2000/svg'>\xff</svg>",
     (415, "unsupported_type"))],
    ids=["a png one pixel wide over", "a jpeg one pixel high over",
         "a webp one pixel wide over", "a jpeg cut short",
         "a png with more after it", "a gif", "a nul", "latin-1",
         "an svg that is not utf-8"])
def test_a_file_refused_for_its_bytes_stores_and_records_nothing(
        world, data, wanted):
    assert refused(world, data) == wanted


@pytest.mark.parametrize("headers", [
    {"X-File-Name": ""}, {"X-File-Name": "%"}, {"X-File-Name": "a%2"},
    {"X-File-Name": "%zz.txt"}, {"X-File-Name": "%FF.txt"},
    {"X-File-Name": "%ED%A0%80.txt"}, {"X-File-Name": "a%2Fb.txt"},
    {"X-File-Name": "a%5Cb.txt"}, {"X-File-Name": "a%00b.txt"},
    {"X-File-Name": "a%09b.txt"}, {"X-File-Name": "a%7Fb.txt"},
    {"X-File-Name": "a%C2%85b.txt"}, {"X-File-Name": "x" * 256},
    {"X-File-Name": quote("é" * 256)}, {"X-File-Name": "a/b.txt"}],
    ids=["empty", "a lone percent", "a percent cut short", "not hex",
         "not utf-8", "a surrogate", "a slash", "a backslash", "a nul",
         "a tab", "del", "a c1 control", "256 characters",
         "256 characters of two bytes", "a slash unencoded"])
def test_a_name_refused_is_bad_name(world, headers):
    assert refused(world, MARKDOWN, headers=headers) == (400, "bad_name")


def test_a_name_missing_or_sent_twice_is_bad_name(world):
    for head in ([], ["X-File-Name: plan.md", "X-File-Name: plan.md"]):
        status, body = raw(world.server, [
            "POST /api/files HTTP/1.0", *head,
            f"Content-Length: {len(MARKDOWN)}"], MARKDOWN)
        assert (status, body["error"]) == (400, "bad_name")
    assert world.stored() == {}


def test_a_name_of_255_code_points_is_taken(world):
    assert world.uploaded(MARKDOWN, "é" * 252 + ".md")["name"] == \
        "é" * 252 + ".md"


def test_a_refusal_comes_once_the_rest_of_the_body_is_read(world):
    # So that a caller still sending reads the refusal, not a reset. A
    # body of 2 MiB, refused at its first bytes.
    data = b"\x00" * (2 * 1024 * 1024)
    for headers, wanted in (({}, (415, "unsupported_type")),
                            ({"X-File-Name": ""}, (400, "bad_name"))):
        assert refused(world, data, headers=headers) == wanted


@pytest.mark.parametrize("head, wanted", [
    (["X-File-Name: plan.md"], (411, "length_required")),
    (["X-File-Name: plan.md", "Content-Length: twelve"],
     (400, "bad_request")),
    (["X-File-Name: plan.md", f"Content-Length: {MOST_BYTES + 1}"],
     (413, "too_large")),
    (["X-File-Name: plan.md", "Content-Length: 4",
      "Transfer-Encoding: chunked"], (411, "length_required"))],
    ids=["no length", "a length not a number", "one byte over 20 MiB",
         "chunked"])
def test_a_body_refused_for_its_length_is_refused_before_it_is_read(
        world, head, wanted):
    # Nothing of the body is sent: each is answered at once.
    status, body = raw(world.server, ["POST /api/files HTTP/1.0", *head])
    assert (status, body["error"]) == wanted
    assert world.stored() == {}


def test_a_body_shorter_than_its_length_stores_nothing(world):
    status, body = raw(world.server, [
        "POST /api/files HTTP/1.0", "X-File-Name: plan.md",
        "Content-Length: 100"], MARKDOWN)
    assert (status, body["error"]) == (400, "bad_request")
    assert world.stored() == {} and world.memory.attachments == []


def test_a_file_is_refused_from_another_origin(world):
    status, _, body = world.upload(MARKDOWN, "plan.md", headers={
        "Origin": "https://attacker.example"})
    assert (status, body["error"]) == (403, "origin_refused")
    assert world.stored() == {}


def test_a_file_the_memory_does_not_record_is_removed(world):
    world.memory.close()
    status, _, body = world.upload(MARKDOWN, "plan.md")
    assert (status, body["error"]) == (503, "memory_unavailable")
    assert world.stored() == {}


def test_a_file_whose_name_is_held_is_never_replaced(world, monkeypatch):
    first = world.uploaded(MARKDOWN, "plan.md")
    # An ID made twice, as two in 2**64 could be.
    monkeypatch.setattr(api_server, "new_id", lambda: first["id"])
    status, _, body = world.upload(b"Other words.", "other.md")
    assert (status, body["error"]) == (500, "failed")
    path = world.workspace / world.memory.attachment(first["id"]).path
    assert path.read_bytes() == MARKDOWN
    assert len(world.memory.attachments) == 1 and len(world.stored()) == 1


class Unremovable(WorkspaceFiles):
    """The Workspace's files, of which none can be removed."""

    def remove(self, path):
        raise OSError("no removing here")


def test_a_removal_that_fails_never_hides_the_memorys_error(workspace):
    world = Files(workspace)
    try:
        world.server.files = Unremovable(workspace)
        world.memory.close()
        status, _, body = world.upload(MARKDOWN, "plan.md")
        assert (status, body["error"]) == (503, "memory_unavailable")
    finally:
        world.server.stop()


def test_each_refusals_sentence_is_formed_from_the_limits():
    # Read with limits of another size, in a process of its own.
    told = subprocess.run([sys.executable, "-c", (
        "import json\n"
        "import theophilus.file_types as limits\n"
        "limits.NAME_LENGTH, limits.MOST_BYTES = 99, 3 * limits.MIB\n"
        "limits.PICTURE_BYTES, limits.PICTURE_SIDE = 2 * limits.MIB, 12345\n"
        "from theophilus.adapters.inbound import api_server\n"
        "print(json.dumps([api_server.FILE_REFUSED,\n"
        "                  api_server.FILE_BODY_REFUSED]))")],
        capture_output=True, text=True, check=True,
        env={**os.environ, "PYTHONPATH": str(SOURCE)})
    files, bodies = json.loads(told.stdout)
    sentences = {kind: message for kind, (_, message) in files.items()}
    assert "1 to 99 characters" in sentences["bad_name"]
    assert "at most 3 MiB, and a picture at most 2 MiB" in \
        sentences["too_large"]
    assert "12,345 pixels wide and 12,345 high" in sentences["too_many_pixels"]
    # A body refused by its length is told the same.
    assert bodies["too_large"] == ["too_large", sentences["too_large"]]


def test_each_refusal_has_its_status_and_a_message_of_its_own():
    assert {kind: status for kind, (status, _) in FILE_REFUSED.items()} == {
        "bad_name": 400, "too_large": 413, "unsupported_type": 415,
        "unreadable": 422, "too_many_pixels": 422}


# Serving a file.


def test_a_sent_picture_is_served_as_it_is_under_the_sandbox(world):
    data = photo("small.png")
    made = world.uploaded(data, "pier.png")
    status, headers, body = world.fetch(made["id"])
    assert (status, body) == (200, data)
    assert headers["Content-Type"] == "image/png"
    assert headers["Content-Length"] == str(len(data))
    assert headers["Content-Security-Policy"] == PHOTO_POLICY
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["Cross-Origin-Resource-Policy"] == "same-origin"
    assert headers["Referrer-Policy"] == "no-referrer"
    assert headers["Cache-Control"] == "private, max-age=31536000, immutable"
    assert headers["Content-Disposition"] == "inline; filename*=UTF-8''pier.png"
    assert "ETag" not in headers
    assert len(headers.get_all("X-Content-Type-Options")) == 1


def test_a_pdf_is_served_as_itself_framed_by_nothing_and_unsandboxed(
        world):
    made = world.uploaded(PDF, "fares.pdf")
    status, headers, body = world.fetch(made["id"])
    assert (status, body, headers["Content-Type"]) == \
        (200, PDF, "application/pdf")
    assert headers.get_all("Content-Security-Policy") == \
        ["frame-ancestors 'none'"]
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["Cross-Origin-Resource-Policy"] == "same-origin"


@pytest.mark.parametrize("data, name", [(MARKDOWN, "plan.md"),
                                        (CSV, "days.csv"),
                                        (b"<script>alert(1)</script>",
                                         "page.html")])
def test_every_text_is_served_as_plain_text_under_the_sandbox(world, data,
                                                              name):
    made = world.uploaded(data, name)
    status, headers, body = world.fetch(made["id"])
    assert (status, body) == (200, data)
    assert headers["Content-Type"] == "text/plain; charset=utf-8"
    assert headers["Content-Security-Policy"] == PHOTO_POLICY


def test_the_name_goes_in_its_percent_encoding_by_rfc_5987(world):
    made = world.uploaded(MARKDOWN, "Café (1) — l'été*!.md")
    headers = world.fetch(made["id"])[1]
    assert headers["Content-Disposition"] == (
        "inline; filename*=UTF-8''Caf%C3%A9%20%281%29%20%E2%80%94%20l%27"
        "%C3%A9t%C3%A9%2A!.md")


def presented(world, data=b"# Plan\n", name="plan.md"):
    """A file the agent wrote under outputs/, recorded as a presented
    attachment of its turn, as slice D's tool will record one."""
    (world.workspace / "outputs").mkdir(exist_ok=True)
    (world.workspace / "outputs" / name).write_bytes(data)
    return world.memory.record_attachment(Attachment(
        "fedcba9876543210", "presented", f"outputs/{name}", name,
        "text/markdown", len(data), AT, turn="m-1"))


def test_a_presented_file_is_revalidated_by_its_size_and_time(world):
    held = presented(world)
    os.utime(world.workspace / held.path, ns=(1, 1_765_500_000_123_456_789))
    status, headers, body = world.fetch(held.id)
    tag = '"7-1765500000123456789"'
    assert (status, body) == (200, b"# Plan\n")
    assert (headers["Cache-Control"], headers["ETag"]) == \
        ("private, no-cache", tag)
    status, headers, body = world.fetch(held.id, {"If-None-Match": tag})
    assert (status, body) == (304, b"")
    assert (headers["ETag"], headers["Cache-Control"]) == \
        (tag, "private, no-cache")
    assert headers["Content-Disposition"] == \
        "inline; filename*=UTF-8''plan.md"
    assert "Content-Length" not in headers
    # The agent changes it: it is given again, by a tag of its own.
    (world.workspace / held.path).write_bytes(b"# Plan, longer\n")
    status, headers, body = world.fetch(held.id, {"If-None-Match": tag})
    assert (status, body) == (200, b"# Plan, longer\n")
    assert headers["ETag"].startswith('"15-')


def test_a_file_is_served_as_its_bytes_lie_now_and_whole(world):
    held = presented(world, b"x" * (3 * 1024 * 1024 + 5), "long.md")
    status, headers, body = world.fetch(held.id)
    assert (status, len(body)) == (200, 3 * 1024 * 1024 + 5)
    assert headers["Content-Length"] == str(len(body))


@pytest.mark.parametrize("ident", ["0123456789abcdef", "0123456789ABCDEF",
                                   "0123456789abcde", "plan.md", "%2e%2e",
                                   ""])
def test_no_such_file_is_404(world, ident):
    world.uploaded(MARKDOWN, "plan.md")
    status, headers, body = world.fetch(ident)
    assert status == 404
    assert b'"not_found"' in body


def test_a_file_whose_bytes_are_gone_is_410(world, tmp_path):
    gone = world.uploaded(MARKDOWN, "plan.md")
    os.unlink(world.workspace / world.memory.attachment(gone["id"]).path)
    linked = world.uploaded(MARKDOWN, "plan.md")
    path = world.workspace / world.memory.attachment(linked["id"]).path
    (tmp_path / "secret.md").write_text("the key")
    os.unlink(path)
    path.symlink_to(tmp_path / "secret.md")
    held = presented(world)
    os.rename(world.workspace / "outputs", tmp_path / "moved")
    for ident in (gone["id"], linked["id"], held.id):
        status, _, body = world.fetch(ident)
        assert (status, b'"gone"' in body) == (410, True), ident


def test_a_file_is_got_and_by_get_alone(world):
    made = world.uploaded(MARKDOWN, "plan.md")
    for method in ("HEAD", "POST", "PUT", "DELETE"):
        status, headers, body = world.request(method, f"/api/files/{made['id']}")
        assert (status, headers["Allow"]) == (405, "GET"), method
    status, headers, _ = world.request("GET", "/api/files")
    assert (status, headers["Allow"]) == (405, "POST")


def test_a_server_that_keeps_no_files_has_no_file_routes():
    server = ApiServer(chat=lambda *args, **kwargs: None,
                       naming=lambda parties: None, names=lambda: None,
                       default_agent_name="Theo", open_session=lambda: None,
                       read_messages=lambda n, before=None: (), port=0,
                       **parts())
    server.start()
    try:
        for method, path in (("POST", "/api/files"),
                             ("GET", "/api/files/0123456789abcdef")):
            connection = http.client.HTTPConnection(*server.address,
                                                    timeout=10)
            connection.request(method, path, body=b"x" if method == "POST"
                               else None, headers={"X-File-Name": "a.txt"})
            response = connection.getresponse()
            assert (response.status, b'"not_found"' in response.read()) == \
                (404, True)
            connection.close()
    finally:
        server.stop()


# The log.


def test_the_log_keeps_the_routes_and_each_file_received_never_its_name(
        world):
    name = "Secret Plan Kestrel.md"
    made = world.uploaded(MARKDOWN, name)
    world.fetch(made["id"])
    world.upload(b"\x00", "Secret Other Kestrel.txt")
    assert requests_logged(world.log, 3) == [
        "POST /api/files 201", "GET /api/files/<id> 200",
        "POST /api/files 415"]
    [received] = world.log.named("api_server", "file_received")
    assert received.fields == {"media_type": "text/markdown",
                               "bytes": len(MARKDOWN)}
    picture = world.uploaded(photo("small.png"), "pier.png")
    assert world.log.named("api_server", "file_received")[-1].fields == {
        "media_type": "image/png", "bytes": len(photo("small.png")),
        "width": 9, "height": 11}
    for entry in world.log.entries:
        said = repr(entry)
        assert "Kestrel" not in said and made["id"] not in said and \
            picture["id"] not in said
    assert world.log.refused == []


# A message's files.


def sent(world, body):
    status, headers, data = world.request("POST", "/api/messages", body)
    if status != 200:
        return status, data
    return status, events(data)


def test_a_message_with_two_files_is_recorded_and_submitted_with_them(
        world):
    pier = world.uploaded(photo("small.jpg"), "pier.jpg")
    plan = world.uploaded(MARKDOWN, "plan.md")
    status, streamed = sent(world, {"id": "m-1", "text": "Look at these.",
                                    "files": [plan["id"], pier["id"]]})
    assert status == 200 and streamed[-1][0] == "reply"
    [message, reply] = world.memory.messages
    assert [attachment.id for attachment in message.attachments] == \
        [plan["id"], pier["id"]]
    assert reply.attachments == ()
    [submission] = world.provider.submissions
    assert [(each.path, each.name, each.media_type, each.bytes)
            for each in submission.attachments] == [
        (f"uploads/2026-12-12/{plan['id']}.md", "plan.md", "text/markdown",
         len(MARKDOWN)),
        (f"uploads/2026-12-12/{pier['id']}.jpg", "pier.jpg", "image/jpeg",
         len(photo("small.jpg")))]
    assert submission.text == "Look at these."
    read = world.request("GET", "/api/messages")[2]["messages"]
    assert [(each["sender"], each["files"]) for each in read] == [
        ("agent", []), ("user", [plan, pier])]


@pytest.mark.parametrize("text", ["", "   \n\t"], ids=["empty", "white"])
def test_a_message_of_a_file_and_no_words_is_kept_as_the_empty_text(
        world, text):
    plan = world.uploaded(MARKDOWN, "plan.md")
    status, streamed = sent(world, {"id": "m-1", "text": text,
                                    "files": [plan["id"]]})
    assert status == 200 and streamed[-1][0] == "reply"
    assert world.memory.messages[0].text == ""
    assert world.provider.submissions[0].text == ""
    read = world.request("GET", "/api/messages")[2]["messages"]
    assert (read[-1]["text"], read[-1]["files"]) == ("", [plan])


def test_white_space_with_no_file_is_still_refused(world):
    assert sent(world, {"id": "m-1", "text": "  "})[1]["error"] == \
        "message_refused"


@pytest.mark.parametrize("named", ["0123456789abcdef", "x" * 201, "a\x00b",
                                   "\ud800"],
                         ids=["no such file", "an id too long", "a nul",
                              "half a pair"])
def test_a_file_no_attachment_is_is_400_unknown_file_and_nothing_is_sent(
        world, named):
    status, body = sent(world, {"id": "m-1", "text": "Here.",
                                "files": [named]})
    assert (status, body["error"]) == (400, "unknown_file")
    assert "memory" not in body["message"]
    assert world.memory.messages == [] and world.provider.submissions == []


def test_a_file_another_message_holds_is_unknown_to_a_second(world):
    plan = world.uploaded(MARKDOWN, "plan.md")
    assert sent(world, {"id": "m-1", "text": "Here.",
                        "files": [plan["id"]]})[0] == 200
    status, body = sent(world, {"id": "m-2", "text": "Again.",
                                "files": [plan["id"]]})
    assert (status, body["error"]) == (400, "unknown_file")
    assert len(world.memory.messages) == 2
    # Nor may the agent's own file be named by her.
    held = presented(world)
    status, body = sent(world, {"id": "m-3", "text": "Yours.",
                                "files": [held.id]})
    assert (status, body["error"]) == (400, "unknown_file")


def test_the_same_message_sent_again_after_its_reply_is_already_sent(world):
    plan = world.uploaded(MARKDOWN, "plan.md")
    body = {"id": "m-1", "text": "Here.", "files": [plan["id"]]}
    assert sent(world, body)[0] == 200
    status, streamed = sent(world, body)
    assert (status, streamed[-1]) == (200, ("error", {
        "error": "already_sent",
        "message": "This message was sent before, and is not sent again."}))
    assert len(world.provider.submissions) == 1


def test_a_message_sent_again_after_its_provider_failed_is_answered(
        workspace):
    world = Files(workspace, replies=(Unavailable("down"), REPLY))
    try:
        plan = world.uploaded(MARKDOWN, "plan.md")
        body = {"id": "m-1", "text": "Here.", "files": [plan["id"]]}
        assert sent(world, body)[1][-1][1]["error"] == \
            "provider_unavailable"
        status, streamed = sent(world, body)
        assert (status, streamed[-1][0]) == (200, "reply")
        first, second = world.provider.submissions
        assert first.attachments == second.attachments and \
            len(first.attachments) == 1
        assert [message.sender for message in world.memory.messages] == \
            ["user", "agent"]
    finally:
        world.server.stop()


def test_a_message_sent_again_with_other_files_holds_its_id(world):
    plan = world.uploaded(MARKDOWN, "plan.md")
    other = world.uploaded(MARKDOWN, "other.md")
    assert sent(world, {"id": "m-1", "text": "Here.",
                        "files": [plan["id"]]})[0] == 200
    status, streamed = sent(world, {"id": "m-1", "text": "Here.",
                                    "files": [other["id"]]})
    assert streamed[-1][1]["error"] == "id_taken"


def test_a_busy_turn_is_refused_before_a_file_is_looked_for(world):
    assert world.server.turn.acquire(blocking=False)
    try:
        status, body = sent(world, {"id": "m-1", "text": "Here.",
                                    "files": ["0123456789abcdef"]})
        assert (status, body["error"]) == (409, "busy")
    finally:
        world.server.turn.release()


def test_unknown_file_is_an_error_event_once_the_stream_has_begun(
        workspace):
    def chat(text, conversation_id, files=(), *, on_text, recorded, stop):
        # Long enough for the stream to begin with a keep-alive.
        time.sleep(0.3)
        raise AttachmentRefused("the memory's own words, with an ID")
    world = Files(workspace, chat=chat, keep_alive=0.05)
    try:
        status, streamed = sent(world, {"id": "m-1", "text": "Here.",
                                        "files": ["0123456789abcdef"]})
        assert status == 200
        assert streamed[-1][0] == "error"
        assert streamed[-1][1]["error"] == "unknown_file"
        assert "ID" not in streamed[-1][1]["message"]
    finally:
        world.server.stop()


def test_files_are_passed_to_the_chat_turn_only_when_a_message_names_any(
        workspace):
    calls = []

    def chat(text, conversation_id, *, on_text, recorded, stop):
        # A Chat turn of before files, as a drive's server has one.
        calls.append((text, conversation_id))
        return REPLY
    world = Files(workspace, chat=chat)
    try:
        assert sent(world, {"id": "m-1", "text": "Here."})[0] == 200
        assert calls == [("Here.", "m-1")]
    finally:
        world.server.stop()


def test_an_earlier_page_carries_each_messages_files(world):
    plan = world.uploaded(MARKDOWN, "plan.md")
    assert sent(world, {"id": "m-1", "text": "Here.",
                        "files": [plan["id"]]})[0] == 200
    world.memory.begin_consolidation(world.memory.open_session())
    earlier = world.request("GET", "/api/messages")[2]["earlier"]["messages"]
    assert [(each["sender"], each["files"]) for each in earlier] == [
        ("agent", []), ("user", [plan])]
