// A control the keyboard's Tab brings into a view, kept clear of the top
// (lib/clear-of-edges.ts): the scroll it asks for, and when it asks for one.
// jsdom lays nothing out, so the frame's boxes are the test's own: a top
// whose lower edge is at 61, a view reaching up beneath it from 0, or the
// permission request's dialog over the App, and a control whose box begins
// where the test puts it.

import { effectScope, ref } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { clearOfTop, useTabClearOfTop } from '../../src/lib/clear-of-edges'

const box = (top: number, height = 40) => ({ top, bottom: top + height, left: 0, right: 390, width: 390, height, x: 0, y: top, toJSON: () => ({}) }) as DOMRect

function frame(controlTop: number, viewTop = 0, part: 'main' | 'dialog' = 'main') {
  const shell = document.createElement('div')
  const header = document.createElement('header')
  const view = document.createElement(part)
  const control = document.createElement('button')
  view.append(control)
  shell.append(header, view)
  document.body.append(shell)
  let place = 500
  Object.defineProperty(view, 'scrollTop', { get: () => place, set: (value: number) => (place = value) })
  header.getBoundingClientRect = () => box(0, 61)
  view.getBoundingClientRect = () => box(viewTop, 700)
  control.getBoundingClientRect = () => box(controlTop)
  const scope = effectScope()
  scope.run(() => useTabClearOfTop(ref(shell), ref(header)))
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

describe('the scroll a control under the top asks for', () => {
  it('is up by as much as its box begins above the top’s lower edge, and none from half a point above it on', () => {
    expect([20, 60, 60.6, 61, 100].map((top) => clearOfTop(top, 61))).toEqual([-41, -1, 0, 0, 0])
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

  it('leaves alone a focus with no Tab before it, a Tab already let go, a control already clear, a part that does not pass under the top, and a control the focus has left before the frame comes', () => {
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
    const foot = frame(20, 700)
    press('keydown', 'Tab')
    foot.control.focus()
    vi.advanceTimersToNextFrame()
    const outside = foot.place()
    foot.stop()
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

  it('leaves alone a control of the permission request, whose dialog over the App reaches above the top’s lower edge', () => {
    const request = frame(20, 16, 'dialog')
    press('keydown', 'Tab', true)
    request.control.focus()
    vi.advanceTimersToNextFrame()
    const place = request.place()
    request.stop()
    expect(place).toBe(500)
  })
})
