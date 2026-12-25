"""The API server: the paths and headers a browser, or a page, or anything
on the machine could send for the App's files, beyond those
test_api_server_app_files.py tries; the refusals of the names; a retry from
another origin; and the listing while a reply's events drain. Each test
states what the server does."""

import json
import os
import secrets
import socket
import sys

import pytest

from fakes import FakeSecretStore
from test_api_server import World
from test_api_server_app_files import (
    PAGE,
    POLICY,
    SCRIPT,
    SECRET,
    fetch,
    folder,  # noqa: F401 (a fixture)
    world,  # noqa: F401 (a fixture)
)
from theophilus.adapters.outbound.mind_palace import MindPalaceMemory
from theophilus.ports.secret_store import MemoryKey


def raw(server, data: bytes) -> bytes:
    """Sends bytes as they are, and gives all that comes back."""
    with socket.create_connection(server.address, timeout=10) as connection:
        connection.sendall(data)
        received = b""
        while chunk := connection.recv(65536):
            received += chunk
    return received


MORE_REFUSED = {
    "a .. encoded twice": "/%252e%252e/secret.txt",
    "a slash encoded twice": "/..%252fsecret.txt",
    "a .. half encoded": "/.%2e/secret.txt",
    "a .. half encoded the other way": "/%2e./secret.txt",
    "a .. with an encoded backslash and a ..": "/%2e%2e%5c%2e%2e%5csecret.txt",
    "a .. in overlong UTF-8": "/%c0%ae%c0%ae/secret.txt",
    "a .. in fullwidth dots": "/%ef%bc%8e%ef%bc%8e/secret.txt",
    "a NUL encoded twice": "/index.html%2500",
    "a bare ..": "/..",
    "an encoded bare ..": "/%2e%2e",
    "an encoded . under assets": "/assets/%2e",
    "a run of slashes within": "/assets///index-B3x9aZ.js",
    "an absolute path to the secret's folder": "/%2Ftmp",
    "a trailing dot": "/index.html.",
    "a trailing space": "/index.html%20",
    "a trailing encoded dot": "/index.html%2e",
    "a stream name": "/index.html::$DATA",
    "a very long name": "/" + "a" * 5000 + ".js",
    "a very deep path": "/" + "a/" * 2000 + "x.js",
    "a link loop": "/loop.js",
}


@pytest.fixture
def looped(folder):  # noqa: F811
    os.symlink("loop.js", folder / "loop.js")
    return folder


@pytest.mark.parametrize("target", MORE_REFUSED.values(),
                         ids=MORE_REFUSED.keys())
def test_more_paths_that_name_no_file_inside_are_404(looped, world, target):  # noqa: F811
    status, headers, body = fetch(world.server, "GET", target)
    assert status == 404, (status, body[:200])
    assert SECRET not in body and PAGE not in body and SCRIPT not in body


PAGE_NAME = "index.html"


@pytest.mark.parametrize("target", ["/INDEX.html", "/Index.html",
                                    "/index.html?x=/../secret.txt",
                                    "/?", "/%69ndex.html"])
def test_the_page_by_any_name_that_reaches_it_has_the_policy(
        folder, world, target):  # noqa: F811
    name = target.removeprefix("/")
    if name.lower() == PAGE_NAME and not (folder / name).exists():
        pytest.skip(f"this file system keeps {name} apart from {PAGE_NAME}, "
                    "where that of macOS takes one for the other")
    status, headers, body = fetch(world.server, "GET", target)
    assert status == 200 and body == PAGE
    assert headers["content-security-policy"] == POLICY
    assert headers["cache-control"] == "no-cache"


def test_the_page_by_a_link_of_another_extension_has_the_policy(
        folder, world):  # noqa: F811
    os.symlink("index.html", folder / "page.txt")
    status, headers, body = fetch(world.server, "GET", "/page.txt")
    assert status == 200 and body == PAGE
    assert headers["content-type"] == "text/html; charset=utf-8"
    assert headers["content-security-policy"] == POLICY


@pytest.mark.parametrize("target", ["/", "/assets/index-B3x9aZ.js",
                                    "/manifest.webmanifest"])
def test_head_gives_the_headers_of_get_and_no_body(world, target):  # noqa: F811
    got = fetch(world.server, "GET", target)
    head = fetch(world.server, "HEAD", target)
    assert head[0] == got[0] == 200 and head[2] == b""
    strip = {"date"}
    assert {k: v for k, v in head[1].items() if k not in strip} == \
        {k: v for k, v in got[1].items() if k not in strip}


def test_a_range_is_ignored_and_the_whole_file_sent(world):  # noqa: F811
    status, headers, body = fetch(world.server, "GET", "/",
                                  headers=["Range: bytes=0-3"])
    assert status == 200 and body == PAGE
    assert headers["content-security-policy"] == POLICY


def test_a_host_refused_comes_before_any_file_by_every_method(world):  # noqa: F811
    for method in ("GET", "HEAD"):
        status, _, body = fetch(world.server, method, "/index.html",
                                host="evil.example")
        assert status == 421 and PAGE not in body


def test_two_hosts_are_refused_before_any_file(world):  # noqa: F811
    port = world.server.address[1]
    status, _, body = fetch(world.server, "GET", "/",
                            headers=[f"Host: 127.0.0.1:{port}"])
    assert status == 421 and PAGE not in body


