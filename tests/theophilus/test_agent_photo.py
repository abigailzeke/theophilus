"""The agent's photo, by its own bytes: the three readers of a header, each
tried with real small files and with broken ones, and the class that keeps
the photo beside the Settings file (docs/theophilus.md, 5.1 and 7.1.3).

The real files in photos/ were made for these tests: the JPEGs, the PNG
of 9 by 11 and the WebPs by headless Chrome's own encoders, from a canvas,
as the App makes its photo; sips.jpg by macOS's own, from small.png; the
two simple-*.webp by taking the image chunk out of Chrome's extended file
into a RIFF of the simple format; and the PNGs of 4,096 and 4,097 pixels
by zlib. macOS reads each at the size its name gives. None is of anybody.

What matters most here: nothing that is not a small picture is ever
written to disk, and a file put in the photo's place that is not one is
never given back."""

import os
import stat
import threading
from pathlib import Path

import pytest

from theophilus.agent_photo import (
    FILE_NAME,
    JPEG,
    LIMIT,
    NOT_A_PHOTO,
    PNG,
    SIDE,
    TOO_LARGE,
    TOO_MANY_PIXELS,
    UNREADABLE,
    WEBP,
    AgentPhoto,
    Photo,
    PhotoRefused,
    Picture,
    picture_of,
    version_of,
)

PHOTOS = Path(__file__).resolve().parent / "photos"

SMALL = {"small.jpg": JPEG, "sips.jpg": JPEG, "small.png": PNG,
         "small-lossy.webp": WEBP, "small-lossless.webp": WEBP,
         "small-alpha.webp": WEBP, "simple-lossy.webp": WEBP,
         "simple-lossless.webp": WEBP}

SVG = (b'<?xml version="1.0" encoding="UTF-8"?>\n'
       b'<svg xmlns="http://www.w3.org/2000/svg" width="9" height="11">'
       b'<script>alert(document.domain)</script>'
       b'<rect width="9" height="11" fill="#1d3d30"/></svg>\n')
HTML = (b"<!doctype html>\n<html><head><title>A page</title></head>"
        b"<body><script>fetch('/api/grants')</script></body></html>\n")


def photo(name):
    return (PHOTOS / name).read_bytes()


def refused(data):
    """Why picture_of refuses data."""
    with pytest.raises(PhotoRefused) as caught:
        picture_of(data)
    return caught.value.reason


def padded(data, size):
    """A JPEG of exactly size bytes: data with comment segments after its
    SOI, each at most 65,535 bytes long, a valid JPEG still."""
    missing = size - len(data)
    segments = []
    while missing:
        take = min(missing, 65537)
        if missing - take in (1, 2, 3):
            take -= 4
        segments.append(b"\xff\xfe" + (take - 2).to_bytes(2, "big") +
                        b"c" * (take - 4))
        missing -= take
    return data[:2] + b"".join(segments) + data[2:]


# Real small files.


@pytest.mark.parametrize("name", sorted(SMALL))
def test_a_real_small_picture_is_read_as_its_type_and_its_size(name):
    assert picture_of(photo(name)) == Picture(SMALL[name], 9, 11)


@pytest.mark.parametrize("kind", ["jpg", "png", "webp"])
def test_a_picture_of_4096_pixels_is_taken(kind):
    found = picture_of(photo(f"wide-4096.{kind}"))
    assert (found.width, found.height) == (SIDE, 1) == (4096, 1)


@pytest.mark.parametrize("name", ["wide-4097.jpg", "high-4097.jpg",
                                  "wide-4097.png", "high-4097.png",
                                  "wide-4097.webp", "high-4097.webp"])
def test_a_picture_of_4097_pixels_on_either_side_is_refused(name):
    assert refused(photo(name)) == TOO_MANY_PIXELS


# Broken ones.


@pytest.mark.parametrize("name", sorted(SMALL))
def test_a_file_cut_short_anywhere_is_refused(name):
    data = photo(name)
    for size in range(len(data)):
        assert refused(data[:size]) in (NOT_A_PHOTO, UNREADABLE), size


@pytest.mark.parametrize("name", sorted(SMALL))
@pytest.mark.parametrize("after", [b"\x00", b"\n", HTML, SVG,
                                   b"PK\x03\x04 a zip after the end"])
def test_a_picture_with_anything_after_its_end_is_refused(name, after):
    assert refused(photo(name) + after) == UNREADABLE


