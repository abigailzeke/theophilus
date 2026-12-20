// The permission request is the browser's own modal dialog,
// opened from the App's root. jsdom has no modal dialog, so each test
// stands in for the browser's showModal and close, and counts them; what
// only a browser does, the dim, the lock on everything behind and the
// focus given back, is driven in Chrome by e2e/modal.mjs.

import { createApp, h, nextTick, shallowRef } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import PermissionDialog from '../../src/components/PermissionDialog.vue'
import type { Answer, PermissionRequest } from '../../src/lib/api'
import { INERT_MS } from '../../src/lib/requests'
import type { Shown } from '../../src/lib/store'
import { W } from '../../src/lib/words'
import { request } from './fake'

function shown(given: PermissionRequest): Shown {
  return { request: given, deadline: 570000, answering: false, sentence: null, offered: given.grants.length > 0, after: null }
}

const FETCH: PermissionRequest = { ...request('r2'), tool: 'WebFetch', input: { url: 'https://fares.example.com/florence', prompt: 'Find the fare.' } }

// The browser's modal dialog, as far as these tests need it: showModal
// opens it, close closes it, and the close event comes as a task of its
// own, after close returns.
const calls = { shown: 0, closed: 0 }
const kept = { showModal: HTMLDialogElement.prototype.showModal, close: HTMLDialogElement.prototype.close }
beforeEach(() => {
  calls.shown = 0
  calls.closed = 0
  HTMLDialogElement.prototype.showModal = function (this: HTMLDialogElement) {
    calls.shown += 1
    this.setAttribute('open', '')
  }
  HTMLDialogElement.prototype.close = function (this: HTMLDialogElement) {
    calls.closed += 1
    this.removeAttribute('open')
    setTimeout(() => this.dispatchEvent(new Event('close')))
  }
})
afterEach(() => {
  HTMLDialogElement.prototype.showModal = kept.showModal
  HTMLDialogElement.prototype.close = kept.close
  document.body.innerHTML = ''
})

function mount(first: Shown | null) {
  const answers: Answer[] = []
  const root = document.createElement('div')
  document.body.append(root)
  const current = shallowRef<Shown | null>(first)
  const app = createApp({
    render: () => h(PermissionDialog, { shown: current.value, more: 0, agent: 'Agent', now: 0, onAnswer: (given: Answer) => answers.push(given) }),
  })
  app.mount(root)
  const dialog = root.querySelector('dialog') as HTMLDialogElement
  return { root, dialog, current, answers, app }
}

const task = () => new Promise((resolve) => setTimeout(resolve))

