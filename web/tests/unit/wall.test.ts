// The wall (lib/wall.ts): how many rows each thing has, the order it is drawn
// in, which place is nearest to a thing in the hand, and what is worked out
// once in place of in every frame. The grid is as the test says: rows of 60
// at the least, 12 between them, as wide as it gives.

import { defineComponent, h, nextTick, ref, shallowRef } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { place } from '../../src/lib/place'
import { standsAt, type Thing, useWall } from '../../src/lib/wall'
import { anyWall, numbers, without } from './any-wall'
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

  it('is read again as the wall is made wider or narrower, though it keeps its columns', async () => {
    const heard: Array<() => void> = []
    vi.stubGlobal('ResizeObserver', class {
      constructor(changed: () => void) {
        heard.push(changed)
      }
      observe() {}
      disconnect() {}
    })
    heights = { list: 130 }
    const { wall } = await wallOf([thing('list', 2, 'content'), thing('a', 1, 1), thing('b', 1, 1)], LAPTOP)
    const before = [wall.columns.value, downOf(wall, 'list')]
    // Six columns still, in which its words take more lines.
    width = 1150
    heights.list = 210
    heard.forEach((changed) => changed())
    const after = [wall.columns.value, downOf(wall, 'list')]
    vi.unstubAllGlobals()
    expect([before, after]).toEqual([[6, 2], [6, 4]])
  })

  it('is by itself its own rows or what it holds, and not as far as its place was stretched', async () => {
    // Nothing that follows fits beside a, or below b: b grows to the foot of
    // a. And c holds more than its one row.
    heights = { c: 100 }
    const { wall } = await wallOf([thing('a', 1, 4), thing('b', 1, 1), thing('c', 2, 1)], PHONE)
    expect([downOf(wall, 'b'), wall.ownHeight('b'), wall.ownHeight('a'), wall.ownHeight('c')]).toEqual([4, 60, 276, 100])
  })

  it('is one row where the browser says nothing of the grid, as where nothing is laid out', async () => {
    grid = { gridAutoRows: '', rowGap: '', columnGap: '' }
    const { wall } = await wallOf([thing('list', 2, 'content'), thing('a')], LAPTOP)
    expect(wall.drawn.value).toEqual(['list', 'a'])
    expect(downOf(wall, 'list')).toBe(1)
  })
})

describe('where a thing stands', () => {
  it('is the middle of its upper edge, below the rows as the browser makes them, those of a thing that holds more grown alike', () => {
    // A list of 200 over two rows of 60, beside two of one row, then one more.
    const placed = place([thing('list', 1, 2), thing('a', 1, 1), thing('b', 1, 1), thing('c', 2, 1)] as never, 2)
    const at = (id: string) => standsAt(placed, id, 2, { width: 200, row: 60, gap: 12 }, new Map([['list', 200]]))
    expect([at('list'), at('a'), at('b'), at('c')]).toEqual([{ x: 47, y: 0 }, { x: 153, y: 0 }, { x: 153, y: 106 }, { x: 100, y: 212 }])
  })
})

