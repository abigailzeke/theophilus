"""What a file a message carries may be, decided from its bytes as they
arrive: a picture by the agent's photo's readers with limits of its own, a
PDF by its first bytes, text by an incremental decoder; a file read whole
from a stream, a piece at a time, by the same check; and a file's name.
The photo's own check keeps its limits."""

import io
import os
import struct
import subprocess
import sys
import zlib
from pathlib import Path

import pytest

from files_support import CSV, MARKDOWN, PDF, photo, png, png_of
from theophilus.agent_photo import (
    HEAD,
    JPEG,
    LIMIT,
    PNG,
    SIDE,
    WEBP,
    PhotoRefused,
    picture_of,
    picture_type,
)
from theophilus.file_types import (
    BAD_NAME,
    CSV as CSV_TYPE,
    MARKDOWN as MARKDOWN_TYPE,
    MOST_BYTES,
    MOST_FILES,
    NAME_LENGTH,
    PDF as PDF_TYPE,
    PICTURE_BYTES,
    PICTURE_SIDE,
    TEXT,
    TOO_LARGE,
    TOO_MANY_PIXELS,
    UNREADABLE,
    UNSUPPORTED_TYPE,
    Checking,
    FileRefused,
    Found,
    found_in,
    is_name,
    label,
)


TESTS = Path(__file__).resolve().parent
SOURCE = TESTS.parents[1] / "src"


def checked(name, data, piece=64 * 1024):
    """What Checking finds of data, given its first HEAD bytes, then fed in
    pieces of piece bytes."""
    pieces = [data[at:at + piece] for at in range(0, len(data), piece)]
    checking = Checking(name, data[:HEAD])
    for each in pieces:
        checking.feed(each)
    found = checking.end()
    assert checking.found == found
    return checking.extension, found


def _idat(data, body=None):
    """A PNG's IDAT chunk, whole, or one of the same place holding body."""
    at = data.index(b"IDAT") - 4
    length = int.from_bytes(data[at:at + 4], "big")
    if body is None:
        return data[at:at + 12 + length]
    return struct.pack(">I", len(body)) + b"IDAT" + body + \
        struct.pack(">I", zlib.crc32(b"IDAT" + body))


def refused(name, data, piece=64 * 1024):
    with pytest.raises(FileRefused) as raised:
        checked(name, data, piece)
    return raised.value.kind


# The limits, in one module.


def test_the_limits_are_the_baselines():
    assert (MOST_BYTES, PICTURE_BYTES, PICTURE_SIDE, MOST_FILES,
            NAME_LENGTH) == (20 * 1024 * 1024, 8 * 1024 * 1024, 4096, 10, 255)
    # The photo's own are unchanged.
    assert (LIMIT, SIDE) == (1024 * 1024, 4096)


# Pictures.


@pytest.mark.parametrize("name, kind, extension, sides", [
    ("small.jpg", JPEG, "jpg", (9, 11)), ("sips.jpg", JPEG, "jpg", (9, 11)),
    ("small.png", PNG, "png", (9, 11)),
    ("interlaced.png", PNG, "png", None),
    ("small-lossy.webp", WEBP, "webp", (9, 11)),
    ("small-lossless.webp", WEBP, "webp", (9, 11)),
    ("wide-4096.png", PNG, "png", (4096, 1)),
    ("wide-4096.jpg", JPEG, "jpg", (4096, 1)),
    ("wide-4096.webp", WEBP, "webp", (4096, 1))])
def test_a_picture_is_its_type_and_its_sides_by_its_bytes(name, kind,
                                                          extension, sides):
    data = photo(name)
    # The name says nothing of the type.
    found_extension, found = checked("notes.txt", data, piece=7)
    assert (found_extension, found.media_type, found.bytes) == \
        (extension, kind, len(data))
    if sides is not None:
        assert (found.width, found.height) == sides
    assert found.width >= 1 and found.height >= 1


@pytest.mark.parametrize("name", ["wide-4097.png", "high-4097.png",
                                  "wide-4097.jpg", "high-4097.jpg",
                                  "wide-4097.webp", "high-4097.webp"])
def test_a_picture_one_pixel_over_a_side_is_too_many_pixels(name):
    assert refused("pier.jpg", photo(name)) == TOO_MANY_PIXELS


def test_a_picture_over_the_photos_megabyte_and_up_to_eight_is_taken():
    for size in (LIMIT + 1, 3 * 1024 * 1024, PICTURE_BYTES):
        extension, found = checked("pier.png", png_of(size))
        assert (extension, found) == ("png", Found(PNG, size, 9, 11))
    # The photo's own check still refuses one over its megabyte.
    with pytest.raises(PhotoRefused):
        picture_of(png_of(LIMIT + 1))


