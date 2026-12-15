"""The API server hands a browser the App's own files, from the folder it is
given: the page at /, each file by its name with the type of its
extension, the headers each goes with, and a 404 for every path that does
not name a file inside the folder, whatever it is made of. Sent over real
HTTP, written by hand where a client library would tidy the path."""

import json
import os
import socket

import pytest

from fakes import FakeLog
from log_support import requests_logged
from test_api_server import World
from theophilus.adapters.inbound.api_server import app_file

# The App's content security policy, word for word.
POLICY = ("default-src 'self'; script-src 'self'; style-src 'self'; "
          "img-src 'self' data:; connect-src 'self'; font-src 'self'; "
          "manifest-src 'self'; base-uri 'none'; form-action 'none'; "
          "frame-ancestors 'none'")
IMMUTABLE = "public, max-age=31536000, immutable"

PAGE = b'<!doctype html><title>Theophilus</title><script type="module" ' \
       b'src="/assets/index-B3x9aZ.js"></script>'
SCRIPT = b"console.log('theophilus');"
SECRET = b"0123456789abcdef the memory key, outside the folder"

# Each file of the folder, by its name, and the type it is sent with.
TYPES = {
    "index.html": "text/html; charset=utf-8",
    "assets/index-B3x9aZ.js": "text/javascript; charset=utf-8",
    "assets/index-C4y0Qw.css": "text/css; charset=utf-8",
    "assets/strings-D5z1.json": "application/json; charset=utf-8",
    "manifest.webmanifest": "application/manifest+json; charset=utf-8",
    "assets/logo-E6a2.svg": "image/svg+xml; charset=utf-8",
    "icon-192.png": "image/png",
    "favicon.ico": "image/x-icon",
    "assets/serif-F7b3.woff2": "font/woff2",
    "robots.txt": "text/plain; charset=utf-8",
}


@pytest.fixture
def folder(tmp_path):
    """The App's folder, as the Vite build writes it, beside a secret file
    and a folder outside it, with links of three kinds."""
    app = tmp_path / "app_files"
    (app / "assets" / "nested").mkdir(parents=True)
    for name in TYPES:
        (app / name).write_bytes(f"the file {name}".encode())
    (app / "index.html").write_bytes(PAGE)
    (app / "assets" / "index-B3x9aZ.js").write_bytes(SCRIPT)
    (app / "notes.md").write_text("# not the App's")
    (app / "back\\slash.js").write_bytes(SCRIPT)
    (tmp_path / "secret.txt").write_bytes(SECRET)
    (tmp_path / "outside").mkdir()
    (tmp_path / "outside" / "page.js").write_bytes(SECRET)
    os.symlink(tmp_path / "secret.txt", app / "leak.txt")
    os.symlink("../../secret.txt", app / "assets" / "leak.js")
    os.symlink(tmp_path / "outside", app / "out")
    os.symlink("assets/index-B3x9aZ.js", app / "inside.js")
    return app


@pytest.fixture
def world(folder):
    made = World(app_files=folder)
    yield made
    made.server.stop()


def fetch(server, method, target, host=None, headers=()):
    """Sends a request whose target is exactly target, and gives its
    status, its headers by lower-case name, and its body as bytes."""
    host = host or f"127.0.0.1:{server.address[1]}"
    lines = [f"{method} {target} HTTP/1.0", f"Host: {host}", *headers]
    with socket.create_connection(server.address, timeout=10) as connection:
        connection.sendall("\r\n".join(lines).encode("latin-1")
                           + b"\r\n\r\n")
        received = b""
        while chunk := connection.recv(65536):
            received += chunk
    head, _, body = received.partition(b"\r\n\r\n")
    status_line, *header_lines = head.decode("latin-1").split("\r\n")
    found = {}
    for line in header_lines:
        name, _, value = line.partition(": ")
        found[name.lower()] = value
    return int(status_line.split()[1]), found, body


# The files.


