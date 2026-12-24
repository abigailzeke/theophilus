// The top of the conversation: the memory's line, counted on the
// device from the server's read of the memory's updates, which a device
// that has loaded no earlier message reads all the same; the model the
// conversation runs on, as Settings labels the conversation's choice, and
// its menu in the box to type in; the context from half full; and "Update
// now", hidden until there is something to update, held while a reply is
// being written, and asking first, word for word.

import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { GATHER, READS_FOR } from '../../src/lib/live'
import { conversationModel, memoryLine, memoryOf, nextWords, updateHeld, type MemoryUpdates } from '../../src/lib/top'
import { W } from '../../src/lib/words'
import { fake, settle } from './fake'
import { eye, heard } from './forms'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  held.fake = fake()
  return { store: held.fake.store, api: held.fake.api }
})

const flush = async () => {
  for (let round = 0; round < 6; round += 1) {
    await new Promise((resolve) => setTimeout(resolve, 0))
    await nextTick()
  }
}

afterEach(() => {
  document.body.innerHTML = ''
})

const NOW = new Date('2026-12-13T10:00:00+08:00')
const SIX_AGO = '2026-12-13T04:00:00+08:00'
const NEXT = '2026-12-14T04:00:00+08:00'
const updated = (at: string | null, next: string | null = NEXT): MemoryUpdates => ({ latest: 'done', updatedAt: at, hour: 4, next })
// Words in their two forms, or the same in both.
const forms = (short: string, long = short) => ({ short, long })
const never: MemoryUpdates = { latest: null, updatedAt: null, hour: 4, next: NEXT }

describe('the memory’s read, as the server gives it', () => {
  it('is taken whole, and anything not of its shape is none', () => {
    expect(memoryOf({ latest: 'done', updated_at: SIX_AGO, day_start_hour: 4, next_update_at: NEXT })).toEqual(updated(SIX_AGO))
    expect(memoryOf({ latest: null, updated_at: null, day_start_hour: 4, next_update_at: null })).toEqual({ latest: null, updatedAt: null, hour: 4, next: null })
    expect(memoryOf({ latest: 'failed', updated_at: SIX_AGO, day_start_hour: 4, next_update_at: NEXT })).toEqual({ ...updated(SIX_AGO), latest: 'failed' })
    expect(memoryOf({ latest: 'pending', updated_at: null, day_start_hour: 4, next_update_at: NEXT })).toEqual({ ...updated(null), latest: 'pending' })
    // A time that does not read as one is no time.
    expect(memoryOf({ latest: 'done', updated_at: 'this morning', day_start_hour: 4, next_update_at: 'soon' })).toEqual(updated(null, null))
    for (const given of [null, [], 'x', { latest: 'yes', day_start_hour: 4 }, { latest: 'done', day_start_hour: 24 }, { latest: 'done', day_start_hour: 4.5 }, { latest: 'done' }, { day_start_hour: 4 }]) {
      expect(memoryOf(given)).toBeNull()
    }
  })
})

describe('the memory’s line', () => {
  it('counts the last update behind this device’s clock, however long ago, and never by the day it fell on', () => {
    const says = (at: string) => memoryLine(updated(at), NOW).first.short
    expect(says('2026-12-13T10:05:00+08:00')).toBe('Updated just now')
    expect(says('2026-12-12T09:00:00+08:00')).toBe('Updated 1d ago')
    expect(says('2026-12-05T09:00:00+08:00')).toBe('Updated 1w ago')
    expect(says('2026-11-10T09:00:00+08:00')).toBe('Updated 1mo ago')
  })

  it('reads word for word in its two halves, after an update and before any', () => {
    const next = forms('next in 18h', 'next update in 18 hours')
    expect(memoryLine(updated(SIX_AGO), NOW)).toEqual({ first: forms('Updated 6h ago', 'Memory updated 6 hours ago'), second: next })
    expect(memoryLine(never, NOW)).toEqual({ first: forms('Not updated yet', 'Memory not updated yet'), second: forms('first in 18h', 'first update in 18 hours') })
    // Updated, at a time the memory cannot tell: no time is made up.
    expect(memoryLine(updated(null), NOW)).toEqual({ first: forms('Updated', 'Memory updated'), second: next })
  })

  it('says an update still working as working, alone, and never as done, nor that another is due then', () => {
    const working = { ...updated(SIX_AGO), latest: 'pending' as const }
    const said = { first: forms('Updating memory…'), second: null }
    expect(memoryLine(working, NOW)).toEqual(said)
    expect(memoryLine(working, NOW, { half: true })).toEqual(said)
    // Asked for on this device, before the read says so.
    expect(memoryLine(updated(SIX_AGO), NOW, { working: true, half: true })).toEqual(said)
  })

  it('says a failed update as failed, with when the next is due and not when the last was, from half the context too', () => {
    const failed = { ...updated(SIX_AGO), latest: 'failed' as const }
    const said = { first: forms('Update failed', 'Memory update failed'), second: forms('next in 18h', 'next update in 18 hours'), named: true }
    expect(memoryLine(failed, NOW)).toEqual(said)
    expect(memoryLine(failed, NOW, { half: true })).toEqual(said)
  })

  it('says from half the context that a memory update is due, with when the last was where there was one', () => {
    const due = forms('Update due', 'Memory update due')
    expect(memoryLine(updated(SIX_AGO), NOW, { half: true })).toEqual({ first: due, second: forms('last 6h ago', 'last updated 6 hours ago'), named: true })
    expect(memoryLine(updated(null), NOW, { half: true })).toEqual({ first: due, second: null, named: true })
    expect(memoryLine(never, NOW, { half: true })).toEqual({ first: due, second: null, named: true })
  })

  it('counts the next update ahead of this device’s clock, a day on once it has passed, and gives the hour where the server gave no time', () => {
    const at = (now: string) => nextWords(updated(SIX_AGO), new Date(now)).short
    expect(at('2026-12-14T00:30:00+08:00')).toBe('in 3h')
    expect(at('2026-12-14T03:59:59+08:00')).toBe('in 1m')
    // Passed while the page was open: the next day's, and the one after's.
    expect(at('2026-12-14T04:00:00+08:00')).toBe('in 1d')
    expect(at('2026-12-14T04:00:01+08:00')).toBe('in 23h')
    expect(at('2026-12-15T05:00:00+08:00')).toBe('in 23h')
    const unknown: MemoryUpdates = { latest: 'done', updatedAt: SIX_AGO, hour: 6, next: null }
    expect(nextWords(unknown, NOW)).toEqual(forms('at 06:00'))
    expect(memoryLine(unknown, NOW).second).toEqual(forms('next at 06:00', 'next update at 06:00'))
    expect(memoryLine({ ...unknown, latest: null, updatedAt: null }, NOW).second).toEqual(forms('first at 06:00', 'first update at 06:00'))
  })
})

