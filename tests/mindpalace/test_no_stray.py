"""Nothing stray: the package holds what its design asks for and nothing
more, and its tests and its evaluation set reach it as they should.

  files    every module and template
           on the list is in the
           package, and no other file
  names    every function, class,
           constant and method the
           package defines is used
  carried  a carried test file holds
           no SQL and imports nothing
           of the earlier layout
  door     no test, and nothing of the
           evaluation set, reaches a
           private part of the door
           but its read-only
           inspection and its clock
  labels   no ruling's label, no
           behaviour's ID and no
           slice's number is cited

Everything is read from the source, with ast, tokenize and patterns, and
nothing of the package is imported, so the files read are always those
beside this one.

A name is used when code of the package refers to it, by its own module
or through an import; when it is exported and a test or the evaluation
set takes it from the package; or, for an operation of the
door or of the store's port, when a test calls it, since that is the
surface the tests are there to hold. A method is used when an attribute of
its name is read anywhere but inside itself, on self only within its own
class's family."""

import ast
import io
import re
import tokenize
from functools import cache
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "src" / "mindpalace"
TESTS = ROOT / "tests" / "mindpalace"
EVAL_TESTS = ROOT / "tests" / "evals"
EVALS = ROOT / "evals"

# The package's modules, as its design lists them, with the leaf module of
# what shows nothing at its root.
MODULES = {
    "__init__.py", "palace.py", "interface.py", "errors.py", "keys.py",
    "ignorable.py",
    "logic/__init__.py", "logic/times.py", "logic/names.py",
    "logic/text.py", "logic/settings.py", "logic/periods.py",
    "logic/words.py", "logic/checking.py", "logic/output.py",
    "logic/tasks.py", "logic/kinds.py", "logic/record.py",
    "logic/conversation.py", "logic/parties.py", "logic/segments.py",
    "logic/consolidation.py", "logic/extract.py", "logic/selection.py",
    "logic/corrections.py", "logic/decide.py", "logic/decide_day.py",
    "logic/pattern.py", "logic/update.py",
    "logic/staleness.py", "logic/rollups.py", "logic/context.py",
    "logic/retrieval.py", "logic/cursors.py",
    "prompts/__init__.py",
    "store/__init__.py", "store/port.py", "store/sqlite/__init__.py",
    "store/sqlite/driver.py", "store/sqlite/schema.py",
    "store/sqlite/record.py", "store/sqlite/queue.py",
    "store/sqlite/search.py",
}

# The eighteen templates, one for each model step and each section.
TEMPLATES = {f"prompts/{name}.txt" for name in (
    "extract", "select", "decide", "decide_corrections",
    "decide_corrections_given", "decide_day", "pattern", "update",
    "update_corrected",
    "update_corrected_given", "update_patterns", "update_patterns_given",
    "update_replaced", "update_replaced_given",
    "rollup_day", "rollup_week", "rollup_month", "rollup_year")}

# The earlier package's modules that this layout does not have, and the
# earlier tests' own modules, which a carried file imports none of.
EARLIER_MODULES = {f"mindpalace.{name}" for name in (
    "chain", "checking", "consolidation", "context", "conversation",
    "corrections", "cursors", "decide", "driver", "extract", "names",
    "parties", "periods", "prompting", "retrieval", "rollups", "rows",
    "schema", "search", "segments", "selection", "settings", "tasks",
    "times", "update")}
EARLIER_TESTS = {"palace_support", "task_support", "consolidation_support",
                 "consolidation_fixtures", "correction_fixtures",
                 "rollup_fixtures"}

# The door's private parts that a test may reach: its read-only
# inspection, and its clock, which tests and the evaluation set replace.
DOOR_SEAMS = {"_query", "_clock"}


def relative(path):
    return path.relative_to(ROOT).as_posix()


def source_files(*folders, suffixes=None):
    """Every file under the folders, by its path from the root, with
    nothing that Python or pytest made."""
    found = []
    for folder in folders:
        for path in sorted(folder.rglob("*")):
            if not path.is_file() or "__pycache__" in path.parts or \
                    ".pytest_cache" in path.parts or path.suffix == ".pyc":
                continue
            if suffixes is None or path.suffix in suffixes:
                found.append(relative(path))
    return found


