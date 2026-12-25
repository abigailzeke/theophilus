// A message's files in the conversation, as jsdom sees them: a picture's
// button with its width and height, several in one grid element, a
// document as a card with its name, isolated, its type and size, in her
// messages and his, open and earlier; a message of files and no words with
// no tile of words, its time shown, which a click opens as its menu, and a
// reply of files with no empty tile; a picture's button that opens the
// viewer; a message's control named by its files' names, isolated; and how
// a document opens: a PDF through the share sheet on a coarse pointer
// where the browser can share a file, in a new tab otherwise, and Markdown
// and text in the reader, which a plain press on their card asks for and a
// press with a key held leaves to the link. The look is held in a browser,
// by e2e/files.mjs.

import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ServerMessage } from '../../src/lib/api'
import type { AttachedFile } from '../../src/lib/files'
import { openingOf, share } from '../../src/lib/open'
import { isolated } from '../../src/lib/words'
import { attached } from './attached'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  held.fake = fake()
  return { store: held.fake.store, api: held.fake.api }
})

afterEach(() => {
  document.body.innerHTML = ''
  if (held.fake) {
    held.fake.store.state.server = []
    held.fake.store.state.earlier = null
  }
})

const picture = (id: string, width = 1600, height = 1000): AttachedFile => attached({ id, name: `${id}.jpg`, media_type: 'image/jpeg', bytes: 180_000, width, height, direction: 'sent' })
const DOCUMENT: AttachedFile = attached({ id: 'd1', name: 'itinerary.pdf', media_type: 'application/pdf', bytes: 1_258_291, width: null, height: null, direction: 'sent' })
const PRESENTED: AttachedFile = attached({ id: 'p1', name: 'plan.md', media_type: 'text/markdown', bytes: 812, width: null, height: null, direction: 'presented' })
const at = (minute: number) => `2026-12-21T09:${String(minute).padStart(2, '0')}:00+08:00`

async function conversation(server: ServerMessage[]) {
  await import('../../src/app')
  const made = held.fake!
  made.store.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines', photo: null }
  made.store.state.server = server
  const { default: ConversationView } = await import('../../src/components/ConversationView.vue')
  const root = document.createElement('div')
  document.body.append(root)
  const viewed: AttachedFile[] = []
  const read: Array<[string, string | null]> = []
  const app = createApp(ConversationView, { onView: (file: AttachedFile) => viewed.push(file), onRead: (file: AttachedFile, card: HTMLElement) => read.push([file.id, card.getAttribute('href')]) })
  app.mount(root)
  await nextTick()
  return { root, viewed, read, unmount: () => app.unmount() }
}

const message = (root: Element, testid: string, index: number) => root.querySelectorAll(`[data-testid=${testid}]`)[index]

