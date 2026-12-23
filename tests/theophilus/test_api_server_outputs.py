"""The files under outputs/ over real HTTP: GET /api/outputs, which lists
them a page at a time from the Workspace alone, through the Files port's
adapter, with no model, no provider and nothing recorded in the memory;
GET /api/files/<id>, which serves a listed file by the ID the list gives
it, held to the rules a listed file is held to; and DELETE
/api/outputs/<path>, which deletes one for good by its path there, and
nothing but a regular file under outputs/, each refusal by its own case. The harness is
test_api_server_files.py's. Every file is made here, and none is of
anybody."""

import os
from urllib.parse import quote

import pytest

from files_support import CSV, MARKDOWN, PDF, png
from log_support import requests_logged
from test_api_server import AT
from test_api_server_files import Files
from theophilus.adapters.inbound.api_server import PDF_POLICY, PHOTO_POLICY
from theophilus.outputs import OUTPUTS_PAGE
from theophilus.ports.files import OUTPUTS, UPLOADS, output_id
from theophilus.ports.memory import Attachment


@pytest.fixture
def workspace(tmp_path):
    made = tmp_path / "Workspace"
    made.mkdir(mode=0o700)
    return made


@pytest.fixture
def world(workspace):
    made = Files(workspace)
    yield made
    made.server.stop()


def written(world, path, data, seconds=1_765_500_000):
    """A file the agent wrote under outputs/, last changed at seconds."""
    where = world.workspace / OUTPUTS / path
    where.parent.mkdir(parents=True, exist_ok=True)
    where.write_bytes(data)
    os.utime(where, (seconds, seconds))
    return output_id(f"{OUTPUTS}/{path}")


def test_a_folder_that_does_not_exist_yet_lists_none(world):
    status, headers, body = world.request("GET", "/api/outputs")
    assert (status, body) == (200, {"files": [], "before": None})
    assert headers["Content-Type"].startswith("application/json")


def test_the_files_are_listed_newest_first_with_the_page_after_them(world):
    written(world, "plan.md", MARKDOWN, 1_765_500_002)
    written(world, "week/fares.csv", CSV, 1_765_500_001)
    status, _, body = world.request("GET", "/api/outputs")
    assert status == 200
    assert body == {"before": None, "files": [
        {"id": output_id(f"{OUTPUTS}/plan.md"), "name": "plan.md",
         "media_type": "text/markdown", "bytes": len(MARKDOWN),
         "width": None, "height": None, "direction": "presented",
         "folder": "", "changed": "2025-12-12T00:40:02+00:00",
         "refused": None},
        {"id": output_id(f"{OUTPUTS}/week/fares.csv"), "name": "fares.csv",
         "media_type": "text/csv", "bytes": len(CSV), "width": None,
         "height": None, "direction": "presented", "folder": "week",
         "changed": "2025-12-12T00:40:01+00:00", "refused": None}]}


def test_more_files_than_a_page_are_reached_by_the_cursor(world):
    for at in range(OUTPUTS_PAGE + 2):
        written(world, f"day-{at:02}.md", MARKDOWN, 1_765_500_000 + at)
    _, _, first = world.request("GET", "/api/outputs")
    assert len(first["files"]) == OUTPUTS_PAGE and first["before"]
    status, _, second = world.request(
        "GET", f"/api/outputs?before={first['before']}")
    assert status == 200 and second["before"] is None
    assert [each["name"] for each in second["files"]] == \
        ["day-01.md", "day-00.md"]


@pytest.mark.parametrize("query", ["before=1", "before=", "before=x.y",
                                   f"before=1.{'0' * 16}&before=2.{'0' * 16}"])
def test_a_cursor_the_server_never_gave_is_refused(world, query):
    status, _, body = world.request("GET", f"/api/outputs?{query}")
    assert (status, body) == (400, {
        "error": "bad_request",
        "message": "This page of files is not one the server gave."})


