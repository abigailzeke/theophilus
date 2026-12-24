// @ts-nocheck: reads the server's own list from its file, which the App's types do not cover.
//
// The kinds of tool: the App knows every kind the server's registry has,
// read from the registry's own list, and has an icon for each, no two alike
// and none the one a tool of no kind it knows has (PanelMark). A kind is
// drawn where the panel is about nothing but a tool, and what a panel's mark
// says it is about is drawn whatever its kind.

import { readFileSync } from 'node:fs'
import path from 'node:path'
import { h } from 'vue'
import { expect, it } from 'vitest'
import PanelMark from '../../src/components/PanelMark.vue'
import { KINDS, kindOf } from '../../src/lib/panel-mark'
import { mount } from './kit-mount'

const REGISTRY = readFileSync(path.resolve(process.cwd(), '../src/theophilus/tool_registry.py'), 'utf8')
const given = /^KINDS = \(([^)]*)\)/m.exec(REGISTRY)[1].split(',').map((name) => new RegExp(`^${name.trim()} = "(.*)"$`, 'm').exec(REGISTRY)[1])

// What is drawn of each mark with its kind, by its lines.
async function drawn(...marks) {
  const { root, unmount } = await mount(() => marks.map(([mark, kind]) => h(PanelMark, { mark, kind })))
  const icons = [...root.children].map((icon) => (icon.querySelector('svg') ?? icon).innerHTML)
  unmount()
  return icons
}

it('are known to the App, every one the registry has, and no other', () => {
  expect(given.length).toBeGreaterThan(3)
  expect([...KINDS].sort()).toEqual([...given].sort())
  expect(given.map(kindOf)).toEqual(given)
  expect(['a kind of no version', 'constructor', '', 7, null, undefined].map(kindOf)).toEqual(Array(6).fill(null))
})

it('have an icon each, no two alike, and a tool of none has that of any tool', async () => {
  const icons = await drawn(...given.map((kind) => ['tool', kind]), ['tool', null], ['tool', undefined])
  expect(icons.includes('')).toBe(false)
  expect(new Set(icons).size).toBe(given.length + 1)
  expect(icons.at(-1)).toBe(icons.at(-2))
})

it('give way to what a panel says it is about', async () => {
  const [alone, ...ofKinds] = await drawn(['mail', null], ...given.map((kind) => ['mail', kind]))
  expect(new Set(ofKinds)).toEqual(new Set([alone]))
})
