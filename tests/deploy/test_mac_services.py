"""The services that the Mac's install puts beside Theophilus, by its one
table of them, in which Hudson is the first: each with a launch agent of its
own, stopped after Theophilus and started before it, named in modules.json,
checked by its own command, and removed with Theophilus, with what it keeps
only on the user's yes. A service made up by a test, in the table and nowhere
else, goes the same way. Each test runs against a home folder of its own, with
a Recorder for its System (mac_support.py), in which a stand-in answers for a
service's own commands. The last two run Hudson itself, with its own."""

import http.client
import json
import os
import plistlib
import random
import socket
import string
from pathlib import Path
from urllib.parse import urlsplit

import pytest

import deployment
from deployment import AWAKE_LABEL, LABEL, SERVICES, Paths, Service
from hudson import composition
from hudson.folder import Folder
from hudson.inbound.http import PATH
from mac_support import (
    DryRecorder,
    Launching,
    Recorder,
    install,
    needs_wheelhouse,
    put_data,
    remove,
    running,
    snapshot,
)
from theophilus.module_list import modules_in

HUDSON = SERVICES[0]

# The one line of Hudson's check for each of its three ends.
ANSWERS = (0, "Hudson answers.")
NO_ANSWER = (1, "Hudson does not answer at port 8644.")
NO_STORE = (3, "Hudson answers, and cannot use its store: its key file is "
               "missing. Put it back.")

STOPS = ["launchctl bootout local.theophilus",
         "launchctl bootout local.theophilus.awake",
         "launchctl bootout local.theophilus.hudson"]
STARTS = ["launchctl bootstrap local.theophilus.hudson.plist",
          "launchctl bootstrap local.theophilus.plist",
          "launchctl bootstrap local.theophilus.awake.plist"]
MAKES = ["venv", "pip install to build", "pip wheel", "pip install",
         "pip install"]


def load(path: Path) -> dict:
    with open(path, "rb") as file:
        return plistlib.load(file)


def variables(home: Path, label: str = HUDSON.label) -> dict:
    return load(Paths(home).plist(label))["EnvironmentVariables"]


def modules(home: Path) -> list[dict]:
    listed = json.loads(Paths(home).modules.read_text())
    assert listed.pop("version") == 1 and list(listed) == ["modules"]
    return listed["modules"]


def edit_installed(home: Path, label: str = HUDSON.label, **given) -> None:
    """Changes an installed launch agent's variables, as a person editing it
    by hand, the install's mark kept."""
    plist = Paths(home).plist(label)
    agent = load(plist)
    agent["EnvironmentVariables"].update(given)
    plist.write_bytes(plistlib.dumps(agent))


def steps(rec: Recorder) -> list[str]:
    """What the install stopped, made, started and checked, in order."""
    return [kind for kind in rec.kinds() if kind in MAKES or kind.startswith(
        ("launchctl boot", "hudson check"))]


class SlowToStop(Recorder):
    """A Recorder in which launchd still lists the launch agent slow for some
    seconds after its bootout, and that notes what is listed at each
    bootout."""

    def __init__(self, home, slow, seconds, **given):
        super().__init__(home, **given)
        self.slow, self.seconds = slow, seconds
        self.gone_at = None
        self.listed_at = {}

    def launchctl(self, argv):
        label = argv[2].rpartition("/")[2]
        if self.gone_at is not None and self.clock >= self.gone_at:
            self.loaded.pop(self.slow, None)
            self.gone_at = None
        if argv[1] == "bootout":
            self.listed_at[label] = set(self.loaded)
            if label == self.slow:
                self.gone_at = self.clock + self.seconds
                return deployment.Done(0)
        return super().launchctl(argv)


# The first install.


def test_hudson_has_a_launch_agent_of_its_own(home, repo, recorder):
    assert install(recorder(), repo) == 0
    paths = Paths(home)
    log = str(home / "Library" / "Logs" / "Theophilus" / "hudson.log")
    assert load(paths.plist("local.theophilus.hudson")) == {
        "Label": "local.theophilus.hudson",
        "ProgramArguments": [str(paths.python), "-I", "-m", "hudson",
                             "serve"],
        "LimitLoadToSessionType": "Aqua",
        "RunAtLoad": True,
        "KeepAlive": {"SuccessfulExit": False},
        "ThrottleInterval": 30,
        "ExitTimeOut": 15,
        "StandardOutPath": log,
        "StandardErrorPath": log,
        "EnvironmentVariables": {
            "HUDSON_DIR": str(paths.support / "Hudson"),
            "LANG": "en_GB.UTF-8",
            "THEOPHILUS_INSTALLED_BY": "deploy/mac/install.py"}}
    # Hudson makes its own folder, and the install makes none.
    assert not os.path.lexists(paths.support / "Hudson")


