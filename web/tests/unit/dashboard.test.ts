// The dashboard as the App holds it (lib/dashboard.ts): what its shaping
// takes and passes over of an untrusted answer; opening it, a failure and
// trying again; a panel refreshed at its own control and by a notice, what
// it showed kept, with its time, where it could not be; a panel shown and
// hidden, one choice at a time; and nothing read or kept once it is closed.

import { describe, expect, it } from 'vitest'
import type { Result } from '../../src/lib/api'
import { createDashboard, drawnBlocks, panelsOf, sentenceFor, type Panel } from '../../src/lib/dashboard'
import { settle } from './fake'

const TIME = '2026-12-24T04:00:00+08:00'
const panel = (id: string, given: Record<string, unknown> = {}) => ({ id, title: `The ${id}`, tool: null, state: null, shown: true, blocks: [{ kind: 'text', text: `What ${id} holds.` }], failure: null, ...given })
const ok = (...panels: Record<string, unknown>[]): Result<unknown> => ({ ok: true, data: { panels } })
const refused = (error: string, status = 500): Result<unknown> => ({ ok: false, kind: 'refused', status, error, message: '' })
const UNREACHABLE: Result<unknown> = { ok: false, kind: 'unreachable' }

// A dashboard whose reads and choices each wait for the answer the test
// gives them, in the order they were made, by a clock the test sets.
function made() {
  const reads: ((answer: Result<unknown>) => void)[] = []
  const choices: { id: string; shown: boolean; answer: (answer: Result<unknown>) => void }[] = []
  const clock = { now: new Date('2026-12-23T12:00:00Z') }
  const dashboard = createDashboard(
    () => new Promise((resolve) => reads.push(resolve)),
    (id, shown) => new Promise((answer) => choices.push({ id, shown, answer })),
    () => clock.now,
  )
  return {
    dashboard,
    state: dashboard.state,
    choices,
    clock,
    asked: () => reads.length,
    async read(answer: Result<unknown>) {
      reads.shift()!(answer)
      await settle()
    },
    async chose(answer: Result<unknown>) {
      choices.shift()!.answer(answer)
      await settle()
    },
  }
}
async function opened(...panels: Record<string, unknown>[]) {
  const one = made()
  one.dashboard.open()
  await one.read(ok(...panels))
  return one
}
const texts = (panels: Panel[]) => panels.map(({ blocks }) => blocks.map((block) => (block.kind === 'text' ? block.text : block.kind)))

describe('an answer', () => {
  it('is shaped: each kind of block with its fields, its times read', () => {
    const [shaped] = panelsOf({
      panels: [
        panel('all', {
          tool: 'account:claude.ai Example Mail',
          state: 'connected',
          blocks: [
            { kind: 'text', text: 'A line.' },
            { kind: 'list', items: [{ title: 'plan.md', time: TIME }, { title: 'Lunch', note: 'The market', detail: 'With Nina', time: '2026-12-24', until: '2026-12-25' }] },
            { kind: 'pairs', pairs: [{ name: 'Tools', value: '7' }, { name: 'Next', time: TIME }] },
            { kind: 'meter', label: 'Week', share: 0.37, resets_at: TIME },
            { kind: 'status', tone: 'good', text: 'Updated' },
          ],
        }),
      ],
    })!
    const time = { date: new Date(TIME), whole: false }
    expect(shaped).toEqual({
      id: 'all', title: 'The all', tool: 'account:claude.ai Example Mail', state: 'connected', shown: true, failure: null,
      blocks: [
        { kind: 'text', text: 'A line.' },
        { kind: 'list', items: [{ title: 'plan.md', note: null, detail: null, time }, { title: 'Lunch', note: 'The market', detail: 'With Nina', time: { date: new Date(2026, 11, 24), whole: true } }] },
        { kind: 'pairs', pairs: [{ name: 'Tools', value: '7' }, { name: 'Next', value: time }] },
        { kind: 'meter', label: 'Week', share: 0.37, resetsAt: time },
        { kind: 'status', tone: 'good', text: 'Updated' },
      ],
    })
  })

  it('passes over a block, an item, a pair and a panel not of its shape, and takes one ID once', () => {
    const shaped = panelsOf({
      panels: [
        panel('one', {
          blocks: [
            null, 'text', { kind: 'picture', src: 'x' }, { kind: 'constructor' }, { kind: 'text' }, { kind: 'text', text: '' }, { kind: 'list', items: [] }, { kind: 'list', items: 'plan.md' },
            { kind: 'pairs', pairs: [{ name: 'Next', time: 'soon' }] }, { kind: 'meter', label: 'Week', share: 2, resets_at: TIME }, { kind: 'meter', label: 'Week', share: 0.5 }, { kind: 'status', tone: 'wanting', text: 'x' },
            { kind: 'list', items: [{ note: 'no title' }, { title: 'kept', note: 7, time: 'soon' }] }, { kind: 'text', text: 'kept' },
          ],
        }),
        panel('one', { title: 'Again' }), panel(''), panel('two', { title: null }), panel('three', { shown: 'yes' }), 'four', null, panel('five', { blocks: null, failure: 7 }),
      ],
    })!
    expect(shaped.map(({ id, title }) => [id, title])).toEqual([['one', 'The one'], ['five', 'The five']])
    expect(shaped[0].blocks).toEqual([{ kind: 'list', items: [{ title: 'kept', note: null, detail: null, time: null }] }, { kind: 'text', text: 'kept' }])
    expect(shaped[1]).toMatchObject({ blocks: [], failure: null })
  })

  it('is no dashboard without a list of panels', () => {
    for (const given of [null, [], 'panels', {}, { panels: {} }]) expect(panelsOf(given)).toBeNull()
  })
})

