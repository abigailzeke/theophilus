// @ts-nocheck: run by Node, reading files, which the App's types do not cover.
// @vitest-environment node
//
// The code every panel of the dashboard is drawn from, read from its
// files: no panel the server ships is named in it, by its ID or by its
// title, so that a tool added tomorrow is drawn as those are. It fails on
// the day somebody writes a panel's own by hand.

import { readdirSync, readFileSync } from 'node:fs'
import path from 'node:path'
import { describe, expect, it } from 'vitest'

const SRC = path.resolve(__dirname, '../../src')
const BLOCKS = 'components/ui/block'
const FILES = ['lib/dashboard.ts', 'lib/glance.ts', 'components/DashboardBlock.vue', ...readdirSync(path.join(SRC, BLOCKS)).map((file) => `${BLOCKS}/${file}`)]
const { panels } = JSON.parse(readFileSync(path.resolve(__dirname, '../../../src/theophilus/panel_definitions.json'), 'utf8'))
const NAMES = panels.flatMap(({ id, title }) => [id, title])

// The names that stand in code as words of their own, its comments aside.
const uncommented = (code) => code.replace(/\/\*[\s\S]*?\*\/|<!--[\s\S]*?-->|(?<!:)\/\/.*$/gm, ' ')
const standsIn = (code) => (name) => new RegExp(`(?<![\\w-])${name}(?![\\w-])`).test(code)
const namedIn = (code) => NAMES.filter(standsIn(uncommented(code)))

describe('the code every panel is drawn from', () => {
  it('names no panel the server ships', () => {
    expect(NAMES.length).toBeGreaterThan(7)
    expect(FILES.length).toBeGreaterThan(8)
    expect(FILES.flatMap((file) => namedIn(readFileSync(path.join(SRC, file), 'utf8')).map((name) => `${file}: ${name}`))).toEqual([])
  })

  it.each(NAMES)('would be found out by a branch on %s, and not by a word of a comment', (name) => {
    for (const code of [`if (panel.id === '${name}') draw()`, `<p v-if="title === '${name}'">`, `const TILES = { '${name}': Ring }`]) expect(namedIn(code)).toContain(name)
    expect(namedIn(`// ${name}\n/* ${name} */ <!-- ${name} --> call()`)).toEqual([])
  })
})
