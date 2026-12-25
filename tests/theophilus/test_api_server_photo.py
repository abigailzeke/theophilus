"""The agent's photo over real HTTP: the three routes, the version that the
names carry, and every refusal, with the real AgentPhoto behind a
recording proxy and a log that fails the test on any entry the Log port
refuses.

What matters most, and where it is proved here: a request sent by hand
with any bytes at all is refused or kept by the server's own check alone,
whatever it names or states, and nothing refused is written; what is
served can never be run by a browser as a page or a script; and a photo
set by one device is the photo another reads, at once, by its version."""

import http.client
import json
import os
from pathlib import Path

import pytest

from api_server_support import parts
from fakes import FakeMemory
from log_support import fake_log, requests_logged  # noqa: F401
from test_agent_photo import HTML, SVG, padded, photo
from theophilus.adapters.inbound.api_server import (
    PHOTO_POLICY,
    ApiServer,
)
from theophilus.agent_photo import FILE_NAME, LIMIT, AgentPhoto, version_of
from theophilus.recording import Recorder

PHOTOS = Path(__file__).resolve().parent / "photos"


class World:
    """An API server with the agent's photo kept in a folder of its own,
    behind the recording proxy that the composition root puts before it."""

    def __init__(self, folder, log=None, names=None):
        self.folder = folder
        self.kept = AgentPhoto(folder)
        self.log = log
        given = self.kept if log is None else \
            Recorder(log).proxy(self.kept, "api_server", "agent_photo")
        memory = FakeMemory()
        self.server = ApiServer(
            chat=lambda *args, **kwargs: None, naming=lambda parties: None,
            names=lambda: names, default_agent_name="Theo",
            open_session=memory.open_session,
            read_messages=memory.read_messages, port=0,
            **parts(agent_photo=given,
                    **({} if log is None else {"log": log})))
        self.server.start()

    def request(self, method, path, body=None, headers=None):
        """Sends a request, and gives its status, its headers and its body
        as bytes."""
        connection = http.client.HTTPConnection(*self.server.address,
                                                timeout=10)
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        data = response.read()
        connection.close()
        return response.status, response.headers, data

    def put(self, data, headers=None):
        status, headers, body = self.request("PUT", "/api/agent-photo",
                                             data, headers)
        return status, json.loads(body)

    def names(self):
        status, _, body = self.request("GET", "/api/names")
        assert status == 200
        return json.loads(body)


@pytest.fixture
def world(tmp_path, fake_log):
    made = World(tmp_path, fake_log)
    yield made
    made.server.stop()


def kept_files(world):
    return sorted(name for name in os.listdir(world.folder))


# Set, read and removed.


def test_a_photo_set_is_kept_and_its_version_is_in_the_names(world):
    assert world.names() == {"confirmed": False, "agent": "Theo",
                             "user": None, "photo": None,
                             "paced_bubbles": False}
    data = photo("small.jpg")
    assert world.put(data) == (200, {"photo": version_of(data)})
    assert world.names()["photo"] == version_of(data)
    assert (world.folder / FILE_NAME).read_bytes() == data


def test_the_photo_is_given_with_the_type_its_bytes_say(world):
    for name, kind in (("small.jpg", "image/jpeg"), ("small.png",
                                                     "image/png"),
                       ("small-lossy.webp", "image/webp")):
        data = photo(name)
        world.put(data)
        status, headers, body = world.request("GET", "/api/agent-photo")
        assert (status, headers["Content-Type"], body) == (200, kind, data)
        assert headers["Content-Length"] == str(len(data))


def test_a_request_and_its_reply_for_the_report(world):
    data = photo("small.jpg")
    status, reply = world.put(data, {"Content-Type": "image/jpeg"})
    assert (status, reply) == (200, {"photo": version_of(data)})
    status, headers, body = world.request(
        "GET", f"/api/agent-photo?v={version_of(data)}")
    assert status == 200 and body == data
    assert dict(headers) == {
        "Server": "Theophilus ", "Date": headers["Date"],
        "Content-Type": "image/jpeg",
        "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "default-src 'none'; sandbox; frame-ancestors 'none'",
        "Cross-Origin-Resource-Policy": "same-origin",
        "Referrer-Policy": "no-referrer",
        "ETag": f'"{version_of(data)}"',
        "Cache-Control": "private, max-age=31536000, immutable",
        "Content-Length": str(len(data))}
    status, _, body = world.request("DELETE", "/api/agent-photo")
    assert (status, json.loads(body)) == (200, {"photo": None,
                                                "removed": True})