def test_the_route_is_get_alone(world):
    for method in ("POST", "PUT", "DELETE", "HEAD"):
        status, headers, _ = world.request(method, "/api/outputs",
                                           body={} if method != "HEAD"
                                           and method != "DELETE" else None)
        assert (status, headers["Allow"]) == (405, "GET"), method


def test_a_server_that_keeps_no_files_has_no_such_route(workspace):
    made = Files(workspace)
    made.server.files = None
    try:
        status, _, body = made.request("GET", "/api/outputs")
    finally:
        made.server.stop()
    assert (status, body["error"]) == (404, "not_found")


def test_listing_records_nothing_and_asks_no_model(world):
    written(world, "plan.md", MARKDOWN)
    world.request("GET", "/api/outputs")
    assert (world.memory.attachments, world.memory.messages,
            world.provider.submissions, world.provider.calls) == \
        ([], [], [], [])
    assert requests_logged(world.log) == ["GET /api/outputs 200"]


def test_a_listed_file_is_served_by_its_id_as_a_presented_one(world):
    ident = written(world, "week/plan.md", MARKDOWN)
    os.utime(world.workspace / OUTPUTS / "week" / "plan.md",
             ns=(1, 1_765_500_000_123_456_789))
    status, headers, body = world.fetch(ident)
    tag = f'"{len(MARKDOWN)}-1765500000123456789"'
    assert (status, body) == (200, MARKDOWN)
    assert (headers["Content-Type"], headers["Content-Security-Policy"],
            headers["Cache-Control"], headers["ETag"],
            headers["Content-Disposition"], headers["Content-Length"],
            headers["X-Content-Type-Options"],
            headers["Cross-Origin-Resource-Policy"],
            headers["Referrer-Policy"]) == (
        "text/plain; charset=utf-8", PHOTO_POLICY, "private, no-cache", tag,
        "inline; filename*=UTF-8''plan.md", str(len(MARKDOWN)), "nosniff",
        "same-origin", "no-referrer")
    status, headers, body = world.fetch(ident, {"If-None-Match": tag})
    assert (status, body, headers["ETag"]) == (304, b"", tag)
    assert "Content-Length" not in headers


@pytest.mark.parametrize(("name", "data", "served", "policy"), [
    ("pier.png", png(9, 11), "image/png", PHOTO_POLICY),
    ("tickets.pdf", PDF, "application/pdf", PDF_POLICY),
    ("fares.csv", CSV, "text/plain; charset=utf-8", PHOTO_POLICY)])
def test_a_listed_file_goes_as_its_bytes_are(world, name, data, served,
                                             policy):
    status, headers, body = world.fetch(written(world, name, data))
    assert (status, body, headers["Content-Type"],
            headers["Content-Security-Policy"]) == (200, data, served, policy)


@pytest.mark.parametrize(("data", "status", "kind"), [
    (b"PK\x03\x04\x14\x00\x00\x00", 415, "unsupported_type"),
    (b"\x89PNG\r\n\x1a\n broken", 422, "unreadable")])
def test_a_listed_file_the_rules_refuse_is_refused_as_an_upload_is(
        world, data, status, kind):
    got, _, body = world.request("GET",
                                 f"/api/files/{written(world, 'x.md', data)}")
    assert (got, body["error"]) == (status, kind)


def test_a_file_gone_since_it_was_listed_is_not_found(world):
    ident = written(world, "plan.md", MARKDOWN)
    (world.workspace / OUTPUTS / "plan.md").rename(
        world.workspace / OUTPUTS / "renamed.md")
    status, _, body = world.request("GET", f"/api/files/{ident}")
    assert (status, body["error"]) == (404, "not_found")


def test_a_link_under_outputs_is_never_served(world, tmp_path):
    (tmp_path / "secret.md").write_bytes(b"the key")
    (world.workspace / OUTPUTS).mkdir()
    (world.workspace / OUTPUTS / "secret.md").symlink_to(tmp_path /
                                                         "secret.md")
    status, _, body = world.request(
        "GET", f"/api/files/{output_id(f'{OUTPUTS}/secret.md')}")
    assert (status, body["error"]) == (404, "not_found")


