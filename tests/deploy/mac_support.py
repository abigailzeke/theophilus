"""What the Mac install's tests share, run with Theophilus's own:

  pytest tests/deploy tests/theophilus

Nothing of the real Mac is touched. Each test runs the install, its update
or the removal against a home folder of its own, in a temporary folder,
with a Recorder as its System. The Recorder records every command, answers
launchctl, the login shell, Claude Code and npm itself, runs a stand-in for
each service's check, and runs plutil, python -m venv and pip for real against
the temporary folder. Any other command fails the test.

plutil comes with macOS alone. Where it is missing the Recorder checks a
launch agent itself, by Python's own reader of property lists, and the test
of plutil's own answer is skipped.

pip has no network here. It builds and installs offline from the folder
that THEOPHILUS_WHEELHOUSE names, which holds the wheels for this Python of
every package of the two lists that an install takes, as this fills it:

  pip download --require-hashes --only-binary :all: --dest <folder> \
      -r deploy/requirements.txt -r deploy/build-requirements.txt

A list is installed for real only where a test asks for the real program,
since it takes some seconds; for any other the Recorder answers that it was.
Without that folder the Recorder answers pip itself, and the tests that need
the real program are skipped.

This module has a name of its own, and conftest.py beside it holds only
the fixtures, since tests/theophilus has a conftest.py too, and a test that
imported from conftest would get whichever was imported first."""

import json
import os
import plistlib
import re
import shutil
import stat
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from xml.parsers.expat import ExpatError

import pytest
from packaging.requirements import Requirement

REPO = Path(__file__).resolve().parents[2]
DEPLOY = str(REPO / "deploy" / "mac")
if DEPLOY not in sys.path:
    sys.path.insert(0, DEPLOY)

import deployment  # noqa: E402

WHEELHOUSE = os.environ.get("THEOPHILUS_WHEELHOUSE") or None
needs_wheelhouse = pytest.mark.skipif(
    WHEELHOUSE is None, reason="THEOPHILUS_WHEELHOUSE names no folder of "
    "wheels, and pip has no network")

PLUTIL = "/usr/bin/plutil"
needs_plutil = pytest.mark.skipif(
    not os.access(PLUTIL, os.X_OK), reason="plutil comes with macOS alone")

UID = 777
# The locales locale -a gives, in part, as this Mac gives them.
LOCALES = ("C", "POSIX", "en_GB.UTF-8", "en_US.UTF-8")
LAUNCHER = Path(".local") / "bin" / "claude"
TARGET = Path(".local") / "share" / "claude" / "versions" / "2.1.337"


@dataclass
class Command:
    argv: list[str]
    env: dict | None
    cwd: str | None
    probe: bool
    detached: bool = False
    timeout: float | None = None

    @property
    def kind(self) -> str:
        return kind(self.argv)


def kind(argv: list[str]) -> str:
    """A command's kind, in a few words: what a test asserts on."""
    program = argv[0]
    if program == "/bin/zsh":
        return "login shell"
    if program == "/bin/launchctl":
        return f"launchctl {argv[1]} {argv[-1].rsplit('/', 1)[-1]}"
    if program == PLUTIL:
        return f"plutil {Path(argv[-1]).name}"
    if program == "/usr/bin/locale":
        return "locale " + " ".join(argv[1:])
    if program.endswith("/claude") and argv[1:2] == ["auth"]:
        return f"claude auth {argv[2]}"
    if program.endswith("/npm"):
        return "npm " + " ".join(argv[1:])
    if argv[1:3] == ["-m", "venv"]:
        return "venv"
    if argv[1:4] == ["-I", "-m", "pip"]:
        return f"pip {argv[4]}" + (" to build" if "--target" in argv else "")
    if argv[1:3] == ["-I", "-m"]:
        return " ".join(argv[3:])
    return "unknown: " + " ".join(argv)


# A stand-in for a service's check: says its one line, and exits with a code.
CHECK = "import sys; print(sys.argv[1], file=sys.stderr); " \
    "sys.exit(int(sys.argv[2]))"


def service_text(label: str, path: str) -> str:
    """What launchctl print says of a running launch agent."""
    return (f"gui/{UID}/{label} = {{\n\tactive count = 1\n\tpath = {path}\n"
            f"\ttype = LaunchAgent\n\tstate = running\n\n\tpid = 4242\n}}\n")


