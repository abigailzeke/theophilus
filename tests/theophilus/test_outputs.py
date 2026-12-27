"""The files under outputs/ as the App lists them (theophilus.outputs): a
page, newest first by when each was last changed, then by ID, with the
cursor of the next; each as a presented file's object, its type found from
its bytes by the rules a presented file is held to, with its folder under
outputs/, when it changed, and the kind of refusal of one that cannot be
opened; a listed file opened by its path, for its bytes to be served; and
what the bytes of one of the newest, or of the one at a path, are, or why it
is not opened.
Over the fake of the Files port, and the adapter where a file system is
what is held. Every file is made here, and none is of anybody."""

import os
from datetime import datetime, timedelta, timezone

import pytest

from fakes import FakeFiles
from files_support import CSV, MARKDOWN, PDF, png, png_of
from theophilus.adapters.outbound.workspace_files import WorkspaceFiles
from theophilus.file_types import (
    MOST_BYTES,
    PICTURE_BYTES,
    PICTURE_SIDE,
    Found,
)
from theophilus import outputs
from theophilus.outputs import OUTPUTS_PAGE, Outputs, UnknownPage, output_id
from theophilus.ports.files import (
    GONE,
    NOT_A_FILE,
    NOT_READ,
    OUTPUTS,
    Output,
)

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
    page = Outputs(files).page()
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
    assert Outputs(files).page() == {"files": [], "before": None}


def test_files_changed_at_the_same_time_are_in_the_order_of_their_ids(files):
    for name in ("a.md", "b.md", "c.md", "d.md"):
        put(files, name, MARKDOWN)
    assert [each["id"] for each in Outputs(files).page()["files"]] == \
        sorted(output_id(f"{OUTPUTS}/{name}")
               for name in ("a.md", "b.md", "c.md", "d.md"))


def test_more_files_than_a_page_holds_are_reached_by_its_cursor(files):
    for at in range(OUTPUTS_PAGE + 3):
        put(files, f"day-{at:02}.md", MARKDOWN, at)
    first = Outputs(files).page()
    newest = OUTPUTS_PAGE + 2
    assert [each["name"] for each in first["files"]] == \
        [f"day-{at:02}.md" for at in range(newest, 2, -1)]
    last = first["files"][-1]
    assert first["before"] == last["cursor"] == \
        f"{nanoseconds(3)}.{last['id']}"
    second = Outputs(files).page(first["before"])
    assert [each["name"] for each in second["files"]] == \
        ["day-02.md", "day-01.md", "day-00.md"]
    assert second["before"] is None


def test_a_page_after_a_cursor_takes_up_a_tie_after_its_file(files):
    for name in ("a.md", "b.md", "c.md"):
        put(files, name, MARKDOWN)
    ids = sorted(output_id(f"{OUTPUTS}/{name}")
                 for name in ("a.md", "b.md", "c.md"))
    after = Outputs(files).page(f"{nanoseconds(0)}.{ids[0]}")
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
    page = Outputs(adapter).page()
    assert [(each["name"], each["cursor"]) for each in page["files"]] == [
        (name, f"{second + nanoseconds}.{output_id(f'{OUTPUTS}/{name}')}")
        for name, nanoseconds in (("b.md", 999_999_999), ("c.md", 5),
                                  ("a.md", 1))]
    assert [each["name"] for each in Outputs(adapter).page(
        page["files"][0]["cursor"])["files"]] == ["c.md", "a.md"]


def test_exactly_a_page_of_files_leaves_no_cursor(files):
    for at in range(OUTPUTS_PAGE):
        put(files, f"day-{at:02}.md", MARKDOWN, at)
    page = Outputs(files).page()
    assert len(page["files"]) == OUTPUTS_PAGE and page["before"] is None


@pytest.mark.parametrize("cursor", [
    "", "1", "abc", f"1.{'0' * 15}", f"1.{'0' * 17}", f"1.{'A' * 16}",
    f"1:{'0' * 16}", f"{'1' * 21}.{'0' * 16}", f" 1.{'0' * 16}"])
