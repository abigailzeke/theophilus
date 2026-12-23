// The kit's Dialog, as jsdom sees it, which has no modal dialog of its own:
// a stand-in for the browser's showModal and close counts them. It opens as
// the browser's modal dialog as `open` becomes true, and where it is true
// from the start, named by its title, which takes the focus, and holds
// what it is given only while it is open; it closes by its close control,
// by the browser, as on Escape, and as `open` becomes false, and says so;
// and a file field's own `cancel`, which rises through it, closes nothing.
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

async function dialog(first = false) {
  const open = ref(first)
  const said: boolean[] = []
  made = await mount(() =>
    h(
      Dialog,
      {
        open: open.value,
        'onUpdate:open': (now: boolean) => {
          said.push(now)
          open.value = now
        },
      },
      () => [h(DialogHeader, () => h(DialogClose, { label: 'Close' })), h(DialogBody, () => [h(DialogTitle, () => 'A title'), h('input', { type: 'file' })])],
    ),
  )
  return { open, said, element: made.root.querySelector('dialog') as HTMLDialogElement }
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

  it('stays open as a file field inside it says its picker was dismissed', async () => {
    const { open, said, element } = await dialog(true)
    element.querySelector('input')!.dispatchEvent(new Event('cancel', { bubbles: true }))
    await settle()
    expect([element.open, open.value, said]).toEqual([true, true, []])
  })
})