def test_theophilus_is_told_of_hudson_by_modules_json(home, repo, recorder):
    assert install(recorder(), repo) == 0
    listed = home / "Library" / "Application Support" / "Theophilus" / \
        "modules.json"
    assert variables(home, LABEL)["THEOPHILUS_MODULES"] == str(listed)
    assert json.loads(listed.read_text()) == {"version": 1, "modules": [{
        "id": "hudson", "title": "Hudson",
        "address": "http://127.0.0.1:8644/mcp",
        "clients": str(listed.parent / "Hudson" / "clients"),
        "keeps": "What hudson keeps."}]}


def test_what_hudson_keeps_is_asked_of_the_program_that_is_installed(
        home, repo, recorder):
    """With the variables of its launch agent, once the program is made, and
    for no longer than a check may take."""
    rec = recorder()
    assert install(rec, repo) == 0
    [asked] = [command for command in rec.commands
               if command.kind == "hudson keeps"]
    assert asked.argv == [str(Paths(home).python), "-I", "-m", "hudson",
                          "keeps"]
    assert asked.env == variables(home)
    assert asked.timeout == deployment.CHECK_WAIT and not asked.probe
    kinds = rec.kinds()
    assert max(at for at, kind in enumerate(kinds)
               if kind == "pip install") < kinds.index("hudson keeps")


@pytest.mark.parametrize("said", [None, "", "  "],
                         ids=["it fails", "nothing", "a blank"])
def test_a_service_that_does_not_say_what_it_keeps_is_listed_without_it(
        home, repo, recorder, said):
    rec = recorder(keeps={"hudson": said})
    assert install(rec, repo) == 0, rec.warned
    [listed] = modules(home)
    assert set(listed) == {"id", "title", "address", "clients"}


def test_theophilus_reads_the_list_with_what_hudsons_own_code_says(
        home, repo, recorder, capsys):
    """The sentence that this release's Hudson says is one that this release's
    Theophilus takes."""
    assert composition.main(["keeps"], {composition.DIR: str(home)}) == 0
    says = capsys.readouterr().out.strip()
    assert install(recorder(keeps={"hudson": says}), repo) == 0
    left_out = []
    [module] = modules_in(Paths(home).modules,
                          lambda *left: left_out.append(left))
    assert (module.title, module.keeps, left_out) == ("Hudson", says, [])


def test_the_table_says_of_hudson_what_its_own_code_does():
    given = composition._settings({HUDSON.folder_variable: "/somewhere"})
    assert given.folder.path == Path("/somewhere")
    assert given.port == HUDSON.port
    assert HUDSON.folder_variable == composition.DIR
    assert HUDSON.port_variable == composition.PORT
    assert HUDSON.address_variable == composition.ADDRESS
    assert deployment.ENDPOINT == PATH
    assert Folder(Path("/x")).agent_key.parent == \
        Path("/x") / deployment.CLIENTS


def test_hudson_starts_before_theophilus_and_is_checked_after_it(
        home, repo, recorder):
    rec = recorder()
    assert install(rec, repo, "--safari", "no", "--desktop", "no",
                   "--documents", "no", "--downloads", "no") == 0, rec.warned
    assert steps(rec) == [*MAKES, *STARTS, "hudson check"]
    assert rec.loaded == running(home)
    said = [line for line in rec.said if "Hudson" in line or
            line.startswith(("Starting", "Checking that"))]
    assert said == [
        'Starting Hudson. macOS may notify you that "python" (Hudson) can '
        'run in the background.',
        'Starting Theophilus. macOS may notify you that "python" '
        '(Theophilus) and "caffeinate" (keeps the Mac awake) can run in the '
        'background.',
        "Checking that Theophilus responds at http://127.0.0.1:8642.",
        "Checking that Hudson responds at port 8644."]


# The update.


