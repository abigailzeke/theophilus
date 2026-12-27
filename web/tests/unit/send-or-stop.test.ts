// The one control at the end of the message box's row, Send or Stop, as jsdom
// sees it, on a clock held by fake timers: its two names and its states, one
// button throughout; what a press on it says in each, and that one by a pointer
// takes no focus; that it takes none within
// 400 ms of a change, by a pointer or by a key pressed anew, and one from then
// on; and that a key which is held down presses it once, whatever it changes into
// under the focus. e2e/stop.mjs drives it in a browser.

import { h, nextTick, reactive } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import SendOrStop from '../../src/components/SendOrStop.vue'
import { mount } from './kit-mount'

let made: Awaited<ReturnType<typeof mount>> | null = null
beforeEach(() => void vi.useFakeTimers({ toFake: ['performance'] }))
afterEach(() => {
  made?.unmount()
  made = null
  vi.useRealTimers()
})

type State = { canSend: boolean; replying: boolean; stopping: boolean }
const SEND: State = { canSend: true, replying: false, stopping: false }
const STOP: State = { canSend: false, replying: true, stopping: false }

// The control in a form, as the box has it, and what the form, the box round it
// and the box's Stop hear.
async function control(given: State) {
  const state = reactive({ ...given })
  const said: string[] = []
  made = await mount(() =>
    h('form', { onSubmit: (event: Event) => (event.preventDefault(), said.push('send')) }, h('div', { onClick: () => said.push('box') }, h(SendOrStop, { ...state, onStop: () => said.push('stop') }))),
  )
  const button = made.root.querySelector('button')!
  const event = (Kind: typeof MouseEvent | typeof KeyboardEvent, type: string, more: object) => {
    const given = new Kind(type, { bubbles: true, cancelable: true, ...more })
    Object.defineProperty(given, 'timeStamp', { value: performance.now() })
    return button.dispatchEvent(given)
  }
  // What a press says to whoever hears of it.
  const hears = async (press: () => void) => {
    said.length = 0
    press()
    await nextTick()
    return [...said]
  }
  return {
    button,
    change: async (to: State) => {
      Object.assign(state, to)
      await nextTick()
    },
    pointer: () =>
      hears(() => {
        event(MouseEvent, 'pointerdown', {})
        event(MouseEvent, 'mousedown', { detail: 1 })
        event(MouseEvent, 'click', { detail: 1 })
      }),
    // Whether the first half of a pointer's press, or a finger's, would do what a
    // browser has it do by itself, which is to give the focus to what is pressed.
    takesFocus: () => event(MouseEvent, 'mousedown', { detail: 1 }),
    // Enter presses as it goes down, and the space bar as it comes up, each by a
    // click that counts no press, unless the key was refused.
    enter: (more: KeyboardEventInit = {}) => hears(() => event(KeyboardEvent, 'keydown', { key: 'Enter', ...more }) && event(MouseEvent, 'click', { detail: 0 })),
    space: { down: () => event(KeyboardEvent, 'keydown', { key: ' ' }), up: () => hears(() => event(MouseEvent, 'click', { detail: 0 })) },
    tab: () => event(KeyboardEvent, 'keydown', { key: 'Tab' }),
    says: () => ({
      name: button.textContent!.trim(),
      title: button.title,
      type: button.type,
      state: button.dataset.state,
      held: button.getAttribute('aria-disabled'),
      busy: button.getAttribute('aria-busy'),
      ring: button.querySelectorAll('[data-slot=spinner]').length,
      disabled: button.hasAttribute('disabled'),
    }),
  }
}

