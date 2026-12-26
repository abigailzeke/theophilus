// The kit's Dialog, as jsdom sees it, which has no modal dialog of its own:
// a stand-in for the browser's (modal-dialogs.ts) counts how often one opens
// and closes. It opens as the browser's modal dialog as `open` becomes true,
// and where it is true from the start, named by its title, which takes the
// focus, and holds what it is given only while it is open; it closes by its
// close control, by the browser, as on Escape, and as `open` becomes false,
// and says so; and a file field's own `cancel`, which rises through it,
// closes nothing. With scrimCloses, a press that begins and ends on the scrim
// closes it, and no other; without, none does. A press that begins within 400
// ms of its being shown, by a clock held by fake timers, is none, wherever in
// it that falls, and does nothing by itself, by which it would move the focus
// or select a word; and a key is not held back by it. Held, its close
// control is held, and neither that nor the scrim nor Escape closes it; and
// where the browser closes it all the same, it opens again, but not where its
// caller does. Its body has the height of what it holds, by its class, since
// jsdom lays nothing out.
// What only a browser does, the focus held and given back, the page behind
// it inert, and how it looks, is e2e/kit.mjs's to hold.

import { h, nextTick, ref } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { Dialog, DialogBody, DialogClose, DialogHeader, DialogTitle } from '../../src/components/ui/dialog'
import { classes, mount, pastTheMountingMillisecond, settle } from './kit-mount'
import { modalDialogs } from './modal-dialogs'

let calls: ReturnType<typeof modalDialogs>
beforeEach(() => {
  vi.useFakeTimers({ toFake: ['performance'] })
  calls = modalDialogs()
})

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
  vi.useRealTimers()
  calls.end()
})

async function dialog(first = false, options: { scrimCloses?: boolean } = {}) {
  const open = ref(first)
  const held = ref(false)
  const said: boolean[] = []
  made = await mount(() =>
    h(
      Dialog,
      {
        open: open.value,
        held: held.value,
        ...options,
        'onUpdate:open': (now: boolean) => {
          said.push(now)
          open.value = now
        },
      },
      () => [h(DialogHeader, () => h(DialogClose, { label: 'Close' })), h(DialogBody, () => [h(DialogTitle, () => 'A title'), h('input', { type: 'file' })])],
    ),
  )
  const element = made.root.querySelector('dialog') as HTMLDialogElement
  // jsdom lays nothing out: the dialog is given a box, 100 by 100 at 50.
  element.getBoundingClientRect = () => ({ left: 50, top: 50, right: 150, bottom: 150, width: 100, height: 100, x: 50, y: 50, toJSON: () => ({}) })
  // An event of the mouse's on an element at a place, stamped by the page's
  // clock, as a browser stamps it and jsdom does not, and which counts so many
  // presses, as a browser counts those of a click: whether what it does by
  // itself was refused.
  const send = (type: string, [on, at]: [Element, number], stamp = performance.now(), presses = type === 'click' ? 1 : 0) => {
    const event = new MouseEvent(type, { bubbles: true, cancelable: true, detail: presses, clientX: at, clientY: at })
    Object.defineProperty(event, 'timeStamp', { value: stamp })
    on.dispatchEvent(event)
    return event.defaultPrevented
  }
  // The first half of a press: whether what its mousedown does by itself, which
  // is to move the focus and to begin a selection, was refused.
  const down = (at: [Element, number], began?: number) => {
    send('pointerdown', at, began)
    return send('mousedown', at)
  }
  // A press: down on one element at a place, and its click on another, as
  // the browser gives one that ends elsewhere to what holds both.
  const press = async (from: [Element, number], to: [Element, number] = from, began?: number) => {
    const isRefused = down(from, began)
    send('click', to)
    await settle()
    return isRefused
  }
  // A key on a control, whose click a browser stamps as any other and counts as
  // no press.
  const key = async (on: Element) => {
    send('click', [on, 80], performance.now(), 0)
    await settle()
  }
  // Escape, as the browser asks first: whether it was refused.
  const escape = () => {
    const event = new Event('cancel', { cancelable: true })
    element.dispatchEvent(event)
    return event.defaultPrevented
  }
  return { open, held, said, element, send, down, press, key, escape }
}