describe('her message with files', () => {
  it('draws one picture\'s button, its picture given the width and height it is drawn at, then her words', async () => {
    const { root, unmount } = await conversation([{ id: 'm1', sender: 'user', text: 'The hill.', time: at(0), files: [picture('hill')] }])
    const hers = message(root, 'user-message', 0)
    const tile = hers.querySelector('[data-testid=file-picture] img') as HTMLImageElement
    const seen = {
      pictures: hers.querySelectorAll('[data-testid=file-picture]').length,
      src: tile.getAttribute('src'),
      sides: [tile.getAttribute('width'), tile.getAttribute('height')],
      name: hers.querySelector('[data-testid=file-picture]')?.getAttribute('aria-label'),
      said: hers.querySelector('[data-testid=message-sender]')?.textContent,
      words: hers.querySelector('[data-testid=message-text]')?.textContent?.trim(),
      first: hers.querySelector('[data-testid=message-files]')?.compareDocumentPosition(hers.querySelector('[data-testid=message-text]')!) === Node.DOCUMENT_POSITION_FOLLOWING,
    }
    unmount()
    expect(seen).toEqual({ pictures: 1, src: '/api/files/hill', sides: ['256', '160'], name: `View ${isolated('hill.jpg')}`, said: 'You: ', words: 'The hill.', first: true })
  })

  it('draws several pictures in one grid element, and a document as a card with its name, isolated, its type and size, and no tile of words when it has none', async () => {
    const files = [picture('one'), picture('two'), picture('three'), picture('four'), DOCUMENT]
    const { root, unmount } = await conversation([{ id: 'm1', sender: 'user', text: '', time: at(0), files }])
    const hers = message(root, 'user-message', 0)
    const seen = {
      grids: hers.querySelectorAll('[data-testid=file-pictures]').length,
      pictures: [...hers.querySelectorAll('[data-testid=file-picture]')].map((each) => each.getAttribute('aria-label')),
      card: [hers.querySelector('[data-testid=file-document]')?.getAttribute('href'), hers.querySelector('[data-testid=file-name] > bdi')?.textContent, hers.querySelector('[data-testid=file-facts]')?.textContent],
      target: [hers.querySelector('[data-testid=file-document]')?.getAttribute('target'), hers.querySelector('[data-testid=file-document]')?.getAttribute('rel')],
      words: hers.querySelectorAll('[data-testid=message-text]').length,
      said: hers.textContent?.includes('You:'),
      control: hers.querySelector('[data-testid=message-more]')?.getAttribute('aria-label'),
    }
    unmount()
    expect(seen).toEqual({
      grids: 1,
      pictures: ['one', 'two', 'three', 'four'].map((name) => `View ${isolated(`${name}.jpg`)}`),
      card: ['/api/files/d1', 'itinerary.pdf', 'PDF · 1.2 MB'],
      target: ['_blank', 'noopener noreferrer'],
      words: 0,
      said: true,
      control: expect.stringMatching(new RegExp(`: ${[isolated('one.jpg'), isolated('two.jpg'), isolated('three.jpg'), isolated('four.jpg'), isolated('i')].join(', ')}…$`)),
    })
  })

  it('shows its time when it has no words, and a click on its time opens its time and its menu', async () => {
    const { root, unmount } = await conversation([{ id: 'm1', sender: 'user', text: '', time: at(0), files: [picture('hill')] }])
    const hers = message(root, 'user-message', 0)
    const stamp = hers.querySelector('[data-testid=stamp]') as HTMLElement
    const shown = stamp?.textContent?.trim()
    stamp.click()
    await nextTick()
    const menu = hers.querySelector('[data-testid=message-menu]')
    const seen = { shown, menu: Boolean(menu), time: menu?.querySelector('time')?.textContent, log: menu?.querySelector('button')?.textContent?.trim() }
    unmount()
    // The time as this device's own zone has it.
    const time = new Date(at(0)).toTimeString().slice(0, 5)
    expect(seen).toEqual({ shown: time, menu: true, time, log: 'View log' })
  })

  it('opens a picture in the viewer by its button', async () => {
    const { root, viewed, unmount } = await conversation([{ id: 'm1', sender: 'user', text: '', time: at(0), files: [picture('hill'), picture('sea')] }])
    ;(root.querySelectorAll('[data-testid=file-picture]')[1] as HTMLButtonElement).click()
    unmount()
    expect(viewed.map((file) => file.id)).toEqual(['sea'])
  })
})

describe('his reply with files', () => {
  it('draws its words, then its cards, inside the one message', async () => {
    const { root, unmount } = await conversation([
      { id: 'm1', sender: 'user', text: 'Plan it.', time: at(0) },
      { id: null, sender: 'agent', text: 'Here is the plan.', time: at(1), files: [PRESENTED] },
    ])
    const his = message(root, 'agent-message', 0)
    const text = his.querySelector('[data-testid=message-text]')!
    const seen = {
      tiles: text.querySelectorAll('[data-testid=reply-tile]').length,
      card: text.querySelector('[data-testid=file-facts]')?.textContent,
      after: text.querySelector('[data-testid=reply-text]')?.compareDocumentPosition(text.querySelector('[data-testid=message-files]')!) === Node.DOCUMENT_POSITION_FOLLOWING,
    }
    unmount()
    expect(seen).toEqual({ tiles: 1, card: 'Markdown · 812 bytes', after: true })
  })

  it('with no words draws its cards and no empty tile', async () => {
    const { root, unmount } = await conversation([
      { id: 'm1', sender: 'user', text: 'Plan it.', time: at(0) },
      { id: null, sender: 'agent', text: '', time: at(1), files: [PRESENTED] },
    ])
    const his = message(root, 'agent-message', 0)
    const seen = [his.querySelectorAll('[data-testid=reply-tile]').length, his.querySelectorAll('[data-testid=empty-reply]').length, his.querySelectorAll('[data-testid=file-card]').length]
    unmount()
    expect(seen).toEqual([0, 0, 1])
  })
})

