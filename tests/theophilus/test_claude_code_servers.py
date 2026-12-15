"""The MCP servers a Claude Code configuration file holds
at the user's scope, read by the outbound adapter ClaudeCodeServers from a
file of the test's own, when asked, and never written. With a file that is
missing, unreadable or not what is expected, there is nothing to offer,
and nothing fails; and an entry Claude Code would not take as it stands is
not given."""

import json
import os

import pytest

from theophilus.adapters.outbound.claude_code_servers import (
    LIMIT,
    ClaudeCodeServers,
    taken_as_it_stands,
)

MAIL = {"type": "stdio", "command": "uvx",
        "args": ["workspace-mcp", "--single-user"],
        "env": {"GOOGLE_OAUTH_CLIENT_SECRET": "s3cret"}}
WEATHER = {"type": "http", "url": "https://mcp.example.com/weather",
           "headers": {"Authorization": "Bearer t0ken"}}


def written(tmp_path, data):
    path = tmp_path / ".claude.json"
    path.write_text(data if isinstance(data, str) else json.dumps(data))
    return path


def test_the_user_scope_servers_are_given_in_the_files_order(tmp_path):
    path = written(tmp_path, {
        "numStartups": 4,
        "mcpServers": {"personal-mail": MAIL, "weather": WEATHER},
        "projects": {"/some/folder": {"mcpServers": {"local": MAIL}}}})
    found = ClaudeCodeServers(path).read()
    assert list(found) == ["personal-mail", "weather"]
    assert found["personal-mail"] == MAIL
    assert found["weather"] == WEATHER


def test_a_file_with_no_servers_gives_none_to_offer(tmp_path):
    assert ClaudeCodeServers(written(tmp_path, {"projects": {}})).read() == {}


@pytest.mark.parametrize("data", [
    "not json", "[]", "null", json.dumps({"mcpServers": []}),
    json.dumps({"mcpServers": "x"}), "﻿{}",
])
def test_a_file_not_as_expected_reads_as_nothing(tmp_path, data):
    assert ClaudeCodeServers(written(tmp_path, data)).read() is None


def test_a_missing_file_reads_as_nothing(tmp_path):
    assert ClaudeCodeServers(tmp_path / "none.json").read() is None


def test_a_folder_reads_as_nothing(tmp_path):
    assert ClaudeCodeServers(tmp_path).read() is None


def test_a_file_that_cannot_be_read_reads_as_nothing(tmp_path):
    path = written(tmp_path, {"mcpServers": {"m": MAIL}})
    path.chmod(0)
    try:
        if os.access(path, os.R_OK):
            pytest.skip("the test runs as an account that reads anything")
        assert ClaudeCodeServers(path).read() is None
    finally:
        path.chmod(0o600)


def test_a_file_larger_than_the_limit_reads_as_nothing(tmp_path):
    path = written(tmp_path, json.dumps({"mcpServers": {"m": MAIL},
                                         "pad": "x" * LIMIT}))
    assert ClaudeCodeServers(path).read() is None


def test_a_link_to_the_file_is_followed(tmp_path):
    path = written(tmp_path, {"mcpServers": {"m": MAIL}})
    link = tmp_path / "linked.json"
    link.symlink_to(path)
    assert ClaudeCodeServers(link).read() == {"m": MAIL}


def test_the_file_is_never_written(tmp_path):
    path = written(tmp_path, {"mcpServers": {"m": MAIL}})
    before = (path.read_bytes(), path.stat().st_mtime_ns,
              path.stat().st_mode)
    for _ in range(3):
        ClaudeCodeServers(path).read()
    assert (path.read_bytes(), path.stat().st_mtime_ns,
            path.stat().st_mode) == before
    assert sorted(os.listdir(tmp_path)) == [".claude.json"]


@pytest.mark.parametrize("entry", [
    {"command": "npx"},
    {"type": "stdio", "command": "npx", "args": [], "env": {},
     "timeout": 5000, "alwaysLoad": False},
    {"type": "http", "url": "https://x.example/mcp"},
    {"type": "streamable-http", "url": "https://x.example/mcp"},
    {"type": "sse", "url": "https://x.example/sse", "headers": {"A": "b"}},
    {"type": "ws", "url": "wss://x.example/ws"},
    {"type": "http", "url": "https://x.example/mcp",
     "headersHelper": "/opt/bin/headers.sh"},
], ids=["no type", "every program field", "http", "streamable-http", "sse",
        "ws", "headers helper"])
def test_an_entry_claude_code_takes_as_it_stands_is_given(entry):
    assert taken_as_it_stands(entry)


@pytest.mark.parametrize("entry", [
    {"type": "sdk", "name": "x"},
    {"type": "stdio"},
    {"type": "stdio", "command": ""},
    {"type": "stdio", "command": "npx", "args": "-y"},
    {"type": "stdio", "command": "npx", "args": [1]},
    {"type": "stdio", "command": "npx", "env": {"A": 1}},
    {"type": "stdio", "command": "npx", "cwd": "/tmp"},
    {"type": "stdio", "command": "npx", "url": "https://x.example"},
    {"type": "http"},
    {"type": "http", "url": "https://x.example", "oauth": {"clientId": "c"}},
    {"type": "http", "url": "https://x.example", "headers": ["A: b"]},
    {"type": "http", "url": "https://x.example", "timeout": "5"},
    {"type": "http", "url": "https://x.example", "timeout": True},
    {"type": "http", "url": "https://x.example", "alwaysLoad": "yes"},
    {"type": "stdio", "command": "${HOME}/bin/mcp"},
    {"type": "stdio", "command": "npx", "args": ["--key", "${KEY}"]},
    {"type": "stdio", "command": "npx", "env": {"KEY": "${KEY:-x}"}},
    {"type": "http", "url": "https://${HOST}/mcp"},
    {"type": "http", "url": "https://x.example",
     "headers": {"Authorization": "Bearer ${TOKEN}"}},
    "npx",
    None,
], ids=["sdk", "no command", "empty command", "arguments not a list",
        "an argument not a string", "a value not a string", "cwd",
        "a program with a url", "no url", "oauth", "headers not an object",
        "timeout a string", "timeout true", "alwaysLoad a string",
        "expanded command", "expanded argument", "expanded variable",
        "expanded url", "expanded header", "a string", "null"])
def test_an_entry_it_would_not_take_as_it_stands_is_not_given(entry):
    assert not taken_as_it_stands(entry)


def test_only_what_is_taken_is_given(tmp_path):
    path = written(tmp_path, {"mcpServers": {
        "mail": MAIL, "made-up": {"type": "sdk"},
        "oauthed": {"type": "http", "url": "https://x.example",
                    "oauth": {"callbackPort": 8080}}}})
    assert list(ClaudeCodeServers(path).read()) == ["mail"]