describe('the model the conversation runs on', () => {
  const CHOICES = [
    { name: null, label: 'Default' },
    { name: 'opus', label: 'Opus' },
    { name: 'sonnet', label: 'Sonnet' },
  ]
  const role = (given: Record<string, unknown>) => ({ role: 'conversation', choices: CHOICES, chosen: null, default: null, last_used: null, ...given })

  it('is the label of the conversation’s choice, as Settings says it, Default with what it stands for', () => {
    expect(conversationModel([role({ chosen: 'opus' })])).toBe('Opus')
    expect(conversationModel([role({ chosen: null, default: 'claude-opus-5-5' })])).toBe(W.settings.modelsDefaultIs('claude-opus-5-5'))
    expect(conversationModel([role({ chosen: null })])).toBe(W.settings.modelsDefault)
    expect(conversationModel([role({ chosen: 'claude-opus-9' })])).toBe('claude-opus-9')
    expect(conversationModel([{ ...role({}), role: 'memory' }])).toBeNull()
  })
})

describe('"Update now" is held', () => {
  const base = { wrapping: false, streaming: false, answering: null, server: [{}], pending: [] }
  it('while a reply is being written, here or on another device, while the memory is being updated, and with nothing to update', () => {
    expect(updateHeld(base)).toBe(false)
    expect(updateHeld({ ...base, streaming: true })).toBe(true)
    expect(updateHeld({ ...base, answering: 'm-1' })).toBe(true)
    expect(updateHeld({ ...base, wrapping: true })).toBe(true)
    expect(updateHeld({ ...base, server: [] })).toBe(true)
  })
})

describe('the store', () => {
  it('reads the memory’s updates as it opens, with no earlier message loaded, and again after an update', async () => {
    const made = fake()
    made.world.messages = { session: 's1', messages: [{ id: 'm1', sender: 'user', text: 'Plan Saturday.', time: SIX_AGO }] }
    made.world.memory = { latest: null, updated_at: null, day_start_hour: 4, next_update_at: NEXT }
    await made.store.start()
    expect(made.store.state.earlier).toBeNull()
    expect(made.store.state.memory).toEqual(never)
    made.world.memory = { latest: 'done', updated_at: '2026-12-13T10:12:00+08:00', day_start_hour: 4, next_update_at: NEXT }
    made.world.messages = { session: null, messages: [] }
    await made.store.newSession()
    expect(made.calls.newSession).toBe(1)
    expect(made.store.state.memory).toEqual(updated('2026-12-13T10:12:00+08:00'))
  })

  it('reads it again when a session is wrapped up anywhere, and the models when the settings change', () => {
    expect(READS_FOR.session).toContain('updates')
    expect(READS_FOR.settings).toContain('models')
  })

  it('takes the model the conversation runs on from the models’ read', async () => {
    const made = fake()
    made.world.models = { models: [{ role: 'conversation', choices: [{ name: null, label: 'Default' }, { name: 'opus', label: 'Opus' }], chosen: 'opus', default: null, last_used: null }] }
    await made.store.start()
    expect(made.store.state.model).toBe('Opus')
  })

  it('chooses the conversation’s model, and reads the models again when the choice is not saved', async () => {
    const made = fake()
    made.world.models = { models: [{ role: 'conversation', choices: [{ name: null, label: 'Default' }, { name: 'opus', label: 'Opus' }, { name: 'haiku', label: 'Haiku' }], chosen: 'opus', default: null, last_used: null }] }
    await made.store.start()
    await made.store.chooseModel('haiku')
    const chosen = [made.store.state.model, made.store.state.models?.chosen]
    const reads = made.world.modelsRead
    made.world.modelWrites.push({ ok: false, kind: 'unreachable' })
    await made.store.chooseModel(null)
    expect(chosen).toEqual(['Haiku', 'haiku'])
    expect(made.world.setModels).toEqual([
      { role: 'conversation', model: 'haiku' },
      { role: 'conversation', model: null },
    ])
    expect(made.world.modelsRead).toBe(reads + 1)
    expect([made.store.state.model, made.store.state.models?.chosen]).toEqual(['Haiku', 'haiku'])
  })

  it('refuses "Update now" while a reply is being written, as New session is', async () => {
    const made = fake()
    await made.store.start()
    made.store.state.streaming = true
    await made.store.newSession()
    expect(made.calls.newSession).toBe(0)
    made.store.state.streaming = false
    made.world.newSession = { ok: false, kind: 'refused', status: 409, error: 'busy', message: '' }
    await made.store.newSession()
    expect(made.store.state.newSessionSentence).toBe(W.newSession.busy)
    expect(W.newSession.busy).toBe('A reply is in progress. Update memory after it finishes.')
  })
})