@pytest.mark.parametrize("after", [HTML, SVG, b"<script>alert(1)</script>"])
def test_a_jpeg_at_its_first_bytes_and_something_else_after_is_refused(
        after):
    assert refused(b"\xff\xd8\xff" + after) == UNREADABLE
    assert refused(b"\xff\xd8\xff\xe0" + after) == UNREADABLE
    # A JPEG's own APP0 segment, whole, and then a page.
    app0 = photo("small.jpg")[:20]
    assert app0[2:4] == b"\xff\xe0"
    assert refused(app0 + after) == UNREADABLE


def test_a_png_and_a_webp_at_their_first_bytes_and_something_else_after():
    png = photo("small.png")
    assert refused(png[:33] + HTML) == UNREADABLE
    webp = photo("simple-lossy.webp")
    assert refused(webp[:12] + HTML) == UNREADABLE


@pytest.mark.parametrize("data", [SVG, HTML, b"", b"\xff\xd8",
                                  b"GIF89a\x09\x00\x0b\x00\x80\x00\x00",
                                  b"BM\x36\x00", b"%PDF-1.7\n",
                                  b"\x00\x00\x00\x18ftypheic",
                                  b"RIFF\x04\x00\x00\x00WAVE"],
                         ids=["svg", "html", "empty", "two bytes of a jpeg",
                              "gif", "bmp", "pdf", "heic", "wave"])
def test_anything_that_is_not_a_jpeg_a_png_or_a_webp_is_refused(data):
    assert refused(data) == NOT_A_PHOTO


def test_a_file_of_one_type_is_read_as_its_own_whatever_it_is_named(
        tmp_path):
    # Named as a JPEG, a PNG; named as a PNG, a WebP; named as a WebP, a
    # JPEG: each is what its bytes say.
    for name, given, kind in (("photo.jpg", "small.png", PNG),
                              ("photo.png", "small-lossy.webp", WEBP),
                              ("photo.webp", "small.jpg", JPEG)):
        named = tmp_path / name
        named.write_bytes(photo(given))
        assert picture_of(named.read_bytes()).type == kind


def test_a_megabyte_is_taken_and_a_megabyte_and_a_byte_is_refused():
    whole = padded(photo("small.jpg"), LIMIT)
    assert len(whole) == LIMIT == 1024 * 1024
    assert picture_of(whole) == Picture(JPEG, 9, 11)
    over = padded(photo("small.jpg"), LIMIT + 1)
    assert len(over) == LIMIT + 1
    assert refused(over) == TOO_LARGE
    assert refused(photo("small.png") + b"\x00" * LIMIT) == TOO_LARGE


# The JPEG reader's own refusals.


def jpeg_segments(data):
    """The JPEG's segments before its first scan, as (code, start, end)."""
    at, found = 2, []
    while data[at + 1] != 0xDA:
        length = int.from_bytes(data[at + 2:at + 4], "big")
        found.append((data[at + 1], at, at + 2 + length))
        at += 2 + length
    return found


def with_frame(data, change):
    """The JPEG with its frame's body changed by change."""
    [(code, start, end)] = [segment for segment in jpeg_segments(data)
                            if segment[0] in (0xC0, 0xC1, 0xC2)]
    body = bytearray(data[start + 4:end])
    change(body)
    return data[:start + 4] + bytes(body) + data[end:]


def test_jpeg_a_frame_of_12_bits_no_width_or_five_components_is_refused():
    data = photo("small.jpg")
    assert refused(with_frame(data, lambda body: body.__setitem__(0, 12))) \
        == UNREADABLE
    assert refused(with_frame(data, lambda body: body.__setitem__(
        slice(3, 5), b"\x00\x00"))) in (UNREADABLE,)
    assert refused(with_frame(data, lambda body: body.__setitem__(5, 5))) \
        == UNREADABLE


def test_jpeg_a_lossless_or_an_arithmetic_frame_is_refused():
    data = photo("small.jpg")
    [(code, start, _)] = [segment for segment in jpeg_segments(data)
                          if segment[0] == 0xC0]
    for other in (0xC3, 0xC9, 0xCA, 0xF7):
        changed = data[:start + 1] + bytes([other]) + data[start + 2:]
        assert refused(changed) == UNREADABLE, hex(other)


