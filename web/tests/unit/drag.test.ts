// A thing taken in the hand and carried (lib/drag.ts), by the events of a
// finger and of a mouse, on frames and a clock held by fake timers: what
// lifts a thing and what does not, what the page is kept from meanwhile, and
// how it is let go. Where things are on the screen the test says.

import { defineComponent, h, ref } from 'vue'
import { afterEach, beforeEach, describe, expect, it, type MockInstance, vi } from 'vitest'
import { type Point, useDrag } from '../../src/lib/drag'
import { mount } from './kit-mount'

const box = (left: number, top: number, width: number, height: number) => ({ left, top, width, height, right: left + width, bottom: top + height }) as DOMRect

let said: string[]
let come: Point[]
// How high the thing is by itself.
let high: number
let rest: number | null
let byMouse: boolean
let view: HTMLElement
let wall: HTMLElement
let place: HTMLElement
let part: HTMLElement
let unmount: () => void
let putBack: () => void
// Every listener the wall's own element was given.
let listens: MockInstance<HTMLElement['addEventListener']>

beforeEach(async () => {
  Object.assign(Element.prototype, { animate: vi.fn(), setPointerCapture: vi.fn(), releasePointerCapture: vi.fn(), hasPointerCapture: () => true })
  said = []
  come = []
  high = 100
  rest = 500
  byMouse = false
  listens = vi.spyOn(HTMLUListElement.prototype, 'addEventListener')
  const made = await mount(() => h(defineComponent(() => {
    const list = ref<HTMLElement | null>(null)
    ;({ putBack } = useDrag({
      wall: list,
      thingAt: (target) => (place.contains(target) ? { id: 'a', place, part } : null),
      rest: () => rest,
      byMouse: () => byMouse,
      lift: (id) => said.push(`lift ${id}`),
      ownHeight: () => high,
      carry: (by) => come.push(by),
      drop: () => said.push('drop'),
      putBack: () => said.push('put back'),
    }))
    // A view that scrolls beneath a top of 60, and between it and the wall a
    // part that could scroll, and holds no more than it shows.
    return () => h('div', { id: 'view', style: 'overflow-y: auto; scroll-padding-top: 60px' }, h('div', { id: 'inner', style: 'overflow-y: auto' }, h('ul', { ref: list }, h('li', h('div', { id: 'part' }, h('button', 'a'))))))
  })))
  unmount = made.unmount
  view = made.root.querySelector('#view')!
  wall = made.root.querySelector('ul')!
  place = made.root.querySelector('li')!
  part = made.root.querySelector('#part')!
  Object.defineProperties(view, { scrollHeight: { value: 3000 }, clientHeight: { value: 700 } })
  view.getBoundingClientRect = () => box(0, 0, 390, 700)
  wall.getBoundingClientRect = () => box(16, 70 - view.scrollTop, 358, 2000)
  place.getBoundingClientRect = () => box(16, 270 - view.scrollTop, 173, 132)
  vi.useFakeTimers()
})
afterEach(() => {
  unmount()
  vi.useRealTimers()
  vi.restoreAllMocks()
})

const pointer = (type: string, x: number, y: number, more: PointerEventInit = {}) => {
  const event = new PointerEvent(type, { bubbles: true, cancelable: true, pointerId: 1, isPrimary: true, pointerType: 'touch', button: 0, buttons: 1, clientX: x, clientY: y, ...more })
  part.firstElementChild!.dispatchEvent(event)
  return event
}
const byFinger = (x = 60, y = 300) => pointer('pointerdown', x, y)
const aMouse: PointerEventInit = { pointerType: 'mouse' }
const touchMove = (cancelable = true) => {
  const event = new Event('touchmove', { bubbles: true, cancelable })
  part.dispatchEvent(event)
  return event.defaultPrevented
}
const frames = (count: number) => vi.advanceTimersByTimeAsync(count * 16)
const isPressed = () => {
  const pressed = vi.fn()
  document.addEventListener('click', pressed, { once: true })
  part.querySelector('button')!.click()
  document.removeEventListener('click', pressed)
  return pressed.mock.calls.length === 1
}

