// The App's frame: each view's scroller passes under the top, by the top's
// height, which the frame holds in --top-height, on itself, from what a
// ResizeObserver reports of the top's border box. jsdom lays nothing out, so this holds
// the classes each scroller is given and the height the frame keeps; the
// drive e2e/under-the-top.mjs holds what a browser draws of them.

import { createApp, nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  held.fake = fake()
  return { store: held.fake.store, api: held.fake.api, logStore: null }
})

const flush = async () => {
  for (let round = 0; round < 8; round += 1) {
    await new Promise((resolve) => setTimeout(resolve, 0))
    await nextTick()
  }
}

// A ResizeObserver whose callbacks the test calls, with the elements each
// observes.
const observers: { callback: ResizeObserverCallback; targets: Element[]; self: ResizeObserver }[] = []
class Observer implements ResizeObserver {
  private readonly held: (typeof observers)[number]
  constructor(callback: ResizeObserverCallback) {
    this.held = { callback, targets: [], self: this }
    observers.push(this.held)
  }
  observe(target: Element) {
    this.held.targets.push(target)
  }
  unobserve(target: Element) {
    this.held.targets = this.held.targets.filter((each) => each !== target)
  }
  disconnect() {
    this.held.targets = []
  }
}
const stub = globalThis.ResizeObserver
beforeEach(() => {
  globalThis.ResizeObserver = Observer
})
afterEach(() => {
  globalThis.ResizeObserver = stub
  observers.length = 0
  document.body.innerHTML = ''
})

// Reports `height` as the border box of every observed element that
// matches `selector`.
function report(selector: string, height: number) {
  for (const { callback, targets, self } of observers) {
    const entries = targets.filter((target) => target.matches(selector)).map((target) => ({ target, borderBoxSize: [{ blockSize: height, inlineSize: 390 }] }) as unknown as ResizeObserverEntry)
    if (entries.length) callback(entries, self)
  }
}

async function app() {
  await import('../../src/app')
  const made = held.fake!
  made.store.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines', photo: null }
  made.store.state.earlier = null
  made.world.messages = { session: 's1', messages: [{ id: 'a1', sender: 'user', text: 'Hello', time: '2026-12-13T21:14:00+08:00' }], first_words: false }
  window.matchMedia = ((query: string) => ({ matches: query.includes('hover') || query.includes('fine'), media: query })) as unknown as typeof window.matchMedia
  const { default: App } = await import('../../src/App.vue')
  const root = document.createElement('div')
  document.body.append(root)
  const mounted = createApp(App)
  mounted.mount(root)
  await flush()
  return { root, mounted }
}

const UNDER_TOP = ['-mt-[var(--top-height,0px)]', 'pt-[var(--top-height,0px)]', 'scroll-pt-[var(--top-height,0px)]']

describe('the frame', () => {
  it('passes the conversation’s scroller and Settings’ under the top, and nothing else', async () => {
    const { root, mounted } = await app()
    const conversation = [...root.querySelector('[data-testid=conversation-view]')!.classList]
    const outside = ['[data-testid=top]', '[data-testid=foot]'].map((where) => UNDER_TOP.filter((name) => root.querySelector(where)!.classList.contains(name)))
    ;(root.querySelector('#open-settings') as HTMLButtonElement).click()
    await flush()
    const settings = [...root.querySelector('[data-testid=settings-page]')!.classList]
    mounted.unmount()
    expect(UNDER_TOP.every((name) => conversation.includes(name))).toBe(true)
    expect(UNDER_TOP.every((name) => settings.includes(name))).toBe(true)
    expect(outside).toEqual([[], []])
  })

  it('holds the top’s height as its border box is reported, in --top-height on the frame, as it changes', async () => {
    const { root, mounted } = await app()
    const kept = () => (root.querySelector('[data-testid=app]') as HTMLElement).style.getPropertyValue('--top-height')
    const before = kept()
    report('[data-testid=top]', 69.5)
    const first = kept()
    report('[data-testid=top]', 61)
    const second = kept()
    mounted.unmount()
    expect({ before, first, second }).toEqual({ before: '', first: '69.5px', second: '61px' })
  })
})