# Files.

def package_files():
    return {path.removeprefix("src/mindpalace/")
            for path in source_files(PACKAGE)}


def test_the_list_is_whole():
    assert len(MODULES) == 43 and len(TEMPLATES) == 18


def test_the_package_holds_no_file_off_the_list():
    off = sorted(package_files() - MODULES - TEMPLATES)
    assert off == [], f"in the package and on no list: {off}"


def test_the_package_holds_every_module_and_template_on_the_list():
    missing = sorted((MODULES | TEMPLATES) - package_files())
    assert missing == [], f"on the list and not in the package: {missing}"


# Names.

def is_dunder(name):
    return name.startswith("__") and name.endswith("__")


@cache
def package_modules():
    """Every module of the package, by its dotted name, with its path."""
    found = {}
    for path in sorted(PACKAGE.rglob("*.py")):
        parts = path.relative_to(PACKAGE.parent).with_suffix("").parts
        if parts[-1] == "__init__":
            parts = parts[:-1]
        found[".".join(parts)] = path
    return found


@cache
def tree(path):
    return ast.parse(Path(path).read_text(), filename=str(path))


def resolved(module, level, target):
    """The dotted name an import in module reaches, level packages up."""
    if not level:
        return target or ""
    known = package_modules()
    base = module.split(".")
    if known[module].name != "__init__.py":
        base = base[:-1]
    base = base[:len(base) - level + 1]
    return ".".join(base + ([target] if target else []))


@cache
def bindings(module):
    """What each name a module imports stands for: ("module", dotted name)
    or ("name", dotted name of its module, name)."""
    known = package_modules()
    found = {}
    for node in ast.walk(tree(known[module])):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname:
                    found[alias.asname] = ("module", alias.name)
                else:
                    top = alias.name.split(".")[0]
                    found[top] = ("module", top)
        elif isinstance(node, ast.ImportFrom):
            source = resolved(module, node.level, node.module)
            for alias in node.names:
                below = f"{source}.{alias.name}"
                found[alias.asname or alias.name] = (
                    ("module", below) if below in known
                    else ("name", source, alias.name))
    return found


def _constants(node):
    targets = node.targets if isinstance(node, ast.Assign) else [node.target]
    return [leaf.id for target in targets for leaf in ast.walk(target)
            if isinstance(leaf, ast.Name) and not is_dunder(leaf.id)]


@cache
def definitions():
    """Every name the package defines, by (module, qualified name), with
    its kind: a module's functions, classes and constants, and a class's
    methods and its constants in capitals."""
    found = {}
    for module, path in package_modules().items():
        for node in tree(path).body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                found[(module, node.name)] = "function"
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                for name in _constants(node):
                    found[(module, name)] = "constant"
            elif isinstance(node, ast.ClassDef):
                found[(module, node.name)] = "class"
                for inner in node.body:
                    if isinstance(inner, (ast.FunctionDef,
                                          ast.AsyncFunctionDef)):
                        if not is_dunder(inner.name):
                            found[(module, f"{node.name}.{inner.name}")] = \
                                "method"
                    elif isinstance(inner, (ast.Assign, ast.AnnAssign)):
                        for name in _constants(inner):
                            if name.isupper():
                                found[(module, f"{node.name}.{name}")] = \
                                    "constant"
    return found


@cache
def top_level(module):
    return {name for (where, name) in definitions()
            if where == module and "." not in name}


def origin(module, name, seen=frozenset()):
    """Where a name that module reaches is defined, following imports, or
    None when it is not the package's."""
    if module not in package_modules() or (module, name) in seen:
        return None
    if name in top_level(module):
        return (module, name)
    bound = bindings(module).get(name)
    if bound and bound[0] == "name":
        return origin(bound[1], bound[2], seen | {(module, name)})
    return None


def _bound(target):
    """The names an assignment's target binds, or fills by an item or an
    attribute."""
    if isinstance(target, (ast.Tuple, ast.List)):
        return {name for element in target.elts for name in _bound(element)}
    if isinstance(target, ast.Starred):
        return _bound(target.value)
    while isinstance(target, (ast.Subscript, ast.Attribute)):
        target = target.value
    return {target.id} if isinstance(target, ast.Name) else set()