def test_a_file_elsewhere_in_the_workspace_has_no_id_served(world):
    (world.workspace / "notes.md").write_bytes(MARKDOWN)
    status, _, _ = world.request("GET",
                                 f"/api/files/{output_id('notes.md')}")
    assert status == 404


def test_the_log_keeps_the_file_route_by_its_template_alone(world):
    ident = written(world, "plan.md", MARKDOWN)
    world.fetch(ident)
    assert requests_logged(world.log) == ["GET /api/files/<id> 200"]
    assert ident not in repr(world.log.entries)


# Deleting a file under outputs/.


def deleted(world, path, headers=None):
    """DELETEs the file at path under outputs/, its path one segment
    percent-encoded, as the App sends it."""
    return world.request("DELETE", f"/api/outputs/{quote(path, safe='')}",
                         headers=headers)


def test_a_file_is_deleted_for_good_and_listed_no_more(world):
    written(world, "week/plan.md", MARKDOWN)
    written(world, "fares.csv", CSV)
    status, _, body = deleted(world, "week/plan.md")
    assert (status, body) == (200, {"deleted": "week/plan.md"})
    assert not (world.workspace / OUTPUTS / "week" / "plan.md").exists()
    assert os.listdir(world.workspace / OUTPUTS / "week") == []
    assert [each["name"] for each in world.request(
        "GET", "/api/outputs")[2]["files"]] == ["fares.csv"]


def test_a_deletion_is_logged_by_its_path_and_records_nothing(world):
    written(world, "week/plan.md", MARKDOWN)
    deleted(world, "week/plan.md")
    assert requests_logged(world.log) == ["DELETE /api/outputs/<path> 200"]
    [entry] = world.log.named("api_server", "output_deleted")
    assert (entry.level, entry.fields) == (
        "info", {"path": f"{OUTPUTS}/week/plan.md"})
    request, = [each for each in world.log.entries if each.name == "request"]
    assert "plan" not in repr(request)
    assert (world.memory.attachments, world.memory.messages,
            world.provider.submissions) == ([], [], [])


def test_a_card_of_a_file_deleted_is_gone(world):
    # The file the agent presented, and its card in the conversation.
    (world.workspace / OUTPUTS).mkdir()
    (world.workspace / OUTPUTS / "plan.md").write_bytes(MARKDOWN)
    held = world.memory.record_attachment(Attachment(
        "fedcba9876543210", "presented", f"{OUTPUTS}/plan.md", "plan.md",
        "text/markdown", len(MARKDOWN), AT, turn="m-1"))
    assert deleted(world, "plan.md")[0] == 200
    status, _, body = world.request("GET", f"/api/files/{held.id}")
    assert (status, body["error"]) == (410, "gone")


def test_a_file_already_gone_is_gone(world):
    status, _, body = deleted(world, "plan.md")
    assert (status, body) == (410, {"error": "gone",
                                    "message": "This file is no longer "
                                               "there."})
    assert world.log.named("api_server", "output_deleted") == []


def test_a_folder_is_never_deleted(world):
    written(world, "week/plan.md", MARKDOWN)
    status, _, body = deleted(world, "week")
    assert (status, body["error"]) == (400, "not_a_file")
    assert (world.workspace / OUTPUTS / "week" / "plan.md").exists()


def test_a_link_leading_out_is_never_deleted_nor_what_it_names(world,
                                                               tmp_path):
    (tmp_path / "secret.md").write_text("the key")
    (world.workspace / OUTPUTS).mkdir()
    (world.workspace / OUTPUTS / "secret.md").symlink_to(tmp_path /
                                                         "secret.md")
    status, _, body = deleted(world, "secret.md")
    assert (status, body["error"]) == (400, "not_a_file")
    assert (world.workspace / OUTPUTS / "secret.md").is_symlink()
    assert (tmp_path / "secret.md").read_text() == "the key"


