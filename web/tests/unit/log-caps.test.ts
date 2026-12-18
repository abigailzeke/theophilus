// What the App holds and draws is capped: no more than HELD_MOST entries,
// those farthest from the reader let go; and no string drawn past
// TEXT_MOST characters, with what is left out said.

import { createApp, h, nextTick } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import LogEntryRow from '../../src/components/LogEntryRow.vue'
import type { LogApi, LogQuery } from '../../src/lib/api'
import { plain } from '../../src/lib/grants'
import { createLogStore, HELD_MOST, sentenceOf, type LogEntry } from '../../src/lib/log'
import { capText, TEXT_MOST } from '../../src/lib/logtext'
import { settle } from './kit-mount'

// A log of count entries, IDs from 1, read as the server reads it.
function server(count: number) {
  let last = count
  const at = (id: number) => new Date(Date.UTC(2026, 11, 1) + id * 1000).toISOString()
  const shown = (id: number) => ({ id, time: at(id), level: 'info', component: 'agent', name: 'tool_called', message_id: null, session: null, task: null, duration_ms: null, outcome: null, repeated: 1, last_time: null, fields: {} })
  const queries: LogQuery[] = []
  const api: LogApi = {
    read: async (query) => {
      queries.push(query)
      const ids: number[] = []
      for (let id = last; id >= 1 && ids.length <= 100; id -= 1) if (id < (query.before ?? Infinity) && id > (query.after ?? 0)) ids.push(id)
      const page = ids.slice(0, 100)
      return { ok: true, data: { entries: page.map(shown), before: ids.length > 100 ? page[page.length - 1] : null, dropped: 0, oldest_time: at(1) } }
    },
    readMessage: async () => ({ ok: true, data: { id: 'x', entries: [], complete: true } }),
  }
  return { api, queries, add: (more: number) => (last += more) }
}

const ids = (entries: LogEntry[]) => [entries[0]?.id, entries.at(-1)?.id, entries.length]

describe('the entries held', () => {
  it('pages back past the most held by letting the newest go, which the pill counts as newer', async () => {
    const log = server(HELD_MOST + 250)
    const store = createLogStore({ api: log.api })
    await store.openAll()
    while (store.state.before !== null) await store.older()
    expect(ids(store.state.entries)).toEqual([HELD_MOST, 1, HELD_MOST])
    expect(store.state.gapAbove).toBe(250)
    // The pill: the top read again.
    await store.readTop()
    expect(ids(store.state.entries)).toEqual([HELD_MOST + 250, HELD_MOST + 151, 100])
    expect(store.state.gapAbove).toBe(0)
  })

  it('lets the oldest go when newer ones come with the reader near the top, so that "Show older" reads them again', async () => {
    const log = server(150)
    const store = createLogStore({ api: log.api })
    await store.openAll()
    while (store.state.entries.length < HELD_MOST) {
      log.add(80)
      await store.newer(undefined, 'top')
    }
    expect(store.state.entries.length).toBe(HELD_MOST)
    const top = store.state.entries[0].id
    expect(store.state.before).toBe(store.state.entries.at(-1)?.id)
    expect(store.state.gapAbove).toBe(0)
    log.add(5)
    expect(await store.newer(undefined, 'top')).toBe(5)
    expect(store.state.entries[0].id).toBe(top + 5)
    expect(store.state.entries.length).toBe(HELD_MOST)
  })

  it('only counts newer ones past the most held when the reader is near the bottom', async () => {
    const log = server(150)
    const store = createLogStore({ api: log.api })
    await store.openAll()
    while (store.state.entries.length < HELD_MOST) {
      log.add(80)
      await store.newer(undefined, 'top')
    }
    const held = ids(store.state.entries)
    log.add(5)
    expect(await store.newer(undefined, 'bottom')).toBe(0)
    expect(ids(store.state.entries)).toEqual(held)
    expect(store.state.gapAbove).toBe(5)
  })

  it('holds no more than the most from one answer, however many it gives', async () => {
    const many = Array.from({ length: 150000 }, (_, index) => ({ id: 150000 - index, time: '2026-12-11T14:13:05.123+08:00', level: 'info', component: 'agent', name: 'tool_called', fields: {} }))
    const store = createLogStore({
      api: { read: async () => ({ ok: true, data: { entries: many, before: null, dropped: 0, oldest_time: '2026-11-11T00:00:00.000+08:00' } }), readMessage: async () => ({ ok: true, data: {} }) },
    })
    await store.openAll()
    expect(ids(store.state.entries)).toEqual([150000, 150001 - HELD_MOST, HELD_MOST])
    // What was left out is older, and "Show older" reads it.
    expect(store.state.before).toBe(150001 - HELD_MOST)
  })
})

describe('a string drawn', () => {
  it('is cut at the most the App draws, counted in characters, never inside a mark', () => {
    expect(TEXT_MOST).toBe(4000)
    expect(capText('é'.repeat(200000))).toMatchObject({ shown: TEXT_MOST, total: 200000 })
    expect(capText('é'.repeat(200000)).text).toHaveLength(TEXT_MOST)
    // A character outside the first plane is one character.
    const faces = '\u{1f600}'.repeat(TEXT_MOST + 1)
    expect(capText(faces)).toMatchObject({ shown: TEXT_MOST, total: TEXT_MOST + 1 })
    expect(capText(faces).text).toHaveLength(TEXT_MOST * 2)
    expect(capText('short')).toEqual({ text: 'short', shown: 5, total: 5 })
    // A mark the cut would split is left out whole.
    const marked = `${'x'.repeat(TEXT_MOST - 3)}hidden and more`
    expect(capText(marked)).toMatchObject({ text: 'x'.repeat(TEXT_MOST - 3), shown: TEXT_MOST - 3 })
  })

  it('says what is left out, in a sentence and in an opened row, and draws within the cut', async () => {
    const huge = 'é'.repeat(200000)
    const entry: LogEntry = {
      id: 1,
      time: '2026-12-11T14:13:05.123+08:00',
      level: 'info',
      component: 'agent',
      name: huge,
      message_id: huge,
      session: null,
      task: null,
      duration_ms: null,
      outcome: null,
      repeated: 1,
      last_time: null,
      fields: [
        ['tool', 'Bash'],
        ['command', huge],
      ],
    }
    const said = plain(sentenceOf({ ...entry, name: 'tool_called' }))
    expect(said).toContain(' (showing 4,000 of 200,000 characters).')
    expect(said.length).toBeLessThan(TEXT_MOST + 200)
    const root = document.createElement('div')
    document.body.append(root)
    const app = createApp({ render: () => h('ol', [h(LogEntryRow, { entry })]) })
    app.mount(root)
    await nextTick()
    ;(root.querySelector('[data-testid=log-entry-row] button') as HTMLButtonElement).click()
    await settle()
    const notes = [...root.querySelectorAll('[data-testid=log-said]')].map((note) => note.textContent)
    const marks = root.querySelectorAll('[data-testid=foreign-code]').length
    app.unmount()
    // The unknown name in the sentence, and in the opened row the name, the
    // message ID and the command.
    expect(notes).toEqual(Array(3).fill(' (showing 4,000 of 200,000 characters)'))
    expect(marks).toBe(TEXT_MOST * 4)
  })
})

afterEach(() => {
  document.body.innerHTML = ''
})