def test_an_absolute_form_target_serves_whatever_its_authority(
        world):  # noqa: F811
    # RFC 9112 3.2.2: a server that takes the absolute form takes the
    # target's authority and ignores Host. Here Host is checked and the
    # authority ignored, so a foreign authority is served. No browser
    # sends this form to an origin server, so it opens nothing a page
    # can reach.
    status, headers, body = fetch(world.server, "GET",
                                  "http://evil.example/index.html")
    assert status == 200 and body == PAGE
    assert headers["content-security-policy"] == POLICY


def test_an_svg_goes_with_no_policy(world):  # noqa: F811
    # An SVG opened as a document runs its own script, from this origin.
    # The App's SVGs are build output, so nothing in them is an
    # attacker's; the page alone carries the policy, as the contract says.
    status, headers, _ = fetch(world.server, "GET", "/assets/logo-E6a2.svg")
    assert status == 200
    assert headers["content-type"] == "image/svg+xml; charset=utf-8"
    assert "content-security-policy" not in headers


@pytest.mark.xfail(
    sys.version_info < (3, 14), strict=True, reason="before Python 3.14 the "
    "standard library answers a request line it refuses with its page alone, "
    "with no status line and no header before it")
def test_the_standard_librarys_error_page_is_html_with_no_policy(
        world):  # noqa: F811
    # A request line that the standard library refuses itself is answered
    # with its own HTML page, before the Host check and outside the
    # server's JSON shape. Its text is escaped, so nothing of the request
    # runs in it.
    received = raw(world.server, b"GET / HTTP/9.9\r\nHost: x\r\n\r\n")
    head, _, body = received.partition(b"\r\n\r\n")
    assert b" 505 " in head.split(b"\r\n")[0]
    assert b"Content-Type: text/html" in head
    assert b"Content-Security-Policy" not in head
    assert b"<html" in body.lower() or b"<!doctype" in body.lower()


def test_names_with_one_key_are_refused_in_namings_own_words(
        tmp_path):
    # Two names with one key are refused by Naming itself, before
    # the memory is asked, in its own words and with no field, since the
    # refusal is about both; no sentence of Mind Palace's reaches the App.
    memory = MindPalaceMemory(tmp_path / "memory", FakeSecretStore(
        MemoryKey(secrets.token_hex(32))))
    world = World(memory=memory)
    try:
        status, _, body = world.request(
            "PUT", "/api/names", {"agent": "Lark", "user": " LARK "})
        assert status == 400
        assert body == {
            "error": "names_refused",
            "message": "the agent's name and the user's name are one name "
                       "once case, white space and the forms of a character "
                       "are set aside: give two different names"}
    finally:
        world.server.stop()
        memory.close()


def test_a_retry_from_a_foreign_origin_is_refused_before_its_body(tmp_path):
    calls = []
    world = World(failed_consolidations=lambda: (),
                  retry_consolidation=lambda s: calls.append(s) or True)
    try:
        status, _, body = world.request(
            "POST", "/api/unsaved-sessions/s-1/retry", {},
            headers={"Origin": "http://evil.example"})
        assert status == 403 and calls == []
        status, headers, _ = world.request("HEAD", "/api/unsaved-sessions")
        assert status == 405 and headers["Allow"] == "GET"
    finally:
        world.server.stop()



def test_a_reply_is_listed_with_its_own_numbers_during_the_drain():
    # The numbers are held as soon as the Chat turn returns, before
    # the permission events are drained, which may wait up to the socket's
    # timeout. A read during the drain, from another device or a page that
    # wakes, lists the new reply with its own numbers.
    from test_api_server_context_bar import FIRST, SECOND
    seen = []
    holder = {}

    class Draining:
        """Guardrails as the server sees it: the read is made while the
        turn's permission events are drained."""

        def watch(self, deliver):
            def unwatch(drain=None):
                data = holder["world"].request("GET", "/api/messages")[2]
                seen.append((data["messages"][0]["text"],
                             data["context_tokens"]))
                return True
            return unwatch

    world = World([FIRST, SECOND], permissions=Draining())
    holder["world"] = world
    try:
        world.send("Book the train to Florence.", "m-1")
        world.send("And the hotel.", "m-2")
        assert seen == [(FIRST.text, 21588), (SECOND.text, 23110)]
    finally:
        world.server.stop()


def test_beyond_the_listing_a_session_off_the_list_is_retried(
        tmp_path, monkeypatch):
    # The contract: 404 unknown_session for a session not on the list at
    # that moment. The retry finds the session by consolidation_of, not by
    # the list, so beyond the listing's limit it retries a session the
    # list does not give. Harmless to the user, who cannot see it to
    # press; it is the port's own sentence, "False ... for a session that
    # failed_consolidations would not give", that does not hold.
    from test_failed_consolidations import failed, real
    from theophilus.adapters.outbound import mind_palace as adapter
    memory = real(tmp_path / "memory")
    try:
        failed(memory, "s-1")
        failed(memory, "s-2")
        monkeypatch.setattr(adapter, "TASK_LIMIT", 1)
        assert [found.session for found in memory.failed_consolidations()] \
            == ["s-2"]
        assert memory.retry_consolidation("s-1") is True
    finally:
        memory.close()
