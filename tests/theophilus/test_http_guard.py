"""The request checks the API server and the Tool server share: the Hosts a
server takes, and a body read by its length, refused for a reason that
each server words in its own table."""

import io
from email.message import Message

import pytest

from theophilus import tool_server
from theophilus.adapters.inbound import api_server
from theophilus.http_guard import (
    JSON_REASONS,
    SIZED_REASONS,
    BodyRefused,
    allowed_hosts,
    host_allowed,
    json_body,
    sized_body,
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
    (tool_server.BODY_REFUSED, JSON_REASONS)],
    ids=["api", "api photo", "tool server"])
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
