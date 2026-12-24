"""The Files port's adapter over a Workspace of a test's own: a sent file
stored whole, atomically and readable by its owner alone, under
uploads/<day>/<id>.<extension>; a path resolved by its real path, a link,
a folder and anything outside refused; a file opened, removed and listed;
the files under outputs/ listed, opened and removed by one rule, with no
link followed out of it; and what a store cut off left, cleared. The fake of
the port is held to the same members."""

import inspect
import os
import stat
from datetime import date, datetime, timezone

import pytest

from fakes import FakeFiles
from theophilus.adapters.outbound.workspace_files import WorkspaceFiles
from theophilus.ports.files import (
    GONE,
    ID_DIGITS,
    NOT_A_FILE,
    NOT_READ,
    OUTPUTS,
    REMOVED,
    UPLOADS,
    Files,
    Opened,
    Output,
    is_id,
    is_output,
    new_id,
)

ID = "0123456789abcdef"
DAY = date(2026, 12, 12)


@pytest.fixture
def workspace(tmp_path):
    made = tmp_path / "Workspace"
    made.mkdir(mode=0o700)
    return made


@pytest.fixture
def files(workspace):
    return WorkspaceFiles(workspace)


def mode(path):
    return stat.S_IMODE(os.lstat(path).st_mode)


# The port.


def test_the_adapter_and_the_fake_are_the_port():
    for made in (WorkspaceFiles("/nowhere"), FakeFiles()):
        assert isinstance(made, Files)
        for name in ("store", "resolve", "open", "sent", "remove",
                     "keep", "outputs", "open_output",
                     "remove_output", "clear_unfinished"):
            assert inspect.signature(getattr(type(made), name)) == \
                inspect.signature(getattr(Files, name)), name


def test_an_id_is_sixteen_hexadecimal_digits_made_at_random():
    made = {new_id() for _ in range(64)}
    assert len(made) == 64 and all(is_id(id) for id in made)
    assert ID_DIGITS == 16 and is_id(ID)
    for not_one in ("0123456789ABCDEF", ID[:-1], ID + "0", f"{ID[:-1]}g",
                    "", None, 7, f"../{ID[3:]}"):
        assert not is_id(not_one)


# Storing.


def test_a_file_is_stored_whole_under_its_day_by_its_id(files, workspace):
    path = files.store(iter([b"Walk to ", b"the end."]), ID, "txt", DAY)
    assert path == f"uploads/2026-12-12/{ID}.txt"
    stored = workspace / path
    assert stored.read_bytes() == b"Walk to the end."
    assert mode(stored) == 0o600
    assert mode(workspace / UPLOADS) == 0o700
    assert mode(workspace / UPLOADS / "2026-12-12") == 0o700
    # Beside it is its temporary name alone, until a message carries it.
    [temporary] = set(os.listdir(stored.parent)) - {stored.name}
    assert temporary.startswith(f".{ID}.")
    assert (stored.parent / temporary).samefile(stored)
    assert files.keep(path) is True
    assert os.listdir(stored.parent) == [stored.name]
    assert stored.read_bytes() == b"Walk to the end."


def test_a_store_whose_bytes_fail_stores_nothing(files, workspace):
    def failing():
        yield b"Walk to "
        raise ValueError("refused as they came")

    with pytest.raises(ValueError, match="as they came"):
        files.store(failing(), ID, "txt", DAY)
    assert os.listdir(workspace / UPLOADS / "2026-12-12") == []


def test_a_store_writes_each_piece_as_it_comes(files, workspace):
    seen = []

    def watched():
        for piece in (b"one ", b"two"):
            yield piece
            [temporary] = os.listdir(workspace / UPLOADS / "2026-12-12")
            seen.append((temporary, mode(workspace / UPLOADS / "2026-12-12" /
                                         temporary)))

    files.store(watched(), ID, "txt", DAY)
    assert all(name.startswith(f".{ID}.") and name.endswith(".part") and
               held == 0o600 for name, held in seen)


def test_a_stored_file_never_replaces_one_that_holds_its_name(files,
                                                              workspace):
    path = files.store(iter([b"first"]), ID, "txt", DAY)
    assert files.keep(path)
    with pytest.raises(FileExistsError):
        files.store(iter([b"second"]), ID, "txt", DAY)
    assert (workspace / path).read_bytes() == b"first"
    assert os.listdir(workspace / UPLOADS / "2026-12-12") == [f"{ID}.txt"]
    # Of another extension, it is another name.
    assert files.store(iter([b"x"]), ID, "md", DAY) == \
        f"uploads/2026-12-12/{ID}.md"


def test_the_fake_never_replaces_one_either():
    fake = FakeFiles()
    path = fake.store(iter([b"first"]), ID, "txt", DAY)
    with pytest.raises(FileExistsError):
        fake.store(iter([b"second"]), ID, "txt", DAY)
    assert fake.files[path][0] == b"first"


@pytest.mark.parametrize("id, extension", [
    ("0123456789ABCDEF", "txt"), ("../escape0123456", "txt"), (ID, ""),
    (ID, "TXT"), (ID, "t/x"), (ID, "toolongforanextension")])