// The held fake's store, ready, with what a test sets.
async function ready(set: (made: NonNullable<typeof held.fake>) => void) {
  await import('../../src/app')
  const made = held.fake!
  made.store.state.phase = 'ready'
  made.store.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines', photo: null }
  made.store.state.server = [{ id: 'm1', sender: 'user', text: 'Plan Saturday.', time: SIX_AGO }]
  made.store.state.pending = []
  made.store.state.streaming = false
  made.store.state.answering = null
  made.store.state.wrapping = false
  made.store.state.context = { tokens: 18000, window: 100000 }
  made.store.state.memory = updated(SIX_AGO)
  made.store.state.model = 'Opus'
  made.store.state.newSessionSentence = null
  set(made)
  return made
}

// The top, mounted on the held fake's store.
async function top(set: (made: NonNullable<typeof held.fake>) => void = () => {}) {
  const made = await ready(set)
  const { default: ConversationTop } = await import('../../src/components/ConversationTop.vue')
  const root = document.createElement('div')
  document.body.append(root)
  const events: string[] = []
  const app = createApp(ConversationTop, { onUpdate: () => events.push('update'), onOpenSettings: () => events.push('settings') })
  app.mount(root)
  await flush()
  return { root, app, made, events }
}

// The model and the context, as the box to type in holds them in its row,
// mounted on the held fake's store.
async function facts(set: (made: NonNullable<typeof held.fake>) => void = () => {}) {
  await ready(set)
  const { default: ConversationFacts } = await import('../../src/components/ConversationFacts.vue')
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp(ConversationFacts)
  app.mount(root)
  await flush()
  return { root, app }
}

const text = (root: Element, where: string) => root.querySelector(where)?.textContent?.replace(/\s+/g, ' ').trim() ?? null