class Recorder(deployment.System):
    """A System for a test: the home folder given, every command recorded,
    and each answered as the test sets it."""

    def __init__(self, home: Path, *, signed_in: bool = False,
                 loaded: dict | None = None, path: str | None = None,
                 lang: str | None = "en_GB.UTF-8", macos: str = "15.1",
                 python: tuple = (3, 14, 0), interactive: bool = False,
                 typed: tuple = (), answering: bool = True,
                 fail: dict | None = None, consents: dict | None = None,
                 wheel: Path | None = None, real_wheel: bool = False,
                 shell_extra: tuple = (), locales: tuple = LOCALES,
                 other_folders: tuple = (), machine: str = "arm64",
                 checks: dict | None = None, keeps: dict | None = None):
        super().__init__(home=home, environ=dict(os.environ))
        self.commands: list[Command] = []
        self.said: list[str] = []
        self.warned: list[str] = []
        self.asked: list[str] = []
        self.signed = signed_in
        self.loaded = dict(loaded or {})
        self.path = path if path is not None else \
            f"{home / LAUNCHER.parent}:/usr/bin:/bin:/usr/sbin:/sbin"
        self.lang = lang
        self.macos = macos
        self.version = python
        self.is_interactive = interactive
        self.typed = list(typed)
        self.answering = answering
        self.fail = dict(fail or {})
        self.consent_answers = dict(consents or {})
        self.wheel = wheel
        self.real_wheel = real_wheel
        self.outputs: list[str] = []
        self.url = None
        self.shell_extra = list(shell_extra)
        self.locales = list(locales)
        self.other_folders = [Path(folder) for folder in other_folders]
        self.processor = machine
        # What each service's check says, by its package: a code and a line
        # for each try, the last of them for every try after it.
        self.checks = {package: list(said)
                       for package, said in (checks or {}).items()}
        # What each service says that it keeps, by its package, None for one
        # that does not say. One that is not here says a sentence made up.
        self.kept = dict(keeps or {})
        # A clock of its own, which goes forward only when the install
        # sleeps, so that a wait that never ends ends at once.
        self.clock = 0.0

    # What the install reads of the Mac.

    def uid(self):
        return UID

    def macos_version(self):
        return self.macos

    def machine(self):
        return self.processor

    def python_version(self):
        return self.version

    def login_shell(self):
        return "/bin/zsh"

    def other_agent_folders(self):
        return list(self.other_folders)

    def interactive(self):
        return self.is_interactive

    def ask(self, prompt):
        self.asked.append(prompt)
        return self.typed.pop(0)

    def say(self, line):
        self.said.append(line)

    def warn(self, line):
        self.warned.append(line)

    def sleep(self, seconds):
        self.clock += seconds

    def monotonic(self):
        return self.clock

    def answers(self, url, within):
        self.url = url
        return self.answering

    # The seam.

    def run(self, command, *, env=None, cwd=None, capture=True,
            probe=False, timeout=None, detached=False):
        argv = [str(part) for part in command]
        recorded = Command(argv, None if env is None else dict(env),
                           None if cwd is None else str(cwd), probe,
                           detached, timeout)
        self.commands.append(recorded)
        what = recorded.kind
        if what in self.fail:
            return deployment.Done(self.fail[what], "", f"{what} failed")
        if what == "login shell":
            # What printf and env -0 print, after a startup file's banner:
            # the marker, then each variable ended by a NUL.
            entries = [f"PATH={self.path}", f"HOME={self.home}",
                       *self.shell_extra]
            if self.lang:
                entries.append(f"LANG={self.lang}")
            return deployment.Done(0, "Last login: today\n" +
                                   deployment.SHELL_MARKER + "\0" +
                                   "".join(f"{entry}\0" for entry in entries))
        if what == "locale -a":
            return deployment.Done(0, "".join(f"{name}\n"
                                              for name in self.locales))
        if what.startswith("launchctl "):
            return self.launchctl(argv)
        if what == "claude auth status":
            return deployment.Done(0 if self.signed else 1, json.dumps(
                {"loggedIn": self.signed,
                 "authMethod": "claude.ai" if self.signed else "none"}))
        if what == "claude auth login":
            # Claude Code keeps its own state in the configuration directory
            # it signs in.
            self.signed = True
            folder = Path(env["CLAUDE_CONFIG_DIR"])
            if folder.is_dir():
                (folder / ".claude.json").write_text("{}")
            return deployment.Done(0)
        if what == "claude auth logout":
            self.signed = False
            return deployment.Done(0)
        if what == "npm ci":
            if not npm_ci(Path(cwd)):
                return deployment.Done(1, "", "npm error The `npm ci` "
                                       "command can only install with an "
                                       "existing package-lock.json")
            return deployment.Done(0)
        if what == "npm run build":
            built = Path(cwd).parent / "src" / "theophilus" / "app_files"
            built.mkdir(parents=True, exist_ok=True)
            (built / "index.html").write_text("<!doctype html>")
            return deployment.Done(0)
        if what == "venv":
            return self.really(argv, env, cwd)
        if what.startswith("plutil local.theophilus."):
            return self.plutil(argv, env, cwd)
        if what in [f"{service.package} check"
                    for service in deployment.SERVICES]:
            return self.check(argv[3], env)
        if what in [f"{service.package} keeps"
                    for service in deployment.SERVICES]:
            return self.keeps(argv[3], env)
        if what == "pip wheel":
            return self.pip_wheel(argv, env, cwd)
        if what in ("pip install", "pip install to build"):
            if WHEELHOUSE is None or "-r" in argv and not self.real_wheel:
                return deployment.Done(0)
            return self.really(argv, self.offline(env), cwd)
        raise AssertionError(f"the install ran a command no test expects: "
                             f"{argv}")

    def really(self, argv, env, cwd):
        done = super().run(argv, env=env, cwd=cwd, capture=True)
        self.outputs.append(done.out + done.err)
        return done

    def plutil(self, argv, env, cwd):
        if os.access(PLUTIL, os.X_OK):
            return self.really(argv, env, cwd)
        try:
            plistlib.loads(Path(argv[-1]).read_bytes())
        except (OSError, plistlib.InvalidFileException, ExpatError) as error:
            return deployment.Done(1, "", str(error))
        return deployment.Done(0)

    def check(self, package, env):
        said = self.checks.get(package) or [(0, f"{package} answers.")]
        code, line = said.pop(0) if len(said) > 1 else said[0]
        return self.really([sys.executable, "-I", "-c", CHECK, line,
                            str(code)], env, None)

    def keeps(self, package, env):
        said = self.kept.get(package, f"What {package} keeps.")
        return deployment.Done(1, "", "it does not say") if said is None \
            else deployment.Done(0, f"{said}\n")

    def offline(self, env):
        return {**(env if env is not None else self.environ),
                "PIP_NO_INDEX": "1", "PIP_FIND_LINKS": WHEELHOUSE,
                "PIP_NO_CACHE_DIR": "1",
                "PIP_DISABLE_PIP_VERSION_CHECK": "1"}

    def pip_wheel(self, argv, env, cwd):
        into = Path(argv[argv.index("--wheel-dir") + 1])
        if self.real_wheel:
            return self.really(argv, self.offline(env), cwd)
        into.mkdir(parents=True, exist_ok=True)
        if self.wheel is not None:
            shutil.copyfile(self.wheel, into / self.wheel.name)
        else:
            (into / "theophilus-0.1.0-py3-none-any.whl").write_bytes(b"")
        return deployment.Done(0)

    def launchctl(self, argv):
        verb = argv[1]
        if verb == "print":
            label = argv[2].split("/", 2)[2]
            if label in self.loaded:
                return deployment.Done(0, service_text(label,
                                                       self.loaded[label]))
            return deployment.Done(
                113, "", f"Could not find service \"{label}\" in domain "
                f"for user gui: {UID}")
        if verb == "bootstrap":
            assert argv[2] == f"gui/{UID}"
            with open(argv[3], "rb") as file:
                content = plistlib.load(file)
            self.loaded[content["Label"]] = argv[3]
            if content["Label"] == deployment.CONSENTS_LABEL:
                self.consents_job(content["ProgramArguments"])
            return deployment.Done(0)
        if verb == "bootout":
            label = argv[2].split("/", 2)[2]
            if self.loaded.pop(label, None) is None:
                return deployment.Done(
                    3, "", "Boot-out failed: 3: No such process")
            return deployment.Done(0)
        raise AssertionError(f"launchctl {verb} is not expected")

    def consents_job(self, arguments):
        """What the one-off job would write, as the test sets it: every
        consent allowed unless the test says otherwise. The job's script is
        not run, since it would ask macOS."""
        assert Path(arguments[2]).is_file()
        result = Path(arguments[3])
        result.write_text(json.dumps(
            {item: self.consent_answers.get(item, "allowed")
             for item in arguments[4:]}))

    # What a test reads back.

    def kinds(self) -> list[str]:
        return [command.kind for command in self.commands]

    def changes(self) -> list[Command]:
        return [command for command in self.commands if not command.probe]


