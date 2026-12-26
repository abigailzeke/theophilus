"""Theophilus on a Mac, as the user: its install, its update and its
removal.

install.py and remove.py, beside this module, are the commands a person
runs in Terminal from a copy of the repository. Everything they do to the
Mac goes through a System: every command they run goes through System.run,
and every change to the disk through System's other members. Every path
they use hangs from System.home, but for the system's own folder of launch
agents, which System names. A test gives them a System of its own, with a
home folder of its own and its own answer to each command, and the dry run
is a System that runs only the commands that change nothing and says the
rest.

What the install does, in order, each step said in one line before it is
done, and each step that is already done said so and not done twice:

  1. checks the Mac, and stops with one line, before anything is changed,
     for a Python older than 3.11 or newer than its packages have wheels
     for, a macOS older than 13, a copy that is not the repository's, a
     folder it cannot write, a launch agent of one of its labels that it did
     not write, a login shell that does not answer, Claude Code not found,
     an App that is not built where Node is not found, an App to be built
     from a lockfile it cannot read or into a web/node_modules that is a
     link and is not known to hold what the lockfile lists, and a control
     character in a path it would write;
  2. asks its questions, each with a default and a flag: the Workspace,
     the Mac kept awake on power, the addresses other devices open the
     App at, and, at the first install or when asked for, four of macOS's
     consents; Ctrl-D at a question stops it with one line, before
     anything is changed;
  3. makes Theophilus's folders, each readable by the user alone, and the
     Workspace;
  4. builds the App from web/ with npm, when this copy does not hold it,
     or holds one built before its source last changed; first, npm ci
     installs the App's dependencies whenever web/node_modules does not
     hold the ones web/package-lock.json lists, by npm's own record of what
     it installed there, and the check says which, and why;
  5. runs Claude Code's own sign-in with Theophilus's own configuration
     directory, when that directory holds no sign-in;
  6. writes the launch agents, Theophilus's and one for each service of
     SERVICES, in a folder of its own, and checks them with plutil; on an
     update, every variable of an installed launch agent that the install
     does not write itself is carried over;
  7. stops Theophilus, when it runs, and, once it is gone, each service;
  8. makes the program, a virtual environment made by the Python that runs
     the install, and installs into it the packages deploy/requirements.txt
     names, each by its hash, and the wheel it builds from this copy, with
     the packages deploy/build-requirements.txt names, each by its hash and
     none of them in the program; when any of that fails or is interrupted,
     it puts back the program it replaces and starts again what it stopped;
  9. puts the launch agents in place and starts them, each service's before
     Theophilus's, and writes modules.json, which tells Theophilus of the
     services, each with what its own package says that it keeps;
 10. at the first install or when asked for, asks macOS for the consents
     the user chose, by a one-off launch agent that runs the program's own
     Python, so that macOS holds the same program responsible as for
     Theophilus; the one-off launch agent is removed however the wait
     ends;
 11. checks that Theophilus answers, at the port its launch agent names,
     and each service, by the service's own check, and says where the App
     is; when pdftoppm is not on the login shell's PATH, it says first what
     the agent cannot do without it. An install that ends without a service
     has failed, with Theophilus running, and its last line says why.

It never touches the memory, the conversation, their keys, the settings, what
a service keeps, the log, the sign-in once made, or the Workspace once there.

The removal stops the launch agents and removes them and the program, and
removes what Theophilus keeps, and its sign-in, only on the user's yes. It
never removes a folder that is the Workspace, holds it or is inside it."""

import argparse
import http.client
import json
import os
import platform
import plistlib
import pwd
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from install import NEEDED_PYTHON, NEWEST_PYTHON, PYTHONS

# The launch agents, by their labels: Theophilus's own, the one that keeps
# the Mac awake on power, and the one-off that asks for the consents.
LABEL = "local.theophilus"
AWAKE_LABEL = "local.theophilus.awake"
CONSENTS_LABEL = "local.theophilus.consents"
LABELS = (LABEL, AWAKE_LABEL, CONSENTS_LABEL)


@dataclass(frozen=True)
class Service:
    """A service that runs beside Theophilus by itself, from the same
    program: all that the install, the removal and Theophilus are told of
    it."""
    # What the user knows it by.
    title: str
    # Its package in the program, and its ID in modules.json.
    package: str
    # Its launch agent's.
    label: str
    # What its variables' names begin with.
    variables: str
    # The folder that it keeps everything in, inside Theophilus's own.
    folder: str
    # The port it listens on, unless its launch agent names another.
    port: int
    # The file of what it prints.
    log: str

    @property
    def folder_variable(self) -> str:
        return f"{self.variables}_DIR"

    @property
    def port_variable(self) -> str:
        return f"{self.variables}_PORT"

    @property
    def address_variable(self) -> str:
        return f"{self.variables}_ADDRESS"


# The services, in the order they are started, stopped and checked in. No
# other line of this module names one.
SERVICES = (
    Service(title="Hudson", package="hudson", label="local.theophilus.hudson",
            variables="HUDSON", folder="Hudson", port=8644,
            log="hudson.log"),
)


def labels() -> tuple[str, ...]:
    """The label of every launch agent the install writes."""
    return (*LABELS, *(service.label for service in SERVICES))


# Where every service answers, and the folder, in its own, of its clients'
# keys.
ENDPOINT = "/mcp"
CLIENTS = "clients"

# The exit code of a service's check where the service answers and cannot use
# what it keeps.
UNUSABLE = 3

# Every launch agent the install writes carries this variable, by which it
# knows a launch agent of one of its labels as its own.
MARK = ("THEOPHILUS_INSTALLED_BY", "deploy/mac/install.py")

# The oldest macOS the install accepts. Which Pythons it does is in install.py.
NEEDED_MACOS = 13

# The App's port, as Theophilus's own defaults give it, unless the launch
# agent names another.
DEFAULT_PORT = "8642"
PORT = "THEOPHILUS_PORT"
ADDRESS = "THEOPHILUS_ADDRESS"
HOSTS = "THEOPHILUS_HOSTS"
WORKSPACE = "THEOPHILUS_WORKSPACE"
OFFER_SERVERS_FROM = "THEOPHILUS_OFFER_SERVERS_FROM"
RUN_DIR = "THEOPHILUS_RUN_DIR"
MODULES = "THEOPHILUS_MODULES"

# The awake launch agent's program: caffeinate -s holds the Mac awake while
# it is on power, for as long as the launch agent is loaded.
AWAKE_PROGRAM = ["/usr/bin/caffeinate", "-s"]

# What launchd waits after SIGTERM before SIGKILL, longer than Theophilus's
# own orderly stop, which can take about 95 seconds; and how long the
# install waits for a launch agent to be gone once it is booted out.
EXIT_TIMEOUT = 120
STOP_WAIT = EXIT_TIMEOUT + 15

# The same for a service, whose own orderly stop takes some 5 seconds.
SERVICE_EXIT_TIMEOUT = 15
SERVICE_STOP_WAIT = SERVICE_EXIT_TIMEOUT + 15

# How long the install waits for the login shell, for macOS's consent
# dialogs to be answered, and for Theophilus, and then each service, to answer
# once started; and how long one try of a service's check may take.
SHELL_WAIT = 30
CONSENTS_WAIT = 600
ANSWER_WAIT = 60
CHECK_WAIT = 15

# The LANG of Theophilus's runs where the login shell has none, or one that
# is not a locale.
DEFAULT_LANG = "en_US.UTF-8"

# The consents the install can ask for: each with its question's subject,
# and where System Settings lists it.
CONSENTS = {
    "safari": ("control Safari", "Automation"),
    "desktop": ("use your Desktop folder", "Files and Folders"),
    "documents": ("use your Documents folder", "Files and Folders"),
    "downloads": ("use your Downloads folder", "Files and Folders"),
}
FOLDERS = {"desktop": "Desktop", "documents": "Documents",
           "downloads": "Downloads"}

# What marks where the login shell's environment begins in its output,
# after whatever its startup files print. The environment follows it, each
# variable ended by a NUL, which no value can hold.
SHELL_MARKER = "__THEOPHILUS_LOGIN_SHELL__"
SHELL_ASKED = f"/usr/bin/printf '%s\\0' {SHELL_MARKER}; /usr/bin/env -0"

# One name a phone reaches the Mac by, as the composition root reads
# THEOPHILUS_HOSTS: a name or an IPv4 address, or an IPv6 address in
# brackets, then a port, if one is given.
_HOST_LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?"
_HOST = re.compile(rf"(?:{_HOST_LABEL}(?:\.{_HOST_LABEL})*|"
                   r"\[[0-9A-Fa-f:.]+\])(?::([0-9]{1,5}))?")

RISK = ("The agent runs as your user account. It can read and change "
        "anything you can, and is limited only by the permissions you allow "
        "in the App.")
LOGIN_ITEMS = ("If it is switched off in System Settings > General > Login "
               "Items, switch it on, then run this again.")

# The line of a question that Ctrl-D answers: the questions come before
# anything is changed, by the install and by the removal alike.
NO_ANSWER = ("No answer was given, and nothing was changed. Run this again to "
             "answer the questions.")

# The line of Ctrl-C, by the install and by the removal.
STOPPED = "Stopped. Run this again to finish."

# What to do where pip failed, by why it did, which its own output says.
PIP_FAILED = ("If pip could not connect, check your network connection, then "
              "run this again. If a hash did not match, the package that pip "
              "was sent is not the one Theophilus was tested with, and was "
              "not installed: run this again on another network.")

# The line of an install whose login shell's PATH has no pdftoppm, the
# program of poppler's that Claude Code's Read renders a PDF's pages
# with: without it, a Read by page fails, whatever the PDF's length, and a
# Read of the whole PDF does not need it. A notice, never a stop.
NO_PDFTOPPM = ("pdftoppm was not found on your login shell's PATH, so your "
               "agent cannot read a PDF by page. To install it: brew install "
               "poppler")


class Stop(Exception):
    """The install, or the removal, stops: the message is one line that
    says what failed and what to do."""


@dataclass(frozen=True)
class Done:
    """What a command gave: its exit code and what it printed."""
    code: int
    out: str = ""
    err: str = ""
    timed_out: bool = False


