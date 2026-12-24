"""Every use case that changes what a read of the App's returns announces
it through the Notice port, once the change is made (the Notice
port, src/theophilus/ports/notices.py).

The use cases are found by scanning theophilus.use_cases: each module's
function of its own name takes the Notice port, and has a scenario here
that runs it against the fakes. A use case added later fails here until it
takes the port and its scenario is written, so that what it announces is
decided, not forgotten. Each scenario records, in one order, every change
made through the memory's port or User settings and every announcement,
and the order shows that each change is announced after it is made, so
that a read begun once the notice is heard holds it."""

import importlib
import inspect
import pkgutil
import types
from datetime import date, datetime, timedelta, timezone

import pytest

import theophilus.use_cases
from fakes import FakeFiles, FakeMemory, FakeNotices, FakeProvider
from theophilus.ports.memory import Attachment, Message, Parties
from theophilus.ports.notices import KINDS, UNHEARD, Notices
from theophilus.ports.provider import Answer, CallFailed, Reply, Unavailable
from theophilus.use_cases.chat_turn import AlreadySent, chat_turn
from theophilus.use_cases.first_words import NothingSaid, first_words
from theophilus.use_cases.forgetting import forgetting
from theophilus.use_cases.memory_task import memory_task
from theophilus.use_cases.naming import NameRefused, naming
from theophilus.use_cases.wrap_up import wrap_up

AT = datetime(2026, 12, 12, 21, 0, tzinfo=timezone(timedelta(hours=8)))
NAMES = Parties(agent="Lark", user="Ana Lima")

# The members of the memory's port that change what a read returns, and
# how each says it changed nothing.
CHANGES = ("record_message", "set_parties", "begin_consolidation",
           "complete_task", "fail_task", "retry_consolidation")


class Spied:
    """The fake memory, with each change made through it kept in said, in
    order with the announcements: a message recorded again, which comes
    back as it was held, is no change."""

    def __init__(self, memory, said):
        self._memory = memory
        self._said = said

    def __getattr__(self, name):
        found = getattr(self._memory, name)
        if name not in CHANGES:
            return found

        def changing(*args, **kwargs):
            result = found(*args, **kwargs)
            if name != "record_message" or result.created:
                self._said.append(("change", name))
            return result
        return changing


class Arranged:
    """The fakes for one scenario, and what was said in it, in order."""

    def __init__(self, replies=(), answers=()):
        self.said = []
        self.raw = FakeMemory()
        self.memory = Spied(self.raw, self.said)
        self.provider = FakeProvider(replies, answers)
        self.files = FakeFiles()
        self.notices = FakeNotices()
        self.notices.watch(lambda kind: self.said.append(("notice", kind)))
        self.minutes = iter(range(999))
        self.sessions = iter(f"session-{n}" for n in range(1, 99))

    def clock(self):
        return AT + timedelta(minutes=next(self.minutes))

    def new_session(self):
        return next(self.sessions)

    def chat(self, text="Plan Florence.", conversation_id="m-1"):
        return chat_turn(text, conversation_id, memory=self.memory,
                         provider=self.provider, names=lambda: NAMES,
                         new_session=self.new_session, clock=self.clock,
                         notices=self.notices)

    def first(self, names=lambda: NAMES):
        return first_words(memory=self.memory, provider=self.provider,
                           names=names, new_session=self.new_session,
                           clock=self.clock, notices=self.notices)

    def name(self, parties=NAMES):
        saved = []

        def save(given):
            saved.append(given)
            self.said.append(("change", "save_names"))
        naming(parties, memory=self.memory, save_names=save,
               notices=self.notices)
        return saved

    def wrap(self, session):
        wrap_up(session, memory=self.memory, notices=self.notices)

    def task(self):
        return memory_task(memory=self.memory, provider=self.provider,
                           notices=self.notices)

    def forget(self):
        return forgetting(memory=self.memory, files=self.files,
                          clock=lambda: AT + timedelta(days=2),
                          notices=self.notices)