class Uses(ast.NodeVisitor):
    """The names a module refers to, each with where it is referred to
    from: the qualified names of the definitions it sits inside. A name
    read inside an assignment that binds or fills that same name is not
    referred to, so a name that only defines itself again, or fills
    itself, is still used by nothing."""

    def __init__(self, module=None):
        self.module = module
        self.inside = []
        self.in_class = False
        self.names = []
        self.attributes = []
        self.defining = frozenset()

    def _assigned(self, node):
        targets = node.targets if isinstance(node, ast.Assign) else [
            node.target]
        outer = self.defining
        self.defining = outer | {name for target in targets
                                 for name in _bound(target)}
        self.generic_visit(node)
        self.defining = outer

    visit_Assign = visit_AugAssign = visit_AnnAssign = _assigned

    def _walk(self, node):
        if not self.inside:
            self.in_class = isinstance(node, ast.ClassDef)
            qualified = node.name
        elif len(self.inside) == 1 and self.in_class and not isinstance(
                node, ast.ClassDef):
            qualified = f"{self.inside[0]}.{node.name}"
        else:
            self.generic_visit(node)
            return
        self.inside.append(qualified)
        self.generic_visit(node)
        self.inside.pop()

    visit_FunctionDef = visit_AsyncFunctionDef = visit_ClassDef = _walk

    def visit_Name(self, node):
        if self.module and not isinstance(node.ctx, ast.Store) and \
                node.id not in self.defining:
            found = origin(self.module, node.id)
            if found:
                self.names.append((found, tuple(self.inside)))

    def visit_Attribute(self, node):
        if not isinstance(node.ctx, ast.Store):
            base = node.value
            if self.module and isinstance(base, ast.Name):
                bound = bindings(self.module).get(base.id)
                if bound and bound[0] == "module":
                    found = origin(bound[1], node.attr)
                    if found:
                        self.names.append((found, tuple(self.inside)))
            on_self = isinstance(base, ast.Name) and base.id in ("self",
                                                                  "cls")
            self.attributes.append((node.attr, tuple(self.inside), on_self))
        self.generic_visit(node)

    def visit_Call(self, node):
        function = node.func
        called = function.id if isinstance(function, ast.Name) else \
            function.attr if isinstance(function, ast.Attribute) else None
        if called in ("getattr", "hasattr", "setattr") and \
                len(node.args) >= 2 and \
                isinstance(node.args[1], ast.Constant) and \
                isinstance(node.args[1].value, str):
            self.attributes.append((node.args[1].value, tuple(self.inside),
                                    False))
        self.generic_visit(node)


@cache
def package_uses():
    """The names the package's code refers to, and the attributes it
    reads, by name, with where each is read."""
    names, attributes = set(), {}
    for module, path in package_modules().items():
        uses = Uses(module)
        uses.visit(tree(path))
        for found, inside in uses.names:
            if not (found[0] == module and found[1] in inside):
                names.add(found)
        for attribute, inside, on_self in uses.attributes:
            attributes.setdefault(attribute, []).append(
                (module, inside, on_self))
    return names, attributes


@cache
def surface_reads():
    """The attributes the tests and the evaluation set read."""
    found = set()
    for path in source_files(TESTS, EVAL_TESTS, EVALS, suffixes={".py"}):
        uses = Uses()
        uses.visit(tree(ROOT / path))
        found.update(attribute for attribute, _, _ in uses.attributes)
    return found


@cache
def taken_from_the_package():
    """The names the tests and the evaluation set take from the package
    itself: imported from it, or read off it by any name it is imported
    as."""
    found = set()
    for path in source_files(TESTS, EVAL_TESTS, EVALS, suffixes={".py"}):
        module = tree(ROOT / path)
        aliases = {alias.asname or alias.name for node in ast.walk(module)
                   if isinstance(node, ast.Import) for alias in node.names
                   if alias.name == "mindpalace"}
        for node in ast.walk(module):
            if isinstance(node, ast.ImportFrom) and not node.level and \
                    node.module == "mindpalace":
                found.update(alias.name for alias in node.names)
            elif isinstance(node, ast.Attribute) and isinstance(
                    node.value, ast.Name) and node.value.id in aliases:
                found.add(node.attr)
    return found


