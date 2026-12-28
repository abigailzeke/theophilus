// Whether the conversation follows its end, and that what the user reads stays
// where it stands as older messages are added above it, or those above it are
// drawn anew by other elements (lib/following.ts), over a scroller whose sizes
// the test sets, padded by what lies under the App's top and under its foot, and
// whose place is clamped as a browser clamps it, on frames held
// by fake timers, with a ResizeObserver that calls back when the test says
// that a size changed.

import { effectScope, isReadonly, ref } from 'vue'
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
  document.body.innerHTML = ''
})

// A scroller that shows 600 of `content` between what of it lies under the
// App's top and what lies under its foot, following from its end, as it does once
// mounted. scroll() moves
// the view as the user does, and the browser has yet to say so; grow() adds
// to what it holds, at its foot, and fit() gives the view another height;
// under() is the App giving it its place under a top of another height, and
// over() over a foot of another, which changes nothing it shows and is told by
// nobody; turn() is a phone
// turned, which lays the view out at its new width and, for a moment, at the
// height it is given besides, before its own; hide() takes the view off the
// page's layout, where a browser gives it no size and no place, or puts it
// back where it was, or as near as what it then holds goes;
// resized() is the browser's word that a size changed; rest() lets the view
// stand still for two frames; and reads() is how often its height was read.
function conversation(content: number) {
  // In the page, since jsdom reads the style of a part outside it only once.
  const element = document.body.appendChild(document.createElement('main'))
  const column = element.appendChild(document.createElement('div'))
  let place = 0
  let tall = content
  let height = 600
  let width = 390
  let top = 0
  let foot = 0
  let gone = false
  let read = 0
  const clamped = (value: number) => Math.max(0, Math.min(tall - height, value))
  const under = (by: number) => {
    top = by
    element.style.paddingTop = `${by}px`
  }
  const over = (by: number) => {
    foot = by
    element.style.paddingBottom = `${by}px`
  }
  under(61)
  over(142)
  Object.defineProperties(element, {
    clientWidth: { get: () => (gone ? 0 : width) },
    clientHeight: { get: () => (gone ? 0 : height + top + foot) },
    scrollHeight: {
      get: () => {
        read += 1
        return gone ? 0 : Math.round(Math.max(tall, height) + top + foot)
      },
    },
    scrollTop: { get: () => (gone ? 0 : place), set: (value: number) => (place = gone ? place : clamped(value)) },
  })
  element.getBoundingClientRect = () => ({ top: 0, bottom: gone ? 0 : height + top + foot }) as DOMRect
  Object.defineProperty(column, 'clientHeight', { get: () => (gone ? 0 : Math.round(tall)) })
  column.getBoundingClientRect = () => ({ top: gone ? 0 : top - place }) as DOMRect
  const heard: Array<{ follows: boolean; arrived: boolean }> = []
  const scope = effectScope()
  const following = scope.run(() => useFollowing(ref(element), ref(column), (follows, arrived) => heard.push({ follows, arrived })))!
  following.toEnd()
  return {
    ...following,
    element,
    column,
    scope,
    scroll: (by: number) => (place += by),
    grow: (by: number) => {
      tall += by
      if (!gone) place = clamped(place)
    },
    fit: (to: number) => {
      height = to
      if (!gone) place = clamped(place)
    },
    under,
    over,
    hide: (away: boolean) => {
      gone = away
      if (!gone) place = clamped(place)
    },
    turn: (to: { width: number; height: number; tall: number }, first = height) => {
      width = to.width
      tall = to.tall
      height = first
      place = clamped(place)
      height = to.height
      place = clamped(place)
    },
    rest: () => {
      vi.advanceTimersToNextFrame()
      vi.advanceTimersToNextFrame()
    },
    resized: () => observers.filter(({ watched }) => watched.length).forEach(({ notice }) => notice()),
    top: () => place,
    below: () => Math.round(tall) - height - place,
    follows: () => heard.at(-1)?.follows,
    arrived: () => heard.at(-1)?.arrived,
    reads: () => read,
  }
}

// Each way the end can move that is not the content's: the box to type in
// grows, first pushing the view and then holding it beneath it, and is emptied; a
// phone's keyboard rises, and falls; the App's top grows by a banner in the same
// manner, and the banner goes; a phone is turned on its side, and back; and a window
// is made larger, by way of one larger still, and small again.
type View = ReturnType<typeof conversation>
const SIDE = { width: 844, height: 220, tall: 3400 }
const UPRIGHT = { width: 390, height: 600, tall: 5000 }
const MOVES: Record<string, Array<(view: View) => void>> = {
  box: [(view) => view.fit(480), (view) => view.over(262), (view) => view.over(142), (view) => view.fit(600)],
  keyboard: [(view) => view.fit(300), (view) => view.fit(600)],
  top: [(view) => view.fit(530), (view) => view.under(131), (view) => view.under(61), (view) => view.fit(600)],
  turned: [(view) => view.turn(SIDE), (view) => view.turn(UPRIGHT)],
  window: [(view) => view.turn({ width: 1280, height: 700, tall: 3400 }, 760), (view) => view.turn(UPRIGHT)],
}
// A browser's word of a view that has another size: that it was scrolled,
// and that it was resized, in either order.
const TOLD: Record<string, (view: View) => void> = {
  'the scroll first': (view) => (view.scrolled(), view.resized()),
  'the size first': (view) => (view.resized(), view.scrolled()),
}
const everyMove = Object.keys(MOVES).flatMap((move) => Object.keys(TOLD).map((told) => ({ move, told })))