describe('the permission request’s dialog', () => {
  it('is opened as the browser’s modal dialog while a request waits, and closed when none does', async () => {
    const { dialog, current, app } = mount(null)
    await nextTick()
    expect([calls.shown, dialog.open, dialog.querySelector('[data-testid=permission-request]')]).toEqual([0, false, null])
    current.value = shown(request('r1'))
    await nextTick()
    expect([calls.shown, dialog.open]).toEqual([1, true])
    expect(dialog.querySelector('#request-headline')?.textContent?.replace(/\s+/g, ' ').trim()).toBe('Agent wants to run a shell command.')
    current.value = null
    await nextTick()
    await task()
    expect([calls.closed, calls.shown, dialog.open, dialog.querySelector('[data-testid=permission-request]')]).toEqual([1, 1, false, null])
    app.unmount()
  })

  it('is open from the start when a request already waits', async () => {
    const { dialog, app } = mount(shown(request('r1')))
    await nextTick()
    expect([calls.shown, dialog.open, document.activeElement]).toEqual([1, true, dialog])
    app.unmount()
  })

  it('stays open, one dialog, while requests wait one after another, and shows each in turn', async () => {
    const { dialog, current, app } = mount(shown(request('r1')))
    await nextTick()
    current.value = shown(FETCH)
    await nextTick()
    await task()
    expect([calls.shown, calls.closed, dialog.open]).toEqual([1, 0, true])
    expect(document.querySelectorAll('dialog').length).toBe(1)
    expect(dialog.querySelector('#request-headline')?.textContent?.replace(/\s+/g, ' ').trim()).toBe('Agent wants to fetch a page.')
    app.unmount()
  })

  it('puts the focus on the dialog itself, never on an answer, as each request is shown', async () => {
    const box = document.createElement('textarea')
    document.body.append(box)
    box.focus()
    const { dialog, current, app } = mount(null)
    current.value = shown(request('r1'))
    await nextTick()
    expect(document.activeElement).toBe(dialog)
    // The answer pressed goes with the request it answered, and the next
    // request takes the focus to the dialog again.
    ;(dialog.querySelector('[data-testid=answer-deny]') as HTMLButtonElement).disabled = false
    ;(dialog.querySelector('[data-testid=answer-deny]') as HTMLButtonElement).focus()
    current.value = shown(FETCH)
    await nextTick()
    expect(document.activeElement).toBe(dialog)
    expect(dialog.getAttribute('tabindex')).toBe('-1')
    app.unmount()
  })

  it('gives the focus to the dialog when the answer that has it is disabled again, as when the page is hidden', async () => {
    let visibility: DocumentVisibilityState = 'visible'
    const spy = vi.spyOn(document, 'visibilityState', 'get').mockImplementation(() => visibility)
    vi.useFakeTimers()
    try {
      const { dialog, app } = mount(shown(request('r1')))
      await nextTick()
      vi.advanceTimersByTime(INERT_MS + 20)
      await nextTick()
      const allow = dialog.querySelector('[data-testid=answer-allow]') as HTMLButtonElement
      allow.focus()
      expect([allow.disabled, document.activeElement]).toEqual([false, allow])
      visibility = 'hidden'
      document.dispatchEvent(new Event('visibilitychange'))
      await nextTick()
      expect([allow.disabled, document.activeElement]).toEqual([true, dialog])
      app.unmount()
    } finally {
      vi.useRealTimers()
      spy.mockRestore()
    }
  })

  it('refuses Escape and a press outside it: closedby is none, and a cancel is prevented', async () => {
    const { dialog, app } = mount(shown(request('r1')))
    await nextTick()
    const cancel = new Event('cancel', { cancelable: true })
    dialog.dispatchEvent(cancel)
    expect(dialog.getAttribute('closedby')).toBe('none')
    expect(cancel.defaultPrevented).toBe(true)
    expect([dialog.open, calls.closed]).toEqual([true, 0])
    app.unmount()
  })

  it('opens again at once when a browser closes it while the request waits, with the focus on it', async () => {
    const { dialog, app } = mount(shown(request('r1')))
    await nextTick()
    dialog.blur()
    dialog.removeAttribute('open')
    dialog.dispatchEvent(new Event('close'))
    expect([calls.shown, dialog.open, document.activeElement]).toEqual([2, true, dialog])
    app.unmount()
  })

  it('is an alert dialog, named by the request’s headline and described by the thing it acts on', async () => {
    const { dialog, app } = mount(shown(request('r1')))
    await nextTick()
    const name = document.getElementById(dialog.getAttribute('aria-labelledby') ?? '')
    const description = document.getElementById(dialog.getAttribute('aria-describedby') ?? '')
    expect(dialog.getAttribute('role')).toBe('alertdialog')
    expect(name?.matches('[data-testid=permission-request] h2')).toBe(true)
    expect(description?.matches('[data-testid=permission-request] pre')).toBe(true)
    expect(description?.textContent).toBe('git add . && npm test')
    app.unmount()
  })

  it('says the next request politely where the focus is already on the dialog, and nothing where the focus moves to it', async () => {
    const { dialog, current, app } = mount(shown(request('r1')))
    await nextTick()
    const said = () => dialog.querySelector(':scope > [aria-live="polite"]')?.textContent
    expect(said()).toBe('')
    current.value = shown(FETCH)
    await task()
    expect(said()).toBe(`Agent ${W.request.asks} fetch a page.`)
    dialog.blur()
    current.value = shown(request('r3'))
    await task()
    expect([said(), document.activeElement]).toEqual(['', dialog])
    app.unmount()
  })

  it('gives the focus back to what held it as it opened, where a browser leaves it on the page once it has closed, and leaves it where a browser has put it', async () => {
    const outside = document.createElement('button')
    const elsewhere = document.createElement('button')
    document.body.append(outside, elsewhere)
    // A browser that gives nothing back: the focus falls to the page.
    HTMLDialogElement.prototype.close = function (this: HTMLDialogElement) {
      this.removeAttribute('open')
      ;(document.activeElement as HTMLElement | null)?.blur()
    }
    outside.focus()
    const left = mount(null)
    left.current.value = shown(request('r1'))
    await nextTick()
    const opened = document.activeElement === left.dialog
    left.current.value = null
    await nextTick()
    const back = document.activeElement
    left.app.unmount()
    // A browser that gives it back, here to another element: the App
    // leaves it there.
    HTMLDialogElement.prototype.close = function (this: HTMLDialogElement) {
      this.removeAttribute('open')
      elsewhere.focus()
    }
    outside.focus()
    const put = mount(null)
    put.current.value = shown(request('r2'))
    await nextTick()
    put.current.value = null
    await nextTick()
    const left2 = document.activeElement
    put.app.unmount()
    expect({ opened, back: back === outside, put: left2 === elsewhere }).toEqual({ opened: true, back: true, put: true })
  })
})
