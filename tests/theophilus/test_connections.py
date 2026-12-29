"""Connections, over a real User settings on
a temporary directory: the user's own servers shown with no secret of
theirs; a server added, a local program or a URL, with every rule of its
name and its fields, and removed; the servers a Claude Code configuration
file offers, copied whole; and the account's connectors, the user's choice
or the deployment's."""

import pytest

from theophilus.connections import (
    TOLD,
    ConnectionRefused,
    Connections,
    connectors_on,
    shown,
    shown_url,
)
from theophilus.user_settings import UserSettings

SECRET = "MARKER-7f3a9c"
MAIL = {"type": "stdio", "command": "uvx", "args": ["workspace-mcp"],
        "env": {"GOOGLE_OAUTH_CLIENT_SECRET": SECRET}}
WEATHER = {"type": "http", "url": "https://mcp.example.com/weather",
           "headers": {"Authorization": f"Bearer {SECRET}"}}


class Found:
    """What a Claude Code configuration file offers, as the adapter reads
    it: given, or None, or a failure."""

    def __init__(self, given):
        self.given = given
        self.reads = 0

    def __call__(self):
        self.reads += 1
        if isinstance(self.given, Exception):
            raise self.given
        return self.given


def made(tmp_path, found=None, deployment=True):
    settings = UserSettings(tmp_path)
    return Connections(settings, found=found,
                       deployment=deployment), settings


def refused(call, *args):
    with pytest.raises(ConnectionRefused) as caught:
        call(*args)
    return caught.value


# ------------------------------------------------------------- the names

@pytest.mark.parametrize("name, kind", [
    ("", "name_missing"), ("   ", "name_missing"), (None, "name_missing"),
    ("claude.ai Gmail", "name_connector"), ("Claude.AI", "name_connector"),
    (" claude.aiMail", "name_connector"),
    ("theophilus", "name_tool_server"), ("Theophilus", "name_tool_server"),
    (" THEOPHILUS ", "name_tool_server"),
    ("my notes", "name_form"), ("notes.v2", "name_form"),
    ("n" * 65, "name_form"), ("nötes", "name_form"),
])
def test_each_rule_of_a_name_refuses_with_why(tmp_path, name, kind):
    connections, settings = made(tmp_path)
    error = refused(connections.add_url, name, "https://x.example/mcp")
    assert (error.kind, error.field, str(error)) == \
        (kind, "name", TOLD[kind][1])
    assert settings.read().mcp_servers == []


@pytest.mark.parametrize("name", ["notes", "NOTES", "Notes"])
def test_a_name_another_server_has_is_refused(tmp_path, name):
    connections, settings = made(tmp_path)
    connections.add_url("notes", "https://x.example/mcp")
    error = refused(connections.add_program, name, "npx", [], {})
    assert (error.kind, error.field) == ("name_taken", "name")
    assert len(settings.read().mcp_servers) == 1


def test_a_name_of_letters_digits_hyphens_and_underscores_is_taken(tmp_path):
    connections, settings = made(tmp_path)
    connections.add_url("my_notes-2", "https://x.example/mcp")
    connections.add_url("n" * 64, "https://y.example/mcp")
    assert [entry["name"] for entry in settings.read().mcp_servers] == \
        ["my_notes-2", "n" * 64]


# ------------------------------------------------------- a local program

def test_a_local_program_is_kept_as_claude_code_takes_it(tmp_path):
    connections, settings = made(tmp_path)
    connections.add_program("recipes", "uvx", ["recipes-mcp", "--dir",
                                               "~/Recipes"],
                            {"RECIPES_KEY": SECRET})
    assert settings.read().mcp_servers == [{
        "name": "recipes", "type": "stdio", "command": "uvx",
        "args": ["recipes-mcp", "--dir", "~/Recipes"],
        "env": {"RECIPES_KEY": SECRET}}]


def test_a_program_with_no_variables_keeps_none(tmp_path):
    connections, settings = made(tmp_path)
    connections.add_program("notes", "npx", [], {})
    assert settings.read().mcp_servers == [
        {"name": "notes", "type": "stdio", "command": "npx", "args": []}]


@pytest.mark.parametrize("command, kind", [
    ("", "command_missing"), ("  ", "command_missing"),
    (None, "command_missing"), (["npx"], "command_missing"),
    ("npx\n-y", "command_form"), ("np\x00x", "command_form"),
    ("x" * 4097, "command_form"),
])
def test_a_command_is_one_line_with_something_in_it(tmp_path, command,
                                                    kind):
    connections, _ = made(tmp_path)
    error = refused(connections.add_program, "n", command, [], {})
    assert (error.kind, error.field) == (kind, "command")


@pytest.mark.parametrize("args", ["-y", [1], ["a\x00b"], ["x" * 4097],
                                  ["a"] * 257, None])