class Launching(Recorder):
    """A Recorder that starts one service for real, as launchd would by its
    launch agent, and runs its own commands. What it started is ended by
    stop."""

    def __init__(self, home, service, **given):
        super().__init__(home, **given)
        self.plist = str(deployment.Paths(home).plist(service.label))
        self.process = None

    def launchctl(self, argv):
        done = super().launchctl(argv)
        if argv[1] == "bootstrap" and argv[3] == self.plist:
            self.start()
        return done

    def start(self):
        with open(self.plist, "rb") as file:
            agent = plistlib.load(file)
        with open(agent["StandardErrorPath"], "ab") as log:
            self.process = subprocess.Popen(
                agent["ProgramArguments"], stdout=log, stderr=log,
                env=agent["EnvironmentVariables"])

    def stop(self) -> int | None:
        """The code that the service ended with, none where none runs."""
        if self.process is None:
            return None
        self.process.terminate()
        code, self.process = self.process.wait(timeout=30), None
        return code

    def check(self, package, env):
        return self.really([str(deployment.Paths(self.home).python), "-I",
                            "-m", package, "check"], env, None)

    def keeps(self, package, env):
        return self.really([str(deployment.Paths(self.home).python), "-I",
                            "-m", package, "keeps"], env, None)

    def sleep(self, seconds):
        super().sleep(seconds)
        if self.process is not None:
            time.sleep(0.2)