describe('the top, drawn', () => {
  it('holds the portrait, the name, the memory’s line and Update now, and leaves the model and the context to the box', async () => {
    const { root, app } = await top()
    const update = root.querySelector('#update-now')
    const seen = {
      name: text(root, '[data-testid=who-name]'),
      line: eye(root.querySelector('[data-testid=memory-last]')),
      next: eye(root.querySelector('[data-testid=memory-next]')),
      update: text(root, '#update-now'),
      title: update?.getAttribute('title'),
      icon: update?.querySelector('svg[aria-hidden="true"]') !== null,
      round: root.querySelector('[data-testid=conversation-top] [data-testid=agent-portrait]') !== null,
      // The portrait, the name and the line are one button; the controls
      // stand together in the second capsule.
      agent: ['agent-portrait', 'who-name', 'memory-line'].map((part) => root.querySelector(`[data-testid=${part}]`)?.closest('button')?.id),
      capsules: [...root.querySelectorAll('[data-slot=glass]')].map((glass) => [...glass.querySelectorAll('button')].map((button) => button.id)),
      model: root.querySelector('[data-testid=model-menu-trigger]'),
      context: root.querySelector('[data-testid=context-ring]'),
    }
    app.unmount()
    expect(seen).toEqual({
      name: 'Rowan',
      line: expect.stringMatching(/^Updated (just now|\d+(m|h|d|w|mo|y) ago)$/),
      next: expect.stringMatching(/^next in \d+(m|h|d)$/),
      update: 'Update now',
      title: 'Update now',
      icon: true,
      round: true,
      agent: ['open-agent', 'open-agent', 'open-agent'],
      capsules: [['open-agent'], ['update-now', 'open-files', 'open-settings']],
      model: null,
      context: null,
    })
  })

  it('draws the line’s two halves short, for the eye alone, and says them long to a screen reader alone', async () => {
    const { root, app, made } = await top((made) => {
      made.store.state.memory = updated(new Date(Date.now() - 6.5 * 3600000).toISOString(), new Date(Date.now() + 3.5 * 3600000).toISOString())
    })
    const lines = () => ['memory-last', 'memory-next'].map((part) => root.querySelector(`[data-testid=${part}]`)).map((line) => [eye(line), heard(line), line?.querySelectorAll('.sr-only').length])
    const apart = lines()
    made.store.state.memory = updated(new Date().toISOString(), null)
    await flush()
    const other = lines()
    app.unmount()
    expect(apart).toEqual([
      ['Updated 6h ago', 'Memory updated 6 hours ago', 1],
      ['next in 3h', 'next update in 3 hours', 1],
    ])
    expect(other).toEqual([
      ['Updated just now', 'Memory updated just now', 1],
      ['next at 04:00', 'next update at 04:00', 1],
    ])
  })

  it('says the memory was never updated, before any update', async () => {
    const { root, app } = await top((made) => {
      made.store.state.memory = { latest: null, updatedAt: null, hour: 4, next: null }
    })
    const seen = ['memory-last', 'memory-next'].map((part) => eye(root.querySelector(`[data-testid=${part}]`)))
    app.unmount()
    expect(seen).toEqual(['Not updated yet', 'first at 04:00'])
  })

  it('hides Update now until the conversation holds a message of the user’s since the memory was updated', async () => {
    const { root, app } = await top((made) => {
      made.store.state.server = [{ id: 'first_words', sender: 'agent', text: 'Good evening, Ines.', time: SIX_AGO }]
    })
    const hidden = root.querySelector('#update-now')
    const line = text(root, '[data-testid=memory-last]')
    app.unmount()
    expect(hidden).toBeNull()
    expect(line).not.toBeNull()
  })

  it('holds Update now, and says so, while a reply is being written', async () => {
    const { root, app, made, events } = await top((made) => {
      made.store.state.streaming = true
    })
    const button = root.querySelector('#update-now') as HTMLButtonElement
    button.click()
    await flush()
    const disabled = button.getAttribute('aria-disabled')
    made.store.state.streaming = false
    await flush()
    button.click()
    app.unmount()
    expect(disabled).toBe('true')
    expect(events).toEqual(['update'])
  })

  it('says it is updating while it is, and a refusal beside it', async () => {
    const { root, app, made } = await top((made) => {
      made.store.state.wrapping = true
    })
    const during = [eye(root.querySelector('[data-testid=memory-line]')), heard(root.querySelector('[data-testid=memory-line]'))]
    const status = text(root, '[data-testid=conversation-top] [role=status]')
    made.store.state.wrapping = false
    made.store.state.newSessionSentence = W.newSession.failed
    await flush()
    const refused = text(root, '[data-testid=memory-sentence]')
    app.unmount()
    expect(during).toEqual(['Updating memory…', 'Updating memory…'])
    expect(status).toBe('Updating memory…')
    expect(refused).toBe('Could not update memory.')
  })

  it('marks the top as half from half the context, and says that a memory update is due, named to the eye too where its place has room', async () => {
    const below = await top((made) => {
      made.store.state.context = { tokens: 49400, window: 100000 }
    })
    const was = [below.root.querySelector('[data-testid=conversation-top][data-state=half]'), eye(below.root.querySelector('[data-testid=memory-next]'))]
    below.app.unmount()
    const { root, app } = await top((made) => {
      made.store.state.context = { tokens: 50000, window: 100000 }
    })
    const line = root.querySelector('[data-testid=memory-last]')
    // The long form is drawn in the short one's place where that has room:
    // each by a class, which jsdom does not lay out.
    const drawn = [...(line?.children ?? [])].map((form) => [form.textContent, form.className.split(' ').filter((name) => name.startsWith('@named/'))])
    const now = [root.querySelector('[data-testid=conversation-top][data-state=half]') !== null, heard(line), drawn]
    app.unmount()
    expect(was[0]).toBeNull()
    expect(was[1]).toMatch(/^next in/)
    expect(now).toEqual([
      true,
      'Memory update due',
      [
        ['Update due', ['@named/agent:hidden']],
        ['Memory update due', ['@named/agent:not-sr-only', '@named/agent:whitespace-nowrap', '@named/agent:select-auto']],
      ],
    ])
  })
})

// A week's usage, as the store keeps it, a day from its reset.
const WEEK = { window: 604800, used: 0.24, resetsAt: new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString() }

