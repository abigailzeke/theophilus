// The agent's bio, as lib/bio.ts reads it: the memory's profile drawn as
// its text, none where the memory keeps none, and a failure by why, for
// every answer the route can give and for a body not of its shape; and one
// reading of it, which says that it reads until its answer comes, each
// time it is asked, says when what shows it may open, and passes over an
// answer it no longer waits for. And the log's words for the memory's read
// of it, which say only whether there is one.

import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Result } from '../../src/lib/api'
import { bioOf, createBio, OPENS_WITHIN } from '../../src/lib/bio'
import { plain } from '../../src/lib/grants'
import { sentenceOf } from '../../src/lib/log'

const PROFILE = '## Facts\n\n- Rowan keeps Ines’s diary.'
const refused = (status: number, error: string): Result<unknown> => ({ ok: false, kind: 'refused', status, error, message: '' })

describe('an answer of the agent’s profile', () => {
  it('is drawn as its text, as the memory keeps it', () => {
    expect(bioOf({ ok: true, data: { profile: PROFILE } })).toEqual({ state: 'drawn', text: PROFILE })
  })

  it('is none where the memory keeps none, or nothing but white space', () => {
    for (const profile of [null, '', ' \n']) expect(bioOf({ ok: true, data: { profile } })).toEqual({ state: 'none' })
  })

  it('is a failure by why: the memory, no answer, or anything else, a body not of its shape among them', () => {
    expect(bioOf(refused(503, 'memory_unavailable'))).toEqual({ state: 'failed', why: 'memory' })
    expect(bioOf({ ok: false, kind: 'unreachable' })).toEqual({ state: 'failed', why: 'unreachable' })
    expect(bioOf(refused(500, 'failed'))).toEqual({ state: 'failed', why: 'failed' })
    for (const data of [null, 'words', [], {}, { profile: 7 }, { profile: { text: PROFILE } }]) expect(bioOf({ ok: true, data })).toEqual({ state: 'failed', why: 'failed' })
  })
})

// A bio whose every answer the test gives, by `answers`, in order.
function held() {
  const answers: Array<(result: Result<unknown>) => void> = []
  return { ...createBio(() => new Promise((resolve) => answers.push(resolve))), answers }
}
const found: Result<unknown> = { ok: true, data: { profile: PROFILE } }

describe('a reading of the bio', () => {
  afterEach(() => vi.useRealTimers())

  it('says that it reads until its answer comes, at the first and at each after', async () => {
    const { reading, read, answers } = held()
    const states = [reading.value.state]
    for (const result of [refused(500, 'failed'), found]) {
      const answered = read()
      states.push(reading.value.state)
      answers.shift()!(result)
      await answered
      states.push(reading.value.state)
    }
    expect(states).toEqual(['reading', 'reading', 'failed', 'reading', 'drawn'])
  })

  it('may be opened once its answer is in, whatever it is', async () => {
    vi.useFakeTimers()
    const states: string[] = []
    for (const result of [found, { ok: true, data: { profile: null } } as Result<unknown>, refused(500, 'failed')]) {
      const { reading, open, answers } = held()
      let opened = false
      void open().then(() => (opened = true))
      await vi.advanceTimersByTimeAsync(OPENS_WITHIN - 1)
      const before = opened
      answers[0]!(result)
      await vi.advanceTimersByTimeAsync(0)
      states.push(`${before} ${opened} ${reading.value.state}`)
    }
    expect(states).toEqual(['false true drawn', 'false true none', 'false true failed'])
  })

  it('may be opened 400 ms after it was asked where no answer is in, and takes the answer when it comes', async () => {
    vi.useFakeTimers()
    const { reading, open, answers } = held()
    let opened = false
    void open().then(() => (opened = true))
    await vi.advanceTimersByTimeAsync(399)
    const before = opened
    await vi.advanceTimersByTimeAsync(1)
    const states = [reading.value.state]
    answers[0]!(found)
    await vi.advanceTimersByTimeAsync(0)
    states.push(reading.value.state)
    expect({ before, opened, states }).toEqual({ before: false, opened: true, states: ['reading', 'drawn'] })
  })

  it('reads once for however many times it is asked to open before it may, and again after', async () => {
    const { open, answers } = held()
    const first = open()
    const second = open()
    answers[0]!(found)
    await Promise.all([first, second])
    const once = answers.length
    void open()
    expect([once, answers.length]).toEqual([1, 2])
  })

  it('passes over the answer of a reading let go, and of one that another has followed', async () => {
    const { reading, open, close, answers } = held()
    const first = open()
    close()
    answers[0]!(found)
    await first
    const states = [reading.value.state]
    void open()
    close()
    const third = open()
    answers[1]!(found)
    answers[2]!({ ok: true, data: { profile: null } })
    await third
    states.push(reading.value.state)
    expect(states).toEqual(['reading', 'none'])
  })
})

describe('the log’s entry of the memory’s read', () => {
  it('says whether there is a profile, and nothing more', () => {
    const says = (outcome: string, fields: Array<[string, boolean]>) =>
      plain(sentenceOf({ id: 1, time: '2026-12-23T09:12:00.000+08:00', level: 'debug', component: 'api_server', name: 'memory.agent_profile', message_id: null, session: null, task: null, duration_ms: 3, outcome, repeated: 1, last_time: null, fields }))
    expect(says('ok', [['present', true]])).toBe('Read the agent’s profile.')
    expect(says('ok', [['present', false]])).toBe('Checked for the agent’s profile: none.')
    expect(says('MemoryUnavailable', [])).toBe('Reading the agent’s profile failed: MemoryUnavailable.')
  })
})