describe('what a panel draws', () => {
  const shown = (state: string | null, blocks: unknown[] = []) => drawnBlocks(panelsOf({ panels: [panel('one', { tool: state && 'connection:fares', state, blocks })] })![0])

  it('is its blocks, after its tool’s state where it shows a tool, in words and a tone', () => {
    expect(shown(null, [{ kind: 'text', text: 'x' }])).toEqual([{ kind: 'text', text: 'x' }])
    expect(shown('connected', [{ kind: 'text', text: 'x' }])).toEqual([{ kind: 'status', tone: 'good', text: 'Connected' }, { kind: 'text', text: 'x' }])
    expect(['needs sign-in', 'failed', 'pending', 'disabled', 'not seen', 'constructor'].map((state) => shown(state)[0])).toEqual([
      { kind: 'status', tone: 'wanting', text: 'Needs sign-in' },
      { kind: 'status', tone: 'wrong', text: 'Failed' },
      { kind: 'status', tone: 'waiting', text: 'Still connecting' },
      { kind: 'status', tone: 'waiting', text: 'Turned off' },
      { kind: 'status', tone: 'waiting', text: 'Not checked yet' },
      { kind: 'status', tone: 'waiting', text: 'constructor' },
    ])
  })

  it('says a failure by its kind, and one it does not know in the other words', () => {
    expect([sentenceFor('gone', { gone: 'It went.' }, 'No.'), sentenceFor('constructor', { gone: 'It went.' }, 'No.')]).toEqual(['It went.', 'No.'])
  })
})

