// The wall (lib/wall.ts): how many rows each thing has, the order it is drawn
// in, which place is nearest to a thing in the hand, and what is worked out
// once in place of in every frame. The grid is as the test says: rows of 60
// at the least, 12 between them, as wide as it gives.

import { defineComponent, h, nextTick, ref, shallowRef } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { place } from '../../src/lib/place'
import { middleOf, type Thing, useWall } from '../../src/lib/wall'
import { mount } from './kit-mount'

const PHONE = 358
const LAPTOP = 1232
// What the browser says of the grid, and the height of what each thing holds,
// by its ID: jsdom lays nothing out.
let grid: { gridAutoRows: string; rowGap: string; columnGap: string }
let width: number
let heights: Record<string, number>
let unmount = () => {}

beforeEach(() => {
  grid = { gridAutoRows: 'minmax(60px, auto)', rowGap: '12px', columnGap: '12px' }
  heights = {}
  vi.spyOn(window, 'getComputedStyle').mockImplementation(() => grid as CSSStyleDeclaration)
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(() => width)
  vi.spyOn(HTMLElement.prototype, 'offsetHeight', 'get').mockImplementation(function (this: HTMLElement) {
    return heights[this.id] ?? 60
  })
})
afterEach(() => {
  unmount()
  vi.restoreAllMocks()
})

async function wallOf(given: readonly Thing[], at: number) {
  width = at
  const things = shallowRef(given)
  const words = ref('')
  let wall!: ReturnType<typeof useWall>
  const made = await mount(() => h(defineComponent(() => {
    const list = ref<HTMLElement | null>(null)
    const items = new Map<string, HTMLElement>()
    wall = useWall(() => things.value, list, items)
    return () => h('ul', { ref: list }, wall.placed.value.map(({ id }) => h('li', { key: id, id, ref: (item) => void (item ? items.set(id, item as HTMLElement) : items.delete(id)) }, words.value)))
  })))
  unmount = made.unmount
  return { wall, things, words }
}
const thing = (id: string, across = 1, down: Thing['down'] = 2): Thing => ({ id, across, down })
const downOf = (wall: ReturnType<typeof useWall>, id: string) => wall.placed.value.find((each) => each.id === id)!.down

describe('how high a thing is', () => {
  it('is the rows it is given, or as many as what it holds needs, and one that grows with it where it fills the wall', async () => {
    heights = { list: 420, long: 421 }
    const things = [thing('list', 2, 'content'), thing('long', 2, 'content'), thing('a', 1, 4), thing('b', 1, 4)]
    const { wall } = await wallOf(things, LAPTOP)
    const beside = [downOf(wall, 'list'), downOf(wall, 'long'), downOf(wall, 'a')]
    unmount()
    const { wall: narrow } = await wallOf(things, PHONE)
    expect({ beside, alone: downOf(narrow, 'list') }).toEqual({ beside: [6, 7, 4], alone: 1 })
  })

  it('follows what it holds as that changes, and not while a thing is in the hand', async () => {
    heights = { list: 420 }
    const { wall, words } = await wallOf([thing('list', 2, 'content'), thing('a', 1, 1), thing('b', 1, 1)], LAPTOP)
    const change = async (height: number) => {
      heights.list = height
      words.value = `as high as ${height}`
      await nextTick()
      await nextTick()
      return downOf(wall, 'list')
    }
    const free = await change(130)
    wall.lift('a')
    const held = await change(420)
    wall.letGo()
    await nextTick()
    await nextTick()
    expect([free, held, downOf(wall, 'list')]).toEqual([2, 2, 6])
  })

  it('is one row where the browser says nothing of the grid, as where nothing is laid out', async () => {
    grid = { gridAutoRows: '', rowGap: '', columnGap: '' }
    const { wall } = await wallOf([thing('list', 2, 'content'), thing('a')], LAPTOP)
    expect(wall.drawn.value).toEqual(['list', 'a'])
    expect(downOf(wall, 'list')).toBe(1)
  })
})

describe('where the middle of a thing is', () => {
  it('is over the rows as the browser makes them, those of a thing that holds more grown alike', () => {
    // A list of 200 over two rows of 60, beside two of one row, then one more.
    const placed = place([thing('list', 1, 2), thing('a', 1, 1), thing('b', 1, 1), thing('c', 2, 1)] as never, 2)
    const at = (id: string) => middleOf(placed, id, 2, { width: 200, row: 60, gap: 12 }, new Map([['list', 200]]))
    expect([at('list'), at('a'), at('b'), at('c')]).toEqual([{ x: 47, y: 100 }, { x: 153, y: 47 }, { x: 153, y: 153 }, { x: 100, y: 242 }])
  })
})

