"""The agent's photo: pictures that a correct check refuses, and a looser
one would keep. Each picture is made
here, with zlib and struct, of nobody: a few pixels of one grey.

An animated PNG is kept, though an animated WebP is refused, and a browser
plays it in the arch. A PNG whose image data is not a zlib stream at all,
a page among it, or holds far fewer bytes than its own header's size
needs, is kept as a picture read whole, though the standard library's
zlib reads a PNG's image data to its end."""

import struct
import zlib

import pytest

from theophilus.agent_photo import PNG, AgentPhoto, PhotoRefused, picture_of


def chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + \
        struct.pack(">I", zlib.crc32(kind + body))


def rows(width: int, height: int) -> bytes:
    """The filtered rows of an RGB picture of one grey, 8 bits."""
    return b"".join(b"\0" + b"\x80" * 3 * width for _ in range(height))


def png(width: int = 2, height: int = 2, before: bytes = b"",
        data: bytes | None = None, after: bytes = b"") -> bytes:
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    image = zlib.compress(rows(width, height)) if data is None else data
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + before + \
        chunk(b"IDAT", image) + after + chunk(b"IEND", b"")


def animated_png() -> bytes:
    """An APNG of two frames of 2 by 2, played for ever."""
    control = chunk(b"acTL", struct.pack(">II", 2, 0))
    first = chunk(b"fcTL", struct.pack(">IIIIIHHBB", 0, 2, 2, 0, 0, 1, 10,
                                       0, 0))
    second = chunk(b"fcTL", struct.pack(">IIIIIHHBB", 1, 2, 2, 0, 0, 1, 10,
                                        0, 0))
    frame = chunk(b"fdAT", struct.pack(">I", 2) +
                  zlib.compress(b"".join(b"\0" + b"\x10" * 6
                                         for _ in range(2))))
    return png(before=control + first, after=second + frame)


def test_the_pictures_made_here_are_well_formed():
    # The still PNG they are made from is taken, so that what is refused
    # below is refused for what it adds.
    assert picture_of(png()).type == PNG


def test_an_animated_png_is_refused_as_an_animated_webp_is():
    with pytest.raises(PhotoRefused):
        picture_of(animated_png())


def test_an_animated_png_is_never_written(tmp_path):
    with pytest.raises(PhotoRefused):
        AgentPhoto(tmp_path).save(animated_png())
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("data", [
    b"<html><script>alert(1)</script></html>",
    b"\0" * 16,
    zlib.compress(rows(2, 2)) + b"<script>alert(1)</script>",
], ids=["a page", "zeros", "a stream with a page after its end"])
def test_a_png_whose_image_data_is_not_one_zlib_stream_is_refused(data):
    with pytest.raises(PhotoRefused):
        picture_of(png(data=data))


def test_a_png_whose_image_data_is_far_short_of_its_size_is_refused():
    # A header of 4,096 by 4,096, and the image data of one row.
    with pytest.raises(PhotoRefused):
        picture_of(png(4096, 4096, data=zlib.compress(rows(4096, 1))))


def test_a_png_whose_image_data_is_a_page_is_never_written(tmp_path):
    with pytest.raises(PhotoRefused):
        AgentPhoto(tmp_path).save(png(data=b"<html>a page</html>"))
    assert list(tmp_path.iterdir()) == []
