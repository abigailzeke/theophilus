"""The tree the Docker deployment is built from: the build's ignore file
lets in what the image is built from and nothing wider, no ignore file
names a path that has gone, and no code under src/ knows an account. The
ignore files are read as text and the code by its syntax tree. Nothing is
built and nothing is run."""

import ast
import posixpath
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
IGNORE_FILE = REPO / "deploy" / "docker" / "Dockerfile.dockerignore"

# The paths the image is built from: the only ones the build lets in.
LET_IN = {"pyproject.toml", "README.md", "src", "web", "deploy/docker",
          "deploy/requirements.txt", "deploy/build-requirements.txt",
          "tests"}

# Paths that no part of the repository has any longer.
GONE = ("src/theophilus/api/page", ".config/theophilus", "THEOPHILUS_HOME")

GLOB = re.compile(r"[*?\[]")


def rules(text: str) -> list[tuple[str, bool]]:
    """The rules of an ignore file as Docker reads them, in order: each
    pattern, cleaned and without a leading slash, and whether it keeps out
    (True) or lets back in (False). Blank lines and comments are none."""
    found = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        pattern = line.removeprefix("!").strip().lstrip("/")
        found.append((posixpath.normpath(pattern), not line.startswith("!")))
    return found


def expression(pattern: str) -> re.Pattern:
    """A pattern as a regular expression, as Docker reads the forms this
    file uses: **/ any number of folders, ** anything, * and ? within one
    name."""
    parts, index = [], 0
    while index < len(pattern):
        if pattern.startswith("**/", index):
            parts.append("(?:.*/)?")
            index += 3
        elif pattern.startswith("**", index):
            parts.append(".*")
            index += 2
        elif pattern[index] == "*":
            parts.append("[^/]*")
            index += 1
        elif pattern[index] == "?":
            parts.append("[^/]")
            index += 1
        else:
            parts.append(re.escape(pattern[index]))
            index += 1
    return re.compile("".join(parts))


RULES = rules(IGNORE_FILE.read_text())


def kept_out(path: str) -> bool:
    """Whether the build keeps path out. A rule matches a path when it
    matches the path or a folder that holds it, the last rule that matches
    decides, and a path that no rule matches is let in."""
    names = path.split("/")
    out = False
    for pattern, keeps_out in RULES:
        matcher = expression(pattern)
        if any(matcher.fullmatch("/".join(names[:end]))
               for end in range(1, len(names) + 1)):
            out = keeps_out
    return out


# The build's ignore file.


def test_the_build_keeps_everything_out_then_lets_in_what_it_is_built_from():
    assert RULES[0] == ("*", True)
    assert {pattern for pattern, keeps_out in RULES if not keeps_out} == \
        LET_IN


@pytest.mark.parametrize("path", [
    "pyproject.toml", "README.md", "src/theophilus/composition.py",
    "src/mindpalace/prompts/extract.txt", "web/package.json",
    "web/package-lock.json", "web/src/main.ts",
    "deploy/docker/Dockerfile.dockerignore", "deploy/docker/modules.json",
    "deploy/requirements.txt", "deploy/build-requirements.txt",
    "tests/deploy/conftest.py"])
def test_the_build_lets_in_what_the_image_is_built_from(path):
    assert not kept_out(path)


@pytest.mark.parametrize("path", [
    ".git/HEAD", ".gitignore", ".dockerignore", ".env", ".venv/bin/python",
    ".dev-home/settings.json", "ARCHITECTURE.md", "evals/cases.py",
    "deploy/mac/install.py", "deploy/requirements.py", "spike/notes.md", "secret.txt"])
def test_the_build_keeps_out_what_the_image_is_not_built_from(path):
    assert kept_out(path)


@pytest.mark.parametrize("path", [
    "src/theophilus/app_files/index.html",
    "src/theophilus/app_files/assets/index.js",
    "web/node_modules/vue/package.json",
    "src/theophilus/__pycache__/composition.cpython-314.pyc",
    "src/theophilus/__pycache__/composition.cpython-314.pyc.4370218704",
    "src/theophilus/composition.pyc",
    "tests/deploy/__pycache__/conftest.cpython-314-pytest-8.4.1.pyc",
    "tests/.pytest_cache/v/cache/nodeids", "deploy/docker/.env",
    "web/.env", "web/.env.local", "src/theophilus/.DS_Store",
    "web/e2e/shots/top.png"])
def test_the_build_keeps_out_what_a_local_run_or_build_leaves(path):
    assert kept_out(path)


