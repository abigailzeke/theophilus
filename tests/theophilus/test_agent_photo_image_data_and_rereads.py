"""The agent's photo: a PNG's image data inflated and counted, an
animated PNG refused; the photo read and checked again only when its file
has changed, with a log entry only then, and its version on the reading of
the waiting requests that the App makes every three seconds; a thing in
the photo's place that is not a readable file is no photo wherever it is
read, and the log says why; a save removes what a save cut off left; and
the photo's policy forbids framing.

photos/interlaced.png is an interlaced PNG of 9 by 11 made here, its seven
passes laid out by enumerating each pixel, which macOS decodes whole."""

import http.client
import json
import os
import random
import struct
import sys
import threading
import time
import zlib
from datetime import datetime
from pathlib import Path

import pytest

from api_server_support import parts
from fakes import FakeLog, FakeMemory
from log_support import fake_log  # noqa: F401
from test_agent_photo import HTML, photo
from theophilus.adapters.inbound.api_server import PHOTO_POLICY, ApiServer
from theophilus.agent_photo import (
    CANNOT_READ,
    FILE_NAME,
    LINK,
    NOT_A_FILE,
    NOT_A_PHOTO,
    PNG,
    TOO_LARGE,
    UNREADABLE,
    AgentPhoto,
    Picture,
    PhotoRefused,
    picture_of,
    version_of,
)
from theophilus.guardrails import Guardrails
from theophilus.recording import Recorder
from theophilus.user_settings import UserSettings

PASSES = ((0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4),
          (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2))


def chunk(kind, body):
    return struct.pack(">I", len(body)) + kind + body + \
        struct.pack(">I", zlib.crc32(kind + body))


def png(width, height, data, *, depth=8, colour=0, interlace=0,
        before=b"", palette=False):
    """A PNG of width by height whose IDAT is data, compressed by the
    caller."""
    header = struct.pack(">IIBBBBB", width, height, depth, colour, 0, 0,
                         interlace)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + before + \
        (chunk(b"PLTE", b"\x1d\x3d\x30" * 16) if palette else b"") + \
        chunk(b"IDAT", data) + chunk(b"IEND", b"")


def interlaced_rows(width, height):
    """The filtered rows of an interlaced grey picture of 8 bits, laid out
    pass by pass, each pixel put in the pass its column and row belong
    to: a pass with no pixel has no row."""
    data = b""
    for left, top, across, down in PASSES:
        columns = list(range(left, width, across))
        if not columns:
            continue
        for row in range(top, height, down):
            data += b"\0" + bytes((x * 23 + row * 41) % 256 for x in columns)
    return data


# A PNG's image data.


def test_a_real_interlaced_png_is_taken():
    assert picture_of(photo("interlaced.png")) == Picture(PNG, 9, 11)


@pytest.mark.parametrize("size", [(1, 1), (2, 1), (3, 2), (8, 8), (9, 11),
                                  (17, 5), (1, 9)])
def test_an_interlaced_png_is_taken_with_its_passes_and_refused_a_byte_off(
        size):
    width, height = size
    rows = interlaced_rows(width, height)
    assert picture_of(png(width, height, zlib.compress(rows),
                          interlace=1)) == Picture(PNG, width, height)
    for wrong in (rows[:-1], rows + b"\0"):
        with pytest.raises(PhotoRefused) as caught:
            picture_of(png(width, height, zlib.compress(wrong), interlace=1))
        assert caught.value.reason == UNREADABLE


@pytest.mark.parametrize("depth, colour, palette, row", [
    (1, 0, False, 2), (2, 0, False, 3), (4, 0, False, 5), (16, 0, False, 18),
    (8, 2, False, 27), (16, 2, False, 54), (1, 3, True, 2), (4, 3, True, 5),
    (8, 3, True, 9), (8, 4, False, 18), (16, 6, False, 72)])