describe('an earlier message’s files', () => {
  it('are their buttons and cards, as the open session’s are, with no element of words where there are none', async () => {
    await import('../../src/app')
    held.fake!.store.state.earlier = {
      messages: [
        { session: 's0', sender: 'user', id: 'e1', text: '', time: '2026-12-20T09:00:00+08:00', files: [picture('dawn')] },
        { session: 's0', sender: 'agent', text: '', time: '2026-12-20T09:01:00+08:00', files: [PRESENTED] },
      ],
      sessions: { s0: { consolidation: 'done', wrappedUpAt: null, wrappedUpBy: 'user' } },
      before: null,
      loading: false,
      sentence: null,
      generation: 1,
    }
    const { root, unmount } = await conversation([])
    const earlier = root.querySelector('[data-testid=earlier]')!
    const seen = {
      pictures: earlier.querySelectorAll('[data-testid=file-picture]').length,
      cards: earlier.querySelectorAll('[data-testid=file-card]').length,
      words: earlier.querySelectorAll('[data-testid=reply-tile], p[data-testid=message-text]').length,
    }
    unmount()
    expect(seen).toEqual({ pictures: 1, cards: 1, words: 0 })
  })
})

describe('a document opened', () => {
  const navigatorThat = (shares: boolean, shared: unknown[] = []) =>
    ({ canShare: () => shares, share: async (data: unknown) => void shared.push(data) }) as unknown as Navigator

  it('is a PDF through the share sheet on a coarse pointer where the browser can share it, and otherwise in a new tab, and Markdown and text in the reader', () => {
    expect(openingOf(DOCUMENT, navigatorThat(true), true)).toBe('share')
    expect(openingOf(DOCUMENT, navigatorThat(true), false)).toBe('tab')
    expect(openingOf(DOCUMENT, navigatorThat(false), true)).toBe('tab')
    expect(openingOf(DOCUMENT, {} as Navigator, true)).toBe('tab')
    expect(openingOf(PRESENTED, navigatorThat(true), true)).toBe('reader')
    expect(openingOf({ ...PRESENTED, media_type: 'text/plain' }, navigatorThat(true), false)).toBe('reader')
    expect(openingOf({ ...PRESENTED, media_type: 'text/csv' }, navigatorThat(false), true)).toBe('reader')
    expect(openingOf(picture('hill'), navigatorThat(true), true)).toBe('viewer')
  })

  it('asks for the reader by a plain press on a Markdown card, and leaves a press with a key held to the link', async () => {
    const { root, read, unmount } = await conversation([
      { id: 'm1', sender: 'user', text: 'Write it up.', time: at(0) },
      { id: null, sender: 'agent', text: '', time: at(1), files: [PRESENTED] },
    ])
    const card = root.querySelector('[data-testid=file-document]') as HTMLAnchorElement
    // Whether the card stopped its link, read once the card has heard the
    // press; jsdom then follows no link.
    const stopped: boolean[] = []
    root.addEventListener('click', (event) => {
      stopped.push(event.defaultPrevented)
      event.preventDefault()
    })
    card.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, button: 0 }))
    card.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, button: 0, metaKey: true }))
    unmount()
    expect({ read, stopped }).toEqual({ read: [['p1', '/api/files/p1']], stopped: [true, false] })
  })

  it('to share is read by its bytes, and handed on as a file of its name and type', async () => {
    const shared: Array<{ files: File[] }> = []
    const read: string[] = []
    const fetcher = (async (input: string) => {
      read.push(input)
      return new Response('%PDF-1.4')
    }) as unknown as typeof fetch
    expect(await share(attached({ ...DOCUMENT, id: 'share-1' }), navigatorThat(true, shared), fetcher)).toBe(true)
    expect(await share(attached({ ...DOCUMENT, id: 'share-1' }), navigatorThat(true, shared), fetcher)).toBe(true)
    expect(read).toEqual(['/api/files/share-1'])
    expect(shared.map(({ files }) => [files[0].name, files[0].type, files[0].size])).toEqual([
      ['itinerary.pdf', 'application/pdf', 8],
      ['itinerary.pdf', 'application/pdf', 8],
    ])
    const gone = (async () => new Response('{"error":"gone"}', { status: 410 })) as unknown as typeof fetch
    expect(await share(attached({ ...DOCUMENT, id: 'share-2' }), navigatorThat(true, shared), gone)).toBe(false)
  })
})