def test_an_update_stops_hudson_only_once_theophilus_is_gone(
        home, repo, built_wheel, recorder):
    assert install(recorder(), repo) == 0
    rec = SlowToStop(home, LABEL, 40, signed_in=True, loaded=running(home),
                     wheel=built_wheel)
    assert install(rec, repo) == 0, rec.warned
    assert steps(rec) == [*STOPS, *MAKES, *STARTS, "hudson check"]
    assert rec.listed_at[HUDSON.label] == {HUDSON.label}
    kinds = rec.kinds()
    assert kinds[kinds.index("venv") - 1] == \
        "launchctl print local.theophilus.hudson"
    assert [line for line in rec.said if line.startswith("Stopping")] == [
        "Stopping Theophilus to replace its program.", "Stopping Hudson."]
    assert rec.loaded == running(home)


def test_an_update_waits_until_hudson_is_gone_and_only_so_long(
        home, repo, built_wheel, recorder):
    assert install(recorder(), repo) == 0
    before = snapshot(home)
    soon = SlowToStop(home, HUDSON.label, 20, signed_in=True,
                      loaded=running(home), wheel=built_wheel)
    assert install(soon, repo) == 0, soon.warned
    assert soon.clock >= 20
    never = SlowToStop(home, HUDSON.label, 10_000, signed_in=True,
                       loaded=running(home), wheel=built_wheel)
    assert install(never, repo) == 1
    assert never.warned == ["Hudson did not stop within 30 seconds. Wait a "
                            "minute, then run this again."]
    # Theophilus, which had stopped, is started again, and Hudson, still
    # listed, is not.
    assert steps(never) == [*STOPS, *STARTS[1:]]
    assert "  Hudson is still stopping. Run this install again in a minute " \
        "to start it." in never.said
    assert set(snapshot(home)) == set(before)


def test_an_update_from_a_release_without_hudson_installs_it(
        home, repo, recorder):
    assert install(recorder(), repo) == 0
    paths = Paths(home)
    # As an earlier version's install left it.
    paths.plist(HUDSON.label).unlink()
    paths.modules.unlink()
    agent = load(paths.plist(LABEL))
    del agent["EnvironmentVariables"]["THEOPHILUS_MODULES"]
    paths.plist(LABEL).write_bytes(plistlib.dumps(agent))
    loaded = running(home)
    del loaded[HUDSON.label]
    rec = recorder(signed_in=True, loaded=loaded)
    assert install(rec, repo) == 0, rec.warned
    assert steps(rec) == [*STOPS[:2], *MAKES, *STARTS, "hudson check"]
    assert "Stopping Hudson." not in rec.said
    assert rec.loaded == running(home)
    assert [each["id"] for each in modules(home)] == ["hudson"]
    assert variables(home, LABEL)["THEOPHILUS_MODULES"] == str(paths.modules)


@pytest.mark.parametrize("ends", ["fails", "is interrupted"])
def test_an_update_whose_program_is_not_made_starts_again_what_ran(
        home, repo, built_wheel, recorder, ends):
    class Interrupted(Recorder):
        def pip_wheel(self, argv, env, cwd):
            raise KeyboardInterrupt

    assert install(recorder(), repo) == 0
    paths = Paths(home)
    (paths.program / "the old program").write_text("old")
    places = put_data(home)
    before = snapshot(*places, paths.program, paths.agents, paths.modules)
    given = {"signed_in": True, "loaded": running(home), "wheel": built_wheel}
    rec = Interrupted(home, **given) if ends == "is interrupted" else \
        Recorder(home, fail={"pip wheel": 1}, **given)
    assert install(rec, repo) == (130 if ends == "is interrupted" else 1)
    assert steps(rec) == [*STOPS, *MAKES[:3], *STARTS]
    assert [line for line in rec.said if line.endswith(" again.")] == [
        "Starting Hudson again.", "Starting Theophilus again."]
    assert snapshot(*places, paths.program, paths.agents,
                    paths.modules) == before
    assert rec.loaded == running(home)


# What an update carries over.


def test_a_carried_port_is_in_the_launch_agent_the_list_and_the_check(
        home, repo, recorder):
    assert install(recorder(), repo) == 0
    edit_installed(home, HUDSON_PORT="9644", HUDSON_HOSTS="mac.example:9644",
                   HUDSON_DIR="/elsewhere", LANG="xx")
    rec = recorder(signed_in=True, loaded=running(home))
    assert install(rec, repo) == 0, rec.warned
    now = variables(home)
    assert now == {
        "HUDSON_DIR": str(Paths(home).support / "Hudson"),
        "HUDSON_PORT": "9644", "HUDSON_HOSTS": "mac.example:9644",
        "LANG": "en_GB.UTF-8",
        "THEOPHILUS_INSTALLED_BY": "deploy/mac/install.py"}
    [hudson] = modules(home)
    assert hudson["address"] == "http://127.0.0.1:9644/mcp"
    [check] = [command for command in rec.commands
               if command.kind == "hudson check"]
    assert check.env == now
    assert "Checking that Hudson responds at port 9644." in rec.said