describe('what lifts a thing', () => {
  it('is a finger that rests as long as is asked, and no sooner', () => {
    byFinger()
    vi.advanceTimersByTime(499)
    const before = [...said]
    vi.advanceTimersByTime(1)
    expect([before, said]).toEqual([[], ['lift a']])
  })

  it('is still that finger when it trembles, and none that moves off, lets go or is taken by the system before', () => {
    const lifts = (moves: () => void) => {
      said = []
      byFinger()
      vi.advanceTimersByTime(300)
      moves()
      vi.advanceTimersByTime(400)
      pointer('pointerup', 60, 300)
      return said.includes('lift a')
    }
    expect([
      lifts(() => pointer('pointermove', 67, 307)),
      lifts(() => pointer('pointermove', 60, 311)),
      lifts(() => pointer('pointerup', 60, 300)),
      lifts(() => pointer('pointercancel', 60, 300)),
      lifts(() => pointer('pointerdown', 200, 300, { pointerId: 2, isPrimary: false })),
    ]).toEqual([true, false, false, false, false])
  })

  it('is no finger where none is asked to rest, and no thing that has gone while it rested', () => {
    rest = null
    byFinger()
    vi.advanceTimersByTime(5000)
    pointer('pointerup', 60, 300)
    rest = 500
    byFinger()
    place.remove()
    vi.advanceTimersByTime(5000)
    wall.append(place)
    expect(said).toEqual([])
  })

  it('is a mouse that pulls it a few points, where a mouse may, its button held', () => {
    const pulls = (points: number, held = 1) => {
      said = []
      pointer('pointerdown', 60, 300, aMouse)
      pointer('pointermove', 60 + points, 300, { ...aMouse, buttons: held })
      pointer('pointermove', 90 + points, 300, { ...aMouse, buttons: held })
      const lifted = said.includes('lift a')
      pointer('pointerup', 60, 300, aMouse)
      return lifted
    }
    const never = pulls(40)
    byMouse = true
    pointer('pointerdown', 60, 300, aMouse)
    vi.advanceTimersByTime(5000)
    pointer('pointermove', 64, 300, aMouse)
    const still = [...said]
    pointer('pointerup', 64, 300, aMouse)
    expect([never, still, pulls(5), pulls(40, 0)]).toEqual([false, [], true, false])
  })
})

describe('what the page is kept from', () => {
  it('is its scrolling, by one listener that is there before any touch and is not passive, once a thing is lifted and not before', async () => {
    const listening = () => listens.mock.calls.filter(([type]) => type === 'touchmove').map(([, , options]) => options)
    const before = listening()
    const free = touchMove()
    byFinger()
    const resting = touchMove()
    vi.advanceTimersByTime(500)
    // One that the browser will not have cancelled is let be.
    const held = [touchMove(), touchMove(false)]
    pointer('pointerup', 60, 300)
    expect({ before, free, resting, held, after: touchMove(), all: listening().length }).toEqual({ before: [{ passive: false }], free: false, resting: false, held: [true, false], after: false, all: 1 })
  })

  it('is the menu of a long press and the browser\'s own drag, while a thing is about to be lifted, or is, and no other', () => {
    const asks = (type: string) => {
      const event = new Event(type, { bubbles: true, cancelable: true })
      part.dispatchEvent(event)
      return event.defaultPrevented
    }
    const free = [asks('contextmenu'), asks('dragstart')]
    byFinger()
    const resting = [asks('contextmenu'), asks('dragstart')]
    vi.advanceTimersByTime(500)
    const held = [asks('contextmenu'), asks('dragstart')]
    pointer('pointerup', 60, 300)
    byMouse = true
    pointer('pointerdown', 60, 300, aMouse)
    const pressed = [asks('contextmenu'), asks('dragstart')]
    pointer('pointerup', 60, 300, aMouse)
    expect({ free, resting, held, pressed }).toEqual({ free: [false, false], resting: [true, true], held: [true, true], pressed: [false, true] })
  })
})

describe('what scrolls', () => {
  const anchor = () => view.style.overflowAnchor
  const held = () => {
    byFinger()
    vi.advanceTimersByTime(500)
    return anchor()
  }

  it('is moved by no browser that would hold still what it shows there, while a thing is held and until the wall is drawn without it, dropped or put back, and then as before', async () => {
    const found = []
    for (const was of ['', 'auto']) {
      view.style.overflowAnchor = was
      for (const ends of [() => pointer('pointerup', 60, 300), () => pointer('pointercancel', 60, 300)]) {
        byFinger()
        vi.advanceTimersByTime(300)
        const resting = anchor()
        vi.advanceTimersByTime(200)
        const lifted = anchor()
        ends()
        const going = anchor()
        await frames(1)
        found.push([resting, lifted, going, anchor()])
      }
    }
    expect(found).toEqual([...Array(2).fill(['', 'none', 'none', '']), ...Array(2).fill(['auto', 'none', 'none', 'auto'])])
  })

  it('is as before too once the wall has left the page with a thing in the hand', () => {
    const lifted = held()
    unmount()
    unmount = () => {}
    expect([lifted, anchor()]).toEqual(['none', ''])
  })
})

