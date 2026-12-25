"""The gate and the endpoint: which requests are answered at all."""

import json

import pytest

from hudson.inbound import gate
from hudson.inbound.gate import Gate
from support import AGENT_KEY, REVISION, Agent, headers, message, send

ASKED = message("server/discover")
BODY = json.dumps(ASKED).encode()
RIGHT = f"Bearer {AGENT_KEY}"


def told(port, *authorizations, **request):
    """What a request with these keys is answered."""
    return send(port, [each for each in headers(port, ASKED)
                       if each[0] != "Authorization"] +
                [("Authorization", each) for each in authorizations],
                **{"body": BODY, **request})


@pytest.fixture
def port(serve, pad):
    return serve(pad).port


@pytest.mark.parametrize("keys", [
    (), ("",), ("Bearer",), ("Bearer ",), (f"Bearer {'a1' * 32}",),
    (f"Bearer {AGENT_KEY[:-1]}",), (f"{RIGHT}0",), (f"Bearer  {AGENT_KEY}",),
    (f"Bearer {AGENT_KEY.upper()}",), (AGENT_KEY,), (f"Basic {AGENT_KEY}",),
    (f"Bearer,{AGENT_KEY}",), (RIGHT, RIGHT), (RIGHT, "Bearer x"),
    ("Bearer x", RIGHT), (f"{RIGHT}, {RIGHT}",), ("Bearer é",)])
def test_a_request_without_the_one_key_is_401_whatever_it_asks(port, keys):
    keys = [key.encode("latin-1") for key in keys]
    for method, path in [
            *((method, "/mcp") for method in (
                "POST", "GET", "DELETE", "PUT", "OPTIONS", "HEAD")),
            ("GET", "/"), ("POST", "/nowhere"), ("GET", "/mcp/"),
            ("POST", "//mcp"),
            ("GET", "/.well-known/oauth-protected-resource")]:
        status, said, body = told(port, *keys, method=method, path=path)
        assert (status, said["www-authenticate"], body) == \
            (401, "Bearer", b""), (method, path)


@pytest.mark.parametrize("scheme", ["Bearer", "bearer", "BEARER"])
def test_the_key_opens_the_endpoint_in_any_case_of_its_scheme(port, scheme):
    status, _, body = told(port, f"{scheme} {AGENT_KEY}")
    assert status == 200
    assert REVISION in json.loads(body)["result"]["supportedVersions"]


def test_the_key_opens_no_other_path(port):
    assert told(port, RIGHT, path="/nowhere")[0] == 404
    assert told(port, RIGHT, path="/")[0] == 404


def test_each_key_opens_its_own_app_and_no_other():
    """Which the two clients of a later release stand on."""
    import asyncio
    came = []

    def app(name):
        async def answer(scope, receive, send):
            came.append(name)
        return answer

    both = Gate({"a" * 64: app("one"), "b" * 64: app("other")})

    async def ask(key):
        async def send(sent):
            came.append(sent.get("status", ""))
        await both({"type": "http", "headers": [
            (b"authorization", f"Bearer {key}".encode())]}, None, send)
    for key in ("b" * 64, "a" * 64, "c" * 64):
        asyncio.run(ask(key))
    assert came == ["other", "one", 401, ""]


def test_a_key_is_compared_in_constant_time_and_no_other_way(monkeypatch):
    """What tells one key from another is the comparison made for it, which
    each key there is comes to, whatever the ones before it said."""
    keys, compared, says = ("a" * 64, "b" * 64), [], {}

    def compare(one, other):
        compared.append({one, other})
        return says["all"]
    monkeypatch.setattr(gate.hmac, "compare_digest", compare)
    apart = gate.Gate({key: key for key in keys})
    for given, all_of_them, opened in [
            (keys[1], False, None), ("c" * 64, True, keys[0]),
            ("c" * 64, False, None)]:
        compared.clear()
        says["all"] = all_of_them
        assert apart._opened([(b"authorization", f"Bearer {given}".encode())
                              ]) == opened
        assert compared == [{key.encode(), given.encode()} for key in keys]


@pytest.mark.parametrize("host, status", [
    ("127.0.0.1:{port}", 200), ("localhost:{port}", 200),
    ("LOCALHOST:{port}", 200), ("[::1]:{port}", 200),
    ("hudson:8644", 200), ("hudson:{port}", 421), ("127.0.0.1", 421),
    ("127.0.0.1:1", 421), ("evil.example", 421),
    ("evil.example:{port}", 421), ("", 421)])
def test_a_host_that_is_not_listed_is_refused(serve, pad, host, status):
    port = serve(pad, hosts=["hudson:8644"]).port
    sent = [each for each in headers(port, ASKED) if each[0] != "Host"]
    assert send(port, [("Host", host.format(port=port)), *sent],
                BODY)[0] == status


@pytest.mark.parametrize("origin", [
    "http://127.0.0.1:{port}", "http://localhost:{port}", "null",
    "https://evil.example", "app://obsidian.md"])
def test_every_origin_is_refused(port, origin):
    assert send(port, [*headers(port, ASKED),
                       ("Origin", origin.format(port=port))], BODY)[0] == 403


def test_a_refused_host_or_origin_does_nothing(port):
    asked = message("tools/call", {"name": "edit_scratch_pad",
                                   "arguments": {"add": "x"}})
    body = json.dumps(asked).encode()
    for more in ([("Origin", "https://evil.example")], ):
        assert send(port, headers(port, asked) + more, body)[0] == 403
    assert send(port, [("Host", "evil.example"),
                       *headers(port, asked)[1:]], body)[0] == 421
    assert Agent(port).call("read_scratch_pad")["revision"] == 0