def test_each_depth_and_colour_inflates_to_its_own_rows(depth, colour,
                                                        palette, row):
    # Nine pixels a row, eleven rows: a filter's byte and the row's bits,
    # rounded up to a byte.
    rows = (b"\0" + b"\x11" * row)
    taken = png(9, 11, zlib.compress(rows * 11), depth=depth, colour=colour,
                palette=palette)
    assert picture_of(taken) == Picture(PNG, 9, 11)
    short = png(9, 11, zlib.compress(rows * 10), depth=depth, colour=colour,
                palette=palette)
    with pytest.raises(PhotoRefused):
        picture_of(short)


def test_image_data_split_across_several_idats_is_one_stream():
    stream = zlib.compress(b"\0\x80\x80" * 2)
    header = struct.pack(">IIBBBBB", 2, 2, 8, 0, 0, 0, 0)
    split = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + \
        b"".join(chunk(b"IDAT", stream[at:at + 3])
                 for at in range(0, len(stream), 3)) + chunk(b"IEND", b"")
    assert picture_of(split) == Picture(PNG, 2, 2)


@pytest.mark.parametrize("data", [
    zlib.compress(b"\0\x80\x80" * 2)[:-4],
    zlib.compress(b"\0\x80\x80" * 2) + zlib.compress(b""),
    zlib.compress(b"\0\x80\x80" * 2, wbits=-15),
    b""], ids=["no checksum", "a second stream", "raw deflate", "empty"])
def test_image_data_that_is_not_exactly_one_zlib_stream_is_refused(data):
    with pytest.raises(PhotoRefused) as caught:
        picture_of(png(2, 2, data))
    assert caught.value.reason == UNREADABLE


def test_a_bomb_is_refused_once_it_passes_the_header_and_never_held():
    # Under a megabyte of compressed zeros, made a mebibyte at a time,
    # inflates to 200 MiB; the header of the largest picture taken, 4,096
    # by 4,096 of 16-bit RGBA, allows 134,221,824 bytes.
    packer = zlib.compressobj(9)
    zeros = b"\0" * (1024 * 1024)
    bomb = b"".join(packer.compress(zeros) for _ in range(200)) + \
        packer.flush()
    assert len(bomb) < 1024 * 1024
    began = time.monotonic()
    with pytest.raises(PhotoRefused) as caught:
        picture_of(png(4096, 4096, bomb, depth=16, colour=6))
    assert caught.value.reason == UNREADABLE
    assert time.monotonic() - began < 5
    began = time.monotonic()
    with pytest.raises(PhotoRefused):
        picture_of(png(2, 2, bomb))
    assert time.monotonic() - began < 0.5


class Counting:
    """zlib, with every inflater counting what it gives, the most it gives
    at once, and the most it is handed at once."""

    def __init__(self):
        self.given = 0
        self.most = 0
        self.fed = 0
        self.crc32 = zlib.crc32
        self.error = zlib.error

    def decompressobj(self, *args):
        inner = zlib.decompressobj(*args)
        counting = self

        class Inflater:
            def decompress(self, data, most=0):
                counting.fed = max(counting.fed, len(data))
                out = inner.decompress(data, most)
                counting.given += len(out)
                counting.most = max(counting.most, len(out))
                return out

            def __getattr__(self, name):
                return getattr(inner, name)
        return Inflater()


@pytest.mark.parametrize("width, height, depth, colour, allowed", [
    (2, 2, 8, 0, 6), (4096, 4096, 16, 6, 134221824)])
def test_inflating_stops_once_past_the_header_and_holds_a_step_at_once(
        monkeypatch, width, height, depth, colour, allowed):
    from theophilus import agent_photo
    packer = zlib.compressobj(9)
    zeros = b"\0" * (1024 * 1024)
    bomb = b"".join(packer.compress(zeros) for _ in range(200)) + \
        packer.flush()
    counting = Counting()
    monkeypatch.setattr(agent_photo, "zlib", counting)
    with pytest.raises(PhotoRefused):
        picture_of(png(width, height, bomb, depth=depth, colour=colour))
    assert allowed < counting.given <= allowed + agent_photo._INFLATE_STEP
    assert counting.most <= agent_photo._INFLATE_STEP


