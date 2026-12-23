"""The files under outputs/ as the App lists them (theophilus.outputs): a
page, newest first by when each was last changed, then by ID, with the
cursor of the next; each as a presented file's object, its type found from
its bytes by the rules a presented file is held to, with its folder under
outputs/, when it changed, and the kind of refusal of one that cannot be
opened; and a listed file opened by its path, for its bytes to be served.
Over the fake of the Files port, and the adapter where a file system is
what is held. Every file is made here, and none is of anybody."""

import os
from datetime import datetime, timedelta, timezone

import pytest

from fakes import FakeFiles
from files_support import CSV, MARKDOWN, PDF, png
from theophilus.adapters.outbound.workspace_files import WorkspaceFiles
from theophilus.file_types import MOST_BYTES, FileRefused, Found
from theophilus.outputs import (
    OUTPUTS_PAGE,
    UnknownPage,
    output_id,
    output_opened,
    outputs_page,
)
from theophilus.ports.files import GONE, NOT_A_FILE, OUTPUTS, Output

AT = datetime(2026, 12, 12, 9, 30, tzinfo=timezone.utc)


def put(files, path, data, minutes=0):
    """Keep a file under outputs/, changed `minutes` after AT."""
    return files.put(f"{OUTPUTS}/{path}", data,
                     changed=AT + timedelta(minutes=minutes))


def nanoseconds(minutes):
    return int((AT + timedelta(minutes=minutes)).timestamp()) * 10 ** 9


@pytest.fixture
def files():
    return FakeFiles()


def opened_of(files):
    """The paths of the files opened under outputs/ from now on, in
    order."""
    opened = []
    opening = files.open_output
    files.open_output = lambda path: opened.append(path) or opening(path)
    return opened


def test_a_page_is_newest_first_each_as_a_presented_files_object(files):
    put(files, "plan.md", MARKDOWN, 1)
    put(files, "week/days/fares.csv", CSV, 3)
    put(files, "pier.png", png(9, 11), 2)
    put(files, "tickets.pdf", PDF, 0)
    page = outputs_page(files)
    assert page["before"] is None
    assert [(each["name"], each["folder"], each["media_type"], each["bytes"],
             each["width"], each["height"]) for each in page["files"]] == [
        ("fares.csv", "week/days", "text/csv", len(CSV), None, None),
        ("pier.png", "", "image/png", len(png(9, 11)), 9, 11),
        ("plan.md", "", "text/markdown", len(MARKDOWN), None, None),
        ("tickets.pdf", "", "application/pdf", len(PDF), None, None)]
    assert page["files"][0] == {
        "id": output_id(f"{OUTPUTS}/week/days/fares.csv"), "name": "fares.csv",
        "media_type": "text/csv", "bytes": len(CSV), "width": None,
        "height": None, "direction": "presented", "folder": "week/days",
        "changed": "2026-12-12T09:33:00+00:00",
        "cursor": f"{nanoseconds(3)}.{page['files'][0]['id']}",
        "refused": None}


def test_a_listed_files_id_is_of_its_path_alone():
    first = output_id(f"{OUTPUTS}/plan.md")
    assert first == output_id(f"{OUTPUTS}/plan.md") and len(first) == 16
    assert len({first, output_id(f"{OUTPUTS}/Plan.md"),
                output_id(f"{OUTPUTS}/week/plan.md")}) == 3


def test_none_are_listed_with_no_outputs(files):
    files.put("uploads/2026-12-12/0123456789abcdef.md", MARKDOWN)
    files.put("notes.md", MARKDOWN)
    assert outputs_page(files) == {"files": [], "before": None}


def test_files_changed_at_the_same_time_are_in_the_order_of_their_ids(files):
    for name in ("a.md", "b.md", "c.md", "d.md"):
        put(files, name, MARKDOWN)
    assert [each["id"] for each in outputs_page(files)["files"]] == \
        sorted(output_id(f"{OUTPUTS}/{name}")
               for name in ("a.md", "b.md", "c.md", "d.md"))


