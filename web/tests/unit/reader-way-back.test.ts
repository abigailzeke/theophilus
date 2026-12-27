// The reader in the App, as jsdom sees it, on a fine pointer, where the
// share control opens a tab: opened from a document's card, with the
// frame's way back in its top, named by the reader's own words, and the
// share control at the row's end from the moment it opens, named by what it
// does; where the document is too large, the band's control alone; the way
// back, by that control and by Escape, to the conversation, with the focus
// on the card it was opened from, the reader letting go of the file; and,
// once it has, nothing any component of the App keeps referring to the
// document's bytes, its text or its words as drawn, as Vue holds them in
// each component's setup state, its refs and its computeds' last values
// among them, on a device where the control opens a tab and on one where
// it shares, whose too large a document keeps its bytes while open. And opened
// from the file of a question quoted in the message box, to which both ways
// back return, a picture there opening in the viewer. jsdom
// lays nothing out, so where the card stands again is held in a browser,
// by e2e/reader.mjs.

import { createApp, isRef, nextTick, type App, type ComponentInternalInstance, type VNode } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { AttachedFile } from '../../src/lib/files'
import type { Quoted } from '../../src/lib/quoted'
import { MOST_DRAWN } from '../../src/lib/reader'
import { W } from '../../src/lib/words'
import { attached } from './attached'
import { desktop, media } from './media'
import { named } from './named'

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

const PLAN: AttachedFile = attached({ id: 'a1b2c3d4e5f60718', name: 'plan.md', media_type: 'text/markdown', bytes: 11, width: null, height: null, direction: 'presented' })

// The words of the document every read answers with, unlike any other words
// of the App's, and each read of it, held until the test lets it go.
const WORDS = '# The week the reader kept nothing of\n'
// Its words as drawn, with no `# `, which any string holding its text holds
// too.
const DRAWN = 'The week the reader kept nothing of'
let reads: Array<() => void> = []
let answer = () => new Response(WORDS)
beforeEach(() => {
  reads = []
  answer = () => new Response(WORDS)
  vi.stubGlobal('fetch', () => new Promise<Response>((resolve) => reads.push(() => resolve(answer()))))
})
afterEach(() => {
  vi.unstubAllGlobals()
  document.body.innerHTML = ''
})