describe('the dashboard', () => {
  it('is reading until its first answer, then holds its panels, each with when it was read', async () => {
    const one = made()
    one.dashboard.open()
    expect(one.state).toMatchObject({ phase: 'reading', failure: null, panels: [] })
    await one.read(ok(panel('memory'), panel('fares', { shown: false, blocks: [] })))
    expect(one.state.phase).toBe('shown')
    expect(one.state.panels.map(({ id, shown, at, refreshing, saving }) => [id, shown, at, refreshing, saving])).toEqual([['memory', true, one.clock.now, false, false], ['fares', false, one.clock.now, false, false]])
  })

  it.each([['no answer', UNREACHABLE, 'unreachable'], ['a refusal', refused('settings_unreadable'), 'settings_unreadable'], ['another body', { ok: true, data: [] } as Result<unknown>, 'failed']])('says why where its first read gets %s, and reads again when asked', async (_, answer, kind) => {
    const one = made()
    one.dashboard.open()
    await one.read(answer)
    expect(one.state).toMatchObject({ phase: 'failed', failure: kind })
    one.dashboard.retry()
    expect(one.state).toMatchObject({ phase: 'reading', failure: null })
    await one.read(ok(panel('memory')))
    expect(one.state).toMatchObject({ phase: 'shown', failure: null })
    // With nothing failed there is nothing to try again.
    one.dashboard.retry()
    expect([one.state.phase, one.asked()]).toEqual(['shown', 0])
  })

  it('is read again by a notice with nothing said, and a read of it that fails changes nothing', async () => {
    const one = await opened(panel('memory'))
    const { at } = one.state.panels[0]
    one.clock.now = new Date('2026-12-23T12:10:00Z')
    one.dashboard.refresh()
    expect(one.state).toMatchObject({ phase: 'shown', panels: [{ refreshing: false }] })
    await one.read(UNREACHABLE)
    expect(one.state).toMatchObject({ phase: 'shown', failure: null, panels: [{ failure: null, at }] })
    one.dashboard.refresh()
    await one.read(ok(panel('memory', { blocks: [{ kind: 'text', text: 'Newer.' }] })))
    expect([texts(one.state.panels), one.state.panels[0].at]).toEqual([[['Newer.']], one.clock.now])
  })

  it('reads once more after a read that was out as a notice came, once for however many came', async () => {
    const one = await opened(panel('memory'))
    one.dashboard.refresh()
    one.dashboard.refresh()
    one.dashboard.refresh()
    expect(one.asked()).toBe(1)
    await one.read(ok(panel('memory')))
    expect(one.asked()).toBe(1)
    await one.read(ok(panel('memory')))
    expect(one.asked()).toBe(0)
  })
})

describe('a panel refreshed at its own control', () => {
  it('is refreshing, what it shows kept, and it alone, until the answer, which is every panel’s', async () => {
    const one = await opened(panel('memory'), panel('usage'))
    one.clock.now = new Date('2026-12-23T12:10:00Z')
    one.dashboard.refresh('usage')
    expect([one.state.panels.map(({ refreshing }) => refreshing), texts(one.state.panels)]).toEqual([[false, true], [['What memory holds.'], ['What usage holds.']]])
    await one.read(ok(panel('memory'), panel('usage')))
    expect(one.state.panels.map(({ refreshing, at }) => [refreshing, at])).toEqual([[false, one.clock.now], [false, one.clock.now]])
  })

  it('says why where the read fails, and keeps what it showed with its time; another panel says nothing', async () => {
    const one = await opened(panel('memory'), panel('usage'))
    const { at } = one.state.panels[1]
    one.clock.now = new Date('2026-12-23T12:10:00Z')
    one.dashboard.refresh('usage')
    await one.read(UNREACHABLE)
    expect(one.state.panels.map(({ failure, refreshing, at }) => ({ failure, refreshing, at }))).toEqual([{ failure: null, refreshing: false, at }, { failure: 'unreachable', refreshing: false, at }])
    expect(texts(one.state.panels)[1]).toEqual(['What usage holds.'])
    // The next answer, by a notice, takes the failure away.
    one.dashboard.refresh()
    await one.read(ok(panel('memory'), panel('usage')))
    expect(one.state.panels[1]).toMatchObject({ failure: null, at: one.clock.now })
  })

  it('waits for a read made after it was asked for, not for one that was out', async () => {
    const one = await opened(panel('usage'))
    one.dashboard.refresh()
    one.dashboard.refresh('usage')
    await one.read(ok(panel('usage', { blocks: [{ kind: 'text', text: 'Older.' }] })))
    expect([one.state.panels[0].refreshing, one.asked()]).toEqual([true, 1])
    await one.read(ok(panel('usage', { blocks: [{ kind: 'text', text: 'Newer.' }] })))
    expect([one.state.panels[0].refreshing, texts(one.state.panels)]).toEqual([false, [['Newer.']]])
  })
})

describe('a panel the server could not fill', () => {
  it('holds nothing where it never did, and what it showed before, with its time, where it did', async () => {
    const one = await opened(panel('memory', { blocks: [], failure: 'memory_unavailable' }), panel('usage'))
    expect(one.state.panels[0]).toMatchObject({ blocks: [], failure: 'memory_unavailable', at: null })
    const { at } = one.state.panels[1]
    one.clock.now = new Date('2026-12-23T12:10:00Z')
    one.dashboard.refresh()
    await one.read(ok(panel('memory'), panel('usage', { blocks: [], failure: 'failed' })))
    expect(one.state.panels[0]).toMatchObject({ failure: null, at: one.clock.now })
    expect(one.state.panels[1]).toMatchObject({ failure: 'failed', at })
    expect(texts(one.state.panels)).toEqual([['What memory holds.'], ['What usage holds.']])
  })
})