def test_a_picture_one_byte_over_eight_mib_is_too_large_as_it_arrives():
    data = png_of(PICTURE_BYTES + 1)
    checking = Checking("pier.png", data[:HEAD])
    checking.feed(data[:PICTURE_BYTES])
    with pytest.raises(FileRefused) as raised:
        checking.feed(data[PICTURE_BYTES:])
    assert raised.value.kind == TOO_LARGE


@pytest.mark.parametrize("data", [
    photo("small.jpg")[:-2], photo("small.png")[:-12],
    photo("small-lossy.webp")[:-4], photo("small.png") + b"\x00",
    photo("small.jpg") + b"more"],
    ids=["a jpeg cut short", "a png cut short", "a webp cut short",
         "a png with a byte after it", "a jpeg with bytes after it"])
def test_a_picture_that_cannot_be_read_whole_is_unreadable(data):
    assert refused("pier.jpg", data) == UNREADABLE


def test_a_picture_begun_as_one_type_is_read_as_that_type():
    # A PNG's signature, then a JPEG: no picture of either.
    assert refused("pier.png", photo("small.png")[:8] +
                   photo("small.jpg")) == UNREADABLE


def test_the_photos_check_takes_its_limits_as_parameters():
    # png() is 9 wide and 11 high.
    assert picture_of(png(), len(png()), 11).height == 11
    with pytest.raises(PhotoRefused) as raised:
        picture_of(png(), len(png()), 10)
    assert raised.value.reason == "too_many_pixels"
    with pytest.raises(PhotoRefused) as raised:
        picture_of(png(), len(png()) - 1, 11)
    assert raised.value.reason == "too_large"
    # A PNG too large for the side given is refused for its size, its data
    # never inflated: a header of 9 by 11 over data that is no stream.
    broken = png(text=b"x")
    broken = broken.replace(_idat(broken), _idat(broken, b"not zlib"))
    with pytest.raises(PhotoRefused) as raised:
        picture_of(broken, side=10)
    assert raised.value.reason == "too_many_pixels"
    with pytest.raises(PhotoRefused) as raised:
        picture_of(broken, side=11)
    assert raised.value.reason == "unreadable"


def test_the_photos_refusals_are_mapped_by_the_photos_own_words():
    # The photo's words changed, in a process of its own: each is still a
    # file's refusal of its kind.
    told = subprocess.run([sys.executable, "-c", (
        "import sys\n"
        f"sys.path.insert(0, {str(TESTS)!r})\n"
        "import theophilus.agent_photo as photo\n"
        "photo.TOO_LARGE, photo.UNREADABLE = 'over', 'broken'\n"
        "photo.TOO_MANY_PIXELS = 'too_wide'\n"
        "from theophilus.file_types import Checking, FileRefused\n"
        "from files_support import photo as fixture, png_of\n"
        "for data in (fixture('small.jpg')[:-2], fixture('wide-4097.png')):\n"
        "    checking = Checking('pier.jpg', data[:12])\n"
        "    checking.feed(data)\n"
        "    try:\n"
        "        checking.end()\n"
        "    except FileRefused as refused:\n"
        "        print(refused.kind)\n")],
        capture_output=True, text=True, check=True,
        env={**os.environ, "PYTHONPATH": str(SOURCE)})
    assert told.stdout.split() == [UNREADABLE, TOO_MANY_PIXELS]


def test_the_type_a_picture_begins_as_is_read_from_its_first_bytes():
    assert [picture_type(photo(name)[:HEAD]) for name in
            ("small.jpg", "small.png", "small-lossy.webp")] == \
        [JPEG, PNG, WEBP]
    assert picture_type(b"RIFF\x00\x00\x00\x00WAVE") is None
    assert picture_type(PDF) is None and picture_type(b"") is None


# A PDF.


def test_a_pdf_is_a_pdf_by_its_first_bytes_whatever_its_name():
    assert checked("notes.md", PDF) == ("pdf", Found(PDF_TYPE, len(PDF)))
    # Its first bytes whole, the dash among them.
    assert checked("notes.txt", b"%PDF without its dash")[1].media_type == \
        TEXT
    # Nothing past its first bytes is read for its type.
    assert checked("a", b"%PDF-" + bytes(range(256)))[1].media_type == \
        PDF_TYPE


# Text.