def test_an_id_or_an_extension_not_of_its_form_is_refused(files, workspace,
                                                          id, extension):
    with pytest.raises(ValueError):
        files.store(iter([b"x"]), id, extension, DAY)
    assert not (workspace / UPLOADS).exists()


@pytest.mark.parametrize("made", ["a link out", "a link in", "a file"])
def test_uploads_that_is_not_a_folder_of_the_workspaces_own_takes_none(
        files, workspace, tmp_path, made):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (workspace / "outputs").mkdir()
    if made == "a link out":
        (workspace / UPLOADS).symlink_to(elsewhere)
    elif made == "a link in":
        (workspace / UPLOADS).symlink_to(workspace / "outputs")
    else:
        (workspace / UPLOADS).write_bytes(b"")
    with pytest.raises(OSError):
        files.store(iter([b"x"]), ID, "txt", DAY)
    assert os.listdir(elsewhere) == [] and \
        os.listdir(workspace / "outputs") == []
    # Nor is anything where it leads listed, cleared or removed.
    for folder in (elsewhere, workspace / "outputs"):
        (folder / f"{ID}.txt").write_text("the agent's own")
        (folder / f".{ID}.k3j2.part").write_text("the agent's own")
    assert files.clear_unfinished() == 0
    assert files.remove(f"{UPLOADS}/{ID}.txt") is False
    assert len(os.listdir(elsewhere)) == 2 and \
        len(os.listdir(workspace / "outputs")) == 2


def test_a_days_folder_that_is_a_link_takes_none(files, workspace, tmp_path):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (workspace / UPLOADS).mkdir()
    (workspace / UPLOADS / "2026-12-12").symlink_to(elsewhere)
    with pytest.raises(OSError):
        files.store(iter([b"x"]), ID, "txt", DAY)
    assert os.listdir(elsewhere) == []


def test_a_workspace_reached_through_a_link_is_the_folder_it_leads_to(
        workspace, tmp_path):
    linked = tmp_path / "Linked"
    linked.symlink_to(workspace)
    files = WorkspaceFiles(linked)
    path = files.store(iter([b"x"]), ID, "txt", DAY)
    assert (workspace / path).read_bytes() == b"x"
    assert files.resolve(path) == path


# Resolving.


def test_a_regular_file_inside_resolves_to_its_path(files, workspace):
    (workspace / "outputs").mkdir()
    (workspace / "outputs" / "plan.md").write_text("# Plan")
    assert files.resolve("outputs/plan.md") == "outputs/plan.md"
    assert files.resolve("./outputs/../outputs/plan.md") == "outputs/plan.md"
    assert files.resolve(str(workspace / "outputs" / "plan.md")) == \
        "outputs/plan.md"


def test_a_file_through_a_folder_linked_inside_resolves_to_its_real_path(
        files, workspace):
    (workspace / "outputs").mkdir()
    (workspace / "outputs" / "plan.md").write_text("# Plan")
    (workspace / "latest").symlink_to(workspace / "outputs")
    assert files.resolve("latest/plan.md") == "outputs/plan.md"


@pytest.mark.parametrize("given", [
    "missing.md", "outputs", "link.md", "outside.md", "../secret.md",
    "elsewhere/secret.md", "", "a\x00b", None, 7])
def test_anything_but_a_regular_file_inside_resolves_to_none(
        files, workspace, tmp_path, given):
    (workspace / "outputs").mkdir()
    (workspace / "outputs" / "plan.md").write_text("# Plan")
    (tmp_path / "secret.md").write_text("the key")
    (workspace / "link.md").symlink_to(workspace / "outputs" / "plan.md")
    (workspace / "outside.md").symlink_to(tmp_path / "secret.md")
    (workspace / "elsewhere").symlink_to(tmp_path)
    assert files.resolve(given) is None
    assert files.open(given) is None
    assert files.remove(given) is False
    assert (tmp_path / "secret.md").read_text() == "the key"


def test_an_absolute_path_outside_resolves_to_none(files, tmp_path):
    (tmp_path / "secret.md").write_text("the key")
    assert files.resolve(str(tmp_path / "secret.md")) is None


def test_a_fifo_resolves_to_none_and_is_never_waited_on(files, workspace):
    os.mkfifo(workspace / "pipe")
    assert files.resolve("pipe") is None and files.open("pipe") is None


# Opening.


def test_a_file_opens_with_its_size_and_its_changed_time(files, workspace):
    path = files.store(iter([b"Walk to the end."]), ID, "txt", DAY)
    os.utime(workspace / path, ns=(1_765_500_000_123_456_789,
                                   1_765_500_000_123_456_789))
    opened = files.open(path)
    assert isinstance(opened, Opened)
    with opened.stream as stream:
        assert stream.read() == b"Walk to the end."
    assert (opened.bytes, opened.changed) == (16, 1_765_500_000_123_456_789)


def test_a_file_swapped_for_a_link_once_resolved_is_never_opened(
        files, workspace, tmp_path, monkeypatch):
    (tmp_path / "secret.md").write_text("the key")
    (workspace / "plan.md").write_text("# Plan")
    found = files._found

    def swapped(path):
        held = found(path)
        if held is not None:
            os.unlink(workspace / "plan.md")
            (workspace / "plan.md").symlink_to(tmp_path / "secret.md")
        return held
    monkeypatch.setattr(files, "_found", swapped)
    assert files.open("plan.md") is None