def test_arguments_are_a_list_of_strings(tmp_path, args):
    connections, _ = made(tmp_path)
    error = refused(connections.add_program, "n", "npx", args, {})
    assert (error.kind, error.field) == ("args_form", "args")


@pytest.mark.parametrize("env", [
    {"1KEY": "v"}, {"MY-KEY": "v"}, {"": "v"}, {"KEY": 1}, {"KEY": None},
    {"KEY": "a\x00b"}, {"KEY": "x" * 32769}, ["KEY=v"], None,
    {f"K{number}": "v" for number in range(257)},
])
def test_environment_variables_are_names_and_strings(tmp_path, env):
    connections, _ = made(tmp_path)
    error = refused(connections.add_program, "n", "npx", [], env)
    assert (error.kind, error.field) == ("env_form", "env")


def test_no_refusal_holds_what_was_given(tmp_path):
    connections, _ = made(tmp_path)
    for call in (
            lambda: connections.add_program("n", "npx", [], {"1": SECRET}),
            lambda: connections.add_program("n", f"{SECRET}\n", [], {}),
            lambda: connections.add_program(f"{SECRET} x", "npx", [], {}),
            lambda: connections.add_url("n", f"ftp://{SECRET}"),
            lambda: connections.copy(SECRET)):
        error = refused(call)
        assert SECRET not in str(error) and SECRET not in repr(error)


# ----------------------------------------------------------------- a URL

def test_a_url_is_kept_as_an_http_server(tmp_path):
    connections, settings = made(tmp_path)
    connections.add_url("weather", "https://mcp.example.com/weather")
    assert settings.read().mcp_servers == [{
        "name": "weather", "type": "http",
        "url": "https://mcp.example.com/weather"}]


@pytest.mark.parametrize("url", [
    "", "mcp.example.com", "ftp://x.example", "https://", "https:///path",
    "https://x.example/a b", "https://x.example/\n", "https://x:99999/",
    "javascript:alert(1)", None, "https://" + "x" * 2048,
])
def test_a_url_begins_with_https_or_http_and_names_a_host(tmp_path, url):
    connections, _ = made(tmp_path)
    error = refused(connections.add_url, "w", url)
    assert (error.kind, error.field) == ("url_form", "url")


# ------------------------------------------------- what is shown of each

def test_a_program_is_shown_with_its_variables_names_alone(tmp_path):
    connections, _ = made(tmp_path)
    connections.add_program("recipes", "uvx", ["recipes-mcp"],
                            {"RECIPES_KEY": SECRET, "OTHER": SECRET})
    assert connections.servers() == [{
        "name": "recipes", "kind": "program", "command": "uvx",
        "arguments": 1, "scheme": None, "host": None,
        "env": ["RECIPES_KEY", "OTHER"], "left_out": None}]


def test_a_url_is_shown_with_no_user_query_fragment_or_header_value():
    entry = {"name": "w", "type": "sse",
             "url": f"https://me:{SECRET}@mcp.example.com:8443/sse"
                    f"?key={SECRET}#{SECRET}",
             "headers": {"Authorization": SECRET},
             "headersHelper": f"echo {SECRET}"}
    seen = shown(entry)
    assert seen == {"name": "w", "kind": "url", "command": None,
                    "arguments": None, "scheme": "https",
                    "host": "mcp.example.com", "env": []}
    assert SECRET not in repr(seen)


@pytest.mark.parametrize("url, seen", [
    ("https://mcp.example.com/weather", ("https", "mcp.example.com")),
    ("http://127.0.0.1:9000", ("http", "127.0.0.1")),
    ("https://[::1]:9000/mcp", ("https", "[::1]")),
    ("https://x.example/?", ("https", "x.example")),
    ("HTTPS://X.example/#", ("https", "x.example")),
    ("https://x:bad/", ("https", "x")), ("no scheme", (None, None)),
    ("https://[::1/", (None, None)),
])
def test_a_url_as_it_is_shown(url, seen):
    assert shown_url(url) == seen


def test_an_entry_that_is_neither_is_shown_by_its_name_alone():
    assert shown({"name": "odd", "type": "sdk", "env": {"K": SECRET}}) == {
        "name": "odd", "kind": None, "command": None, "arguments": None,
        "scheme": None, "host": None, "env": []}


# ------------------------------------------------------------ removing

def test_a_server_is_removed_by_its_name(tmp_path):
    connections, settings = made(tmp_path)
    connections.add_url("weather", "https://x.example/mcp")
    assert connections.remove("weather") is True
    assert connections.remove("weather") is False
    assert settings.read().mcp_servers == []


# ----------------------------------------------- found in Claude Code

def test_with_no_file_given_nothing_is_offered(tmp_path):
    connections, _ = made(tmp_path)
    assert connections.found() is None