class DryRecorder(deployment.DryRun, Recorder):
    """A dry run, with the Recorder's answers to the commands it runs:
    only the probes reach the Recorder."""


# The home folder, the copy of the repository and the data.


def make_home(tmp_path: Path) -> Path:
    """A home folder as a Mac makes one, with a space in its name, and
    Claude Code installed by its native installer: a launcher in
    ~/.local/bin that is a link to the version it runs."""
    home = tmp_path / "Ana Lima"
    for folder in ("Library/Application Support", "Library/Logs",
                   "Desktop", "Documents", "Downloads"):
        (home / folder).mkdir(parents=True)
    target = home / TARGET
    target.parent.mkdir(parents=True)
    target.write_text("#!/bin/sh\nexit 99\n")
    target.chmod(0o755)
    (home / LAUNCHER).parent.mkdir(parents=True)
    (home / LAUNCHER).symlink_to(target)
    return home


def locked(name: str) -> list[tuple[Requirement, list[str]]]:
    """The entries of a list of deploy/, each as pip reads it, with its
    hashes."""
    listed = (REPO / "deploy" / name).read_text()
    entries = re.sub(r"^#.*\n", "", listed, flags=re.M).replace(
        " \\\n", " ").splitlines()
    return [(Requirement(entry.partition(" --hash=")[0]),
             re.findall(r"--hash=(\S+)", entry)) for entry in entries]


def versions_for(listed: list[tuple[Requirement, list[str]]],
                 markers: dict[str, str] | None = None) -> dict[str, str]:
    """The version of each package that a list names for a machine, by what a
    marker reads of it; for this one, where nothing is given. Fails for a
    package that is named for it at two."""
    named = [(each.name, str(each.specifier).removeprefix("=="))
             for each, _ in listed
             if each.marker is None or each.marker.evaluate(markers)]
    versions = dict(named)
    assert len(versions) == len(named), (named, markers)
    return versions


def copy_repository(into: Path, built: bool) -> Path:
    """A copy of the repository as a user has one: the project, its
    sources, the lists of its packages and the App's source with its
    lockfile, with the App's built files when built."""
    copy = into / "copy of theophilus"
    copy.mkdir()
    for name in ("pyproject.toml", "README.md", ".gitignore"):
        shutil.copyfile(REPO / name, copy / name)
    ignore = shutil.ignore_patterns("__pycache__", "app_files")
    shutil.copytree(REPO / "src", copy / "src", ignore=ignore)
    (copy / "deploy").mkdir()
    for name in ("requirements.txt", "build-requirements.txt"):
        shutil.copyfile(REPO / "deploy" / name, copy / "deploy" / name)
    (copy / "web").mkdir()
    for name in ("package.json", "package-lock.json"):
        shutil.copyfile(REPO / "web" / name, copy / "web" / name)
    if built:
        app = copy / "src" / "theophilus" / "app_files"
        (app / "assets").mkdir(parents=True)
        (app / "index.html").write_text("<!doctype html><title>App</title>")
        (app / "assets" / "index.js").write_text("console.log(1)")
    return copy


