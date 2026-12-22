// The reader in the App, as jsdom sees it: opened from a document's card,
// with the frame's way back in its top and, once the file's bytes are read,
// the share control at the row's end, named by what it does; and the way
// back, by that control and by Escape, to the conversation, with the focus
// on the card it was opened from, the reader letting go of the file. jsdom
// lays nothing out, so where the card stands again is held in a browser,
// by e2e/reader.mjs.

import { createApp, nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { AttachedFile } from '../../src/lib/files'
import { W } from '../../src/lib/words'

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
}

const PLAN: AttachedFile = { id: 'a1b2c3d4e5f60718', name: 'plan.md', media_type: 'text/markdown', bytes: 11, width: null, height: null, direction: 'presented' }

// Each read of a file's bytes, held until the test lets it go.
let reads: Array<() => void> = []
beforeEach(() => {
  reads = []
  vi.stubGlobal('fetch', () => new Promise<Response>((resolve) => reads.push(() => resolve(new Response('# The week\n')))))
})
afterEach(() => {
  vi.unstubAllGlobals()
  document.body.innerHTML = ''
})

async function app() {
  await import('../../src/app')
  const made = held.fake!
  made.store.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines', photo: null }
  made.store.state.earlier = null
  made.world.messages = {
    session: 's1',
    messages: [
      { id: null, sender: 'agent', text: '', time: '2026-12-21T09:01:00+08:00', files: [PLAN] },
      { id: 'm1', sender: 'user', text: 'Write the week up.', time: '2026-12-21T09:00:00+08:00' },
    ],
    first_words: false,
  }
  window.matchMedia = ((query: string) => ({ matches: query.includes('hover') || query.includes('fine'), media: query })) as unknown as typeof window.matchMedia
  const { default: App } = await import('../../src/App.vue')
  const root = document.createElement('div')
  document.body.append(root)
  const mounted = createApp(App)
  mounted.mount(root)
  await flush()
  return { root, mounted }
}

const card = (root: Element) => root.querySelector<HTMLAnchorElement>('[data-testid=file-document]')!
const shown = (root: Element) => ({ reader: root.querySelector('[data-testid=reader-view]') !== null, conversation: root.querySelector('[data-testid=conversation-view]') !== null })

describe('the reader in the App', () => {
  it('opens from a card, with the way back in its top, and the share control at its end once the bytes are read, named by what it does', async () => {
    const { root, mounted } = await app()
    card(root).click()
    await flush()
    const before = { ...shown(root), back: root.querySelector('#back-to-conversation')?.getAttribute('aria-label'), share: root.querySelector('[data-testid=reader-share]') }
    reads.shift()?.()
    await flush()
    const share = root.querySelector('[data-testid=reader-share]')!
    const after = {
      share: [share.localName, share.getAttribute('href'), share.getAttribute('target'), share.getAttribute('aria-label')],
      last: share === root.querySelector('[data-testid=top-row]')?.lastElementChild,
    }
    mounted.unmount()
    expect({ before, after }).toEqual({
      before: { reader: true, conversation: false, back: W.settings.back, share: null },
      after: { share: ['a', '/api/files/a1b2c3d4e5f60718', '_blank', W.files.openInTab('plan.md')], last: true },
    })
  })

  it('goes back by its control, and by Escape, to the conversation, with the focus on the card, reading the file afresh at each opening', async () => {
    const { root, mounted } = await app()
    card(root).click()
    await flush()
    reads.shift()?.()
    await flush()
    ;(root.querySelector('#back-to-conversation') as HTMLButtonElement).click()
    await flush()
    const byControl = { ...shown(root), focused: document.activeElement === card(root) }
    card(root).click()
    await flush()
    document.activeElement?.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }))
    await flush()
    const byEscape = { ...shown(root), focused: document.activeElement === card(root), reads: reads.length }
    document.body.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }))
    await flush()
    const inConversation = shown(root)
    mounted.unmount()
    expect({ byControl, byEscape, inConversation }).toEqual({
      byControl: { reader: false, conversation: true, focused: true },
      byEscape: { reader: false, conversation: true, focused: true, reads: 1 },
      inConversation: { reader: false, conversation: true },
    })
  })
})