@dataclass(frozen=True)
class Paths:
    """Every place the install uses, from the home folder."""
    home: Path

    @property
    def support(self) -> Path:
        return self.home / "Library" / "Application Support" / "Theophilus"

    @property
    def settings(self) -> Path:
        return self.support / "Settings"

    @property
    def memory(self) -> Path:
        return self.support / "Memory"

    @property
    def key_dir(self) -> Path:
        return self.support / "Key"

    @property
    def key_file(self) -> Path:
        return self.key_dir / "memory.key"

    @property
    def conversation(self) -> Path:
        """The folder of the conversation's own record."""
        return self.support / "Conversation"

    @property
    def conversation_key_file(self) -> Path:
        return self.key_dir / "conversation.key"

    @property
    def log(self) -> Path:
        return self.support / "Log"

    @property
    def provider(self) -> Path:
        return self.support / "Provider"

    @property
    def runs(self) -> Path:
        """The folder each run of Claude Code is given its MCP servers and
        the session context in, each a file the user alone can read, that
        Theophilus removes as the run ends and clears at its start: it
        holds nothing once Theophilus has stopped, but what a crash left,
        so the removal always removes it."""
        return self.support / "Runs"

    @property
    def program(self) -> Path:
        return self.support / "Program"

    @property
    def previous(self) -> Path:
        """The program being replaced, while its replacement is made."""
        return self.support / "Program.previous"

    @property
    def discarded(self) -> Path:
        """A half-made program, set aside while the old one is put back,
        and removed once it is."""
        return self.support / "Program.discarded"

    @property
    def python(self) -> Path:
        return self.program / "bin" / "python"

    @property
    def printed(self) -> Path:
        """The folder of what Theophilus's processes print."""
        return self.home / "Library" / "Logs" / "Theophilus"

    @property
    def printed_file(self) -> Path:
        return self.printed / "theophilus.log"

    @property
    def awake_printed(self) -> Path:
        return self.printed / "awake.log"

    @property
    def modules(self) -> Path:
        """The list of the services, which tells Theophilus of them. It is
        written at each install, and holds nothing of the user's, so the
        removal always removes it."""
        return self.support / "modules.json"

    def kept_by(self, service: Service) -> Path:
        """The folder that a service keeps everything in, which it makes."""
        return self.support / service.folder

    def printed_by(self, service: Service) -> Path:
        return self.printed / service.log

    @property
    def agents(self) -> Path:
        return self.home / "Library" / "LaunchAgents"

    def plist(self, label: str) -> Path:
        return self.agents / f"{label}.plist"

    @property
    def default_workspace(self) -> Path:
        return self.home / "Theophilus"

    @property
    def claude_code_file(self) -> Path:
        """The user's own Claude Code configuration file, whose user's MCP
        servers the settings screen offers to copy: Theophilus reads it
        when asked, and never writes it."""
        return self.home / ".claude.json"

    @property
    def kept(self) -> tuple[Path, ...]:
        """What Theophilus keeps: the settings, the memory, the
        conversation, their keys, what each service keeps and the log, with
        what its processes print."""
        return (self.settings, self.memory, self.conversation, self.key_dir,
                *(self.kept_by(service) for service in SERVICES),
                self.log, self.printed)

    def shown(self, path: Path | str) -> str:
        """path, with the home folder written as ~."""
        path = str(path)
        home = str(self.home)
        if path == home:
            return "~"
        if path.startswith(home + os.sep):
            return "~" + path[len(home):]
        return path


