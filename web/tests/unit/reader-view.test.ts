// The reader, as jsdom sees it: the file's name, isolated, and its facts,
// with the focus on its name; its outcomes in one container that stays, a
// status, a failure an alert of its own standing after it: while its bytes
// arrive,
// that they are loading; a Markdown file drawn as its HTML, and any other
// text as its text, never as Markdown; a file that could not be read, with
// Retry, which reads it again and gives the focus back to its name; a file
// the server could not find, and one no longer on it, each with its
// sentence; one too large to draw, known at its headers, with its sentence
// and the share control in its place, which where it shares is not ready
// until the bytes are in hand, and nothing drawn; and a link to a heading
// of the document, which brings that heading into view and gives it the
// focus, and leaves the page's address as it was. How it looks is held in
// a browser, by e2e/reader.mjs.

import { h } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import ReaderView from '../../src/components/ReaderView.vue'
import type { AttachedFile } from '../../src/lib/files'
import { HEADING_ID } from '../../src/lib/markdown'
import { createReader, MOST_DRAWN } from '../../src/lib/reader'
import { isolated, W } from '../../src/lib/words'
import { attached } from './attached'
import { mount, settle } from './kit-mount'

const PLAN: AttachedFile = attached({ id: 'a1b2c3d4e5f60718', name: 'plan.md', media_type: 'text/markdown', bytes: 2048, width: null, height: null, direction: 'presented' })
const NOTES: AttachedFile = attached({ ...PLAN, id: '1122334455667788', name: 'notes.txt', media_type: 'text/plain', bytes: 30 })

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
})

// The reader over a file, its every read answered as `answer` says.
async function reading(file: AttachedFile, answer: () => Response | Promise<Response>) {
  let reads = 0
  const reader = createReader((async () => {
    reads += 1
    return answer()
  }) as unknown as typeof fetch)
  reader.open(file)
  made = await mount(() => h(ReaderView, { reader }))
  await settle()
  return { root: made.root, reader, reads: () => reads }
}

const sentence = (root: Element, testid: string) => root.querySelector(`[data-testid=${testid}]`)?.textContent?.trim() ?? null

