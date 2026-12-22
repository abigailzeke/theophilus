// The reader, as jsdom sees it: the file's name, isolated, and its facts,
// with the focus on its name; while its bytes arrive, a status that says
// so; a Markdown file drawn as its HTML, and any other text as its text,
// never as Markdown; a file that could not be read, with Retry, which reads
// it again and gives the focus back to its name; a file the server has no
// record of, and one whose bytes are gone, each with its sentence; one too
// large to draw, with its sentence and the share control in its place, and
// nothing drawn; and a link to a heading of the document, which brings that
// heading into view and gives it the focus, and leaves the page's address
// as it was. How it looks is held in a browser, by e2e/reader.mjs.

import { h } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import ReaderView from '../../src/components/ReaderView.vue'
import type { AttachedFile } from '../../src/lib/files'
import { HEADING_ID } from '../../src/lib/markdown'
import { createReader, MOST_DRAWN } from '../../src/lib/reader'
import { isolated, W } from '../../src/lib/words'
import { mount, settle } from './kit-mount'

const PLAN: AttachedFile = { id: 'a1b2c3d4e5f60718', name: 'plan.md', media_type: 'text/markdown', bytes: 2048, width: null, height: null, direction: 'presented' }
const NOTES: AttachedFile = { ...PLAN, id: '1122334455667788', name: 'notes.txt', media_type: 'text/plain', bytes: 30 }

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

  it('says so while the bytes arrive', async () => {
    const { root } = await reading(PLAN, () => new Promise<Response>(() => {}))
    const loading = root.querySelector('[data-testid=reader-loading]')
    expect([loading?.getAttribute('role'), loading?.textContent?.trim(), root.querySelector('[data-testid=reader-document], [data-testid=reader-text]')]).toEqual(['status', W.reader.loading, null])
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

  it('says the server has no record of a file for a 404, and that it was moved or deleted for a 410, with no way to read it again', async () => {
    const missing = await reading(PLAN, () => new Response('{}', { status: 404 }))
    const saidMissing = [sentence(missing.root, 'reader-gone'), missing.root.querySelector('[data-testid=reader-gone] button')]
    made?.unmount()
    const gone = await reading(PLAN, () => new Response('{}', { status: 410 }))
    expect([saidMissing, [sentence(gone.root, 'reader-gone'), gone.root.querySelector('[data-testid=reader-gone] button')]]).toEqual([
      [`The server has no record of ${isolated('plan.md')}.`, null],
      [`${isolated('plan.md')} has been moved or deleted on the server.`, null],
    ])
  })

  it('draws nothing of a file too large to draw, and says so, with the share control in its place', async () => {
    const { root } = await reading(PLAN, () => new Response(new Uint8Array(MOST_DRAWN + 1).fill(35)))
    const control = root.querySelector('[data-testid=reader-large-share]')!
    expect({
      said: root.querySelector('[data-testid=reader-large] [data-slot=alert-description]')?.textContent?.trim(),
      control: [control.localName, control.getAttribute('href'), control.getAttribute('target'), control.textContent?.trim()],
      drawn: root.querySelector('[data-testid=reader-document], [data-testid=reader-text]'),
    }).toEqual({
      said: W.reader.tooLarge('plan.md', 'tab'),
      control: ['a', '/api/files/a1b2c3d4e5f60718', '_blank', W.files.openInTabWords],
      drawn: null,
    })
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