def test_a_cursor_not_of_the_form_a_page_gives_is_unknown(files, cursor):
    with pytest.raises(UnknownPage):
        Outputs(files).page(cursor)


def test_a_cursor_before_1970_is_of_the_form(files):
    assert Outputs(files).page(f"-5.{'0' * 16}") == \
        {"files": [], "before": None}


@pytest.mark.parametrize(("data", "kind"), [
    (b"PK\x03\x04\x14\x00\x00\x00", "unsupported_type"),
    (b"caf\xe9", "unsupported_type"),
    (b"\x89PNG\r\n\x1a\n broken", "unreadable"),
])
def test_a_file_that_cannot_be_opened_says_why_and_has_no_type(files, data,
                                                               kind):
    put(files, "itinerary.docx", data)
    shown, = Outputs(files).page()["files"]
    assert (shown["refused"], shown["media_type"], shown["bytes"],
            shown["width"], shown["height"]) == (kind, None, len(data), None,
                                                 None)


def test_a_file_over_the_limit_is_refused_by_its_size_unread(files):
    put(files, "film.txt", b"x")
    listed = files.outputs()
    files.outputs = lambda: tuple(
        Output(each.path, MOST_BYTES + 1, each.changed) for each in listed)
    opened = opened_of(files)
    shown, = Outputs(files).page()["files"]
    assert (shown["refused"], shown["bytes"], opened) == \
        ("too_large", MOST_BYTES + 1, [])


def test_a_picture_is_held_to_the_limit_of_a_picture(files):
    head = png(9, 11)
    put(files, "map.png", head + b"\x00" * (PICTURE_BYTES + 1 - len(head)))
    put(files, "map.txt", b"x" * (PICTURE_BYTES + 1))
    refused = {each["name"]: each["refused"]
               for each in Outputs(files).page()["files"]}
    assert refused == {"map.png": "too_large", "map.txt": None}


def test_a_file_over_the_limit_is_refused_as_it_is_opened(files):
    put(files, "film.txt", b"x" * (MOST_BYTES + 1))
    assert Outputs(files).open(f"{OUTPUTS}/film.txt") == "too_large"


def test_a_name_no_file_may_have_is_refused_unread(files):
    put(files, "plan\x07.md", MARKDOWN)
    shown, = Outputs(files).page()["files"]
    assert shown["refused"] == "bad_name" and shown["name"] == "plan\x07.md"


def test_a_file_gone_between_its_listing_and_its_reading_is_left_out(files):
    put(files, "plan.md", MARKDOWN, 1)
    put(files, "gone.md", MARKDOWN, 2)
    reading = files.open_output
    files.open_output = lambda path: GONE if path.endswith("gone.md") else \
        reading(path)
    assert [each["name"] for each in Outputs(files).page()["files"]] == \
        ["plan.md"]


@pytest.mark.parametrize("path", ["caf\udce9.md", "caf\udce9/plan.md"])
def test_a_path_that_is_not_utf_8_is_refused_by_its_name_unread(files, path):
    # As Linux gives one: a byte of the name on disk that is no UTF-8 is half
    # of a surrogate pair. No address can name it.
    put(files, path, MARKDOWN)
    made, opened = Outputs(files), opened_of(files)
    shown, = made.page()["files"]
    assert (shown["refused"], shown["media_type"]) == ("bad_name", None)
    assert f"{shown['folder']}/{shown['name']}".strip("/") == path
    assert opened == []
    assert made.open(f"{OUTPUTS}/{path}") == "bad_name"


def test_a_file_that_cannot_be_read_is_listed_and_says_so(files):
    put(files, "plan.md", MARKDOWN, 1)
    put(files, "locked.md", MARKDOWN, 2)
    files.unreadable.add(f"{OUTPUTS}/locked.md")
    made = Outputs(files)
    locked, plan = made.page()["files"]
    assert (locked["name"], locked["refused"], locked["media_type"],
            locked["bytes"]) == ("locked.md", NOT_READ, None, len(MARKDOWN))
    assert plan["refused"] is None
    assert made.open(f"{OUTPUTS}/locked.md") == NOT_READ
    # Not kept: it may be read once it can be, unchanged.
    files.unreadable.clear()
    assert [each["refused"] for each in made.page()["files"]] == [None, None]


