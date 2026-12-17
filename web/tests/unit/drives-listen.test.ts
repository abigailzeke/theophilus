// @ts-nocheck: run by Node, reading files, which the App's types do not cover.
// @vitest-environment node
//
// What e2e/drive.mjs promises the drives, read from the drives' own
// source: that every page of the App a drive opens is listened to before it
// opens, and that what each page heard is read by a check. A page that is
// not heard, or heard and never asked, lets a policy violation through.

import { readdirSync, readFileSync } from 'node:fs'
import path from 'node:path'
import { describe, expect, it } from 'vitest'

const E2E = path.resolve(__dirname, '../../e2e')
const NOT_DRIVES = new Set(['drive.mjs', 'stub.mjs', 'chrome.mjs', 'python.mjs', 'behind.mjs', 'log-entries.mjs'])

const drives = readdirSync(E2E)
  .filter((name) => name.endsWith('.mjs') && !name.startsWith('look') && !NOT_DRIVES.has(name))
  .map((name) => ({ name, source: readFileSync(path.join(E2E, name), 'utf8') }))

// The App's own address, as the drives hold it: a page sent to it opens
// the App. A literal or a template with a path opens something else.
const APP_ADDRESS = /^(?:stub\.url|url|server\.url|urls\.get\(\w+\))\s*[,)]/

// Each page a drive makes, with the source from it to the next page made.
function pages(source: string) {
  const made = [...source.matchAll(/(?:const |let )?(\w+) = await [\w.]+\.newPage\(\)/g)]
  return made.map((match, index) => ({
    page: match[1],
    line: source.slice(0, match.index).split('\n').length,
    after: source.slice(match.index, made[index + 1]?.index ?? source.length),
  }))
}

// Each function that makes a page, listens to it into a list of its own
// and hands the list back to its caller alone, with the list's name. A
// list also kept in one of the drive's own is read there.
function listeningFactories(source: string) {
  return [...source.matchAll(/async function (\w+)\([^)]*\)[^{]*\{([\s\S]*?)\n\}/g)].flatMap(([, name, body]) => {
    const own = /const (\w+) = \[\][\s\S]*?await listen\(\w+, \1\b/.exec(body)
    if (!own || new RegExp(`\\.push\\(${own[1]}\\)`).test(body)) return []
    return new RegExp(`return \\{[^}]*\\b${own[1]}\\b`).test(body) ? [{ name, list: own[1] }] : []
  })
}

describe('the drives', () => {
  it('listen to every page of the App before it opens', () => {
    const unheard = drives.flatMap(({ name, source }) =>
      pages(source).flatMap(({ page, line, after }) => {
        const opened = [...after.matchAll(new RegExp(`\\b${page}\\.goto\\(`, 'g'))].find((call) => APP_ADDRESS.test(after.slice(call.index + call[0].length)))
        if (!opened) return []
        const listened = after.search(new RegExp(`\\blisten\\(${page}\\b`))
        return listened >= 0 && listened < opened.index ? [] : [`${name}:${line} ${page}`]
      }),
    )
    expect(unheard).toEqual([])
  })

  it('read what every page heard', () => {
    const unread = drives.flatMap(({ name, source }) =>
      listeningFactories(source).flatMap(({ name: factory, list }) =>
        [...source.matchAll(new RegExp(`const \\{([^}]*)\\} = await ${factory}\\(`, 'g'))]
          .filter(([, taken]) => !new RegExp(`\\b${list}\\b`).test(taken))
          .map((call) => `${name}:${source.slice(0, call.index).split('\n').length} ${factory}()`),
      ),
    )
    expect(unread).toEqual([])
  })
})
