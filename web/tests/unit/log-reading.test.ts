// The log as the App reads it: paging back with the filters kept, newer
// entries with the filters kept, a damaged log begun again, an answer
// overtaken, what a failure says, one message's entries, and the shape of
// an entry.

import { describe, expect, it } from 'vitest'
import type { LogApi, LogQuery, Result } from '../../src/lib/api'
import { createLogStore, shapeEntry, shapePage } from '../../src/lib/log'
import { W } from '../../src/lib/words'

const LEVELS: Record<string, number> = { debug: 10, info: 20, warning: 30, error: 40 }

interface Kept {
  id: number
  at: number
  level: string
  component: string
  name: string
  message_id?: string | null
  fields?: Record<string, unknown>
}

// A log as the server keeps it, read as part 8 of the design reads it.
function server() {
  const kept: Kept[] = []
  let next = 1
  let clock = Date.parse('2026-12-11T09:00:00.000Z')
  const queries: LogQuery[] = []
  const messages: string[] = []
  const world = {
    kept,
    queries,
    messages,
    answer: null as Result<unknown> | null,
    gate: null as Promise<void> | null,
    add(level: string, component: string, name = 'tool_called', extra: Partial<Kept> = {}) {
      clock += 1000
      kept.push({ id: next++, at: clock, level, component, name, ...extra })
    },
    reset() {
      kept.length = 0
      next = 1
      world.add('error', 'log', 'reset', { fields: { reason: 'damaged' } })
    },
  }
  const shown = (entry: Kept) => ({
    id: entry.id,
    time: new Date(entry.at).toISOString(),
    level: entry.level,
    component: entry.component,
    name: entry.name,
    message_id: entry.message_id ?? null,
    session: null,
    task: null,
    duration_ms: null,
    outcome: null,
    repeated: 1,
    last_time: null,
    fields: entry.fields ?? {},
  })
  const api: LogApi = {
    read: async (query) => {
      queries.push(query)
      if (world.gate) await world.gate
      if (world.answer) return world.answer
      const matching = kept
        .filter((entry) => LEVELS[entry.level] >= LEVELS[query.level])
        .filter((entry) => !query.components.length || query.components.includes(entry.component))
        .filter((entry) => entry.id < (query.before ?? Infinity) && entry.id > (query.after ?? 0))
        .reverse()
      const page = matching.slice(0, 100)
      return {
        ok: true,
        data: {
          entries: page.map(shown),
          before: matching.length > 100 ? page[page.length - 1].id : null,
          dropped: 2,
          oldest_time: kept.length ? new Date(kept[0].at).toISOString() : null,
        },
      }
    },
    readMessage: async (id) => {
      messages.push(id)
      if (world.answer) return world.answer
      const all = kept.filter((entry) => entry.message_id === id)
      // Its newest few, oldest first, as the server gives its newest 1,000.
      return { ok: true, data: { id, entries: all.slice(-3).map(shown), complete: all.length <= 3 } }
    },
  }
  return { api, world }
}

const ids = (entries: Array<{ id: number }>) => entries.map((entry) => entry.id)