def test_a_folder_swapped_for_a_link_once_resolved_is_never_read_through(
        files, workspace, tmp_path, monkeypatch):
    # O_NOFOLLOW guards the last part of a path alone: the file opened is
    # resolved again, so that one reached through a folder swapped
    # meanwhile for a link outside is never given.
    (workspace / "outputs").mkdir()
    (workspace / "outputs" / "plan.md").write_text("# Plan")
    (tmp_path / "elsewhere").mkdir()
    (tmp_path / "elsewhere" / "plan.md").write_text("the key")
    found = files._found
    calls = []

    def swapped(path):
        held = found(path)
        calls.append(path)
        if len(calls) == 1:
            os.rename(workspace / "outputs", workspace / "was-outputs")
            (workspace / "outputs").symlink_to(tmp_path / "elsewhere")
        return held
    monkeypatch.setattr(files, "_found", swapped)
    assert files.open("outputs/plan.md") is None
    assert len(calls) == 2


# Whether a file is sent: by the folder on disk, never by its spelling.


def folds(directory, given, other):
    """Whether the file system under directory takes the name other for a
    file made as given."""
    probe = directory / given
    probe.write_text("")
    try:
        return (directory / other).exists()
    finally:
        probe.unlink()


# Each spelling of uploads/ a file system may take for the folder, with the
# reason a test of it is skipped where it does not.
SPELLINGS = [
    pytest.param("UPLOADS", id="UPLOADS"),
    pytest.param("Uploads", id="Uploads"),
    pytest.param("upload\u017f", id="a long s, which the file system folds"),
]


def spelled_alike(workspace, spelling):
    """Skip, with its reason, where the file system keeps the spelling."""
    if not folds(workspace, "probe-uploads", spelling.replace(
            "upload", "probe-upload").replace("UPLOAD", "PROBE-UPLOAD")
            .replace("Upload", "Probe-upload")):
        pytest.skip(f"this file system keeps {spelling!r} apart from "
                    f"{UPLOADS!r}, so no such spelling names the folder")


def test_a_stored_file_is_sent_and_no_other_is(files, workspace):
    path = files.store(iter([b"x"]), ID, "txt", DAY)
    (workspace / "outputs").mkdir()
    (workspace / "outputs" / "plan.md").write_text("# Plan")
    (workspace / f"{UPLOADS}.md").write_text("# Not the folder")
    assert files.sent(path) is True
    assert files.sent(str(workspace / path)) is True
    assert files.sent("outputs/plan.md") is False
    assert files.sent(f"{UPLOADS}.md") is False
    assert files.sent(f"{UPLOADS}/2026-12-12/missing.txt") is False
    assert files.sent(f"{UPLOADS}/2026-12-12") is False


@pytest.mark.parametrize("spelling", SPELLINGS)
def test_a_sent_file_by_another_spelling_of_uploads_is_sent(
        files, workspace, tmp_path, spelling):
    path = files.store(iter([b"x"]), ID, "txt", DAY)
    spelled_alike(workspace, spelling)
    other = path.replace(UPLOADS, spelling, 1)
    os.symlink(workspace, tmp_path / "Linked")
    assert files.resolve(other) is not None
    assert files.sent(other) is True
    assert files.sent(str(tmp_path / "Linked" / other)) is True
    assert files.remove(other) is True
    assert not (workspace / path).exists()


def test_a_folder_linked_to_uploads_is_not_uploads(files, workspace):
    path = files.store(iter([b"x"]), ID, "txt", DAY)
    os.symlink(workspace / UPLOADS, workspace / "sent")
    # Its files resolve to their real path, which is under uploads/.
    assert files.resolve(f"sent/2026-12-12/{ID}.txt") == path
    assert files.sent(f"sent/2026-12-12/{ID}.txt") is True


def test_the_fake_decides_by_the_paths_it_gave():
    fake = FakeFiles()
    path = fake.store(iter([b"x"]), ID, "txt", DAY)
    fake.put("outputs/plan.md")
    assert fake.sent(path) is True and fake.sent("outputs/plan.md") is False
    assert fake.sent(f"{UPLOADS}/missing.txt") is False


# Removing.


def test_a_sent_file_is_removed(files, workspace):
    path = files.store(iter([b"x"]), ID, "txt", DAY)
    assert files.remove(path) is True
    assert not (workspace / path).exists()
    assert files.remove(path) is False


def test_a_file_outside_uploads_is_never_removed(files, workspace):
    (workspace / "outputs").mkdir()
    (workspace / "outputs" / "plan.md").write_text("# Plan")
    (workspace / UPLOADS).write_text("a file named for the folder")
    assert files.remove("outputs/plan.md") is False
    assert files.remove(UPLOADS) is False
    assert (workspace / "outputs" / "plan.md").exists()
    assert (workspace / UPLOADS).exists()