describe('a choice', () => {
  it('is saving until the server answers, and is then as the server has it', async () => {
    const one = await opened(panel('memory'), panel('fares', { shown: false, blocks: [] }))
    void one.dashboard.choose('fares', true)
    await settle()
    expect([one.choices[0].id, one.choices[0].shown, one.state.panels[1].saving, one.state.panels[1].shown]).toEqual(['fares', true, true, false])
    // A second press while it is saving is none.
    void one.dashboard.choose('fares', true)
    await settle()
    expect(one.choices.length).toBe(1)
    await one.chose(ok(panel('memory'), panel('fares')))
    expect(one.state.panels[1]).toMatchObject({ shown: true, saving: false, notSaved: null })
    expect(texts(one.state.panels)[1]).toEqual(['What fares holds.'])
  })

  it('goes to the server once the one before it has been answered', async () => {
    const one = await opened(panel('memory'), panel('usage'))
    void one.dashboard.choose('memory', false)
    void one.dashboard.choose('usage', false)
    await settle()
    expect([one.choices.map(({ id }) => id), one.state.panels.map(({ saving }) => saving)]).toEqual([['memory'], [true, true]])
    await one.chose(ok(panel('memory', { shown: false, blocks: [] }), panel('usage')))
    expect([one.choices.map(({ id }) => id), one.state.panels.map(({ saving, shown }) => [saving, shown])]).toEqual([['usage'], [[false, false], [true, true]]])
  })

  it('that was not kept says why, and the dashboard is read again for what the server holds', async () => {
    const one = await opened(panel('memory'))
    void one.dashboard.choose('memory', false)
    await settle()
    await one.chose(refused('newer_version', 409))
    expect(one.state.panels[0]).toMatchObject({ shown: true, saving: false, notSaved: 'newer_version' })
    await one.read(ok(panel('memory')))
    expect(one.state.panels[0].notSaved).toBe('newer_version')
    void one.dashboard.choose('memory', false)
    await settle()
    expect(one.state.panels[0].notSaved).toBeNull()
  })

  it('is not undone by a read that was out as it was made', async () => {
    const one = await opened(panel('memory'))
    one.dashboard.refresh()
    void one.dashboard.choose('memory', false)
    await settle()
    await one.chose(ok(panel('memory', { shown: false, blocks: [] })))
    await one.read(ok(panel('memory')))
    expect([one.state.panels[0].shown, one.asked()]).toEqual([false, 1])
    await one.read(ok(panel('memory', { shown: false, blocks: [] })))
    expect([one.state.panels[0].shown, one.asked()]).toEqual([false, 0])
  })
})

describe('a share whose window has started again', () => {
  it('has lapsed once its time has come, until it is read again', async () => {
    const meter = (resets: string) => panel('usage', { blocks: [{ kind: 'meter', label: 'Week', share: 0.9, resets_at: resets }] })
    const one = await opened(panel('memory'), meter('2026-12-23T12:05:00Z'))
    expect(one.dashboard.lapsed(new Date('2026-12-23T12:04:59Z'))).toBe(false)
    one.clock.now = new Date('2026-12-23T12:05:00Z')
    expect(one.dashboard.lapsed(one.clock.now)).toBe(true)
    // A server whose clock is behind may give the same share again, which
    // is not read for ever.
    one.dashboard.refresh()
    await one.read(ok(meter('2026-12-23T12:05:00Z')))
    expect(one.dashboard.lapsed(new Date('2026-12-23T12:06:00Z'))).toBe(false)
  })
})

describe('a dashboard closed', () => {
  it('holds nothing, reads nothing and passes over what was asked before', async () => {
    const one = await opened(panel('memory'))
    one.dashboard.refresh()
    void one.dashboard.choose('memory', false)
    await settle()
    one.dashboard.close()
    await one.read(ok(panel('memory')))
    await one.chose(ok(panel('memory')))
    one.dashboard.refresh()
    expect([one.state.panels, one.asked()]).toEqual([[], 0])
    one.dashboard.open()
    expect([one.state.phase, one.asked()]).toEqual(['reading', 1])
  })
})