def test_jpeg_a_progressive_frame_is_read():
    data = photo("small.jpg")
    [(code, start, _)] = [segment for segment in jpeg_segments(data)
                          if segment[0] == 0xC0]
    progressive = data[:start + 1] + b"\xc2" + data[start + 2:]
    assert picture_of(progressive) == Picture(JPEG, 9, 11)


def test_jpeg_two_frames_or_a_scan_with_no_frame_is_refused():
    data = photo("small.jpg")
    [(code, start, end)] = [segment for segment in jpeg_segments(data)
                            if segment[0] == 0xC0]
    frame = data[start:end]
    assert refused(data[:end] + frame + data[end:]) == UNREADABLE
    assert refused(data[:start] + data[end:]) == UNREADABLE


def test_jpeg_with_no_end_or_a_segment_longer_than_the_file_is_refused():
    data = photo("small.jpg")
    assert data.endswith(b"\xff\xd9")
    assert refused(data[:-2]) == UNREADABLE
    assert refused(data[:-2] + b"\xff\xd8") == UNREADABLE
    assert refused(data[:4] + b"\xff\xff" + data[6:]) == UNREADABLE


def test_jpeg_a_restart_marker_and_fill_bytes_in_its_scan_are_read():
    # A restart marker and fill bytes before EOI are the scan's own; a
    # stuffed zero is part of its data.
    data = photo("small.jpg")
    body = data[:-2]
    assert picture_of(body + b"\xff\xd0\x12\xff\x00\x34\xff\xff\xff\xd9") \
        == Picture(JPEG, 9, 11)


def test_jpeg_a_comment_holding_a_page_is_a_jpeg_still():
    # What it holds is never run: it is served as image/jpeg alone, with
    # nosniff, which test_api_server_photo.py checks.
    data = photo("small.jpg")
    page = b"<html><script>alert(1)</script></html>"
    comment = b"\xff\xfe" + (len(page) + 2).to_bytes(2, "big") + page
    assert picture_of(data[:2] + comment + data[2:]) == Picture(JPEG, 9, 11)


# The PNG reader's own refusals.


def png_chunks(data):
    at, found = 8, []
    while at < len(data):
        length = int.from_bytes(data[at:at + 4], "big")
        found.append((data[at + 4:at + 8], at, at + 12 + length))
        at += 12 + length
    return found


def chunk(kind, body):
    import zlib
    return len(body).to_bytes(4, "big") + kind + body + \
        zlib.crc32(kind + body).to_bytes(4, "big")


def test_png_a_crc_that_does_not_match_is_refused():
    data = bytearray(photo("small.png"))
    data[29] ^= 0x01
    assert refused(bytes(data)) == UNREADABLE


def test_png_with_no_ihdr_first_two_ihdrs_or_no_idat_is_refused():
    data = photo("small.png")
    chunks = png_chunks(data)
    kinds = [kind for kind, _, _ in chunks]
    assert kinds[0] == b"IHDR" and kinds[-1] == b"IEND"
    (_, start, end) = chunks[0]
    ihdr = data[start:end]
    idats = [(start, end) for kind, start, end in chunks if kind == b"IDAT"]
    assert refused(data[:8] + data[end:]) == UNREADABLE
    assert refused(data[:end] + ihdr + data[end:]) == UNREADABLE
    without = data
    for start, end in reversed(idats):
        without = without[:start] + without[end:]
    assert refused(without) == UNREADABLE


def test_png_an_unknown_critical_chunk_is_refused_and_an_ancillary_one_read():
    data = photo("small.png")
    end = png_chunks(data)[0][2]
    assert refused(data[:end] + chunk(b"WEBp", b"x") + data[end:]) == \
        UNREADABLE
    assert picture_of(data[:end] + chunk(b"tEXt", b"Comment\x00<html>") +
                      data[end:]) == Picture(PNG, 9, 11)


def test_png_a_header_of_another_shape_is_refused():
    data = photo("small.png")
    (_, start, end) = png_chunks(data)[0]
    body = bytearray(data[start + 8:end - 4])
    for at, value in ((8, 3), (9, 5), (10, 1), (11, 1), (12, 2)):
        changed = bytearray(body)
        changed[at] = value
        assert refused(data[:start] + chunk(b"IHDR", bytes(changed)) +
                       data[end:]) == UNREADABLE, (at, value)