def npm_ci(web: Path) -> bool:
    """What npm ci leaves in web/: node_modules emptied, then a folder for
    each package the lockfile lists, and npm's record of them, which lists
    the lockfile's packages without its root entry. False, with nothing
    changed, when there is no lockfile to read, where npm ci fails."""
    try:
        with open(web / "package-lock.json", encoding="utf-8") as file:
            packages = json.load(file)["packages"]
    except (OSError, ValueError, KeyError, TypeError):
        return False
    modules = web / "node_modules"
    if modules.is_dir():
        for entry in modules.iterdir():
            if entry.is_dir() and not entry.is_symlink():
                shutil.rmtree(entry)
            else:
                entry.unlink()
    modules.mkdir(exist_ok=True)
    for place in packages:
        if place:
            (web / place).mkdir(parents=True, exist_ok=True)
    (modules / ".package-lock.json").write_text(json.dumps(
        {"name": "theophilus-app", "lockfileVersion": 3,
         "packages": {place: entry for place, entry in packages.items()
                      if place}}))
    return True


def build_wheel(root: Path) -> Path | None:
    """Theophilus's wheel, built for real, offline, in root, from a copy of
    the repository with the App built; None without a wheelhouse."""
    if WHEELHOUSE is None:
        return None
    copy = copy_repository(root, built=True)
    out = root / "out"
    done = subprocess.run(
        [sys.executable, "-m", "pip", "wheel", "--quiet", "--no-deps",
         "--wheel-dir", str(out), str(copy)],
        env={**os.environ, "PIP_NO_INDEX": "1", "PIP_FIND_LINKS": WHEELHOUSE,
             "PIP_NO_CACHE_DIR": "1", "PIP_DISABLE_PIP_VERSION_CHECK": "1"},
        capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stderr
    return next(out.glob("theophilus-*.whl"))


def install(system, repo, *flags) -> int:
    return deployment.install_main(["--defaults", *flags], system=system,
                                   repo=repo)


def remove(system, *flags) -> int:
    return deployment.remove_main(["--defaults", *flags], system=system)


def running(home: Path) -> dict:
    """launchd's loaded agents once an install has started them."""
    paths = deployment.Paths(home)
    return {label: str(paths.plist(label)) for label in (
        deployment.LABEL, deployment.AWAKE_LABEL,
        *(service.label for service in deployment.SERVICES))}


def put_data(home: Path, workspace: Path | None = None) -> list[Path]:
    """What a Theophilus that has run keeps, and the Workspace with the
    agent's files in it; gives the places, each to be kept byte for
    byte."""
    paths = deployment.Paths(home)
    workspace = workspace or paths.default_workspace
    files = {
        paths.settings / "settings.json": b'{"version": 1, "names": null}',
        paths.settings / "usage.json": b'{"version": 1, "window": 604800}',
        paths.memory / "palace.db": bytes(range(256)) * 8,
        paths.memory / "theophilus.lock": b"",
        paths.conversation / "conversation.db": bytes(range(255)) * 8,
        paths.key_file: b"ab" * 32 + b"\n",
        paths.conversation_key_file: b"cd" * 32,
        paths.log / "theophilus-log.db": b"SQLite format 3\x00" * 4,
        paths.printed_file: b"theophilus: listening on http://127.0.0.1:8642\n",
        paths.provider / ".claude.json": b'{"userID": "made-up"}',
        paths.provider / "projects" / "-ws" / "run.jsonl": b'{"type":"x"}\n',
        workspace / "Florence.md": b"# Five days in Florence\n",
        workspace / ".claude" / "settings.json": b"{}",
    }
    services = [paths.kept_by(service) for service in deployment.SERVICES]
    for folder in services:
        files[folder / "store.db"] = bytes(range(254)) * 8
        files[folder / "keys" / "store.key"] = b"ef" * 32
    for path, content in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    paths.key_file.chmod(0o600)
    paths.conversation_key_file.chmod(0o600)
    return [paths.settings, paths.memory, paths.conversation, paths.key_dir,
            paths.log, paths.printed, paths.provider, workspace, *services]


def snapshot(*places: Path) -> dict:
    """Every file, folder and link under places, with its mode and its
    bytes, or its link's target."""
    found = {}
    for place in places:
        if not os.path.lexists(place):
            found[str(place)] = None
            continue
        found[str(place)] = ("folder", stat.S_IMODE(place.lstat().st_mode))
        for root, folders, files in os.walk(place):
            for name in sorted(folders + files):
                path = Path(root) / name
                mode = stat.S_IMODE(path.lstat().st_mode)
                if path.is_symlink():
                    found[str(path)] = ("link", mode, os.readlink(path))
                elif path.is_dir():
                    found[str(path)] = ("folder", mode)
                else:
                    found[str(path)] = ("file", mode, path.read_bytes())
    return found
