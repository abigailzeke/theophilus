// The log in the App: sentences that say no more than their entry knows,
// a mark of the server's masking, and the log's store holding many
// entries.

import { describe, expect, it } from 'vitest'
import { plain } from '../../src/lib/grants'
import { createLogStore, HELD_MOST, sentenceOf, shapeEntry, type LogEntry } from '../../src/lib/log'

function entry(component: string, name: string, fields: Record<string, unknown> = {}, outcome: string | null = null): LogEntry {
  const shaped = shapeEntry({ id: 1, time: '2026-12-11T14:13:05.123+08:00', level: 'info', component, name, message_id: null, session: null, task: null, duration_ms: null, outcome, repeated: 1, last_time: null, fields })
  if (!shaped) throw new Error('not an entry')
  return shaped
}
const says = (each: LogEntry) => plain(sentenceOf(each))

describe('a sentence says no more than its entry holds', () => {
  // A word field is dropped by the server when its value does not match
  // the vocabulary's pattern (design, part 4), so its absence is not its
  // usual value.
  it('a tool call whose result was dropped is not said to have returned', () => {
    expect(says(entry('agent', 'tool_returned', { tool: 'Bash', command: 'make' }))).not.toMatch(/ returned/)
  })
  it('a log set aside for a reason that was dropped is not said to have been damaged', () => {
    expect(says(entry('log', 'reset', {}))).not.toMatch(/damaged/)
  })
  it('a start whose flag is missing is not said to have found nothing to wrap up', () => {
    expect(says(entry('scheduler', 'at_start', {}))).not.toMatch(/found nothing/)
  })
  it('a new day whose flag is missing is not said to have had nothing to wrap up', () => {
    expect(says(entry('scheduler', 'at_day_start', {}))).not.toMatch(/nothing to wrap up/)
  })
  it('a memory task whose flag is missing is not said to have run', () => {
    expect(says(entry('memory_task', 'ran', {}))).not.toMatch(/^Ran a memory task/)
  })
  it('a removal whose flag is missing is not said to have removed a grant', () => {
    expect(says(entry('guardrails', 'user_settings.remove_grant', {}))).not.toMatch(/^Removed a saved grant/)
  })
})

describe('a mark of the server\'s masking against the same text written by the agent', () => {
  it('a command the agent wrote with "<hidden>" in it does not read the same as one Theophilus masked', () => {
    // The server writes its mask as U+E000, a token, U+E001, so the masked
    // command carries one, and the App must tell the two apart.
    const masked = entry('agent', 'tool_called', { tool: 'Bash', command: 'export TOKEN=hidden && ./deploy.sh' })
    // The same characters, as a command could hold them before masking.
    const written = entry('agent', 'tool_called', { tool: 'Bash', command: 'export TOKEN=<hidden> && ./deploy.sh' })
    expect(says(masked)).not.toBe(says(written))
    expect(sentenceOf(masked)).toContainEqual({ mark: 'hidden' })
    expect(sentenceOf(written)).not.toContainEqual({ mark: 'hidden' })
  })
})

describe('the store holding many entries', () => {
  it('pages back past 150,000 entries held without throwing', async () => {
    const many = Array.from({ length: 150000 }, (_, index) => ({
      id: 300000 - index, time: '2026-12-11T14:13:05.123+08:00', level: 'info', component: 'agent', name: 'tool_called',
      message_id: null, session: null, task: null, duration_ms: null, outcome: 'ok', repeated: 1, last_time: null, fields: {},
    }))
    let call = 0
    const store = createLogStore({
      api: {
        read: async () => {
          call += 1
          if (call === 1) return { ok: true, data: { entries: many, before: 150001, dropped: 0, oldest_time: '2026-11-11T00:00:00.000+08:00' } }
          return { ok: true, data: { entries: [{ ...many[0], id: 10 }], before: null, dropped: 0, oldest_time: '2026-11-11T00:00:00.000+08:00' } }
        },
        readMessage: async () => ({ ok: true, data: { id: 'x', entries: [], complete: true } }),
      },
    })
    await store.openAll()
    await expect(store.older()).resolves.toBeUndefined()
    // The App holds no
    // more than HELD_MOST entries, letting the farthest from the reader go;
    // paging back, those are the newest.
    expect(store.state.entries.length).toBe(HELD_MOST)
    expect(store.state.entries.at(-1)?.id).toBe(10)
  })
})