def test_a_file_whose_reading_fails_is_one_that_cannot_be_read(files):
    # Opened, and its disk failing under it.
    put(files, "plan.md", MARKDOWN)
    opening, streams = files.open_output, []

    def failing(path):
        opened = opening(path)

        def read(size=-1):
            raise OSError("the disk")
        opened.stream.read = read
        streams.append(opened.stream)
        return opened
    files.open_output = failing
    made = Outputs(files)
    assert [each["refused"] for each in made.page()["files"]] == [NOT_READ]
    assert made.open(f"{OUTPUTS}/plan.md") == NOT_READ
    assert [stream.closed for stream in streams] == [True, True]


def test_only_the_files_of_the_page_are_read_each_once(files):
    for at in range(OUTPUTS_PAGE + 5):
        put(files, f"day-{at:02}.md", MARKDOWN, at)
    opened = opened_of(files)
    Outputs(files).page()
    assert len(opened) == len(set(opened)) == OUTPUTS_PAGE
    assert f"{OUTPUTS}/day-00.md" not in opened


# What is read of a file, and what is kept of it.


def read_of(files):
    """How many bytes are read of each file under outputs/ from now on, by
    its path."""
    read = {}
    opening = files.open_output

    def opened(path):
        given = opening(path)
        if isinstance(given, str):
            return given
        stream, reading = given.stream, given.stream.read

        def counted(size=-1):
            data = reading(size)
            read[path] = read.get(path, 0) + len(data)
            return data
        stream.read = counted
        return given
    files.open_output = opened
    return read


def test_a_pdf_is_listed_from_its_head_and_any_other_file_from_the_whole(
        files):
    put(files, "tickets.pdf", PDF + b"\x00" * outputs.PIECE * 3)
    put(files, "plan.md", MARKDOWN * 5000)
    read = read_of(files)
    listed = {each["name"]: each for each in Outputs(files).page()["files"]}
    assert (listed["tickets.pdf"]["media_type"],
            listed["tickets.pdf"]["bytes"]) == (
        "application/pdf", len(PDF) + outputs.PIECE * 3)
    assert read == {f"{OUTPUTS}/tickets.pdf": outputs.PIECE,
                    f"{OUTPUTS}/plan.md": len(MARKDOWN) * 5000}


def test_a_version_of_a_file_is_read_once_however_often_it_is_asked_for(
        files):
    put(files, "plan.md", MARKDOWN)
    put(files, "itinerary.docx", b"PK\x03\x04\x00")
    made = Outputs(files)
    first = made.page()
    read, opened = read_of(files), opened_of(files)
    # Listed again, a refusal as a type: no file is opened.
    assert made.page() == first and opened == []
    # Opened to be served, and refused: nothing is read for it.
    made.open(f"{OUTPUTS}/plan.md")[0].stream.close()
    assert made.open(f"{OUTPUTS}/itinerary.docx") == "unsupported_type"
    assert read == {}


def test_a_file_opened_first_is_listed_unread(files):
    put(files, "plan.md", MARKDOWN)
    made = Outputs(files)
    made.open(f"{OUTPUTS}/plan.md")[0].stream.close()
    opened = opened_of(files)
    assert made.page()["files"][0]["media_type"] == "text/markdown"
    assert opened == []


@pytest.mark.parametrize(("data", "minutes"), [
    (png(9, 11), 0), (b"\x00" * len(MARKDOWN), 1)])
def test_a_file_written_again_is_read_again_by_its_size_or_its_time(
        files, data, minutes):
    put(files, "plan.md", MARKDOWN)
    made = Outputs(files)
    before, = made.page()["files"]
    put(files, "plan.md", data, minutes)
    after, = made.page()["files"]
    assert before["media_type"] == "text/markdown"
    assert after["media_type"] == ("image/png" if minutes == 0 else None)
    # And the version kept is the newer alone.
    opened = opened_of(files)
    assert made.page()["files"] == [after] and opened == []