@pytest.mark.parametrize("name, kind, extension", [
    ("plan.md", MARKDOWN_TYPE, "md"), ("PLAN.MD", MARKDOWN_TYPE, "md"),
    ("plan.markdown", MARKDOWN_TYPE, "md"), ("days.csv", CSV_TYPE, "csv"),
    ("Days.CSV", CSV_TYPE, "csv"), ("notes.txt", TEXT, "txt"),
    ("notes", TEXT, "txt"), ("pier.jpg", TEXT, "txt"),
    ("plan.md.txt", TEXT, "txt")])
def test_a_texts_label_alone_comes_from_its_name(name, kind, extension):
    assert label(name) == kind
    assert checked(name, MARKDOWN) == (extension, Found(kind,
                                                        len(MARKDOWN)))


def test_text_is_checked_as_it_arrives_across_its_pieces():
    # Every piece of one byte, so each character of two and three bytes is
    # cut across pieces.
    assert checked("plan.md", MARKDOWN, piece=1)[1] == \
        Found(MARKDOWN_TYPE, len(MARKDOWN))
    assert checked("days.csv", CSV, piece=3)[1].media_type == CSV_TYPE


def test_an_empty_file_is_text():
    assert checked("empty.txt", b"") == ("txt", Found(TEXT, 0))


@pytest.mark.parametrize("data", [
    b"Hello\x00there", b"\xff\xfe\x00h", b"caf\xc3", b"caf\xe9 au lait",
    b"\xed\xa0\x80", bytes(range(256)), b"PK\x03\x04" + bytes(40),
    b"GIF89a" + bytes([0x80, 0xff]), photo("small.jpg")[3:]],
    ids=["a nul", "utf-16", "cut inside a character", "latin-1",
         "a surrogate", "binary", "a zip", "a gif", "a jpeg not begun"])
def test_anything_else_is_unsupported(data):
    assert refused("notes.txt", data, piece=2) == UNSUPPORTED_TYPE


def test_a_nul_late_in_a_text_is_refused_as_it_arrives():
    checking = Checking("notes.txt", b"Plain words.")
    checking.feed(b"Plain words.")
    with pytest.raises(FileRefused):
        checking.feed(b" And then\x00.")


def test_a_file_over_twenty_mib_is_too_large_as_it_arrives():
    checking = Checking("notes.txt", b"a")
    checking.feed(b"a" * MOST_BYTES)
    with pytest.raises(FileRefused) as raised:
        checking.feed(b"a")
    assert raised.value.kind == TOO_LARGE


# A file's name.


@pytest.mark.parametrize("name", [
    "pier.jpg", "a", "x" * 255, "😀" * 255, "plan for Florence.md",
    "notes‮txt.exe", "école.txt", ".hidden", "..", " "])
def test_a_name_of_one_to_255_code_points_without_a_control_is_taken(name):
    assert is_name(name)


@pytest.mark.parametrize("name", [
    "", "x" * 256, "😀" * 256, "a/b.txt", "a\\b.txt", "a\x00b", "a\tb",
    "a\nb", "a\x1fb", "a\x7fb", "a\x80b", "a\x9fb", "caf\udce9.md",
    "\ud83d.txt", None, 7])
def test_a_name_empty_too_long_not_utf_8_or_with_a_control_or_a_separator(
        name):
    assert not is_name(name)


def test_bad_name_is_a_kind_of_its_own():
    assert BAD_NAME == "bad_name"


class Counted(io.BytesIO):
    """A stream that keeps the size each read of it asked for."""

    def __init__(self, data):
        super().__init__(data)
        self.reads = []

    def read(self, size=-1):
        self.reads.append(size)
        return super().read(size)


def found(name, data, piece=64 * 1024):
    """What found_in finds of a file of data, and the reads it made."""
    stream = Counted(data)
    return found_in(name, stream, len(data), piece), stream.reads


def test_a_file_read_from_a_stream_is_what_its_bytes_are():
    pier, reads = found("pier.png", png(9, 11), HEAD)
    assert pier == Found(PNG, len(png(9, 11)), 9, 11)
    assert set(reads) == {HEAD} and len(reads) > 2
    assert found("plan.md", MARKDOWN)[0] == \
        Found(MARKDOWN_TYPE, len(MARKDOWN))
    with pytest.raises(FileRefused) as refused:
        found("plan.md", b"# Plan\x00", 4)
    assert refused.value.kind == UNSUPPORTED_TYPE


def test_a_pdf_in_a_stream_is_known_from_its_head_and_read_no_further():
    whole = PDF + b"\x00" * 1000
    assert found("fares.pdf", whole, 64) == \
        (Found(PDF_TYPE, len(whole)), [64])
