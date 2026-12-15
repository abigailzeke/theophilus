// The line on a request of a run started
// under the setting must not state as fact that the provider's own checks
// held the command back. Guardrails cannot tell a request Claude Code sent
// from one a program of the agent's sent to the permission tool
// (docs/theophilus.md, 8.1, first bullet), and in such a run the agent's
// `curl` runs unasked, so it can send one with any command it likes. Such a
// request carries every_shell_command true and is shown with this line, so
// the App would tell the user that the provider's checks stopped a command
// the provider never ran. What the field does know is true and is enough:
// the run was started with the setting on, so it can be allowed once and
// not always.

import { describe, expect, it } from 'vitest'
import { plain } from '../../src/lib/grants'
import { sentenceOf, type LogEntry } from '../../src/lib/log'
import { W } from '../../src/lib/words'

function waiting(): LogEntry {
  return {
    id: 1,
    time: '2026-12-11T20:10:05.123+08:00',
    level: 'info',
    component: 'guardrails',
    name: 'waiting',
    message_id: 'm-1',
    session: null,
    task: null,
    duration_ms: null,
    outcome: null,
    repeated: 1,
    last_time: null,
    fields: [
      ['tool', 'Bash'],
      ['command', 'echo hi'],
      ['run_under_setting', true],
    ],
  }
}

describe('a request of a run started under the setting', () => {
  it('is not said to have been held back by the provider as a fact', () => {
    expect(W.request.underSetting).not.toContain('the provider’s own checks held this command back')
  })

  it('is not logged as held back by the provider as a fact', () => {
    expect(plain(sentenceOf(waiting()))).not.toContain('as the provider’s own checks held it back')
  })
})