describe('a view at the end of the conversation', () => {
  it.each(everyMove)('stays at it through each other way the end can move, and follows from there: $move, told $told', ({ move, told }) => {
    const view = conversation(5000)
    const below: number[] = []
    for (const step of MOVES[move]!) {
      step(view)
      TOLD[told]!(view)
      below.push(view.below())
    }
    view.grow(120)
    view.changed()
    below.push(view.below())
    view.scope.stop()
    expect({ below, follows: view.follows() }).toEqual({ below: below.map(() => 0), follows: true })
  })

  it('is taken along to it once it is shown again after it was hidden, and follows from there', () => {
    const { changed, resized, grow, hide, below, follows, scope } = conversation(5000)
    hide(true)
    resized()
    grow(120)
    changed()
    hide(false)
    resized()
    const there = below()
    grow(120)
    changed()
    scope.stop()
    expect({ there, after: below(), follows: follows() }).toEqual({ there: 0, after: 0, follows: true })
  })

  it('stays at it where a reply is drawn once a phone that is turned has its new width, before it has its new height and before the browser has said either', () => {
    const view = conversation(5000)
    const below: number[] = []
    let height = UPRIGHT.height
    for (const to of [SIDE, UPRIGHT]) {
      view.turn({ ...to, height })
      view.grow(120)
      view.changed()
      below.push(view.below())
      view.fit(to.height)
      view.resized()
      below.push(view.below())
      height = to.height
    }
    view.scope.stop()
    expect({ below, follows: view.follows() }).toEqual({ below: [0, 0, 0, 0], follows: true })
  })

  it('is left by the first scroll of the user\'s, once the App has given it its place under the top, of which nothing is told', () => {
    const { scrolled, changed, scroll, under, grow, top, follows, scope } = conversation(5000)
    under(123)
    scroll(-40)
    scrolled()
    grow(120)
    changed()
    scope.stop()
    expect({ top: top(), follows: follows() }).toEqual({ top: 4360, follows: false })
  })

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

  it.each(everyMove.filter(({ move }) => move !== 'turned' && move !== 'window'))('stays where it is through each other way the end can move, by however little it was scrolled: $move, told $told', ({ move, told }) => {
    const stood = [2, 40, 96, 1500].map((by) => {
      const view = conversation(5000)
      view.scroll(-by)
      view.scrolled()
      view.rest()
      const tops = MOVES[move]!.map((step) => {
        step(view)
        TOLD[told]!(view)
        view.rest()
        return view.top()
      })
      view.scope.stop()
      return { stayed: tops.every((top) => top === 4400 - by), follows: view.follows(), arrived: view.arrived() }
    })
    expect(stood).toEqual(stood.map(() => ({ stayed: true, follows: false, arrived: false })))
  })

  // Laid out at once at its new size; at its new width first; and told of
  // that too, with the view taller for as long, by what a phone's status area
  // no longer takes.
  const TURNS: Array<Array<(view: View) => void>> = [
    [(view) => view.turn(SIDE, SIDE.height)],
    [(view) => view.turn(SIDE)],
    [(view) => view.turn({ ...SIDE, height: 675 }), (view) => view.turn(SIDE)],
  ]
  it.each(Object.keys(TOLD))('is not taken along from where a phone that is turned left it, though that is the end, or was for a moment, told %s', (told) => {
    const turned = TURNS.map((steps) => {
      const view = conversation(5000)
      view.scroll(-40)
      view.scrolled()
      view.rest()
      const after = [steps, MOVES.turned!.slice(1)].map((moves) => {
        for (const move of moves) {
          move(view)
          TOLD[told]!(view)
        }
        view.rest()
        return { below: view.below(), follows: view.follows(), arrived: view.arrived() }
      })
      view.scope.stop()
      return after
    })
    const left = { follows: false, arrived: false }
    expect(turned).toEqual([
      [{ below: 0, ...left }, { below: 1220, ...left }],
      [{ below: 380, ...left }, { below: 1600, ...left }],
      [{ below: 455, ...left }, { below: 1675, ...left }],
    ])
  })

  it.each(Object.keys(TOLD))('is taken along again where the view has opened down to its end, as a phone\'s keyboard falls, told %s', (told) => {
    const view = conversation(5000)
    view.fit(300)
    view.resized()
    view.scroll(-200)
    view.scrolled()
    view.rest()
    view.fit(600)
    TOLD[told]!(view)
    const fell = { below: view.below(), follows: view.follows() }
    view.grow(120)
    view.changed()
    view.scope.stop()
    expect({ fell, after: view.below() }).toEqual({ fell: { below: 0, follows: true }, after: 0 })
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

  it('stays where it is put as all that is left of the content is in view, and is not taken along as that grows again', () => {
    const { scrolled, changed, resized, scroll, rest, grow, top, follows, scope } = conversation(5000)
    scroll(-1500)
    scrolled()
    rest()
    grow(-4800)
    resized()
    scrolled()
    rest()
    grow(4900)
    changed()
    resized()
    scope.stop()
    expect({ top: top(), follows: follows() }).toEqual({ top: 0, follows: false })
  })

  it.each([0, -40, 40])('is where it was once it is shown again after it was hidden, and knows what arrived meanwhile, also where it is scrolled by %i as it is shown', (by) => {
    const { scrolled, changed, resized, scroll, rest, grow, hide, top, follows, arrived, scope } = conversation(5000)
    scroll(-1500)
    scrolled()
    rest()
    hide(true)
    resized()
    rest()
    grow(120)
    changed()
    rest()
    hide(false)
    scroll(by)
    scrolled()
    resized()
    rest()
    scope.stop()
    expect({ top: top(), follows: follows(), arrived: arrived() }).toEqual({ top: 2900 + by, follows: false, arrived: true })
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

describe('what has arrived below a view that has left its end', () => {
  it('is said once something has, by however little the user scrolled and also where that is not yet told, and until they are back at the end', () => {
    const { scrolled, changed, resized, toEnd, scroll, grow, arrived, scope } = conversation(5000)
    scroll(-40)
    scrolled()
    grow(-24)
    resized()
    const seen = [arrived()]
    grow(24)
    changed()
    resized()
    seen.push(arrived())
    grow(-24)
    resized()
    seen.push(arrived())
    scroll(40)
    scrolled()
    seen.push(arrived())
    scroll(-40)
    grow(24)
    changed()
    seen.push(arrived())
    toEnd()
    scroll(-40)
    scrolled()
    seen.push(arrived())
    scope.stop()
    expect(seen).toEqual([false, true, true, false, true, false])
  })

  it('is not what the view was taken along to before the user left the end, nor older messages added above', () => {
    const view = conversation(1700)
    const { above } = messagesOf(view, 8)
    view.grow(120)
    view.changed()
    view.scroll(-300)
    view.scrolled()
    view.resized()
    const left = view.arrived()
    above(2500)
    view.moveBy(2500)
    view.resized()
    const added = view.arrived()
    view.grow(24)
    view.resized()
    view.scope.stop()
    expect({ left, added, below: view.arrived() }).toEqual({ left: false, added: false, below: true })
  })

  // A message below the reader loses more of its height, as it is drawn anew,
  // than a short one that has come adds: what is counted is from the start of
  // the last message there was, whichever that is by now, and by no note after
  // it, which may go.
  it.each([
    { how: 'which came since the view was first read', names: ['one', 'two'], later: ['three', 'four'] },
    { how: 'which stands before a note that goes', names: ['one', 'two', 'three', 'four', ''], later: [] },
  ])('is counted from the last message there was, $how', async ({ names, later }) => {
    const view = conversation(1000)
    const heights = new Map<Element, number>()
    const add = (name: string, high: number) => {
      const message = view.column.appendChild(document.createElement('p'))
      message.dataset.place = name
      heights.set(message, high)
      message.getBoundingClientRect = () => {
        const over = [...view.column.children].slice(0, [...view.column.children].indexOf(message)).reduce((sum, each) => sum + heights.get(each)!, 0)
        const top = view.column.getBoundingClientRect().top + 1000 + over
        return { top, bottom: top + high } as DOMRect
      }
      view.grow(high)
      view.changed()
      view.resized()
    }
    for (const name of [...names, ...later]) add(name, name ? 200 : 40)
    view.scroll(-300)
    view.scrolled()
    view.rest()
    const before = view.arrived()
    await view.addAbove(async (adding) => {
      adding()
      for (const each of [...view.column.children]) {
        view.grow(-heights.get(each)!)
        each.remove()
      }
      for (const name of [...names, ...later].filter(Boolean)) add(name, 140)
      add('five', 140)
    })
    view.scope.stop()
    expect({ before, after: view.arrived() }).toEqual({ before: false, after: true })
  })

  it('is what the App finds there as it moves the view, before anything has said that the content has another size', () => {
    const { moveBy, scroll, scrolled, grow, arrived, scope } = conversation(5000)
    scroll(-300)
    scrolled()
    moveBy(-40)
    const none = arrived()
    grow(24)
    moveBy(-40)
    scope.stop()
    expect({ none, below: arrived() }).toEqual({ none: false, below: true })
  })

  it('is no App\'s top that is less high, as its banner goes, nor a message above the last that is less or more high than it was', () => {
    const view = conversation(5000)
    const { above } = messagesOf(view, 25)
    view.under(131)
    view.scroll(-300)
    view.scrolled()
    const seen = []
    for (const change of [() => view.under(61), () => above(48), () => above(-48), () => view.grow(24)]) {
      change()
      view.resized()
      seen.push(view.arrived())
    }
    view.scope.stop()
    expect(seen).toEqual([false, false, false, true])
  })

  it('is no room made at the foot of the content, which holds nothing', () => {
    const { column, scrolled, resized, scroll, grow, arrived, scope } = conversation(5000)
    scroll(-40)
    scrolled()
    grow(56)
    column.style.paddingBottom = '56px'
    resized()
    scope.stop()
    expect(arrived()).toBe(false)
  })
})

describe('whether the view follows, for another part of the App', () => {
  it('is as it is told, and is only read', () => {
    const { following, scrolled, scroll, scope } = conversation(5000)
    const seen = [following.value]
    scroll(-40)
    scrolled()
    seen.push(following.value)
    scroll(40)
    scrolled()
    seen.push(following.value)
    scope.stop()
    expect({ seen, readOnly: isReadonly(following) }).toEqual({ seen: [true, false, true], readOnly: true })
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

  it('is left to a travel of the App\'s that a reply outruns, past where the end had been, until it is put at the end', () => {
    const { element, scrolled, resized, placed, scroll, rest, grow, below, follows, scope } = conversation(5000)
    scroll(-900)
    scrolled()
    rest()
    const seen: number[] = []
    for (let frame = 0; frame < 3; frame += 1) {
      vi.advanceTimersToNextFrame()
      element.scrollTop += 400
      grow(200)
      resized()
      seen.push(below())
    }
    element.scrollTop = 1e6
    placed()
    scope.stop()
    expect({ seen, there: below(), follows: follows() }).toEqual({ seen: [700, 500, 300], there: 0, follows: true })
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

// Messages down a conversation, each 200 high and named by data-place as the
// view's are, and laid out nowhere while the view is hidden. above() adds what
// is `by` high over them, as older messages, and leaves the view where it
// stands.
function messagesOf(view: View, count: number) {
  let over = 0
  const messages = Array.from({ length: count }, (_, at) => {
    const message = view.column.appendChild(document.createElement('p'))
    message.dataset.place = `message ${at}`
    message.getBoundingClientRect = () => {
      const [top, height] = view.element.clientHeight ? [view.column.getBoundingClientRect().top + over + at * 200, 200] : [0, 0]
      return { top, bottom: top + height } as DOMRect
    }
    return message
  })
  return {
    messages,
    above: (by: number) => {
      over += by
      view.grow(by)
    },
  }
}

describe('what the user reads, as older messages are added above it', () => {
  // A view of 25 messages scrolled up to its tenth.
  const scrolledUp = () => {
    const view = conversation(5000)
    const { messages, above } = messagesOf(view, 25)
    view.scroll(-2550)
    view.scrolled()
    view.rest()
    return { ...view, messages, above }
  }
  const stands = (view: Pick<View, 'top' | 'follows' | 'arrived'>) => ({ top: view.top(), follows: view.follows(), arrived: view.arrived() })

  it('stays where it stands, from where the view was as they were added, also where it is hidden and shown at once, and only where they were', async () => {
    const view = scrolledUp()
    // As the control says above them that none could be read.
    await view.addAbove(async () => view.above(28))
    const none = view.top()
    await view.addAbove(async (adding) => {
      view.scroll(-300)
      adding()
      view.above(2500)
    })
    for (const away of [true, false]) {
      view.hide(away)
      view.resized()
    }
    view.rest()
    view.scope.stop()
    expect({ none, after: stands(view) }).toEqual({ none: 1850, after: { top: 4050, follows: false, arrived: false } })
  })

  it.each([
    { how: 'told by its size', by: 0, told: (view: View) => view.resized() },
    { how: 'scrolled up in the frame it is shown in', by: -40, told: (view: View) => (view.scrolled(), view.resized()) },
    { how: 'scrolled down in it', by: 40, told: (view: View) => (view.scrolled(), view.resized()) },
    { how: 'as a reply is drawn in it', by: 0, told: (view: View) => (view.changed(), vi.advanceTimersToNextFrame(), view.resized()) },
  ])('stays where it stands where the view is hidden as they are added, once it is shown again, $how, and once', async ({ by, told }) => {
    const seen = await Promise.all([0, 120].map(async (reply) => {
      const view = scrolledUp()
      view.hide(true)
      view.resized()
      await view.addAbove(async (adding) => {
        adding()
        view.above(2600.6)
      })
      view.grow(reply)
      view.hide(false)
      view.scroll(by)
      told(view)
      view.rest()
      const shown = { ...stands(view), top: Math.round(view.top()) }
      view.hide(true)
      view.resized()
      view.hide(false)
      view.resized()
      view.rest()
      view.scope.stop()
      return { shown, again: Math.round(view.top()) }
    }))
    const top = Math.round(4450.6 + by)
    expect(seen).toEqual([false, true].map((arrived) => ({ shown: { top, follows: false, arrived }, again: top })))
  })

  it.each([
    { who: 'whom the end had come up to, as what was under them went, is at the end and is taken along', leave: (view: View) => (view.grow(-2600), view.resized()), top: 4300, below: 0, follows: true },
    { who: 'who had scrolled up, by however little, is left there and is not', leave: (view: View) => (view.toEnd(), view.scroll(-2), view.scrolled()), top: 6898, below: 2, follows: false },
  ])('is what it was where the view did not follow its end as it was hidden: one $who', async ({ leave, top, below, follows }) => {
    const view = scrolledUp()
    leave(view)
    view.rest()
    view.hide(true)
    view.resized()
    await view.addAbove(async (adding) => {
      adding()
      view.above(2500)
    })
    view.hide(false)
    view.scrolled()
    view.resized()
    const shown = { ...stands(view), below: view.below() }
    view.grow(120)
    view.changed()
    view.scope.stop()
    expect({ shown, after: view.below() }).toEqual({ shown: { top, below, follows, arrived: false }, after: follows ? 0 : below + 120 })
  })

  it('is left to the App where it moves the view as it is shown again', async () => {
    const view = scrolledUp()
    view.hide(true)
    view.resized()
    await view.addAbove(async (adding) => {
      adding()
      view.above(2500)
    })
    view.hide(false)
    view.moveBy(-600)
    view.resized()
    view.rest()
    view.scope.stop()
    expect(stands(view)).toEqual({ top: 1250, follows: false, arrived: false })
  })

  it('is not made up for by a message that has left the page meanwhile', async () => {
    const view = scrolledUp()
    view.hide(true)
    view.resized()
    for (const message of view.messages) message.remove()
    await view.addAbove(async (adding) => {
      adding()
      view.above(2500)
    })
    view.hide(false)
    view.resized()
    view.scope.stop()
    expect(view.top()).toBe(1850)
  })

  it('is known again once the user has left the end, where the view followed it as they were added and was hidden', async () => {
    const view = conversation(5000)
    const { above } = messagesOf(view, 25)
    view.hide(true)
    view.resized()
    await view.addAbove(async (adding) => {
      adding()
      above(2500)
    })
    view.hide(false)
    view.resized()
    view.scroll(-300)
    view.scrolled()
    view.rest()
    const left = await view.addAbove(async (adding) => {
      adding()
      above(2500)
    })
    view.scope.stop()
    expect({ left, ...stands(view), below: view.below() }).toEqual({ left: false, top: 9100, follows: false, arrived: false, below: 300 })
  })

  it('goes to the end where the view follows it, hidden or not', async () => {
    const below = await Promise.all([false, true].map(async (away) => {
      const view = conversation(5000)
      const { above } = messagesOf(view, 25)
      view.hide(away)
      view.resized()
      await view.addAbove(async (adding) => {
        adding()
        above(2500)
      })
      view.hide(false)
      view.resized()
      view.scope.stop()
      return { below: view.below(), follows: view.follows() }
    }))
    expect(below).toEqual([{ below: 0, follows: true }, { below: 0, follows: true }])
  })
})

// What an ended session does: each message is drawn again by an element of its
// own, under the name it had, and less high; and one that is written since, in
// the new session, may take the element of an old one.
describe('what the user reads, as the messages above it are drawn anew', () => {
  const NAMES = Array.from({ length: 25 }, (_, at) => `${at % 2 ? 'agent' : 'user'} 2026-12-23T09:${String(at + 10)}:00Z`)
  // A view of 25 messages, each named and 200 high, scrolled up so that the
  // eleventh is the first that begins in view, 150 below its upper edge; or by
  // so much from its end.
  const scrolledUp = (names: readonly string[] = NAMES, by = 2550) => {
    const view = conversation(5000)
    const { messages } = messagesOf(view, 25)
    messages.forEach((message, at) => (message.dataset.place = names[at]))
    view.scroll(-by)
    view.scrolled()
    view.rest()
    // Drawn again `high` each, all but those left out, with `next` after them.
    const redraw = (high: number, { left = [], next = [] }: { left?: readonly number[]; next?: readonly HTMLElement[] } = {}) => {
      const drawn = names.flatMap((name, at) => {
        if (left.includes(at)) return []
        const message = document.createElement('p')
        message.dataset.place = name
        return [message]
      })
      view.column.replaceChildren(...drawn, ...next)
      ;[...drawn, ...next].forEach((message, at) => {
        message.getBoundingClientRect = () => {
          const top = view.element.clientHeight ? view.column.getBoundingClientRect().top + at * high : 0
          return { top, bottom: top + (view.element.clientHeight ? high : 0) } as DOMRect
        }
      })
      view.grow((drawn.length + next.length) * high - 5000)
    }
    return { ...view, messages, redraw }
  }
  const stands = (view: Pick<View, 'top' | 'follows'>) => ({ top: view.top(), follows: view.follows() })

  it('stays where it stands, by its name, though its element has gone, and is known by its new one from then on', async () => {
    const view = scrolledUp()
    const seen = []
    for (const high of [188, 176]) {
      await view.addAbove(async (adding) => {
        adding()
        view.redraw(high)
      })
      view.resized()
      view.rest()
      seen.push(stands(view))
    }
    view.scope.stop()
    expect(seen).toEqual([{ top: 10 * 188 - 150, follows: false }, { top: 10 * 176 - 150, follows: false }])
  })

  it('stays so where the view is hidden meanwhile, once it is shown again', async () => {
    const view = scrolledUp()
    view.hide(true)
    view.resized()
    await view.addAbove(async (adding) => {
      adding()
      view.redraw(188)
    })
    view.hide(false)
    view.resized()
    view.rest()
    view.scope.stop()
    expect(stands(view)).toEqual({ top: 10 * 188 - 150, follows: false })
  })

  it('stays so where the view is hidden before they are, and shown again before they are drawn anew once more, and the browser has yet to say either', async () => {
    const view = scrolledUp()
    for (const [isHidden, high] of [[true, 188], [false, 176]] as const) {
      view.hide(isHidden)
      await view.addAbove(async (adding) => {
        adding()
        view.redraw(high)
      })
      if (isHidden) view.resized()
    }
    view.resized()
    view.rest()
    view.scope.stop()
    expect(stands(view)).toEqual({ top: 10 * 176 - 150, follows: false })
  })

  // The view in front has a top of another height, as in large text, which the
  // App's own view has again only once the browser has told of it.
  it('stays so where they are drawn anew in the frame the view is shown again in, while it still lies under the other view\'s top', async () => {
    const view = scrolledUp()
    view.hide(true)
    view.resized()
    view.under(37)
    await view.addAbove(async (adding) => {
      adding()
      view.hide(false)
      view.redraw(188)
    })
    view.under(61)
    view.resized()
    view.rest()
    view.scope.stop()
    expect(stands(view)).toEqual({ top: 10 * 188 - 150, follows: false })
  })

  // The browser takes a view whose content has become less high than where it
  // stood up to its end.
  it.each([['shown', false], ['hidden meanwhile', true]])('stays so near the end of a long one, %s, where the browser has the view end above where it stood', async (_how, isHidden) => {
    const view = scrolledUp(NAMES, 300)
    if (isHidden) {
      view.hide(true)
      view.resized()
    }
    await view.addAbove(async (adding) => {
      adding()
      view.redraw(150)
    })
    if (isHidden) {
      view.hide(false)
      view.resized()
    }
    view.rest()
    view.scope.stop()
    // The twenty-second stood 100 below the view's upper edge.
    expect(stands(view)).toEqual({ top: 21 * 150 - 100, follows: false })
  })

  // Those in view lose more of their height than the user had scrolled up by.
  it.each([['shown', false], ['hidden meanwhile', true]])('is at the end where that has come up to the user with them, and is taken along from there, %s', async (_how, isHidden) => {
    const view = scrolledUp(NAMES, 40)
    if (isHidden) {
      view.hide(true)
      view.resized()
    }
    await view.addAbove(async (adding) => {
      adding()
      view.redraw(150)
    })
    if (isHidden) {
      view.hide(false)
      view.resized()
    }
    const there = { ...stands(view), arrived: view.arrived() }
    view.grow(120)
    view.changed()
    view.scope.stop()
    expect({ there, after: view.below() }).toEqual({ there: { top: 25 * 150 - 600, follows: true, arrived: false }, after: 0 })
  })

  it('is not taken along where the end comes up to the user only once the view is shown again', async () => {
    const view = scrolledUp(NAMES, 300)
    view.hide(true)
    view.resized()
    await view.addAbove(async (adding) => {
      adding()
      view.redraw(188)
    })
    view.hide(false)
    view.resized()
    view.rest()
    view.grow(-400)
    view.resized()
    view.scope.stop()
    expect({ below: view.below(), follows: view.follows() }).toEqual({ below: 0, follows: false })
  })

  // As a phone finds it that wakes in the morning: the day's first messages are
  // there with the old ones drawn anew, by one read. Those below what is read
  // may lose more of their height than what has come has.
  it.each([
    { what: 'a message and its reply', next: 2, high: 188, arrived: true },
    { what: 'a message, less high than what those before it have lost', next: 1, high: 140, arrived: true },
    { what: 'nothing', next: 0, high: 188, arrived: false },
  ].flatMap((each) => [false, true].map((isHidden) => ({ ...each, isHidden, how: isHidden ? 'hidden' : 'shown' }))))('says whether something has come below them with it, $what, where the view is $how', async ({ next, high, arrived, isHidden }) => {
    const view = scrolledUp(NAMES, 300)
    if (isHidden) {
      view.hide(true)
      view.resized()
    }
    await view.addAbove(async (adding) => {
      adding()
      view.redraw(high, {
        next: Array.from({ length: next }, (_, at) => {
          const message = document.createElement('p')
          message.dataset.place = `${at % 2 ? 'agent' : 'user'} 2026-12-24T07:0${at}:00Z`
          return message
        }),
      })
    })
    view.hide(false)
    view.resized()
    view.rest()
    view.scope.stop()
    expect({ ...stands(view), arrived: view.arrived() }).toEqual({ top: 21 * high - 100, follows: false, arrived })
  })

  it('is the one that fills the view where none begins in it', async () => {
    const view = conversation(5000)
    const [long, next] = Array.from({ length: 2 }, (_, at) => {
      const message = view.column.appendChild(document.createElement('p'))
      message.dataset.place = NAMES[at]
      return message
    })
    let over = 400
    long!.getBoundingClientRect = () => ({ top: over - view.element.scrollTop, bottom: over + 4000 - view.element.scrollTop }) as DOMRect
    next!.getBoundingClientRect = () => ({ top: over + 4004 - view.element.scrollTop, bottom: over + 4400 - view.element.scrollTop }) as DOMRect
    view.scroll(-2550)
    view.scrolled()
    view.rest()
    await view.addAbove(async (adding) => {
      adding()
      over -= 120
    })
    view.scope.stop()
    expect(view.top()).toBe(1850 - 120)
  })

  it('is the one that fills the view where the next begins under the App\'s foot, and stays though both are less high', async () => {
    const view = conversation(5000)
    // From 400 into the content, and the next 4 after it.
    let [over, high] = [400, 2150]
    const [long, next] = Array.from({ length: 2 }, (_, at) => {
      const message = view.column.appendChild(document.createElement('p'))
      message.dataset.place = NAMES[at]
      return message
    })
    long!.getBoundingClientRect = () => ({ top: over - view.element.scrollTop, bottom: over + high - view.element.scrollTop }) as DOMRect
    next!.getBoundingClientRect = () => ({ top: over + high + 4 - view.element.scrollTop, bottom: over + high + 200 - view.element.scrollTop }) as DOMRect
    view.scroll(-2550)
    view.scrolled()
    view.rest()
    // What is shown ends at 661, and the view itself at 803.
    const begins = next!.getBoundingClientRect().top
    await view.addAbove(async (adding) => {
      adding()
      over -= 120
      high -= 300
    })
    view.scope.stop()
    expect([begins, view.top()]).toEqual([704, 1850 - 120])
  })

  it('is not taken for the message that has its element by then', async () => {
    const view = scrolledUp()
    const [taken] = view.messages.slice(10)
    await view.addAbove(async (adding) => {
      adding()
      taken!.dataset.place = 'user 2026-12-23T21:00:00Z'
      view.redraw(188, { next: [taken!] })
    })
    view.scope.stop()
    expect(view.top()).toBe(10 * 188 - 150)
  })

  it('is known by its element alone where nothing there has a name, or it gets another as its time is known', async () => {
    const tops = []
    for (const name of ['', 'user 2026-12-23T09:19:03Z']) {
      const view = scrolledUp(NAMES.map((each) => name && each))
      await view.addAbove(async (adding) => {
        adding()
        view.messages[10]!.dataset.place = name
        const top = () => view.column.getBoundingClientRect().top + 1900
        view.messages[10]!.getBoundingClientRect = () => ({ top: top(), bottom: top() + 200 }) as DOMRect
      })
      view.scope.stop()
      tops.push(view.top())
    }
    expect(tops).toEqual([1750, 1750])
  })

  // A note has no name, and one of an open session's goes as that ends.
  it('is the message under a note that begins above it in view, also where the note goes', async () => {
    const view = scrolledUp(NAMES.map((each, at) => (at === 10 ? '' : each)))
    const left = await view.addAbove(async (adding) => {
      adding()
      view.redraw(188, { left: [10] })
    })
    view.scope.stop()
    // The twelfth stood 350 below the view's upper edge, and is the eleventh.
    expect({ left, ...stands(view) }).toEqual({ left: false, top: 10 * 188 - 350, follows: false })
  })

  it('leaves the view where it is, and not following, where it has left the page, and says so', async () => {
    const view = scrolledUp()
    const one = await view.addAbove(async (adding) => {
      adding()
      view.redraw(188, { left: [10] })
    })
    const stood = stands(view)
    const all = await view.addAbove(async (adding) => {
      adding()
      view.redraw(188, { left: NAMES.map((_, at) => at) })
    })
    view.scope.stop()
    expect([{ left: one, ...stood }, { left: all, ...stands(view) }]).toEqual([{ left: true, top: 1850, follows: false }, { left: true, top: 0, follows: false }])
  })

  it('is said to have left the page where there was none', async () => {
    const { addAbove, scroll, scrolled, rest, scope } = conversation(5000)
    scroll(-300)
    scrolled()
    rest()
    const left = await addAbove(async (adding) => adding())
    scope.stop()
    expect(left).toBe(true)
  })

  // As on the device that ended the session: every message leaves the page, and
  // is back frames later. The view opens meanwhile, as the question over the box
  // goes, and all that is left of the content is in it.
  describe('and leave the page before they are', () => {
    type Up = ReturnType<typeof scrolledUp>
    const gone = async (meanwhile: (view: Up) => void | Promise<void>, { before = () => {}, after = () => {}, back = {} }: { before?: (view: Up) => void; after?: (view: Up) => void; back?: { left?: readonly number[] } } = {}) => {
      const view = scrolledUp()
      view.fit(500)
      view.resized()
      view.rest()
      before(view)
      const left = await view.addAbove(async (adding) => {
        adding()
        view.redraw(188, { left: NAMES.map((_, at) => at) })
        view.fit(600)
        view.scrolled()
        view.resized()
        view.rest()
        await meanwhile(view)
        view.grow(5000)
        view.redraw(188, back)
      })
      const first = view.top()
      after(view)
      view.resized()
      view.rest()
      view.scope.stop()
      return { left, first, ...stands(view), below: view.below(), arrived: view.arrived() }
    }
    const STOOD = { left: false, top: 10 * 188 - 150, follows: false, below: 25 * 188 - 600 - (10 * 188 - 150), arrived: false }

    it('stays where it stood once they are back, and nothing has arrived', async () => {
      expect(await gone(() => {})).toEqual({ ...STOOD, first: STOOD.top })
    })

    it('is left where the App has moved the view meanwhile, as to its end for a message that is sent', async () => {
      expect(await gone((view) => view.toEnd())).toMatchObject({ left: false, follows: true, below: 0 })
    })

    // Another view in front, as the browser tells of it and a frame or two on.
    const show = (isShown: boolean) => (view: Up) => {
      view.hide(!isShown)
      view.resized()
      view.rest()
    }
    const both = (view: Up) => [true, false].forEach((isShown) => show(isShown)(view))
    const ORDERS = [
      { how: 'from before they leave it until they are back', given: { before: show(false), after: show(true) }, meanwhile: () => {} },
      { how: 'from before they leave it, and shown before they are back', given: { before: show(false) }, meanwhile: show(true) },
      { how: 'while they are away, and until they are back', given: { after: show(true) }, meanwhile: show(false) },
      { how: 'and shown again while they are away', given: {}, meanwhile: (view: Up) => [false, true].forEach((isShown) => show(isShown)(view)) },
      { how: 'from before they leave it until they are back, but for a moment between', given: { before: show(false), after: show(true) }, meanwhile: both },
    ]
    it.each(ORDERS)('stays where it stood where the view is hidden $how', async ({ given, meanwhile }) => {
      expect(await gone(meanwhile, given)).toMatchObject(STOOD)
    })

    it.each(ORDERS)('is said to have left the page where it is not back and the view is hidden $how', async ({ given, meanwhile }) => {
      expect(await gone(meanwhile, { ...given, back: { left: [10] } })).toMatchObject({ left: true })
    })

    it('stays where it stood where the view is hidden before the browser has said that they are gone, and is then left to the user', async () => {
      const view = scrolledUp()
      await view.addAbove(async (adding) => {
        adding()
        view.redraw(188, { left: NAMES.map((_, at) => at) })
        show(false)(view)
        view.redraw(188)
        view.grow(5000)
      })
      show(true)(view)
      const first = stands(view)
      view.hide(true)
      view.resized()
      view.hide(false)
      view.scroll(-40)
      view.scrolled()
      view.scope.stop()
      expect([first, stands(view)]).toEqual([1730, 1690].map((top) => ({ top, follows: false })))
    })

    it('stays where it stood where the same is asked for again, and is over, before they are back', async () => {
      let again: boolean | null = null
      const seen = await gone(async (view) => {
        again = await view.addAbove(async (adding) => adding())
      })
      expect([seen, again]).toEqual([{ ...STOOD, first: STOOD.top }, false])
    })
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
