// A control the keyboard's Tab brings into a view, kept clear of the App's top
// and of its foot (lib/clear-of-edges.ts): the scroll it asks for, and when it
// asks for one. jsdom lays nothing out, so the frame's boxes are the test's own:
// a top whose lower edge is at 61, a foot whose upper one is at 700, a view
// reaching beneath both, or the permission request's dialog over the App, and a
// control whose box begins where the test puts it.

import { effectScope, ref } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { clearOfEdges, useTabClearOfEdges } from '../../src/lib/clear-of-edges'

const box = (top: number, height = 40) => ({ top, bottom: top + height, left: 0, right: 390, width: 390, height, x: 0, y: top, toJSON: () => ({}) }) as DOMRect

// `within` is the frame's part that holds the control, which a dialog and the
// foot are too; `view` is where that part stands, from the screen's own edges
// unless it is given.
function frame(controlTop: number, { height = 40, view: [viewTop, viewHeight] = [0, 844], within = 'main' }: { height?: number; view?: readonly [number, number]; within?: 'main' | 'dialog' | 'footer' } = {}) {
  const shell = document.createElement('div')
  const [header, footer] = [document.createElement('header'), document.createElement('footer')]
  const view = within === 'footer' ? footer : document.createElement(within)
  const control = document.createElement('button')
  view.append(control)
  shell.append(header, view, footer)
  document.body.append(shell)
  let place = 500
  Object.defineProperty(view, 'scrollTop', { get: () => place, set: (value: number) => (place = value) })
  view.getBoundingClientRect = () => box(viewTop, viewHeight)
  header.getBoundingClientRect = () => box(0, 61)
  footer.getBoundingClientRect = () => box(700, 144)
  control.getBoundingClientRect = () => box(controlTop, height)
  const scope = effectScope()
  scope.run(() => useTabClearOfEdges(ref(shell), ref(header), ref(footer)))
  return { control, place: () => place, stop: () => scope.stop() }
}

const press = (type: 'keydown' | 'keyup', key: string, shiftKey = false) => document.dispatchEvent(new KeyboardEvent(type, { key, shiftKey, bubbles: true }))

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['requestAnimationFrame', 'cancelAnimationFrame'] })
})
afterEach(() => {
  vi.useRealTimers()
  document.body.innerHTML = ''
})

describe('the scroll a control asks for', () => {
  const by = (top: number, height: number, edges = { top: 61, foot: 700 }) => clearOfEdges({ top, bottom: top + height }, edges)

  it('is up by as much as its box begins above the top’s lower edge, and none from half a point above it on', () => {
    expect([20, 60, 60.6, 61, 100].map((top) => by(top, 40))).toEqual([-41, -1, 0, 0, 0])
  })

  it('is down by as much as its box ends below the foot’s upper edge, and none from half a point below it on', () => {
    expect([740, 661, 660.4, 660, 600].map((top) => by(top, 40))).toEqual([80, 1, 0, 0, 0])
  })

  it('is never so far down that a control taller than the room begins above the top’s lower edge', () => {
    expect([[100, 700], [61, 700], [40, 700]].map(([top, height]) => by(top!, height!))).toEqual([39, 0, -21])
  })
})

describe('a move of the focus into a view', () => {
  it('by Tab, or by Shift and Tab, brings a control that begins under the top down to its lower edge, once the browser has placed it', () => {
    const forward = frame(20)
    press('keydown', 'Tab')
    forward.control.focus()
    const before = forward.place()
    vi.advanceTimersToNextFrame()
    const after = forward.place()
    forward.stop()
    document.body.innerHTML = ''
    const backward = frame(-30)
    press('keydown', 'Tab', true)
    backward.control.focus()
    vi.advanceTimersToNextFrame()
    const back = backward.place()
    backward.stop()
    expect({ before, after, back }).toEqual({ before: 500, after: 459, back: 409 })
  })

  it('leaves alone a focus with no Tab before it, a Tab already let go, a control already clear, a part that passes under neither edge the control is past, and a control the focus has left before the frame comes', () => {
    const untold = frame(20)
    untold.control.focus()
    vi.advanceTimersToNextFrame()
    const none = untold.place()
    untold.stop()
    document.body.innerHTML = ''
    const released = frame(20)
    press('keydown', 'Tab')
    press('keyup', 'Tab')
    released.control.focus()
    vi.advanceTimersToNextFrame()
    const late = released.place()
    released.stop()
    document.body.innerHTML = ''
    const clear = frame(80)
    press('keydown', 'Tab')
    clear.control.focus()
    vi.advanceTimersToNextFrame()
    const below = clear.place()
    clear.stop()
    document.body.innerHTML = ''
    const apart = frame(20, { view: [700, 144] })
    press('keydown', 'Tab')
    apart.control.focus()
    vi.advanceTimersToNextFrame()
    const outside = apart.place()
    apart.stop()
    document.body.innerHTML = ''
    const left = frame(20)
    const other = document.createElement('button')
    document.body.append(other)
    press('keydown', 'Tab')
    left.control.focus()
    other.focus()
    vi.advanceTimersToNextFrame()
    const gone = left.place()
    left.stop()
    expect({ none, late, below, outside, gone }).toEqual({ none: 500, late: 500, below: 500, outside: 500, gone: 500 })
  })

  it('by Tab, brings a control that ends under the foot up to its upper edge, and one taller than the room no further than the top’s lower edge', () => {
    const seen = [[680, 40], [100, 700]].map(([top, height]) => {
      const { control, place, stop } = frame(top!, { height })
      press('keydown', 'Tab')
      control.focus()
      const before = place()
      vi.advanceTimersToNextFrame()
      stop()
      document.body.innerHTML = ''
      return [before, place()]
    })
    expect(seen).toEqual([[500, 520], [500, 539]])
  })

  it('leaves alone a control past the foot’s upper edge in a view that ends there, and one in the foot, as in the message box', () => {
    const seen = ([{ view: [0, 700] }, { within: 'footer' }] as const).map((more) => {
      const { control, place, stop } = frame(680, more)
      press('keydown', 'Tab')
      control.focus()
      vi.advanceTimersToNextFrame()
      stop()
      document.body.innerHTML = ''
      return place()
    })
    expect(seen).toEqual([500, 500])
  })

  it('leaves alone a control of the permission request, whose dialog over the App reaches above the top’s lower edge', () => {
    const request = frame(20, { view: [16, 700], within: 'dialog' })
    press('keydown', 'Tab', true)
    request.control.focus()
    vi.advanceTimersToNextFrame()
    const place = request.place()
    request.stop()
    expect(place).toBe(500)
  })
})