def test_image_data_whose_bulk_comes_last_is_handed_over_in_pieces(
        monkeypatch):
    # A blank top and a detailed bottom. What an inflater has not taken yet
    # it gives back as a new copy at each step, so that a whole stream
    # handed to it at once is copied as many times as there are steps.
    from theophilus import agent_photo
    blank = b"\0" * 4097 * 4000
    detail = b"".join(b"\0" + random.Random(row).randbytes(4096)
                      for row in range(96))
    counting = Counting()
    monkeypatch.setattr(agent_photo, "zlib", counting)
    found = picture_of(png(4096, 4096, zlib.compress(blank + detail)))
    assert (found.width, found.height) == (4096, 4096)
    assert counting.given == len(blank) + len(detail)
    assert counting.fed <= agent_photo._INFLATE_STEP < len(detail)


@pytest.mark.parametrize("after", [0, 1, 7])
def test_a_stream_is_told_whole_wherever_its_pieces_part(monkeypatch, after):
    # With a piece of a few bytes, the end, what follows it and what is
    # missing of it each fall at every place in one.
    from theophilus import agent_photo
    data = zlib.compress(b"\0\x80\x80" * 2)
    for step in range(1, len(data) + 2):
        monkeypatch.setattr(agent_photo, "_INFLATE_STEP", step)
        assert picture_of(png(2, 2, data)).width == 2
        for wrong in (data + b"\0" * (after + 1), data[:-(after + 1)],
                      data + data):
            with pytest.raises(PhotoRefused):
                picture_of(png(2, 2, wrong))


def test_a_picture_too_large_is_refused_for_its_size_without_inflating():
    data = zlib.compress(b"")
    with pytest.raises(PhotoRefused) as caught:
        picture_of(png(4097, 1, data))
    assert caught.value.reason == "too_many_pixels"


def test_an_animated_png_with_no_frame_yet_is_refused():
    still = zlib.compress(b"\0\x80\x80" * 2)
    control = chunk(b"acTL", struct.pack(">II", 1, 0))
    with pytest.raises(PhotoRefused) as caught:
        picture_of(png(2, 2, still, before=control))
    assert caught.value.reason == UNREADABLE


# The photo read and checked again only when its file has changed.


def test_a_thousand_readings_of_an_unchanged_file_check_it_once(tmp_path):
    kept = AgentPhoto(tmp_path)
    kept.save(photo("small.jpg"))
    readings = [kept.read() for _ in range(1000)]
    assert [reading.checked for reading in readings].count(True) == 1
    assert readings[0].checked and readings[0].photo is not None
    assert {id(reading.photo) for reading in readings} == \
        {id(readings[0].photo)}


@pytest.mark.parametrize("how", ["replaced", "written in place",
                                 "same size in place", "removed"])
def test_a_file_changed_behind_its_back_is_seen_at_the_next_reading(
        tmp_path, how):
    kept = AgentPhoto(tmp_path)
    first = photo("small.jpg")
    kept.save(first)
    assert kept.read().photo.version == version_of(first)
    assert not kept.read().checked
    if how == "replaced":
        other = tmp_path / "other"
        other.write_bytes(photo("small.png"))
        os.replace(other, kept.path)
        then = version_of(photo("small.png"))
    elif how == "written in place":
        kept.path.write_bytes(photo("small-lossy.webp"))
        then = version_of(photo("small-lossy.webp"))
    elif how == "same size in place":
        # The same bytes but one in Chrome's own JPEG's quantisation
        # table, written over it: the same size and inode, its times
        # changed.
        changed = bytearray(first)
        at = first.index(b"\xff\xdb") + 10
        changed[at] ^= 0x01
        with open(kept.path, "r+b") as file:
            file.write(changed)
        then = version_of(bytes(changed))
    else:
        kept.path.unlink()
        then = None
    reading = kept.read()
    assert reading.checked
    assert (reading.photo.version if reading.photo else None) == then
    assert not kept.read().checked


def test_a_save_or_a_removal_is_read_and_checked_at_the_next_reading(
        tmp_path):
    kept = AgentPhoto(tmp_path)
    assert kept.read().checked
    assert not kept.read().checked
    kept.save(photo("small.png"))
    assert kept.read().checked
    kept.remove()
    reading = kept.read()
    assert reading.checked and reading.photo is None
    assert reading.reason is None