@pytest.mark.parametrize("address, url", [
    ("100.101.102.103", "http://100.101.102.103:8644/mcp"),
    ("::1", "http://[::1]:8644/mcp"),
    ("0.0.0.0", "http://127.0.0.1:8644/mcp")])
def test_a_carried_address_is_the_one_theophilus_is_told(
        home, repo, recorder, address, url):
    assert install(recorder(), repo) == 0
    edit_installed(home, HUDSON_ADDRESS=address)
    rec = recorder(signed_in=True, loaded=running(home))
    assert install(rec, repo) == 0, rec.warned
    assert [each["address"] for each in modules(home)] == [url]


@pytest.mark.parametrize("name, value, says", [
    ("HUDSON_PORT", "eighty", "HUDSON_PORT is 'eighty', and a port is a "
     "whole number from 1 to 65535. Correct it, then run this again."),
    # The port 0 is one that the system gives, which no list could name.
    ("HUDSON_PORT", "0", "HUDSON_PORT is '0', and a port is a whole number "
     "from 1 to 65535. Correct it, then run this again."),
    ("HUDSON_HOSTS", "a\nb", "HUDSON_HOSTS contains a control character. "
     "Remove the character, then run this again."),
    ("HUDSON_HOSTS", 7, "HUDSON_HOSTS is not text. Write it as text, then "
     "run this again."),
])
def test_a_carried_variable_that_cannot_be_used_stops_it(
        home, repo, recorder, name, value, says):
    assert install(recorder(), repo) == 0
    edit_installed(home, **{name: value})
    before = snapshot(home)
    rec = recorder(signed_in=True, loaded=running(home))
    assert install(rec, repo) == 1
    assert rec.warned == [
        f"In ~/Library/LaunchAgents/local.theophilus.hudson.plist, {says}"]
    assert rec.changes() == [] and snapshot(home) == before


# The check, and its three ends.


def test_the_check_is_tried_until_hudson_answers_and_can_use_its_store(
        home, repo, recorder):
    rec = recorder(checks={"hudson": [NO_ANSWER, NO_ANSWER, NO_STORE,
                                      ANSWERS]})
    assert install(rec, repo) == 0, rec.warned
    assert rec.kinds().count("hudson check") == 4
    assert rec.said[-4] == \
        "Theophilus is running. Open http://127.0.0.1:8642 in your browser."


@pytest.mark.parametrize("check, says", [
    (NO_ANSWER, "Hudson did not respond, and Theophilus runs without it. Read "
     "its last lines in ~/Library/Logs/Theophilus/hudson.log."),
    (NO_STORE, "Hudson answers, and cannot use its store: its key file is "
     "missing. Put it back. Theophilus runs without what Hudson keeps."),
], ids=["no answer", "no store"])
def test_an_install_without_hudson_or_its_store_fails_and_theophilus_runs(
        home, repo, recorder, check, says):
    # What the last try says is what is so.
    others = {NO_ANSWER: NO_STORE, NO_STORE: NO_ANSWER}
    rec = recorder(checks={"hudson": [others[check], check]})
    assert install(rec, repo) == 1
    assert rec.warned == [says]
    assert rec.loaded == running(home)
    tries = [command for command in rec.commands
             if command.kind == "hudson check"]
    # For a minute at the most, though each try takes all that it may.
    assert 30 <= rec.clock <= 60 - tries[-1].timeout


def test_hudson_is_not_checked_where_theophilus_does_not_answer(
        home, repo, recorder):
    rec = recorder(answering=False)
    assert install(rec, repo) == 1
    assert rec.warned[0].startswith("Theophilus did not respond")
    assert "hudson check" not in rec.kinds()


