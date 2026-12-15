"""The set drives the memory by its door alone: it imports the package's
public names and nothing of its modules, and nothing of the earlier
program, read from the source with ast and seen at run time."""

import ast
import os
import subprocess
import sys
from pathlib import Path

import mindpalace

EVALS = Path(__file__).resolve().parents[2] / "evals"


def imports(path):
    """Each module a file imports, with the names taken from it."""
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name, ()
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            yield node.module, tuple(alias.name for alias in node.names)


def test_the_set_imports_only_the_packages_public_names():
    reached = {}
    for path in sorted(EVALS.glob("*.py")):
        for module, names in imports(path):
            root = module.split(".")[0]
            assert root != "theophilus", f"{path.name} imports {module}"
            if root == "mindpalace":
                assert module == "mindpalace", f"{path.name} imports {module}"
                reached[path.name] = names
    assert set(reached) == {"runner.py"}
    assert set(reached["runner.py"]) <= set(mindpalace.__all__)


def test_running_the_set_loads_nothing_of_the_earlier_program(scratch):
    script = (
        "import sys\n"
        "from evals import __main__\n"
        "assert __main__.main(['--replay', 'evals/recorded', 'small-talk']) "
        "== 0\n"
        "print(sorted(name for name in sys.modules\n"
        "             if name.split('.')[0] in ('theophilus',\n"
        "                                       'claude_agent_sdk')))\n")
    done = subprocess.run([sys.executable, "-c", script], cwd=EVALS.parent,
                          env={**os.environ, "TMPDIR": str(scratch)},
                          capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr
    assert done.stdout.splitlines()[-1] == "[]"
    assert list(scratch.iterdir()) == []
