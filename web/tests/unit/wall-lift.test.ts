// A thing lifted from the kit's Wall and let go where it stands (lib/drag.ts
// and lib/wall.ts, as Wall.vue joins them): over boards drawn at random, at
// every number of columns there is, for every thing on each, wherever on it
// the mouse takes it, and once that has gone from there and is back, the order is
// the one the wall was given, and so it is for one that has more rows than its
// own, to close a hole. Each was carried on the way, as the hand told the wall,
// which itself says nothing of that before the thing takes another place. jsdom
// lays nothing out, so the grid is laid out here: rows of 60 and 12 between them.

import { h, nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { Wall } from '../../src/components/ui/wall'
import type { Carrying } from '../../src/lib/drag'
import { anyWall, numbers } from './any-wall'
import { mount } from './kit-mount'

// How often the wall was told that what is in the hand is carried.
const told = vi.hoisted(() => ({ carried: 0 }))
vi.mock('../../src/lib/drag', async (original) => {
  const drag = await original<typeof import('../../src/lib/drag')>()
  return { ...drag, useDrag: (given: Carrying) => drag.useDrag({ ...given, carry: (by) => ((told.carried += 1), given.carry(by)) }) }
})

const [ROW, GAP] = [60, 12]
// One column, and on up to the six there are at the most, each with how many
// of the things on its boards have more rows than their own, at the least:
// in one column there is no hole to close.
const WIDTHS = [
  { wide: 240, stretched: 0 },
  { wide: 358, stretched: 21 },
  { wide: 600, stretched: 31 },
  { wide: 780, stretched: 16 },
  { wide: 980, stretched: 16 },
  { wide: 1232, stretched: 21 },
]
// The boards, each at one of the widths in turn, and where on each of its
// things the mouse takes it, as shares of the thing's width and its height.
const next = numbers(31)
const BOARDS = Array.from({ length: 200 }, (_, time) => {
  const things = anyWall(next)
  return { wide: WIDTHS[time % WIDTHS.length]!.wide, things: things.map((thing) => ({ ...thing, held: [next(), next()] as const })) }
})
// Where the wall begins on the screen.
const [LEFT, TOP] = [16, 70]

let width: number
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
  const high = (rows: number) => rows * (ROW + GAP)
  const each = (width + GAP) / columns
  return new Map<Element, DOMRect>([
    [wall, rect(LEFT, TOP, width, high(Math.max(...items.map(({ row, down }) => row + down))) - GAP)],
    ...items.map(({ item, row, column, down, across }): [Element, DOMRect] => [item, rect(LEFT + column * each, TOP + high(row), across * each - GAP, high(down) - GAP)]),
  ])
}

beforeEach(() => {
  Object.assign(Element.prototype, { setPointerCapture: vi.fn(), releasePointerCapture: vi.fn(), hasPointerCapture: () => true })
  // Less motion is asked for, so that no glide is worked out.
  vi.stubGlobal('matchMedia', () => ({ matches: true }))
  vi.spyOn(window, 'getComputedStyle').mockReturnValue({ gridAutoRows: `${ROW}px`, rowGap: `${GAP}px`, columnGap: `${GAP}px`, overflowY: 'visible', fontSize: '16px' } as CSSStyleDeclaration)
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(() => width)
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
  it.each(WIDTHS)('leaves the order as it was given, whatever it is, wherever it is held and however far it was stretched, over boards $wide wide', async ({ wide, stretched }) => {
    const found = { lifts: 0, stretched: 0, still: [] as string[], moved: [] as string[] }
    // Low enough that a high thing is made smaller in the hand.
    vi.stubGlobal('innerHeight', 480)
    width = wide
    for (const { things } of BOARDS.filter((board) => board.wide === wide)) {
      const dropped: string[] = []
      vi.useRealTimers()
      const made = await mount(() => h(Wall, { things, byMouse: true, onDrop: (order) => dropped.push(order.join()) }, { default: ({ id }: { id: string }) => h('button', id) }))
      vi.useFakeTimers()
      unmount = made.unmount
      const wall = made.root.querySelector('ul')!
      const given = things.map(({ id }) => id).join()
      for (const { id, down, held } of things) {
        const item = [...wall.children].find((each) => idOf(each) === id)!
        const place = item.getBoundingClientRect()
        const [x, y] = [place.left + held[0] * place.width, place.top + held[1] * place.height]
        told.carried = 0
        const mouse = (type: string, aside: number) => item.querySelector('button')!.dispatchEvent(new PointerEvent(type, { bubbles: true, pointerId: 1, isPrimary: true, pointerType: 'mouse', button: 0, buttons: 1, clientX: x + aside, clientY: y }))
        mouse('pointerdown', 0)
        // A mouse lifts a thing by its first points, and carries it from when it
        // has gone further than a hand trembles, back to there too.
        mouse('pointermove', 6)
        mouse('pointermove', 18)
        await vi.advanceTimersByTimeAsync(16)
        mouse('pointermove', 6)
        await vi.advanceTimersByTimeAsync(48)
        mouse('pointerup', 6)
        await nextTick()
        found.lifts += 1
        if (place.height > down * (ROW + GAP) - GAP) found.stretched += 1
        if (!told.carried) found.still.push(`${id} of ${given}, at ${width}`)
        if (dropped.length !== 1 || dropped[0] !== given) found.moved.push(`${id} of ${given}, at ${width}`)
        dropped.length = 0
      }
      unmount()
      unmount = () => {}
    }
    expect(found.lifts).toBeGreaterThan(350)
    expect(found.stretched).toBeGreaterThanOrEqual(stretched)
    expect(found.still).toEqual([])
    expect(found.moved).toEqual([])
  }, 20000)
})
