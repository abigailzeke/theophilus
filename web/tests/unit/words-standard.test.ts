// The App's words, to one standard: concise, objective,
// professional, and the industry's own terms. The three dots in the
// agent's place while a reply is on its way, and what a screen reader hears
// of them (the dots held still under reduced motion are checked in a
// browser, by e2e/kit/typing-dots.mjs and e2e/words.mjs); the context
// usage as a label, a bar and the percentage; and no word of the design
// that a user never chose on the screen.

import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { plain } from '../../src/lib/grants'
import { sentenceOf, type LogEntry, type LogValue } from '../../src/lib/log'
import type { Pending } from '../../src/lib/store'
import { W } from '../../src/lib/words'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  held.fake = fake()
  return { store: held.fake.store, api: held.fake.api }
})

async function theFake() {
  await import('../../src/app')
  return held.fake!
}

afterEach(() => {
  document.body.innerHTML = ''
})

function mounted(component: Parameters<typeof createApp>[0], props: Record<string, unknown> = {}) {
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp(component, props)
  app.mount(root)
  return { root, app }
}

const pending = (id: string, text: string, status: Pending['status'], reply = ''): Pending => ({
  key: `k-${id}`,
  id,
  text,
  status,
  reply,
  failure: null,
  afterWrapUp: false,
  waits: 0,
})

describe('a reply on its way', () => {
  it('is three dots in a tile of the agent’s, before any text and under it, unheard, and one status beside them that names the agent', async () => {
    const fake = await theFake()
    fake.store.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines', photo: null }
    fake.store.state.pending = [pending('p1', 'When does the Uffizi open?', 'streaming')]
    const { default: ConversationView } = await import('../../src/components/ConversationView.vue')
    const { root, app } = mounted(ConversationView)
    // The status is given its words once it has stood on the page, empty.
    await vi.waitFor(() => expect(root.querySelector('[role=status]')?.textContent).not.toBe(''))
    const seen = () => {
      const typing = root.querySelector('[data-testid=agent-message] [data-testid=message-text] [data-testid=typing]')
      const said = [...root.querySelectorAll('[role=status]')]
      return {
        dots: typing?.querySelectorAll('[data-slot=typing-dot]').length,
        hidden: typing?.getAttribute('aria-hidden'),
        said: said.map((each) => each.textContent),
        busy: said.map((each) => each.closest('[aria-busy]') !== null),
      }
    }
    const before = seen()
    fake.store.state.pending = [pending('p1', 'When does the Uffizi open?', 'streaming', 'From 8:15.\n\n')]
    await nextTick()
    const under = seen()
    const reply = root.querySelector('[data-testid=agent-message] [data-testid=reply-text]')?.textContent
    fake.store.state.pending = [pending('p1', 'When does the Uffizi open?', 'answered', 'From 8:15.')]
    await nextTick()
    const after = { typing: root.querySelector('[data-testid=typing]'), said: seen().said }
    app.unmount()
    fake.store.state.pending = []
    const indicator = { dots: 3, hidden: 'true', said: ['Rowan is replying'], busy: [false] }
    expect(before).toEqual(indicator)
    expect(under).toEqual(indicator)
    expect(reply).toContain('From 8:15.')
    expect(after).toEqual({ typing: null, said: [''] })
    expect(root.textContent).not.toContain('The reply is being written.')
  })
})

describe('the context usage', () => {
  it('is its label, a bar and the percentage, in view, in Settings’ Session', async () => {
    await theFake()
    const { default: SettingsPanel } = await import('../../src/components/SettingsPanel.vue')
    const { root, app } = mounted(SettingsPanel, { names: { confirmed: true, agent: 'Rowan', user: 'Ines', photo: null }, context: { tokens: 120000, window: 200000 } })
    await nextTick()
    const bar = root.querySelector('#settings-section-session [data-testid=context-bar]')
    const seen = {
      label: bar?.querySelector('[data-testid=meter-bar-label]')?.textContent,
      says: bar?.querySelector('[data-testid=meter-bar-says]')?.textContent,
      heard: !bar?.querySelector('[data-testid=meter-bar-says]')?.hasAttribute('aria-hidden'),
      fill: bar?.querySelector('[data-testid=meter-bar-fill]')?.getAttribute('width'),
      named: bar?.querySelector('[role=meter]')?.getAttribute('aria-labelledby') === bar?.querySelector('[data-testid=meter-bar-label]')?.id,
    }
    app.unmount()
    expect(seen).toEqual({ label: 'Context usage', says: '60%', heard: false, fill: '60', named: true })
  })
})