def test_a_link_under_uploads_is_never_removed_nor_what_it_names(
        files, workspace):
    (workspace / "outputs").mkdir()
    (workspace / "outputs" / "plan.md").write_text("# Plan")
    path = files.store(iter([b"x"]), ID, "txt", DAY)
    link = workspace / UPLOADS / "2026-12-12" / "plan.md"
    link.symlink_to(workspace / "outputs" / "plan.md")
    assert files.remove(f"{UPLOADS}/2026-12-12/plan.md") is False
    assert link.is_symlink() and (workspace / "outputs" / "plan.md").exists()
    assert (workspace / path).exists()


# A file that waits for its message, and one that waits for none.


def test_only_a_file_that_waits_for_its_message_is_removed(files, workspace):
    waits = files.store(iter([b"waits"]), ID, "txt", DAY)
    carried = files.store(iter([b"carried"]), "1123456789abcdef", "txt", DAY)
    assert files.keep(carried) is True and files.keep(carried) is False
    assert files.remove(carried) is False
    assert (workspace / carried).read_bytes() == b"carried"
    assert files.remove(waits) is True and files.remove(waits) is False
    assert os.listdir(workspace / UPLOADS / "2026-12-12") == \
        ["1123456789abcdef.txt"]


def test_the_fake_removes_no_other_either():
    fake = FakeFiles()
    waits = fake.store(iter([b"waits"]), ID, "txt", DAY)
    carried = fake.store(iter([b"carried"]), "1123456789abcdef", "txt", DAY)
    assert fake.keep(carried) is True and fake.keep(carried) is False
    assert fake.remove(carried) is False and carried in fake.files
    assert fake.remove(waits) is True and fake.remove(waits) is False


@pytest.mark.parametrize("closed, mode", [
    (UPLOADS, 0), (UPLOADS, 0o600), *((f"{UPLOADS}/2026-12-12", mode)
                                      for mode in (0, 0o600, 0o300, 0o500))],
    ids=lambda given: given if isinstance(given, str) else oct(given))
def test_a_file_in_a_folder_that_is_closed_to_us_is_never_taken_as_kept(
        files, workspace, closed, mode):
    """One that cannot be entered, read or written: whether the file waits
    cannot be told, or cannot be changed."""
    path = files.store(iter([b"waits"]), ID, "txt", DAY)
    (workspace / closed).chmod(mode)
    try:
        with pytest.raises(OSError):
            files.keep(path)
    finally:
        (workspace / closed).chmod(0o700)
    assert files.keep(path) is True


def test_a_file_put_in_the_place_of_one_that_waits_is_not_removed(files,
                                                                  workspace):
    """By the user's own hand, or by a backup put back, whose copies of the
    file and of its other name are two files."""
    path = files.store(iter([b"stored"]), ID, "txt", DAY)
    (workspace / "copy").write_bytes(b"hers")
    os.replace(workspace / "copy", workspace / path)
    assert files.keep(path) is False
    assert files.remove(path) is False
    # What is left of the one that was there is cleared, and not hers.
    assert files.clear_unfinished() == 1
    assert (workspace / path).read_bytes() == b"hers"


@pytest.mark.parametrize("given", [
    "missing.txt", "outputs/plan.md", f"{UPLOADS}/notes.txt"])
def test_a_file_that_was_never_stored_here_waits_for_nothing(
        files, workspace, given):
    for folder in ("outputs", UPLOADS):
        (workspace / folder).mkdir()
    (workspace / "outputs" / "plan.md").write_text("# Plan")
    (workspace / UPLOADS / "notes.txt").write_text("put by hand")
    assert files.keep(given) is False and files.remove(given) is False
    assert (workspace / "outputs" / "plan.md").exists()
    assert (workspace / UPLOADS / "notes.txt").exists()


# What a store cut off left.


def test_none_is_cleared_with_no_uploads_yet(files):
    assert files.clear_unfinished() == 0


def test_a_folder_swapped_for_a_link_once_listed_costs_nothing_outside(
        files, workspace, tmp_path, monkeypatch):
    # What is cleared is found again by its real path: never by the path as
    # it was listed.
    files.store(iter([b"x"]), ID, "txt", DAY)
    folder = workspace / UPLOADS / "2026-12-12"
    (folder / f".{ID}.k3j2.part").write_bytes(b"half")
    (tmp_path / "elsewhere").mkdir()
    outside = tmp_path / "elsewhere" / f".{ID}.k3j2.part"
    outside.write_bytes(b"not the Workspace's")
    listed = files._listed

    def swapped():
        found = listed()
        os.rename(folder, workspace / UPLOADS / "was")
        folder.symlink_to(tmp_path / "elsewhere")
        return found
    monkeypatch.setattr(files, "_listed", swapped)
    assert files.clear_unfinished() == 0
    assert outside.read_bytes() == b"not the Workspace's"


