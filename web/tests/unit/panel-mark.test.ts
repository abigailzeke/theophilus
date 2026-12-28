// @ts-nocheck: reads the server's own list from its file, which the App's types do not cover.
//
// The marks of panels: the App knows every word the server may mark one by,
// read from the server's own list, and has an icon for each of its own, no
// two alike, the App's own arch for one of them (PanelMark). And a panel's own
// icon, in its mark's place: as the mask of one element, and in no other way.

import { readFileSync } from 'node:fs'
import path from 'node:path'
import { h, nextTick, ref } from 'vue'
import { expect, it, onTestFinished, vi } from 'vitest'
import PanelMark from '../../src/components/PanelMark.vue'
import { MARKS, markOf } from '../../src/lib/panel-mark'
import { mount } from './kit-mount'

const DEFINITIONS = readFileSync(path.resolve(process.cwd(), '../src/theophilus/panel_definitions.py'), 'utf8')

it('are known to the App, every one the server may give', () => {
  const [, given] = /^MARKS = \(([^)]*)\)/m.exec(DEFINITIONS)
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

// What the browser is asked to draw, each of which the test then says it could
// not, since jsdom loads no picture.
function pictures() {
  const asked = []
  vi.stubGlobal('Image', class { constructor() { asked.push(this) } })
  onTestFinished(() => vi.unstubAllGlobals())
  return asked
}
const ICON = 'data:image/svg+xml;base64,PHN2Zy8+'

it('gives its place to an icon of the panel’s own, which is the mask of one element in the colour of the words beside it, and nothing of it markup', async () => {
  const asked = pictures()
  const { root, unmount } = await mount(() => h(PanelMark, { mark: 'mail', kind: 'module', icon: ICON, class: 'size-9' }))
  const [drawn] = root.children
  expect([root.childElementCount, drawn.localName, drawn.childNodes.length, drawn.getAttribute('aria-hidden'), drawn.dataset.testid, drawn.dataset.mark]).toEqual([1, 'span', 0, 'true', 'panel-mark', 'icon'])
  expect(drawn.style.getPropertyValue('--icon')).toBe(`url(${ICON})`)
  // Where the user's own colours take the place of a page's, in one of theirs.
  expect([...drawn.classList]).toEqual(expect.arrayContaining(['bg-current', 'forced-colors:bg-[CanvasText]', 'mask-(--icon)', 'size-9']))
  expect(asked.map(({ src }) => src)).toEqual([ICON])
  unmount()
})

it('stands where the browser cannot draw the panel’s icon, and where it has none, and gives way to another icon', async () => {
  const asked = pictures()
  const icon = ref(ICON)
  const { root, unmount } = await mount(() => h(PanelMark, { mark: 'mail', icon: icon.value }))
  const marks = [root.firstElementChild.dataset.mark]
  const becomes = async (change) => {
    change()
    await nextTick()
    marks.push(root.firstElementChild.dataset.mark)
  }
  await becomes(() => asked[0].onerror())
  await becomes(() => (icon.value = `${ICON.slice(0, -4)}AAAA`))
  await becomes(() => (icon.value = null))
  // One that failed late, once another has its place, takes nothing from that.
  await becomes(() => (icon.value = `${ICON.slice(0, -4)}BBBB`))
  await becomes(() => asked[1].onerror())
  expect(marks).toEqual(['icon', 'mail', 'icon', 'mail', 'icon', 'icon'])
  expect(asked.length).toBe(3)
  unmount()
})