def test_hudson_that_macos_does_not_start_keeps_theophilus_from_nothing(
        home, repo, recorder):
    rec = recorder(fail={STARTS[0]: 5})
    assert install(rec, repo) == 1
    assert rec.warned == [
        f"macOS did not start Hudson ({STARTS[0]} failed). "
        f"{deployment.LOGIN_ITEMS} Theophilus runs without it."]
    assert set(rec.loaded) == {LABEL, AWAKE_LABEL}
    assert "Checking that Theophilus responds at http://127.0.0.1:8642." in \
        rec.said
    assert "hudson check" not in rec.kinds()


# The removal.


def test_a_removal_stops_hudson_after_theophilus_and_keeps_what_it_keeps(
        home, repo, built_wheel, recorder):
    assert install(recorder(), repo) == 0
    places = put_data(home)
    before = snapshot(*places)
    rec = SlowToStop(home, LABEL, 40, signed_in=True, loaded=running(home),
                     wheel=built_wheel)
    assert remove(rec) == 0, rec.warned
    assert steps(rec) == STOPS
    assert rec.listed_at[HUDSON.label] == {HUDSON.label}
    assert "Stopping Hudson." in rec.said
    paths = Paths(home)
    assert not os.path.lexists(paths.plist(HUDSON.label))
    assert not os.path.lexists(paths.modules)
    assert snapshot(*places) == before


def test_a_removal_with_the_data_removes_what_hudson_keeps(
        home, repo, recorder):
    assert install(recorder(), repo) == 0
    put_data(home)
    rec = recorder(signed_in=True, loaded=running(home))
    assert remove(rec, "--data", "yes", "--sign-in", "yes") == 0, rec.warned
    assert not os.path.lexists(Paths(home).support)


def test_a_removal_finds_hudson_alone(home, repo, recorder):
    """As where a removal was stopped half way, or an earlier release was
    gone back to and removed."""
    assert install(recorder(), repo) == 0
    paths = Paths(home)
    for label in (LABEL, AWAKE_LABEL):
        paths.plist(label).unlink()
    rec = recorder(loaded={HUDSON.label: str(paths.plist(HUDSON.label))})
    assert remove(rec) == 0, rec.warned
    assert rec.loaded == {}
    assert not os.path.lexists(paths.plist(HUDSON.label))


# The dry runs.


def test_the_dry_runs_name_every_step_of_hudsons_and_change_nothing(
        home, repo, built_wheel, recorder):
    assert install(recorder(), repo) == 0
    put_data(home)
    before = snapshot(home)
    given = {"signed_in": True, "loaded": running(home), "wheel": built_wheel}
    rec = DryRecorder(home, **given)
    assert install(rec, repo, "--dry-run") == 0, rec.warned
    removal = DryRecorder(home, **given)
    assert remove(removal, "--dry-run", "--data", "yes") == 0, removal.warned
    assert snapshot(home) == before
    assert all(command.probe for command in rec.commands + removal.commands)
    said = "\n".join(rec.said)
    for shown in (
            "$ /bin/launchctl bootout gui/777/local.theophilus.hudson",
            "write ~/Library/LaunchAgents/local.theophilus.hudson.plist",
            "write ~/Library/Application Support/Theophilus/modules.json",
            "$ /bin/launchctl bootstrap gui/777 ~/Library/LaunchAgents/"
            "local.theophilus.hudson.plist", "-I -m hudson keeps",
            "-I -m hudson check"):
        assert shown in said, shown
    said = "\n".join(removal.said)
    for shown in (
            "$ /bin/launchctl bootout gui/777/local.theophilus.hudson",
            "remove ~/Library/LaunchAgents/local.theophilus.hudson.plist",
            "remove ~/Library/Application Support/Theophilus/modules.json",
            "remove ~/Library/Application Support/Theophilus/Hudson"):
        assert shown in said, shown


# A service made up, in the table and nowhere else.


@pytest.fixture
def second(monkeypatch) -> Service:
    """A second row of the table, drawn at random."""
    word = "".join(random.choices(string.ascii_lowercase, k=9))
    made = Service(
        title=word.capitalize(), package=word,
        label=f"local.theophilus.{word}", variables=word.upper(),
        folder=word.capitalize(), port=random.randrange(20_000, 60_000),
        log=f"{word}.log")
    monkeypatch.setattr(deployment, "SERVICES", (*SERVICES, made))
    return made