class System:
    """This Mac, as the install sees it. Every command goes through run,
    and every change to the disk through make_dir, write, copy, move,
    remove and remove_empty."""

    dry_run = False
    hinted = False

    def __init__(self, home: Path | None = None,
                 environ: Mapping[str, str] | None = None) -> None:
        self.environ = dict(os.environ if environ is None else environ)
        self.home = Path(home) if home is not None else Path.home()

    # What the install reads of the Mac.

    def uid(self) -> int:
        return os.getuid()

    def macos_version(self) -> str:
        return platform.mac_ver()[0]

    def machine(self) -> str:
        """This Mac's processor, as platform.machine() names it: arm64 or
        x86_64."""
        return platform.machine()

    def python_version(self) -> tuple[int, ...]:
        return tuple(sys.version_info[:3])

    def python(self) -> str:
        """The Python that runs the install, and makes the program."""
        return sys.executable

    def base_python(self) -> str:
        """The program macOS holds responsible for a virtual environment
        that python makes: the Python it is made from, its links
        followed."""
        return os.path.realpath(getattr(sys, "_base_executable",
                                        sys.executable))

    def login_shell(self) -> str:
        return pwd.getpwuid(os.getuid()).pw_shell or "/bin/zsh"

    def other_agent_folders(self) -> list[Path]:
        """The folders of launch agents outside the home folder that
        launchd loads into the user's login session too."""
        return [Path("/Library/LaunchAgents")]

    def interactive(self) -> bool:
        return sys.stdin.isatty()

    def ask(self, prompt: str) -> str:
        try:
            return input(prompt)
        except EOFError:
            # Ctrl-D leaves the cursor after the question, so the line that
            # stops the run begins on a line of its own.
            print(flush=True)
            raise

    def say(self, line: str) -> None:
        print(line, flush=True)

    def warn(self, line: str) -> None:
        print(line, file=sys.stderr, flush=True)

    def sleep(self, seconds: float) -> None:
        time.sleep(seconds)

    def monotonic(self) -> float:
        return time.monotonic()

    def answers(self, url: str, within: float) -> bool:
        """Whether url answers with 200 within the seconds given. An
        address that cannot be read is an address that does not answer."""
        deadline = self.monotonic() + within
        while True:
            try:
                with urllib.request.urlopen(url, timeout=2) as response:
                    if response.status == 200:
                        return True
            except (OSError, urllib.error.URLError, ValueError,
                    http.client.HTTPException):
                pass
            if self.monotonic() >= deadline:
                return False
            self.sleep(1)

    def temporary_folder(self) -> Path:
        return Path(tempfile.mkdtemp(prefix="theophilus-install-"))

    # The one seam for commands.

    def run(self, command: Sequence[str], *,
            env: Mapping[str, str] | None = None, cwd: Path | None = None,
            capture: bool = True, probe: bool = False,
            timeout: float | None = None, detached: bool = False) -> Done:
        """Runs command, with env as its whole environment, or the
        install's own when None. A command that waits on the person, such
        as a sign-in, is run with capture False and has the terminal. probe
        marks a command that changes nothing, which a dry run runs too.
        detached runs it in a session of its own, where it has no terminal:
        an interactive shell takes the terminal for its own process group
        and need not give it back, and the install's next question would
        then stop the install. A byte of what it prints that is not UTF-8
        is read as U+FFFD."""
        try:
            done = subprocess.run(
                [str(part) for part in command],
                env=None if env is None else dict(env),
                cwd=None if cwd is None else str(cwd),
                stdin=subprocess.DEVNULL if capture else None,
                capture_output=capture, text=True, errors="replace",
                timeout=timeout, start_new_session=detached)
        except subprocess.TimeoutExpired:
            return Done(124, "", "", timed_out=True)
        except OSError as error:
            return Done(127, "", str(error))
        return Done(done.returncode, done.stdout or "", done.stderr or "")

    # The changes to the disk.

    def make_dir(self, path: Path, mode: int = 0o700) -> None:
        """Makes path, and any missing parent, path itself with mode."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.mkdir(mode=mode)
        path.chmod(mode)

    def write(self, path: Path, text: str, mode: int = 0o644) -> None:
        """Writes text to path whole, in place of what was there."""
        partial = path.with_name(f".{path.name}.partial")
        partial.write_text(text)
        partial.chmod(mode)
        os.replace(partial, path)

    def copy(self, source: Path, target: Path) -> None:
        shutil.copyfile(source, target)

    def move(self, source: Path, target: Path) -> None:
        os.replace(source, target)

    def remove(self, path: Path) -> None:
        """Removes path, a file, a link or a folder with all it holds."""
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)
        elif os.path.lexists(path):
            path.unlink()

    def remove_empty(self, path: Path) -> None:
        """Removes the folder path when it holds nothing."""
        try:
            path.rmdir()
        except OSError:
            pass


class DryRun(System):
    """A System that runs only the commands that change nothing, and says
    every other command and every change it would make."""

    dry_run = True

    def run(self, command, *, env=None, cwd=None, capture=True,
            probe=False, timeout=None, detached=False):
        self.say("  $ " + self._shown(command, env, cwd) +
                 ("    (reads only)" if probe else ""))
        if probe:
            return super().run(command, env=env, cwd=cwd, capture=capture,
                               probe=probe, timeout=timeout,
                               detached=detached)
        return Done(0)

    def temporary_folder(self):
        return Path(self.environ.get("TMPDIR") or tempfile.gettempdir()) / \
            "theophilus-install-XXXXXX"

    def make_dir(self, path, mode=0o700):
        self.say(f"  create folder {self._path(path)} (mode {mode:o})")

    def write(self, path, text, mode=0o644):
        self.say(f"  write {self._path(path)}")

    def copy(self, source, target):
        self.say(f"  copy {self._path(source)} to {self._path(target)}")

    def move(self, source, target):
        self.say(f"  move {self._path(source)} to {self._path(target)}")

    def remove(self, path):
        self.say(f"  remove {self._path(path)}")

    def remove_empty(self, path):
        self.say(f"  remove {self._path(path)} if it is empty")

    def sleep(self, seconds):
        pass

    def _path(self, path) -> str:
        return Paths(self.home).shown(path)

    def _shown(self, command, env, cwd) -> str:
        paths = Paths(self.home)
        parts = []
        if cwd is not None:
            parts.append(f"(in {paths.shown(cwd)})")
        if env is not None:
            if all(name in env for name in self.environ):
                for name, value in env.items():
                    if self.environ.get(name) != value:
                        parts.append(f"{name}={_quoted(paths, value)}")
            else:
                parts.append("env -i " + " ".join(sorted(env)))
        parts += [_quoted(paths, str(part)) for part in command]
        return " ".join(parts)


def _quoted(paths: Paths, text: str) -> str:
    """text quoted for a shell, with the home folder written as ~."""
    shown = paths.shown(text)
    if shown.startswith("~/"):
        return "~/" + shlex.quote(shown[2:])
    return shlex.quote(text)


def control(text: str) -> bool:
    """Whether text holds a control character, which a launch agent's
    property list cannot hold."""
    return any(ord(character) < 32 or ord(character) == 127
               for character in text)


def inside(path: str | Path, folder: str | Path) -> bool:
    """Whether path is folder or inside it, both by their real paths."""
    path, folder = os.path.realpath(path), os.path.realpath(folder)
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


def hosts_of(text: str) -> tuple[str, ...]:
    """The names a phone reaches the Mac by, from an answer: none, or each
    a host or a host:port, separated by commas, in lower case. An entry that
    is not one stops the install."""
    text = text.strip()
    if text.lower() in ("", "none"):
        return ()
    names = []
    for entry in text.split(","):
        entry = entry.strip()
        found = _HOST.fullmatch(entry)
        if not found or (found.group(1) is not None and
                         not 1 <= int(found.group(1)) <= 65535):
            raise Stop(f"{entry!r} is not a valid address. Give addresses "
                       f"such as mac.tail1234.ts.net, comma-separated, or "
                       f"none.")
        names.append(entry.lower())
    return tuple(names)


# What the checks found.


# What npm and a build leave in web/, which is not the App's source.
NOT_SOURCE = ("node_modules", "dist")


def newer(folder: Path, than: Path) -> bool:
    """Whether any file under folder was changed after than was, leaving
    out what npm and a build leave there. A file that cannot be read is
    passed over."""
    try:
        at = than.stat().st_mtime
    except OSError:
        return True
    for parent, folders, files in os.walk(folder):
        folders[:] = [each for each in folders if each not in NOT_SOURCE]
        for name in files:
            try:
                if os.stat(os.path.join(parent, name)).st_mtime > at:
                    return True
            except OSError:
                continue
    return False


# The App's lockfile in web/, and npm's own record of what it installed in
# web/node_modules, which npm ci and npm install write there as they finish.
LOCKFILE = "package-lock.json"
RECORD = os.path.join("node_modules", ".package-lock.json")


def packages_of(path: Path) -> dict | None:
    """The packages a lockfile, or npm's record, lists by their places in
    web/; None when it cannot be read."""
    try:
        with open(path, encoding="utf-8") as file:
            content = json.load(file)
    except (OSError, ValueError):
        return None
    packages = content.get("packages") if isinstance(content, dict) else None
    return packages if isinstance(packages, dict) else None


def same_package(locked, recorded) -> bool:
    """Whether npm's record of a package is the package the lockfile lists
    at that place: the same link, or the same version, with the same
    integrity where both give one."""
    if not isinstance(locked, dict) or not isinstance(recorded, dict):
        return False
    if locked.get("link") or recorded.get("link"):
        return bool(locked.get("link")) == bool(recorded.get("link")) and \
            locked.get("resolved") == recorded.get("resolved")
    if locked.get("version") != recorded.get("version"):
        return False
    return not (locked.get("integrity") and recorded.get("integrity") and
                locked["integrity"] != recorded["integrity"])


# How npm names a Mac's processor, by what platform.machine() gives.
NPM_CPU = {"x86_64": "x64", "arm64": "arm64"}


def admits(value: str, names) -> bool:
    """Whether a package's os or cpu field admits value, read as npm reads
    it: "any" alone admits every value; a name with a leading ! refuses
    that value; and one of the other names must be value, unless every
    name has a !."""
    if isinstance(names, str):
        names = [names]
    if not isinstance(names, list):
        return True
    names = [name for name in names if isinstance(name, str)]
    if names == ["any"]:
        return True
    plain = [name for name in names if not name.startswith("!")]
    if value in [name[1:] for name in names if name.startswith("!")]:
        return False
    return value in plain or not plain


def for_this_mac(entry, machine: str) -> bool:
    """Whether a package of the lockfile that names an os or a cpu is one
    npm installs on this Mac: its os admits darwin, and its cpu the
    processor that machine, platform.machine()'s answer, names, each read
    as npm reads it. False for a package that names neither."""
    if not isinstance(entry, dict) or ("os" not in entry and
                                       "cpu" not in entry):
        return False
    cpu = NPM_CPU.get(machine, machine)
    return all(admits(value, entry[name])
               for name, value in (("os", "darwin"), ("cpu", cpu))
               if entry.get(name))


def installed_as_locked(web: Path, locked: dict,
                        machine: str) -> bool | None:
    """Whether web/node_modules holds the packages that locked, the
    lockfile's, lists, by npm's record of what it installed there; None
    when there is no record to read. Each package of the record is the one
    the lockfile lists at its place, and its folder is there, unless npm
    marks it as one it left out (ideallyInert), as npm 11 does for a
    package of another platform; and each package of the lockfile is in the
    record, unless the lockfile marks it optional, as one npm 10 leaves out
    of its record when it is of another platform. Both are decided on the
    machine that ran npm, so a package whose os and cpu are this Mac's, by
    machine, must be in the record and in its folder, optional or not,
    inert or not: a web/node_modules carried from the other kind of Mac
    holds that kind's packages. The root, "", is the App's own entry, which
    a record does not hold."""
    recorded = packages_of(web / RECORD)
    if recorded is None:
        return None
    here = {place for place, entry in locked.items()
            if place and for_this_mac(entry, machine)}
    for place, entry in recorded.items():
        if place == "":
            continue
        if not same_package(locked.get(place), entry):
            return False
        if (place in here or not entry.get("ideallyInert")) and \
                not (web / place).is_dir():
            return False
    return all(place == "" or place in recorded or
               (place not in here and isinstance(entry, dict) and
                entry.get("optional"))
               for place, entry in locked.items())


@dataclass
class Found:
    shell: str
    path: str
    lang: str
    provider: str
    npm: str | None
    built: bool
    # The App's built files are there, and older than its source.
    stale: bool = False
    # npm ci is to install the App's dependencies before the App is built,
    # since web/node_modules does not hold those its lockfile lists.
    packages: bool = False
    loaded: set[str] = field(default_factory=set)
    installed: dict | None = None
    # The variables of each service's installed launch agent.
    services: dict[Service, dict] = field(default_factory=dict)
    awake: bool = False
    # pdftoppm, as found on the login shell's PATH, or None.
    pdftoppm: str | None = None

    @property
    def installed_env(self) -> dict:
        return variables_of(self.installed)


@dataclass(frozen=True)
class Answers:
    workspace: Path
    awake: bool
    hosts: tuple[str, ...]
    consents_asked: bool
    consents: tuple[str, ...]


def own(plist: Path, label: str) -> bool | None:
    """Whether the launch agent at plist is one this install wrote, with
    label as its label; None when there is none."""
    if not os.path.lexists(plist):
        return None
    try:
        with open(plist, "rb") as file:
            content = plistlib.load(file)
    except (OSError, ValueError, plistlib.InvalidFileException):
        return False
    if not isinstance(content, dict) or content.get("Label") != label:
        return False
    variables = content.get("EnvironmentVariables")
    return isinstance(variables, dict) and \
        variables.get(MARK[0]) == MARK[1]


def read_plist(plist: Path) -> dict:
    with open(plist, "rb") as file:
        return plistlib.load(file)


def variables_of(agent: dict | None) -> dict:
    """The variables of a launch agent, none where there is none."""
    variables = (agent or {}).get("EnvironmentVariables")
    return variables if isinstance(variables, dict) else {}


def name_of(label: str) -> str:
    """Whose a launch agent is, as the user knows it."""
    return next((service.title for service in SERVICES
                 if service.label == label), "Theophilus")


class Mac:
    """What the install and the removal share: the Mac's launch agents,
    the login shell, and the checks that stop either before anything is
    changed."""

    def __init__(self, system: System) -> None:
        self.system = system
        self.paths = Paths(system.home)

    def say(self, line: str) -> None:
        self.system.say(line)

    def domain(self) -> str:
        return f"gui/{self.system.uid()}"

    def loaded_from(self, label: str) -> tuple[bool, str | None]:
        """Whether a launch agent of label is loaded in the user's login
        session, and the path launchd loaded it from, when it says."""
        done = self.system.run(["/bin/launchctl", "print",
                                f"{self.domain()}/{label}"], probe=True)
        if done.code != 0:
            return False, None
        found = re.search(r"^\s*path = (.+)$", done.out, re.MULTILINE)
        return True, found.group(1).strip() if found else None

    def check_labels(self) -> set[str]:
        """The labels of the launch agents of this install's that are
        loaded. A launch agent of one of its labels that it did not write,
        at its path, in another file of a folder launchd loads from, or
        loaded from another path, stops it, and so does a file in the
        user's own folder of launch agents that it cannot read, since it
        cannot tell what that file is. A file that is not a property list
        is passed over, as launchd passes it over."""
        ours = {str(self.paths.plist(label)) for label in labels()}
        for folder in (self.paths.agents,
                       *self.system.other_agent_folders()):
            try:
                files = sorted(folder.glob("*.plist"))
            except OSError:
                continue
            for file in files:
                if str(file) in ours:
                    continue
                try:
                    content = read_plist(file)
                except PermissionError:
                    if folder != self.paths.agents:
                        continue
                    raise Stop(
                        f"The install cannot read {self.paths.shown(file)} "
                        f"to check its name. Make it readable or move it "
                        f"away, then run this again.") from None
                except (OSError, ValueError, plistlib.InvalidFileException):
                    continue
                label = content.get("Label") if isinstance(content, dict) \
                    else None
                if label in labels():
                    raise Stop(
                        f"{self.paths.shown(file)} is a login item named "
                        f"{label}, and the install did not write it. Move "
                        f"it away, then run this again.")
        loaded = set()
        for label in labels():
            plist = self.paths.plist(label)
            ours = own(plist, label)
            if ours is False:
                raise Stop(
                    f"{self.paths.shown(plist)} already exists, and the "
                    f"install did not write it. Move it away, then run "
                    f"this again.")
            running, path = self.loaded_from(label)
            if not running:
                continue
            if path is not None and path != str(plist) or \
                    path is None and not ours:
                raise Stop(
                    f"A login item named {label} is loaded from "
                    f"{path or 'a file the install did not write'}. Remove "
                    f"it with launchctl bootout {self.domain()}/{label}, "
                    f"then run this again.")
            loaded.add(label)
        return loaded

    def installed(self, label: str) -> dict | None:
        """The launch agent of label that the install wrote, or None."""
        plist = self.paths.plist(label)
        return read_plist(plist) if own(plist, label) else None

    def check_writable(self, places: Sequence[Path]) -> None:
        """Stops unless each place, or the nearest folder above it that
        exists, is a folder the user can write."""
        for place in places:
            nearest = place
            while not os.path.lexists(nearest) and nearest != nearest.parent:
                nearest = nearest.parent
            if not nearest.is_dir() or \
                    not os.access(nearest, os.W_OK | os.X_OK):
                if nearest == place:
                    raise Stop(
                        f"Your user account cannot write to "
                        f"{self.paths.shown(place)}. Run this as the user "
                        f"account that owns it.")
                raise Stop(
                    f"Theophilus writes to {self.paths.shown(place)}, and "
                    f"your user account cannot write to "
                    f"{self.paths.shown(nearest)}. Run this as the user "
                    f"account that owns it.")

    def login_shell(self) -> dict[str, str]:
        """The environment the user's login shell gives, read with its
        startup files, interactive ones included, from a clean environment,
        each variable ended by a NUL. The shell is run detached, so that it
        cannot take the terminal the install asks its questions in."""
        shell = self.system.login_shell()
        env = {name: self.system.environ[name]
               for name in ("USER", "LOGNAME", "TMPDIR", "LANG")
               if self.system.environ.get(name)}
        env.update(HOME=str(self.paths.home), SHELL=shell, TERM="dumb")
        done = self.system.run([shell, "-l", "-i", "-c", SHELL_ASKED],
                               env=env, probe=True, timeout=SHELL_WAIT,
                               detached=True)
        if done.timed_out:
            raise Stop(f"Your login shell, {shell}, did not respond within "
                       f"{SHELL_WAIT} seconds. Check that a new Terminal "
                       f"window opens without waiting, then run this "
                       f"again.")
        parts = done.out.split("\0")
        begins = next((number for number, part in enumerate(parts)
                       if part.endswith(SHELL_MARKER)), None)
        if begins is None:
            raise Stop(f"Your login shell, {shell}, did not report its PATH "
                       f"(exit code {done.code}). Check that a new Terminal "
                       f"window opens without errors, then run this again.")
        found = {}
        for entry in parts[begins + 1:]:
            name, equals, value = entry.partition("=")
            if equals and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
                found[name] = value
        if not found.get("PATH"):
            raise Stop(f"Your login shell, {shell}, reported an empty PATH. "
                       f"Check that a new Terminal window finds your "
                       f"programs, then run this again.")
        return found

    def stop(self, loaded: set[str],
             stopped: list[str] | None = None) -> None:
        """Stops each launch agent of loaded, adding it to stopped:
        Theophilus and those beside it, and, only once they are gone, the
        services, which Theophilus calls, each said in a line."""
        self.stop_agents([label for label in LABELS if label in loaded],
                         stopped)
        for service in SERVICES:
            if service.label in loaded:
                self.say(f"Stopping {service.title}.")
                self.stop_agents([service.label], stopped, SERVICE_STOP_WAIT)

    def stop_agents(self, labels: Sequence[str],
                    stopped: list[str] | None = None,
                    within: int = STOP_WAIT) -> None:
        """Boots out each loaded launch agent of labels, adding each to
        stopped as it is booted out, and waits until launchd has let go of
        each, for within seconds at most, with a line while Theophilus
        finishes what it is doing."""
        for label in labels:
            self.system.run(["/bin/launchctl", "bootout",
                             f"{self.domain()}/{label}"])
            if stopped is not None:
                stopped.append(label)
        if self.system.dry_run:
            return
        if LABEL in labels and self.loaded_from(LABEL)[0]:
            self.say(f"Waiting up to {round(STOP_WAIT / 60)} minutes for "
                     f"Theophilus to finish what it is doing.")
        deadline = self.system.monotonic() + within
        for label in labels:
            while self.loaded_from(label)[0]:
                if self.system.monotonic() >= deadline:
                    raise Stop(f"{name_of(label)} did not stop within "
                               f"{within} seconds. Wait a minute, then run "
                               f"this again.")
                self.system.sleep(1)

    def start_agent(self, label: str) -> None:
        done = self.system.run(["/bin/launchctl", "bootstrap", self.domain(),
                                str(self.paths.plist(label))])
        if done.code != 0:
            reason = (done.err or done.out).strip().splitlines()
            raise Stop(f"macOS did not start {name_of(label)}" +
                       (f" ({reason[-1]})" if reason else "") +
                       f". {LOGIN_ITEMS}")

    def responsible(self) -> str:
        """The program macOS holds responsible for Theophilus and names in
        its dialogs: the program's Python, its links followed, or the
        Python it is made from when there is no program yet."""
        if self.paths.python.exists():
            return os.path.realpath(self.paths.python)
        return self.system.base_python()


# The launch agents.

# The variables the install writes into Theophilus's launch agent itself.
# On an update every other variable of the installed launch agent is
# carried over as it stands.
WRITTEN = frozenset({
    "THEOPHILUS_SETTINGS_DIR", "THEOPHILUS_MEMORY_DIR",
    "THEOPHILUS_MEMORY_KEY_FILE", "THEOPHILUS_CONVERSATION_DIR",
    "THEOPHILUS_CONVERSATION_KEY_FILE", "THEOPHILUS_LOG_DIR", WORKSPACE,
    HOSTS, "THEOPHILUS_PROVIDER_COMMAND", "CLAUDE_CONFIG_DIR",
    "DISABLE_UPDATES",
    OFFER_SERVERS_FROM, RUN_DIR, MODULES, "PATH", "LANG", MARK[0]})


def written(service: Service) -> frozenset[str]:
    """The same for a service's launch agent."""
    return frozenset({service.folder_variable, "LANG", MARK[0]})


