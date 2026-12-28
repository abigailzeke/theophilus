// A time that is no time is said as an unknown time: only ISO 8601 with
// its offset is read, nothing is guessed from anything else, and such an
// entry makes no day heading of its own.

import { createApp, h, nextTick } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import LogEntryRow from '../../src/components/LogEntryRow.vue'
import { plain } from '../../src/lib/grants'
import { dayGroups, sentenceOf, type LogEntry, type LogValue } from '../../src/lib/log'
import { nanosecondOf, timeOf } from '../../src/lib/when'
import { settle } from './kit-mount'

function entry(id: number, time: string, fields: Record<string, LogValue> = {}, name = 'tool_called'): LogEntry {
  return {
    id,
    time,
    level: 'info',
    component: name === 'opened' ? 'log' : 'agent',
    name,
    message_id: null,
    session: null,
    task: null,
    duration_ms: null,
    outcome: null,
    repeated: 1,
    last_time: null,
    fields: Object.entries(fields),
  }
}

afterEach(() => {
  document.body.innerHTML = ''
})

describe('a time read', () => {
  it('reads ISO 8601 with its offset, to the minute, the second or a fraction of it', () => {
    expect(timeOf('2026-12-11T14:13:05.123+08:00')?.toISOString()).toBe('2026-12-11T06:13:05.123Z')
    expect(timeOf('2026-12-11T14:13:05Z')?.toISOString()).toBe('2026-12-11T14:13:05.000Z')
    expect(timeOf('2026-12-11T14:13-05:30')?.toISOString()).toBe('2026-12-11T19:43:00.000Z')
    expect(timeOf('2026-12-11T14:13:05.123456789+00:00')?.toISOString()).toBe('2026-12-11T14:13:05.123Z')
    expect(timeOf('2028-02-29T00:00:00Z')?.toISOString()).toBe('2028-02-29T00:00:00.000Z')
  })

  it('reads nothing else as a time, a time with no offset least of all', () => {
    for (const text of ['1', '', '2026-12-11T14:13:05', '2026-12-11', '2026-12-11 14:13:05Z', '2026-02-30T00:00:00Z', '2027-02-29T00:00:00Z', '2026-13-01T00:00:00Z',
      '2026-12-11T24:00:00Z', '2026-12-11T14:60:00Z', '2026-12-11T14:13:61Z', '2026-12-11T14:13:05+24:00', 'Fri Dec 11 2026', '1765433585000', ' 2026-12-11T14:13:05Z', '2026-12-11T14:13:05z']) {
      expect(timeOf(text)).toBeNull()
    }
  })
})

describe('the nanosecond of a time', () => {
  it('is all of it, since 1970, with nine digits after the second, with fewer and with none, by its offset', () => {
    expect(nanosecondOf('2026-12-11T06:13:05.123456789+00:00')).toBe(1796969585123456789n)
    expect(nanosecondOf('2026-12-11T14:13:05.123456789+08:00')).toBe(1796969585123456789n)
    expect(['2026-12-11T06:13:05.1234Z', '2026-12-11T06:13:05.12Z', '2026-12-11T06:13:05Z', '2026-12-11T00:43-05:30'].map(nanosecondOf)).toEqual([1796969585123400000n, 1796969585120000000n, 1796969585000000000n, 1796969580000000000n])
    // One nanosecond apart, which no number of JavaScript's tells.
    expect(nanosecondOf('2026-12-11T06:13:05.123456790Z')! - nanosecondOf('2026-12-11T06:13:05.123456789Z')!).toBe(1n)
  })

  it('counts back from 1970 before it', () => {
    expect(['1969-12-31T23:59:58.500000001Z', '1970-01-01T00:00:00Z'].map(nanosecondOf)).toEqual([-1499999999n, 0n])
  })

  it('is none of what is no time of the server’s form', () => {
    for (const text of ['', 'soon', '2026-12-11', '2026-12-11T14:13:05', '2026-02-30T00:00:00Z', '2026-12-11T14:13:05.1234567891Z', null, undefined]) expect(nanosecondOf(text)).toBeNull()
  })
})

describe('a time that is no time, drawn', () => {
  it('makes no day heading of its own, staying with the day of its neighbours', () => {
    const now = new Date('2026-12-11T12:00:00Z')
    const groups = dayGroups(
      [
        entry(5, '2026-12-11T11:00:00Z'),
        entry(4, '1'),
        entry(3, '2026-12-11T14:13:05'),
        entry(2, '2026-12-11T10:00:00Z'),
        entry(1, '2026-12-10T10:00:00Z'),
      ],
      now,
      'UTC',
    )
    expect(groups.map((group) => [group.label, group.entries.map((each) => each.id)])).toEqual([
      ['Today', [5, 4, 3, 2]],
      ['Yesterday', [1]],
    ])
    // First, it takes the day of the entry after it; with no time anywhere,
    // it is under no heading.
    expect(dayGroups([entry(2, 'x'), entry(1, '2026-12-10T10:00:00Z')], now, 'UTC').map((group) => group.label)).toEqual(['Yesterday'])
    expect(dayGroups([entry(1, 'x')], now, 'UTC').map((group) => group.label)).toEqual([''])
  })

  it('says it as an unknown time in the row, with no attribute of a time, and what was given only when the row is opened', async () => {
    const root = document.createElement('div')
    document.body.append(root)
    const app = createApp({ render: () => h('ol', [h(LogEntryRow, { entry: { ...entry(1, '2026-12-11T14:13:05'), repeated: 3, last_time: 'later' } })]) })
    app.mount(root)
    await nextTick()
    const closed = { time: root.querySelector('[data-testid=entry-time]')?.textContent, datetime: root.querySelectorAll('time').length }
    ;(root.querySelector('[data-testid=log-entry-row] button') as HTMLButtonElement).click()
    await settle()
    const rows = Object.fromEntries([...root.querySelectorAll('[data-testid=entry-fields] dt')].map((term) => [term.textContent?.trim(), term.nextElementSibling?.textContent]))
    app.unmount()
    expect(closed).toEqual({ time: 'Unknown time', datetime: 0 })
    expect(rows).toMatchObject({ Time: 'Unknown time', 'Raw time': '2026-12-11T14:13:05', Repeated: '×3, until an unknown time', 'Raw last time': 'later' })
  })

  it('says a time in a field that is no time as an unknown time', () => {
    expect(plain(sentenceOf(entry(1, '2026-12-11T14:13:05Z', { kept: 3, oldest: '2026-12-01 09:00' }, 'opened')))).toBe('Opened the log: 3 entries, from an unknown time.')
  })
})