@cache
def exported():
    """What the package exports and a test or the evaluation set takes
    from it: an export nothing takes is used by nothing."""
    found = set()
    for node in tree(package_modules()["mindpalace"]).body:
        if isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id == "__all__"
                for target in node.targets):
            for element in node.value.elts:
                where = origin("mindpalace", element.value)
                if where and element.value in taken_from_the_package():
                    found.add(where)
    return found


@cache
def bases():
    """Each class of the package, by (module, name), with the classes of
    the package it derives from."""
    found = {}
    for module, path in package_modules().items():
        for node in tree(path).body:
            if not isinstance(node, ast.ClassDef):
                continue
            derived = set()
            for base in node.bases:
                where = None
                if isinstance(base, ast.Name):
                    where = origin(module, base.id)
                elif isinstance(base, ast.Attribute) and \
                        isinstance(base.value, ast.Name):
                    bound = bindings(module).get(base.value.id)
                    if bound and bound[0] == "module":
                        where = origin(bound[1], base.attr)
                if where:
                    derived.add(where)
            found[(module, node.name)] = derived
    return found


def family(cls):
    """A class with its ancestors and its descendants in the package."""
    known = bases()
    up, stack = set(), [cls]
    while stack:
        current = stack.pop()
        if current not in up:
            up.add(current)
            stack.extend(known.get(current, ()))
    down, grown = {cls}, True
    while grown:
        grown = False
        for current, derived in known.items():
            if current not in down and derived & down:
                down.add(current)
                grown = True
    return up | down


# The door and the store's port, whose operations are the surface the
# tests hold; an adapter's operation is the port's by its name.
DOOR = ("mindpalace.palace", "MindPalace")
PORT = (("mindpalace.store.port", "Store"),
        ("mindpalace.store.port", "Unit"))


@cache
def port_operations():
    return {name.split(".")[1] for (module, name), kind
            in definitions().items()
            if kind == "method" and (module, name.split(".")[0]) in PORT}


def on_the_surface(module, cls, method):
    return (module, cls) == DOOR or (module, cls) in PORT or (
        module.startswith("mindpalace.store.") and
        method in port_operations())


def unused(module):
    """The names a module defines that nothing uses, each described."""
    names, attributes = package_uses()
    found = []
    for (where, name), kind in sorted(definitions().items()):
        if where != module:
            continue
        if "." not in name:
            if (where, name) not in names and (where, name) not in exported():
                found.append(f"{name}, a {kind}")
            continue
        cls, member = name.split(".", 1)
        relatives = family((where, cls))
        if any(not (reader == where and name in inside)
               and (not on_self or inside and (reader, inside[0])
                    in relatives)
               for reader, inside, on_self in attributes.get(member, [])):
            continue
        if on_the_surface(where, cls, member) and member in surface_reads():
            continue
        found.append(f"{name}, a {kind}")
    return found


def test_the_names_are_read_from_the_package():
    assert {"mindpalace", "mindpalace.palace", "mindpalace.store.port",
            "mindpalace.logic.periods"} <= set(package_modules())
    assert len(definitions()) > 500


@pytest.mark.parametrize("module", sorted(package_modules()))
def test_every_name_a_module_defines_is_used(module):
    found = unused(module)
    assert found == [], f"{module} defines what nothing uses: {found}"


# Carried files.

CARRIED = {
    "session_fixtures.py", "correction_session_fixtures.py",
    "rollup_period_fixtures.py", "shared_support.py",
    "context_sample.txt", "retrieve_sample.txt", "rollup_week_blocks.txt",
    "select_blocks.txt",
    "test_consolidation_per_session.py", "test_context_layout.py",
    "test_encrypted_at_rest.py", "test_extract_scheduled_and_dated.py",
    "test_interface.py", "test_key_form_and_secrecy.py",
    "test_message_ids.py", "test_open_and_close.py",
    "test_read_messages.py", "test_retrieve_schema.py",
    "test_rollup_max_tasks.py", "test_settings_read_and_set.py",
    "test_task_queue.py", "test_tasks_listed.py"}


