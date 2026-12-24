// The setting that allows every shell command: the line beside it states its
// risk, what the provider's own checks still ask while it is on and what they
// do not see, as real runs found them, and that a change does not affect a
// reply already being written; a shell request of a run started under it
// offers "Allow" and "Deny" alone, and says why; nothing is ever said to be
// allowed by the setting; and the log says what each run read as it started.

import { createApp, h, nextTick, shallowRef } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import PermissionRequest from '../../src/components/PermissionRequest.vue'
import { plain } from '../../src/lib/grants'
import { sentenceOf, type LogEntry, type LogValue } from '../../src/lib/log'
import type { Shown } from '../../src/lib/store'
import { W } from '../../src/lib/words'
import { fake, request } from './fake'
import { named } from './named'

let held = false

// The server's other routes answer as a fresh install's do.
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  return {
    api: {
      ...fake().api,
      grants: async () => ({ ok: true, data: { grants: [], every_shell_command: held } }),
      everyShellCommand: async (on: boolean) => {
        held = on
        return { ok: true, data: { every_shell_command: on } }
      },
      removeGrant: async () => ({ ok: false, kind: 'unreachable' }),
    },
    // The agent's portrait beside its words in a request reads the photo's
    // version from the names: there is none. Settings reads the week's
    // usage: there is none either.
    store: { state: { names: null }, photoFailure: { version: null }, drawnPercent: () => null },
  }
})

const flush = async () => {
  for (let round = 0; round < 5; round += 1) {
    await new Promise((resolve) => setTimeout(resolve, 0))
    await nextTick()
  }
}

// The line, word for word.
const LINE =
  'The agent runs shell commands without asking. ' +
  'A command can read, change or send any data your account can access, and content the agent reads, such as a web page, can instruct it to run one. ' +
  'Built-in checks still ask before a few destructive commands, but do not catch every case. ' +
  'Takes effect from the next reply.'

async function settings(on: boolean) {
  held = on
  const { default: SettingsPanel } = await import('../../src/components/SettingsPanel.vue')
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp(SettingsPanel, { names: named({ agent: 'Agent', user: 'User' }) })
  app.mount(root)
  await flush()
  return { root, app }
}

const text = (root: HTMLElement) => (root.textContent ?? '').replace(/\s+/g, ' ')

afterEach(() => {
  document.body.innerHTML = ''
})

describe('the line beside the setting', () => {
  it('is one line, the same whether the setting is off or on', async () => {
    for (const on of [false, true]) {
      const { root, app } = await settings(on)
      // The warning, and under it when a change takes effect: two blocks
      // of one line.
      const lines = [...root.querySelectorAll('[data-testid=shell-risk]')].map((line) =>
        [...line.querySelectorAll('#shell-warning, #shell-change')].map((block) => (block.textContent ?? '').replace(/\s+/g, ' ').trim()).join(' '),
      )
      const switched = root.querySelector('[data-testid=every-shell-command]')?.getAttribute('aria-checked')
      app.unmount()
      expect(switched).toBe(on ? 'true' : 'false')
      expect(lines).toEqual([LINE])
    }
  })

  it('stays the same after the switch is turned on, and says nothing more', async () => {
    const { root, app } = await settings(false)
    const before = text(root)
    ;(root.querySelector('[data-testid=every-shell-command]') as HTMLButtonElement).click()
    await flush()
    const after = text(root)
    app.unmount()
    expect(held).toBe(true)
    expect(after.replace(W.settings.shell + W.settings.on, W.settings.shell + W.settings.off)).toBe(before)
  })

  it('says what the checks still ask, a plain command, and what they do not see', () => {
    expect(W.settings.risk).toBe('The agent runs shell commands without asking. A command can read, change or send any data your account can access, and content the agent reads, such as a web page, can instruct it to run one.')
    expect(W.settings.checks).toContain('Built-in checks still ask before a few destructive commands')
    expect(W.settings.checks).toContain('before a few destructive commands, but')
    expect(W.settings.checks).toContain('but do not catch every case.')
    expect(W.settings.change).toBe('Takes effect from the next reply.')
    // What was said before, and is no longer true: that every shell
    // command runs unasked, that every write to a protected file asks, and
    // that a change waits for the next message.
    expect(Object.keys(W.settings)).not.toContain('whileOn')
    expect(Object.keys(W.settings)).not.toContain('fromNext')
    expect(W.settings.checks).not.toContain('only the built-in checks')
  })
})