def test_what_a_store_cut_off_left_is_cleared_and_nothing_else(files,
                                                               workspace):
    kept = files.store(iter([b"kept"]), ID, "txt", DAY)
    waits = files.store(iter([b"waits"]), "2123456789abcdef", "txt", DAY)
    folder = workspace / UPLOADS / "2026-12-12"
    assert files.keep(kept)
    before = sorted(os.listdir(folder))
    (folder / f".{ID}.k3j2.part").write_bytes(b"half")
    (folder / ".1123456789abcdef.x.part").write_bytes(b"half")
    # Not named as a store names one, so not known to be one's.
    for name in ("notes.part", ".notes.part", ".1123.k3j2.part"):
        (folder / name).write_bytes(b"a file of its own")
        before.append(name)
    assert files.clear_unfinished() == 2
    assert sorted(os.listdir(folder)) == sorted(before)
    assert (workspace / kept).read_bytes() == b"kept"
    assert files.remove(waits) is True


# The files under outputs/.


@pytest.mark.parametrize(("path", "is_one"), [
    (f"{OUTPUTS}/plan.md", True), (f"{OUTPUTS}/week/days/plan.md", True),
    (f"{OUTPUTS}/a\\b.md", True), (f"{OUTPUTS}/v1.2/plan.", True),
    (f"{OUTPUTS}/.DS_Store", False), (f"{OUTPUTS}/week/.plan.md", False),
    (f"{OUTPUTS}/.git/HEAD", False), (f"{OUTPUTS}/.../plan.md", False),
    (OUTPUTS, False), (f"{OUTPUTS}/", False),
    (f"{OUTPUTS}//plan.md", False), (f"{OUTPUTS}/./plan.md", False),
    (f"{OUTPUTS}/../notes.md", False), (f"{OUTPUTS}/plan.md/", False),
    (f"/{OUTPUTS}/plan.md", False), (f"{OUTPUTS}/plan.md\x00", False),
    ("Outputs/plan.md", False), ("notes.md", False), ("", False),
    (None, False)])
def test_a_path_names_a_place_under_outputs_by_its_own_parts(path, is_one):
    assert is_output(path) is is_one


def test_the_files_under_outputs_are_listed_at_any_depth_by_their_paths(
        files, workspace):
    (workspace / OUTPUTS / "week" / "days").mkdir(parents=True)
    (workspace / OUTPUTS / "plan.md").write_bytes(b"# Plan\n")
    (workspace / OUTPUTS / "week" / "days" / "monday.txt").write_bytes(b"4")
    (workspace / OUTPUTS / "week" / "empty").mkdir()
    (workspace / "notes.md").write_bytes(b"not under outputs")
    os.utime(workspace / OUTPUTS / "plan.md", ns=(1, 1_765_500_000_123))
    assert files.outputs() == (
        Output(f"{OUTPUTS}/plan.md", 7, 1_765_500_000_123),
        Output(f"{OUTPUTS}/week/days/monday.txt", 1,
               os.lstat(workspace / OUTPUTS / "week" / "days" /
                        "monday.txt").st_mtime_ns))


def hidden(workspace):
    """Files under outputs/ whose names, or a folder of theirs, begin with a
    dot, beside one of neither; and the paths of the first."""
    paths = (".DS_Store", "week/.plan.md", ".git/HEAD", ".cache/week/plan.md")
    for path in (*paths, "week/plan.md"):
        where = workspace / OUTPUTS / path
        where.parent.mkdir(parents=True, exist_ok=True)
        where.write_text("# Plan")
    return [f"{OUTPUTS}/{path}" for path in paths]


def test_a_hidden_file_or_folder_is_never_listed_opened_nor_removed(
        files, workspace):
    paths = hidden(workspace)
    assert [each.path for each in files.outputs()] == \
        [f"{OUTPUTS}/week/plan.md"]
    for path in paths:
        assert files.open_output(path) == NOT_A_FILE
        assert files.remove_output(path) == NOT_A_FILE
        assert (workspace / path).exists()


def test_a_hidden_folder_is_not_walked(files, workspace, monkeypatch):
    # A repository's folder, or a cache, may hold thousands of files.
    hidden(workspace)
    looked = []
    lstat = os.lstat
    monkeypatch.setattr(os, "lstat",
                        lambda path: looked.append(str(path)) or lstat(path))
    files.outputs()
    assert looked != [] and not any("/.git/" in path or "/.cache/" in path
                                    for path in looked)


def test_none_are_listed_with_no_outputs_yet(files, workspace):
    (workspace / OUTPUTS).write_bytes(b"a file, not a folder")
    assert files.outputs() == ()
    os.unlink(workspace / OUTPUTS)
    assert files.outputs() == ()


def test_an_outputs_that_is_a_link_lists_none(files, workspace, tmp_path):
    (tmp_path / "elsewhere").mkdir()
    (tmp_path / "elsewhere" / "secret.md").write_text("the key")
    (workspace / OUTPUTS).symlink_to(tmp_path / "elsewhere")
    assert files.outputs() == ()


def test_no_link_under_outputs_is_followed_out_of_it(files, workspace,
                                                    tmp_path):
    (tmp_path / "elsewhere").mkdir()
    (tmp_path / "elsewhere" / "secret.md").write_text("the key")
    (workspace / OUTPUTS).mkdir()
    (workspace / OUTPUTS / "plan.md").write_text("# Plan")
    (workspace / OUTPUTS / "linked").symlink_to(tmp_path / "elsewhere")
    (workspace / OUTPUTS / "secret.md").symlink_to(
        tmp_path / "elsewhere" / "secret.md")
    (workspace / OUTPUTS / "again.md").symlink_to(workspace / OUTPUTS /
                                                  "plan.md")
    assert [each.path for each in files.outputs()] == [f"{OUTPUTS}/plan.md"]


