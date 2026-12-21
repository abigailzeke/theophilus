"""Files made for the tests of a message's files: pictures, a PDF and texts,
each made here or taken from photos/, none of anybody, and a PNG padded to
the very byte by a text chunk, which its readers pass over."""

import struct
import zlib
from pathlib import Path

PHOTOS = Path(__file__).resolve().parent / "photos"

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

# A PDF of one empty page, as small as one can be.
PDF = (b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
       b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
       b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 72 72]>>endobj\n"
       b"trailer<</Root 1 0 R>>\n%%EOF\n")

MARKDOWN = "# The pier\n\nWalk to the end, then *turn* left: 2 km — café.\n" \
    .encode("utf-8")
CSV = b"day,km\nMonday,4\nTuesday,6\n"


def photo(name):
    """A picture of photos/, by its name."""
    return (PHOTOS / name).read_bytes()


def _chunk(kind, body):
    return struct.pack(">I", len(body)) + kind + body + \
        struct.pack(">I", zlib.crc32(kind + body))


def png(width=9, height=11, text=b""):
    """A whole PNG of width by height, in one colour, with a text chunk of
    text when given."""
    rows = b"".join(b"\x00" + b"\x10\x3d\x30" * width for _ in range(height))
    return PNG_SIGNATURE + \
        _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0,
                                    0)) + \
        (_chunk(b"tEXt", text) if text else b"") + \
        _chunk(b"IDAT", zlib.compress(rows)) + _chunk(b"IEND", b"")


def png_of(size):
    """A whole PNG of 9 by 11 that holds exactly size bytes."""
    made = png(text=b"x" * (size - len(png()) - 12))
    assert len(made) == size
    return made
