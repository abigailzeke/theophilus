"""The icons a phone and a browser ask for at the App's root are
among the files the API server sends from the App's build, each with its
type: the Apple touch icon under both names iOS Safari asks for, square,
180 pixels and opaque, since iOS draws a transparent pixel black; and
favicon.ico, which a browser asks for by itself. The build copies
web/public into the App's folder as it is, so the API server's own rule is
tried on web/public."""

import struct
from pathlib import Path

import pytest

from theophilus.adapters.inbound.api_server import APP_FILE_TYPES, app_file

PUBLIC = Path(__file__).resolve().parents[2] / "web" / "public"


@pytest.mark.parametrize("name, kind", [
    ("apple-touch-icon.png", "image/png"),
    ("apple-touch-icon-precomposed.png", "image/png"),
    ("favicon.ico", "image/x-icon"),
    ("icon.svg", "image/svg+xml; charset=utf-8"),
    ("icon-192.png", "image/png"),
    ("icon-512.png", "image/png"),
    ("icon-maskable-512.png", "image/png"),
])
def test_each_icon_is_a_file_the_api_server_sends(name, kind):
    found = app_file(PUBLIC, f"/{name}")
    assert found is not None, name
    assert APP_FILE_TYPES[found.suffix] == kind


@pytest.mark.parametrize("name", ["apple-touch-icon.png",
                                  "apple-touch-icon-precomposed.png"])
def test_the_touch_icon_is_square_and_opaque(name):
    data = (PUBLIC / name).read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    width, height, depth, colour = struct.unpack(">IIBB", data[16:26])
    # Colour type 2 is truecolour with no alpha channel.
    assert (width, height, depth, colour) == (180, 180, 8, 2)


def test_favicon_holds_a_16_and_a_32_pixel_png():
    data = (PUBLIC / "favicon.ico").read_bytes()
    reserved, kind, count = struct.unpack("<HHH", data[:6])
    assert (reserved, kind, count) == (0, 1, 2)
    sizes = []
    for index in range(count):
        entry = data[6 + 16 * index:6 + 16 * (index + 1)]
        size, offset = struct.unpack("<II", entry[8:16])
        image = data[offset:offset + size]
        assert image[:8] == b"\x89PNG\r\n\x1a\n"
        sizes.append((entry[0], struct.unpack(">II", image[16:24])))
    assert sizes == [(16, (16, 16)), (32, (32, 32))]