def test_a_workspace_reached_through_a_link_lists_its_outputs(tmp_path):
    real = tmp_path / "real"
    (real / OUTPUTS).mkdir(parents=True)
    (real / OUTPUTS / "plan.md").write_text("# Plan")
    (tmp_path / "through").symlink_to(real)
    assert [each.path for each in WorkspaceFiles(tmp_path / "through")
            .outputs()] == [f"{OUTPUTS}/plan.md"]


def test_a_file_whose_real_path_leaves_outputs_as_listed_is_left_out(
        files, workspace, tmp_path, monkeypatch):
    # A folder swapped for a link once walked: the real path, read as each
    # file is listed, decides.
    (workspace / OUTPUTS / "week").mkdir(parents=True)
    (workspace / OUTPUTS / "week" / "plan.md").write_text("# Plan")
    (tmp_path / "elsewhere").mkdir()
    (tmp_path / "elsewhere" / "plan.md").write_text("the key")
    walked = files._walked

    def swapped(*given):
        found = walked(*given)
        os.rename(workspace / OUTPUTS / "week", workspace / OUTPUTS / "was")
        (workspace / OUTPUTS / "week").symlink_to(tmp_path / "elsewhere")
        return found
    monkeypatch.setattr(files, "_walked", swapped)
    assert files.outputs() == ()


def aged(files, path, second):
    """A file under outputs/, last changed at second, in the adapter's
    Workspace or in the fake."""
    if isinstance(files, FakeFiles):
        files.put(f"{OUTPUTS}/{path}", b"# Plan",
                  changed=datetime.fromtimestamp(second, timezone.utc))
        return
    where = files.workspace / OUTPUTS / path
    where.parent.mkdir(parents=True, exist_ok=True)
    where.write_bytes(b"# Plan")
    os.utime(where, (second, second))


@pytest.mark.parametrize("fake", [False, True], ids=["adapter", "fake"])
def test_the_newest_are_listed_first_with_those_of_the_last_ones_instant(
        files, fake):
    files = FakeFiles() if fake else files
    assert files.outputs(2) == ()
    for path, second in (("a.md", 10), ("week/b.md", 40), ("c.md", 20),
                         ("d.md", 30), ("e.md", 20), ("f.md", 20)):
        aged(files, path, second)
    named = {most: [each.path.rpartition("/")[2]
                    for each in files.outputs(most)] for most in range(1, 9)}
    assert named[1] == ["b.md"] and named[2] == ["b.md", "d.md"]
    # c, e and f were changed at one instant: which comes first is not the
    # port's to say.
    assert named[3] == named[4] == named[5] == \
        ["b.md", "d.md", "c.md", "e.md", "f.md"]
    assert named[6] == named[8] == [*named[5], "a.md"]
    assert set(files.outputs(6)) == set(files.outputs())


def test_only_the_newest_have_their_real_paths_read(files, workspace,
                                                    monkeypatch):
    for at in range(40):
        aged(files, f"day-{at:02}.md", 1000 + at)
    read = []
    realpath = os.path.realpath

    def reading(path, **given):
        read.append(os.path.basename(path))
        return realpath(path, **given)
    monkeypatch.setattr(os.path, "realpath", reading)
    assert len(files.outputs(5)) == 5
    assert [name for name in read if name.startswith("day-")] == [
        f"day-{at}.md" for at in (39, 38, 37, 36, 35)]


def test_a_newest_file_whose_real_path_leaves_outputs_gives_its_place_up(
        files, workspace, tmp_path, monkeypatch):
    aged(files, "week/newest.md", 30)
    aged(files, "plan.md", 20)
    aged(files, "older.md", 10)
    (tmp_path / "elsewhere").mkdir()
    (tmp_path / "elsewhere" / "newest.md").write_text("the key")
    walked = files._walked

    def swapped(*given):
        found = walked(*given)
        os.rename(workspace / OUTPUTS / "week", workspace / OUTPUTS / "was")
        (workspace / OUTPUTS / "week").symlink_to(tmp_path / "elsewhere")
        return found
    monkeypatch.setattr(files, "_walked", swapped)
    assert [each.path for each in files.outputs(1)] == [f"{OUTPUTS}/plan.md"]


def test_the_fake_lists_the_files_under_outputs_by_their_spelling():
    fake = FakeFiles()
    fake.put(f"{OUTPUTS}/week/plan.md", b"# Plan",
             changed=datetime(2026, 12, 12, tzinfo=timezone.utc))
    fake.put(f"{UPLOADS}/2026-12-12/{ID}.txt", b"sent")
    fake.put("outputs.md", b"beside it")
    assert fake.outputs() == (Output(
        f"{OUTPUTS}/week/plan.md", 6,
        int(datetime(2026, 12, 12, tzinfo=timezone.utc).timestamp()) *
        10 ** 9),)


