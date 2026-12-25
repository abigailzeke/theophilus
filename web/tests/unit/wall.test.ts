// The wall (lib/wall.ts): how many rows each thing has, the order it is drawn
// in, which place is nearest to a thing in the hand, and what is worked out
// once in place of in every frame. The grid is as the test says: rows of 60,
// 12 between them, as wide as it gives.

import { defineComponent, h, nextTick, ref, shallowRef } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { place } from '../../src/lib/place'
import { standsAt, type Thing, useWall } from '../../src/lib/wall'
import { anyWall, numbers, without } from './any-wall'
import { mount } from './kit-mount'

const PHONE = 358
const LAPTOP = 1232
// What the browser says of the grid: jsdom lays nothing out.
let grid: { gridAutoRows: string; rowGap: string; columnGap: string }
let width: number
let unmount = () => {}

beforeEach(() => {
  grid = { gridAutoRows: '60px', rowGap: '12px', columnGap: '12px' }
  vi.spyOn(window, 'getComputedStyle').mockImplementation(() => grid as CSSStyleDeclaration)
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(() => width)
})
afterEach(() => {
  unmount()
  vi.restoreAllMocks()
})

async function wallOf(given: readonly Thing[], at: number) {
  width = at
  const things = shallowRef(given)
  let wall!: ReturnType<typeof useWall>
  const made = await mount(() => h(defineComponent(() => {
    const list = ref<HTMLElement | null>(null)
    wall = useWall(() => things.value, list)
    return () => h('ul', { ref: list }, wall.placed.value.map(({ id }) => h('li', { key: id })))
  })))
  unmount = made.unmount
  return { wall, things }
}
const thing = (id: string, across = 1, down = 2): Thing => ({ id, across, down })
const downOf = (wall: ReturnType<typeof useWall>, id: string) => wall.placed.value.find((each) => each.id === id)!.down

describe('how high a thing is', () => {
  it('is the rows it is given, or more where that closes a hole, and by itself its own alone', async () => {
    // Nothing that follows fits beside a, below b, which grows to the foot of a.
    const { wall } = await wallOf([thing('a', 1, 4), thing('b', 1, 1), thing('c', 2, 1)], PHONE)
    expect([downOf(wall, 'a'), downOf(wall, 'b'), wall.ownHeight('b'), wall.ownHeight('a'), wall.ownHeight('c')]).toEqual([4, 4, 60, 276, 60])
  })

  it('follows the grid as the wall is made higher, as larger text makes it, and not while a thing is in the hand', async () => {
    const heard: Array<() => void> = []
    vi.stubGlobal('ResizeObserver', class {
      constructor(changed: () => void) {
        heard.push(changed)
      }
      observe() {}
      disconnect() {}
    })
    const { wall } = await wallOf([thing('a'), thing('b')], PHONE)
    const high = async (row: number) => {
      grid = { gridAutoRows: `${row}px`, rowGap: '24px', columnGap: '24px' }
      heard.forEach((changed) => changed())
      await nextTick()
      return wall.ownHeight('a')
    }
    const seen = [wall.ownHeight('a'), await high(120)]
    wall.lift('b')
    seen.push(await high(90))
    wall.letGo()
    await nextTick()
    vi.unstubAllGlobals()
    expect([...seen, wall.ownHeight('a')]).toEqual([132, 264, 264, 204])
  })

  it('is said, and each drawn in its turn, where the browser says nothing of the grid, as where nothing is laid out', async () => {
    grid = { gridAutoRows: '', rowGap: '', columnGap: '' }
    const { wall } = await wallOf([thing('list', 2, 5), thing('a')], LAPTOP)
    expect([wall.drawn.value, downOf(wall, 'list'), wall.ownHeight('list')]).toEqual([['list', 'a'], 5, 0])
  })
})

describe('where a thing stands', () => {
  it('is the middle of its upper edge, below so many rows of the grid and the gaps between them', () => {
    const placed = place([thing('list', 1, 2), thing('a', 1, 1), thing('b', 1, 1), thing('c', 2, 1)], 2)
    const at = (id: string) => standsAt(placed, id, 2, { width: 200, row: 60, gap: 12 })
    expect([at('list'), at('a'), at('b'), at('c')]).toEqual([{ x: 47, y: 0 }, { x: 153, y: 0 }, { x: 153, y: 72 }, { x: 100, y: 144 }])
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
    // Beside a, b has a place of four rows for its one, since the four that
    // follow are as wide as the wall; and under those are places of one row.
    const { wall } = await wallOf([thing('a', 1, 4), thing('b', 1, 1), ...['w', 'x', 'y', 'z'].map((id) => thing(id, 2, 1)), thing('c', 1, 1), thing('d', 1, 1)], PHONE)
    const own = downOf(wall, 'b')
    wall.lift('b')
    // Down to the ninth row, whose place beside c is one of its own height.
    expect([own, wall.carry({ x: 0, y: 576 }), downOf(wall, 'b')]).toEqual([4, ['a', 'w', 'x', 'y', 'z', 'c', 'b', 'd'], 1])
  })

  // Where a thing stands as it is drawn, and how far that is from another's.
  const drawnAt = (wall: ReturnType<typeof useWall>, id: string) => standsAt(wall.placed.value, id, wall.columns.value, { width, row: 60, gap: 12 })

  it('says the order given with it alone moved, wherever it is carried, and brought back to its own place the very order given, over 300 walls', async () => {
    const next = numbers(5)
    const found = { walls: 0, said: 0, 'another moved': 0, 'home, and changed': 0 }
    for (let time = 0; time < 300; time += 1) {
      const things = anyWall(next)
      const given = things.map(({ id }) => id)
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

  it('comes home as it is brought back to its own place, though in another order it would stand there too', async () => {
    // Given before c, the wide one would stand below it all the same, since
    // nothing as wide fits beside a, where c then comes forward.
    const { wall } = await wallOf([thing('a'), thing('c'), thing('wide', 2)], PHONE)
    const { y } = drawnAt(wall, 'wide')
    wall.lift('wide')
    const away = wall.carry({ x: 0, y: -y })
    wall.carry({ x: 0, y: 17 })
    expect([y, away, wall.letGo()]).toEqual([144, ['wide', 'a', 'c'], ['a', 'c', 'wide']])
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

  it('has every place worked out once as it is lifted, and none in each frame', async () => {
    const { wall } = await wallOf(Array.from({ length: 40 }, (_, at) => thing(String(at), 1, 1)), PHONE)
    wall.lift('0')
    wall.carry({ x: 0, y: 0 })
    const sorted = vi.spyOn(Array.prototype, 'sort')
    for (let frame = 0; frame < 60; frame += 1) wall.carry({ x: frame, y: 0 })
    const whileMoving = sorted.mock.calls.length
    expect(wall.carry({ x: 185, y: 72 })).not.toBeNull()
    wall.carry({ x: 185, y: 72 })
    const placings = sorted.mock.calls.length
    sorted.mockRestore()
    // Another place taken is placed once.
    expect({ whileMoving, placings }).toEqual({ whileMoving: 0, placings: 1 })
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