// Past the time after it is shown in which a press on the scrim closes
// nothing.
const PAST = 1000

describe('the kit’s dialog', () => {
  it('opens as the browser’s modal dialog, named by its title, which has the focus, and holds nothing until then', async () => {
    const { open, element } = await dialog()
    const before = [element.open, element.childElementCount]
    open.value = true
    await nextTick()
    const title = element.querySelector('[data-slot=dialog-title]')
    expect({ before, open: element.open, named: element.getAttribute('aria-labelledby') === title?.id && title?.textContent, focused: document.activeElement === title, opened: calls.opened }).toEqual({
      before: [false, 0],
      open: true,
      named: 'A title',
      focused: true,
      opened: 1,
    })
  })

  // From a basis of 0% WebKit gives it no height, and Chrome its own, so that
  // no drive sees it.
  it('has a body whose height begins as that of what it holds, and never as nothing', async () => {
    const { element } = await dialog(true)
    expect(classes(element.querySelector('[data-slot=dialog-body]')).filter((each) => /(^|:)(flex-(\d|\[|auto|initial|none)|basis-)/.test(each))).toEqual(['flex-auto'])
  })

  it('is open from the start where it is given open', async () => {
    const { element } = await dialog(true)
    expect([element.open, calls.opened]).toEqual([true, 1])
  })

  it('closes by its close control, named by its caller, says so once, and holds nothing after', async () => {
    const { open, said, element } = await dialog(true)
    const control = element.querySelector('button') as HTMLButtonElement
    expect([control.getAttribute('aria-label'), control.type]).toEqual(['Close', 'button'])
    control.click()
    await settle()
    expect({ open: element.open, said, given: open.value, held: element.childElementCount, closed: calls.closed }).toEqual({ open: false, said: [false], given: false, held: 0, closed: 1 })
  })

  it('says so where the browser closes it, as on Escape, and opens again after', async () => {
    const { open, said, element } = await dialog(true)
    element.close()
    await settle()
    expect([said, open.value]).toEqual([[false], false])
    open.value = true
    await nextTick()
    expect([element.open, calls.opened]).toEqual([true, 2])
  })

  it('closes as its caller closes it', async () => {
    const { open, element } = await dialog(true)
    open.value = false
    await settle()
    expect([element.open, calls.closed]).toEqual([false, 1])
  })

  it('with scrimCloses, closes at a press that begins and ends on the scrim, and at no other', async () => {
    const { said, element, down, press } = await dialog(true, { scrimCloses: true })
    vi.advanceTimersByTime(PAST)
    const title = element.querySelector('[data-slot=dialog-title]')!
    // Out of its words onto the scrim; from the scrim into it; on its own
    // box; and its words alone.
    await press([title, 80], [element, 10])
    await press([element, 10], [element, 80])
    await press([element, 80])
    await press([title, 80])
    // A press on the scrim that ended nowhere, then a key's click inside.
    down([element, 10])
    title.dispatchEvent(new MouseEvent('click', { bubbles: true, clientX: 0, clientY: 0 }))
    await settle()
    expect([element.open, said]).toEqual([true, []])
    await press([element, 10])
    expect([element.open, said]).toEqual([false, [false]])
  })

  it('with scrimCloses, stays open at a press on the scrim that begins within 400 ms of its being shown, however late it ends or the page comes to it, and closes at one that begins then, each time it opens; its close control and Escape close it at once', async () => {
    const { open, said, element, press, escape } = await dialog(false, { scrimCloses: true })
    for (let time = 1; time <= 2; time += 1) {
      vi.advanceTimersByTime(PAST)
      open.value = true
      await nextTick()
      await press([element, 10])
      vi.advanceTimersByTime(399)
      await press([element, 10])
      const inside = performance.now()
      vi.advanceTimersByTime(1)
      await press([element, 10], [element, 10], inside)
      expect([element.open, said.length]).toEqual([true, time - 1])
      await press([element, 10])
      expect([element.open, said.length]).toEqual([false, time])
    }
    open.value = true
    await nextTick()
    await pastTheMountingMillisecond()
    expect(escape()).toBe(false)
    ;(element.querySelector('button') as HTMLButtonElement).click()
    await settle()
    expect([element.open, said.length]).toEqual([false, 3])
  })

  it('takes no press that begins within 400 ms of its being shown, on anything in it, however late that ends or the page comes to it, nor the end of one that began before, and lets none move the focus or select a word; and takes one that begins then, each time it opens', async () => {
    const { open, element, send, down, press } = await dialog()
    const [heard, begun] = [vi.fn(), vi.fn()]
    for (let time = 1; time <= 2; time += 1) {
      vi.advanceTimersByTime(PAST)
      open.value = true
      await nextTick()
      const field = element.querySelector('input')!
      field.addEventListener('click', heard)
      field.addEventListener('pointerdown', begun)
      field.addEventListener('mousedown', begun)
      // The end of a press that began on what was there before, which does
      // nothing by itself either, as one on a link would.
      expect([send('mousedown', [field, 80]), send('click', [field, 80])]).toEqual([true, true])
      const refused = [await press([field, 80])]
      // One that ended nowhere, as one that scrolls does.
      refused.push(down([field, 80]))
      vi.advanceTimersByTime(399)
      refused.push(await press([field, 80]))
      const inside = performance.now()
      vi.advanceTimersByTime(1)
      refused.push(await press([field, 80], [field, 80], inside))
      expect([refused, heard.mock.calls.length, begun.mock.calls.length]).toEqual([[true, true, true, true], time - 1, 2 * (time - 1)])
      expect([await press([field, 80]), heard.mock.calls.length, begun.mock.calls.length]).toEqual([false, time, 2 * time])
      open.value = false
      await nextTick()
      await settle()
    }
  })

  // As a finger's may be, which was down before it was shown.
  it('with scrimCloses, stays open at a click on the scrim whose press did not begin in it, after one there that it did not take', async () => {
    const { said, element, send, press } = await dialog(true, { scrimCloses: true })
    await press([element, 10])
    vi.advanceTimersByTime(PAST)
    send('click', [element, 10])
    await settle()
    expect([element.open, said]).toEqual([true, []])
  })

  it('holds back no key within that time, after a press that it did not take too', async () => {
    const { said, element, press, key } = await dialog(true)
    const control = element.querySelector('button')!
    await press([control, 80])
    expect([element.open, said]).toEqual([true, []])
    await key(control)
    expect([element.open, said]).toEqual([false, [false]])
  })

  it('without it, closes at no press on the scrim', async () => {
    const { said, element, press } = await dialog(true)
    vi.advanceTimersByTime(PAST)
    await press([element, 10])
    expect([element.open, said]).toEqual([true, []])
  })

  it('held, holds its close control, and closes neither by it, by the scrim nor by Escape; let go, by each', async () => {
    const { held, said, element, press, escape } = await dialog(true, { scrimCloses: true })
    vi.advanceTimersByTime(PAST)
    const control = () => element.querySelector('button') as HTMLButtonElement
    const loose = [control().getAttribute('aria-disabled'), element.getAttribute('closedby'), escape()]
    held.value = true
    await nextTick()
    const tight = [control().getAttribute('aria-disabled'), element.getAttribute('closedby'), escape()]
    control().click()
    await press([element, 10])
    expect({ loose, tight, open: element.open, said, closed: calls.closed }).toEqual({ loose: [null, null, false], tight: ['true', 'none', true], open: true, said: [], closed: 0 })
    held.value = false
    await nextTick()
    control().click()
    await settle()
    expect([element.open, said]).toEqual([false, [false]])
  })

  it('held, opens again where the browser closes it all the same, and stays closed where its caller closes it', async () => {
    const { open, held, said, element } = await dialog(true)
    held.value = true
    await nextTick()
    element.close()
    await settle()
    expect([element.open, open.value, said, calls.opened]).toEqual([true, true, [], 2])
    open.value = false
    await settle()
    expect([element.open, calls.opened]).toEqual([false, 2])
  })

  it('stays open as a file field inside it says its picker was dismissed', async () => {
    const { open, said, element } = await dialog(true)
    element.querySelector('input')!.dispatchEvent(new Event('cancel', { bubbles: true }))
    await settle()
    expect([element.open, open.value, said]).toEqual([true, true, []])
  })
})