def test_the_build_reads_no_ignore_file_at_the_root():
    assert not (REPO / ".dockerignore").exists()


def test_every_path_the_build_names_is_one_the_repository_has():
    """A path let in is in the repository, and a path kept out again is in
    a folder of the repository's, inside one that is let in."""
    for pattern, keeps_out in RULES[1:]:
        if not keeps_out:
            assert (REPO / pattern).exists(), pattern
        elif not GLOB.search(pattern):
            assert any(pattern.startswith(f"{name}/") for name in LET_IN) \
                and (REPO / pattern).parent.is_dir(), pattern


@pytest.mark.parametrize("name", [
    ".gitignore", "deploy/docker/Dockerfile.dockerignore"])
def test_no_ignore_file_names_a_path_that_has_gone(name):
    text = (REPO / name).read_text()
    assert [gone for gone in GONE if gone in text] == []


def test_git_keeps_out_the_deployments_settings_file():
    assert "deploy/docker/.env" in \
        (REPO / ".gitignore").read_text().splitlines()


# No code under src/ knows an account.
#
# The words root, theophilus and theo are not refused: the first is an
# honest word in many places, and the others are the package's and the
# product's own names.

ACCOUNT_MODULES = {"pwd", "grp", "getpass"}
IMPORTERS = {"__import__", "import_module"}

# The calls that ask or set the process's account, its groups or a file's
# owner.
IDENTITY_CALLS = {
    "getuid", "geteuid", "getgid", "getegid", "getresuid", "getresgid",
    "getlogin", "getuser", "getgroups", "getgrouplist",
    "setuid", "seteuid", "setreuid", "setresuid", "setgid", "setegid",
    "setregid", "setresgid", "setgroups", "initgroups",
    "chown", "lchown", "fchown"}

ACCOUNT_VARIABLES = {"USER", "LOGNAME", "SUDO_USER"}

# The Docker deployment's account numbers.
ACCOUNT_NUMBERS = {10001, 10002}

# The programs that run a command as another account, and the calls that
# start a process with the keywords that set its account.
SWITCHERS = {"sudo", "su", "runuser", "doas", "setpriv", "gosu", "pkexec"}
STARTERS = {"run", "Popen", "call", "check_call", "check_output"}
ACCOUNT_KEYWORDS = {"user", "group", "extra_groups"}

# An absolute path under a home folder, and not a URL's path. The Mac's
# home folders are written so that no file of tests/deploy names them.
HOME = re.compile(r"(?<![\w.~-])/(?:home|Users)/")
MAC_HOME = "/".join(["", "Users", "someone", "Library"])


def _name(node: ast.AST) -> str | None:
    """The name a name or an attribute ends in."""
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Name):
        return node.id
    return None