def test_a_second_service_in_the_table_goes_the_whole_way(
        home, repo, recorder, second):
    paths = Paths(home)
    first = recorder()
    assert install(first, repo) == 0, first.warned
    assert set(first.loaded) == {LABEL, AWAKE_LABEL, HUDSON.label,
                                 second.label}
    agent = load(paths.plist(second.label))
    assert agent["ProgramArguments"][1:] == ["-I", "-m", second.package,
                                             "serve"]
    assert agent["EnvironmentVariables"][f"{second.variables}_DIR"] == \
        str(paths.support / second.folder)
    assert agent["StandardErrorPath"] == str(paths.printed / second.log)
    assert [(each["id"], each["title"], each["address"], each["keeps"])
            for each in modules(home)] == [
        ("hudson", "Hudson", "http://127.0.0.1:8644/mcp",
         "What hudson keeps."),
        (second.package, second.title,
         f"http://127.0.0.1:{second.port}/mcp",
         f"What {second.package} keeps.")]
    assert first.kinds()[-2:] == ["hudson check", f"{second.package} check"]

    places = put_data(home)
    before = snapshot(*places)
    update = recorder(signed_in=True, loaded=first.loaded, checks={
        second.package: [(1, "nothing")]})
    assert install(update, repo) == 1
    assert update.warned == [
        f"{second.title} did not respond, and Theophilus runs without it. "
        f"Read its last lines in ~/Library/Logs/Theophilus/{second.log}."]
    booted = [kind.split(" ", 1)[1] for kind in update.kinds()
              if kind.startswith("launchctl boot")]
    assert booted == [
        f"bootout {LABEL}", f"bootout {AWAKE_LABEL}",
        f"bootout {HUDSON.label}", f"bootout {second.label}",
        f"bootstrap {HUDSON.label}.plist", f"bootstrap {second.label}.plist",
        f"bootstrap {LABEL}.plist", f"bootstrap {AWAKE_LABEL}.plist"]
    assert snapshot(*places) == before

    rec = recorder(signed_in=True, loaded=update.loaded)
    assert remove(rec, "--data", "yes") == 0, rec.warned
    assert any(f"what Hudson keeps, what {second.title} keeps" in line
               for line in rec.said)
    assert rec.loaded == {}
    assert os.listdir(paths.agents) == []
    assert os.listdir(paths.support) == ["Provider"]


# Hudson itself.


def launching(home, repo, recorder) -> tuple[Launching, int]:
    """A Recorder that runs Hudson itself, for an install over an earlier one,
    in which Hudson was given a port that is free; and that port."""
    assert install(recorder(), repo) == 0
    with socket.create_server(("127.0.0.1", 0)) as free:
        port = free.getsockname()[1]
    edit_installed(home, HUDSON_PORT=str(port))
    return Launching(home, HUDSON, signed_in=True, loaded=running(home),
                     real_wheel=True), port


@needs_wheelhouse
def test_hudson_itself_runs_by_its_launch_agent_where_the_list_says(
        home, repo, recorder):
    rec, port = launching(home, repo, recorder)
    try:
        assert install(rec, repo) == 0, (rec.warned, rec.outputs)
        [hudson] = modules(home)
        key = (Path(hudson["clients"]) / "agent.key").read_text().strip()
        url = urlsplit(hudson["address"])
        assert url.port == port
        assert hudson["keeps"].startswith("Hudson keeps the user's ")
        statuses = []
        for headers in ({}, {"Authorization": f"Bearer {key}"}):
            asked = http.client.HTTPConnection(url.hostname, url.port,
                                               timeout=30)
            asked.request("POST", url.path, body="{}", headers={
                **headers, "Content-Type": "application/json",
                "Accept": "application/json, text/event-stream"})
            statuses.append(asked.getresponse().status)
            asked.close()
        # Without the key it is refused; with it, only what was asked is.
        assert statuses == [401, 400]
        assert Paths(home).kept_by(HUDSON).stat().st_mode & 0o777 == 0o700
    finally:
        assert rec.stop() == 0


@needs_wheelhouse
def test_hudsons_own_check_tells_an_install_that_its_store_cannot_be_used(
        home, repo, recorder):
    rec, _ = launching(home, repo, recorder)
    kept = Folder(Paths(home).kept_by(HUDSON))
    kept.make()
    # As where the key of a store was lost.
    kept.store.write_bytes(b"what was kept")
    try:
        assert install(rec, repo) == 1
        assert rec.warned == [
            f"{NO_STORE[1]} Theophilus runs without what Hudson keeps."]
        assert rec.loaded == running(home)
        assert kept.store.read_bytes() == b"what was kept"
    finally:
        assert rec.stop() == 0