# A file under outputs/, opened.


def read(opened):
    with opened.stream as stream:
        return stream.read()


def test_a_file_under_outputs_is_opened_with_its_size_and_its_time(
        files, workspace):
    (workspace / OUTPUTS / "week").mkdir(parents=True)
    (workspace / OUTPUTS / "week" / "plan.md").write_bytes(b"# Plan")
    os.utime(workspace / OUTPUTS / "week" / "plan.md",
             ns=(1, 1_765_500_000_123_456_789))
    opened = files.open_output(f"{OUTPUTS}/week/plan.md")
    assert (opened.bytes, opened.changed) == (6, 1_765_500_000_123_456_789)
    assert read(opened) == b"# Plan"


def test_a_file_under_outputs_that_cannot_be_read_is_listed_and_says_so(
        files, workspace):
    (workspace / OUTPUTS / "week").mkdir(parents=True)
    for path in ("plan.md", "week/plan.md"):
        (workspace / OUTPUTS / path).write_text("# Plan")
    os.chmod(workspace / OUTPUTS / "plan.md", 0)
    assert [each.path for each in files.outputs()] == \
        [f"{OUTPUTS}/plan.md", f"{OUTPUTS}/week/plan.md"]
    assert files.open_output(f"{OUTPUTS}/plan.md") == NOT_READ
    os.chmod(workspace / OUTPUTS / "week", 0)
    try:
        assert files.open_output(f"{OUTPUTS}/week/plan.md") == NOT_READ
    finally:
        os.chmod(workspace / OUTPUTS / "week", 0o700)


def test_a_link_put_in_a_files_place_as_it_is_opened_is_not_followed(
        files, workspace, tmp_path, monkeypatch):
    # Found a file, and a link to a secret by the time it is opened.
    (tmp_path / "secret.md").write_text("the key")
    (workspace / OUTPUTS).mkdir()
    plan = workspace / OUTPUTS / "plan.md"
    plan.write_text("# Plan")
    found = files._output

    def swapped(path):
        given = found(path)
        if not plan.is_symlink():
            plan.unlink()
            plan.symlink_to(tmp_path / "secret.md")
        return given
    monkeypatch.setattr(files, "_output", swapped)
    assert files.open_output(f"{OUTPUTS}/plan.md") == NOT_A_FILE


def test_a_folder_swapped_for_a_link_as_a_file_is_opened_gives_nothing(
        files, workspace, tmp_path, monkeypatch):
    # The file opened is read against the rule again once it is open.
    (tmp_path / "elsewhere").mkdir()
    (tmp_path / "elsewhere" / "plan.md").write_text("the key")
    week = workspace / OUTPUTS / "week"
    week.mkdir(parents=True)
    (week / "plan.md").write_text("# Plan")
    found = files._output

    def swapped(path):
        given = found(path)
        if not week.is_symlink():
            week.rename(workspace / OUTPUTS / "was")
            week.symlink_to(tmp_path / "elsewhere")
        return given
    monkeypatch.setattr(files, "_output", swapped)
    assert files.open_output(f"{OUTPUTS}/week/plan.md") == GONE


# A file under outputs/, removed; and what is neither removed nor opened.


def test_a_file_under_outputs_is_removed_for_good_its_folder_left(files,
                                                                  workspace):
    (workspace / OUTPUTS / "week").mkdir(parents=True)
    (workspace / OUTPUTS / "week" / "plan.md").write_text("# Plan")
    assert files.remove_output(f"{OUTPUTS}/week/plan.md") == REMOVED
    assert not (workspace / OUTPUTS / "week" / "plan.md").exists()
    assert os.listdir(workspace / OUTPUTS / "week") == []
    assert files.outputs() == ()


@pytest.mark.parametrize("path", [f"{OUTPUTS}/plan.md",
                                  f"{OUTPUTS}/week/plan.md"])
def test_nothing_there_is_gone(files, workspace, path):
    assert files.remove_output(path) == files.open_output(path) == GONE
    (workspace / OUTPUTS).mkdir()
    (workspace / OUTPUTS / "week").write_text("a file, where a folder was")
    assert files.remove_output(path) == files.open_output(path) == GONE


def test_a_folder_under_outputs_is_never_removed_nor_opened(files,
                                                            workspace):
    (workspace / OUTPUTS / "week").mkdir(parents=True)
    assert files.remove_output(f"{OUTPUTS}/week") == NOT_A_FILE
    assert files.open_output(f"{OUTPUTS}/week") == NOT_A_FILE
    assert (workspace / OUTPUTS / "week").is_dir()


def test_a_link_under_outputs_is_never_followed_and_never_removed(
        files, workspace, tmp_path):
    (tmp_path / "secret.md").write_text("the key")
    (workspace / OUTPUTS).mkdir()
    (workspace / OUTPUTS / "plan.md").write_text("# Plan")
    (workspace / OUTPUTS / "out.md").symlink_to(tmp_path / "secret.md")
    (workspace / OUTPUTS / "in.md").symlink_to(workspace / OUTPUTS /
                                               "plan.md")
    for name in ("out.md", "in.md"):
        assert files.open_output(f"{OUTPUTS}/{name}") == NOT_A_FILE
        assert files.remove_output(f"{OUTPUTS}/{name}") == NOT_A_FILE
        assert (workspace / OUTPUTS / name).is_symlink()
    assert (tmp_path / "secret.md").read_text() == "the key"
    assert (workspace / OUTPUTS / "plan.md").exists()


