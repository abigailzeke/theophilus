"""The composition root's wiring for the App: the folder of the App's files
the API server is given, or none; the memory's sessions whose
consolidation has failed and their retry, which wakes the Worker; and the
whole path of a session whose first task fails twice, is listed, is
retried at the user's press and is then taken into the memory, with
nothing faked but the Model. Then the package's own files: the App's
folder as package data in pyproject.toml, and ignored by git
(docs/theophilus.md, 5.1 and 5.3; docs/mind-palace.md, 8.4 and 8.5)."""

import tomllib
from datetime import datetime
from pathlib import Path

import pytest

import theophilus as package
from test_composition import Spied, placed, request
from test_composition_wrap_up import named
from test_wrap_up_whole_path import FIRST, ModelRunner, canned, said, settled
from theophilus.composition import APP_FILES, Theophilus, built_app

ROOT = Path(__file__).resolve().parents[2]
PAGE = b"<!doctype html><title>Theophilus</title>"


@pytest.fixture
def started():
    """Starts a Theophilus, and stops each one started."""
    made = []

    def start(config, **given):
        theophilus = Theophilus(config, **given)
        theophilus.start()
        made.append(theophilus)
        return theophilus

    yield start
    for theophilus in made:
        theophilus.stop()


def page(server_address, path="/"):
    import http.client
    connection = http.client.HTTPConnection(*server_address, timeout=10)
    connection.request("GET", path)
    response = connection.getresponse()
    body = response.read()
    connection.close()
    return response.status, body


# The App's files.


def test_the_apps_folder_is_beside_the_packages_own_modules():
    assert APP_FILES == Path(package.__file__).resolve().parent / "app_files"


def test_a_folder_that_holds_the_page_is_the_apps(tmp_path):
    (tmp_path / "app_files").mkdir()
    assert built_app(tmp_path / "app_files") is None
    (tmp_path / "app_files" / "index.html").write_bytes(PAGE)
    assert built_app(tmp_path / "app_files") == tmp_path / "app_files"


def test_no_folder_and_a_folder_named_for_the_page_are_not_the_apps(
        tmp_path):
    assert built_app(tmp_path / "not built") is None
    (tmp_path / "odd" / "index.html").mkdir(parents=True)
    assert built_app(tmp_path / "odd") is None


def test_a_start_with_the_app_built_serves_it(tmp_path, started):
    folder = tmp_path / "app_files"
    folder.mkdir()
    (folder / "index.html").write_bytes(PAGE)
    theophilus = started(placed(tmp_path / "home"), app_files=folder)
    assert theophilus.api.app_files == folder
    assert page(theophilus.api.address) == (200, PAGE)


def test_a_start_with_the_app_not_built_serves_no_file(tmp_path, started):
    folder = tmp_path / "app_files"
    folder.mkdir()
    (folder / "manifest.webmanifest").write_text("{}")
    theophilus = started(placed(tmp_path / "home"), app_files=folder)
    assert theophilus.api.app_files is None
    assert page(theophilus.api.address, "/manifest.webmanifest")[0] == 404
    assert request(theophilus, "GET", "/api/names")[0] == 200


# A session whose consolidation has failed.


def test_the_api_server_is_given_the_memorys_list_and_retry(tmp_path):
    theophilus = Theophilus(placed(tmp_path))
    log = []
    Spied(theophilus.memory, ["failed_consolidations",
                              "retry_consolidation"], log)
    theophilus.start()
    try:
        assert request(theophilus, "GET", "/api/unsaved-sessions") == \
            (200, {"sessions": []})
        assert request(theophilus, "POST",
                       "/api/unsaved-sessions/s-1/retry", {}) == \
            (404, {"error": "unknown_session",
                   "message": "No failed memory update has that ID now."})
    finally:
        theophilus.stop()
    assert log == [("failed_consolidations",), ("retry_consolidation", "s-1")]


def test_a_retry_refused_wakes_nothing(tmp_path, started):
    theophilus = started(placed(tmp_path))
    log = []
    Spied(theophilus.worker, ["wake"], log)
    request(theophilus, "POST", "/api/unsaved-sessions/s-1/retry", {})
    assert log == []


class Refusing:
    """The Model's answers, refused by the memory as often as it is told,
    and then canned's."""

    def __init__(self, refusals):
        self.refusals = refusals

    def __call__(self, prompt, schema):
        if self.refusals:
            self.refusals -= 1
            return {"new_entities": "none", "episodes": []}
        return canned(prompt, schema)


def test_a_session_that_failed_is_listed_and_taken_in_at_the_users_press(
        tmp_path, started):
    config = placed(tmp_path)
    named(config)
    theophilus = started(config, runner=ModelRunner(answer=Refusing(2)))
    said(theophilus, "m-1", FIRST)
    session = request(theophilus, "GET", "/api/messages")[1]["session"]
    request(theophilus, "POST", "/api/new-session", {})
    assert settled(theophilus, [("extract", "failed")]) == \
        [("extract", "failed")]

    status, listed = request(theophilus, "GET", "/api/unsaved-sessions")
    assert status == 200
    [unsaved] = listed["sessions"]
    assert unsaved["id"] == session
    [(begun,)] = theophilus.memory._memory()._query(
        "SELECT begun FROM consolidations")
    assert unsaved["wrapped_up_at"] == datetime.fromisoformat(
        begun).isoformat(timespec="seconds")

    log = []
    Spied(theophilus.worker, ["wake"], log)
    assert request(theophilus, "POST",
                   f"/api/unsaved-sessions/{session}/retry", {}) == \
        (200, {"id": session})
    assert log == [("wake",)]
    assert settled(theophilus, [("extract", "done"), ("decide", "done")]) \
        == [("extract", "done"), ("decide", "done")]
    assert request(theophilus, "GET", "/api/unsaved-sessions") == \
        (200, {"sessions": []})


# The package's own files.


def test_the_apps_folder_is_package_data_and_ignored_by_git():
    with open(ROOT / "pyproject.toml", "rb") as file:
        project = tomllib.load(file)
    build = project["tool"]["hatch"]["build"]
    assert build["artifacts"] == ["src/theophilus/app_files/"]
    assert "src/theophilus" in build["targets"]["wheel"]["packages"]
    ignored = (ROOT / ".gitignore").read_text().splitlines()
    assert "src/theophilus/app_files/" in ignored
    assert "src/theophilus/api/page/" not in ignored


# Naming.


def test_naming_is_given_the_names_saved_to_tell_which_is_taken(tmp_path):
    theophilus = Theophilus(placed(tmp_path))
    assert theophilus.naming.__wrapped__.keywords["names"] == \
        theophilus._names
