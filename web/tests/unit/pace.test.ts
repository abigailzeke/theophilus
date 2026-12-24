// The pace of a reply's bubbles, by itself, on a fake clock: how long a
// tile waits, by its sentences, in a browser with no segmenter too; each
// tile after the first held until its own time has passed since the one
// before it last changed, one after another, to the reply's limit; which
// reply is followed, and what lets it go for good, everything held then
// drawn at once.

import { effectScope, nextTick, reactive } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { replyTiles } from '../../src/lib/markdown'
import { PACE, usePace, waitOf } from '../../src/lib/pace'

const waits = (text: string) => replyTiles(text, true).map(waitOf)

describe('how long a tile waits', () => {
  it('is 600 ms and 500 more for each sentence, to 2.5 s, and 10 s in all for one reply', () => {
    expect(PACE).toEqual({ tile: 600, sentence: 500, most: 2500, reply: 10000 })
    expect(waits('One.')).toEqual([1100])
    expect(waits('One. Two?')).toEqual([1600])
    expect(waits('One. Two? Three!')).toEqual([2100])
    expect(waits('One. Two? Three! Four.')).toEqual([2500])
    expect(waits('One. Two. Three. Four. Five. Six.')).toEqual([2500])
  })

  it('is by the sentences of its words, whatever its Markdown, with a number’s point no end of one and a line of a list one of its own', () => {
    expect(waits('The **9:10** costs [€9.90](https://example.com/a.b?c=1.2) at `x < y && z`.')).toEqual([1100])
    expect(waits('Two trains:\n\n- the 9:10\n- the 10:10')).toEqual([2100])
    expect(waits('你好。今天好吗？')).toEqual([1600])
  })

  it('is by the words as they are read, and never by how their HTML writes a mark', () => {
    expect(waits('She said “no!”')).toEqual([1100])
    expect(waits('She said "no!"')).toEqual([1100])
    expect(waits('Is `x > y?`')).toEqual([1100])
  })

  it('is by the marks and the lines that end a sentence in a browser with no segmenter, where the module loads as in any other', async () => {
    const { Segmenter } = Intl
    Reflect.deleteProperty(Intl, 'Segmenter')
    try {
      vi.resetModules()
      const pace = await import('../../src/lib/pace')
      const plain = (text: string) => replyTiles(text, true).map(pace.waitOf)
      expect(plain('One. Two? Three!')).toEqual([2100])
      expect(plain('The 9:10 costs €9.90.')).toEqual([1100])
      expect(plain('Two trains:\n\n- the 9:10\n- the 10:10')).toEqual([2100])
      expect(plain('你好。今天好吗？')).toEqual([1600])
    } finally {
      Object.defineProperty(Intl, 'Segmenter', { value: Segmenter, configurable: true, writable: true })
    }
  })
})

let scope = effectScope()
beforeEach(() => {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'performance'] })
  scope = effectScope()
})
afterEach(() => {
  scope.stop()
  vi.useRealTimers()
})

// A pace over a reply the test tells: one sentence to a tile, so that each
// waits 1,100 ms.
function told() {
  const world = reactive({ asked: null as string | null, free: true, replies: {} as Record<string, { tiles: string[]; whole: boolean }> })
  const pace = scope.run(() => usePace({ asked: () => world.asked, free: () => world.free, cutOf: (id) => (world.replies[id] ? { ...world.replies[id] } : null) }))!
  const drawn = (id: string) => Math.min(pace.drawn(id), world.replies[id]?.tiles.length ?? 0)
  return {
    world,
    pace,
    // How many tiles of the reply are drawn, and whether any is held, once
    // what was changed has been taken.
    async seen(id = 'm1') {
      await nextTick()
      return [drawn(id), pace.holding(id)]
    },
    async after(milliseconds: number, id = 'm1') {
      await nextTick()
      vi.advanceTimersByTime(milliseconds)
      return [drawn(id), pace.holding(id)]
    },
  }
}
const TILES = (count: number) => Array.from({ length: count }, (_, index) => `<p>Tile ${index + 1}.</p>`)
const LONG = '<p>One. Two. Three. Four. Five.</p>'

