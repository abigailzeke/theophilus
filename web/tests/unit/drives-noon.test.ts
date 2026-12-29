// @ts-nocheck: run by Node, importing the drives' helpers, which the App's types do not cover.
// @vitest-environment node
//
// The clock that a drive sets where the days it reads are to be the same at
// every hour: Node's and a page's are the same noon, and run on, and are put to
// another moment together, in a page that is open and as it is loaded anew; and
// the dozen files of the Files view's drive, which the real clock spreads over a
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

  it('is put to another moment in Node and in each page given, as it stands and as it is loaded anew, by one script, and in no other', async () => {
    vi.setSystemTime('2026-12-26T00:05:00Z')
    const real = Date
    const later = Date.parse('2027-04-16T00:00:05Z')
    // A page as the browser has it: its scripts, by a number each, run on its Date
    // as it is loaded.
    const pages = [1, 2].map(() => {
      const scripts = new Map()
      const page = {
        window: null,
        scripts,
        evaluateOnNewDocument: async (script) => (scripts.set(scripts.size + 1, script), { identifier: scripts.size }),
        removeScriptToEvaluateOnNewDocument: async (identifier) => scripts.set(identifier, ''),
        evaluate: async (run, given) => runInNewContext(`(${run})(${given})`, page.window),
        load() {
          page.window = { Date: real }
          for (const script of scripts.values()) runInNewContext(script, page.window)
        },
      }
      return page
    })
    const setClock = fromNoon()
    for (const page of pages) await setClock(page)
    for (const page of pages) page.load()
    const read = () => [Date.now(), ...pages.map(({ window }) => window.Date.now())]
    const set = read()
    await setClock.to(later, pages[0])
    const moved = read()
    vi.setSystemTime('2026-12-26T00:05:02Z')
    for (const page of pages) page.load()
    expect({ set, moved, anew: read(), scripts: [...pages[0].scripts.values()].filter(Boolean).length }).toEqual({ set: [NOON, NOON, NOON], moved: [later, later, NOON], anew: [later + 2000, later + 2000, NOON + 2000], scripts: 1 })
  })

  it.each(['log.mjs', 'files-view.mjs', 'module-panels.mjs'])('is set by %s, and in each page it opens', (drive) => {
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