def test_a_file_through_a_folder_linked_out_is_never_opened_nor_removed(
        files, workspace, tmp_path):
    (tmp_path / "elsewhere").mkdir()
    (tmp_path / "elsewhere" / "secret.md").write_text("the key")
    (workspace / OUTPUTS).mkdir()
    (workspace / OUTPUTS / "linked").symlink_to(tmp_path / "elsewhere")
    assert files.open_output(f"{OUTPUTS}/linked/secret.md") == NOT_A_FILE
    assert files.remove_output(f"{OUTPUTS}/linked/secret.md") == NOT_A_FILE
    assert (tmp_path / "elsewhere" / "secret.md").exists()


def test_an_outputs_that_is_a_link_opens_and_removes_nothing(files,
                                                             workspace):
    stored = files.store(iter([b"sent"]), ID, "txt", DAY)
    (workspace / OUTPUTS).symlink_to(workspace / UPLOADS)
    given = f"{OUTPUTS}/{stored.split('/', 1)[1]}"
    assert files.open_output(given) == NOT_A_FILE
    assert files.remove_output(given) == NOT_A_FILE
    assert (workspace / stored).read_bytes() == b"sent"


@pytest.mark.parametrize("path", [
    f"{UPLOADS}/2026-12-12/{ID}.txt", "notes.md", OUTPUTS, f"{OUTPUTS}/",
    f"{OUTPUTS}/../notes.md", f"{OUTPUTS}/week/../../notes.md",
    f"{OUTPUTS}//plan.md", f"{OUTPUTS}/./plan.md", f"/{OUTPUTS}/plan.md",
    f"{OUTPUTS}/plan.md\x00", "", "Outputs/plan.md"])
def test_a_path_that_names_no_place_under_outputs_opens_and_removes_nothing(
        files, workspace, path):
    files.store(iter([b"sent"]), ID, "txt", DAY)
    (workspace / "notes.md").write_text("beside outputs")
    (workspace / OUTPUTS).mkdir()
    (workspace / OUTPUTS / "plan.md").write_text("# Plan")
    before = sorted(str(each) for each in workspace.rglob("*"))
    assert files.open_output(path) == NOT_A_FILE
    assert files.remove_output(path) == NOT_A_FILE
    assert sorted(str(each) for each in workspace.rglob("*")) == before


def test_a_file_removed_is_reported_so_where_its_folder_cannot_be_synced(
        files, workspace, monkeypatch):
    # Its folder removed once it is empty, or one that cannot be opened.
    (workspace / OUTPUTS / "week").mkdir(parents=True)
    (workspace / OUTPUTS / "week" / "plan.md").write_text("# Plan")
    unlink = os.unlink

    def emptied(path):
        unlink(path)
        os.rmdir(os.path.dirname(path))
    monkeypatch.setattr(os, "unlink", emptied)
    assert files.remove_output(f"{OUTPUTS}/week/plan.md") == REMOVED
    assert not (workspace / OUTPUTS / "week").exists()


def test_a_file_that_cannot_be_removed_raises(files, workspace):
    (workspace / OUTPUTS).mkdir()
    (workspace / OUTPUTS / "plan.md").write_text("# Plan")
    os.chmod(workspace / OUTPUTS, 0o500)
    try:
        with pytest.raises(OSError):
            files.remove_output(f"{OUTPUTS}/plan.md")
    finally:
        os.chmod(workspace / OUTPUTS, 0o700)
    assert (workspace / OUTPUTS / "plan.md").exists()


def test_the_fake_opens_and_removes_a_file_under_outputs_by_its_spelling():
    fake = FakeFiles()
    fake.put(f"{OUTPUTS}/week/plan.md", b"# Plan")
    fake.put(f"{UPLOADS}/2026-12-12/{ID}.txt", b"sent")
    assert read(fake.open_output(f"{OUTPUTS}/week/plan.md")) == b"# Plan"
    assert fake.open_output(f"{OUTPUTS}/week") == NOT_A_FILE
    assert fake.open_output(f"{UPLOADS}/2026-12-12/{ID}.txt") == NOT_A_FILE
    assert fake.open_output(f"{OUTPUTS}/gone.md") == GONE
    assert fake.remove_output(f"{OUTPUTS}/week") == NOT_A_FILE
    assert fake.remove_output(f"{UPLOADS}/2026-12-12/{ID}.txt") == NOT_A_FILE
    assert fake.remove_output(f"{OUTPUTS}/week/../plan.md") == NOT_A_FILE
    assert fake.remove_output(f"{OUTPUTS}/week/plan.md") == REMOVED
    assert fake.remove_output(f"{OUTPUTS}/week/plan.md") == GONE
    assert list(fake.files) == [f"{UPLOADS}/2026-12-12/{ID}.txt"]
