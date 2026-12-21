"""The request checks the API server and the Tool server share: the Hosts a
server takes, and a body read by its length, whole or as it arrives,
refused for a reason that each server words in its own table."""

import io
from email.message import Message

import pytest

from theophilus import tool_server
from theophilus.adapters.inbound import api_server
from theophilus.http_guard import (
    JSON_REASONS,
    PIECE,
    SIZED_REASONS,
    BodyRefused,
    allowed_hosts,
    host_allowed,
    json_body,
    sized_body,
    streamed_body,
)


def headers(*pairs):
    message = Message()
    for name, value in pairs:
        message[name] = value
    return message


JSON = ("Content-Type", "application/json")


def test_the_loopback_names_come_alone_only_on_port_80():
    assert allowed_hosts(8642, ["Theo.example"]) == {
        "127.0.0.1:8642", "localhost:8642", "[::1]:8642", "theo.example"}
    assert allowed_hosts(80, ()) == {
        "127.0.0.1:80", "localhost:80", "[::1]:80", "127.0.0.1",
        "localhost", "[::1]"}


@pytest.mark.parametrize("given, allowed", [
    ((("Host", "localhost:8642"),), True),
    ((("Host", " LocalHost:8642 "),), True),
    ((), False),
    ((("Host", "evil.example"),), False),
    ((("Host", "localhost:8642"), ("Host", "localhost:8642")), False),
])
def test_a_request_gives_one_host_from_the_list(given, allowed):
    assert host_allowed(headers(*given), allowed_hosts(8642, ())) is allowed


@pytest.mark.parametrize("table, reasons", [
    (api_server.BODY_REFUSED, JSON_REASONS),
    (api_server.PHOTO_BODY_REFUSED, SIZED_REASONS),
    (api_server.FILE_BODY_REFUSED, SIZED_REASONS),
    (tool_server.BODY_REFUSED, JSON_REASONS)],
    ids=["api", "api photo", "api file", "tool server"])
def test_each_table_words_exactly_the_reasons_its_read_raises(table,
                                                              reasons):
    assert set(table) == set(reasons)


def test_json_body_adds_two_reasons_to_those_of_sized_body():
    assert set(JSON_REASONS) - set(SIZED_REASONS) == {
        "unsupported_media_type", "not_json"}
    assert set(SIZED_REASONS) < set(JSON_REASONS)


@pytest.mark.parametrize("given, body, reason", [
    ((), b"{}", "unsupported_media_type"),
    ((("Content-Type", "text/plain"), ("Content-Length", "2")), b"{}",
     "unsupported_media_type"),
    ((JSON,), b"{}", "length_required"),
    ((JSON, ("Content-Length", "2"), ("Transfer-Encoding", "chunked")),
     b"{}", "length_required"),
    ((JSON, ("Content-Length", "-2")), b"{}", "length_not_a_number"),
    ((JSON, ("Content-Length", "11")), b"{}", "too_large"),
    ((JSON, ("Content-Length", "4")), b"{}", "body_short"),
    ((JSON, ("Content-Length", "3")), b"NaN", "not_json"),
    ((JSON, ("Content-Length", "1")), b"\xff", "not_json"),
])
def test_a_body_is_refused_for_its_reason(given, body, reason):
    with pytest.raises(BodyRefused) as refused:
        json_body(headers(*given), io.BytesIO(body), 10)
    assert (refused.value.reason, refused.value.status) == \
        (reason, JSON_REASONS[reason])


@pytest.mark.parametrize("given, body, reason", [
    ((), b"{}", "length_required"),
    ((("Content-Length", "2"), ("Transfer-Encoding", "chunked")), b"{}",
     "length_required"),
    ((("Content-Length", "-2"),), b"{}", "length_not_a_number"),
    ((("Content-Length", "11"),), b"{}", "too_large"),
    ((("Content-Length", "4"),), b"{}", "body_short"),
])
def test_a_sized_body_is_refused_for_one_of_its_own_reasons(given, body,
                                                            reason):
    with pytest.raises(BodyRefused) as refused:
        sized_body(headers(*given), io.BytesIO(body), 10)
    assert refused.value.reason == reason
    assert reason in SIZED_REASONS