async function app() {
  await import('../../src/app')
  const made = held.fake!
  made.store.state.names = named()
  made.store.state.earlier = null
  made.world.messages = {
    session: 's1',
    messages: [
      { id: null, sender: 'agent', text: '', time: '2026-12-21T09:01:00+08:00', files: [PLAN] },
      { id: 'm1', sender: 'user', text: 'Write the week up.', time: '2026-12-21T09:00:00+08:00' },
    ],
    first_words: false,
  }
  media(desktop)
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

// Where in every component of the App a value is kept that is a Blob or a
// string holding `words`: each component's raw setup state, walked through
// its objects, arrays, maps and sets, and through each ref to the value it
// holds, a computed's last value among them, read where Vue keeps it, so
// that nothing is computed again by the reading.
function keeping(app: App, words: string): string[] {
  const found: string[] = []
  const seen = new Set<object>()
  const walk = (value: unknown, where: string, depth: number): void => {
    if (typeof value === 'string') {
      if (value.includes(words)) found.push(where)
      return
    }
    if (value === null || typeof value !== 'object' || seen.has(value) || depth > 12 || value instanceof Node) return
    seen.add(value)
    if (value instanceof Blob) return void found.push(where)
    if (isRef(value)) return walk((value as unknown as { _value: unknown })._value, `${where}.value`, depth + 1)
    if (value instanceof Map || value instanceof Set) return [...value.values()].forEach((each, at) => walk(each, `${where}[${at}]`, depth + 1))
    for (const key of Object.keys(value)) walk((value as Record<string, unknown>)[key], `${where}.${key}`, depth + 1)
  }
  const instances = (vnode: VNode | null | undefined, into: ComponentInternalInstance[]) => {
    if (!vnode) return into
    if (vnode.component) {
      into.push(vnode.component)
      instances(vnode.component.subTree, into)
    }
    if (Array.isArray(vnode.children)) for (const child of vnode.children) instances(child as VNode, into)
    return into
  }
  const root = (app as unknown as { _instance: ComponentInternalInstance })._instance
  for (const instance of [root, ...instances(root.subTree, [])]) {
    const name = instance.type.__name ?? 'component'
    walk((instance as unknown as { devtoolsRawSetupState: unknown }).devtoolsRawSetupState, name, 0)
    walk(instance.props, `${name}.props`, 0)
  }
  return found
}

describe('the reader in the App', () => {
  it('opens from a card, with the way back in its top, a circle with no word beside its arrow, named for the conversation, and where the control opens a tab, the share control at its end at once, named by what it does', async () => {
    const { root, mounted } = await app()
    card(root).click()
    await flush()
    const share = root.querySelector('[data-testid=reader-share]')
    const opened = {
      ...shown(root),
      back: [...['aria-label', 'title', 'data-size'].map((name) => root.querySelector('#back-to-conversation')?.getAttribute(name)), root.querySelector('#back-to-conversation')?.textContent?.trim()],
      read: reads.length,
      share: share ? [share.localName, share.getAttribute('href'), share.getAttribute('target'), share.getAttribute('aria-label')] : null,
      last: share !== null && share === [...root.querySelectorAll('[data-testid=top-row] :is(a, button)')].at(-1),
    }
    mounted.unmount()
    expect(opened).toEqual({
      reader: true,
      conversation: false,
      back: ['Back to the conversation', 'Back to the conversation', 'round', ''],
      read: 1,
      share: ['a', '/api/files/a1b2c3d4e5f60718', '_blank', W.files.openInTab('plan.md')],
      last: true,
    })
  })

  it('has one share control where a document is too large to draw: the band’s, and none in the top', async () => {
    answer = () => new Response(new Uint8Array(MOST_DRAWN + 1).fill(65), { headers: { 'Content-Length': String(MOST_DRAWN + 1) } })
    const { root, mounted } = await app()
    card(root).click()
    await flush()
    reads.shift()?.()
    await flush()
    const controls = { top: root.querySelector('[data-testid=reader-share]'), band: root.querySelectorAll('[data-testid=reader-large-share]').length }
    mounted.unmount()
    expect(controls).toEqual({ top: null, band: 1 })
  })

  it('keeps nothing that refers to the document’s bytes, its text or its words as drawn once the reader has closed', async () => {
    const { root, mounted } = await app()
    card(root).click()
    await flush()
    reads.shift()?.()
    await flush()
    const open = keeping(mounted, DRAWN)
    ;(root.querySelector('#back-to-conversation') as HTMLButtonElement).click()
    await flush()
    const closed = keeping(mounted, DRAWN)
    mounted.unmount()
    expect({ open: open.length > 0, closed }).toEqual({ open: true, closed: [] })
  })

  it('where the control shares, keeps nothing of a document too large, whose bytes the reading held, once the reader has closed', async () => {
    const was = { canShare: Object.getOwnPropertyDescriptor(navigator, 'canShare'), share: Object.getOwnPropertyDescriptor(navigator, 'share') }
    Object.defineProperty(navigator, 'canShare', { configurable: true, value: () => true })
    Object.defineProperty(navigator, 'share', { configurable: true, value: async () => {} })
    try {
      const body = WORDS.repeat(Math.ceil((MOST_DRAWN + 1) / WORDS.length))
      answer = () => new Response(body, { headers: { 'Content-Length': String(new Blob([body]).size) } })
      const { root, mounted } = await app()
      media((query) => query.includes('coarse'))
      card(root).click()
      await flush()
      reads.shift()?.()
      await flush()
      const open = { kept: keeping(mounted, DRAWN), ready: root.querySelector('[data-testid=reader-large-share]')?.getAttribute('aria-disabled') ?? null }
      ;(root.querySelector('#back-to-conversation') as HTMLButtonElement).click()
      await flush()
      const closed = keeping(mounted, DRAWN)
      mounted.unmount()
      expect({ open: open.kept.length > 0, ready: open.ready, closed }).toEqual({ open: true, ready: null, closed: [] })
    } finally {
      for (const name of ['canShare', 'share'] as const) {
        const given = was[name]
        if (given) Object.defineProperty(navigator, name, given)
        else delete (navigator as unknown as Record<string, unknown>)[name]
      }
    }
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

describe('the reader in the App, opened from the file of a question quoted in the message box', () => {
  const facts = { path: 'trips/day-2.md', name: 'day-2.md', mediaType: 'text/markdown', bytes: 38, changed: null, picture: null }
  const thing = (number: number, more: Partial<Quoted['file'] & object> = {}): Quoted => ({ panel: 'one', number, revision: 1, words: `Question ${number}?`, file: { ...facts, ...more }, asks: { suggestion: null }, answer: '', accepted: null })
  const files = (root: Element) => [...root.querySelectorAll<HTMLAnchorElement>('[data-testid=quoted-file]')]
  afterEach(() => {
    const { quoted } = held.fake!.store
    for (const each of [...quoted.state.things]) quoted.remove(each)
  })

  it('goes back by its control, and by Escape, to the conversation, with the focus on that file, and not on that of another question about the same one, and the answer as it was', async () => {
    const { root, mounted } = await app()
    const { quoted } = held.fake!.store
    for (const each of [thing(1), thing(2)]) quoted.quote(each)
    quoted.answer(thing(2), 'Yes, but')
    await flush()
    const seen = []
    for (const leave of [
      () => root.querySelector<HTMLElement>('#back-to-conversation')!.click(),
      () => document.body.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true })),
    ]) {
      ;(document.activeElement as HTMLElement).blur()
      files(root)[1].click()
      await flush()
      seen.push([shown(root), root.querySelector('#back-to-conversation')?.getAttribute('aria-label'), root.querySelector('[data-testid=composer]')!.getAttribute('style')])
      leave()
      await flush()
      seen.push([shown(root), document.activeElement === files(root)[1], root.querySelectorAll<HTMLTextAreaElement>('[data-testid=quoted-answer]')[1].value])
    }
    // A card opened after it has its own way back.
    card(root).click()
    await flush()
    root.querySelector<HTMLElement>('#back-to-conversation')!.click()
    await flush()
    const after = document.activeElement === card(root)
    mounted.unmount()
    const [there, back] = [[{ reader: true, conversation: false }, W.reader.back, 'display: none;'], [{ reader: false, conversation: true }, true, 'Yes, but']]
    expect([seen, after]).toEqual([[there, back, there, back], true])
  })

  it('is not opened for a PDF, whose link is its own on a device that shares none, nor for one that is gone, which has no link', async () => {
    const { root, mounted } = await app()
    for (const each of [thing(1, { path: 'day-2.pdf', name: 'day-2.pdf', mediaType: 'application/pdf' }), thing(2, { mediaType: null, bytes: null })]) held.fake!.store.quoted.quote(each)
    await flush()
    const [link] = files(root)
    let stopped: boolean | null = null
    link.addEventListener('click', (event) => {
      stopped = event.defaultPrevented
      event.preventDefault()
    })
    link.click()
    await flush()
    const seen = [shown(root), stopped, link.getAttribute('href'), files(root).length, root.querySelector('[data-testid=quoted-file-named]')?.textContent?.trim()]
    mounted.unmount()
    expect(seen).toEqual([{ reader: false, conversation: true }, false, '/api/outputs/day-2.pdf?version=38', 1, 'day-2.md'])
  })

  it('is not opened for a picture, which the viewer shows over the conversation at the address it is drawn from', async () => {
    const showModal = vi.fn()
    Object.assign(HTMLDialogElement.prototype, { showModal })
    const { root, mounted } = await app()
    const [changed, picture] = ['2026-12-23T01:12:44.123456788+00:00', '/api/outputs/map.png?version=2026-12-23T01%3A12%3A44.123456788%2B00%3A00']
    held.fake!.store.quoted.quote(thing(1, { path: 'map.png', name: 'map.png', mediaType: 'image/png', changed, picture }))
    await flush()
    files(root)[0].click()
    await flush()
    const seen = [shown(root), showModal.mock.calls.length, root.querySelector('[data-testid=viewer-picture]')?.getAttribute('src'), files(root)[0].querySelector('img')?.getAttribute('src')]
    mounted.unmount()
    expect(seen).toEqual([{ reader: false, conversation: true }, 1, picture, picture])
  })
})