describe('a reply followed', () => {
  it('has its first tile drawn as it comes, and each after it held for its own time, one after another', async () => {
    const { world, seen, after } = told()
    world.asked = 'm1'
    await nextTick()
    world.replies.m1 = { tiles: TILES(1), whole: false }
    expect(await seen()).toEqual([1, false])
    world.replies.m1 = { tiles: [...TILES(2), '<p>Three. And more.</p>'], whole: false }
    expect(await seen()).toEqual([1, true])
    expect(await after(1099)).toEqual([1, true])
    expect(await after(1)).toEqual([2, true])
    expect(await after(1599)).toEqual([2, true])
    expect(await after(1)).toEqual([3, false])
    // The reply ends, and nothing of it is left to hold.
    world.asked = null
    world.replies.m1.whole = true
    expect(await seen()).toEqual([3, false])
    expect(vi.getTimerCount()).toBe(0)
  })

  it('is held on past its end, and past a drawing of it under another key', async () => {
    const { world, seen, after } = told()
    world.asked = 'm1'
    await nextTick()
    world.replies.m1 = { tiles: TILES(3), whole: true }
    world.asked = null
    expect(await seen()).toEqual([1, true])
    expect(await after(600)).toEqual([1, true])
    world.replies = { m1: { tiles: TILES(3), whole: true } }
    expect(await after(500)).toEqual([2, true])
    expect(await after(1100)).toEqual([3, false])
  })

  it('has a wait counted from when the tile before was drawn, so that the time spent writing a tile is credited to it', async () => {
    const { world, seen, after } = told()
    world.asked = 'm1'
    await nextTick()
    world.replies.m1 = { tiles: TILES(1), whole: false }
    expect(await seen()).toEqual([1, false])
    // Written in 800 ms of its 1,100, it waits the rest.
    await after(800)
    world.replies.m1 = { tiles: TILES(2), whole: false }
    expect(await after(299)).toEqual([1, true])
    expect(await after(1)).toEqual([2, false])
    // Written in as long as its wait, it is drawn as it comes, and one that
    // comes with it waits from then.
    await after(1100)
    world.replies.m1 = { tiles: TILES(4), whole: false }
    expect(await seen()).toEqual([3, true])
    expect(await after(1099)).toEqual([3, true])
    expect(await after(1)).toEqual([4, false])
  })

  it('has a wait counted from when the tile before last grew on screen, so that the one after a long list still has its pause', async () => {
    const { world, seen, after } = told()
    world.asked = 'm1'
    await nextTick()
    // A list written over two seconds, each line drawn as it comes, and the
    // tile after it in 300 ms more.
    let text = 'To pack:\n\n'
    for (const [line, milliseconds] of [['- the tickets', 1000], ['- a coat', 1000], ['- the guide', 300]] as const) {
      text += `${line}\n`
      world.replies.m1 = { tiles: replyTiles(text), whole: false }
      expect(await after(milliseconds)).toEqual([1, false])
    }
    world.replies.m1 = { tiles: replyTiles(`${text}\nShall I add a scarf?`, true), whole: true }
    // It waits the rest of its 1,100 ms since the list's last line.
    expect(await seen()).toEqual([1, true])
    expect(await after(799)).toEqual([1, true])
    expect(await after(1)).toEqual([2, false])
  })

  it('has each of two tiles of the same words wait its own time', async () => {
    const { world, after } = told()
    world.asked = 'm1'
    await nextTick()
    world.replies.m1 = { tiles: ['<p>Yes.</p>', '<p>Yes.</p>', '<p>Yes.</p>'], whole: true }
    expect(await after(1100)).toEqual([2, true])
    expect(await after(1099)).toEqual([2, true])
    expect(await after(1)).toEqual([3, false])
  })

  it('has only the time its tiles are held, once they have come, counted toward its 10 s', async () => {
    const { world, seen, after } = told()
    world.asked = 'm1'
    await nextTick()
    // Twelve tiles, each a second in the writing, and so held for 100 ms.
    for (let count = 1; count <= 12; count += 1) {
      world.replies.m1 = { tiles: TILES(count), whole: false }
      await after(1000)
    }
    await after(100)
    expect(await seen()).toEqual([12, false])
    world.replies.m1 = { tiles: [...TILES(12), LONG, LONG], whole: true }
    expect(await seen()).toEqual([12, true])
    expect(await after(2500)).toEqual([13, true])
    expect(await after(2500)).toEqual([14, false])
  })

  it('has a tile that grows wait by its length as it stands, counted from the same moment', async () => {
    const { world, after } = told()
    world.asked = 'm1'
    await nextTick()
    world.replies.m1 = { tiles: TILES(2), whole: false }
    expect(await after(1000)).toEqual([1, true])
    world.replies.m1 = { tiles: [TILES(1)[0], '<p>Two trains:</p><ul><li>the 9:10</li>\n<li>the 10:10</li></ul>'], whole: false }
    expect(await after(599)).toEqual([1, true])
    expect(await after(1)).toEqual([2, false])
  })

  it('is drawn whole once its tiles have waited 10 s in all, and none that comes later waits', async () => {
    const { world, seen, after } = told()
    world.asked = 'm1'
    await nextTick()
    world.replies.m1 = { tiles: [LONG, LONG, LONG, LONG, LONG, LONG, LONG], whole: false }
    for (const tiles of [2, 3, 4]) expect(await after(2500)).toEqual([tiles, true])
    expect(await after(2499)).toEqual([4, true])
    expect(await after(1)).toEqual([7, false])
    world.replies.m1.tiles.push(LONG)
    expect(await seen()).toEqual([8, false])
    expect(vi.getTimerCount()).toBe(0)
  })

  it('has its last wait cut where the 10 s end', async () => {
    const { world, after } = told()
    world.asked = 'm1'
    await nextTick()
    // Eight waits of 1,100 make 8,800, and the next tile's 2,500 is cut.
    world.replies.m1 = { tiles: [...TILES(9), LONG, LONG], whole: true }
    expect(await after(8800)).toEqual([9, true])
    expect(await after(1199)).toEqual([9, true])
    expect(await after(1)).toEqual([11, false])
  })
})