describe('the model and the context, in the row of the box to type in', () => {
  it('holds the model, as the button of its menu, and the context and the week’s usage, each with its label and percentage, the week’s meter named in full', async () => {
    const { root, app } = await facts((made) => {
      Object.assign(made.store.state, { reportsUsage: true, usage: WEEK })
    })
    const model = root.querySelector('[data-testid=model-menu-trigger]')
    const seen = {
      model: text(root, '[data-testid=model-menu-trigger]'),
      opens: model?.getAttribute('aria-haspopup'),
      context: text(root, '[data-testid=context-ring] [data-testid=meter-ring-label]'),
      percent: text(root, '[data-testid=context-ring] [data-testid=meter-ring-says]'),
      usage: text(root, '[data-testid=usage-ring] [data-testid=meter-ring-label]'),
      used: text(root, '[data-testid=usage-ring] [data-testid=meter-ring-says]'),
      meters: [...root.querySelectorAll('[role=meter]')].map((meter) => [meter.getAttribute('aria-label') ?? document.getElementById(meter.getAttribute('aria-labelledby') ?? '')?.textContent, meter.getAttribute('aria-valuetext')]),
    }
    app.unmount()
    expect(seen).toEqual({
      model: 'Model: Opus',
      opens: 'menu',
      context: 'Context',
      percent: '18%',
      usage: 'Week',
      used: '24%',
      meters: [
        ['Context', '18%'],
        ['Weekly usage', '24%'],
      ],
    })
  })

  it.each([
    ['before a run has reported it', null],
    ['once its reset has passed', { ...WEEK, resetsAt: new Date(Date.now() - 1000).toISOString() }],
  ])('holds the ring of the week’s usage %s too, empty and no meter, saying that there is no reading yet', async (_when, usage) => {
    const { root, app } = await facts((made) => {
      Object.assign(made.store.state, { reportsUsage: true, usage })
    })
    const ring = root.querySelector('[data-testid=usage-ring]')
    const seen = {
      parts: [...(ring?.querySelectorAll('[data-testid^=meter-ring-]') ?? [])].map((part) => part.textContent),
      arc: ring?.querySelector('circle[stroke-dasharray]'),
      meters: [...root.querySelectorAll('[role=meter]')].map((meter) => meter.getAttribute('aria-valuetext')),
    }
    app.unmount()
    expect(seen).toEqual({ parts: ['Week', 'Weekly usage', 'No reading yet'], arc: null, meters: ['18%'] })
  })

  it('holds no ring of the week’s usage where the provider does not report it', async () => {
    const { root, app } = await facts((made) => {
      Object.assign(made.store.state, { reportsUsage: false, usage: null })
    })
    const seen = [root.querySelector('[data-testid=usage-ring]'), root.querySelectorAll('[role=meter]').length]
    app.unmount()
    expect(seen).toEqual([null, 1])
  })

  it('holds an alert among the facts that a save of the model failed, and none once the next save is made', async () => {
    const choices = [
      { name: null, label: 'Default' },
      { name: 'opus', label: 'Opus' },
      { name: 'haiku', label: 'Haiku' },
    ]
    const { root, app } = await facts((made) => {
      made.world.models = { models: [{ role: 'conversation', choices, chosen: 'opus', default: null, last_used: null }] }
      made.store.state.models = { role: 'conversation', choices, chosen: 'opus', default: null, last_used: null }
      made.store.state.modelSentence = null
    })
    const made = held.fake!
    made.world.modelWrites.push({ ok: false, kind: 'unreachable' })
    await made.store.chooseModel('haiku')
    await flush()
    const failed = { sentence: text(root, '[data-testid=model-sentence]'), role: root.querySelector('[data-testid=model-sentence]')?.getAttribute('role'), model: text(root, '[data-testid=model-menu-trigger]') }
    await made.store.chooseModel('haiku')
    await flush()
    const after = { sentence: root.querySelector('[data-testid=model-sentence]'), model: text(root, '[data-testid=model-menu-trigger]') }
    app.unmount()
    expect(failed).toEqual({ sentence: 'Could not change the model.', role: 'alert', model: 'Model: Opus' })
    expect(after).toEqual({ sentence: null, model: 'Model: Haiku' })
  })

  it('takes the sentence away once a read of the models finds the model asked for chosen, as when the save was applied and its answer lost', async () => {
    const choices = [
      { name: null, label: 'Default' },
      { name: 'opus', label: 'Opus' },
      { name: 'haiku', label: 'Haiku' },
    ]
    const { root, app } = await facts((made) => {
      made.world.models = { models: [{ role: 'conversation', choices, chosen: 'opus', default: null, last_used: null }] }
      made.store.state.models = { role: 'conversation', choices, chosen: 'opus', default: null, last_used: null }
      made.store.state.modelSentence = null
    })
    const made = held.fake!
    made.world.models.models[0]!.chosen = 'haiku'
    made.world.modelWrites.push({ ok: false, kind: 'unreachable' })
    await made.store.chooseModel('haiku')
    await flush()
    const seen = { sentence: text(root, '[data-testid=model-sentence]'), model: text(root, '[data-testid=model-menu-trigger]') }
    app.unmount()
    expect(seen).toEqual({ sentence: null, model: 'Model: Haiku' })
  })

  it('says a save failed though a read of the models began while it was on its way, and that read finds the model held', async () => {
    const choices = [
      { name: null, label: 'Default' },
      { name: 'opus', label: 'Opus' },
      { name: 'haiku', label: 'Haiku' },
    ]
    const { root, app } = await facts((made) => {
      made.world.models = { models: [{ role: 'conversation', choices, chosen: 'opus', default: null, last_used: null }] }
      made.store.state.models = { role: 'conversation', choices, chosen: 'opus', default: null, last_used: null }
      made.store.state.modelSentence = null
    })
    const made = held.fake!
    let answer: (given: { ok: false; kind: 'unreachable' }) => void = () => {}
    const saving = made.api.setModel
    made.api.setModel = () => new Promise((resolve) => (answer = resolve))
    const choosing = made.store.chooseModel('haiku')
    await made.store.readModels()
    answer({ ok: false, kind: 'unreachable' })
    await choosing
    await flush()
    made.api.setModel = saving
    const seen = { sentence: text(root, '[data-testid=model-sentence]'), model: text(root, '[data-testid=model-menu-trigger]') }
    app.unmount()
    expect(seen).toEqual({ sentence: 'Could not change the model.', model: 'Model: Opus' })
  })

  it('says no save failed when a read of the models, begun and ended while the save was on its way, already found the model asked for', async () => {
    const choices = [
      { name: null, label: 'Default' },
      { name: 'opus', label: 'Opus' },
      { name: 'haiku', label: 'Haiku' },
    ]
    const { root, app } = await facts((made) => {
      made.world.models = { models: [{ role: 'conversation', choices, chosen: 'opus', default: null, last_used: null }] }
      made.store.state.models = { role: 'conversation', choices, chosen: 'opus', default: null, last_used: null }
      made.store.state.modelSentence = null
    })
    const made = held.fake!
    let answer: (given: { ok: false; kind: 'unreachable' }) => void = () => {}
    const saving = made.api.setModel
    made.api.setModel = () => new Promise((resolve) => (answer = resolve))
    const choosing = made.store.chooseModel('haiku')
    // The server applies the change and says so by a notice, whose read
    // ends before the save's answer is lost on the way.
    made.world.models.models[0]!.chosen = 'haiku'
    await made.store.readModels()
    answer({ ok: false, kind: 'unreachable' })
    await choosing
    await flush()
    made.api.setModel = saving
    const seen = { sentence: text(root, '[data-testid=model-sentence]'), model: text(root, '[data-testid=model-menu-trigger]') }
    app.unmount()
    expect(seen).toEqual({ sentence: null, model: 'Model: Haiku' })
  })

  it('says no save failed when a later choice was saved before an earlier one’s answer was lost', async () => {
    const choices = [
      { name: null, label: 'Default' },
      { name: 'opus', label: 'Opus' },
      { name: 'sonnet', label: 'Sonnet' },
      { name: 'haiku', label: 'Haiku' },
    ]
    const { root, app } = await facts((made) => {
      made.world.models = { models: [{ role: 'conversation', choices, chosen: 'opus', default: null, last_used: null }] }
      made.store.state.models = { role: 'conversation', choices, chosen: 'opus', default: null, last_used: null }
      made.store.state.modelSentence = null
    })
    const made = held.fake!
    let lose: (given: { ok: false; kind: 'unreachable' }) => void = () => {}
    const saving = made.api.setModel
    made.api.setModel = (role, model) => (model === 'haiku' ? new Promise((resolve) => (lose = resolve)) : saving(role, model))
    const first = made.store.chooseModel('haiku')
    await made.store.chooseModel('sonnet')
    lose({ ok: false, kind: 'unreachable' })
    await first
    await flush()
    made.api.setModel = saving
    const seen = { sentence: text(root, '[data-testid=model-sentence]'), model: text(root, '[data-testid=model-menu-trigger]') }
    app.unmount()
    expect(seen).toEqual({ sentence: null, model: 'Model: Sonnet' })
  })

  it('says nothing of an earlier choice whose save failed while a later choice is on its way, and lets the later one’s answer speak', async () => {
    const choices = [
      { name: null, label: 'Default' },
      { name: 'opus', label: 'Opus' },
      { name: 'sonnet', label: 'Sonnet' },
      { name: 'haiku', label: 'Haiku' },
    ]
    const { root, app } = await facts((made) => {
      made.world.models = { models: [{ role: 'conversation', choices, chosen: 'opus', default: null, last_used: null }] }
      made.store.state.models = { role: 'conversation', choices, chosen: 'opus', default: null, last_used: null }
      made.store.state.modelSentence = null
    })
    const made = held.fake!
    const lose: Record<string, (given: { ok: false; kind: 'unreachable' }) => void> = {}
    const saving = made.api.setModel
    made.api.setModel = (_role, model) => new Promise((resolve) => (lose[String(model)] = resolve))
    const first = made.store.chooseModel('haiku')
    const second = made.store.chooseModel('sonnet')
    lose.haiku!({ ok: false, kind: 'unreachable' })
    await first
    await flush()
    const meanwhile = text(root, '[data-testid=model-sentence]')
    lose.sonnet!({ ok: false, kind: 'unreachable' })
    await second
    await flush()
    made.api.setModel = saving
    const seen = { meanwhile, sentence: text(root, '[data-testid=model-sentence]'), model: text(root, '[data-testid=model-menu-trigger]') }
    app.unmount()
    expect(seen).toEqual({ meanwhile: null, sentence: 'Could not change the model.', model: 'Model: Opus' })
  })

  it('takes the sentence away once the model is changed another way, as Settings’ Models group changes it', async () => {
    const choices = [
      { name: null, label: 'Default' },
      { name: 'opus', label: 'Opus' },
      { name: 'sonnet', label: 'Sonnet' },
      { name: 'haiku', label: 'Haiku' },
    ]
    const { root, app } = await facts((made) => {
      made.world.models = { models: [{ role: 'conversation', choices, chosen: 'opus', default: null, last_used: null }] }
      made.store.state.models = { role: 'conversation', choices, chosen: 'opus', default: null, last_used: null }
      made.store.state.modelSentence = null
    })
    const made = held.fake!
    made.world.modelWrites.push({ ok: false, kind: 'unreachable' })
    await made.store.chooseModel('haiku')
    await flush()
    const failed = text(root, '[data-testid=model-sentence]')
    made.world.models.models[0]!.chosen = 'sonnet'
    await made.store.readModels()
    await flush()
    const seen = { failed, sentence: text(root, '[data-testid=model-sentence]'), model: text(root, '[data-testid=model-menu-trigger]') }
    app.unmount()
    expect(seen).toEqual({ failed: 'Could not change the model.', sentence: null, model: 'Model: Sonnet' })
  })

  it('turns the context’s ring amber from half the context', async () => {
    const below = await facts((made) => {
      made.store.state.context = { tokens: 49400, window: 100000 }
    })
    const was = below.root.querySelector('[data-testid=context-ring][data-warn]')
    below.app.unmount()
    const { root, app } = await facts((made) => {
      made.store.state.context = { tokens: 50000, window: 100000 }
    })
    const now = [root.querySelector('[data-testid=context-ring][data-warn]') !== null, text(root, '[data-testid=context-ring] [data-testid=meter-ring-says]')]
    app.unmount()
    expect(was).toBeNull()
    expect(now).toEqual([true, '50%'])
  })

  it('lists the models in its menu, the chosen one checked and Fable with its line, and saves the one chosen as Settings does', async () => {
    const choices = [
      { name: null, label: 'Default' },
      { name: 'fable', label: 'Fable' },
      { name: 'opus', label: 'Opus' },
    ]
    const { root, app } = await facts((made) => {
      made.world.models = { models: [{ role: 'conversation', choices, chosen: 'opus', default: 'sonnet', last_used: null }] }
      made.store.state.models = { role: 'conversation', choices, chosen: 'opus', default: 'sonnet', last_used: null }
    })
    const made = held.fake!
    const trigger = root.querySelector('[data-testid=model-menu-trigger]') as HTMLButtonElement
    trigger.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }))
    await flush()
    const menu = document.querySelector('[role=menu]')
    const items = [...document.querySelectorAll('[role=menuitemradio]')]
    const described = (element: Element | null | undefined) => document.getElementById(element?.getAttribute('aria-describedby') ?? '')?.textContent ?? null
    const shown = {
      group: document.getElementById(menu?.querySelector('[role=group]')?.getAttribute('aria-labelledby') ?? '')?.textContent,
      items: items.map((item) => [item.querySelector('bdi')?.textContent, item.getAttribute('aria-checked'), described(item)]),
      foot: described(menu),
    }
    ;(items[1] as HTMLElement).click()
    await flush()
    const after = { saved: made.world.setModels.at(-1), model: text(root, '[data-testid=model-menu-trigger]') }
    app.unmount()
    expect(shown).toEqual({
      group: 'Model',
      items: [
        ['Default (sonnet)', 'false', null],
        ['Fable', 'false', 'May be billed to usage credits, depending on your plan.'],
        ['Opus', 'true', null],
      ],
      foot: 'Takes effect from the next reply.',
    })
    expect(after).toEqual({ saved: { role: 'conversation', model: 'fable' }, model: 'Model: Fable' })
  })
})