def test_a_body_that_does_not_arrive_in_time_is_refused():
    class Late(io.RawIOBase):
        def readable(self):
            return True

        def readinto(self, buffer):
            raise TimeoutError("timed out")

    with pytest.raises(BodyRefused) as refused:
        sized_body(headers(("Content-Length", "2")),
                   io.BufferedReader(Late()), 10)
    assert refused.value.status == 408


def test_a_body_is_read_by_its_length_alone():
    rfile = io.BytesIO(b'{"a": 1}trailing')
    assert json_body(headers(JSON, ("Content-Length", "8")), rfile, 10) == \
        {"a": 1}
    assert rfile.read() == b"trailing"


# A body read as it arrives.


class Late(io.RawIOBase):
    """A body whose bytes stop coming after given, as a socket times out."""

    def __init__(self, given):
        self.given = given

    def readable(self):
        return True

    def readinto(self, buffer):
        if not self.given:
            raise TimeoutError("timed out")
        count = min(len(buffer), len(self.given))
        buffer[:count] = self.given[:count]
        self.given = self.given[count:]
        return count


class Counted(io.BytesIO):
    """A body that counts what is read of it."""

    def __init__(self, data):
        super().__init__(data)
        self.reads = []

    def read(self, size=-1):
        self.reads.append(size)
        return super().read(size)


@pytest.mark.parametrize("given, reason", [
    ((), "length_required"),
    ((("Content-Length", "2"), ("Transfer-Encoding", "chunked")),
     "length_required"),
    ((("Content-Length", "-2"),), "length_not_a_number"),
    ((("Content-Length", "2.0"),), "length_not_a_number"),
    ((("Content-Length", "11"),), "too_large"),
])
def test_a_streamed_bodys_length_is_refused_before_anything_is_read(given,
                                                                    reason):
    rfile = Counted(b"x" * 11)
    with pytest.raises(BodyRefused) as refused:
        streamed_body(headers(*given), rfile, 10)
    assert refused.value.reason == reason and rfile.reads == []


def test_a_streamed_body_comes_in_pieces_each_whole_but_the_last():
    data = bytes(range(256)) * (PIECE // 128 + 3)
    rfile = Counted(data + b"trailing")
    body = streamed_body(headers(("Content-Length", str(len(data)))), rfile,
                         len(data))
    assert rfile.reads == []
    pieces = list(body)
    assert b"".join(pieces) == data and body.size == len(data)
    assert [len(piece) for piece in pieces] == \
        [PIECE, PIECE, len(data) - 2 * PIECE]
    # Never more than a piece read at once, and nothing past its length.
    assert max(rfile.reads) == PIECE and rfile.read() == b"trailing"


def test_a_streamed_body_that_is_short_or_stops_is_refused_as_it_comes():
    short = streamed_body(headers(("Content-Length", "5")),
                          io.BytesIO(b"abc"), 10)
    with pytest.raises(BodyRefused) as refused:
        list(short)
    assert refused.value.reason == "body_short"
    late = streamed_body(headers(("Content-Length", "5")),
                         io.BufferedReader(Late(b"ab")), 10)
    with pytest.raises(BodyRefused) as refused:
        list(late)
    assert (refused.value.reason, refused.value.status) == \
        ("request_timeout", 408)


def test_draining_a_streamed_body_reads_the_rest_and_never_raises():
    rfile = io.BytesIO(b"x" * (3 * PIECE) + b"trailing")
    body = streamed_body(headers(("Content-Length", str(3 * PIECE))), rfile,
                         3 * PIECE)
    assert len(next(iter(body))) == PIECE
    body.drain()
    assert rfile.read() == b"trailing"
    body.drain()
    for broken in (io.BytesIO(b"ab"), io.BufferedReader(Late(b"ab"))):
        streamed_body(headers(("Content-Length", "5")), broken, 10).drain()
