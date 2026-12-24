// @ts-nocheck: reads the server's own list from its file, which the App's types do not cover.
//
// The marks of panels: the App knows every word the server may mark one by,
// read from the server's own list, and has an icon for each of its own, no
// two alike, the App's own arch for one of them (PanelMark).

import { readFileSync } from 'node:fs'
import path from 'node:path'
import { h } from 'vue'
import { expect, it } from 'vitest'
import PanelMark from '../../src/components/PanelMark.vue'
import { MARKS, markOf } from '../../src/lib/panel-mark'
import { mount } from './kit-mount'

const DEFINITIONS = readFileSync(path.resolve(process.cwd(), '../src/theophilus/panel_definitions.py'), 'utf8')

it('are known to the App, every one the server may give', () => {
  const [, given] = /^MARKS = \{([^}]*)\}/m.exec(DEFINITIONS)
  const words = [...given.matchAll(/"([^"]*)"/g)].map(([, word]) => word)
  expect(words.length).toBeGreaterThan(5)
  expect(words.filter((word) => markOf(word) !== word)).toEqual([])
  expect(markOf('a word of no version')).toBe('tool')
})

it('have an icon each, no two alike, hidden from a screen reader and in the colour of the words beside them', async () => {
  const { root, unmount } = await mount(() => MARKS.map((mark) => h(PanelMark, { mark, class: 'size-9' })))
  const icons = [...root.children]
  const drawn = icons.map((icon) => (icon.querySelector('svg') ?? icon).innerHTML)
  expect([icons.length, new Set(drawn).size, drawn.includes('')]).toEqual([MARKS.length, MARKS.length, false])
  expect(icons.every((icon) => icon.getAttribute('aria-hidden') === 'true' && icon.classList.contains('text-current') && icon.classList.contains('size-9') && !icon.classList.contains('size-icon-sm'))).toBe(true)
  expect(icons.filter((icon) => icon.matches('[data-testid=panel-mark]:has(path[d^="M5 20.25V10.5"])')).map((icon) => icon.dataset.mark)).toEqual(['memory'])
  unmount()
})