def test_the_page_is_sent_at_the_root_with_its_policy(world):
    status, headers, body = fetch(world.server, "GET", "/")
    assert status == 200 and body == PAGE
    assert headers["content-type"] == "text/html; charset=utf-8"
    assert headers["content-length"] == str(len(PAGE))
    assert headers["cache-control"] == "no-cache"
    assert headers["content-security-policy"] == POLICY
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["referrer-policy"] == "no-referrer"


def test_the_page_by_its_own_name_goes_with_the_same_headers(world):
    by_root = fetch(world.server, "GET", "/")
    by_name = fetch(world.server, "GET", "/index.html")
    assert by_name[0] == 200 and by_name[2] == PAGE
    assert {name: value for name, value in by_name[1].items()
            if name != "date"} == \
        {name: value for name, value in by_root[1].items() if name != "date"}


def test_a_file_under_assets_is_kept_a_year_unchanged(world):
    status, headers, body = fetch(world.server, "GET",
                                  "/assets/index-B3x9aZ.js")
    assert status == 200 and body == SCRIPT
    assert headers["content-type"] == "text/javascript; charset=utf-8"
    assert headers["cache-control"] == IMMUTABLE
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["referrer-policy"] == "no-referrer"
    assert "content-security-policy" not in headers


@pytest.mark.parametrize("name", sorted(TYPES))
def test_each_file_is_sent_with_the_type_of_its_extension(world, name):
    status, headers, body = fetch(world.server, "GET", f"/{name}")
    assert status == 200
    assert headers["content-type"] == TYPES[name]
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["referrer-policy"] == "no-referrer"
    if name != "index.html":
        assert body == f"the file {name}".encode() or name.endswith(".js")


@pytest.mark.parametrize("name", ["manifest.webmanifest", "icon-192.png",
                                  "favicon.ico", "robots.txt"])
def test_a_file_outside_assets_is_asked_for_again_each_time(world, name):
    status, headers, _ = fetch(world.server, "GET", f"/{name}")
    assert status == 200
    assert headers["cache-control"] == "no-cache"
    assert "content-security-policy" not in headers


def test_head_sends_the_headers_alone(world):
    status, headers, body = fetch(world.server, "HEAD", "/")
    assert status == 200 and body == b""
    assert headers["content-length"] == str(len(PAGE))
    assert headers["content-security-policy"] == POLICY


def test_a_query_is_no_part_of_the_path(world):
    status, _, body = fetch(world.server, "GET", "/?source=pwa")
    assert (status, body) == (200, PAGE)
    status, _, body = fetch(world.server, "GET",
                            "/assets/index-B3x9aZ.js?v=2")
    assert (status, body) == (200, SCRIPT)


def test_a_link_that_stays_inside_the_folder_is_followed(world):
    status, headers, body = fetch(world.server, "GET", "/inside.js")
    assert (status, body) == (200, SCRIPT)
    # By where it leads: under assets/.
    assert headers["cache-control"] == IMMUTABLE


def test_a_file_named_with_percent_signs_is_found_by_its_name(world, folder):
    (folder / "assets" / "a b+c.js").write_bytes(SCRIPT)
    status, _, body = fetch(world.server, "GET", "/assets/a%20b+c.js")
    assert (status, body) == (200, SCRIPT)


# The refusals: each is 404, and none sends a byte of the file outside.


REFUSED = {
    "a ..": "/../secret.txt",
    "a .. under assets": "/assets/../../secret.txt",
    "an encoded ..": "/%2e%2e/secret.txt",
    "an encoded .. in capitals": "/assets/%2E%2E/%2E%2E/secret.txt",
    "an encoded .. and slash": "/%2e%2e%2fsecret.txt",
    "a .": "/./index.html",
    # A leading run of slashes the standard library takes as one.
    "an empty name": "/assets//index-B3x9aZ.js",
    "an encoded empty name": "/%2Findex.html",
    "an absolute path": "//etc/passwd",
    "an encoded absolute path": "/%2Fetc%2Fpasswd",
    "an encoded absolute path to the secret": "/%2F..%2Fsecret.txt",
    "a NUL": "/index.html%00",
    "a NUL before an extension": "/notes.md%00.js",
    "an encoded backslash": "/back%5Cslash.js",
    "a backslash": "/back\\slash.js",
    "backslashes up": "/..%5Csecret.txt",
    "a link out to a file": "/leak.txt",
    "a relative link out": "/assets/leak.js",
    "a link out to a folder": "/out/page.js",
    "a folder": "/assets",
    "a folder with its slash": "/assets/",
    "a folder within": "/assets/nested",
    "a trailing slash": "/index.html/",
    "an extension with no type": "/notes.md",
    "an extension in capitals": "/INDEX.HTML",
    "a file that is not there": "/assets/missing-0000.js",
    "a name that is not UTF-8": "/%ff.js",
}