// Every word the App holds of its own that is not a log sentence: strings
// as they are, and functions called with a sample.
function everyWord(value: unknown, path: string, out: Array<[string, string]>) {
  if (typeof value === 'string') out.push([path, value])
  else if (typeof value === 'function') {
    const said = (value as (...given: unknown[]) => unknown)('Rowan', 'Thursday 10 December at 21:40')
    if (typeof said === 'string') out.push([path, said])
    const counted = (value as (...given: unknown[]) => unknown)(2, 3)
    if (typeof counted === 'string') out.push([path, counted])
  } else if (Array.isArray(value)) value.forEach((each, index) => everyWord(each, `${path}[${index}]`, out))
  else if (value && typeof value === 'object') for (const [key, each] of Object.entries(value)) everyWord(each, `${path}.${key}`, out)
}

const entry = (component: string, name: string, fields: Record<string, LogValue>, outcome: string | null = 'ok'): LogEntry => ({
  id: 1,
  time: '2026-12-12T09:00:00.000+08:00',
  level: 'info',
  component,
  name,
  message_id: null,
  session: null,
  task: null,
  duration_ms: 1,
  outcome,
  repeated: 1,
  last_time: null,
  fields: Object.entries(fields),
})

describe('the words on the screen', () => {
  // A word of the design that a user never chose stays out of the
  // interface: "permission" where the design says grant, and never
  // "provider", "run" as a noun, "port" of the design, or "adapter"; and
  // "wrap up", the design's, is said as saving or closing a session.
  const DESIGN = [/\bgrants?\b/i, /\bprovider\b/i, /\badapter\b/i, /\bwrap(ped|ping)? up\b/i, /\bthe agent’s run\b/i, /\bthe Model\b/]

  it('holds no word of the design a user never chose', () => {
    const words: Array<[string, string]> = []
    const { sentences, ...rest } = W.log
    everyWord({ ...W, log: rest }, 'W', words)
    expect(sentences).toBeDefined()
    const found = words.filter(([, text]) => DESIGN.some((pattern) => pattern.test(text)))
    expect(found).toEqual([])
    expect(words.length).toBeGreaterThan(250)
  })

  it('says the log’s entries without them either', () => {
    const samples = [
      entry('guardrails', 'decided', { tool: 'Bash', command: 'git push', by: 'grant', answer: 'allow' }),
      entry('guardrails', 'settled', { by: 'user', answer: 'always', saved: 2 }),
      entry('guardrails', 'setting_read', { every_shell_command: true }),
      entry('guardrails', 'waiting', { tool: 'Bash', command: 'ls', run_under_setting: true }),
      entry('guardrails', 'run_tools', { tools: 4 }),
      entry('provider', 'run_started', { model: 'opus', resumed: true }),
      entry('provider', 'run_ended', { turns: 3, denials: 1 }),
      entry('agent', 'tool_returned', { tool: 'Bash', result: 'ok', decision: 'config' }),
      entry('chat_turn', 'provider.submit', { exit_code: 1 }, 'CallFailed'),
      entry('worker', 'waiting', { wait_seconds: 5, why: 'provider_unavailable' }),
      entry('wrap_up', 'ran', { caller: 'scheduler' }),
      entry('scheduler', 'at_start', { wrapped: true }),
      entry('scheduler', 'waited_for_turn', { waited_ms: 30 }),
      entry('user_settings', 'user_settings.add_grants', { caller: 'guardrails', saved: 2 }),
      entry('user_settings', 'user_settings.save_grants', { caller: 'provider', grants: 2 }),
      entry('user_settings', 'user_settings.remove_grant', { caller: 'api_server', removed: true }),
      entry('memory', 'memory.consolidation_state', { wrapped: false }),
    ]
    const said = samples.map((each) => plain(sentenceOf(each)))
    expect(said.filter((sentence) => DESIGN.some((pattern) => pattern.test(sentence)))).toEqual([])
    expect(said.every((sentence) => /^[A-Z].*\.$/.test(sentence))).toBe(true)
  })

  it('labels the Log in the industry’s terms', () => {
    expect([W.log.level, ...Object.values(W.log.levels)]).toEqual(['Level', 'Error', 'Warning', 'Info', 'Debug'])
    expect([W.log.partsButton, W.log.partsLegend, W.log.everyPart, W.log.noPart]).toEqual(['Components', 'Filter by component', 'All', 'None'])
  })
})
