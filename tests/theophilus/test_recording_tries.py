"""Tries: what a try records that the one before it recorded too is left
out, so that a failure that does not end is in the log when it begins and
whenever it says something else."""

import threading

from log_support import fake_log  # noqa: F401
from theophilus.recording import Recorder, Tries


def test_a_try_leaves_out_what_the_one_before_recorded(fake_log):  # noqa: F811
    recorder, tries = Recorder(fake_log), Tries()

    def failed(*reasons):
        with tries.one():
            for reason in reasons:
                recorder.record("memory", "open", "error", outcome="Away",
                                fields={"reason": reason})

    for reasons in (["key_missing"], ["key_missing"], ["wrong_key"],
                    ["wrong_key"], ["key_missing", "wrong_key"],
                    ["key_missing"], [], ["key_missing"]):
        failed(*reasons)
    assert [entry.fields["reason"] for entry in fake_log.entries] == [
        "key_missing", "wrong_key", "key_missing", "key_missing"]


def test_a_failure_after_one_that_ended_is_recorded_in_the_same_try_too(
        fake_log):  # noqa: F811
    recorder, tries = Recorder(fake_log), Tries()

    def failed():
        recorder.record("memory", "open", "error", outcome="Away")

    with tries.one():
        failed()
    for _ in range(2):
        with tries.one():
            tries.ended()
            recorder.record("memory", "back")
            failed()
    with tries.one():
        failed()
    assert [entry.name for entry in fake_log.entries] == \
        ["open", "back", "open", "back", "open"]


def test_what_is_recorded_outside_a_try_or_on_another_thread_is_kept(
        fake_log):  # noqa: F811
    recorder, tries = Recorder(fake_log), Tries()
    for _ in range(2):
        with tries.one():
            other = threading.Thread(target=lambda: recorder.record(
                "worker", "ran"))
            other.start()
            other.join()
        recorder.record("theophilus", "asked")
    assert [entry.name for entry in fake_log.entries] == \
        ["ran", "asked"] * 2