describe('a thing that is carried', () => {
  it('grows a little by where it is held, follows the finger, and says how far it has come on the wall, by the page\'s own movement too', async () => {
    byFinger()
    vi.advanceTimersByTime(500)
    // Held at 44 and 30 of a box 173 wide and 100 high by itself.
    const { width, height, scale, transformOrigin } = part.style
    pointer('pointermove', 100, 400)
    await frames(2)
    const carried = come.at(-1)
    const { translate } = part.style
    view.scrollTop = 50
    await frames(1)
    expect({ width, height, scale, transformOrigin, translate }).toEqual({ width: '173px', height: '100px', scale: '1.03', transformOrigin: '44px 30px', translate: '40px 100px' })
    expect([carried, come.at(-1)]).toEqual([{ x: 40, y: 100 }, { x: 40, y: 150 }])
  })

  it('is carried nowhere, and nothing is said of it, until the finger has gone from where it lifted it, however that trembles; and has come nowhere once that is back there, in a place stretched beyond it, made smaller, or held back from the wall\'s edge, or by a mouse as far as that pulled it', async () => {
    const held = async (x: number, y: number) => {
      come.length = 0
      byFinger(x, y)
      vi.advanceTimersByTime(500)
      await frames(2)
      pointer('pointermove', x - 6, y + 8)
      await frames(2)
      const still = come.length
      const { scale } = part.style
      pointer('pointermove', x, y + 11)
      await frames(1)
      const gone = come.length
      pointer('pointermove', x, y)
      await frames(2)
      pointer('pointerup', x, y)
      await frames(1)
      return [still, gone, scale, come.at(-1)]
    }
    const nowhere = { x: 0, y: 0 }
    const stretched = await held(60, 390)
    high = 640
    const smaller = await held(60, 280)
    // As wide as the wall, and held by its far end, where it would grow more
    // than 8 points past the near one.
    high = 100
    place.getBoundingClientRect = () => box(16, 270, 358, 132)
    expect([stretched, smaller, await held(370, 300)]).toEqual([[0, 1, '1.03', nowhere], [0, 1, '0.6', nowhere], [0, 1, '1.03', nowhere]])
    byMouse = true
    come.length = 0
    pointer('pointerdown', 60, 300, aMouse)
    pointer('pointermove', 60, 305, aMouse)
    await frames(2)
    const still = come.length
    for (const y of [330, 305]) {
      pointer('pointermove', 60, y, aMouse)
      await frames(2)
    }
    expect([still, come.at(-1)]).toEqual([0, { x: 0, y: 5 }])
  })

  it.each([['right', 1], ['left', -1]])('is carried by a finger that has gone more than ten points to the %s alone, and none up or down', async (_side, way) => {
    byFinger()
    vi.advanceTimersByTime(500)
    pointer('pointermove', 60 + way * 10, 300)
    await frames(2)
    const still = come.length
    pointer('pointermove', 60 + way * 11, 300)
    await frames(1)
    expect([still, come.length]).toEqual([0, 1])
  })

  it('is carried once the finger has gone from where it lifted it, however far from there it came down', async () => {
    byFinger()
    vi.advanceTimersByTime(300)
    pointer('pointermove', 60, 308)
    vi.advanceTimersByTime(200)
    pointer('pointermove', 60, 313)
    await frames(2)
    const still = [...said, come.length]
    pointer('pointermove', 60, 319)
    await frames(1)
    expect([still, come.length]).toEqual([['lift a', 0], 1])
  })

  it('stays on the wall, a little past its edge at the most', async () => {
    byFinger()
    vi.advanceTimersByTime(500)
    pointer('pointermove', -400, 400)
    await frames(2)
    // Its left edge, grown from the finger, 8 points off the wall's.
    const left = 16 + parseFloat(part.style.translate) + 44 - 44 * 1.03
    expect(Math.round(left * 100) / 100).toBe(8)
  })

  it('moves what scrolls near its foot and just below the top it passes under, the faster the nearer, and nowhere between', async () => {
    byFinger()
    vi.advanceTimersByTime(500)
    const moved = async (y: number) => {
      view.scrollTop = 1000
      pointer('pointermove', 60, y)
      await frames(10)
      return Math.round(view.scrollTop - 1000)
    }
    const [between, atTop, nearTop, underTop, nearFoot, atFoot] = [await moved(400), await moved(133), await moved(96), await moved(20), await moved(664), await moved(699)]
    expect({ between, atTop }).toEqual({ between: 0, atTop: 0 })
    expect([nearTop < -40, underTop < nearTop * 1.8, nearFoot > 40, atFoot > nearFoot * 1.8]).toEqual([true, true, true, true])
    expect((view.querySelector('#inner') as HTMLElement).scrollTop).toBe(0)
  })

  it.each([['its foot', 690, 1], ['its head', 70, -1]])('moves nothing that scrolls where it is lifted by %s, by a finger that then holds still or trembles, or by a mouse, and does once that has gone from there, though it comes back', async (_where, y, down) => {
    const top = async (count: number) => {
      await frames(count)
      return Math.round(view.scrollTop - 1000)
    }
    const found = []
    for (const more of [{}, aMouse]) {
      byMouse = more === aMouse
      view.scrollTop = 1000
      pointer('pointerdown', 60, y, more)
      if (byMouse) pointer('pointermove', 65, y, more)
      else vi.advanceTimersByTime(500)
      const still = [await top(60)]
      pointer('pointermove', 66, y - down * 6, more)
      still.push(await top(60))
      pointer('pointermove', 60, y - down * 200, more)
      still.push(await top(10))
      pointer('pointermove', 60, y, more)
      found.push([said.at(-1), still, await top(10) * down > 40])
      pointer('pointerup', 60, y, more)
      await frames(1)
    }
    expect(found).toEqual(Array(2).fill(['lift a', [0, 0, 0], true]))
  })
})