def carried_files():
    """The test files carried from the earlier package, as data and
    through the door alone, with the fixtures they came with."""
    return [path for path in source_files(TESTS)
            if path.removeprefix("tests/mindpalace/") in CARRIED
            or path == "tests/mindpalace/conftest.py"]


# A statement in capitals, as SQL is written here, or in any case. In any
# case a query is held to its strict shape, a list of columns and then
# FROM, or * or count(, since the fixtures hold "select" as a name, a step
# such as "select 1", and "from" as a word.
SQL = re.compile(
    r"\bSELECT\b[^;]*?\bFROM\s+\w+"
    r"|\bSELECT\s+\d"
    r"|(?i:\bSELECT\s+(?:DISTINCT\s+)?[\w.*,()]+(?:\s*,\s*[\w.*()]+)*"
    r"\s+FROM\s+\w+)"
    r"|(?i:\bSELECT\s+(?:\*|count\())"
    r"|(?i:\bINSERT\s+(?:OR\s+\w+\s+)?INTO\b)"
    r"|(?i:\bUPDATE\s+\w+\s+SET\b)"
    r"|(?i:\bDELETE\s+FROM\b)"
    r"|(?i:\b(?:CREATE|DROP)\s+(?:TEMP\s+|UNIQUE\s+|VIRTUAL\s+)?"
    r"(?:TABLE|INDEX|TRIGGER|VIEW)\b)"
    r"|(?i:\bPRAGMA\s+\w+)"
    r"|(?i:\bBEGIN\s+(?:IMMEDIATE|DEFERRED|EXCLUSIVE)\b)"
    r"|(?i:\b(?:SAVEPOINT|ROLLBACK\s+TO|RELEASE)\s+\w+)")


def _earlier(name):
    return name in EARLIER_TESTS or name in EARLIER_MODULES or any(
        name.startswith(f"{module}.") for module in EARLIER_MODULES)


def what_a_carried_file_holds(path):
    """The SQL a carried file holds, and what it imports of the earlier
    layout, each described. A string that names an earlier module, alone
    or relative to the package, or the inspection, is caught whatever call
    it is given to, so that no importer or getattr by another name passes."""
    text = (ROOT / path).read_text()
    if not path.endswith(".py"):
        return [f"SQL: {found.group()!r}" for found in SQL.finditer(text)]
    found = []
    for node in ast.walk(tree(ROOT / path)):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            found += [f"SQL, line {node.lineno}: {sql.group()!r}"
                      for sql in SQL.finditer(node.value)]
            value = node.value
            if _earlier(value) or value.startswith(".") and _earlier(
                    f"mindpalace{value}"):
                found.append(f"line {node.lineno} names {value}")
            elif value == "_query":
                found.append(f"SQL, line {node.lineno}: the inspection")
        elif isinstance(node, ast.Attribute) and node.attr == "_query":
            found.append(f"SQL, line {node.lineno}: the inspection")
        elif isinstance(node, ast.Import):
            found += [f"line {node.lineno} imports {alias.name}"
                      for alias in node.names if _earlier(alias.name)]
        elif isinstance(node, ast.ImportFrom) and not node.level:
            names = [node.module] + [f"{node.module}.{alias.name}"
                                     for alias in node.names]
            found += [f"line {node.lineno} imports {name}"
                      for name in names if _earlier(name)]
    return found


def test_the_carried_files_are_found():
    assert len(carried_files()) >= 20


@pytest.mark.parametrize("path", carried_files())
def test_a_carried_file_holds_no_sql_and_nothing_of_the_earlier_layout(
        path):
    found = what_a_carried_file_holds(path)
    assert found == [], f"{path} holds what a carried file may not: {found}"


# The door.