describe('what is let go for good', () => {
  it('is everything held as soon as tiles may not wait, and what comes after', async () => {
    const { world, seen } = told()
    world.asked = 'm1'
    await nextTick()
    world.replies.m1 = { tiles: TILES(3), whole: false }
    expect(await seen()).toEqual([1, true])
    world.free = false
    expect(await seen()).toEqual([3, false])
    world.free = true
    world.replies.m1 = { tiles: TILES(5), whole: false }
    expect(await seen()).toEqual([5, false])
    expect(vi.getTimerCount()).toBe(0)
  })

  it('is everything held as another message is sent, whose own reply is then followed', async () => {
    const { world, seen, after } = told()
    world.asked = 'm1'
    await nextTick()
    world.replies.m1 = { tiles: TILES(4), whole: true }
    world.asked = null
    expect(await seen()).toEqual([1, true])
    world.asked = 'm2'
    expect(await seen()).toEqual([4, false])
    world.replies.m2 = { tiles: TILES(2), whole: true }
    expect(await seen('m2')).toEqual([1, true])
    expect(await after(1100, 'm2')).toEqual([2, false])
  })
})

describe('a reply not followed', () => {
  it('is one no message of this device asked for, as one read back or told to another', async () => {
    const { world, seen } = told()
    world.replies.m1 = { tiles: TILES(3), whole: true }
    expect(await seen()).toEqual([3, false])
  })

  it('is one whose first tile was drawn while its tiles could not wait', async () => {
    const { world, seen } = told()
    world.free = false
    world.asked = 'm1'
    await nextTick()
    world.replies.m1 = { tiles: TILES(1), whole: false }
    await nextTick()
    world.free = true
    world.replies.m1 = { tiles: TILES(3), whole: false }
    expect(await seen()).toEqual([3, false])
  })

  it('but one that tiles could not wait for only before its first is followed', async () => {
    const { world, seen } = told()
    world.free = false
    world.asked = 'm1'
    await nextTick()
    world.free = true
    await nextTick()
    world.replies.m1 = { tiles: TILES(3), whole: false }
    expect(await seen()).toEqual([1, true])
  })

  it('is one that failed, whose message is sent again afresh', async () => {
    const { world, seen, after } = told()
    world.asked = 'm1'
    await nextTick()
    world.replies.m1 = { tiles: TILES(3), whole: false }
    expect(await after(1100)).toEqual([2, true])
    // It fails: its words go.
    delete world.replies.m1
    world.asked = null
    expect(await seen()).toEqual([0, false])
    expect(vi.getTimerCount()).toBe(0)
    world.asked = 'm1'
    await nextTick()
    world.replies.m1 = { tiles: TILES(3), whole: false }
    expect(await seen()).toEqual([1, true])
  })

  it('and a pace taken away with its view leaves no wait behind', async () => {
    const { world, seen } = told()
    world.asked = 'm1'
    await nextTick()
    world.replies.m1 = { tiles: TILES(3), whole: false }
    expect(await seen()).toEqual([1, true])
    expect(vi.getTimerCount()).toBe(1)
    scope.stop()
    expect(vi.getTimerCount()).toBe(0)
  })
})