def test_more_files_than_a_page_holds_are_reached_by_its_cursor(files):
    for at in range(OUTPUTS_PAGE + 3):
        put(files, f"day-{at:02}.md", MARKDOWN, at)
    first = outputs_page(files)
    newest = OUTPUTS_PAGE + 2
    assert [each["name"] for each in first["files"]] == \
        [f"day-{at:02}.md" for at in range(newest, 2, -1)]
    last = first["files"][-1]
    assert first["before"] == last["cursor"] == \
        f"{nanoseconds(3)}.{last['id']}"
    second = outputs_page(files, first["before"])
    assert [each["name"] for each in second["files"]] == \
        ["day-02.md", "day-01.md", "day-00.md"]
    assert second["before"] is None


def test_a_page_after_a_cursor_takes_up_a_tie_after_its_file(files):
    for name in ("a.md", "b.md", "c.md"):
        put(files, name, MARKDOWN)
    ids = sorted(output_id(f"{OUTPUTS}/{name}")
                 for name in ("a.md", "b.md", "c.md"))
    after = outputs_page(files, f"{nanoseconds(0)}.{ids[0]}")
    assert [each["id"] for each in after["files"]] == ids[1:]


def test_each_file_has_its_own_cursor_to_the_nanosecond(tmp_path):
    # Three of one second, told apart by what is under the second alone.
    (tmp_path / OUTPUTS).mkdir()
    second = 1_765_500_000 * 10 ** 9
    for name, nanoseconds in (("a.md", 1), ("b.md", 999_999_999),
                              ("c.md", 5)):
        (tmp_path / OUTPUTS / name).write_bytes(MARKDOWN)
        os.utime(tmp_path / OUTPUTS / name, ns=(1, second + nanoseconds))
    adapter = WorkspaceFiles(tmp_path)
    page = outputs_page(adapter)
    assert [(each["name"], each["cursor"]) for each in page["files"]] == [
        (name, f"{second + nanoseconds}.{output_id(f'{OUTPUTS}/{name}')}")
        for name, nanoseconds in (("b.md", 999_999_999), ("c.md", 5),
                                  ("a.md", 1))]
    assert [each["name"] for each in outputs_page(
        adapter, page["files"][0]["cursor"])["files"]] == ["c.md", "a.md"]


def test_exactly_a_page_of_files_leaves_no_cursor(files):
    for at in range(OUTPUTS_PAGE):
        put(files, f"day-{at:02}.md", MARKDOWN, at)
    page = outputs_page(files)
    assert len(page["files"]) == OUTPUTS_PAGE and page["before"] is None


@pytest.mark.parametrize("cursor", [
    "", "1", "abc", f"1.{'0' * 15}", f"1.{'0' * 17}", f"1.{'A' * 16}",
    f"1:{'0' * 16}", f"{'1' * 21}.{'0' * 16}", f" 1.{'0' * 16}"])
def test_a_cursor_not_of_the_form_a_page_gives_is_unknown(files, cursor):
    with pytest.raises(UnknownPage):
        outputs_page(files, cursor)


def test_a_cursor_before_1970_is_of_the_form(files):
    assert outputs_page(files, f"-5.{'0' * 16}") == \
        {"files": [], "before": None}


@pytest.mark.parametrize(("data", "kind"), [
    (b"PK\x03\x04\x14\x00\x00\x00", "unsupported_type"),
    (b"caf\xe9", "unsupported_type"),
    (b"\x89PNG\r\n\x1a\n broken", "unreadable"),
])
def test_a_file_that_cannot_be_opened_says_why_and_has_no_type(files, data,
                                                               kind):
    put(files, "itinerary.docx", data)
    shown, = outputs_page(files)["files"]
    assert (shown["refused"], shown["media_type"], shown["bytes"],
            shown["width"], shown["height"]) == (kind, None, len(data), None,
                                                 None)