describe('a thing in the hand', () => {
  const four = ['a', 'b', 'c', 'd'].map((id) => thing(id))

  it('takes the place nearest to it, once that is nearer than its own by more than it trembles, and says the order it makes', async () => {
    const { wall } = await wallOf(four, PHONE)
    wall.lift('a')
    // The middles of the four, two by two, are 185 apart and 144.
    const own = { x: 86.5, y: 66 }
    const seen = [
      wall.carry(own),
      wall.carry({ x: own.x + 92, y: own.y }),
      wall.carry({ x: own.x + 100, y: own.y }),
      wall.carry({ x: own.x + 100, y: own.y }),
      wall.carry({ x: own.x + 185, y: own.y + 144 }),
    ]
    expect(seen).toEqual([null, null, ['b', 'a', 'c', 'd'], null, ['b', 'c', 'd', 'a']])
    expect([wall.held.value, wall.drawn.value, wall.letGo(), wall.held.value]).toEqual(['a', ['b', 'c', 'd', 'a'], ['b', 'c', 'd', 'a'], null])
    // The order is whoever's it was, until they take the one it was let go in.
    expect(wall.drawn.value).toEqual(['a', 'b', 'c', 'd'])
  })

  it('stands in the order it was weighed in, though that order as it is drawn would be drawn otherwise', async () => {
    // Of three columns, one of the walls that place() draws anew when it is
    // given back as it was drawn.
    const things = [thing('0', 2, 1), thing('1', 1, 2), thing('2', 1, 1), thing('3', 1, 2), thing('4', 2, 4), thing('5', 2, 2), thing('6', 2, 2), thing('7', 2, 1), thing('8', 1, 2), thing('9', 2, 1), thing('10', 1, 1)]
    const { wall } = await wallOf(things, 564)
    const before = wall.placed.value
    wall.lift('10')
    expect(wall.placed.value).toEqual(before)
    expect(wall.letGo()).toEqual(things.map(({ id }) => id))
  })

  it('goes on among what is there, one that comes meanwhile last, and one that goes gone', async () => {
    const { wall, things } = await wallOf(four, PHONE)
    wall.lift('a')
    wall.carry({ x: 271.5, y: 210 })
    things.value = [thing('new'), thing('a'), thing('b'), thing('d')]
    expect(wall.drawn.value).toEqual(['b', 'd', 'a', 'new'])
  })

  it('has every size worked out once as it is lifted, and every place once for each order, and not in each frame', async () => {
    let asked = 0
    const things = Array.from({ length: 40 }, (_, at) => {
      const one = thing(String(at), 1, 1)
      return Object.defineProperty({ ...one }, 'down', { enumerable: true, get: () => ((asked += 1), 1) }) as Thing
    })
    const { wall } = await wallOf(things, PHONE)
    wall.lift('0')
    wall.carry({ x: 86.5, y: 30 })
    const atLift = asked
    const sorted = vi.spyOn(Array.prototype, 'sort')
    for (let frame = 0; frame < 60; frame += 1) wall.carry({ x: 86.5 + frame, y: 30 })
    const whileMoving = sorted.mock.calls.length
    expect(wall.carry({ x: 271.5, y: 102 })).not.toBeNull()
    wall.carry({ x: 271.5, y: 102 })
    const [then, placings] = [asked, sorted.mock.calls.length]
    sorted.mockRestore()
    expect({ sizes: then - atLift, whileMoving, weighed: placings > 0 }).toEqual({ sizes: 0, whileMoving: 0, weighed: true })
  })
})

describe('the orders of single presses', () => {
  it('are of the wall as it stands, by its own columns', async () => {
    const { wall } = await wallOf([thing('a'), thing('wide', 2), thing('b'), thing('c')], PHONE)
    expect({ drawn: wall.drawn.value, first: wall.first('c'), later: wall.stepped('a', 1), earlier: wall.stepped('a', -1), last: wall.stepped('c', 1) })
      .toEqual({ drawn: ['a', 'b', 'wide', 'c'], first: ['c', 'a', 'b', 'wide'], later: ['b', 'a', 'wide', 'c'], earlier: null, last: null })
  })
})