describe('a thing in the hand', () => {
  const four = ['a', 'b', 'c', 'd'].map((id) => thing(id))

  it('takes the place nearest to it, once that is nearer than its own by more than it trembles, and says the order it makes', async () => {
    const { wall } = await wallOf(four, PHONE)
    wall.lift('a')
    // The four, two by two, are 185 apart and 144.
    const seen = [
      wall.carry({ x: 0, y: 0 }),
      wall.carry({ x: 95, y: 0 }),
      wall.carry({ x: 100, y: 0 }),
      wall.carry({ x: 90, y: 0 }),
      wall.carry({ x: 185, y: 144 }),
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

  it('is over a place when it is where it would stand there, though its own is stretched and that one is not', async () => {
    // Beside one of 500, b has a place as high, and the rows under it are of
    // two things of 132 each.
    heights = { high: 500 }
    const { wall } = await wallOf([thing('high'), thing('b'), thing('c'), thing('d'), thing('e'), thing('f')], PHONE)
    wall.lift('b')
    expect(wall.carry({ x: 0, y: 512 })).toEqual(['high', 'c', 'd', 'b', 'e', 'f'])
  })

  // Where a thing stands as it is drawn, and how far that is from another's.
  const drawnAt = (wall: ReturnType<typeof useWall>, id: string) => standsAt(wall.placed.value, id, wall.columns.value, { width, row: 60, gap: 12 }, new Map(wall.placed.value.map((each) => [each.id, heights[each.id] ?? 60])))

  it('says the order given with it alone moved, wherever it is carried, and brought back to its own place the very order given, over 300 walls', async () => {
    const next = numbers(5)
    const found = { walls: 0, said: 0, 'another moved': 0, 'home, and changed': 0 }
    for (let time = 0; time < 300; time += 1) {
      const things = anyWall(next)
      const given = things.map(({ id }) => id)
      // Some hold more than their rows, which makes rows of any height.
      heights = Object.fromEntries(given.map((id) => [id, next() < 0.3 ? 60 + Math.floor(next() * 300) : 60]))
      const { wall } = await wallOf(things, [358, 600, 780, 980, 1232][time % 5]!)
      const id = given[Math.floor(next() * given.length)]!
      const own = drawnAt(wall, id)
      const others = given.map((each) => drawnAt(wall, each)).map(({ x, y }) => ({ x: x - own.x, y: y - own.y }))
      wall.lift(id)
      for (let turn = 0; turn < 6; turn += 1) {
        const order = wall.carry(others[Math.floor(next() * others.length)]!)
        if (!order) continue
        found.said += 1
        if (without(order, id).join() !== without(given, id).join()) found['another moved'] += 1
      }
      wall.carry({ x: 0, y: 0 })
      if (wall.letGo().join() !== given.join()) found['home, and changed'] += 1
      found.walls += 1
      unmount()
    }
    unmount = () => {}
    expect(found.said).toBeGreaterThan(600)
    expect(found).toMatchObject({ walls: 300, 'another moved': 0, 'home, and changed': 0 })
  })

  it('comes home as it is brought back near its own place, though another a hand could not tell from it, where the others stand otherwise, is nearer still', async () => {
    // Larger text than its row holds makes a higher, so that b stands two
    // points lower after c than before it, with c then beside a.
    heights = { a: 130, b: 90 }
    const { wall } = await wallOf([thing('a', 1, 1), thing('b', 2), thing('c')], PHONE)
    const { y } = drawnAt(wall, 'b')
    wall.lift('b')
    const away = wall.carry({ x: 0, y: -y })
    wall.carry({ x: 0, y: 17 })
    expect([y, away, wall.letGo()]).toEqual([142, ['b', 'a', 'c'], ['a', 'b', 'c']])
  })

  it('goes on among what is there: one that comes meanwhile stands where it was put, and one that goes is gone', async () => {
    const { wall, things } = await wallOf(four, PHONE)
    wall.lift('b')
    things.value = [thing('a'), thing('new'), ...four.slice(1)]
    const still = wall.drawn.value
    wall.carry({ x: 0, y: 144 })
    const carried = wall.drawn.value
    things.value = [thing('newer'), ...things.value.filter(({ id }) => id !== 'a')]
    expect([still, carried, wall.drawn.value, wall.letGo()]).toEqual([['a', 'new', 'b', 'c', 'd'], ['a', 'new', 'c', 'b', 'd'], ['newer', 'new', 'c', 'b', 'd'], ['newer', 'new', 'c', 'b', 'd']])
  })

  it('goes back to where it was given when the one whose place it took goes, and is held no more when it goes itself', async () => {
    const { wall, things } = await wallOf(four, PHONE)
    wall.lift('a')
    const taken = wall.carry({ x: 185, y: 144 })
    things.value = four.filter(({ id }) => id !== 'd')
    const without = [wall.held.value, wall.drawn.value]
    things.value = four.filter(({ id }) => id !== 'a')
    expect([taken, without, wall.held.value, wall.drawn.value, wall.letGo()]).toEqual([['b', 'c', 'd', 'a'], ['a', ['a', 'b', 'c']], null, ['b', 'c', 'd'], ['b', 'c', 'd']])
  })

  it('has every size and every place worked out once as it is lifted, and none in each frame or for each order', async () => {
    let asked = 0
    const things = Array.from({ length: 40 }, (_, at) => {
      const one = thing(String(at), 1, 1)
      return Object.defineProperty({ ...one }, 'down', { enumerable: true, get: () => ((asked += 1), 1) }) as Thing
    })
    const { wall } = await wallOf(things, PHONE)
    wall.lift('0')
    wall.carry({ x: 0, y: 0 })
    const atLift = asked
    const sorted = vi.spyOn(Array.prototype, 'sort')
    for (let frame = 0; frame < 60; frame += 1) wall.carry({ x: frame, y: 0 })
    const whileMoving = sorted.mock.calls.length
    expect(wall.carry({ x: 185, y: 72 })).not.toBeNull()
    wall.carry({ x: 185, y: 72 })
    const [then, placings] = [asked, sorted.mock.calls.length]
    sorted.mockRestore()
    // Another place taken is placed once, and where it stands found once.
    expect({ sizes: then - atLift, whileMoving, placings }).toEqual({ sizes: 0, whileMoving: 0, placings: 2 })
  })
})

describe('the orders of single presses', () => {
  const things = [thing('a'), thing('wide', 2), thing('b'), thing('c')]

  it('are of the order the wall is given, by its own columns, and none for one that is not on it', async () => {
    const { wall } = await wallOf(things, PHONE)
    expect({ drawn: wall.drawn.value, first: wall.first('c'), again: wall.first('a'), later: wall.stepped('a', 1), earlier: wall.stepped('a', -1), last: wall.stepped('c', 1), gone: [wall.first('gone'), wall.stepped('gone', 1), wall.stepped('gone', -1)] })
      .toEqual({ drawn: ['a', 'b', 'wide', 'c'], first: ['c', 'a', 'wide', 'b'], again: ['a', 'wide', 'b', 'c'], later: ['wide', 'a', 'b', 'c'], earlier: null, last: null, gone: [null, null, null] })
  })

  it('are of the order given while another thing is carried, which is not yet let go', async () => {
    const { wall } = await wallOf(things, PHONE)
    wall.lift('a')
    expect(wall.carry({ x: 0, y: 288 })).not.toBeNull()
    expect(wall.first('c')).toEqual(['c', 'a', 'wide', 'b'])
  })
})