describe('the agent’s button at the top, to a screen reader', () => {
  // Its name and its description, each from the parts it points to: of the
  // memory's line, its two halves.
  const button = (root: Element) => {
    const parts = (by: string) => root.querySelector('#open-agent')?.getAttribute(by)?.split(' ').map((id) => document.getElementById(id)) ?? null
    return { name: parts('aria-labelledby')?.map(heard).join(' '), describedBy: parts('aria-describedby')?.flatMap((part) => [...(part?.children ?? [])].map(heard)) ?? null }
  }

  it('is named for the agent’s profile and the agent alone, and described by the memory’s line in its long form', async () => {
    const { root, app } = await top((made) => {
      made.store.state.memory = updated(new Date(Date.now() - 6.5 * 3600000).toISOString(), new Date(Date.now() + 3.5 * 3600000).toISOString())
      made.store.state.context = { tokens: 60000, window: 100000 }
    })
    const seen = button(root)
    app.unmount()
    expect(seen).toEqual({ name: 'Agent profile: Rowan', describedBy: ['Memory update due', 'last updated 6 hours ago'] })
  })

  it('has no description where the memory’s line is not known', async () => {
    const { root, app } = await top((made) => {
      made.store.state.memory = null
    })
    const seen = [button(root), root.querySelector('[data-testid=memory-line]')]
    app.unmount()
    expect(seen).toEqual([{ name: 'Agent profile: Rowan', describedBy: null }, null])
  })
})