def main_agent(paths: Paths, found: Found, answers: Answers,
               carried: Mapping[str, str]) -> dict:
    """Theophilus's own launch agent, with every path absolute, and the
    variables carried over from the installed one."""
    variables = {name: value for name, value in carried.items()
                 if name not in WRITTEN}
    variables.update({
        "THEOPHILUS_SETTINGS_DIR": str(paths.settings),
        "THEOPHILUS_MEMORY_DIR": str(paths.memory),
        "THEOPHILUS_MEMORY_KEY_FILE": str(paths.key_file),
        "THEOPHILUS_CONVERSATION_DIR": str(paths.conversation),
        "THEOPHILUS_CONVERSATION_KEY_FILE": str(paths.conversation_key_file),
        "THEOPHILUS_LOG_DIR": str(paths.log),
        WORKSPACE: str(answers.workspace),
        "THEOPHILUS_PROVIDER_COMMAND": shlex.quote(found.provider),
        "CLAUDE_CONFIG_DIR": str(paths.provider),
        "DISABLE_UPDATES": "1",
        OFFER_SERVERS_FROM: str(paths.claude_code_file),
        RUN_DIR: str(paths.runs),
        MODULES: str(paths.modules),
        "PATH": found.path,
        "LANG": found.lang,
        MARK[0]: MARK[1],
    })
    if answers.hosts:
        variables[HOSTS] = ",".join(answers.hosts)
    return {
        "Label": LABEL,
        "ProgramArguments": [str(paths.python), "-I", "-m", "theophilus"],
        "LimitLoadToSessionType": "Aqua",
        "RunAtLoad": True,
        "KeepAlive": {"SuccessfulExit": False},
        "ThrottleInterval": 30,
        "ExitTimeOut": EXIT_TIMEOUT,
        "ProcessType": "Interactive",
        "WorkingDirectory": str(paths.support),
        "StandardOutPath": str(paths.printed_file),
        "StandardErrorPath": str(paths.printed_file),
        "EnvironmentVariables": variables,
    }


def service_agent(paths: Paths, service: Service, lang: str,
                  carried: Mapping[str, str]) -> dict:
    """A service's launch agent, with the variables carried over from the
    installed one."""
    variables = {name: value for name, value in carried.items()
                 if name not in written(service)}
    variables.update({service.folder_variable: str(paths.kept_by(service)),
                      "LANG": lang, MARK[0]: MARK[1]})
    return {
        "Label": service.label,
        "ProgramArguments": [str(paths.python), "-I", "-m", service.package,
                             "serve"],
        "LimitLoadToSessionType": "Aqua",
        "RunAtLoad": True,
        "KeepAlive": {"SuccessfulExit": False},
        "ThrottleInterval": 30,
        "ExitTimeOut": SERVICE_EXIT_TIMEOUT,
        "StandardOutPath": str(paths.printed_by(service)),
        "StandardErrorPath": str(paths.printed_by(service)),
        "EnvironmentVariables": variables,
    }


def modules_text(paths: Paths,
                 services: Mapping[Service, Mapping[str, str]],
                 keeps: Mapping[Service, str]) -> str:
    """What tells Theophilus of the services, each at the address and the
    port that its launch agent's variables, in services, name, and with its
    sentence of what it keeps for the user, which keeps has of each that said
    one."""
    return json.dumps({"version": 1, "modules": [
        {"id": service.package, "title": service.title,
         "address": url_of(variables.get(service.address_variable),
                           port_of(service, variables)) + ENDPOINT,
         "clients": str(paths.kept_by(service) / CLIENTS),
         **({"keeps": keeps[service]} if service in keeps else {})}
        for service, variables in services.items()]}, indent=2) + "\n"


def awake_agent(paths: Paths) -> dict:
    """The launch agent that keeps the Mac awake on power for as long as it
    is loaded."""
    return {
        "Label": AWAKE_LABEL,
        "ProgramArguments": list(AWAKE_PROGRAM),
        "LimitLoadToSessionType": "Aqua",
        "RunAtLoad": True,
        "KeepAlive": True,
        "ThrottleInterval": 30,
        "StandardOutPath": str(paths.awake_printed),
        "StandardErrorPath": str(paths.awake_printed),
        "EnvironmentVariables": {MARK[0]: MARK[1]},
    }


def consents_agent(paths: Paths, script: Path, result: Path,
                   printed: Path, items: Sequence[str]) -> dict:
    """The one-off launch agent that asks macOS for the consents in items,
    run by the program's own Python."""
    return {
        "Label": CONSENTS_LABEL,
        "ProgramArguments": [str(paths.python), "-I", str(script),
                             str(result), *items],
        "LimitLoadToSessionType": "Aqua",
        "RunAtLoad": True,
        "ProcessType": "Interactive",
        "StandardOutPath": str(printed),
        "StandardErrorPath": str(printed),
        "EnvironmentVariables": {MARK[0]: MARK[1]},
    }


def plist_text(content: dict) -> str:
    return plistlib.dumps(content, fmt=plistlib.FMT_XML,
                          sort_keys=True).decode()


def app_of(variables: Mapping[str, str]) -> str:
    """The App's address on this Mac, at the address and the port the launch
    agent names."""
    return url_of(variables.get(ADDRESS), variables.get(PORT) or DEFAULT_PORT)


def port_of(service: Service, variables: Mapping[str, str]) -> str:
    """The port that a service listens on, by its launch agent's
    variables."""
    return variables.get(service.port_variable) or str(service.port)


def url_of(address: str | None, port: str) -> str:
    """Where this Mac reaches what listens at address and port: the loopback
    address unless it names another, since one that listens on every
    interface answers there too."""
    if address in (None, "", "0.0.0.0", "::"):
        address = "127.0.0.1"
    elif ":" in address:
        address = f"[{address}]"
    return f"http://{address}:{port}"


# The questions.