describe('the whole log, paged back', () => {
  it('asks for each older page before the oldest held, with the same level and parts, until nothing older is kept', async () => {
    const { api, world } = server()
    for (let index = 0; index < 250; index += 1) world.add('info', index % 2 ? 'agent' : 'provider')
    for (let index = 0; index < 60; index += 1) world.add(index % 3 ? 'warning' : 'debug', 'guardrails', 'decided')
    for (let index = 0; index < 40; index += 1) world.add('info', 'api_server', 'request')
    const log = createLogStore({ api })
    await log.openAll()
    await log.setLevel('info')
    await log.setParts(['agent', 'permissions'])
    expect(world.queries.at(-1)).toEqual({ level: 'info', components: ['agent', 'provider', 'guardrails'] })
    expect(log.state.entries).toHaveLength(100)
    let pages = 1
    while (log.state.before !== null) {
      const before = log.state.before
      const oldest = Math.min(...ids(log.state.entries))
      await log.older()
      pages += 1
      expect(world.queries.at(-1)).toEqual({ level: 'info', components: ['agent', 'provider', 'guardrails'], before })
      expect(before).toBe(oldest)
    }
    expect(pages).toBe(3)
    // Every matching entry once, newest first: 250 of the agent's and 40
    // warnings of Guardrails, and none of the rest.
    expect(log.state.entries).toHaveLength(290)
    expect(new Set(ids(log.state.entries)).size).toBe(290)
    expect(ids(log.state.entries)).toEqual([...ids(log.state.entries)].sort((a, b) => b - a))
    expect(log.state.entries.every((entry) => ['agent', 'provider', 'guardrails'].includes(entry.component) && entry.level !== 'debug')).toBe(true)
    // Nothing more is asked once the end is reached.
    const asked = world.queries.length
    await log.older()
    expect(world.queries.length).toBe(asked)
  })

  it('asks for every part by naming none, and for the parts chosen by their components', async () => {
    const { api, world } = server()
    world.add('info', 'agent')
    const log = createLogStore({ api })
    await log.openAll()
    expect(world.queries.at(-1)).toEqual({ level: 'info', components: [] })
    await log.setParts(['memory', 'settings'])
    expect(world.queries.at(-1)?.components).toEqual(['worker', 'memory_task', 'memory', 'wrap_up', 'user_settings', 'naming', 'agent_photo'])
    // With the last part chosen removed by its chip, every part again.
    await log.removePart('memory')
    await log.removePart('settings')
    expect(world.queries.at(-1)?.components).toEqual([])
    // With no part chosen, nothing is asked and nothing is shown.
    const asked = world.queries.length
    await log.setParts([])
    expect(world.queries.length).toBe(asked)
    expect(log.state.entries).toEqual([])
  })
})