def test_removing_leaves_no_photo_and_says_whether_there_was_one(world):
    world.put(photo("small.jpg"))
    status, _, body = world.request("DELETE", "/api/agent-photo")
    assert (status, json.loads(body)) == (200, {"photo": None,
                                                "removed": True})
    assert world.names()["photo"] is None
    assert kept_files(world) == []
    status, _, body = world.request("GET", "/api/agent-photo")
    assert (status, json.loads(body)["error"]) == (404, "no_photo")
    status, _, body = world.request("DELETE", "/api/agent-photo")
    assert (status, json.loads(body)) == (200, {"photo": None,
                                                "removed": False})


def test_head_gives_the_headers_alone(world):
    data = photo("small.png")
    world.put(data)
    status, headers, body = world.request("HEAD", "/api/agent-photo")
    assert (status, headers["Content-Type"], body) == (200, "image/png", b"")
    assert headers["Content-Length"] == str(len(data))


# A photo set on one device is the photo seen on another, at once.


def test_a_photo_changed_by_one_device_is_the_one_another_reads_at_once(
        world):
    first, second = photo("small.jpg"), photo("small-lossy.webp")
    world.put(first)
    other_device = world.names()["photo"]
    assert other_device == version_of(first)
    world.put(second)
    # The other device's next reading of the names has the new version;
    # and even the old version's URL gives the new photo, never kept.
    assert world.names()["photo"] == version_of(second) != other_device
    status, headers, body = world.request(
        "GET", f"/api/agent-photo?v={other_device}")
    assert (status, body) == (200, second)
    assert headers["Cache-Control"] == "no-cache"
    status, headers, body = world.request(
        "GET", f"/api/agent-photo?v={version_of(second)}")
    assert (status, body) == (200, second)
    assert headers["Cache-Control"] == \
        "private, max-age=31536000, immutable"


def test_an_unchanged_photo_is_not_sent_again(world):
    data = photo("small.jpg")
    world.put(data)
    tag = f'"{version_of(data)}"'
    for held in (tag, f"W/{tag}", f'"other", {tag}', "*"):
        status, headers, body = world.request(
            "GET", "/api/agent-photo", headers={"If-None-Match": held})
        assert (status, body, headers["ETag"]) == (304, b"", tag), held
    world.put(photo("small.png"))
    status, _, body = world.request("GET", "/api/agent-photo",
                                    headers={"If-None-Match": tag})
    assert (status, body) == (200, photo("small.png"))


def test_a_query_that_is_not_the_version_is_not_kept_for_long(world):
    world.put(photo("small.jpg"))
    for query in ("", "?v=", "?v=0", "?w=1", "?v=a&v=b"):
        _, headers, _ = world.request("GET", f"/api/agent-photo{query}")
        assert headers["Cache-Control"] == "no-cache", query


# A request sent by hand, with any bytes at all.


@pytest.mark.parametrize("data, status, kind", [
    (SVG, 415, "not_a_photo"),
    (HTML, 415, "not_a_photo"),
    (b"", 415, "not_a_photo"),
    (b"GIF89a\x09\x00\x0b\x00\x80\x00\x00", 415, "not_a_photo"),
    (b"\xff\xd8\xff\xe0" + HTML, 400, "photo_unreadable"),
    (b"\xff\xd8\xff" + SVG, 400, "photo_unreadable"),
    ("cut", 400, "photo_unreadable"),
    ("after", 400, "photo_unreadable"),
    ("wide", 400, "too_many_pixels"),
    ("high", 400, "too_many_pixels"),
], ids=["svg", "html", "empty", "gif", "jpeg then html", "jpeg then svg",
        "cut short", "html after the end", "4097 wide", "4097 high"])
