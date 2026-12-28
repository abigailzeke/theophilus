// The way back to the latest message (lib/latest.ts): when it is offered,
// how long its travel takes, and the travel itself, on frames and a clock
// held by fake timers, over a scroller whose heights the test sets and
// whose place is clamped as a browser clamps it.

import { effectScope, ref } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { eased, farFromEnd, travelTime, travelToEnd, useLatest } from '../../src/lib/latest'

// A scroller `height` tall holding `content`, scrolled to `top`; grow()
// adds to what it holds, as a reply arriving does, and reads() says how
// often its height was read.
function scroller(height: number, content: number, top = 0) {
  const element = document.createElement('main')
  let place = top
  let tall = content
  let read = 0
  Object.defineProperties(element, {
    clientHeight: { get: () => height },
    scrollHeight: {
      get: () => {
        read += 1
        return tall
      },
    },
    scrollTop: { get: () => place, set: (value: number) => (place = Math.max(0, Math.min(tall - height, value))) },
  })
  return { element, grow: (by: number) => (tall += by), reads: () => read }
}

// Runs frames until `done` or `most` of them have run, and gives every
// place the scroller was at after one.
function frames(element: HTMLElement, done: () => boolean, most = 200) {
  const places: number[] = []
  for (let frame = 0; frame < most && !done(); frame += 1) {
    vi.advanceTimersToNextFrame()
    places.push(element.scrollTop)
  }
  return places
}

const reduced = (matches: boolean) => {
  window.matchMedia = ((query: string) => ({ matches: matches && query.includes('reduce'), media: query })) as unknown as typeof window.matchMedia
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['requestAnimationFrame', 'cancelAnimationFrame', 'performance'] })
})
afterEach(() => {
  vi.useRealTimers()
  reduced(false)
})

describe('when the way back is offered', () => {
  it('is past one whole screen from the end, and not at it or within it', () => {
    const view = (below: number) => ({ clientHeight: 600, scrollHeight: 5000, scrollTop: 5000 - 600 - below })
    expect([0, 96, 599, 600, 601, 3000].map((below) => farFromEnd(view(below)))).toEqual([false, false, false, false, true, true])
  })

  it('is never, in a conversation shorter than its scroller', () => {
    expect(farFromEnd({ clientHeight: 600, scrollHeight: 400, scrollTop: 0 })).toBe(false)
  })

  it('counts a screen as what the scroller shows between the App\'s top and its foot, where it passes under them', () => {
    const view = (below: number) => ({ clientHeight: 670, scrollHeight: 5000, scrollTop: 5000 - 670 - below })
    expect([599, 600, 601].map((below) => farFromEnd(view(below), 70))).toEqual([false, false, true])
  })
})

describe('how long a travel takes', () => {
  it('is 300 ms for a screen, grows with the square root of the distance, and is 800 ms at the most', () => {
    expect([0.5, 1, 4, 7, 100, 1000].map(travelTime)).toEqual([300, 300, 600, 793.7253933193772, 800, 800])
  })

  it('is eased in and out, from the start to the end, and only ever onward', () => {
    const shares = Array.from({ length: 11 }, (_, step) => eased(step / 10))
    expect([shares[0], shares[5], shares[10]]).toEqual([0, 0.5, 1])
    expect(shares.every((share, step) => step === 0 || share > shares[step - 1]!)).toBe(true)
  })
})

describe('a travel to the end', () => {
  it('passes through many places, only onward, and arrives exactly at the end in the time it is given', () => {
    const { element } = scroller(600, 10000)
    const ended = vi.fn()
    const begun = performance.now()
    travelToEnd(element, ended)
    const places = frames(element, () => ended.mock.calls.length > 0)
    expect({
      places: new Set(places.slice(0, -1)).size > 10,
      onward: places.every((place, at) => at === 0 || place >= places[at - 1]!),
      last: places.at(-1),
      ended: ended.mock.calls.length,
      took: performance.now() - begun >= travelTime(9400 / 600) && performance.now() - begun < travelTime(9400 / 600) + 20,
    }).toEqual({ places: true, onward: true, last: 9400, ended: 1, took: true })
  })

  it('takes the time of its distance in screens between the App\'s top and its foot, where the scroller passes under them', () => {
    // 2,400 from the end: four screens of the 600 seen between a top of 70 and a
    // foot of 140.
    const { element } = scroller(810, 3210)
    element.style.setProperty('scroll-padding-top', '70px')
    element.style.setProperty('scroll-padding-bottom', '140px')
    const ended = vi.fn()
    const begun = performance.now()
    travelToEnd(element, ended)
    frames(element, () => ended.mock.calls.length > 0)
    const took = performance.now() - begun
    expect(took >= travelTime(4) && took < travelTime(4) + 20).toBe(true)
  })

  it('arrives at the end as it is on the travel\'s last frame, when a reply grows the conversation on the way', () => {
    const { element, grow } = scroller(600, 6000)
    const ended = vi.fn()
    travelToEnd(element, ended)
    frames(element, () => false, 10)
    grow(2400)
    frames(element, () => ended.mock.calls.length > 0)
    expect({ top: element.scrollTop, end: element.scrollHeight - element.clientHeight, ended: ended.mock.calls.length }).toEqual({ top: 7800, end: 7800, ended: 1 })
  })

  it('gives way at once to a scroll of the user\'s own, and moves the scroller no more', () => {
    const { element } = scroller(600, 10000)
    const ended = vi.fn()
    travelToEnd(element, ended)
    frames(element, () => false, 10)
    element.scrollTop -= 300
    const hers = element.scrollTop
    const after = frames(element, () => false, 30)
    expect({ ended: ended.mock.calls.length, moved: after.some((place) => place !== hers) }).toEqual({ ended: 1, moved: false })
  })

  it('arrives on its first frame under reduced motion', () => {
    const { element } = scroller(600, 10000)
    const ended = vi.fn()
    travelToEnd(element, ended, true)
    expect(element.scrollTop).toBe(0)
    vi.advanceTimersToNextFrame()
    expect({ top: element.scrollTop, ended: ended.mock.calls.length }).toEqual({ top: 9400, ended: 1 })
  })

  it('stops where it stands when told, without ending', () => {
    const { element } = scroller(600, 10000)
    const ended = vi.fn()
    const stop = travelToEnd(element, ended)
    frames(element, () => false, 5)
    stop()
    const there = element.scrollTop
    frames(element, () => false, 60)
    expect({ top: element.scrollTop === there && there < 9400, ended: ended.mock.calls.length }).toEqual({ top: true, ended: 0 })
  })
})

