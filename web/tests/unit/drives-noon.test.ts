// @ts-nocheck: run by Node, importing the drives' helpers, which the App's types do not cover.
// @vitest-environment node
//
// The clock that a drive sets where the days it reads are to be the same at
// every hour: Node's and a page's are the same noon, and run on; and the
// dozen files of the Files view's drive, which the real clock spreads over a
// day too many just after midnight in London, stand on the drive's days.

import { readFileSync } from 'node:fs'
import path from 'node:path'
import { runInNewContext } from 'node:vm'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { NOON, fromNoon } from '../../e2e/noon.mjs'
import { DOZEN, daysHeld } from '../../e2e/outputs-dozen.mjs'
import { outputDays } from '../../src/lib/outputs'
import { dayKey, dayLabel } from '../../src/lib/when'
import { W } from '../../src/lib/words'

const LONDON = 'Europe/London'

// The headings the Files view gives the dozen, by the clock as it stands.
function headings() {
  const now = new Date()
  const files = DOZEN.map(([, , minutes]) => ({ changed: new Date(now.getTime() - minutes * 60000) }))
  return outputDays(files, (date) => dayKey(date, LONDON)).map(({ outputs }) => dayLabel(outputs[0].changed, now, W.outputs, LONDON))
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] })
})
afterEach(() => {
  vi.useRealTimers()
})

describe('the clock a drive sets', () => {
  it('is noon in Node and in its page, whatever the hour, and runs on in both', async () => {
    vi.setSystemTime('2026-12-26T00:05:00Z')
    const real = Date
    const scripts = []
    await fromNoon()({ evaluateOnNewDocument: async (script) => scripts.push(script) })
    const page = { Date: real }
    runInNewContext(scripts[0], page)
    const read = () => [Date.now(), new Date().getTime(), page.Date.now(), new page.Date().getTime()].map((at) => at - NOON)
    const set = read()
    vi.setSystemTime('2026-12-26T00:05:02Z')
    expect({ set, later: read() }).toEqual({ set: [0, 0, 0, 0], later: [2000, 2000, 2000, 2000] })
    expect(new Date('2026-12-26').getTime()).toBe(real.parse('2026-12-26'))
  })

  it.each(['log.mjs', 'files-view.mjs'])('is set by %s, and in each page it opens', (drive) => {
    const source = readFileSync(path.resolve(__dirname, '../../e2e', drive), 'utf8')
    expect({ node: /^const setClock = fromNoon\(\)$/m.test(source), pages: /^ +await setClock\(page\)$/m.test(source) }).toEqual({ node: true, pages: true })
  })

  it('keeps the dozen files on the days their drive reads, where the real clock, in the first quarter of an hour after midnight, does not', () => {
    const atMidnight = Array.from({ length: 15 }, (_, minute) => {
      vi.setSystemTime(Date.parse('2026-12-26T00:00:00Z') + minute * 60000)
      return daysHeld(headings())
    })
    fromNoon()
    expect({ atMidnight, atNoon: daysHeld(headings()) }).toEqual({ atMidnight: Array(15).fill(false), atNoon: true })
  })
})