describe('a shell request of a run started under the setting', () => {
  function mount(shown: Shown) {
    const root = document.createElement('div')
    document.body.append(root)
    const current = shallowRef(shown)
    const app = createApp({ render: () => h(PermissionRequest, { shown: current.value, more: 0, agent: 'Agent', now: 0, onAnswer: () => {} }) })
    app.mount(root)
    return { root, app }
  }

  // As the server lists one, from a run of the whole path.
  const UNDER = {
    ...request('r1', []),
    input: { command: 'rm -rf /Users/sample/Theophilus', description: 'Remove the folder' },
    run_under_setting: true,
  }

  it('comes with no grant on offer, and shows Deny and Allow alone', async () => {
    const { store, world } = fake()
    world.permissions = [UNDER]
    await store.readPermissions()
    const [shown] = store.state.requests
    expect(shown.offered).toBe(false)
    const { root, app } = mount(shown)
    await nextTick()
    const answers = [...root.querySelectorAll('button')].map((button) => button.textContent?.trim())
    const always = root.querySelector('[data-testid=answer-always]')
    app.unmount()
    expect(always).toBeNull()
    expect(answers).toEqual([W.request.deny, W.request.allow])
  })

  it('says in one line that it came all the same, and why it offers no Always allow', async () => {
    const { store, world } = fake()
    world.permissions = [UNDER]
    await store.readPermissions()
    const { root, app } = mount(store.state.requests[0])
    await nextTick()
    const lines = [...root.querySelectorAll('[data-testid=request-under-setting]')].map((line) => line.textContent?.trim())
    app.unmount()
    expect(lines).toEqual([
      '“Allow all shell commands” is on, but this request still needs your answer. Always allow is not available for it.',
    ])
    expect(W.request.underSetting).toBe(lines[0])
  })

  it('says nothing of the kind for any other request', async () => {
    for (const given of [request('r2', []), request('r3', [{ tool: 'Bash', family: 'git' }])]) {
      const { store, world } = fake()
      world.permissions = [given]
      await store.readPermissions()
      const { root, app } = mount(store.state.requests[0])
      await nextTick()
      const line = root.querySelector('[data-testid=request-under-setting]')
      app.unmount()
      expect(given.run_under_setting).toBe(false)
      expect(line).toBeNull()
    }
  })

  it('keeps the fact as the stream tells it', async () => {
    const { store, world } = fake()
    world.steps.push(async (_message, _text, handlers) => {
      handlers.started?.()
      handlers.permission?.(UNDER)
      return new Promise(() => {})
    })
    store.send('Tidy up')
    await new Promise((resolve) => setTimeout(resolve, 0))
    await nextTick()
    expect(store.state.requests.map((shown) => shown.request.run_under_setting)).toEqual([true])
  })
})

describe('what is said of a request', () => {
  it('never says one was allowed by the setting', () => {
    expect(Object.keys(W.settled)).not.toContain('bySetting')
    expect(Object.values(W.settled).filter((said) => typeof said === 'string' && said.includes('setting'))).toEqual([])
  })
})

function entry(name: string, fields: Record<string, LogValue>): LogEntry {
  return {
    id: 1,
    time: '2026-12-11T18:40:05.123+08:00',
    level: 'info',
    component: 'guardrails',
    name,
    message_id: 'm-1',
    session: null,
    task: null,
    duration_ms: null,
    outcome: null,
    repeated: 1,
    last_time: null,
    fields: Object.entries(fields),
  }
}

const says = (name: string, fields: Record<string, LogValue>) => plain(sentenceOf(entry(name, fields)))

describe('the log', () => {
  it('says what each run read as it started', () => {
    expect(says('setting_read', { every_shell_command: true })).toBe(
      'The agent started with “Allow all shell commands” on. It runs shell commands without asking, but asks you about any that built-in checks hold back, with Allow and Deny only.',
    )
    expect(says('setting_read', { every_shell_command: false })).toBe('The agent started with “Allow all shell commands” off.')
    expect(says('setting_read', {})).toBe('The agent started. Whether “Allow all shell commands” was on is unknown.')
  })

  it('says a request of a run under the setting as such, and no more', () => {
    expect(says('waiting', { tool: 'Bash', command: 'rm -rf build', run_under_setting: true })).toBe(
      'Asked you whether the agent may run the shell command rm -rf build, with “Allow all shell commands” on.',
    )
    expect(says('waiting', { tool: 'Bash', command: 'rm -rf build', run_under_setting: false })).toBe('Asked you whether the agent may run the shell command rm -rf build.')
    expect(says('waiting', { tool: 'Bash', command: 'rm -rf build' })).toBe('Asked you whether the agent may run the shell command rm -rf build.')
  })

  it('never says a request was decided or settled by the setting', () => {
    const decided = says('decided', { tool: 'Bash', command: 'rm -rf build', by: 'setting', answer: 'allow' })
    const settled = says('settled', { by: 'setting', answer: 'allow' })
    expect(decided).not.toContain('Allow all shell commands')
    expect(settled).not.toContain('Allow all shell commands')
    expect(settled).not.toBe('Allowed by “Allow all shell commands”.')
  })
})
