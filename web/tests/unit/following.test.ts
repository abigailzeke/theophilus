// Whether the conversation follows its end (lib/following.ts), over a
// scroller whose heights the test sets and whose place is clamped as a
// browser clamps it, on frames held by fake timers, with a ResizeObserver
// that calls back when the test says that a size changed.

import { effectScope, ref } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useFollowing } from '../../src/lib/following'

let observers: Array<{ notice: () => void; watched: Element[] }> = []
beforeEach(() => {
  vi.useFakeTimers({ toFake: ['requestAnimationFrame', 'cancelAnimationFrame'] })
  observers = []
  vi.stubGlobal(
    'ResizeObserver',
    class {
      own: { notice: () => void; watched: Element[] }
      constructor(notice: () => void) {
        this.own = { notice, watched: [] }
        observers.push(this.own)
      }
      observe(element: Element) {
        this.own.watched.push(element)
      }
      disconnect() {
        this.own.watched = []
      }
    },
  )
})
afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

// A scroller 600 tall over `content`, following from its end, as it does
// once mounted. scroll() moves the view as the user does, and the browser
// has yet to say so; grow() adds to what it holds, at its foot, and fit()
// gives the view another height; resized() is the browser's word that a size
// changed; rest() lets the view stand still for two frames; and reads() is
// how often its height was read.
function conversation(content: number) {
  const element = document.createElement('main')
  const column = element.appendChild(document.createElement('div'))
  let place = 0
  let tall = content
  let height = 600
  let read = 0
  const clamped = (value: number) => Math.max(0, Math.min(tall - height, value))
  Object.defineProperties(element, {
    clientHeight: { get: () => height },
    scrollHeight: {
      get: () => {
        read += 1
        return Math.round(tall)
      },
    },
    scrollTop: { get: () => place, set: (value: number) => (place = clamped(value)) },
  })
  const heard: boolean[] = []
  const scope = effectScope()
  const following = scope.run(() => useFollowing(ref(element), ref(column), (follows) => heard.push(follows)))!
  following.toEnd()
  return {
    ...following,
    element,
    column,
    scope,
    scroll: (by: number) => (place += by),
    grow: (by: number) => {
      tall += by
      place = clamped(place)
    },
    fit: (to: number) => {
      height = to
      place = clamped(place)
    },
    rest: () => {
      vi.advanceTimersToNextFrame()
      vi.advanceTimersToNextFrame()
    },
    resized: () => observers.filter(({ watched }) => watched.length).forEach(({ notice }) => notice()),
    top: () => place,
    below: () => Math.round(tall) - height - place,
    follows: () => heard.at(-1),
    reads: () => read,
  }
}

describe('a view at the end of the conversation', () => {
  it('is taken along as a reply is drawn, as the content is seen to have grown, and as the view resizes', () => {
    const { changed, resized, grow, fit, below, follows, scope } = conversation(5000)
    const seen: number[] = [below()]
    grow(120)
    changed()
    seen.push(below())
    grow(40)
    resized()
    seen.push(below())
    fit(300)
    resized()
    seen.push(below())
    scope.stop()
    expect({ seen, follows: follows() }).toEqual({ seen: [0, 0, 0, 0], follows: true })
  })

  it('follows from the first words, in a conversation shown whole that then grows past the view', () => {
    const { changed, grow, top, scope } = conversation(400)
    grow(900)
    changed()
    scope.stop()
    expect(top()).toBe(700)
  })

  it('stands at it within a point, since the browser rounds a height and not a place', () => {
    const { scrolled, changed, grow, below, scope } = conversation(5000.6)
    scrolled()
    const short = below()
    grow(100)
    changed()
    scope.stop()
    expect({ short: short > 0 && short < 1, after: below() < 1 }).toEqual({ short: true, after: true })
  })

  it('is still at it where it was drawn past the end, as a phone lets it be for a moment, while a reply arrives', () => {
    const { scrolled, changed, scroll, grow, below, scope } = conversation(5000)
    scroll(30)
    scrolled()
    scroll(-10)
    grow(200)
    changed()
    scope.stop()
    expect(below()).toBe(0)
  })

  it('is still at it where the content shrank under it, and is taken along as it grows again', () => {
    const { changed, resized, grow, top, scope } = conversation(5000)
    grow(-300)
    resized()
    const shrunk = top()
    grow(100)
    changed()
    scope.stop()
    expect({ shrunk, grown: top() }).toEqual({ shrunk: 4100, grown: 4200 })
  })
})