def change(name):
    return ("change", name)


def notice(kind):
    return ("notice", kind)


# The scenarios, one for each use case, and for its paths.

def chat_turn_scenarios():
    answered = Arranged([Reply("Five days, then.", 900, 200000)])
    answered.chat()
    yield "a message answered", answered.said, [
        change("record_message"), notice("message"), notice("reply_begun"),
        change("record_message"), notice("message")]

    failed = Arranged([Unavailable("down"), Reply("Here.", 1, 2)])
    with pytest.raises(Unavailable):
        failed.chat()
    yield "a message whose provider failed", failed.said, [
        change("record_message"), notice("message"), notice("reply_begun")]
    failed.said.clear()
    failed.chat()
    yield "the same message sent again, not recorded again", failed.said, [
        notice("reply_begun"), change("record_message"), notice("message")]

    empty = Arranged([Reply("   ")])
    empty.chat()
    yield "an empty reply, never recorded", empty.said, [
        change("record_message"), notice("message"), notice("reply_begun")]

    twice = Arranged([Reply("Booked.")])
    twice.chat()
    twice.said.clear()
    with pytest.raises(AlreadySent):
        twice.chat()
    yield "a message sent after its reply, refused", twice.said, []


def first_words_scenarios():
    said = Arranged([Reply("Hello Ana, I'm Lark.")])
    said.first()
    yield "the first words recorded", said.said, [
        notice("reply_begun"), change("record_message"), notice("message")]

    empty = Arranged([Reply(" ")])
    with pytest.raises(NothingSaid):
        empty.first()
    yield "first words that were empty", empty.said, [notice("reply_begun")]

    held = Arranged()
    held.raw.record_message(Message("session-0", AT, "user", "Hi.", "m-0"))
    assert held.first() is None
    yield "a memory that holds a message", held.said, []


def naming_scenarios():
    named = Arranged()
    named.name()
    yield "the names confirmed", named.said, [
        change("set_parties"), change("save_names"), notice("names")]

    refused = Arranged()
    with pytest.raises(NameRefused):
        refused.name(Parties(agent="Lark", user=" "))
    yield "a name refused", refused.said, []


def wrap_up_scenarios():
    open_ = Arranged([Reply("Booked.")])
    open_.raw.set_parties(NAMES)
    open_.chat()
    session = open_.raw.open_session()
    open_.said.clear()
    open_.wrap(session)
    yield "a session wrapped up", open_.said, [
        change("begin_consolidation"), notice("session")]


def memory_task_scenarios():
    done = Arranged(answers=[Answer("{}")])
    done.raw.add_task("Extract.")
    done.task()
    yield "a task answered", done.said, [
        change("complete_task"), notice("memory")]

    failed = Arranged(answers=[CallFailed("the call failed")])
    failed.raw.add_task("Extract.")
    failed.task()
    yield "a task whose call failed", failed.said, [
        change("fail_task"), notice("memory")]

    released = Arranged(answers=[Unavailable("down")])
    released.raw.add_task("Extract.")
    with pytest.raises(Unavailable):
        released.task()
    yield "a task released, pending as it was", released.said, []

    none = Arranged()
    assert none.task() is False
    yield "no task pending", none.said, []


def forgetting_scenarios():
    # An attachment no message names is in no read of the App's, so its
    # forgetting changes nothing a read returns, and announces nothing.
    old = Arranged()
    path = old.files.store([b"Hi."], "0123456789abcdef", "txt",
                           date(2026, 12, 12))
    old.raw.record_attachment(Attachment("0123456789abcdef", "sent", path,
                                         "notes.txt", "text/plain", 3, AT))
    assert old.forget() == 1 and old.files.removed == [path]
    yield "an attachment forgotten, and its file removed", old.said, []

    none = Arranged()
    assert none.forget() == 0
    yield "nothing to forget", none.said, []