@pytest.mark.parametrize("given", [None, OSError("gone")])
def test_a_file_that_cannot_be_read_offers_nothing(tmp_path, given):
    connections, _ = made(tmp_path, Found(given))
    assert connections.found() is None


def test_what_the_file_offers_is_named_with_its_kind(tmp_path):
    found = Found({"personal-mail": MAIL, "weather": WEATHER})
    connections, _ = made(tmp_path, found)
    assert connections.found() == [
        {"name": "personal-mail", "kind": "program", "command": "uvx",
         "arguments": 1, "scheme": None, "host": None},
        {"name": "weather", "kind": "url", "command": None,
         "arguments": None, "scheme": "https", "host": "mcp.example.com"}]
    assert found.reads == 1


def test_a_server_already_listed_or_with_a_name_the_list_refuses_is_not_offered(
        tmp_path):
    connections, _ = made(tmp_path, Found({
        "weather": WEATHER, "Personal-Mail": MAIL, "claude.ai Mail": MAIL,
        "theophilus": MAIL, "my mail": MAIL}))
    connections.add_url("personal-mail", "https://x.example/mcp")
    assert [each["name"] for each in connections.found()] == ["weather"]


def test_a_copy_takes_the_whole_entry_its_variables_among_them(tmp_path):
    connections, settings = made(tmp_path, Found({"personal-mail": MAIL}))
    connections.copy("personal-mail")
    assert settings.read().mcp_servers == [{"name": "personal-mail", **MAIL}]
    assert connections.found() == []
    assert SECRET not in repr(connections.servers())


def test_a_copy_of_one_no_longer_offered_is_refused(tmp_path):
    found = Found({"personal-mail": MAIL})
    connections, settings = made(tmp_path, found)
    found.given = {}
    error = refused(connections.copy, "personal-mail")
    assert (error.kind, error.field) == ("not_offered", None)
    connections.add_url("weather", "https://x.example/mcp")
    found.given = {"weather": WEATHER}
    assert refused(connections.copy, "weather").kind == "not_offered"
    assert [entry["name"] for entry in settings.read().mcp_servers] == \
        ["weather"]


# ------------------------------------------------- the account's connectors

@pytest.mark.parametrize("deployment", [True, False])
def test_until_the_user_chooses_the_deployments_value_stands(tmp_path,
                                                            deployment):
    connections, settings = made(tmp_path, deployment=deployment)
    assert connections.connectors() == {"on": deployment, "chosen": None,
                                        "deployment": deployment}
    assert connectors_on(settings, deployment) is deployment


@pytest.mark.parametrize("deployment", [True, False])
@pytest.mark.parametrize("on", [True, False])
def test_the_users_choice_stands_over_the_deployments(tmp_path, deployment,
                                                      on):
    connections, settings = made(tmp_path, deployment=deployment)
    connections.set_connectors(on)
    assert connections.connectors() == {"on": on, "chosen": on,
                                        "deployment": deployment}
    assert connectors_on(settings, deployment) is on


# ------------------------------------------------- the name of a module

# A module's ID, and the names of servers of the user's that would be its.
LAMP = "lamp-oil"
ITS_NAMES = ("lamp-oil", "LAMP-Oil", "lamp-oiL")


@pytest.mark.parametrize("name", ITS_NAMES)
def test_a_modules_id_is_refused_as_it_is_added_whichever_way(tmp_path, name):
    settings = UserSettings(tmp_path)
    connections = Connections(settings, reserved=(LAMP,))
    for refusal in (refused(connections.add_url, name, "https://x.example"),
                    refused(connections.add_program, name, "uvx", [], {})):
        assert (refusal.kind, refusal.field) == ("name_module", "name")
        assert str(refusal) == ("This name is reserved for a service "
                                "installed with Theophilus.")
    assert settings.read().mcp_servers == []


@pytest.mark.parametrize("name", ITS_NAMES)
def test_a_modules_id_is_refused_as_it_is_copied_and_is_not_offered(
        tmp_path, name):
    settings = UserSettings(tmp_path)
    connections = Connections(settings, reserved=(LAMP,), found=Found(
        {name: MAIL, "weather": WEATHER}))
    assert [each["name"] for each in connections.found()] == ["weather"]
    assert refused(connections.copy, name).kind == "not_offered"
    assert settings.read().mcp_servers == []


def test_a_server_that_was_there_before_the_module_stays_and_says_why_not_used(
        tmp_path):
    before, settings = made(tmp_path)
    before.add_url("Lamp-Oil", "https://x.example/mcp")
    before.add_url("weather", "https://y.example/mcp")
    connections = Connections(settings, reserved=(LAMP,))
    assert [(each["name"], each["left_out"])
            for each in connections.servers()] == [
        ("Lamp-Oil", "named_like_a_module"), ("weather", None)]
    assert connections.remove("Lamp-Oil") is True
    assert [each["name"] for each in connections.servers()] == ["weather"]