describe('a view scrolled up', () => {
  it('stays where it is, by however little it was scrolled and before the browser has said so, however the growth is heard of', () => {
    const stood = [2, 40, 95, 96, 1500].flatMap((by) =>
      (['changed', 'resized'] as const).map((how) => {
        const view = conversation(5000)
        view.scroll(-by)
        view.grow(120)
        view[how]()
        view.scrolled()
        view.grow(120)
        view.changed()
        view.resized()
        view.scope.stop()
        return { by: 4400 - view.top() === by, follows: view.follows() }
      }),
    )
    expect(stood).toEqual(stood.map(() => ({ by: true, follows: false })))
  })

  it('is not taken along on its way back down, until it is back at the end', () => {
    const { scrolled, changed, scroll, rest, grow, top, follows, scope } = conversation(5000)
    scroll(-300)
    scrolled()
    const seen: Array<[number, boolean | undefined]> = []
    for (const by of [210, 50, 38, 2]) {
      scroll(by)
      scrolled()
      rest()
      seen.push([top(), follows()])
    }
    grow(100)
    changed()
    seen.push([top(), follows()])
    scope.stop()
    expect(seen).toEqual([[4310, false], [4360, false], [4398, false], [4400, true], [4500, true]])
  })

  it('is back at the end once at the one there was as the user set out for it, though a reply has moved it on, frame after frame, on the way', () => {
    const { scrolled, changed, resized, scroll, rest, grow, below, follows, scope } = conversation(5000)
    scroll(-300)
    scrolled()
    rest()
    for (let frame = 0; frame < 3; frame += 1) {
      scroll(100)
      grow(80)
      scrolled()
      vi.advanceTimersToNextFrame()
      changed()
      resized()
    }
    scope.stop()
    expect({ below: below(), follows: follows() }).toEqual({ below: 0, follows: true })
  })

  it('stays where it is scrolled on to past where the end had been, once it has stood still since a reply moved the end', () => {
    const { scrolled, changed, resized, scroll, rest, grow, top, follows, scope } = conversation(5000)
    scroll(-500)
    scrolled()
    scroll(200)
    scrolled()
    rest()
    grow(3000)
    changed()
    resized()
    rest()
    scroll(400)
    scrolled()
    rest()
    grow(100)
    changed()
    scope.stop()
    expect({ top: top(), follows: follows() }).toEqual({ top: 4500, follows: false })
  })

  it('is taken along from the frame it is back at the end, though what then grows is first heard of by its size', () => {
    const { scrolled, resized, scroll, grow, below, scope } = conversation(5000)
    scroll(-300)
    scrolled()
    scroll(300)
    scrolled()
    vi.advanceTimersToNextFrame()
    grow(100)
    vi.advanceTimersToNextFrame()
    resized()
    scope.stop()
    expect(below()).toBe(0)
  })

  it('stays where the browser put it when what was under it goes and the end comes up to it, and is not taken along from there', () => {
    const { scrolled, changed, resized, scroll, rest, grow, top, follows, scope } = conversation(5000)
    scroll(-20)
    scrolled()
    rest()
    grow(-50)
    resized()
    scrolled()
    rest()
    grow(100)
    changed()
    resized()
    const stayed = { top: top(), follows: follows() }
    scroll(100)
    scrolled()
    scope.stop()
    expect({ stayed, back: follows() }).toEqual({ stayed: { top: 4350, follows: false }, back: true })
  })

  it('is back at the end where that came up as the user went down to it', () => {
    const { scrolled, scroll, rest, grow, below, follows, scope } = conversation(5000)
    scroll(-300)
    scrolled()
    rest()
    scroll(270)
    grow(-50)
    scrolled()
    scope.stop()
    expect({ below: below(), follows: follows() }).toEqual({ below: 0, follows: true })
  })

  it('is left to the next frame when a reply is drawn, with nothing laid out before', () => {
    const { scrolled, changed, scroll, grow, reads, scope } = conversation(5000)
    scroll(-300)
    scrolled()
    const before = reads()
    grow(120)
    changed()
    scope.stop()
    expect(reads() - before).toBe(0)
  })

  it('goes to the end where the App takes it there, and is taken along from then on', () => {
    const { scrolled, changed, toEnd, scroll, grow, below, scope } = conversation(5000)
    scroll(-2000)
    scrolled()
    grow(120)
    toEnd()
    const there = below()
    grow(120)
    changed()
    scope.stop()
    expect({ there, after: below() }).toEqual({ there: 0, after: 0 })
  })
})

describe('a view the App moves', () => {
  it('over older messages added above it stays with what it showed, though that now stands past where the end was', () => {
    const { scrolled, changed, resized, moveBy, scroll, grow, top, follows, scope } = conversation(1700)
    scroll(-1100)
    scrolled()
    grow(2500)
    moveBy(2500)
    scrolled()
    resized()
    grow(80)
    changed()
    resized()
    scope.stop()
    expect({ top: top(), follows: follows() }).toEqual({ top: 2500, follows: false })
  })

  it('follows where a travel of the App\'s has put it at the end, though it stood there on the frame before', () => {
    const { scrolled, changed, placed, scroll, rest, grow, below, scope } = conversation(5000)
    scroll(-300)
    scrolled()
    rest()
    scroll(300)
    changed()
    rest()
    placed()
    grow(100)
    changed()
    scope.stop()
    expect(below()).toBe(0)
  })

  it('is read where it was put: near the end it stays there, and at the end it follows', () => {
    const put = [-30, 0].map((by) => {
      const { moveBy, changed, resized, grow, top, follows, scope } = conversation(5000)
      moveBy(by)
      const told = follows()
      resized()
      grow(120)
      changed()
      resized()
      scope.stop()
      return { told, top: top() }
    })
    expect(put).toEqual([{ told: false, top: 4370 }, { told: true, top: 4520 }])
  })
})

describe('what is watched of the conversation', () => {
  it('is no longer read on a frame once the scope that watched it ends', () => {
    const { scrolled, scroll, reads, rest, scope } = conversation(5000)
    scroll(-300)
    scrolled()
    vi.advanceTimersToNextFrame()
    scope.stop()
    const before = reads()
    rest()
    expect(reads() - before).toBe(0)
  })

  it('is the size of the scroller and of its content, until the scope that watched them ends', () => {
    const { element, column, scope } = conversation(5000)
    const during = observers.flatMap(({ watched }) => watched)
    scope.stop()
    expect({ during: [during.length, during[0] === element, during[1] === column], after: observers.flatMap(({ watched }) => watched) }).toEqual({ during: [2, true, true], after: [] })
  })
})
