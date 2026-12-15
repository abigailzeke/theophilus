"""The Mac install: an update that ends while it waits for Theophilus to
stop, the variables an update carries over, a launch agent of its label
that it cannot read, and what a command prints. Each runs against a home
folder of its own, with a Recorder for its System (mac_support.py).
Nothing of the real Mac is touched:
the one real command, in the last test, is /bin/sh printing one byte."""

import os
import plistlib
from pathlib import Path

import pytest

import deployment
from mac_support import Command, Recorder, install, kind, put_data
from deployment import AWAKE_LABEL, LABEL, Paths


def load(path: Path) -> dict:
    with open(path, "rb") as file:
        return plistlib.load(file)


def running(home: Path) -> dict:
    paths = Paths(home)
    return {LABEL: str(paths.plist(LABEL)),
            AWAKE_LABEL: str(paths.plist(AWAKE_LABEL))}


def edit_installed(home: Path, **variables) -> None:
    """Changes the installed launch agent's variables, as a person editing
    it by hand, the install's mark kept."""
    plist = Paths(home).plist(LABEL)
    agent = load(plist)
    agent["EnvironmentVariables"].update(variables)
    plist.write_bytes(plistlib.dumps(agent))


class SlowToStop(Recorder):
    """A Recorder whose Theophilus takes long to stop: launchd still lists
    it after its bootout, as while its orderly stop runs. With ctrl_c, the
    person presses Ctrl-C while the install waits for it."""

    def __init__(self, home, ctrl_c=False, **given):
        super().__init__(home, **given)
        self.ctrl_c = ctrl_c

    def launchctl(self, argv):
        if argv[1] == "bootout" and argv[2].endswith("/" + LABEL):
            return deployment.Done(0)
        return super().launchctl(argv)

    def sleep(self, seconds):
        if self.ctrl_c:
            raise KeyboardInterrupt
        super().sleep(seconds)


class CtrlCTwice(Recorder):
    """A Recorder whose person presses Ctrl-C during pip install, and again
    as soon as the install begins to clear the half-made program away."""

    def __init__(self, home, **given):
        super().__init__(home, **given)
        self.interrupted = False

    def run(self, command, **given):
        argv = [str(part) for part in command]
        if kind(argv) == "pip install":
            self.commands.append(Command(argv, None, None, False))
            (Paths(self.home).program / "half").write_text("half")
            self.interrupted = True
            raise KeyboardInterrupt
        return super().run(command, **given)

    def remove(self, path):
        if self.interrupted:
            self.interrupted = False
            raise KeyboardInterrupt
        super().remove(path)


# An update that ends while it waits for Theophilus to stop.


@pytest.mark.parametrize("ctrl_c", [False, True], ids=["timeout", "ctrl-c"])
def test_an_update_that_ends_waiting_for_theophilus_to_stop_starts_the_awake_agent_again(
        home, repo, recorder, ctrl_c):
    """Stopping is outside the part of the install that starts again what
    it stopped. The awake agent is booted out at once, and Theophilus's
    stop can take about 95 seconds, under one line, "Stopping Theophilus,
    to replace its program.". A Ctrl-C in that wait, or the wait running
    out at 135 seconds, leaves the awake agent stopped, and once launchd
    has let go of it, Theophilus too, until the next login."""
    assert install(recorder(), repo) == 0
    rec = SlowToStop(home, ctrl_c=ctrl_c, signed_in=True,
                     loaded=running(home))
    assert install(rec, repo) in (1, 130)
    assert AWAKE_LABEL in rec.loaded


def test_a_second_ctrl_c_while_the_old_program_is_put_back_keeps_it(
        home, repo, recorder, built_wheel):
    """People press Ctrl-C twice. The put-back first removes the half-made
    program, which takes a moment, and only then moves the old one back. A
    second Ctrl-C there leaves the old program aside in Program.previous,
    and the install then starts Theophilus again on the half-made one,
    which fails and is started again every 30 seconds."""
    assert install(recorder(), repo) == 0
    paths = Paths(home)
    (paths.program / "the old program").write_text("old")
    rec = CtrlCTwice(home, signed_in=True, loaded=running(home),
                     wheel=built_wheel)
    assert install(rec, repo) == 130
    assert (paths.program / "the old program").is_file()


# The variables an update carries over.