def test_a_file_over_the_limit_is_refused_by_its_size_unread(files):
    put(files, "film.txt", b"x")
    listed = files.outputs()
    files.outputs = lambda: tuple(
        Output(each.path, MOST_BYTES + 1, each.changed) for each in listed)
    opened = opened_of(files)
    shown, = outputs_page(files)["files"]
    assert (shown["refused"], shown["bytes"], opened) == \
        ("too_large", MOST_BYTES + 1, [])


def test_a_file_over_the_limit_is_refused_as_it_is_opened(files):
    put(files, "film.txt", b"x" * (MOST_BYTES + 1))
    with pytest.raises(FileRefused) as refused:
        output_opened(files, f"{OUTPUTS}/film.txt")
    assert refused.value.kind == "too_large"


def test_a_name_no_file_may_have_is_refused_unread(files):
    put(files, "plan\x07.md", MARKDOWN)
    shown, = outputs_page(files)["files"]
    assert shown["refused"] == "bad_name" and shown["name"] == "plan\x07.md"


def test_a_file_gone_between_its_listing_and_its_reading_is_left_out(files):
    put(files, "plan.md", MARKDOWN, 1)
    put(files, "gone.md", MARKDOWN, 2)
    reading = files.open_output
    files.open_output = lambda path: GONE if path.endswith("gone.md") else \
        reading(path)
    assert [each["name"] for each in outputs_page(files)["files"]] == \
        ["plan.md"]


def test_only_the_files_of_the_page_are_read_each_once(files):
    for at in range(OUTPUTS_PAGE + 5):
        put(files, f"day-{at:02}.md", MARKDOWN, at)
    opened = opened_of(files)
    outputs_page(files)
    assert len(opened) == len(set(opened)) == OUTPUTS_PAGE
    assert f"{OUTPUTS}/day-00.md" not in opened


def test_a_listed_file_is_opened_by_its_path_at_its_start(files):
    put(files, "week/pier.png", png(9, 11))
    opened, found, name = output_opened(files, f"{OUTPUTS}/week/pier.png")
    with opened.stream as stream:
        assert stream.read() == png(9, 11)
    assert (found, name) == (Found("image/png", len(png(9, 11)), 9, 11),
                             "pier.png")


def test_a_path_no_file_under_outputs_has_opens_none(files):
    put(files, "week/plan.md", MARKDOWN)
    files.put("notes.md", MARKDOWN)
    assert output_opened(files, f"{OUTPUTS}/plan.md") == GONE
    assert output_opened(files, f"{OUTPUTS}/week") == NOT_A_FILE
    assert output_opened(files, "notes.md") == NOT_A_FILE


def test_a_listed_file_refused_by_its_bytes_is_closed_as_it_is_refused(
        files):
    put(files, "itinerary.docx", b"PK\x03\x04\x00")
    streams = []
    opening = files.open_output

    def kept(path):
        opened = opening(path)
        streams.append(opened.stream)
        return opened
    files.open_output = kept
    with pytest.raises(FileRefused) as refused:
        output_opened(files, f"{OUTPUTS}/itinerary.docx")
    assert refused.value.kind == "unsupported_type"
    assert [stream.closed for stream in streams] == [True]


def test_the_adapter_serves_what_it_lists_and_follows_no_link(tmp_path):
    workspace = tmp_path / "Workspace"
    (workspace / OUTPUTS).mkdir(parents=True)
    (workspace / OUTPUTS / "plan.md").write_bytes(MARKDOWN)
    (tmp_path / "secret.md").write_bytes(b"the key")
    (workspace / OUTPUTS / "secret.md").symlink_to(tmp_path / "secret.md")
    adapter = WorkspaceFiles(workspace)
    assert [each["name"] for each in outputs_page(adapter)["files"]] == \
        ["plan.md"]
    opened, _, _ = output_opened(adapter, f"{OUTPUTS}/plan.md")
    with opened.stream as stream:
        assert stream.read() == MARKDOWN
    assert output_opened(adapter, f"{OUTPUTS}/secret.md") == NOT_A_FILE