# A thing in the photo's place that is not a readable file.


@pytest.mark.parametrize("put, reason", [
    ("folder", NOT_A_FILE), ("fifo", NOT_A_FILE), ("link", LINK),
    ("unreadable", CANNOT_READ), ("large", TOO_LARGE),
    ("page", NOT_A_PHOTO), ("cut", UNREADABLE)])
def test_a_thing_in_its_place_is_no_photo_and_says_why(tmp_path, put,
                                                        reason):
    kept = AgentPhoto(tmp_path)
    place(kept, put, tmp_path)
    try:
        found = []
        reading = threading.Thread(target=lambda: found.append(kept.read()),
                                   daemon=True)
        reading.start()
        reading.join(5)
        assert [(each.photo, each.reason) for each in found] == \
            [(None, reason)]
    finally:
        if put == "unreadable":
            kept.path.chmod(0o600)


def place(kept, put, folder):
    """Puts a thing in the photo's place."""
    if put == "folder":
        kept.path.mkdir()
    elif put == "fifo":
        os.mkfifo(kept.path)
    elif put == "link":
        target = folder / "elsewhere.png"
        target.write_bytes(photo("small.png"))
        kept.path.symlink_to(target)
    elif put == "unreadable":
        kept.path.write_bytes(photo("small.png"))
        kept.path.chmod(0o000)
    elif put == "large":
        kept.path.write_bytes(b"\xff\xd8\xff" + b"\0" * (1024 * 1024))
    elif put == "page":
        kept.path.write_bytes(HTML)
    else:
        kept.path.write_bytes(photo("small.jpg")[:-3])


# A save removes what a save cut off left half written.


def test_a_save_removes_what_a_save_cut_off_left(tmp_path):
    kept = AgentPhoto(tmp_path)
    (tmp_path / f".{FILE_NAME}.k2j3h4.new").write_bytes(b"\xff\xd8\xff half")
    outside = tmp_path / "outside"
    outside.write_bytes(b"left as it is")
    (tmp_path / f".{FILE_NAME}.linked.new").symlink_to(outside)
    (tmp_path / f".{FILE_NAME}.folder.new").mkdir()
    (tmp_path / "settings.json").write_text("{}")
    kept.save(photo("small.jpg"))
    assert sorted(os.listdir(tmp_path)) == [
        f".{FILE_NAME}.folder.new", FILE_NAME, "outside", "settings.json"]
    assert outside.read_bytes() == b"left as it is"


def test_a_refused_save_removes_nothing(tmp_path):
    kept = AgentPhoto(tmp_path)
    left = tmp_path / f".{FILE_NAME}.k2j3h4.new"
    left.write_bytes(b"half")
    with pytest.raises(PhotoRefused):
        kept.save(HTML)
    assert left.exists()


# Over HTTP: the version on the waiting requests, read once, and logged
# once.


class World:
    """An API server with Guardrails over User settings and the agent's
    photo behind its recording proxy, in a folder of its own."""

    def __init__(self, folder, log):
        self.folder = folder
        settings = UserSettings(folder)
        memory = FakeMemory()
        self.kept = AgentPhoto(folder)
        self.server = ApiServer(
            chat=lambda *args, **kwargs: None, naming=lambda parties: None,
            names=lambda: None, default_agent_name="Theo",
            open_session=memory.open_session,
            read_messages=memory.read_messages, port=0,
            **parts(permissions=Guardrails(
                settings, own_tools="mcp__theophilus__",
                unasked=("mcp__theophilus__search_memory",),
                turn_limit=600, clock=time.monotonic,
                now=lambda: datetime.now().astimezone()),
                agent_photo=Recorder(log).proxy(self.kept, "api_server",
                                                "agent_photo"),
                log=log))
        self.server.start()
        self.connection = None

    def request(self, method, path, body=None):
        connection = http.client.HTTPConnection(*self.server.address,
                                                timeout=10)
        connection.request(method, path, body=body)
        response = connection.getresponse()
        data = response.read()
        connection.close()
        return response.status, response.headers, data


