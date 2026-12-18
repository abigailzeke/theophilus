// The permission request's sheet, mounted on its own.

import { createApp, h, nextTick, shallowRef } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import PermissionRequest from '../../src/components/PermissionRequest.vue'
import type { Answer } from '../../src/lib/api'
import { INERT_MS } from '../../src/lib/requests'
import type { Shown } from '../../src/lib/store'
import { request } from './fake'

function shown(id: string): Shown {
  return { request: request(id, [{ tool: 'Bash', family: 'git' }]), deadline: 570000, answering: false, sentence: null, offered: true, after: null }
}

function mount(props: { shown: Shown }) {
  const answers: Answer[] = []
  const root = document.createElement('div')
  document.body.append(root)
  const current = shallowRef(props.shown)
  const app = createApp({
    render: () => h(PermissionRequest, { shown: current.value, more: 0, agent: 'Agent', now: 0, onAnswer: (given: Answer) => answers.push(given) }),
  })
  app.mount(root)
  return { root, answers, app, current }
}

// A frame's time: the 700 ms count from the first frame drawn.
const FRAME = 20

const press = (root: HTMLElement, selector: string) => (root.querySelector(selector) as HTMLButtonElement).click()
// Whether an answer waits, held by aria-disabled: still reached, and its
// press refused.
const waits = (root: HTMLElement, selector: string) => root.querySelector(selector)?.getAttribute('aria-disabled') === 'true'