def test_png_a_palette_picture_with_no_palette_is_refused():
    import zlib
    header = (9).to_bytes(4, "big") + (11).to_bytes(4, "big") + \
        bytes([8, 3, 0, 0, 0])
    rows = zlib.compress(b"".join(b"\x00" + b"\x00" * 9 for _ in range(11)))
    signature = b"\x89PNG\r\n\x1a\n"
    without = signature + chunk(b"IHDR", header) + chunk(b"IDAT", rows) + \
        chunk(b"IEND", b"")
    assert refused(without) == UNREADABLE
    with_palette = signature + chunk(b"IHDR", header) + \
        chunk(b"PLTE", b"\x1d\x3d\x30") + chunk(b"IDAT", rows) + \
        chunk(b"IEND", b"")
    assert picture_of(with_palette) == Picture(PNG, 9, 11)


# The WebP reader's own refusals.


def riff(*chunks):
    payload = b"WEBP" + b"".join(
        kind + len(body).to_bytes(4, "little") + body +
        (b"\x00" if len(body) % 2 else b"") for kind, body in chunks)
    return b"RIFF" + len(payload).to_bytes(4, "little") + payload


def webp_chunks(data):
    at, found = 12, []
    while at < len(data):
        length = int.from_bytes(data[at + 4:at + 8], "little")
        found.append((data[at:at + 4], data[at + 8:at + 8 + length]))
        at += 8 + length + (length & 1)
    return found


def test_webp_a_riff_size_that_is_not_the_files_is_refused():
    data = bytearray(photo("simple-lossy.webp"))
    data[4] += 2
    assert refused(bytes(data)) == UNREADABLE
    data[4] -= 4
    assert refused(bytes(data)) == UNREADABLE


def test_webp_an_animated_picture_is_refused():
    chunks = webp_chunks(photo("small-lossy.webp"))
    flags = bytearray(chunks[0][1])
    flags[0] |= 0x02
    assert refused(riff((b"VP8X", bytes(flags)), *chunks[1:])) == UNREADABLE
    assert refused(riff(*chunks, (b"ANIM", b"\x00" * 6))) == UNREADABLE


def test_webp_a_canvas_of_another_size_than_its_image_is_refused():
    chunks = webp_chunks(photo("small-lossy.webp"))
    canvas = bytearray(chunks[0][1])
    canvas[4] += 1
    assert refused(riff((b"VP8X", bytes(canvas)), *chunks[1:])) == \
        UNREADABLE


def test_webp_with_no_image_chunk_or_two_is_refused():
    chunks = webp_chunks(photo("small-lossy.webp"))
    image = [each for each in chunks if each[0] == b"VP8 "]
    others = [each for each in chunks if each[0] != b"VP8 "]
    assert refused(riff(*others)) == UNREADABLE
    assert refused(riff(*chunks, *image)) == UNREADABLE
    assert refused(riff(*image, *image)) == UNREADABLE


def test_webp_a_frame_that_is_not_a_key_frame_or_a_bad_lossless_one_is_refused():
    [(_, lossy)] = webp_chunks(photo("simple-lossy.webp"))
    changed = bytearray(lossy)
    changed[0] |= 0x01
    assert refused(riff((b"VP8 ", bytes(changed)))) == UNREADABLE
    changed = bytearray(lossy)
    changed[3] = 0
    assert refused(riff((b"VP8 ", bytes(changed)))) == UNREADABLE
    [(_, lossless)] = webp_chunks(photo("simple-lossless.webp"))
    changed = bytearray(lossless)
    changed[0] = 0x2E
    assert refused(riff((b"VP8L", bytes(changed)))) == UNREADABLE
    changed = bytearray(lossless)
    changed[4] |= 0x20
    assert refused(riff((b"VP8L", bytes(changed)))) == UNREADABLE


# The photo kept.


def test_a_photo_is_kept_whole_beside_the_settings_readable_by_its_owner(
        tmp_path):
    kept = AgentPhoto(tmp_path)
    data = photo("small.jpg")
    saved = kept.save(data)
    assert saved == Photo(data, Picture(JPEG, 9, 11), version_of(data))
    assert kept.path == tmp_path / FILE_NAME
    assert kept.path.read_bytes() == data
    assert stat.S_IMODE(kept.path.stat().st_mode) == 0o600
    assert sorted(os.listdir(tmp_path)) == [FILE_NAME]
    assert kept.read().photo == saved


def test_a_photo_saved_again_replaces_the_one_before_whole(tmp_path):
    kept = AgentPhoto(tmp_path)
    first = kept.save(photo("small.jpg"))
    second = kept.save(photo("small.png"))
    assert first.version != second.version
    assert kept.read().photo == second
    assert kept.path.read_bytes() == photo("small.png")
    assert sorted(os.listdir(tmp_path)) == [FILE_NAME]


