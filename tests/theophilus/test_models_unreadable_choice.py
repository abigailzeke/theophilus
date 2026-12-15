"""The models: a choice that cannot be read, and a role held as null."""

import json

from fakes import ATTEMPTS, FakeMemory
from test_claude_code_models import PROMPT, SCHEMA, Runner
from theophilus.adapters.outbound.claude_code import ClaudeCodeProvider
from theophilus.ports.provider import CONVERSATION
from theophilus.use_cases.memory_task import memory_task
from theophilus.user_settings import FILE_NAME, SettingsUnreadable, \
    UserSettings


def test_a_memory_task_whose_model_choice_cannot_be_read_is_not_failed(
        tmp_path):
    """A memory prompt reads the user's choice as it starts, and a Settings
    file that cannot be read raises SettingsUnreadable out of background(),
    which the Memory task counts as a failed call: after ATTEMPTS of them the
    task is failed, and the session it belongs to is one the memory could not
    take in. A choice that cannot be read is a call never made, and should
    release the task, as Unavailable does, with no attempt counted."""

    def unreadable():
        raise SettingsUnreadable(tmp_path / FILE_NAME, "is not JSON")

    memory = FakeMemory()
    memory.add_task(PROMPT, SCHEMA)
    provider = ClaudeCodeProvider(Runner(), chosen_models=unreadable)
    for _ in range(ATTEMPTS):
        try:
            memory_task(memory=memory, provider=provider)
        except Exception:
            pass
    [task] = memory.tasks
    assert task.state != "failed"
    assert task.attempts == 0


def test_a_role_held_as_null_in_the_settings_file_reads_as_default(tmp_path):
    """Each role is "a model's name or nothing". A file whose
    models member holds a role as null, the JSON for nothing, as a user
    setting a role back to Default by hand would write it, cannot be read,
    and Theophilus then refuses to start."""
    (tmp_path / FILE_NAME).write_text(json.dumps({
        "version": 1, "names": None, "mcp_servers": [], "grants": [],
        "models": {CONVERSATION: None}}), encoding="utf-8")
    assert UserSettings(tmp_path).read().models == {}