describe('the answers of a request', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })
  afterEach(() => {
    vi.useRealTimers()
    document.body.innerHTML = ''
  })

  it('are inert, and look it, for the first moments a request is shown', async () => {
    const { root, answers, app } = mount({ shown: shown('r1') })
    await nextTick()
    for (const selector of ['[data-testid=answer-deny]', '[data-testid=answer-allow]', '[data-testid=answer-always]']) {
      expect((root.querySelector(selector) as HTMLButtonElement).disabled).toBe(true)
      press(root, selector)
    }
    vi.advanceTimersByTime(INERT_MS - 1)
    await nextTick()
    press(root, '[data-testid=answer-allow]')
    expect(answers).toEqual([])
    vi.advanceTimersByTime(FRAME)
    await nextTick()
    expect((root.querySelector('[data-testid=answer-allow]') as HTMLButtonElement).disabled).toBe(false)
    press(root, '[data-testid=answer-allow]')
    expect(answers).toEqual(['allow'])
    app.unmount()
  })

  it('are inert again when another request takes its place', async () => {
    const { root, answers, app, current } = mount({ shown: shown('r1') })
    vi.advanceTimersByTime(INERT_MS + FRAME)
    await nextTick()
    expect((root.querySelector('[data-testid=answer-allow]') as HTMLButtonElement).disabled).toBe(false)
    current.value = shown('r2')
    await nextTick()
    expect((root.querySelector('[data-testid=answer-allow]') as HTMLButtonElement).disabled).toBe(true)
    press(root, '[data-testid=answer-allow]')
    expect(answers).toEqual([])
    app.unmount()
  })

  it('wait, but for Deny, described by the line under it, until the end of a thing taller than its box has been in view', async () => {
    // A box of 100 pixels holding 500, with lines of 20 pixels, in a sheet
    // that shows all of the box.
    let scrollTop = 0
    const thing = (element: Element) => element.id === 'request-thing'
    const height = (name: 'scrollHeight' | 'clientHeight', size: number) =>
      vi.spyOn(HTMLElement.prototype, name, 'get').mockImplementation(function (this: HTMLElement) {
        return thing(this) ? size : 0
      })
    const spies = [
      height('scrollHeight', 500),
      height('clientHeight', 100),
      vi.spyOn(HTMLElement.prototype, 'scrollTop', 'get').mockImplementation(function (this: HTMLElement) {
        return thing(this) ? scrollTop : 0
      }),
      vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (this: Element) {
        if (thing(this)) return { top: 100, bottom: 200 } as DOMRect
        if (this.getAttribute('data-testid') === 'request-foot') return { top: 600, bottom: 700 } as DOMRect
        return { top: 0, bottom: 700 } as DOMRect
      }),
      vi.spyOn(window, 'innerHeight', 'get').mockReturnValue(800),
    ]
    try {
      const { root, answers, app } = mount({ shown: shown('r1') })
      await nextTick()
      await nextTick()
      vi.advanceTimersByTime(INERT_MS + FRAME)
      await nextTick()
      expect((root.querySelector('[data-testid=answer-deny]') as HTMLButtonElement).disabled).toBe(false)
      expect(waits(root, '[data-testid=answer-deny]')).toBe(false)
      expect([waits(root, '[data-testid=answer-allow]'), waits(root, '[data-testid=answer-always]')]).toEqual([true, true])
      expect((root.querySelector('[data-testid=answer-allow]') as HTMLButtonElement).disabled).toBe(false)
      // What holds them describes them.
      const described = (selector: string) => document.getElementById(root.querySelector(selector)?.getAttribute('aria-describedby') ?? '')
      expect([described('[data-testid=answer-allow]'), described('[data-testid=answer-always]')]).toEqual([root.querySelector('[data-testid=thing-below]'), root.querySelector('[data-testid=thing-below]')])
      expect(root.querySelector('[data-testid=thing-below]')?.textContent).toBe(
        '20 more lines below. Scroll to the end to enable Allow and Always allow.',
      )
      press(root, '[data-testid=answer-allow]')
      press(root, '[data-testid=answer-always]')
      expect(answers).toEqual([])
      scrollTop = 400
      root.querySelector('#request-thing')?.dispatchEvent(new Event('scroll'))
      await nextTick()
      expect(root.querySelector('[data-testid=thing-below]')).toBeNull()
      scrollTop = 0
      root.querySelector('#request-thing')?.dispatchEvent(new Event('scroll'))
      await nextTick()
      expect(root.querySelector('[data-testid=thing-below]')).toBeNull()
      expect(waits(root, '[data-testid=answer-allow]')).toBe(false)
      expect(root.querySelector('[data-testid=answer-allow]')?.hasAttribute('aria-describedby')).toBe(false)
      press(root, '[data-testid=answer-allow]')
      expect(answers).toEqual(['allow'])
      app.unmount()
    } finally {
      for (const spy of spies) spy.mockRestore()
    }
  })

  it('say first, in a note under the headline, that a command asks to run outside the sandbox', async () => {
    const outside = shown('r1')
    outside.request = { ...outside.request, input: { command: 'make all', dangerouslyDisableSandbox: true } }
    const { root, app } = mount({ shown: outside })
    await nextTick()
    const warning = root.querySelector(':is([data-testid=request-warning], [data-testid=request-sandbox])')
    expect(warning?.textContent).toBe('This command asks to run outside the sandbox.')
    expect(warning?.getAttribute('role')).toBe('note')
    expect(warning?.previousElementSibling?.querySelector('#request-headline')).not.toBeNull()
    app.unmount()
    const inside = mount({ shown: shown('r2') })
    await nextTick()
    expect(inside.root.querySelector('[data-testid=request-sandbox]')).toBeNull()
    inside.app.unmount()
  })

  it('come in the order Deny, Allow, then Always allow, whatever the order on the screen', async () => {
    const { root, app } = mount({ shown: shown('r1') })
    await nextTick()
    expect([...root.querySelectorAll('button')].map((button) => button.textContent?.trim())).toEqual(['Deny', 'Allow', 'Always allow'])
    app.unmount()
  })

  it('are inert for 700 milliseconds from when the page comes into view, for a request that came while it was hidden', async () => {
    let visibility: DocumentVisibilityState = 'hidden'
    const spy = vi.spyOn(document, 'visibilityState', 'get').mockImplementation(() => visibility)
    try {
      const { root, answers, app } = mount({ shown: shown('r1') })
      await nextTick()
      vi.advanceTimersByTime(5000)
      await nextTick()
      expect((root.querySelector('[data-testid=answer-allow]') as HTMLButtonElement).disabled).toBe(true)
      visibility = 'visible'
      document.dispatchEvent(new Event('visibilitychange'))
      vi.advanceTimersByTime(INERT_MS - 1)
      await nextTick()
      press(root, '[data-testid=answer-allow]')
      expect(answers).toEqual([])
      vi.advanceTimersByTime(1 + FRAME)
      await nextTick()
      press(root, '[data-testid=answer-allow]')
      expect(answers).toEqual(['allow'])
      app.unmount()
    } finally {
      spy.mockRestore()
    }
  })

  it('count a pointer’s press only when it began on the answer after they were armed', async () => {
    const { root, answers, app } = mount({ shown: shown('r1') })
    await nextTick()
    const allow = root.querySelector('[data-testid=answer-allow]') as HTMLButtonElement
    const down = () => allow.dispatchEvent(new Event('pointerdown', { bubbles: true }))
    const up = () => allow.dispatchEvent(new MouseEvent('click', { bubbles: true, detail: 1 }))
    // Went down while inert, came up once armed.
    down()
    vi.advanceTimersByTime(INERT_MS + FRAME)
    await nextTick()
    up()
    expect(answers).toEqual([])
    // Came up on it with no press begun on it.
    up()
    expect(answers).toEqual([])
    // Went down and came up on it, armed.
    down()
    up()
    expect(answers).toEqual(['allow'])
    app.unmount()
  })

  it('count the end of a thing seen only while it is in view, not when a jump has carried it past', async () => {
    // A box that fits, whose bottom moves as the sheet scrolls: below the
    // answers, then above the sheet's top in one step, then in view.
    let bottom = 650
    const spies = [
      vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (this: Element) {
        if (this.id === 'request-thing') return { top: bottom - 50, bottom } as DOMRect
        if (this.getAttribute('data-testid') === 'request-foot') return { top: 600, bottom: 700 } as DOMRect
        return { top: 100, bottom: 700 } as DOMRect
      }),
      vi.spyOn(window, 'innerHeight', 'get').mockReturnValue(800),
    ]
    try {
      const { root, answers, app } = mount({ shown: shown('r1') })
      await nextTick()
      await nextTick()
      vi.advanceTimersByTime(INERT_MS + FRAME)
      await nextTick()
      expect(waits(root, '[data-testid=answer-allow]')).toBe(true)
      bottom = 40
      root.querySelector('[data-testid=permission-request]')?.dispatchEvent(new Event('scroll'))
      await nextTick()
      expect(waits(root, '[data-testid=answer-allow]')).toBe(true)
      expect(root.querySelector('[data-testid=thing-below]')?.textContent).toBe('The end is above. Scroll back to it to enable Allow and Always allow.')
      press(root, '[data-testid=answer-allow]')
      expect(answers).toEqual([])
      bottom = 300
      root.querySelector('[data-testid=permission-request]')?.dispatchEvent(new Event('scroll'))
      await nextTick()
      expect(waits(root, '[data-testid=answer-allow]')).toBe(false)
      app.unmount()
    } finally {
      for (const spy of spies) spy.mockRestore()
    }
  })

  it('is 700 milliseconds', () => {
    expect(INERT_MS).toBe(700)
  })
})