def dry_run_lines(whose: str) -> tuple[str, str]:
    """The two lines a dry run opens with, for "install" or "removal"."""
    return (
        "This is a dry run. Nothing on this Mac will be changed.",
        f"It asks the {whose}'s questions, then lists each step with the "
        f"changes and commands it would make. Commands marked (reads only) "
        f"run now, to check this Mac.")


DRY_RUN = dry_run_lines("install")

HINT = ("A few questions first. Press Enter to accept the default in "
        "[brackets].")


def ask(system: System, prompt: str) -> str:
    """The person's answer to prompt. Before the first question of a run,
    one line says how a question is answered. Ctrl-D at a question stops
    the run with one line."""
    if not system.hinted:
        system.hinted = True
        system.say(HINT)
    try:
        return system.ask(prompt)
    except EOFError:
        raise Stop(NO_ANSWER) from None


def ask_yes_no(system: System, question: str, default: bool,
               given: bool | None, flag: str, defaults: bool) -> bool:
    """The answer to a yes or no question: from its flag, else its default
    when the install asks nothing, else the person's."""
    word = {True: "yes", False: "no"}
    if given is not None:
        system.say(f"{question} {word[given]} (from {flag})")
        return given
    if defaults or not system.interactive():
        system.say(f"{question} {word[default]} (default)")
        return default
    hint = "[yes]" if default else "[no]"
    while True:
        answer = ask(system, f"{question} {hint} ").strip().lower()
        if not answer:
            return default
        if answer in ("y", "yes"):
            return True
        if answer in ("n", "no"):
            return False


def ask_text(system: System, question: str, default: str,
             given: str | None, flag: str, defaults: bool) -> str:
    if given is not None:
        system.say(f"{question} {given} (from {flag})")
        return given
    if defaults or not system.interactive():
        system.say(f"{question} {default} (default)")
        return default
    answer = ask(system, f"{question} [{default}] ").strip()
    return answer or default


def yes_no(text: str) -> bool:
    if text in ("yes", "y"):
        return True
    if text in ("no", "n"):
        return False
    raise argparse.ArgumentTypeError("expected yes or no")


# The install.