@pytest.fixture
def world(tmp_path, fake_log):
    made = World(tmp_path, fake_log)
    yield made
    made.server.stop()


def readings(log):
    return [dict(entry.fields) for entry in
            log.named("agent_photo", "agent_photo.read")]


def test_the_waiting_requests_carry_the_photos_version(world):
    status, _, body = world.request("GET", "/api/permissions")
    assert (status, json.loads(body)) == (200, {"permissions": [],
                                               "photo": None})
    data = photo("small.jpg")
    world.request("PUT", "/api/agent-photo", data)
    assert json.loads(world.request("GET", "/api/permissions")[2]) == \
        {"permissions": [], "photo": version_of(data)}
    assert json.loads(world.request("GET", "/api/names")[2])["photo"] == \
        version_of(data)


def test_a_thousand_readings_check_the_file_once_and_log_it_once(
        world, fake_log):
    data = photo("small.png")
    world.request("PUT", "/api/agent-photo", data)
    for _ in range(1000):
        status, _, body = world.request("GET", "/api/permissions")
        assert json.loads(body)["photo"] == version_of(data)
    assert readings(fake_log) == [
        {"caller": "api_server", "present": True, "bytes": len(data),
         "image_type": "image/png", "width": 9, "height": 11}]
    # A file changed behind Theophilus's back is seen at the next reading,
    # and logged once more.
    other = world.folder / "other"
    other.write_bytes(photo("small-lossy.webp"))
    os.replace(other, world.folder / FILE_NAME)
    assert json.loads(world.request("GET", "/api/permissions")[2])[
        "photo"] == version_of(photo("small-lossy.webp"))
    world.request("GET", "/api/permissions")
    assert len(readings(fake_log)) == 2


@pytest.mark.parametrize("put, reason", [
    ("folder", NOT_A_FILE), ("fifo", NOT_A_FILE), ("link", LINK),
    ("unreadable", CANNOT_READ), ("page", NOT_A_PHOTO)])
def test_wherever_the_photo_is_read_a_thing_in_its_place_is_none(
        world, fake_log, put, reason):
    place(world.kept, put, world.folder)
    try:
        status, headers, body = world.request("GET", "/api/agent-photo")
        assert (status, json.loads(body)["error"]) == (404, "no_photo")
        assert json.loads(world.request("GET", "/api/names")[2])[
            "photo"] is None
        assert json.loads(world.request("GET", "/api/permissions")[2])[
            "photo"] is None
        [entry] = fake_log.named("agent_photo", "agent_photo.read")
        assert (entry.level, dict(entry.fields)) == (
            "warning", {"caller": "api_server", "present": False,
                        "reason": reason})
    finally:
        if put == "unreadable":
            world.kept.path.chmod(0o600)


def test_setting_and_removing_over_a_folder_answer_as_they_do_and_say_why(
        world, fake_log):
    world.kept.path.mkdir()
    status, _, body = world.request("PUT", "/api/agent-photo",
                                    photo("small.jpg"))
    assert (status, json.loads(body)["error"]) == (500, "failed")
    status, _, body = world.request("DELETE", "/api/agent-photo")
    assert (status, json.loads(body)["error"]) == (500, "failed")
    outcomes = [(entry.name, entry.outcome) for entry in fake_log.entries
                if entry.component == "agent_photo"]
    # What a system says of a folder that is removed as a file is.
    refused = "IsADirectoryError" if sys.platform == "linux" else \
        "PermissionError"
    assert outcomes == [("agent_photo.save", "IsADirectoryError"),
                        ("agent_photo.remove", refused)]
    assert os.listdir(world.folder) == [FILE_NAME]


def test_the_photos_policy_forbids_framing(world):
    world.request("PUT", "/api/agent-photo", photo("small.jpg"))
    _, headers, _ = world.request("GET", "/api/agent-photo")
    assert headers["Content-Security-Policy"] == PHOTO_POLICY == \
        "default-src 'none'; sandbox; frame-ancestors 'none'"
    assert headers.get_all("X-Content-Type-Options") == ["nosniff"]