describe('the question "Update now" asks', () => {
  // The question over a memory, or none, as its description reads.
  async function asked(memory: MemoryUpdates | null) {
    const made = await ready((made) => {
      made.store.state.memory = memory
    })
    const { default: UpdateQuestion } = await import('../../src/components/UpdateQuestion.vue')
    const root = document.createElement('div')
    document.body.append(root)
    const app = createApp(UpdateQuestion, { agent: 'Rowan' })
    app.mount(root)
    await flush()
    const said = () => text(root, '#update-question-says')
    return { made, said, app }
  }
  const FIRST = 'Everything so far goes into Rowan’s memory, and context usage resets.'

  it('tells when the next automatic update is, by its distance or by the hour, and nothing where that is not known', async () => {
    const { made, said, app } = await asked(updated(SIX_AGO, new Date(Date.now() + 3.5 * 3600000).toISOString()))
    const seen = [said()]
    made.store.state.memory = updated(SIX_AGO, null)
    await flush()
    seen.push(said())
    made.store.state.memory = null
    await flush()
    seen.push(said())
    app.unmount()
    expect(seen).toEqual([`${FIRST} The next automatic update is in 3 hours.`, `${FIRST} The next automatic update is at 04:00.`, FIRST])
  })

  it('is word for word, with the agent’s name, and Cancel first with the focus', async () => {
    await ready((made) => {
      made.store.state.memory = null
    })
    const { default: UpdateQuestion } = await import('../../src/components/UpdateQuestion.vue')
    const root = document.createElement('div')
    document.body.append(root)
    const said: string[] = []
    const app = createApp(UpdateQuestion, { agent: 'Rowan', onCancel: () => said.push('cancel'), onGo: () => said.push('go') })
    app.mount(root)
    await flush()
    const seen = {
      heading: text(root, '#update-question-title'),
      says: text(root, '#update-question-says'),
      name: text(root, '#update-question-says bdi'),
      answers: [...root.querySelectorAll('button')].map((button) => button.textContent?.trim()),
      focus: document.activeElement?.id,
    }
    ;(root.querySelector('#update-go') as HTMLButtonElement).click()
    root.querySelector('#update-question')?.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
    app.unmount()
    expect(seen).toEqual({
      heading: 'Update memory now?',
      says: 'Everything so far goes into Rowan’s memory, and context usage resets.',
      name: 'Rowan',
      answers: ['Cancel', 'Update now'],
      focus: 'update-cancel',
    })
    expect(said).toEqual(['go', 'cancel'])
  })
})

