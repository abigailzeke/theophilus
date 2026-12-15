"""Grep's file filter is kept under a field of its own, glob, beside its
path. The regular expression Grep searches for is in no field, since it
may hold the text searched for. Glob keeps its own pattern under pattern,
as before."""

from fakes import FakeLog
from theophilus.adapters.outbound.claude_code import Activity
from theophilus.ports.log import FIELDS
from theophilus.recording import Recorder

SEARCHED = "my diary of 14 December"
GREP = {"pattern": SEARCHED, "glob": "*.md", "path": "/w/notes",
        "output_mode": "content", "-i": True}


def kept(tool, input):
    """The fields of the one entry the agent's call of tool is kept as."""
    log = FakeLog()
    Recorder(log).activity(Activity("tool_called", tool=tool,
                                    call="toolu_01", input=input))
    [entry] = log.entries
    return dict(entry.fields)


def test_greps_file_filter_is_kept_under_glob():
    assert kept("Grep", GREP) == {"tool": "Grep", "call": "toolu_01",
                                  "glob": "*.md", "path": "/w/notes"}


def test_what_grep_searches_for_is_in_no_field():
    assert SEARCHED not in kept("Grep", GREP).values()
    assert "pattern" not in kept("Grep", GREP)


def test_a_grep_with_no_file_filter_keeps_its_path_alone():
    assert kept("Grep", {"pattern": SEARCHED, "path": "/w"}) == \
        {"tool": "Grep", "call": "toolu_01", "path": "/w"}


def test_globs_pattern_is_still_kept_under_pattern():
    assert kept("Glob", {"pattern": "**/*.md", "path": "/w"}) == \
        {"tool": "Glob", "call": "toolu_01", "pattern": "**/*.md",
         "path": "/w"}


def test_glob_is_a_bounded_text_of_the_logs_vocabulary_as_long_as_a_path():
    assert FIELDS["glob"] == FIELDS["path"] == "text:500"