def test_the_files_known_are_bounded_the_longest_unasked_let_go_first(
        files, monkeypatch):
    monkeypatch.setattr(outputs, "VERDICTS_KEPT", 2)
    for at, name in enumerate(("a.md", "b.md", "c.md")):
        put(files, name, MARKDOWN, at)
    made = Outputs(files)

    def ask(name):
        """Whether the file is read to be opened."""
        read = read_of(files)
        made.open(f"{OUTPUTS}/{name}")[0].stream.close()
        return read != {}
    assert [ask(name) for name in ("a.md", "b.md", "a.md", "c.md", "a.md",
                                   "b.md")] == \
        [True, True, False, True, False, True]


def test_a_listed_file_is_opened_by_its_path_at_its_start(files):
    put(files, "week/pier.png", png(9, 11))
    opened, found, name = Outputs(files).open(f"{OUTPUTS}/week/pier.png")
    with opened.stream as stream:
        assert stream.read() == png(9, 11)
    assert (found, name) == (Found("image/png", len(png(9, 11)), 9, 11),
                             "pier.png")


def test_a_path_no_file_under_outputs_has_opens_none(files):
    put(files, "week/plan.md", MARKDOWN)
    files.put("notes.md", MARKDOWN)
    assert Outputs(files).open(f"{OUTPUTS}/plan.md") == GONE
    assert Outputs(files).open(f"{OUTPUTS}/week") == NOT_A_FILE
    assert Outputs(files).open("notes.md") == NOT_A_FILE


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
    assert Outputs(files).open(f"{OUTPUTS}/itinerary.docx") == \
        "unsupported_type"
    assert [stream.closed for stream in streams] == [True]


def test_the_adapter_serves_what_it_lists_and_follows_no_link(tmp_path):
    workspace = tmp_path / "Workspace"
    (workspace / OUTPUTS).mkdir(parents=True)
    (workspace / OUTPUTS / "plan.md").write_bytes(MARKDOWN)
    (tmp_path / "secret.md").write_bytes(b"the key")
    (workspace / OUTPUTS / "secret.md").symlink_to(tmp_path / "secret.md")
    adapter = WorkspaceFiles(workspace)
    assert [each["name"] for each in Outputs(adapter).page()["files"]] == \
        ["plan.md"]
    opened, _, _ = Outputs(adapter).open(f"{OUTPUTS}/plan.md")
    with opened.stream as stream:
        assert stream.read() == MARKDOWN
    assert Outputs(adapter).open(f"{OUTPUTS}/secret.md") == NOT_A_FILE


def test_the_newest_files_are_the_first_of_the_pages_order_unopened(files):
    for at in range(7):
        put(files, f"week/day-{at}.md", MARKDOWN, minutes=at)
    put(files, "tie-a.md", MARKDOWN, minutes=6)
    # One that cannot be opened is listed too, and nothing is opened.
    put(files, "archive.zip", b"PK\x03\x04", minutes=8)
    listed = [each["name"] for each in Outputs(files).page()["files"]]
    opened = opened_of(files)
    newest = Outputs(files).newest(4)
    assert [output.path.rpartition("/")[2] for output in newest] == listed[:4]
    assert newest[0].path == f"{OUTPUTS}/archive.zip"
    assert Outputs(files).newest(99)[-1].path == f"{OUTPUTS}/week/day-0.md"
    assert opened == []


def test_the_newest_of_one_instant_are_in_the_pages_order(files):
    for at in range(9):
        put(files, f"tie-{at}.md", MARKDOWN, minutes=1)
    put(files, "newest.md", MARKDOWN, minutes=2)
    listed = [each["name"] for each in Outputs(files).page()["files"]]
    for most in (1, 3, 5, 10):
        assert [output.path.rpartition("/")[2] for output in
                Outputs(files).newest(most)] == listed[:most]