describe('newer entries while the screen is in view', () => {
  it('asks after the newest held, with the same filters, and puts what came at the top', async () => {
    const { api, world } = server()
    for (let index = 0; index < 30; index += 1) world.add(index % 2 ? 'warning' : 'info', index % 3 ? 'agent' : 'chat_turn')
    const log = createLogStore({ api })
    await log.openAll()
    await log.setLevel('warning')
    await log.setParts(['agent'])
    const newest = Math.max(...ids(log.state.entries))
    world.add('warning', 'agent')
    world.add('info', 'agent')
    world.add('error', 'chat_turn')
    world.add('error', 'provider')
    let prepared = 0
    const came = await log.newer(() => {
      prepared += 1
    })
    expect(world.queries.at(-1)).toEqual({ level: 'warning', components: ['agent', 'provider'], after: newest })
    expect(came).toBe(2)
    expect(prepared).toBe(1)
    expect(log.state.entries[0].component).toBe('provider')
    expect(log.state.entries[1].level).toBe('warning')
    expect(ids(log.state.entries)).toEqual([...ids(log.state.entries)].sort((a, b) => b - a))
    // Nothing new: nothing changes, and the screen is not told to prepare.
    expect(await log.newer(() => (prepared += 1))).toBe(0)
    expect(prepared).toBe(1)
  })

  // The reader keeps what they hold and
  // their place, and the top is read only when the pill is pressed.
  it('keeps what it holds when more than a page came, counts them, and reads the top only when asked', async () => {
    const { api, world } = server()
    for (let index = 0; index < 10; index += 1) world.add('info', 'agent')
    const log = createLogStore({ api })
    await log.openAll()
    for (let index = 0; index < 150; index += 1) world.add('info', 'agent')
    let prepared = 0
    expect(await log.newer(() => (prepared += 1))).toBe(0)
    expect(world.queries.at(-1)?.after).toBe(10)
    expect(ids(log.state.entries)).toEqual([10, 9, 8, 7, 6, 5, 4, 3, 2, 1])
    expect(prepared).toBe(0)
    expect(log.state).toMatchObject({ manyAbove: true, gapAbove: 100 })
    // Later ones are counted after the newest the log gave, not again.
    world.add('info', 'agent')
    await log.newer()
    expect(world.queries.at(-1)?.after).toBe(160)
    expect(log.state.gapAbove).toBe(101)
    expect(log.state.entries).toHaveLength(10)
    // The pill pressed.
    await log.readTop()
    expect(world.queries.at(-1)).toEqual({ level: 'info', components: [] })
    expect(log.state.entries[0].id).toBe(161)
    expect(log.state).toMatchObject({ manyAbove: false, gapAbove: 0, begunAgain: false, before: 62 })
  })

  it('keeps what it holds when the log was begun again, though its new IDs are below those held, and says so', async () => {
    const { api, world } = server()
    for (let index = 0; index < 20; index += 1) world.add('info', 'agent')
    const log = createLogStore({ api })
    await log.openAll()
    world.reset()
    world.add('info', 'theophilus', 'started')
    expect(await log.newer()).toBe(0)
    expect(log.state.begunAgain).toBe(true)
    expect(log.state.entries).toHaveLength(20)
    // Nothing more is asked until the pill is pressed.
    const asked = world.queries.length
    await log.newer()
    expect(world.queries.length).toBe(asked)
    await log.readTop()
    expect(log.state.entries.map((entry) => entry.name)).toEqual(['started', 'reset'])
    expect(log.state.begunAgain).toBe(false)
  })

  it('says the log was begun again when its reset comes among the newer entries, and when paging back meets it', async () => {
    const { api, world } = server()
    for (let index = 0; index < 5; index += 1) world.add('info', 'agent')
    const log = createLogStore({ api })
    await log.openAll()
    world.add('error', 'log', 'reset', { fields: { reason: 'damaged' } })
    expect(await log.newer()).toBe(0)
    expect(log.state.begunAgain).toBe(true)
    expect(log.state.entries).toHaveLength(5)

    const second = server()
    for (let index = 0; index < 150; index += 1) second.world.add('info', 'agent')
    const paged = createLogStore({ api: second.api })
    await paged.openAll()
    second.world.reset()
    await paged.older()
    expect(paged.state.begunAgain).toBe(true)
    expect(paged.state.entries).toHaveLength(100)
  })

  it('drops an answer begun before the filters changed', async () => {
    const { api, world } = server()
    for (let index = 0; index < 5; index += 1) world.add('info', 'agent')
    world.add('error', 'chat_turn')
    const log = createLogStore({ api })
    await log.openAll()
    world.add('info', 'agent')
    let open = () => {}
    world.gate = new Promise((resolve) => (open = resolve))
    const late = log.newer()
    world.gate = null
    await log.setLevel('error')
    open()
    expect(await late).toBe(0)
    expect(log.state.entries.map((entry) => entry.level)).toEqual(['error'])
  })
})

