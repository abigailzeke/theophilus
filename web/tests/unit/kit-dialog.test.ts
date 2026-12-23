// The kit's Dialog, as jsdom sees it, which has no modal dialog of its own:
// a stand-in for the browser's showModal and close counts them. It opens as
// the browser's modal dialog as `open` becomes true, and where it is true
// from the start, named by its title, which takes the focus, and holds
// what it is given only while it is open; it closes by its close control,
// by the browser, as on Escape, and as `open` becomes false, and says so;
// and a file field's own `cancel`, which rises through it, closes nothing.
// With scrimCloses, a press that begins and ends on the scrim closes it,
// and no other; without, none does. Held, its close control is held, and
// neither that nor the scrim nor Escape closes it; and where the browser
// closes it all the same, it opens again, but not where its caller does.
// What only a browser does, the focus held and given back, the page behind
// it inert, and how it looks, is e2e/kit.mjs's to hold.

import { h, nextTick, ref } from 'vue'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { Dialog, DialogBody, DialogClose, DialogHeader, DialogTitle } from '../../src/components/ui/dialog'
import { mount, settle } from './kit-mount'

const kept = { showModal: HTMLDialogElement.prototype.showModal, close: HTMLDialogElement.prototype.close }
const calls = { opened: 0, closed: 0 }
beforeEach(() => {
  calls.opened = 0
  calls.closed = 0
  HTMLDialogElement.prototype.showModal = function (this: HTMLDialogElement) {
    calls.opened += 1
    this.setAttribute('open', '')
  }
  HTMLDialogElement.prototype.close = function (this: HTMLDialogElement) {
    if (!this.open) return
    calls.closed += 1
    this.removeAttribute('open')
    setTimeout(() => this.dispatchEvent(new Event('close')))
  }
})

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
  HTMLDialogElement.prototype.showModal = kept.showModal
  HTMLDialogElement.prototype.close = kept.close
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
  // A press: down on one element at a place, and its click on another, as
  // the browser gives one that ends elsewhere to what holds both.
  const press = async (from: [Element, number], to: [Element, number] = from) => {
    from[0].dispatchEvent(new MouseEvent('pointerdown', { bubbles: true, clientX: from[1], clientY: from[1] }))
    to[0].dispatchEvent(new MouseEvent('click', { bubbles: true, clientX: to[1], clientY: to[1] }))
    await settle()
  }
  return { open, held, said, element, press }
}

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
    const { said, element, press } = await dialog(true, { scrimCloses: true })
    const title = element.querySelector('[data-slot=dialog-title]')!
    // Out of its words onto the scrim; from the scrim into it; on its own
    // box; and its words alone.
    await press([title, 80], [element, 10])
    await press([element, 10], [element, 80])
    await press([element, 80])
    await press([title, 80])
    // A press on the scrim that ended nowhere, then a key's click inside.
    element.dispatchEvent(new MouseEvent('pointerdown', { clientX: 10, clientY: 10 }))
    title.dispatchEvent(new MouseEvent('click', { bubbles: true, clientX: 0, clientY: 0 }))
    await settle()
    expect([element.open, said]).toEqual([true, []])
    await press([element, 10])
    expect([element.open, said]).toEqual([false, [false]])
  })

  it('without it, closes at no press on the scrim', async () => {
    const { said, element, press } = await dialog(true)
    await press([element, 10])
    expect([element.open, said]).toEqual([true, []])
  })

  it('held, holds its close control, and closes neither by it, by the scrim nor by Escape; let go, by each', async () => {
    const { held, said, element, press } = await dialog(true, { scrimCloses: true })
    const control = () => element.querySelector('button') as HTMLButtonElement
    const escape = () => {
      const event = new Event('cancel', { cancelable: true })
      element.dispatchEvent(event)
      return event.defaultPrevented
    }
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
