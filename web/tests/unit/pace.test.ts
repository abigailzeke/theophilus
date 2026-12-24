// The pace of a reply's bubbles, by itself, on a fake clock: how long a
// tile waits, by its characters; each tile after the first held until its
// own time has passed since the one before it last changed, one after
// another, and past the reply's limit for the least wait; which reply is
// followed, and what lets it go for good, everything held then drawn at
// once.

import { effectScope, nextTick, reactive } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { replyTiles } from '../../src/lib/markdown'
import { PACE, usePace, waitOf } from '../../src/lib/pace'

const waits = (text: string) => replyTiles(text, true).map(waitOf)

describe('how long a tile waits', () => {
  it('is 700 ms and 35 more for each character, 1 s at the least and 7 s at the most, and by its length for 30 s in all of one reply', () => {
    expect(PACE).toEqual({ tile: 700, character: 35, least: 1000, most: 7000, reply: 30000 })
    const waitsOf = (count: number) => waits('a'.repeat(count))
    expect(waitsOf(20)).toEqual([1400])
    expect(waitsOf(100)).toEqual([4200])
    expect(waitsOf(180)).toEqual([7000])
    // The least, and the first length past it.
    expect([1, 8, 9].map(waitsOf)).toEqual([[1000], [1000], [1015]])
    // The last length before the most, and the most.
    expect([179, 181, 2000].map(waitsOf)).toEqual([[6965], [7000], [7000]])
  })

  it('is by the characters as they are read, and never by their Markdown or by how their HTML writes them', () => {
    const plain = (words: string) => 700 + 35 * words.length
    expect(waits('The **9:10** is `on time`.')).toEqual([plain('The 9:10 is on time.')])
    expect(waits('She said "no!" & left.')).toEqual([plain('She said "no!" & left.')])
    expect(waits('Two trains:\n\n- the 9:10\n- the 10:10')).toEqual([plain('Two trains: the 9:10 the 10:10')])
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

// A pace over a reply the test tells: a few characters to a tile, so that
// each waits the least, 1,000 ms.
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
// One that waits the most, 7,000 ms.
const LONG = `<p>${'Long. '.repeat(40)}</p>`

describe('a reply followed', () => {
  it('has its first tile drawn as it comes, and each after it held for its own time, one after another', async () => {
    const { world, seen, after } = told()
    world.asked = 'm1'
    await nextTick()
    world.replies.m1 = { tiles: TILES(1), whole: false }
    expect(await seen()).toEqual([1, false])
    world.replies.m1 = { tiles: [...TILES(2), '<p>Three. And more.</p>'], whole: false }
    expect(await seen()).toEqual([1, true])
    expect(await after(999)).toEqual([1, true])
    expect(await after(1)).toEqual([2, true])
    // Sixteen characters: 700 and sixteen times 35.
    expect(await after(1259)).toEqual([2, true])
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
    expect(await after(400)).toEqual([2, true])
    expect(await after(1000)).toEqual([3, false])
  })

  it('has a wait counted from when the tile before was drawn, so that the time spent writing a tile is credited to it', async () => {
    const { world, seen, after } = told()
    world.asked = 'm1'
    await nextTick()
    world.replies.m1 = { tiles: TILES(1), whole: false }
    expect(await seen()).toEqual([1, false])
    // Written in 800 ms of its 1,000, it waits the rest.
    await after(800)
    world.replies.m1 = { tiles: TILES(2), whole: false }
    expect(await after(199)).toEqual([1, true])
    expect(await after(1)).toEqual([2, false])
    // Written in as long as its wait, it is drawn as it comes, and one that
    // comes with it waits from then.
    await after(1000)
    world.replies.m1 = { tiles: TILES(4), whole: false }
    expect(await seen()).toEqual([3, true])
    expect(await after(999)).toEqual([3, true])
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
    // It waits the rest of its 1,400 ms since the list's last line.
    expect(await seen()).toEqual([1, true])
    expect(await after(1099)).toEqual([1, true])
    expect(await after(1)).toEqual([2, false])
  })

  it('has each of two tiles of the same words wait its own time', async () => {
    const { world, after } = told()
    world.asked = 'm1'
    await nextTick()
    world.replies.m1 = { tiles: ['<p>Yes.</p>', '<p>Yes.</p>', '<p>Yes.</p>'], whole: true }
    expect(await after(1000)).toEqual([2, true])
    expect(await after(999)).toEqual([2, true])
    expect(await after(1)).toEqual([3, false])
  })

  it('has only the time its tiles are held, once they have come, counted toward its 30 s', async () => {
    const { world, seen, after } = told()
    world.asked = 'm1'
    await nextTick()
    world.replies.m1 = { tiles: TILES(1), whole: false }
    await after(600)
    // Thirty-one more, each 600 ms in the writing, and each held for 400.
    for (let count = 2; count <= 32; count += 1) {
      world.replies.m1 = { tiles: TILES(count), whole: false }
      expect(await after(399)).toEqual([count - 1, true])
      expect(await after(1)).toEqual([count, false])
      await after(600)
    }
    // The next waits the rest of its 7,000 ms.
    world.replies.m1 = { tiles: [...TILES(32), LONG], whole: true }
    expect(await seen()).toEqual([32, true])
    expect(await after(6399)).toEqual([32, true])
    expect(await after(1)).toEqual([33, false])
  })

  it('has a tile that grows wait by its length as it stands, counted from the same moment', async () => {
    const { world, after } = told()
    world.asked = 'm1'
    await nextTick()
    world.replies.m1 = { tiles: TILES(2), whole: false }
    expect(await after(900)).toEqual([1, true])
    // Thirty characters: 1,750 ms, of which 900 have passed.
    world.replies.m1 = { tiles: [TILES(1)[0], '<p>Two trains:</p>\n<ul><li>the 9:10</li>\n<li>the 10:10</li></ul>'], whole: false }
    expect(await after(849)).toEqual([1, true])
    expect(await after(1)).toEqual([2, false])
  })

  it('has a wait cut where the 30 s end, and each tile after it wait the least, one at a time', async () => {
    const { world, after } = told()
    world.asked = 'm1'
    await nextTick()
    // Four waits of 7,000 make 28,000, and the next is cut to 2,000.
    world.replies.m1 = { tiles: Array(8).fill(LONG), whole: false }
    expect(await after(28000)).toEqual([5, true])
    expect(await after(1999)).toEqual([5, true])
    expect(await after(1)).toEqual([6, true])
    expect(await after(999)).toEqual([6, true])
    expect(await after(1)).toEqual([7, true])
    expect(await after(999)).toEqual([7, true])
    expect(await after(1)).toEqual([8, false])
    // One that comes later too, the time spent writing it credited to it.
    await after(400)
    world.replies.m1 = { tiles: Array(9).fill(LONG), whole: true }
    expect(await after(599)).toEqual([8, true])
    expect(await after(1)).toEqual([9, false])
    expect(vi.getTimerCount()).toBe(0)
  })

  it('has no wait cut below the least where the 30 s end', async () => {
    const { world, after } = told()
    world.asked = 'm1'
    await nextTick()
    // Four waits of 7,000 and one of 1,260 leave 740 of the 30,000.
    world.replies.m1 = { tiles: [...Array(5).fill(LONG), '<p>Three. And more.</p>', LONG, LONG], whole: true }
    expect(await after(29260)).toEqual([6, true])
    expect(await after(999)).toEqual([6, true])
    expect(await after(1)).toEqual([7, true])
    expect(await after(999)).toEqual([7, true])
    expect(await after(1)).toEqual([8, false])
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
    expect(await after(1000, 'm2')).toEqual([2, false])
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
    expect(await after(1000)).toEqual([2, true])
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