describe('the control at the end of the row', () => {
  it('is one button, named Send or Stop reply, held by aria-disabled where there is nothing to send and while a reply is being stopped, with a ring then', async () => {
    const { button, change, says } = await control({ ...SEND, canSend: false })
    const seen = [says()]
    for (const to of [SEND, STOP, { ...STOP, stopping: true }, SEND]) {
      await change(to)
      seen.push(says())
    }
    const send = { name: 'Send', title: 'Send', type: 'submit', state: 'send', held: null, busy: null, ring: 0, disabled: false }
    const stop = { ...send, name: 'Stop reply', title: 'Stop reply', type: 'button', state: 'stop' }
    expect(seen).toEqual([{ ...send, held: 'true' }, send, stop, { ...stop, state: 'stopping', held: 'true', busy: 'true', ring: 1 }, send])
    expect(made!.root.querySelector('button')).toBe(button)
  })

  it('keeps the focus through every change', async () => {
    const { button, change } = await control(SEND)
    button.focus()
    const kept = []
    for (const to of [STOP, { ...STOP, stopping: true }, { ...SEND, canSend: false }, SEND]) {
      await change(to)
      kept.push(document.activeElement === button)
    }
    expect(kept).toEqual([true, true, true, true])
  })

  it('takes no focus from where it is by a press of a pointer or a finger, in any of its states', async () => {
    for (const given of [SEND, STOP, { ...SEND, canSend: false }, { ...STOP, stopping: true }]) {
      const { takesFocus } = await control(given)
      expect([given, takesFocus()]).toEqual([given, false])
      made!.unmount()
    }
  })

  it('sends by the form as Send, says stop as Stop, by a pointer and by a key, and held says nothing to anybody', async () => {
    const heard = []
    for (const [given, says] of [[SEND, 'send'], [STOP, 'stop'], [{ ...SEND, canSend: false }, null], [{ ...STOP, stopping: true }, null]] as const) {
      const { pointer, enter, space } = await control(given)
      heard.push([await pointer(), await enter(), space.down() ? await space.up() : []])
      expect(heard.at(-1)!.map((each) => each.filter((who) => who !== 'box'))).toEqual(says === null ? [[], [], []] : [[says], [says], [says]])
      made!.unmount()
    }
    // One that is held keeps the press from the box too.
    expect(heard.slice(2).flat(2)).toEqual([])
  })
})

describe('the first moments after a change', () => {
  it.each([
    ['Send into Stop', SEND, STOP, 'stop'],
    ['Stop into Send', STOP, SEND, 'send'],
    ['Stop, held, into Send', { ...STOP, stopping: true }, SEND, 'send'],
  ])('take no press, by a pointer or by a key pressed anew, for 400 ms, and then one: %s', async (_name, before, after, says) => {
    for (const by of ['pointer', 'enter', 'space'] as const) {
      const it = await control(before)
      const press = by === 'space' ? async () => (it.space.down() ? it.space.up() : []) : it[by]
      await it.change(after)
      const early = [await press()]
      vi.advanceTimersByTime(399)
      early.push(await press())
      vi.advanceTimersByTime(1)
      expect([by, early.flat(), (await press()).filter((who) => who !== 'box')]).toEqual([by, [], [says]])
      made!.unmount()
    }
  })

  it('begin as it changes, and not as Stop is held or let go', async () => {
    const { change, pointer, tab } = await control(STOP)
    // Nothing has changed yet, and Stop is there to be pressed.
    expect((await pointer())[0]).toBe('stop')
    await change({ ...STOP, stopping: true })
    await change(STOP)
    expect((await pointer())[0]).toBe('stop')
    await change(SEND)
    // Any other key does what it did.
    expect(tab()).toBe(true)
  })

  it('take no key that was down already as it changed, however long that stays down', async () => {
    const { change, enter, space } = await control(SEND)
    const first = await enter()
    await change(STOP)
    const repeats = []
    for (const after of [30, 370, 1000, 5000]) {
      vi.advanceTimersByTime(after)
      repeats.push(...(await enter({ repeat: true })))
    }
    const later = await enter()
    // The space bar, which presses as it comes up.
    await change(SEND)
    vi.advanceTimersByTime(1000)
    space.down()
    await change(STOP)
    vi.advanceTimersByTime(1000)
    const up = await space.up()
    expect([first, repeats, later, up]).toEqual([['box', 'send'], [], ['stop', 'box'], []])
  })
})