describe('the way back for a scroller', () => {
  function way(height: number, content: number, top: number) {
    const made = scroller(height, content, top)
    const scope = effectScope()
    const latest = scope.run(() => useLatest(ref(made.element)))!
    return { ...made, scope, latest }
  }

  it('is shown when the conversation does not follow its end and lies far from it, and not otherwise, from the frame after it is told', () => {
    const { latest, element, scope } = way(600, 5000, 0)
    const seen: boolean[] = []
    const look = () => {
      vi.advanceTimersToNextFrame()
      seen.push(latest.shown.value)
    }
    latest.see(false, false)
    seen.push(latest.shown.value)
    look()
    latest.see(true, false)
    look()
    element.scrollTop = 5000 - 600 - 500
    latest.see(false, false)
    look()
    scope.stop()
    expect(seen).toEqual([false, true, false, false])
  })

  it('is shown past one screen of what the scroller shows between the App\'s top and its foot, and not at it', () => {
    const seen = [600, 601].map((below) => {
      const { latest, element, scope } = way(810, 5000, 5000 - 810 - below)
      element.style.setProperty('scroll-padding-top', '70px')
      element.style.setProperty('scroll-padding-bottom', '140px')
      latest.see(false, false)
      vi.advanceTimersToNextFrame()
      scope.stop()
      return latest.shown.value
    })
    expect(seen).toEqual([false, true])
  })

  it('is shown however near the end the view is once something has arrived below, until the conversation follows its end again', () => {
    const { latest, scope } = way(600, 5000, 4360)
    const seen = ([[false, false], [false, true], [true, false]] as const).map(([following, arrived]) => {
      latest.see(following, arrived)
      vi.advanceTimersToNextFrame()
      return latest.shown.value
    })
    scope.stop()
    expect(seen).toEqual([false, true, false])
  })

  it('reads the scroller once a frame, as it is on that frame, however often it is told', () => {
    const { latest, element, reads, scope } = way(600, 5000, 4400)
    latest.see(false, false)
    element.scrollTop = 0
    latest.see(true, false)
    latest.see(false, false)
    const before = reads()
    vi.advanceTimersToNextFrame()
    const read = { before, after: reads(), shown: latest.shown.value }
    scope.stop()
    expect(read).toEqual({ before: 0, after: 1, shown: true })
  })

  it('goes as its travel begins, is not shown again on the way, and calls back once the travel is over at the end', () => {
    const { latest, element, scope } = way(600, 5000, 0)
    latest.see(false, false)
    vi.advanceTimersToNextFrame()
    const ended = vi.fn(() => latest.see(true, false))
    latest.travel(ended)
    const going = { shown: latest.shown.value, travelling: latest.travelling() }
    frames(element, () => false, 3)
    latest.see(false, false)
    vi.advanceTimersToNextFrame()
    const onTheWay = latest.shown.value
    frames(element, () => ended.mock.calls.length > 0)
    const over = { shown: latest.shown.value, travelling: latest.travelling(), ended: ended.mock.calls.length, top: element.scrollTop }
    scope.stop()
    expect({ going, onTheWay, over }).toEqual({ going: { shown: false, travelling: true }, onTheWay: false, over: { shown: false, travelling: false, ended: 1, top: 4400 } })
  })

  it('arrives on the first frame when the user asks for reduced motion', () => {
    reduced(true)
    const { latest, element, scope } = way(600, 5000, 0)
    const ended = vi.fn()
    latest.travel(ended)
    vi.advanceTimersToNextFrame()
    scope.stop()
    expect({ top: element.scrollTop, ended: ended.mock.calls.length }).toEqual({ top: 4400, ended: 1 })
  })

  it('stops a travel with the scope that made it', () => {
    const { latest, element, scope } = way(600, 5000, 0)
    const ended = vi.fn()
    latest.travel(ended)
    frames(element, () => false, 3)
    scope.stop()
    const there = element.scrollTop
    frames(element, () => false, 60)
    expect({ moved: element.scrollTop !== there, ended: ended.mock.calls.length }).toEqual({ moved: false, ended: 0 })
  })
})