describe('when the log cannot be read', () => {
  it('says so, asks nothing more while it follows, and reads again when the user tries again', async () => {
    const { api, world } = server()
    world.add('info', 'agent')
    const log = createLogStore({ api })
    world.answer = { ok: false, kind: 'refused', status: 503, error: 'log_unavailable', message: 'The log cannot be read now.' }
    await log.openAll()
    expect(log.state.failure).toBe(W.log.unavailable)
    const asked = world.queries.length
    await log.follow()
    expect(world.queries.length).toBe(asked)
    world.answer = null
    expect(await log.tryAgain()).toBe('top')
    expect(log.state.failure).toBeNull()
    expect(log.state.entries).toHaveLength(1)
  })

  it('stops following once a check for newer entries fails, keeps what it holds, and checks again when the user tries again', async () => {
    const { api, world } = server()
    world.add('info', 'agent')
    const log = createLogStore({ api })
    await log.openAll()
    world.answer = { ok: false, kind: 'refused', status: 503, error: 'log_unavailable', message: 'The log cannot be read now.' }
    await log.follow()
    expect(log.state.failure).toBe(W.log.unavailable)
    expect(log.state.entries).toHaveLength(1)
    const asked = world.queries.length
    await log.follow()
    await log.follow()
    expect(world.queries.length).toBe(asked)
    world.answer = null
    world.add('info', 'agent')
    expect(await log.tryAgain()).toBe(1)
    expect(world.queries.at(-1)).toEqual({ level: 'info', components: [], after: 1 })
    expect(log.state.failure).toBeNull()
    expect(log.state.entries).toHaveLength(2)
  })

  it('has a sentence for the server not answering, and for anything else', async () => {
    const { api, world } = server()
    const log = createLogStore({ api })
    world.answer = { ok: false, kind: 'unreachable' }
    await log.openAll()
    expect(log.state.failure).toBe(W.log.unreachable)
    world.answer = { ok: false, kind: 'refused', status: 400, error: 'bad_request', message: 'level is wrong' }
    await log.openAll()
    expect(log.state.failure).toBe(W.log.failed)
  })
})

describe('one message’s entries', () => {
  it('reads its newest by the message’s ID, oldest first, and says when older ones were left out', async () => {
    const { api, world } = server()
    for (let index = 0; index < 5; index += 1) world.add('info', 'chat_turn', 'began', { message_id: 'm/1' })
    world.add('info', 'chat_turn', 'began', { message_id: 'other' })
    const log = createLogStore({ api })
    await log.openMessage({ id: 'm/1', time: null, text: 'Plan it.' })
    expect(world.messages).toEqual(['m/1'])
    expect(ids(log.state.entries)).toEqual([3, 4, 5])
    expect(log.state.complete).toBe(false)
    // While it is in view, read whole again.
    await log.follow()
    expect(world.messages).toEqual(['m/1', 'm/1'])
  })

  it('says when the ID is not one a message can have', async () => {
    const { api, world } = server()
    const log = createLogStore({ api })
    world.answer = { ok: false, kind: 'refused', status: 400, error: 'bad_request', message: '' }
    await log.openMessage({ id: '\0', time: null, text: '' })
    expect(log.state.failure).toBe(W.log.badMessage)
  })
})

describe('the shape of an entry', () => {
  it('drops an entry with no whole ID, and keeps of its fields only strings, numbers and booleans', () => {
    expect(shapeEntry({ id: '1', component: 'agent', name: 'x' })).toBeNull()
    expect(shapeEntry({ id: 1.5 })).toBeNull()
    expect(shapeEntry(null)).toBeNull()
    const entry = shapeEntry({ id: 3, level: 'info', component: 'agent', name: 'tool_called', fields: { tool: 'Bash', rows: 7, open: true, odd: { a: 1 }, none: null, list: [1] } })
    expect(entry?.fields).toEqual([
      ['tool', 'Bash'],
      ['rows', 7],
      ['open', true],
    ])
  })

  it('keeps a field named as a member of every object as a field, and changes no object', () => {
    const entry = shapeEntry(JSON.parse('{"id": 4, "component": "agent", "name": "x", "fields": {"__proto__": "polluted", "constructor": "c"}}'))
    expect(entry?.fields).toEqual([
      ['__proto__', 'polluted'],
      ['constructor', 'c'],
    ])
    expect(({} as Record<string, unknown>).polluted).toBeUndefined()
    expect(Object.getPrototypeOf(entry?.fields)).toBe(Array.prototype)
  })

  it('reads a page whose members are missing or of the wrong kind as empty', () => {
    expect(shapePage({ entries: 'no', before: '12', dropped: -3, oldest_time: 5 })).toEqual({ entries: [], before: null, dropped: 0, oldest_time: null })
    expect(shapePage({ events: [{ id: 1 }] }).entries).toEqual([])
  })
})