class Install(Mac):
    """One run of the install, from the copy of the repository at repo."""

    def __init__(self, system: System, repo: Path,
                 options: argparse.Namespace) -> None:
        super().__init__(system)
        self.repo = repo
        self.options = options
        self.staging: Path | None = None
        self.starting = False
        self.variables: dict = {}
        # The variables of each service's launch agent, and why macOS did
        # not start one.
        self.services: dict[Service, dict] = {}
        self.not_started: dict[Service, Stop] = {}

    def run(self) -> None:
        if self.system.dry_run:
            for line in DRY_RUN:
                self.say(line)
        self.say("Installing Theophilus on this Mac, for your user account.")
        self.say(RISK)
        found = self.check()
        answers = self.questions(found)
        self.folders()
        self.workspace(answers.workspace)
        self.app(found)
        self.sign_in(found)
        self.staging = self.system.temporary_folder()
        try:
            agents = self.stage(found, answers)
            stopped: list[str] = []
            try:
                self.stop_running(found, stopped)
                self.program()
                self.start(agents, answers)
            except BaseException:
                if not self.starting:
                    self.start_again(stopped)
                raise
            self.consents(answers)
            self.check_answers()
            self.check_services()
        finally:
            if not self.system.dry_run:
                shutil.rmtree(self.staging, ignore_errors=True)
        self.finish(found)

    # 1. The checks.

    def check(self) -> Found:
        self.say("Checking prerequisites: Python, macOS, Claude Code and "
                 "your login shell.")
        version = self.system.python_version()
        if version[:2] < NEEDED_PYTHON:
            raise Stop(f"Theophilus needs Python {PYTHONS}, and this is "
                       f"Python {'.'.join(map(str, version))}. Run this "
                       f"with a newer python3.")
        if version[:2] > NEWEST_PYTHON:
            raise Stop(f"A package that Theophilus needs has no build for "
                       f"Python {'.'.join(map(str, version))}. Run this "
                       f"with a python3 from {PYTHONS}.")
        macos = self.system.macos_version()
        major = macos.split(".")[0]
        if not major.isdigit():
            raise Stop("This install is for macOS, and this computer is not "
                       "a Mac. Run it on a Mac.")
        if int(major) < NEEDED_MACOS:
            raise Stop(f"Theophilus needs macOS 13 or later, and this Mac "
                       f"has macOS {macos}. Update macOS, then run this "
                       f"again.")
        if control(str(self.paths.home)):
            raise Stop("Theophilus cannot use a home folder whose path "
                       "contains a control character. Run this as a user "
                       "account whose home folder has a plain name.")
        project = self.repo / "pyproject.toml"
        if not project.is_file() or \
                not re.search(r'^name = "theophilus"$', project.read_text(),
                              re.MULTILINE) or \
                not (self.repo / "src" / "theophilus").is_dir():
            raise Stop(f"{self.paths.shown(self.repo)} is not a copy of "
                       f"Theophilus's repository. Run the install from a "
                       f"full copy.")
        self.check_writable([self.paths.support, self.paths.printed,
                             self.paths.agents])
        loaded = self.check_labels()
        shell = self.login_shell()
        if control(shell["PATH"]):
            raise Stop("Your login shell's PATH contains a control "
                       "character. Remove it from your shell's startup "
                       "files, then run this again.")
        provider = shutil.which("claude", path=shell["PATH"])
        if provider is None:
            raise Stop("Claude Code was not found on your login shell's "
                       "PATH. Install Claude Code, open a new Terminal "
                       "window, then run this again.")
        pdftoppm = shutil.which("pdftoppm", path=shell["PATH"])
        page = self.repo / "src" / "theophilus" / "app_files" / "index.html"
        source = (self.repo / "web" / "package.json").is_file()
        # Built files older than the App's source are those of an earlier
        # App, as in a copy updated since it was built: they are built again.
        stale = page.is_file() and source and \
            newer(self.repo / "web", page)
        built = page.is_file() and not stale
        npm = None
        packages = False
        if not built:
            if not source:
                raise Stop("This copy of the repository has neither the "
                           "App's built files nor its source in web/. Run "
                           "the install from a full copy.")
            npm = shutil.which("npm", path=shell["PATH"])
            if npm is None:
                raise Stop(("The App's source has changed since the App "
                            "was built" if stale else
                            "The App needs to be built") +
                           ", and npm was not found on your login shell's "
                           "PATH. Install Node 20.19, or 22.12 or later, "
                           "then run this again.")
            packages = self.check_packages(self.repo / "web")
        found = Found(
            shell=self.system.login_shell(), path=shell["PATH"],
            lang=self.locale(shell.get("LANG") or ""), provider=provider,
            npm=npm, built=built, stale=stale, packages=packages,
            loaded=loaded, installed=self.installed(LABEL),
            services={service: variables_of(self.installed(service.label))
                      for service in SERVICES},
            awake=bool(own(self.paths.plist(AWAKE_LABEL), AWAKE_LABEL)),
            pdftoppm=pdftoppm)
        self.check_carried(found)
        return found

    def check_carried(self, found: Found) -> None:
        """Stops for a variable of an installed launch agent that an update
        would carry over and that cannot be used. A service's port cannot be
        0, one that the system gives, since modules.json could not name
        it."""
        self.check_variables(LABEL, found.installed_env, WRITTEN, PORT, 0)
        for service, variables in found.services.items():
            self.check_variables(service.label, variables, written(service),
                                 service.port_variable, 1)

    def check_variables(self, label: str, variables: Mapping,
                        ours: frozenset[str], port: str,
                        least: int) -> None:
        """Stops for a variable of the launch agent of label, but for those
        in ours, that launchd cannot give: a name that is not an identifier,
        a value that is not text, or a control character; and for a port,
        the variable that port names, that what it starts would refuse or
        that is lower than least."""
        plist = self.paths.shown(self.paths.plist(label))
        for name, value in variables.items():
            if name in ours:
                continue
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", str(name)):
                raise Stop(f"In {plist}, the variable name {name!r} is not "
                           f"valid. Remove that variable, then run this "
                           f"again.")
            if not isinstance(value, str):
                raise Stop(f"In {plist}, {name} is not text. Write it as "
                           f"text, then run this again.")
            if control(value):
                raise Stop(f"In {plist}, {name} contains a control "
                           f"character. Remove the character, then run this "
                           f"again.")
            if name == port and not (value.isascii() and value.isdigit() and
                                     least <= int(value) <= 65535):
                raise Stop(f"In {plist}, {port} is {value!r}, and a port is "
                           f"a whole number from {least} to 65535. Correct "
                           f"it, then run this again.")

    def check_packages(self, web: Path) -> bool:
        """Whether npm ci is to install the App's dependencies before the
        App is built, said in a line with the reason: whenever
        web/node_modules does not hold the ones web/package-lock.json
        lists. Only reads. Stops for a lockfile it cannot read, which npm ci
        needs, and for a web/node_modules that is a link and is not known to
        hold them, since npm ci would empty the folder it links to."""
        locked = packages_of(web / LOCKFILE)
        if locked is None:
            if os.path.lexists(web / LOCKFILE):
                raise Stop("web/package-lock.json cannot be read as npm "
                           "wrote it. Restore it from the repository, then "
                           "run this again.")
            raise Stop("This copy of the repository has no "
                       "web/package-lock.json that the install can read. "
                       "Run the install from a full copy.")
        modules = web / "node_modules"
        if not os.path.lexists(modules):
            self.say("web/node_modules is missing, so npm will install the "
                     "App's dependencies.")
            return True
        held = installed_as_locked(web, locked, self.system.machine())
        if held:
            self.say("web/node_modules already holds the App's dependencies "
                     "as web/package-lock.json lists them, so npm will not "
                     "install them again.")
            return False
        if modules.is_symlink():
            if held is None:
                raise Stop("web/node_modules is a link to another folder "
                           "with no record of what npm installed in it. "
                           "Remove the link, then run this again.")
            raise Stop("web/node_modules is a link to another folder, and "
                       "does not hold the App's dependencies as "
                       "web/package-lock.json lists them. Remove the link, "
                       "then run this again.")
        if held is None:
            self.say("web/node_modules has no record of what npm installed "
                     "in it, so npm will install the App's dependencies.")
        else:
            self.say("web/node_modules does not hold the App's dependencies "
                     "as web/package-lock.json lists them, so npm will "
                     "install them.")
        return True

    def locale(self, lang: str) -> str:
        """The LANG of Theophilus's runs: the login shell's, when this Mac
        has it as a locale, else DEFAULT_LANG, said in a line when the
        login shell gave one that is not a locale."""
        if not lang:
            return DEFAULT_LANG
        if not control(lang):
            done = self.system.run(["/usr/bin/locale", "-a"], probe=True,
                                   timeout=30)
            if done.code != 0 or lang in done.out.splitlines():
                return lang
        self.say(f"Your login shell's LANG, {lang!r}, is not a locale on "
                 f"this Mac. Theophilus will use {DEFAULT_LANG}.")
        return DEFAULT_LANG

    # 2. The questions.

    def questions(self, found: Found) -> Answers:
        options = self.options
        installed = found.installed_env if found.installed is not None \
            else None
        workspace = self.paths.default_workspace
        if installed and installed.get(WORKSPACE):
            workspace = Path(installed[WORKSPACE])
        text = ask_text(self.system, "Where should your agent Workspace be "
                        "(the folder where the agent keeps its files)?",
                        self.paths.shown(workspace), options.workspace,
                        "--workspace", options.defaults)
        workspace = self.workspace_path(text)
        awake = ask_yes_no(
            self.system, "Keep the Mac awake whenever it is on power, so "
            "Theophilus stays reachable?",
            found.awake if installed is not None else True,
            options.awake, "--awake", options.defaults)
        hosts = hosts_of(ask_text(
            self.system, "Which addresses will other devices use to open "
            "the App, such as this Mac's Tailscale name (comma-separated, or "
            "none)?",
            (installed or {}).get(HOSTS) or "none", options.hosts, "--hosts",
            options.defaults))
        # At the first install, and with --consents, each consent is asked
        # for with its question; on an update, a consent's flag asks for that
        # consent alone.
        flagged = [item for item in CONSENTS
                   if getattr(options, item) is not None]
        if installed is None or options.consents:
            asking = list(CONSENTS)
        else:
            asking = flagged
        asked = bool(asking) or installed is None
        consents = []
        for item in asking:
            if ask_yes_no(self.system, f"Let your agent {CONSENTS[item][0]}?",
                          True, getattr(options, item), f"--{item}",
                          options.defaults):
                consents.append(item)
        same = installed is not None and \
            str(workspace) == installed.get(WORKSPACE)
        if same and not os.path.lexists(workspace):
            raise Stop(f"Your agent's Workspace, "
                       f"{self.paths.shown(workspace)}, is missing. Put it "
                       f"back, or give its new location with --workspace, "
                       f"then run this again.")
        self.check_workspace(workspace, consents, given=[
            item for item in CONSENTS if item not in asking] if same else [])
        return Answers(workspace, awake, hosts, asked, tuple(consents))

    def workspace_path(self, text: str) -> Path:
        """The Workspace an answer names: from the home folder, unless it
        is a full path."""
        text = text.strip()
        if text == "~" or text.startswith("~/"):
            path = self.paths.home / text[2:]
        elif os.path.isabs(text):
            path = Path(text)
        else:
            path = self.paths.home / text
        return Path(os.path.normpath(path))

    def check_workspace(self, workspace: Path, consents: Sequence[str],
                        given: Sequence[str] = ()) -> None:
        """Stops for a Workspace that is the home folder, a folder that holds
        it, ~/Library or a folder inside it, by their real paths; a file; a
        protected folder whose consent was neither given now nor given at
        the install, as the consents in given were for the Workspace
        installed; a control character; and a folder that cannot be
        written."""
        if control(str(workspace)):
            raise Stop("The Workspace's path contains a control character. "
                       "Choose another folder.")
        home = os.path.realpath(self.paths.home)
        if os.path.realpath(workspace) == home:
            raise Stop("The Workspace cannot be your home folder. Choose a "
                       "folder inside it, such as ~/Theophilus.")
        if inside(self.paths.home, workspace):
            raise Stop("The Workspace cannot contain your home folder. "
                       "Choose a folder inside your home folder, such as "
                       "~/Theophilus.")
        if inside(workspace, self.paths.home / "Library"):
            raise Stop("The Workspace cannot be ~/Library or a folder "
                       "inside it. Choose another folder.")
        if os.path.lexists(workspace) and not workspace.is_dir():
            raise Stop(f"{self.paths.shown(workspace)} is not a folder. "
                       f"Choose another folder for the Workspace.")
        for item, folder in FOLDERS.items():
            if inside(workspace, self.paths.home / folder) and \
                    item not in consents and item not in given:
                raise Stop(f"The Workspace is inside your {folder} folder, "
                           f"and you did not let your agent use it. Answer "
                           f"yes for {folder}, or choose another folder.")
        self.check_writable([workspace])

    # 3. The folders.

    def folders(self) -> None:
        missing = [folder for folder in (
            self.paths.support, self.paths.settings, self.paths.memory,
            self.paths.conversation, self.paths.key_dir, self.paths.log,
            self.paths.provider, self.paths.printed) if not os.path.lexists(folder)]
        agents = not os.path.lexists(self.paths.agents)
        if not missing and not agents:
            self.say(f"Theophilus's folders are already in "
                     f"{self.paths.shown(self.paths.support)}.")
            return
        self.say(f"Making Theophilus's folders in "
                 f"{self.paths.shown(self.paths.support)}, readable by you "
                 f"alone.")
        for folder in missing:
            self.system.make_dir(folder, 0o700)
        if agents:
            self.system.make_dir(self.paths.agents, 0o755)

    def workspace(self, workspace: Path) -> None:
        shown = self.paths.shown(workspace)
        if os.path.lexists(workspace):
            self.say(f"Your agent's Workspace, {shown}, already exists.")
            return
        self.say(f"Making your agent's Workspace, {shown}.")
        self.system.make_dir(workspace, 0o700)

    # 4. The App.

    def app(self, found: Found) -> None:
        if found.built:
            self.say("The App is already built in this copy.")
            return
        if found.stale:
            self.say("The App's source has changed since the App was built.")
        self.say("Building the App with npm, which takes a minute.")
        web = self.repo / "web"
        env = {**self.system.environ, "PATH": found.path}
        if found.packages:
            if self.system.run([found.npm, "ci"], env=env, cwd=web,
                               capture=False).code != 0:
                raise Stop("Downloading the App's dependencies failed (see "
                           "npm's output above). Check your network "
                           "connection, then run this again.")
        # The install finds npm on the login shell's PATH and reads no
        # version of Node, so a failed build names no cause of its own.
        if self.system.run([found.npm, "run", "build"], env=env, cwd=web,
                           capture=False).code != 0:
            raise Stop("Building the App failed (see npm's output above). "
                       "Fix what it reports, then run this again.")
        if not self.system.dry_run and not (
                self.repo / "src" / "theophilus" / "app_files" /
                "index.html").is_file():
            raise Stop("Building the App did not produce its page. Run this "
                       "again from a fresh copy of the repository.")

    # 5. The sign-in.

    def signed_in(self, found: Found) -> bool:
        """Whether Theophilus's configuration directory holds a sign-in. A
        directory that is missing or empty holds none, and Claude Code is
        not run for it. Otherwise only a well-formed answer from Claude Code
        that it is signed out counts as signed out, whatever its exit code,
        and any answer that is neither stops the install."""
        provider = self.paths.provider
        if not provider.is_dir() or not any(provider.iterdir()):
            return False
        done = self.system.run(
            [found.provider, "auth", "status", "--json"],
            env={**self.system.environ,
                 "CLAUDE_CONFIG_DIR": str(provider)},
            probe=True, timeout=60)
        try:
            answer = json.loads(done.out)
        except ValueError:
            answer = None
        if isinstance(answer, dict) and not done.timed_out:
            if answer.get("loggedIn") is True:
                return True
            if answer.get("loggedIn") is False:
                return False
        raise Stop("Claude Code did not report whether Theophilus is signed "
                   "in. Run this again in Terminal on the Mac itself, not "
                   "over SSH.")

    def sign_in(self, found: Found) -> None:
        if self.signed_in(found):
            self.say("Theophilus is already signed in to Claude Code.")
            return
        self.say("Signing Theophilus in to Claude Code. Your browser will "
                 "open: sign in with your Claude account. Your own Claude "
                 "Code sign-in is not changed.")
        done = self.system.run(
            [found.provider, "auth", "login"],
            env={**self.system.environ,
                 "CLAUDE_CONFIG_DIR": str(self.paths.provider)},
            capture=False)
        if done.code != 0 or not self.system.dry_run and \
                not self.signed_in(found):
            raise Stop("The sign-in to Claude Code did not finish. Run this "
                       "again to sign in.")

    # 6. The launch agents, written and checked with plutil: the one line
    # says what they are for, and names neither.

    def stage(self, found: Found, answers: Answers) -> dict[str, str]:
        self.say("Setting Theophilus to start at login.")
        agents = {}
        for service, carried in found.services.items():
            agent = service_agent(self.paths, service, found.lang, carried)
            self.services[service] = agent["EnvironmentVariables"]
            agents[service.label] = plist_text(agent)
        main = main_agent(self.paths, found, answers, found.installed_env)
        self.variables = main["EnvironmentVariables"]
        agents[LABEL] = plist_text(main)
        if answers.awake:
            agents[AWAKE_LABEL] = plist_text(awake_agent(self.paths))
        for label, text in agents.items():
            staged = self.staging / f"{label}.plist"
            self.system.write(staged, text)
            done = self.system.run(["/usr/bin/plutil", "-lint", str(staged)])
            if done.code != 0:
                raise Stop(f"The install made a login item, {label}, that is "
                           f"not valid ({(done.out or done.err).strip()}). "
                           f"Run this again from a fresh copy of the "
                           f"repository.")
        return agents

    # 7. Stopping what runs.

    def stop_running(self, found: Found, stopped: list[str]) -> None:
        """Stops every launch agent of the install's that is loaded, adding
        each to stopped as it is booted out, so that an install that ends
        while it waits starts again what it stopped."""
        if LABEL in found.loaded:
            self.say("Stopping Theophilus to replace its program.")
        elif found.loaded.intersection(LABELS):
            self.say("Stopping what an earlier install left running.")
        self.stop(found.loaded, stopped)

    def start_again(self, stopped: Sequence[str]) -> None:
        """Starts again the services, Theophilus's launch agent and the awake
        one, in that order, each that was stopped, is still in place and is
        no longer listed by launchd, after the install failed or was
        interrupted before it started anything. One that launchd still lists
        is still stopping, and the line says to run the install again; a
        launch agent macOS does not start is said, and the install goes on
        stopping."""
        labels = [label for label in (*(service.label for service in SERVICES),
                                      LABEL, AWAKE_LABEL)
                  if label in stopped and
                  os.path.lexists(self.paths.plist(label))]
        stopping = [label for label in labels
                    if self.loaded_from(label)[0]]
        starting = [label for label in labels if label not in stopping]
        for label in starting:
            if label != AWAKE_LABEL:
                self.say(f"Starting {name_of(label)} again.")
            elif LABEL not in starting:
                self.say("Keeping the Mac awake on power again.")
            try:
                self.start_agent(label)
            except Stop as stop:
                self.say(f"  {stop}")
        for label in stopping:
            if label != AWAKE_LABEL:
                self.say(f"  {name_of(label)} is still stopping. Run this "
                         f"install again in a minute to start it.")

    # 8. The program.

    def program(self) -> None:
        version = ".".join(map(str, self.system.python_version()))
        self.say(f"Installing Theophilus's program in "
                 f"{self.paths.shown(self.paths.program)}, with Python "
                 f"{version}, which takes a minute.")
        program, previous = self.paths.program, self.paths.previous
        replacing = os.path.lexists(previous) or os.path.lexists(program)
        if os.path.lexists(self.paths.discarded):
            self.system.remove(self.paths.discarded)
        if os.path.lexists(previous):
            # An earlier run stopped half way: the previous program is the
            # last whole one, and what stands at the program's place is not.
            if os.path.lexists(program):
                self.system.remove(program)
        elif os.path.lexists(program):
            self.system.move(program, previous)
        as_were = " Theophilus and its data are unchanged."
        try:
            if self.system.run(
                    [self.system.python(), "-m", "venv", str(program)],
                    capture=False).code != 0:
                raise Stop(f"Creating Theophilus's program with Python "
                           f"{version} failed (see the output above). Run "
                           f"this again, or use another Python from "
                           f"{PYTHONS}." + as_were)
            # What builds the wheel is kept out of the program: a folder
            # that the build alone is told of.
            building = self.staging / "build"
            if not (self.pip("install", "--target", str(building),
                             *self.listed("build-requirements.txt")) and
                    self.pip("wheel", "--no-build-isolation", "--no-deps",
                             "--wheel-dir", str(self.staging / "wheel"),
                             str(self.repo),
                             env={**self.system.environ,
                                  "PYTHONPATH": str(building)})):
                raise Stop(f"Building Theophilus failed (see pip's output "
                           f"above). {PIP_FAILED}" + as_were)
            if not (self.pip("install", *self.listed("requirements.txt")) and
                    self.pip("install", "--no-deps", str(self.wheel()))):
                raise Stop(f"Installing Theophilus's program failed (see "
                           f"pip's output above). {PIP_FAILED} If pip found "
                           f"no build of a package for your Python, use "
                           f"another Python from {PYTHONS}." + as_were)
        except BaseException:
            self.put_back()
            raise
        if replacing:
            self.system.remove(previous)

    def pip(self, verb: str, *given: str,
            env: Mapping[str, str] | None = None) -> bool:
        """Runs the program's own pip, and says whether it did what it was
        given to do. It runs as the program does, without the user's
        PYTHONPATH, where it would take what is there for installed. What
        builds the wheel is started by pip, and does read the variable."""
        return self.system.run(
            [str(self.paths.python), "-I", "-m", "pip", verb, "--quiet",
             "--disable-pip-version-check", *given], env=env,
            capture=False).code == 0

    def listed(self, name: str) -> list[str]:
        """What has pip install the packages that a list in deploy/ names,
        each by its hash, and no others."""
        return ["--require-hashes", "--only-binary", ":all:", "-r",
                str(self.repo / "deploy" / name)]

    def wheel(self) -> Path:
        built = self.staging / "wheel"
        if self.system.dry_run:
            text = (self.repo / "src" / "theophilus" /
                    "__init__.py").read_text()
            version = re.search(r'__version__ = "([^"]+)"', text)
            return built / (f"theophilus-"
                            f"{version.group(1) if version else '0'}"
                            f"-py3-none-any.whl")
        wheels = sorted(built.glob("theophilus-*.whl"))
        if len(wheels) != 1:
            raise Stop("Building Theophilus produced no package. Run this "
                       "again from a fresh copy of the repository. "
                       "Theophilus and its data are unchanged.")
        return wheels[0]

    def put_back(self) -> None:
        """Puts the program being replaced back in its place: the half-made
        one is renamed aside, the old one renamed back, and only then is the
        half-made one removed, with Ctrl-C ignored throughout, so that a
        second Ctrl-C cannot leave the old program aside."""
        try:
            ignored = signal.signal(signal.SIGINT, signal.SIG_IGN)
        except ValueError:
            ignored = None
        try:
            if os.path.lexists(self.paths.previous):
                if os.path.lexists(self.paths.program):
                    self.system.move(self.paths.program,
                                     self.paths.discarded)
                self.system.move(self.paths.previous, self.paths.program)
            elif os.path.lexists(self.paths.program):
                self.system.move(self.paths.program, self.paths.discarded)
            if os.path.lexists(self.paths.discarded):
                self.system.remove(self.paths.discarded)
        finally:
            if ignored is not None:
                signal.signal(signal.SIGINT, ignored)

    # 9. The start.

    def start(self, agents: Mapping[str, str], answers: Answers) -> None:
        self.starting = True
        protected = any(inside(answers.workspace, self.paths.home / folder)
                        for folder in FOLDERS.values())
        if protected or (answers.consents_asked and answers.consents):
            name = os.path.basename(self.responsible())
            self.say(f"macOS may now ask for consents. Each dialog names "
                     f"{name}, which Theophilus uses. Choose Allow.")
        for service in self.services:
            self.say(f'Starting {service.title}. macOS may notify you that '
                     f'"python" ({service.title}) can run in the background.')
            self.system.write(self.paths.plist(service.label),
                              agents[service.label])
            try:
                self.start_agent(service.label)
            except Stop as stop:
                # Theophilus runs without it, and the install ends with why.
                self.not_started[service] = stop
        self.say('Starting Theophilus. macOS may notify you that "python" '
                 '(Theophilus)' +
                 (' and "caffeinate" (keeps the Mac awake)'
                  if answers.awake else '') +
                 ' can run in the background.')
        self.system.write(self.paths.modules,
                          modules_text(self.paths, self.services,
                                       self.said_to_keep()))
        own_agents = [label for label in LABELS if label in agents]
        for label in own_agents:
            self.system.write(self.paths.plist(label), agents[label])
        awake = self.paths.plist(AWAKE_LABEL)
        if not answers.awake and own(awake, AWAKE_LABEL):
            self.system.remove(awake)
        for label in own_agents:
            self.start_agent(label)

    def said_to_keep(self) -> dict[Service, str]:
        """What each service says that it keeps for the user, a sentence of
        its own package's. One that says none is not among them: whether it
        runs at all is for its check to say."""
        said = {service: self.system.run(
            [str(self.paths.python), "-I", "-m", service.package, "keeps"],
            env=variables, timeout=CHECK_WAIT)
            for service, variables in self.services.items()}
        return {service: done.out.strip() for service, done in said.items()
                if done.code == 0 and done.out.strip()}

    # 10. The consents.

    def consents(self, answers: Answers) -> None:
        name = os.path.basename(self.responsible())
        if not answers.consents_asked:
            self.say(f"An update does not ask for macOS consents again. "
                     f"After {name} is updated, run this install again with "
                     f"--consents.")
            return
        if answers.consents:
            subjects = ", ".join(FOLDERS.get(item, item.capitalize())
                                 for item in answers.consents)
            self.say(f"Asking macOS for consents: {subjects}. Answer each "
                     f"dialog.")
            if "safari" in answers.consents:
                self.say("Safari will open if it is closed.")
            self.ask_consents(answers.consents, name)
        else:
            self.say("No macOS consents requested, as you chose.")
        self.say(f"macOS asks for consents again after {name} is updated. "
                 f"Then run this install again with --consents.")
        self.say(f"Full Disk Access (lets your agent read other apps' data, "
                 f"such as Mail) has no dialog. To allow it, add "
                 f"{self.responsible()} in System Settings > Privacy & "
                 f"Security > Full Disk Access.")
        self.say("Accessibility (lets your agent click and type in apps) "
                 "has no dialog. To allow it, add the same program in "
                 "System Settings > Privacy & Security > Accessibility.")
        self.say("macOS will ask the first time your agent controls any "
                 "other app.")

    def ask_consents(self, items: Sequence[str], name: str) -> None:
        """Runs the one-off launch agent that asks for the consents in
        items, waits for its answers, and removes it however the wait
        ends: answered, not answered, failed or interrupted."""
        script = self.staging / "consents.py"
        result = self.staging / "consents.json"
        plist = self.paths.plist(CONSENTS_LABEL)
        self.system.copy(Path(__file__).resolve().parent / "consents.py",
                         script)
        self.system.write(plist, plist_text(consents_agent(
            self.paths, script, result, self.staging / "consents.log",
            items)))
        answers = {}
        try:
            started = self.system.run(["/usr/bin/plutil", "-lint",
                                       str(plist)])
            if started.code == 0:
                started = self.system.run(["/bin/launchctl", "bootstrap",
                                           self.domain(), str(plist)])
            if started.code == 0 and not self.system.dry_run:
                self.say(f"  Waiting up to {CONSENTS_WAIT // 60} minutes for "
                         f"your answers.")
                deadline = self.system.monotonic() + CONSENTS_WAIT
                while not result.exists() and \
                        self.system.monotonic() < deadline:
                    self.system.sleep(1)
                try:
                    answers = json.loads(result.read_text())
                except (OSError, ValueError):
                    answers = {}
        finally:
            self.system.run(["/bin/launchctl", "bootout",
                             f"{self.domain()}/{CONSENTS_LABEL}"])
            self.system.remove(plist)
        if self.system.dry_run:
            return
        if started.code != 0:
            self.say("  macOS did not ask for consents. Run this install "
                     "again with --consents to try again.")
            return
        if not answers:
            self.say(f"  No answers came within {CONSENTS_WAIT // 60} "
                     f"minutes. Run this install again with --consents when "
                     f"you are at the Mac.")
            return
        for item in items:
            subject = FOLDERS.get(item, item.capitalize())
            answer = answers.get(item)
            if answer == "allowed":
                self.say(f"  {subject}: allowed.")
            elif answer == "missing":
                self.say(f"  {subject}: folder not found.")
            else:
                self.say(f"  {subject}: not allowed. You can allow it in "
                         f"System Settings > Privacy & Security > "
                         f"{CONSENTS[item][1]}, under {name}.")

    # 11. Theophilus answers.

    def check_answers(self) -> None:
        app = app_of(self.variables)
        self.say(f"Checking that Theophilus responds at {app}.")
        if self.system.dry_run:
            return
        if not self.system.answers(f"{app}/api/names", ANSWER_WAIT):
            raise Stop(f"Theophilus did not respond within a minute. Read "
                       f"its last lines in "
                       f"{self.paths.shown(self.paths.printed_file)}.")

    def check_services(self) -> None:
        """Runs each service's own check, with the variables of its launch
        agent. An install that ends without one of them has failed, and its
        last line says why."""
        for service, variables in self.services.items():
            self.say(f"Checking that {service.title} responds at port "
                     f"{port_of(service, variables)}.")
            if service in self.not_started:
                raise Stop(f"{self.not_started[service]} Theophilus runs "
                           f"without it.")
            done = self.checked(service, variables)
            if done.code == UNUSABLE:
                said = (done.err or done.out).strip()
                raise Stop(f"{said} Theophilus runs without what "
                           f"{service.title} keeps.")
            if done.code != 0:
                log = self.paths.shown(self.paths.printed_by(service))
                raise Stop(f"{service.title} did not respond, and "
                           f"Theophilus runs without it. Read its last lines "
                           f"in {log}.")

    def checked(self, service: Service, variables: Mapping[str, str]) -> Done:
        """What a service's check gave: tried until it exits with 0, and for
        ANSWER_WAIT seconds at most, in which the last try too has the time
        that it may take."""
        last = self.system.monotonic() + ANSWER_WAIT - CHECK_WAIT
        while True:
            done = self.system.run(
                [str(self.paths.python), "-I", "-m", service.package,
                 "check"], env=variables, timeout=CHECK_WAIT)
            if done.code == 0 or self.system.monotonic() >= last:
                return done
            self.system.sleep(1)

    def finish(self, found: Found) -> None:
        if self.system.dry_run:
            self.say("Dry run complete. Nothing was changed. Run without "
                     "--dry-run to install Theophilus.")
            return
        if found.pdftoppm is None:
            self.say(NO_PDFTOPPM)
        self.say(f"Theophilus is running. Open {app_of(self.variables)} in "
                 f"your browser.")
        self.say("Theophilus uses your login shell's PATH and LANG, read at "
                 "each install. If you change either, run this install "
                 "again.")
        self.say("To remove Theophilus: python3 deploy/mac/remove.py")
        self.say("If Theophilus is not running, run this install again to "
                 "start it.")