describe('a finger that goes', () => {
  // What the thing holds stops every event of a kind.
  const stops = (type: string) => part.querySelector('button')!.addEventListener(type, (event) => event.stopPropagation())

  it.each([['pointerup', 'drop'], ['pointercancel', 'put back']])('lifts nothing and holds nothing, though what stands on the wall stops its %s', (type, ends) => {
    stops(type)
    byFinger()
    pointer(type, 60, 300)
    vi.advanceTimersByTime(5000)
    const sooner = [...said]
    byFinger()
    vi.advanceTimersByTime(500)
    pointer(type, 60, 300)
    expect([sooner, said]).toEqual([[], ['lift a', ends]])
  })
})

describe('how it is let go', () => {
  it('glides to its place over the others, as high as the place stood while it was held', async () => {
    place.style.zIndex = '3'
    byFinger()
    vi.advanceTimersByTime(500)
    await frames(2)
    // As the wall draws its place once it is held no more.
    pointer('pointerup', 60, 300)
    place.style.zIndex = ''
    await frames(1)
    expect(vi.mocked(part.animate).mock.calls.map(([frames]) => (frames as Keyframe[]).map(({ zIndex }) => zIndex))).toEqual([['3', '3']])
  })

  it('is dropped by its own finger alone, with none of what it was drawn by left, and no press made of it', async () => {
    byFinger()
    vi.advanceTimersByTime(500)
    await frames(2)
    pointer('pointerup', 200, 300, { pointerId: 2, isPrimary: false })
    const other = [...said]
    pointer('pointerup', 60, 300)
    const pressed = isPressed()
    await frames(1)
    const later = (vi.advanceTimersByTime(100), isPressed())
    expect({ other, said, pressed, later, style: part.getAttribute('style') }).toEqual({ other: ['lift a'], said: ['lift a', 'drop'], pressed: false, later: true, style: '' })
  })

  it('is put back by Escape, which nothing else hears, and what still holds it then drops and presses nothing', () => {
    const heard = vi.fn()
    window.addEventListener('keydown', heard)
    const escape = () => part.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
    escape()
    byFinger()
    vi.advanceTimersByTime(500)
    escape()
    window.removeEventListener('keydown', heard)
    vi.advanceTimersByTime(1000)
    pointer('pointerup', 60, 300)
    expect({ said, heard: heard.mock.calls.length, pressed: isPressed() }).toEqual({ said: ['lift a', 'put back'], heard: 1, pressed: false })
  })

  it('is put back by a gesture the system takes, and by whoever holds the wall, once', () => {
    byFinger()
    vi.advanceTimersByTime(500)
    pointer('pointercancel', 60, 300)
    byFinger()
    vi.advanceTimersByTime(500)
    putBack()
    putBack()
    pointer('pointerup', 60, 300)
    expect(said).toEqual(['lift a', 'put back', 'lift a', 'put back'])
  })

  it('is carried no more once the wall has left the page', async () => {
    byFinger()
    vi.advanceTimersByTime(500)
    pointer('pointermove', 60, 340)
    await frames(2)
    unmount()
    const before = come.length
    await frames(5)
    expect([before > 0, come.length - before]).toEqual([true, 0])
    unmount = () => {}
  })
})