describe('a notice of a wrap-up elsewhere', () => {
  it('reads the memory’s updates again, on a device with no earlier message', async () => {
    const made = fake()
    let opened: ((number: number) => void) | null = null
    let noticed: ((number: number, kind: string) => void) | null = null
    made.api.notices = (handlers) =>
      new Promise(() => {
        opened = (number) => handlers.open?.(number)
        noticed = (number, kind) => handlers.notice?.(number, kind)
      })
    const numbered = <T,>(read: () => Promise<T>) => async () => ({ ...((await read()) as object), notice: 1 }) as T
    made.api.messages = numbered(made.api.messages)
    made.api.permissions = numbered(made.api.permissions)
    made.api.unsavedSessions = numbered(made.api.unsavedSessions)
    made.api.names = numbered(made.api.names)
    made.api.memory = numbered(made.api.memory!)
    made.api.models = numbered(made.api.models)
    await made.store.start()
    await settle()
    opened!(1)
    made.advance(GATHER)
    await settle()
    const before = made.calls.memory
    made.world.memory = { latest: 'done', updated_at: SIX_AGO, day_start_hour: 4, next_update_at: NEXT }
    noticed!(2, 'session')
    made.advance(GATHER)
    await settle()
    expect(made.calls.memory).toBe(before + 1)
    expect(made.store.state.earlier).toBeNull()
    expect(made.store.state.memory).toEqual(updated(SIX_AGO))
  })
})

describe('the log’s entry of who updated the memory', () => {
  it('says who, as the memory keeps it, and never what was not kept', async () => {
    const { plain } = await import('../../src/lib/grants')
    const { sentenceOf } = await import('../../src/lib/log')
    const says = (fields: Record<string, string>) =>
      plain(
        sentenceOf({
          id: 1,
          time: '2026-12-13T09:12:00.000+08:00',
          level: 'debug',
          component: 'api_server',
          name: 'memory.consolidation_requested_by',
          message_id: null,
          session: 'yesterday',
          task: null,
          duration_ms: 3,
          outcome: 'ok',
          repeated: 1,
          last_time: null,
          fields: Object.entries(fields),
        }),
      )
    expect(says({ by: 'user' })).toBe('Read who updated the memory: you.')
    expect(says({ by: 'schedule' })).toBe('Read who updated the memory: automatic.')
    expect(says({})).toBe('Read who updated the memory: not recorded.')
  })
})

describe('the context from half full', () => {
  it('is reckoned by the bar’s own measure alone, as the bar rounds it', async () => {
    const { contextHalf, contextPercent, contextShare } = await import('../../src/lib/context')
    const numbers = (tokens: number) => ({ tokens, window: 1000 })
    expect([contextHalf(numbers(494)), contextHalf(numbers(495)), contextHalf(numbers(500)), contextHalf(null)]).toEqual([false, true, true, false])
    expect(contextPercent(numbers(495))).toBe(Math.round((contextShare(numbers(495)) ?? 0) * 100))
    expect(contextHalf({ tokens: null, window: 1000 })).toBe(false)
  })

  it('is read again when a memory task ends, so that the top says how the update stands', () => {
    expect(READS_FOR.memory).toContain('updates')
  })
})