describe('the reader', () => {
  it('names the file, isolated, with its type and size, and opens with the focus on its name', async () => {
    const { root } = await reading(PLAN, () => new Response('# The week\n'))
    expect({
      title: root.querySelector('[data-testid=reader-title] bdi')?.textContent,
      facts: sentence(root, 'reader-facts'),
      focused: document.activeElement === root.querySelector('[data-testid=reader-title]'),
      named: root.querySelector('[data-testid=reader-view]')?.getAttribute('aria-labelledby'),
    }).toEqual({ title: 'plan.md', facts: 'Markdown · 2 KB', focused: true, named: 'reader-title' })
  })

  it('says so while the bytes arrive, in a container that is a status, and that stays as each outcome arrives in it, a failure an alert standing after it', async () => {
    let fail = true
    let answer: (response: Response) => void = () => {}
    const { root, reader } = await reading(PLAN, () => new Promise<Response>((resolve) => (answer = resolve)))
    const outcome = root.querySelector('[data-testid=reader-outcome]')
    const loading = [outcome?.getAttribute('role'), outcome?.querySelector('[data-testid=reader-loading]')?.textContent?.trim(), root.querySelector('[data-testid=reader-document], [data-testid=reader-text]')]
    answer(fail ? new Response('{}', { status: 500 }) : new Response('Words.'))
    await settle()
    const failure = root.querySelector('[data-testid=reader-failed]')
    const failed = [root.querySelector('[data-testid=reader-outcome]') === outcome, failure?.getAttribute('role'), outcome?.contains(failure ?? null), outcome?.nextElementSibling === failure]
    fail = false
    reader.retry()
    answer(new Response('Words.'))
    await settle()
    const drawn = [root.querySelector('[data-testid=reader-outcome]') === outcome, outcome?.textContent?.trim(), sentence(root, 'reader-document')]
    expect({ loading, failed, drawn }).toEqual({ loading: ['status', W.reader.loading, null], failed: [true, 'alert', false, true], drawn: [true, '', 'Words.'] })
  })

  it('draws a Markdown file as its HTML', async () => {
    const { root } = await reading(PLAN, () => new Response('# The week\n\n- Monday\n\n| a |\n|---|\n| 1 |\n\n```\nmake\n```\n\n> said\n'))
    const document_ = root.querySelector('[data-testid=reader-document]')!
    expect([...document_.children].map((block) => block.localName)).toEqual(['h1', 'ul', 'div', 'pre', 'blockquote'])
  })

  it('draws any other text as its text, and never as Markdown', async () => {
    const words = '# Not a heading\n\n- not a list\n<b>not bold</b>\n'
    const { root } = await reading(NOTES, () => new Response(words))
    const drawn = root.querySelector('[data-testid=reader-text]')!
    expect({ tag: drawn.localName, text: drawn.textContent, made: drawn.querySelector('*'), document: root.querySelector('[data-testid=reader-document]') }).toEqual({ tag: 'pre', text: words, made: null, document: null })
  })

  it('says a file could not be read, and reads it again by Retry, giving the focus back to its name', async () => {
    let fail = true
    const { root, reads } = await reading(PLAN, () => (fail ? new Response('{}', { status: 500 }) : new Response('Words.')))
    const said = root.querySelector('[data-testid=reader-failed] [data-slot=alert-description]')?.textContent?.trim()
    const role = root.querySelector('[data-testid=reader-failed]')?.getAttribute('role')
    const retry = [...root.querySelectorAll('[data-testid=reader-failed] button')].find((button) => button.textContent?.trim() === W.tryAgain) as HTMLButtonElement
    fail = false
    retry.click()
    await settle()
    expect({ said, role, reads: reads(), drawn: sentence(root, 'reader-document'), focused: document.activeElement === root.querySelector('[data-testid=reader-title]') }).toEqual({
      said: W.files.notOpened(PLAN.name),
      role: 'alert',
      reads: 2,
      drawn: 'Words.',
      focused: true,
    })
  })

  it('says the server could not find a file for a 404, and that it is no longer on it for a 410, each a note within the status, with no way to read it again', async () => {
    const missing = await reading(PLAN, () => new Response('{}', { status: 404 }))
    const told = (root: Element) => [sentence(root, 'reader-gone'), root.querySelector('[data-testid=reader-gone] button'), root.querySelector('[data-testid=reader-outcome] > [data-testid=reader-gone]')?.getAttribute('role')]
    const saidMissing = told(missing.root)
    made?.unmount()
    const gone = await reading(PLAN, () => new Response('{}', { status: 410 }))
    expect([saidMissing, told(gone.root)]).toEqual([
      [`${isolated('plan.md')} could not be found on the server.`, null, 'note'],
      [`${isolated('plan.md')} is no longer on the server.`, null, 'note'],
    ])
  })

  it('draws nothing of a file too large to draw, and says so within the status, with the share control in its place, ready where it opens a tab', async () => {
    const { root } = await reading(PLAN, () => new Response(new Uint8Array(MOST_DRAWN + 1).fill(35)))
    const control = root.querySelector('[data-testid=reader-large-share]')!
    expect({
      said: root.querySelector('[data-testid=reader-outcome] [data-testid=reader-large] [data-slot=alert-description]')?.textContent?.trim(),
      control: [control.localName, control.getAttribute('href'), control.getAttribute('target'), control.textContent?.trim(), control.getAttribute('aria-disabled')],
      drawn: root.querySelector('[data-testid=reader-document], [data-testid=reader-text]'),
    }).toEqual({
      said: W.reader.tooLarge('plan.md', 'tab'),
      control: ['a', '/api/files/a1b2c3d4e5f60718', '_blank', W.files.openInTabWords, null],
      drawn: null,
    })
  })

  it('where it shares, says a document is too large at its headers, holds the share control not ready until the bytes are in hand, then shares those bytes, read once', async () => {
    const was = { matchMedia: window.matchMedia, canShare: Object.getOwnPropertyDescriptor(navigator, 'canShare'), share: Object.getOwnPropertyDescriptor(navigator, 'share') }
    const shared: Array<[string, number]> = []
    window.matchMedia = ((query: string) => ({ matches: query.includes('coarse'), media: query })) as unknown as typeof window.matchMedia
    Object.defineProperty(navigator, 'canShare', { configurable: true, value: () => true })
    Object.defineProperty(navigator, 'share', { configurable: true, value: async ({ files }: { files: File[] }) => void shared.push([files[0].name, files[0].size]) })
    try {
      const length = MOST_DRAWN + 1
      let release = () => {}
      const body = new ReadableStream<Uint8Array>({
        start(controller) {
          controller.enqueue(new Uint8Array(1).fill(35))
          release = () => {
            controller.enqueue(new Uint8Array(length - 1).fill(35))
            controller.close()
          }
        },
      })
      const { root, reads } = await reading(PLAN, () => new Response(body, { headers: { 'Content-Length': String(length) } }))
      const control = () => root.querySelector('[data-testid=reader-large-share]') as HTMLElement
      const atHeaders = { said: sentence(root, 'reader-large') !== null, held: control().getAttribute('aria-disabled'), spinner: control().querySelector('[data-slot=spinner]') !== null }
      release()
      await new Promise((resolve) => setTimeout(resolve, 20))
      await settle()
      const ready = { held: control().getAttribute('aria-disabled'), words: control().textContent?.trim() }
      control().dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }))
      await settle()
      expect({ atHeaders, ready, shared, reads: reads() }).toEqual({
        atHeaders: { said: true, held: 'true', spinner: true },
        ready: { held: null, words: W.files.shareWords },
        shared: [['plan.md', length]],
        reads: 1,
      })
    } finally {
      window.matchMedia = was.matchMedia
      for (const name of ['canShare', 'share'] as const) {
        const given = was[name]
        if (given) Object.defineProperty(navigator, name, given)
        else delete (navigator as unknown as Record<string, unknown>)[name]
      }
    }
  })

  it('asks once, as it opens, whether its share control shares: a pointer that changes before the headers come leaves the control as the opening asked', async () => {
    const was = { matchMedia: window.matchMedia, canShare: Object.getOwnPropertyDescriptor(navigator, 'canShare'), share: Object.getOwnPropertyDescriptor(navigator, 'share') }
    window.matchMedia = ((query: string) => ({ matches: query.includes('coarse'), media: query })) as unknown as typeof window.matchMedia
    Object.defineProperty(navigator, 'canShare', { configurable: true, value: () => true })
    Object.defineProperty(navigator, 'share', { configurable: true, value: async () => {} })
    try {
      let answer: (response: Response) => void = () => {}
      const { root } = await reading(PLAN, () => new Promise<Response>((resolve) => (answer = resolve)))
      window.matchMedia = ((query: string) => ({ matches: query.includes('fine'), media: query })) as unknown as typeof window.matchMedia
      const length = MOST_DRAWN + 1
      answer(new Response(new Uint8Array(length).fill(35), { headers: { 'Content-Length': String(length) } }))
      await new Promise((resolve) => setTimeout(resolve, 20))
      await settle()
      const control = root.querySelector('[data-testid=reader-large-share]') as HTMLElement
      expect({ words: control.textContent?.trim(), held: control.getAttribute('aria-disabled'), said: root.querySelector('[data-testid=reader-large] [data-slot=alert-description]')?.textContent?.trim() }).toEqual({
        words: W.files.shareWords,
        held: null,
        said: W.reader.tooLarge('plan.md', 'share'),
      })
    } finally {
      window.matchMedia = was.matchMedia
      for (const name of ['canShare', 'share'] as const) {
        const given = was[name]
        if (given) Object.defineProperty(navigator, name, given)
        else delete (navigator as unknown as Record<string, unknown>)[name]
      }
    }
  })

  it('brings a heading the document links to into view, with the focus on it, and leaves the address as it was', async () => {
    const brought: string[] = []
    const was = Element.prototype.scrollIntoView
    Element.prototype.scrollIntoView = function (this: Element) {
      brought.push(this.id)
    }
    try {
      const { root } = await reading(PLAN, () => new Response('See [Friday](#friday).\n\n## Friday\n\nThe Baptistery.\n'))
      const link = root.querySelector('[data-testid=reader-document] a') as HTMLAnchorElement
      const address = location.href
      const press = new MouseEvent('click', { bubbles: true, cancelable: true })
      link.dispatchEvent(press)
      expect({ brought, focused: document.activeElement?.id, stopped: press.defaultPrevented, address: location.href }).toEqual({
        brought: [`${HEADING_ID}friday`],
        focused: `${HEADING_ID}friday`,
        stopped: true,
        address,
      })
    } finally {
      Element.prototype.scrollIntoView = was
    }
  })
})