# The removal.


def data_named() -> str:
    """What Theophilus keeps, as the removal names it."""
    return ("the memory and the conversation, each with its key, the "
            "settings" + "".join(f", what {service.title} keeps"
                                 for service in SERVICES) + " and the log")


class Removal(Mac):
    """One run of the removal."""

    def __init__(self, system: System, options: argparse.Namespace) -> None:
        super().__init__(system)
        self.options = options
        self.workspace: str | None = None

    def run(self) -> None:
        if self.system.dry_run:
            for line in dry_run_lines("removal"):
                self.say(line)
        self.say("Removing Theophilus from this Mac.")
        self.say("Checking what is installed.")
        self.check_writable([self.paths.support, self.paths.agents])
        loaded = self.check_labels()
        plists = [label for label in labels()
                  if own(self.paths.plist(label), label)]
        installed = read_plist(self.paths.plist(LABEL)) \
            if LABEL in plists else None
        if not loaded and not plists and \
                not os.path.lexists(self.paths.support) and \
                not os.path.lexists(self.paths.printed):
            self.say("Theophilus is not installed on this Mac. There is "
                     "nothing to remove.")
            return
        variables = (installed or {}).get("EnvironmentVariables")
        if isinstance(variables, dict):
            self.workspace = variables.get(WORKSPACE) or None
        name = os.path.basename(self.responsible()) \
            if self.paths.python.exists() else None
        data = ask_yes_no(
            self.system, f"Also remove Theophilus's data ({data_named()})?",
            False, self.options.data, "--data", self.options.defaults)
        sign_in = ask_yes_no(
            self.system, "Sign Theophilus out of Claude Code and remove its "
            "sign-in?", False, self.options.sign_in, "--sign-in",
            self.options.defaults)
        provider = self.provider(installed) if sign_in and \
            os.path.lexists(self.paths.provider) else None

        if loaded.intersection(LABELS):
            self.say("Stopping Theophilus.")
        self.stop(loaded)
        if plists:
            self.say("Removing Theophilus's login items.")
            for label in plists:
                self.system.remove(self.paths.plist(label))
        programs = [program for program in (self.paths.program,
                                            self.paths.previous,
                                            self.paths.discarded,
                                            self.paths.runs,
                                            self.paths.modules)
                    if os.path.lexists(program)]
        if programs:
            self.say("Removing Theophilus's program.")
            for program in programs:
                self.remove_unless_workspace(program)
        kept = [place for place in self.paths.kept
                if os.path.lexists(place)]
        if data and kept:
            self.say("Removing Theophilus's data.")
            for place in kept:
                self.remove_unless_workspace(place)
        elif kept:
            self.say(f"Keeping Theophilus's data in "
                     f"{self.paths.shown(self.paths.support)}.")
        if os.path.lexists(self.paths.provider):
            if sign_in:
                self.sign_out(provider)
            else:
                self.say(f"Keeping Theophilus's sign-in to Claude Code in "
                         f"{self.paths.shown(self.paths.provider)}.")
        self.system.remove_empty(self.paths.support)
        workspace = self.workspace
        self.say(f"Your agent's Workspace, {self.paths.shown(workspace)}, is "
                 f"left as it is." if workspace else
                 "Your agent's Workspace is left as it is.")
        self.say(f"macOS keeps the consents it gave {name or 'Theophilus'}. "
                 f"To remove them, use System Settings > Privacy & Security.")
        self.say("Dry run complete. Nothing was changed. Run without "
                 "--dry-run to remove Theophilus."
                 if self.system.dry_run else "Theophilus has been removed.")

    def holds_workspace(self, place: Path) -> bool:
        """Whether place is the Workspace the launch agent names, holds it,
        or is inside it, by their real paths."""
        return self.workspace is not None and (
            inside(self.workspace, place) or inside(place, self.workspace))

    def remove_unless_workspace(self, place: Path) -> None:
        """Removes place, unless it is the Workspace, holds it or is inside
        it, which it keeps and says so."""
        if self.holds_workspace(place):
            self.say(f"  Keeping {self.paths.shown(place)}. Your agent's "
                     f"Workspace, {self.paths.shown(self.workspace)}, is "
                     f"inside it or holds it.")
            return
        self.system.remove(place)

    def provider(self, installed: dict | None) -> str | None:
        """Claude Code's launcher, as the launch agent names it, else as
        the login shell finds it; None when neither does."""
        given = (installed or {}).get("EnvironmentVariables", {}).get(
            "THEOPHILUS_PROVIDER_COMMAND")
        if given:
            try:
                command = shlex.split(given)
            except ValueError:
                command = []
            if command and os.access(command[0], os.X_OK):
                return command[0]
        try:
            return shutil.which("claude", path=self.login_shell()["PATH"])
        except Stop:
            return None

    def sign_out(self, provider: str | None) -> None:
        self.say("Signing Theophilus out of Claude Code and removing its "
                 "sign-in.")
        signed_out = provider is not None and self.system.run(
            [provider, "auth", "logout"],
            env={**self.system.environ,
                 "CLAUDE_CONFIG_DIR": str(self.paths.provider)},
            timeout=60).code == 0
        self.remove_unless_workspace(self.paths.provider)
        if not signed_out:
            self.say("  Claude Code could not sign Theophilus out. Its entry "
                     "stays in your keychain, listed under Claude Code in "
                     "Keychain Access.")