def test_the_version_is_a_digest_of_the_bytes(tmp_path):
    kept = AgentPhoto(tmp_path)
    data = photo("small.jpg")
    assert kept.save(data).version == kept.save(data).version == \
        version_of(data)
    assert len(version_of(data)) == 32
    assert version_of(data) != version_of(data + b"\x00")


@pytest.mark.parametrize("data", [SVG, HTML, b"",
                                  b"\xff\xd8\xff\xe0" + HTML])
def test_a_refusal_writes_nothing_and_keeps_the_photo_before(tmp_path, data):
    kept = AgentPhoto(tmp_path)
    before = kept.save(photo("small.jpg"))
    with pytest.raises(PhotoRefused):
        kept.save(data)
    assert kept.read().photo == before
    assert sorted(os.listdir(tmp_path)) == [FILE_NAME]
    empty = AgentPhoto(tmp_path / "empty")
    (tmp_path / "empty").mkdir()
    with pytest.raises(PhotoRefused):
        empty.save(data)
    assert os.listdir(tmp_path / "empty") == []


def test_a_megabyte_and_a_byte_is_never_written(tmp_path):
    kept = AgentPhoto(tmp_path)
    with pytest.raises(PhotoRefused) as caught:
        kept.save(padded(photo("small.jpg"), LIMIT + 1))
    assert caught.value.reason == TOO_LARGE
    assert os.listdir(tmp_path) == []


def test_removing_gives_whether_there_was_a_photo(tmp_path):
    kept = AgentPhoto(tmp_path)
    assert kept.remove() is False
    kept.save(photo("small.jpg"))
    assert kept.remove() is True
    assert kept.read().photo is None
    assert kept.remove() is False
    assert os.listdir(tmp_path) == []


def test_a_photo_that_was_never_set_reads_as_none(tmp_path):
    assert AgentPhoto(tmp_path).read().photo is None


@pytest.mark.parametrize("put", ["page", "svg", "cut", "large", "link",
                                 "folder", "fifo"])
def test_a_file_put_in_the_photos_place_that_is_not_one_reads_as_none(
        tmp_path, put):
    # On a Mac the agent's shell can reach Theophilus's files: whatever it
    # puts in the photo's place is never given back unless it is a photo.
    kept = AgentPhoto(tmp_path)
    secret = tmp_path / "secret"
    secret.write_bytes(photo("small.jpg"))
    if put == "page":
        kept.path.write_bytes(HTML)
    elif put == "svg":
        kept.path.write_bytes(SVG)
    elif put == "cut":
        kept.path.write_bytes(photo("small.jpg")[:-10])
    elif put == "large":
        kept.path.write_bytes(padded(photo("small.jpg"), LIMIT + 1))
    elif put == "link":
        # Even a link to a real picture: the photo is the file itself.
        kept.path.symlink_to(secret)
    elif put == "folder":
        kept.path.mkdir()
    else:
        os.mkfifo(kept.path)
    found = []
    reading = threading.Thread(target=lambda: found.append(kept.read().photo),
                               daemon=True)
    reading.start()
    reading.join(5)
    assert found == [None]


def test_a_photo_saved_over_a_link_replaces_the_link_and_not_its_target(
        tmp_path):
    kept = AgentPhoto(tmp_path)
    target = tmp_path / "elsewhere"
    target.write_bytes(b"left as it is")
    kept.path.symlink_to(target)
    kept.save(photo("small.png"))
    assert target.read_bytes() == b"left as it is"
    assert not kept.path.is_symlink()
    assert kept.read().photo.type == PNG


def test_two_saves_at_once_leave_one_of_them_whole(tmp_path):
    kept = AgentPhoto(tmp_path)
    given = [photo(name) for name in ("small.jpg", "small.png",
                                      "small-lossy.webp", "sips.jpg")]
    threads = [threading.Thread(target=kept.save, args=(data,))
               for data in given * 5]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert kept.read().photo.data in given
    assert sorted(os.listdir(tmp_path)) == [FILE_NAME]


def test_bytes_are_asked_for(tmp_path):
    with pytest.raises(TypeError):
        picture_of("not bytes")
    with pytest.raises(TypeError):
        AgentPhoto(tmp_path).save(None)
    assert os.listdir(tmp_path) == []