@cache
def door_private_parts():
    """The door's private names, its own and its module's, and those of
    them that other parts of the package also define."""
    known = package_modules()
    module = tree(known["mindpalace.palace"])
    private = set()
    for node in module.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef,
                             ast.ClassDef)):
            private.add(node.name)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            private.update(_constants(node))
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            private.update(alias.asname or alias.name.split(".")[0]
                           for alias in node.names)
        if isinstance(node, ast.ClassDef) and node.name == DOOR[1]:
            for inner in ast.walk(node):
                if isinstance(inner, (ast.FunctionDef,
                                      ast.AsyncFunctionDef)):
                    private.add(inner.name)
                elif isinstance(inner, ast.Attribute) and isinstance(
                        inner.ctx, ast.Store):
                    private.add(inner.attr)
    private = {name for name in private
               if name.startswith("_") and not is_dunder(name)}
    elsewhere = set()
    for name, path in known.items():
        if name == "mindpalace.palace":
            continue
        for node in ast.walk(tree(path)):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef,
                                 ast.ClassDef)):
                elsewhere.add(node.name)
            elif isinstance(node, ast.Attribute) and isinstance(
                    node.ctx, ast.Store):
                elsewhere.add(node.attr)
            elif isinstance(node, ast.Name) and isinstance(
                    node.ctx, ast.Store):
                elsewhere.add(node.id)
    return private - DOOR_SEAMS, private & elsewhere


REACHED = re.compile(r"([\w.]+)\.(_\w+)\b")


def palaces(module):
    """The names a file binds to a palace it opens, by assignment or by a
    with block, whatever they are called."""
    def opens(value):
        return isinstance(value, ast.Call) and "MindPalace" in (
            getattr(value.func, "id", None),
            getattr(value.func, "attr", None))
    found = set()
    for node in ast.walk(module):
        if isinstance(node, ast.Assign) and opens(node.value):
            found.update(target.id for target in node.targets
                         if isinstance(target, ast.Name))
        elif isinstance(node, ast.withitem) and opens(
                node.context_expr) and isinstance(node.optional_vars,
                                                  ast.Name):
            found.add(node.optional_vars.id)
    return found


def reaches(base, name, bound=frozenset()):
    """Whether base.name reaches the door: a private name of the door's
    alone, or one other parts share on what is named as the palace or is
    bound to one."""
    private, shared = door_private_parts()
    if name not in private:
        return False
    return name not in shared or base in bound or \
        base.rsplit(".", 1)[-1].endswith("palace")


def _owner(node):
    """What an item is taken from: vars(x) and x.__dict__ are x's."""
    if isinstance(node, ast.Call) and getattr(node.func, "id", None) == \
            "vars" and len(node.args) == 1:
        return node.args[0]
    if isinstance(node, ast.Attribute) and node.attr == "__dict__":
        return node.value
    return node


def what_a_file_reaches(path):
    """Each private part of the door a file reaches: as an attribute, as
    a string given to any call, getattr's and attrgetter's among them, as
    an item of the palace's own dictionary, or written in a string as
    palace._name."""
    found = []
    module = tree(ROOT / path)
    bound = palaces(module)
    for node in ast.walk(module):
        if isinstance(node, ast.Attribute) and reaches(
                ast.unparse(node.value), node.attr, bound):
            found.append(f"line {node.lineno}: {node.attr}")
        elif isinstance(node, ast.Call):
            for place, argument in enumerate(node.args):
                if isinstance(argument, ast.Constant) and isinstance(
                        argument.value, str) and reaches(
                        ast.unparse(node.args[0]) if place == 1 else "",
                        argument.value, bound):
                    found.append(f"line {node.lineno}: {argument.value}")
        elif isinstance(node, ast.Subscript) and isinstance(
                node.slice, ast.Constant) and isinstance(
                node.slice.value, str) and reaches(
                ast.unparse(_owner(node.value)), node.slice.value, bound):
            found.append(f"line {node.lineno}: {node.slice.value}")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            found += [f"line {node.lineno}: {name}" for base, name
                      in REACHED.findall(node.value)
                      if reaches(base, name, bound)]
        elif isinstance(node, ast.ImportFrom) and \
                node.module == "mindpalace.palace":
            private, _ = door_private_parts()
            found += [f"line {node.lineno}: {alias.name}"
                      for alias in node.names if alias.name in private]
    return found