def _text(node: ast.AST) -> str | None:
    """The value of a string constant."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _modules(node: ast.AST) -> list[str]:
    """The modules an import statement or an import call names."""
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names]
    if isinstance(node, ast.ImportFrom):
        return [node.module or ""] if node.level == 0 else []
    if isinstance(node, ast.Call) and _name(node.func) in IMPORTERS \
            and node.args:
        return [_text(node.args[0]) or ""]
    return []


def imports_accounts(node):
    found = [module for module in _modules(node)
             if module.partition(".")[0] in ACCOUNT_MODULES]
    return f"imports {found[0]}" if found else None


def asks_for_an_account(node):
    if isinstance(node, ast.Call) and _name(node.func) in IDENTITY_CALLS:
        return f"calls {_name(node.func)}"
    return None


def asks_for_a_paths_owner(node):
    """A path's owner() or group(), which take no positional argument; a
    regular expression's group is called with one, group(0) for the whole
    match."""
    if isinstance(node, ast.Call) and not node.args and \
            _name(node.func) in {"owner", "group"} and \
            isinstance(node.func, ast.Attribute):
        return f"calls {node.func.attr}()"
    return None


def reads_a_files_owner(node):
    if isinstance(node, ast.Attribute) and node.attr in {"st_uid", "st_gid"}:
        return f"reads {node.attr}"
    return None


def reads_the_account_from_the_environment(node):
    if isinstance(node, ast.Subscript):
        key = _text(node.slice)
    elif isinstance(node, ast.Call) and node.args and \
            _name(node.func) in {"get", "getenv"}:
        key = _text(node.args[0])
    else:
        return None
    return f"reads {key}" if key in ACCOUNT_VARIABLES else None


def names_a_home_folder(node):
    text = _text(node)
    return "names a home folder" if text and HOME.search(text) else None


def names_an_account_number(node):
    if isinstance(node, ast.Constant) and type(node.value) is int and \
            node.value in ACCOUNT_NUMBERS:
        return f"names {node.value}"
    return None


def runs_as_an_account(node):
    """A command line, a list or tuple of strings, whose program runs the
    rest as another account."""
    if isinstance(node, (ast.List, ast.Tuple)) and len(node.elts) > 1:
        program = _text(node.elts[0])
        if program and posixpath.basename(program) in SWITCHERS:
            return f"runs {program}"
    return None


def starts_as_an_account(node):
    if isinstance(node, ast.Call) and _name(node.func) in STARTERS:
        keywords = {keyword.arg for keyword in node.keywords}
        if keywords & ACCOUNT_KEYWORDS:
            return "starts a process as an account"
    return None


CHECKS = (imports_accounts, asks_for_an_account, asks_for_a_paths_owner,
          reads_a_files_owner, reads_the_account_from_the_environment,
          names_a_home_folder, names_an_account_number, runs_as_an_account,
          starts_as_an_account)


def knows_an_account(source: str) -> list[str]:
    """What in the Python source knows an account, each as its line and
    why; none for code that knows none."""
    return [f"{getattr(node, 'lineno', 0)}: {why}"
            for node in ast.walk(ast.parse(source))
            for check in CHECKS if (why := check(node))]


SOURCES = sorted(
    path for path in (REPO / "src").rglob("*")
    if path.is_file() and not {"__pycache__", "app_files"} & set(path.parts))


def test_the_sources_are_read():
    assert REPO / "src" / "theophilus" / "composition.py" in SOURCES


def test_no_code_under_src_knows_an_account():
    """The Python is read by its syntax tree, and a prompt, which is text,
    for a home folder alone."""
    found = []
    for path in SOURCES:
        source = path.read_text(encoding="utf-8")
        name = path.relative_to(REPO)
        if path.suffix == ".py":
            found += [f"{name}:{why}" for why in knows_an_account(source)]
        elif HOME.search(source):
            found.append(f"{name}: names a home folder")
    assert found == []


@pytest.mark.parametrize("source", [
    "import os, pwd", 'pwd = __import__("pwd")', "getpass.getuser()",
    "Path(p).owner()", "Path(p).group()", 'os.environ["USER"]',
    '["runuser", "-u", "theophilus", "--", "claude"]',
    '["sudo", "-u", "THEO"]', "UID = 10002",
    "import pwd", "import grp as groups", "from pwd import getpwnam",
    "import getpass", "from getpass import getuser",
    'importlib.import_module("grp")', 'import_module("pwd")',
    "os.getuid()", "os.geteuid()", "os.getgid()", "os.getegid()",
    "os.getlogin()", "os.setuid(0)", "os.seteuid(0)", "os.setgid(0)",
    "os.setegid(0)", "os.setgroups([])", "os.chown(p, 0, 0)",
    "os.lchown(p, 0, 0)", "os.fchown(f, 0, 0)", 'shutil.chown(p, "x")',
    "Path(p).group(follow_symlinks=False)", "os.stat(p).st_uid",
    'os.environ.get("LOGNAME")', 'os.getenv("SUDO_USER")',
    'environ["SUDO_USER"]', 'HOME = "/home/agent"',
    'f"/home/{name}/.claude"', f'"{MAC_HOME}"', '"file:///home/theo/x"',
    "GID = 10001",
    'subprocess.run(command, user="nobody")',
    'subprocess.Popen(command, extra_groups=["wheel"])'])
def test_code_that_knows_an_account_is_refused(source):
    assert knows_an_account(source) != []


@pytest.mark.parametrize("source", [
    '{"root": node}', 'logging.getLogger("root")',
    'URL = "https://example.com/root/page"',
    'TOOL_SERVER = "theophilus"', 'DEFAULT_AGENT_NAME = "Theo"',
    '"""The composition root."""', "match.group(1)", "match.group(0)",
    "Parties(agent=agent, user=user)",
    'NO_FAMILY = frozenset({"sudo", "su", "runuser"})',
    'PREFIXES = {"sudo": {"-u", "-g"}}', '["sort", "-u", path]',
    'URL = "https://example.com/home/index.html"',
    'environ["THEOPHILUS_PORT"]', 'body["user"]',
    "os.chmod(path, 0o600)", "os.stat(path).st_mode", "LIMIT = 10_000",
    "subprocess.run(command, cwd=workspace)"])
def test_code_that_knows_no_account_passes(source):
    assert knows_an_account(source) == []