@pytest.mark.parametrize("target", REFUSED.values(), ids=REFUSED.keys())
def test_a_path_that_names_no_file_inside_the_folder_is_404(world, target):
    status, headers, body = fetch(world.server, "GET", target)
    assert status == 404, body
    assert json.loads(body)["error"] == "not_found"
    assert SECRET not in body and SCRIPT not in body and PAGE not in body
    assert headers["content-type"] == "application/json"


def test_the_file_outside_would_be_there_by_each_link(folder):
    # What the refusals stand between: each link leads to the secret.
    assert (folder / "leak.txt").read_bytes() == SECRET
    assert (folder / "assets" / "leak.js").read_bytes() == SECRET
    assert (folder / "out" / "page.js").read_bytes() == SECRET
    assert (folder / ".." / "secret.txt").read_bytes() == SECRET


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE",
                                    "OPTIONS"])
def test_a_file_takes_get_and_head_alone(world, method):
    status, headers, body = fetch(world.server, method, "/")
    assert status == 405
    assert headers["allow"] == "GET, HEAD"
    assert json.loads(body)["error"] == "method_not_allowed"


def test_a_host_not_on_the_list_is_refused_before_any_file(world):
    status, _, body = fetch(world.server, "GET", "/",
                            host="theophilus.attacker.example")
    assert status == 421 and PAGE not in body


def test_a_path_under_api_is_never_a_file(world, folder):
    (folder / "api").mkdir()
    (folder / "api" / "names.js").write_bytes(SCRIPT)
    status, _, body = fetch(world.server, "GET", "/api/names.js")
    assert status == 404
    assert json.loads(body) == {"error": "not_found",
                                "message": "There is no such route."}
    status, _, body = fetch(world.server, "GET", "/api/names")
    assert status == 200 and json.loads(body)["agent"] == "Lark"


def test_with_no_folder_every_path_outside_api_is_404(tmp_path):
    world = World()
    try:
        for target in ("/", "/index.html", "/assets/index-B3x9aZ.js"):
            status, _, body = fetch(world.server, "GET", target)
            assert status == 404
            assert json.loads(body) == {"error": "not_found",
                                        "message": "There is no such route."}
        assert fetch(world.server, "POST", "/")[0] == 404
    finally:
        world.server.stop()


def test_a_file_is_logged_by_one_form_and_never_by_its_path(world):
    world.server.log = FakeLog()
    fetch(world.server, "GET", "/assets/index-B3x9aZ.js")
    fetch(world.server, "GET", "/../secret.txt")
    fetch(world.server, "GET", "/api/names")
    log = requests_logged(world.server.log, 3)
    assert "GET /<app file> 200" in log
    assert "GET /<app file> 404" in log
    assert "GET /api/names 200" in log
    entries = repr(world.server.log.entries)
    assert "index-B3x9aZ" not in entries and "secret" not in entries


# The resolution alone.


def test_an_absolute_form_target_names_the_file_of_its_path(folder):
    assert app_file(folder, "http://127.0.0.1:8642/index.html") == \
        (folder / "index.html").resolve()
    assert app_file(folder, "http://127.0.0.1:8642") is None
    assert app_file(folder, "*") is None


def test_a_folder_that_is_not_there_gives_no_file(tmp_path):
    assert app_file(tmp_path / "not built", "/") is None