def test_anything_but_a_small_picture_is_refused_and_nothing_written(
        world, data, status, kind):
    data = {"cut": photo("small.png")[:-5],
            "after": photo("small.jpg") + HTML,
            "wide": photo("wide-4097.webp"),
            "high": photo("high-4097.png")}.get(data, data)
    for given in ({}, {"Content-Type": "image/jpeg"},
                  {"Content-Type": "image/png",
                   "Content-Disposition": 'inline; filename="photo.png"'}):
        got, body = world.put(data, given)
        assert (got, body["error"]) == (status, kind)
        assert "/" not in body["message"]
        assert kept_files(world) == []
    assert world.names()["photo"] is None


def test_a_refusal_leaves_the_photo_before_it(world):
    before = photo("small.jpg")
    world.put(before)
    assert world.put(SVG)[0] == 415
    assert world.put(photo("wide-4097.jpg"))[0] == 400
    assert world.names()["photo"] == version_of(before)
    assert (world.folder / FILE_NAME).read_bytes() == before


def test_a_stated_type_or_a_name_is_never_read(world):
    # A PNG stated as a JPEG, named photo.jpg: kept and served as a PNG.
    data = photo("small.png")
    status, _ = world.put(data, {
        "Content-Type": "image/jpeg",
        "Content-Disposition": 'attachment; filename="photo.jpg"',
        "X-File-Name": "photo.jpg"})
    assert status == 200
    _, headers, body = world.request("GET", "/api/agent-photo")
    assert (headers["Content-Type"], body) == ("image/png", data)
    # An SVG stated as a PNG, or as an SVG, refused all the same.
    for stated in ("image/png", "image/svg+xml", "text/html"):
        assert world.put(SVG, {"Content-Type": stated})[0] == 415


def over_a_megabyte(world):
    """A PUT of a megabyte and a byte, a JPEG padded with comments: its
    headers are sent, and its answer read before its body, which the
    server refuses unread and so never takes."""
    data = padded(photo("small.jpg"), LIMIT + 1)
    assert len(data) == LIMIT + 1
    connection = http.client.HTTPConnection(*world.server.address,
                                            timeout=10)
    connection.putrequest("PUT", "/api/agent-photo")
    connection.putheader("Content-Length", str(len(data)))
    connection.endheaders()
    response = connection.getresponse()
    answer = response.status, json.loads(response.read())["error"]
    connection.close()
    return answer


def test_a_megabyte_is_kept_and_a_megabyte_and_a_byte_refused_unread(world):
    whole = padded(photo("small.jpg"), LIMIT)
    assert world.put(whole)[0] == 200
    assert over_a_megabyte(world) == (413, "too_large")
    assert (world.folder / FILE_NAME).read_bytes() == whole


def test_a_megabyte_and_a_byte_writes_nothing(world):
    assert over_a_megabyte(world) == (413, "too_large")
    assert kept_files(world) == []


def test_a_body_with_no_length_or_a_short_one_is_refused(world):
    connection = http.client.HTTPConnection(*world.server.address,
                                            timeout=10)
    connection.putrequest("PUT", "/api/agent-photo")
    connection.putheader("Transfer-Encoding", "chunked")
    connection.endheaders()
    connection.send(b"0\r\n\r\n")
    response = connection.getresponse()
    assert (response.status, json.loads(response.read())["error"]) == \
        (411, "length_required")
    connection.close()
    connection = http.client.HTTPConnection(*world.server.address,
                                            timeout=10)
    connection.putrequest("PUT", "/api/agent-photo")
    connection.putheader("Content-Length", "500")
    connection.endheaders()
    connection.send(photo("small.png")[:100])
    connection.sock.shutdown(1)
    response = connection.getresponse()
    assert response.status == 400
    connection.close()
    assert kept_files(world) == []


def test_another_method_is_405(world):
    for method in ("POST", "PATCH"):
        status, headers, _ = world.request(method, "/api/agent-photo",
                                           b"{}")
        assert status == 405
        assert headers["Allow"] == "GET, HEAD, PUT, DELETE"


def test_a_write_from_another_origin_is_refused(world):
    status, _ = world.put(photo("small.jpg"),
                          {"Origin": "https://pages.example"})
    assert status == 403
    status, _, _ = world.request("DELETE", "/api/agent-photo",
                                 headers={"Origin": "https://pages.example"})
    assert status == 403
    assert kept_files(world) == []


# What is served can never be run by a browser as a page or a script.


@pytest.mark.parametrize("name", ["small.jpg", "small.png",
                                  "small-alpha.webp"])