def test_the_doors_private_parts_are_found():
    private, shared = door_private_parts()
    assert {"_store", "_lock", "_writing", "_reading", "_check_id"} <= \
        private
    assert not DOOR_SEAMS & private
    assert "_reading" in shared


@pytest.mark.parametrize("path", source_files(
    TESTS, EVAL_TESTS, EVALS, suffixes={".py"}))
def test_a_test_reaches_no_private_part_of_the_door(path):
    found = what_a_file_reaches(path)
    assert found == [], f"{path} reaches the door's private parts: {found}"


# Labels.

# A ruling's label is one or two letters and a number, perhaps with a
# space between. One capital and a number is told from a fixture's name,
# such as a session's or a day's, only by where it stands: after the word
# ruling, in either case, or at the head of a parenthesis. The series
# whose first letter is A and whose second is up to J is a label wherever
# it stands, in lower case too, and inside a longer word in capitals. A
# behaviour's ID is its area and a number, in either case, and a slice's
# number is in figures or in words. The port names its operations and
# numbers none, so an operation by its number, or numbers of the port,
# are the plan's.
LABEL = r"(?:A[A-Z]|[A-Z])\s?\d{1,3}"
NUMBERS = ("one", "two", "three", "four", "five", "six", "seven", "eight",
           "nine", "ten", "eleven", "twelve", "thirteen", "fourteen",
           "fifteen", "sixteen", "seventeen", "eighteen", "nineteen",
           "twenty")
ORDINALS = ("first", "second", "third", "fourth", "fifth", "sixth",
            "seventh", "eighth", "ninth", "tenth", "eleventh", "twelfth",
            "thirteenth", "fourteenth", "fifteenth", "sixteenth",
            "seventeenth", "eighteenth", "nineteenth", "twentieth")
CITED = re.compile(
    rf"(?i:\brulings?\b[\s:,(]*{LABEL}\b)"
    rf"|\({LABEL}(?=[,;)]|\s+(?:and|to)\s)"
    r"|(?<![A-Z])A[A-J]\s?\d{1,3}(?!\d)"
    r"|(?i:\ba[a-j]\s?\d{1,3}\b)"
    r"|(?i:\b(?:REC|SEG|KND|VAL|COR|PRO|ROL|CTX|RET|NAM|SET|QUE|KEY|ERR|INV)"
    r"[\s-]\d{1,3}\b)"
    rf"|(?i:\bslices?[\s-]+(?:\d+|{'|'.join(NUMBERS)})\b)"
    rf"|(?i:\b(?:{'|'.join(ORDINALS)})\s+slices?\b)"
    r"|(?i:\boperations?\s+\d+\b)"
    r"|(?i:\b\d+(?:\s*(?:to|and|-|–)\s*\d+)?\s+of\s+the\s+port\b)")

# The tokens of Python's source that hold prose.
_PROSE = {tokenize.COMMENT, tokenize.STRING} | {
    getattr(tokenize, name) for name in ("FSTRING_MIDDLE", "TSTRING_MIDDLE")
    if hasattr(tokenize, name)}


def prose(path):
    """The text of a file that could cite a label: all of it, or a
    module's comments and strings alone, so that a name in code, such as
    a fixture's, is never read as one."""
    text = (ROOT / path).read_text(errors="replace")
    if not path.endswith(".py"):
        return text
    tokens = tokenize.generate_tokens(io.StringIO(text).readline)
    return "\n".join(token.string for token in tokens
                     if token.type in _PROSE)


def cited(path):
    return [found.group() for found in CITED.finditer(prose(path))]


def test_the_files_that_could_cite_a_label_are_found():
    found = source_files(PACKAGE, TESTS, EVALS, EVAL_TESTS)
    assert "src/mindpalace/prompts/extract.txt" in found
    assert "tests/mindpalace/test_no_stray.py" in found
    assert any(path.startswith("evals/cases/") for path in found)


@pytest.mark.parametrize("path", source_files(
    PACKAGE, TESTS, EVALS, EVAL_TESTS))
def test_no_label_of_a_ruling_behaviour_or_slice_is_cited(path):
    found = cited(path)
    assert found == [], f"{path} cites {found}"