def test_a_link_within_outputs_is_never_deleted(world):
    written(world, "plan.md", MARKDOWN)
    (world.workspace / OUTPUTS / "again.md").symlink_to(
        world.workspace / OUTPUTS / "plan.md")
    assert deleted(world, "again.md")[2]["error"] == "not_a_file"
    assert (world.workspace / OUTPUTS / "again.md").is_symlink()


def test_a_file_through_a_folder_linked_out_is_never_deleted(world,
                                                             tmp_path):
    (tmp_path / "elsewhere").mkdir()
    (tmp_path / "elsewhere" / "secret.md").write_text("the key")
    (world.workspace / OUTPUTS).mkdir()
    (world.workspace / OUTPUTS / "linked").symlink_to(tmp_path / "elsewhere")
    assert deleted(world, "linked/secret.md")[2]["error"] == "not_a_file"
    assert (tmp_path / "elsewhere" / "secret.md").exists()


def test_a_sent_file_is_never_deleted_through_an_outputs_that_is_a_link(
        world):
    made = world.uploaded(MARKDOWN, "plan.md")
    stored, = [path for path in world.stored() if path.startswith(UPLOADS)]
    (world.workspace / OUTPUTS).symlink_to(world.workspace / UPLOADS)
    status, _, body = deleted(world, stored.split("/", 1)[1])
    assert (status, body["error"]) == (400, "not_a_file")
    assert world.fetch(made["id"])[0] == 200


@pytest.mark.parametrize("segment", [
    "", "..%2Fnotes.md", "week%2F..%2F..%2Fnotes.md", "%2Fplan.md",
    "plan.md%2F", "week%2F%2Fplan.md", ".", "..", "%2E%2E", "plan%00.md",
    "%ff.md", f"..%2F{UPLOADS}%2Fx.txt"])
def test_a_path_not_of_the_form_is_refused_and_deletes_nothing(world,
                                                               segment):
    written(world, "plan.md", MARKDOWN)
    (world.workspace / "notes.md").write_bytes(MARKDOWN)
    status, _, body = world.request("DELETE", f"/api/outputs/{segment}")
    assert (status, body["error"]) == (400, "bad_request")
    assert (world.workspace / "notes.md").exists()
    assert (world.workspace / OUTPUTS / "plan.md").exists()


def test_a_path_written_with_its_slashes_is_no_route(world):
    written(world, "week/plan.md", MARKDOWN)
    status, _, body = world.request("DELETE", "/api/outputs/week/plan.md")
    assert (status, body["error"]) == (404, "not_found")
    assert (world.workspace / OUTPUTS / "week" / "plan.md").exists()


def test_a_file_that_cannot_be_removed_says_so(world):
    written(world, "plan.md", MARKDOWN)
    os.chmod(world.workspace / OUTPUTS, 0o500)
    try:
        status, _, body = deleted(world, "plan.md")
    finally:
        os.chmod(world.workspace / OUTPUTS, 0o700)
    assert (status, body) == (500, {"error": "not_removed",
                                    "message": "The file could not be "
                                               "removed."})
    assert (world.workspace / OUTPUTS / "plan.md").exists()


def test_a_deletion_from_another_origin_is_refused(world):
    written(world, "plan.md", MARKDOWN)
    status, _, body = deleted(world, "plan.md",
                              {"Origin": "http://evil.example"})
    assert (status, body["error"]) == (403, "origin_refused")
    assert (world.workspace / OUTPUTS / "plan.md").exists()


def test_the_route_of_a_file_deletes_alone(world):
    written(world, "plan.md", MARKDOWN)
    status, headers, _ = world.request("GET", "/api/outputs/plan.md")
    assert (status, headers["Allow"]) == (405, "DELETE")


def test_a_long_path_is_logged_cut_within_the_logs_field(world):
    name = "a" * 240
    path = "/".join([name] * 3)
    written(world, path, MARKDOWN)
    assert deleted(world, path)[0] == 200
    [entry] = world.log.named("api_server", "output_deleted")
    assert len(entry.fields["path"]) == 500
    assert entry.fields["path"].startswith(f"{OUTPUTS}/aaa")
    assert entry.fields["path"].endswith("…")