def test_the_photo_is_served_so_that_nothing_in_it_runs(world, name):
    data = photo(name)
    world.put(data)
    _, headers, _ = world.request("GET", "/api/agent-photo")
    assert headers["Content-Type"] in ("image/jpeg", "image/png",
                                       "image/webp")
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["Content-Security-Policy"] == PHOTO_POLICY == \
        "default-src 'none'; sandbox; frame-ancestors 'none'"
    assert headers["Cross-Origin-Resource-Policy"] == "same-origin"


def test_a_jpeg_holding_a_page_in_a_comment_is_served_as_a_jpeg_alone(world):
    data = photo("small.jpg")
    page = b"<html><script>alert(document.cookie)</script></html>"
    comment = b"\xff\xfe" + (len(page) + 2).to_bytes(2, "big") + page
    world.put(data[:2] + comment + data[2:])
    _, headers, _ = world.request("GET", "/api/agent-photo")
    assert (headers["Content-Type"], headers["X-Content-Type-Options"],
            headers["Content-Security-Policy"]) == \
        ("image/jpeg", "nosniff", "default-src 'none'; sandbox; frame-ancestors 'none'")


@pytest.mark.parametrize("put", [HTML, SVG, b"#!/bin/sh\necho hi\n"])
def test_a_file_put_in_the_photos_place_by_hand_is_never_served(world, put):
    world.put(photo("small.jpg"))
    (world.folder / FILE_NAME).write_bytes(put)
    status, headers, body = world.request("GET", "/api/agent-photo")
    assert (status, json.loads(body)["error"]) == (404, "no_photo")
    assert headers["Content-Type"] == "application/json"
    assert world.names()["photo"] is None


def test_a_link_put_in_the_photos_place_is_never_followed(world, tmp_path):
    outside = tmp_path.parent / f"{tmp_path.name}-outside.png"
    outside.write_bytes(photo("small.png"))
    (world.folder / FILE_NAME).symlink_to(outside)
    status, _, _ = world.request("GET", "/api/agent-photo")
    assert status == 404
    outside.unlink()


# The log keeps that a photo was set or removed, with its size and type,
# and never its bytes.


def test_the_log_keeps_a_photo_set_and_removed_and_never_its_bytes(
        world, fake_log):
    data = photo("small.jpg")
    world.put(data)
    world.put(SVG)
    world.request("DELETE", "/api/agent-photo")
    requests_logged(fake_log, 3)
    saved = fake_log.named("agent_photo", "agent_photo.save")
    assert [(entry.level, entry.outcome, dict(entry.fields))
            for entry in saved] == [
        ("info", "ok", {"caller": "api_server", "bytes": len(data),
                        "image_type": "image/jpeg", "width": 9,
                        "height": 11}),
        ("warning", "PhotoRefused", {"caller": "api_server",
                                     "bytes": len(SVG),
                                     "reason": "not_a_photo"})]
    [removed] = fake_log.named("agent_photo", "agent_photo.remove")
    assert dict(removed.fields) == {"caller": "api_server", "removed": True}
    assert requests_logged(fake_log, 3)[:3] == [
        "PUT /api/agent-photo 200", "PUT /api/agent-photo 415",
        "DELETE /api/agent-photo 200"]
    for entry in fake_log.entries:
        for value in entry.fields.values():
            assert not (isinstance(value, str) and
                        (version_of(data) in value or "<svg" in value))


def test_a_read_of_the_photo_is_kept_at_debug(world, fake_log):
    data = photo("small.png")
    world.put(data)
    world.request("GET", "/api/agent-photo")
    reads = fake_log.named("agent_photo", "agent_photo.read")
    assert [(entry.level, dict(entry.fields)) for entry in reads] == [
        ("debug", {"caller": "api_server", "present": True,
                   "bytes": len(data), "image_type": "image/png",
                   "width": 9, "height": 11})]


def test_a_photo_that_cannot_be_read_leaves_the_names_as_they_are(tmp_path):
    world = World(tmp_path)
    try:
        world.kept.path.mkdir()
        os.chmod(world.folder, 0o300)
        try:
            assert world.names() == {"confirmed": False, "agent": "Theo",
                                     "user": None, "photo": None,
                                     "paced_bubbles": False}
        finally:
            os.chmod(world.folder, 0o700)
    finally:
        world.server.stop()