# The commands.


def install_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 deploy/mac/install.py",
        description="Install Theophilus on this Mac as your user account, "
        "from this copy of the repository, and set it to start at login. Run "
        "it again from a newer copy to update Theophilus. An update does not "
        "change your data. Run it again whenever Theophilus is not running, "
        "to start it.")
    parser.add_argument("--workspace", metavar="FOLDER",
                        help="your agent's Workspace, inside your home "
                        "folder or a full path (default: ~/Theophilus, or "
                        "the one installed)")
    parser.add_argument("--awake", type=yes_no, metavar="yes|no",
                        help="keep the Mac awake whenever it is on power "
                        "(default: yes, or as installed)")
    parser.add_argument("--hosts", metavar="ADDRESSES",
                        help="the addresses other devices use to open the "
                        "App, such as this Mac's Tailscale name, "
                        "comma-separated, or none (default: none, or as "
                        "installed)")
    parser.add_argument("--consents", action="store_true",
                        help="on an update, ask for macOS consents again, as "
                        "needed after Python is updated")
    for item, (subject, _) in CONSENTS.items():
        parser.add_argument(f"--{item}", type=yes_no, metavar="yes|no",
                            help=f"let your agent {subject} (default: yes); "
                            f"on an update, ask macOS for this consent alone")
    parser.add_argument("--defaults", action="store_true",
                        help="accept the default of every question that no "
                        "flag answers, and ask nothing")
    parser.add_argument("--dry-run", action="store_true",
                        help="list every step and command, and change "
                        "nothing")
    return parser


def remove_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 deploy/mac/remove.py",
        description="Remove Theophilus from this Mac. Its program and its "
        "login items are always removed, and its data and its sign-in only "
        "if you say yes. Your agent's Workspace is never touched.")
    parser.add_argument("--data", type=yes_no, metavar="yes|no",
                        help=f"also remove Theophilus's data, {data_named()} "
                        f"(default: no)")
    parser.add_argument("--sign-in", type=yes_no, metavar="yes|no",
                        help="sign Theophilus out of Claude Code and remove "
                        "its sign-in (default: no)")
    parser.add_argument("--defaults", action="store_true",
                        help="accept the default of every question that no "
                        "flag answers, and ask nothing")
    parser.add_argument("--dry-run", action="store_true",
                        help="list every step and command, and change "
                        "nothing")
    return parser


def _main(work, system: System) -> int:
    try:
        work.run()
    except Stop as stop:
        system.warn(str(stop))
        return 1
    except KeyboardInterrupt:
        system.warn(STOPPED)
        return 130
    return 0


def install_main(argv: Sequence[str], system: System | None = None,
                 repo: Path | None = None) -> int:
    options = install_parser().parse_args(argv)
    if system is None:
        system = DryRun() if options.dry_run else System()
    if repo is None:
        repo = Path(__file__).resolve().parents[2]
    return _main(Install(system, repo, options), system)


def remove_main(argv: Sequence[str], system: System | None = None) -> int:
    options = remove_parser().parse_args(argv)
    if system is None:
        system = DryRun() if options.dry_run else System()
    return _main(Removal(system, options), system)