def test_the_last_check_asks_the_address_the_launch_agent_names(
        home, repo, recorder):
    """THEOPHILUS_ADDRESS is carried over, but the last
    check and the App's link always name 127.0.0.1. A Theophilus that
    listens on the Mac's tailnet address answers there and not on the
    loopback, so every update ends with "Theophilus did not answer within a
    minute", and tells the user to open a link that does not answer."""
    assert install(recorder(), repo) == 0
    edit_installed(home, THEOPHILUS_ADDRESS="100.101.102.103")
    rec = recorder(signed_in=True, loaded=running(home))
    assert install(rec, repo) == 0, rec.warned
    assert rec.url == "http://100.101.102.103:8642/api/names"


def test_a_carried_port_that_is_not_a_port_stops_it_before_anything_changes(
        home, repo, recorder):
    """A carried THEOPHILUS_PORT is put into the last check's address as it
    stands. "eighty" makes urllib raise InvalidURL, which System.answers
    does not catch, so on a real Mac the install ends in a traceback once
    it has replaced the program; and the new Theophilus refuses its start
    with 0 and is not started again. Like a carried control character, it
    should stop the install with one line before anything is changed."""
    assert install(recorder(), repo) == 0
    edit_installed(home, THEOPHILUS_PORT="eighty")
    rec = recorder(signed_in=True, loaded=running(home))
    assert install(rec, repo) == 1
    assert rec.changes() == []
    assert len(rec.warned) == 1


def test_the_last_check_survives_an_address_urllib_cannot_read():
    """The same, at System.answers itself, which a carried port reaches on
    a real Mac: it raises in place of saying that nothing answered. Nothing
    is connected to, since the address is refused as it is read."""
    assert deployment.System().answers("http://127.0.0.1:eighty/api/names",
                                       0) is False


@pytest.mark.parametrize("name, value", [
    ("PATH=/tmp/elsewhere:/usr/bin", "x"),
    ("THEOPHILUS_PORT", 9000),
], ids=["a name that is not a name", "a value that is not a string"])
def test_an_update_carries_over_only_variables_launchd_can_give(
        home, repo, recorder, name, value):
    """Every variable not written is carried over whatever it is. A name
    holding "=" is a second spelling of PATH in the process's environment;
    a value that is not a string, as a property list editor writes a port
    typed as a number, is not an environment variable at all, and plutil's
    check, which reads only the syntax, passes both. Each should stop the
    install with one line, or not be carried."""
    assert install(recorder(), repo) == 0
    edit_installed(home, **{name: value})
    rec = recorder(signed_in=True, loaded=running(home))
    code = install(rec, repo)
    variables = load(Paths(home).plist(LABEL))["EnvironmentVariables"]
    if code == 0:
        assert all(isinstance(text, str) for text in variables.values())
        assert all("=" not in key for key in variables)
    else:
        assert rec.changes() == []


# The search for another launch agent of one of its labels.


def test_a_launch_agent_of_its_label_it_cannot_read_stops_it(
        home, repo, recorder):
    """A file in ~/Library/LaunchAgents that the install cannot read is
    passed over. launchd reads it at the next login as root, and finds a
    second job named local.theophilus. A file the install cannot read
    should stop it, since it cannot tell what the file is."""
    paths = Paths(home)
    paths.agents.mkdir(parents=True)
    other = paths.agents / "theophilus.plist"
    other.write_bytes(plistlib.dumps({
        "Label": LABEL, "ProgramArguments": ["/usr/bin/true"]}))
    other.chmod(0o000)
    try:
        rec = recorder()
        assert install(rec, repo) == 1
        assert rec.changes() == []
    finally:
        other.chmod(0o644)


# The login shell's answer.


def test_a_byte_that_is_not_utf8_in_what_a_command_prints_is_one_line(
        tmp_path):
    """System.run reads what a command prints as text, strictly. A
    startup file of the login shell that prints a byte that is not UTF-8,
    a banner in Latin-1, say, makes subprocess raise UnicodeDecodeError,
    which System.run does not catch, and the install ends in a traceback.
    The command here is /bin/sh printing one byte."""
    done = deployment.System(home=tmp_path).run(
        ["/bin/sh", "-c", "printf '\\377'"], probe=True, timeout=10)
    assert done.code == 0
