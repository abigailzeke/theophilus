// The agent's dialog in the App, as jsdom sees it: opened at once by the
// agent's portrait at the top of the conversation, a button named for it;
// its portrait, its name, which names it, and the controls of its photo, in
// order, and nothing after them; a photo changed here in every portrait at
// once; and, once it closes, the focus on the portrait, where the browser
// leaves it on the page too. How it looks, and what a browser alone does,
// is held by e2e/agent.mjs.

import { createApp, nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { W } from '../../src/lib/words'
import { heard } from './forms'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  const { createLogApi } = await import('../../src/lib/api')
  const { createLogStore } = await import('../../src/lib/log')
  held.fake = fake()
  const logStore = createLogStore({ api: createLogApi(async () => Promise.reject(new Error('no server'))) })
  return { store: held.fake.store, api: held.fake.api, logStore }
})

const flush = async () => {
  for (let round = 0; round < 8; round += 1) {
    await new Promise((resolve) => setTimeout(resolve, 0))
    await nextTick()
  }
  await new Promise((resolve) => setTimeout(resolve, 2))
}

// The browser's modal dialog, as far as the App needs it here: it gives no
// focus back, as a browser where a tap focuses nothing gives none.
const kept = { showModal: HTMLDialogElement.prototype.showModal, close: HTMLDialogElement.prototype.close }
beforeEach(() => {
  HTMLDialogElement.prototype.showModal = function (this: HTMLDialogElement) {
    this.setAttribute('open', '')
  }
  HTMLDialogElement.prototype.close = function (this: HTMLDialogElement) {
    if (!this.open) return
    this.removeAttribute('open')
    this.dispatchEvent(new Event('close'))
  }
})
let mounted: ReturnType<typeof createApp> | null = null
afterEach(() => {
  mounted?.unmount()
  mounted = null
  HTMLDialogElement.prototype.showModal = kept.showModal
  HTMLDialogElement.prototype.close = kept.close
  document.body.innerHTML = ''
})

async function app() {
  await import('../../src/app')
  const made = held.fake!
  made.store.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines', photo: null }
  made.world.photo = null
  made.world.messages = { session: 's1', messages: [], first_words: false }
  window.matchMedia = ((query: string) => ({ matches: query.includes('hover') || query.includes('fine'), media: query })) as unknown as typeof window.matchMedia
  // The fake's names are Agent and User's.
  made.api.names = async () => ({ ok: true, data: { confirmed: true, agent: 'Rowan', user: 'Ines', photo: made.world.photo } })
  const { default: App } = await import('../../src/App.vue')
  const root = document.createElement('div')
  document.body.append(root)
  mounted = createApp(App)
  mounted.mount(root)
  await flush()
  const find = (testid: string) => root.querySelector(`[data-testid=${testid}]`)
  const portrait = () => root.querySelector('#open-agent') as HTMLButtonElement
  const open = async () => {
    portrait().click()
    await flush()
  }
  return { root, made, find, portrait, open, dialog: find('agent-dialog') as HTMLDialogElement }
}

describe('the agent’s dialog', () => {
  it('opens from the agent at the top, one button named for it and by the agent, the portrait in it, at the press, named by the agent, the focus on its name', async () => {
    const { portrait, dialog, find } = await app()
    const control = { tag: portrait().tagName, name: heard(portrait())?.startsWith(`${W.header.openAgent}: Rowan`), opens: portrait().getAttribute('aria-haspopup'), holds: portrait().firstElementChild?.getAttribute('data-size') }
    const before = dialog.open
    portrait().click()
    await nextTick()
    expect({ control, before }).toEqual({ control: { tag: 'BUTTON', name: true, opens: 'dialog', holds: 'top' }, before: false })
    expect([dialog.open, document.getElementById(dialog.getAttribute('aria-labelledby') ?? '')?.querySelector('bdi')?.textContent, document.activeElement === find('agent-name')]).toEqual([true, 'Rowan', true])
  })

  it('holds its way to close, the portrait, the name and the photo’s controls, in this order, and nothing more', async () => {
    const { open, dialog, find } = await app()
    await open()
    const parts = ['agent-close', 'agent-portrait', 'agent-name', 'photo-control'].map((testid) => dialog.querySelector(`[data-testid=${testid}]`))
    expect(parts.every((part) => part !== null)).toBe(true)
    expect(parts.slice(1).every((part, at) => Boolean(parts[at]!.compareDocumentPosition(part!) & Node.DOCUMENT_POSITION_FOLLOWING))).toBe(true)
    expect([...find('agent-body')!.children]).toEqual(parts.slice(1))
    expect([dialog.querySelector('[data-testid=agent-portrait]')?.getAttribute('data-size'), find('photo-control')?.textContent?.trim(), find('names-hint')]).toEqual(['dialog', W.photo.choose, null])
  })

  it('shows a photo changed here in every portrait at once', async () => {
    const { made, root, open } = await app()
    await open()
    made.store.photoChanged('a'.repeat(32))
    await flush()
    const shown = [...root.querySelectorAll('[data-testid=agent-portrait]')].map((portrait) => [portrait.getAttribute('data-size'), portrait.querySelector('img')?.getAttribute('src')])
    expect(shown.length).toBeGreaterThan(1)
    expect(shown.map(([size]) => size)).toEqual(expect.arrayContaining(['top', 'dialog']))
    expect(shown.every(([, src]) => src === `/api/agent-photo?v=${'a'.repeat(32)}`)).toBe(true)
  })

  it('is held open while the photo is being changed, and says its failure, and then closes', async () => {
    const { made, open, find, dialog } = await app()
    made.store.photoChanged('a'.repeat(32))
    await open()
    let answer: (response: Response) => void = () => {}
    vi.stubGlobal('fetch', () => new Promise<Response>((resolve) => (answer = resolve)))
    ;(find('photo-remove') as HTMLButtonElement).click()
    await flush()
    const close = find('agent-close') as HTMLButtonElement
    const during = close.getAttribute('aria-disabled')
    close.click()
    await flush()
    const still = dialog.open
    answer(new Response(JSON.stringify({ error: 'failed', message: '' }), { status: 500 }))
    await flush()
    const said = [find('photo-control')?.querySelector('[role=alert]')?.textContent, close.getAttribute('aria-disabled')]
    close.click()
    await flush()
    vi.unstubAllGlobals()
    expect({ during, still, said, open: dialog.open }).toEqual({ during: 'true', still: true, said: [W.photo.failed, null], open: false })
  })

  it('closes by its control and by the browser, the focus on the portrait that opened it', async () => {
    const { open, find, dialog, portrait } = await app()
    const after: Array<[boolean, boolean]> = []
    for (const how of ['control', 'browser']) {
      await open()
      if (how === 'control') (find('agent-close') as HTMLButtonElement).click()
      else dialog.close()
      await flush()
      after.push([dialog.open, document.activeElement === portrait()])
    }
    expect(after).toEqual([[false, true], [false, true]])
  })
})