SCENARIOS = {"chat_turn": chat_turn_scenarios,
             "first_words": first_words_scenarios,
             "naming": naming_scenarios, "wrap_up": wrap_up_scenarios,
             "memory_task": memory_task_scenarios,
             "forgetting": forgetting_scenarios}


def use_cases(modules=None):
    """Every use case, by its module's name: the function of that name in
    each module of theophilus.use_cases, or in the modules given."""
    if modules is None:
        modules = [importlib.import_module(f"theophilus.use_cases.{each.name}")
                   for each in pkgutil.iter_modules(
                       theophilus.use_cases.__path__)]
    return {module.__name__.rpartition(".")[2]:
            getattr(module, module.__name__.rpartition(".")[2], None)
            for module in modules}


def undecided(found):
    """Each use case of found that does not take the Notice port as the
    others do, or whose announcements no scenario here decides, each with
    why."""
    problems = []
    for name, function in sorted(found.items()):
        if not callable(function):
            problems.append(f"{name}: no function of its own name")
            continue
        given = inspect.signature(function).parameters.get("notices")
        if given is None or given.kind is not inspect.Parameter.KEYWORD_ONLY \
                or given.default is not UNHEARD or \
                given.annotation not in (Notices, "Notices"):
            problems.append(f"{name}: does not take the Notice port")
        if name not in SCENARIOS:
            problems.append(f"{name}: what it announces is not decided")
    return problems


def test_the_use_cases_are_found_by_scanning():
    assert {"chat_turn", "first_words", "naming", "wrap_up",
            "memory_task", "forgetting"} <= set(use_cases())


def test_each_use_case_takes_the_notice_port_and_has_its_scenarios():
    assert undecided(use_cases()) == []


def test_a_use_case_added_later_without_the_port_is_found():
    """A module of the use cases' kind, as one added later would be: the
    scanner finds it, and it is undecided until it takes the port and has
    its scenarios."""
    module = types.ModuleType("theophilus.use_cases.scheduled_prompt")

    def scheduled_prompt(prompt, *, memory):
        memory.record_message(prompt)
    module.scheduled_prompt = scheduled_prompt
    assert set(use_cases([module])) == {"scheduled_prompt"}
    assert undecided(use_cases([module])) == [
        "scheduled_prompt: does not take the Notice port",
        "scheduled_prompt: what it announces is not decided"]

    def with_port(prompt, *, memory, notices: Notices = UNHEARD):
        memory.record_message(prompt)
    module.scheduled_prompt = with_port
    assert undecided(use_cases([module])) == [
        "scheduled_prompt: what it announces is not decided"]


@pytest.mark.parametrize("name", sorted(SCENARIOS))
def test_each_change_is_announced_once_it_is_made(name):
    for what, said, wanted in SCENARIOS[name]():
        assert said == wanted, what


@pytest.mark.parametrize("name", sorted(SCENARIOS))
def test_no_change_goes_unannounced(name):
    """Whatever the scenario, every change is followed by a notice before
    the use case returns, and every notice is of a kind the port names."""
    for what, said, _ in SCENARIOS[name]():
        changed = False
        for step, word in said:
            if step == "change":
                changed = True
            else:
                assert word in KINDS, what
                changed = False
        assert not changed, f"{what}: a change goes unannounced"


def test_a_use_case_given_no_notices_announces_to_none():
    assert UNHEARD.announce("message") == 0
    reply = chat_turn("Plan.", "m-1", memory=FakeMemory(),
                      provider=FakeProvider([Reply("Done.")]),
                      names=lambda: NAMES, new_session=lambda: "s-1",
                      clock=lambda: AT)
    assert reply.text == "Done."


def test_the_fake_and_the_board_satisfy_the_port():
    from theophilus.notices import NoticeBoard
    for given in (FakeNotices(), NoticeBoard(first=0), UNHEARD):
        assert isinstance(given, Notices)
        assert inspect.signature(type(given).announce) == \
            inspect.signature(Notices.announce)