def test_there_are_no_newest_files_with_no_outputs(files):
    assert Outputs(files).newest(5) == ()


def test_what_a_file_is_is_told_by_its_bytes_read_once_for_each_version(
        files):
    put(files, "pier.md", png(9, 11), minutes=9)
    put(files, "plan.png", MARKDOWN, minutes=8)
    put(files, "tickets.pdf", PDF, minutes=7)
    put(files, "large.png", png_of(PICTURE_BYTES + 1), minutes=6)
    put(files, "broken.png", png(9, 11)[:-20], minutes=5)
    put(files, "archive.zip", b"PK\x03\x04\x00", minutes=4)
    made, opened = Outputs(files), opened_of(files)
    newest = made.newest(6)
    for _ in range(2):
        assert [made.found(each) for each in newest] == [
            Found("image/png", len(png(9, 11)), 9, 11),
            Found("text/plain", len(MARKDOWN)),
            Found("application/pdf", len(PDF)),
            "too_large", "unreadable", "unsupported_type"]
        assert len(opened) == 6
    # Another version of it is another file.
    put(files, "pier.md", MARKDOWN, minutes=10)
    for _ in range(2):
        assert made.found(made.newest(1)[0]) == \
            Found("text/markdown", len(MARKDOWN))
    assert len(opened) == 7


def test_what_a_file_is_is_what_a_page_says_of_it_and_read_once_for_both(
        files):
    put(files, "map.png", png(9, 11, b"x" * outputs.PIECE * 2), minutes=2)
    put(files, "long.csv", b"day,km\n" * 100_000, minutes=1)
    put(files, "tickets.pdf", PDF + b"\x00" * outputs.PIECE * 3)
    made, read = Outputs(files), read_of(files)
    found = [made.found(each) for each in made.newest(3)]
    # A PDF is known from its head, and any other file from the whole.
    assert read == {f"{OUTPUTS}/map.png": found[0].bytes,
                    f"{OUTPUTS}/long.csv": 700_000,
                    f"{OUTPUTS}/tickets.pdf": outputs.PIECE}
    before = dict(read)
    assert [(each["media_type"], each["bytes"], each["width"])
            for each in made.page()["files"]] == [
        (each.media_type, each.bytes, each.width) for each in found]
    assert read == before


def test_a_file_written_since_it_was_listed_is_told_as_it_is_now(files):
    put(files, "map.png", png_of(500))
    made = Outputs(files)
    newest, = made.newest(1)
    put(files, "map.png", png_of(501), minutes=1)
    assert made.found(newest).bytes == 501


def test_a_file_that_cannot_be_read_is_told_as_not_read_for_now(files):
    put(files, "map.png", png())
    opening, streams = files.open_output, []

    def failing(path):
        opened = opening(path)

        def read(size=-1):
            raise OSError("the disk")
        opened.stream.read = read
        streams.append(opened.stream)
        return opened
    files.open_output = failing
    made = Outputs(files)
    newest, = made.newest(1)
    assert made.found(newest) == NOT_READ
    assert [stream.closed for stream in streams] == [True]
    files.open_output = opening
    assert made.found(newest).media_type == "image/png"


def test_the_file_at_a_path_is_as_it_is_listed_and_nothing_of_it_is_read(
        files):
    put(files, "trips/map.png", png(9, 11), minutes=3)
    made, read = Outputs(files), read_of(files)
    newest, = made.newest(1)
    assert made.at(f"{OUTPUTS}/trips/map.png") == newest and read == {}
    # So what is known of one is known of the other.
    for _ in range(2):
        assert made.found(made.at(newest.path)) == made.found(newest) == \
            Found("image/png", newest.bytes, 9, 11)
    assert read == {newest.path: newest.bytes}


