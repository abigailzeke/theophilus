// A thing lifted from the kit's Wall and let go where it stands (lib/drag.ts
// and lib/wall.ts, as Wall.vue joins them): over boards drawn at random, at
// every number of columns there is, for every thing on each, wherever on it
// the mouse takes it, the order is the one the wall was given. jsdom lays
// nothing out, so the grid is laid out here: rows of 60 at the least and 12
// between them, the last of those a thing spans as high as the thing needs,
// which stretches what stands beside it. A browser shares that among them all,
// and a thing keeps its place however the rows come out.

import { h, nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { type Thing, Wall } from '../../src/components/ui/wall'
import { anyWall, numbers } from './any-wall'
import { mount } from './kit-mount'

const [ROW, GAP] = [60, 12]
// One column, and on up to the six there are at the most.
const WIDTHS = [240, 358, 600, 780, 980, 1232]
// Where the wall begins on the screen.
const [LEFT, TOP] = [16, 70]

let width: number
// The height of what each thing holds, by its ID.
let heights: Map<string, number>
let unmount = () => {}

const idOf = (item: Element) => item.querySelector('button')!.textContent!
const rect = (left: number, top: number, width: number, height: number) => ({ left, top, width, height, right: left + width, bottom: top + height }) as DOMRect

// Where each item of the wall is on the screen, and the wall itself, by its
// own class of grid and the place each item is given in it.
function laidOut(wall: Element) {
  const columns = Number(/repeat\((\d+)/.exec((wall as HTMLElement).style.gridTemplateColumns)![1])
  const items = [...wall.children].map((item) => {
    const [row, column, down, across] = (item as HTMLElement).style.gridArea.match(/\d+/g)!.map(Number)
    return { item, row: row! - 1, column: column! - 1, down: down!, across: across! }
  })
  const rows = Array.from({ length: Math.max(...items.map(({ row, down }) => row + down)) }, () => ROW)
  const high = (from: number, to: number) => rows.slice(from, to).reduce((sum, row) => sum + row + GAP, 0)
  for (const { item, row, down } of items.toSorted((one, other) => one.down - other.down)) rows[row + down - 1]! += Math.max(0, heights.get(idOf(item))! - (high(row, row + down) - GAP))
  const each = (width + GAP) / columns
  return new Map<Element, DOMRect>([
    [wall, rect(LEFT, TOP, width, high(0, rows.length) - GAP)],
    ...items.map(({ item, row, column, down, across }): [Element, DOMRect] => [item, rect(LEFT + column * each, TOP + high(0, row), across * each - GAP, high(row, row + down) - GAP)]),
  ])
}

beforeEach(() => {
  Object.assign(Element.prototype, { setPointerCapture: vi.fn(), releasePointerCapture: vi.fn(), hasPointerCapture: () => true })
  // Less motion is asked for, so that no glide is worked out.
  vi.stubGlobal('matchMedia', () => ({ matches: true }))
  vi.spyOn(window, 'getComputedStyle').mockReturnValue({ gridAutoRows: `minmax(${ROW}px, auto)`, rowGap: `${GAP}px`, columnGap: `${GAP}px`, overflowY: 'visible', fontSize: '16px' } as CSSStyleDeclaration)
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(() => width)
  vi.spyOn(HTMLElement.prototype, 'offsetHeight', 'get').mockImplementation(function (this: HTMLElement) {
    return heights.get(idOf(this))!
  })
  vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
    return laidOut(this.closest('ul')!).get(this)!
  })
  vi.useFakeTimers()
})
afterEach(() => {
  unmount()
  vi.useRealTimers()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

describe('a thing let go where it was lifted', () => {
  it('leaves the order as it was given, whatever it is, wherever it is held and however its row was stretched, over boards at every number of columns', async () => {
    const next = numbers(31)
    const found = { lifts: 0, stretched: 0, moved: [] as string[] }
    // Low enough that a high thing is made smaller in the hand.
    vi.stubGlobal('innerHeight', 480)
    for (let time = 0; time < 40; time += 1) {
      width = WIDTHS[time % WIDTHS.length]!
      const things: Thing[] = anyWall(next).map(({ id, across, down }) => ({ id, across, down: down > 4 ? 'content' : down }))
      heights = new Map(things.map(({ id, down }) => [id, down === 'content' || next() < 0.4 ? ROW + Math.floor(next() * 300) : ROW]))
      const dropped: string[] = []
      vi.useRealTimers()
      const made = await mount(() => h(Wall, { things, byMouse: true, onDrop: (order) => dropped.push(order.join()) }, { default: ({ id }: { id: string }) => h('button', id) }))
      vi.useFakeTimers()
      unmount = made.unmount
      const wall = made.root.querySelector('ul')!
      const given = things.map(({ id }) => id).join()
      for (const { id, down } of things) {
        const item = [...wall.children].find((each) => idOf(each) === id)!
        const place = item.getBoundingClientRect()
        const [x, y] = [place.left + next() * place.width, place.top + next() * place.height]
        const mouse = (type: string, aside: number) => item.querySelector('button')!.dispatchEvent(new PointerEvent(type, { bubbles: true, pointerId: 1, isPrimary: true, pointerType: 'mouse', button: 0, buttons: 1, clientX: x + aside, clientY: y }))
        mouse('pointerdown', 0)
        // A mouse lifts a thing by its first points, and is held still there.
        mouse('pointermove', 6)
        await vi.advanceTimersByTimeAsync(48)
        mouse('pointerup', 6)
        await nextTick()
        found.lifts += 1
        if (place.height > Math.max(heights.get(id)!, down === 'content' ? 0 : down * (ROW + GAP) - GAP) + 1) found.stretched += 1
        if (dropped.length !== 1 || dropped[0] !== given) found.moved.push(`${id} of ${given}, at ${width}`)
        dropped.length = 0
      }
      unmount()
      unmount = () => {}
    }
    expect(found.lifts).toBeGreaterThan(400)
    expect(found.stretched).toBeGreaterThan(100)
    expect(found.moved).toEqual([])
  }, 20000)
})