def test_there_is_no_file_at_a_path_that_opens_none(files):
    put(files, "trips/map.png", png(9, 11))
    put(files, "locked.png", png(9, 11))
    files.unreadable.add(f"{OUTPUTS}/locked.png")
    made = Outputs(files)
    for path in ("gone.png", "trips", "../map.png", ".map.png",
                 "locked.png"):
        assert made.at(f"{OUTPUTS}/{path}") is None
    assert made.at("trips/map.png") is None


def test_the_file_at_a_path_is_closed_and_a_link_is_none(tmp_path):
    (tmp_path / OUTPUTS).mkdir()
    (tmp_path / OUTPUTS / "map.png").write_bytes(png(9, 11))
    (tmp_path / OUTPUTS / "link.png").symlink_to("map.png")
    files, streams = WorkspaceFiles(tmp_path), []
    opening = files.open_output

    def kept(path):
        opened = opening(path)
        if not isinstance(opened, str):
            streams.append(opened.stream)
        return opened
    files.open_output = kept
    made = Outputs(files)
    assert made.at(f"{OUTPUTS}/map.png") == made.newest(1)[0]
    assert made.at(f"{OUTPUTS}/link.png") is None
    assert [stream.closed for stream in streams] == [True]


def test_a_file_gone_since_it_was_listed_is_told_as_gone(files):
    put(files, "pier.png", png(9, 11))
    made = Outputs(files)
    newest, = made.newest(1)
    files.remove_output(newest.path)
    assert made.found(newest) == GONE


def test_a_link_put_where_a_file_was_listed_is_told_as_no_file(tmp_path):
    (tmp_path / OUTPUTS).mkdir()
    (tmp_path / OUTPUTS / "map.png").write_bytes(png(9, 11))
    made = Outputs(WorkspaceFiles(tmp_path))
    newest, = made.newest(1)
    (tmp_path / OUTPUTS / "map.png").rename(tmp_path / "map.png")
    (tmp_path / OUTPUTS / "map.png").symlink_to(tmp_path / "map.png")
    assert made.found(newest) == NOT_A_FILE


@pytest.mark.parametrize("name, data, why, reads", [
    ("plan\x07.md", MARKDOWN, "bad_name", 0),
    ("film.txt", b"x" * (MOST_BYTES + 1), "too_large", 0),
    ("map.png", png_of(PICTURE_BYTES + 1), "too_large", 1),
    ("map.png", png(PICTURE_SIDE + 1, 1), "too_many_pixels", 1),
    ("map.png", png(9, 11)[:-20], "unreadable", 1),
    ("map.png", b"PK\x03\x04\x00", "unsupported_type", 1),
    ("locked.png", png(9, 11), NOT_READ, 3)], ids=[
        "name", "size", "picture's size", "sides", "cut short", "kind",
        "locked"])
def test_why_a_file_is_not_opened_is_told_by_the_word_a_page_has_for_it(
        files, name, data, why, reads):
    put(files, name, data)
    files.unreadable.add(f"{OUTPUTS}/locked.png")
    made, opened = Outputs(files), opened_of(files)
    newest, = made.newest(1)
    assert made.found(newest) == why
    assert made.page()["files"][0]["refused"] == why
    assert made.found(newest) == why
    # Only what may be otherwise the next time is looked for again.
    assert len(opened) == reads
    assert made.open(newest.path) == why


def test_when_a_file_changed_is_said_to_the_second_in_utc():
    output = Output(f"{OUTPUTS}/plan.md", 4, nanoseconds(0) + 999_999_999)
    assert outputs.changed_at(output) == "2026-12-12T09:30:00+00:00"


@pytest.mark.parametrize("past, said", [
    (0, "00.000000000"), (1, "00.000000001"), (250_000_000, "00.250000000"),
    (999_999_999, "00.999999999"), (-1, "59.999999999")])
def test_when_a_file_changed_exactly_is_said_to_the_nanosecond(past, said):
    at = Output(f"{OUTPUTS}/map.png", 4, nanoseconds(0) + past)
    minute = "2026-12-12T09:29:" if past < 0 else "2026-12-12T09:30:"
    assert outputs.changed_exactly_at(at) == f"{minute}{said}+00:00"
