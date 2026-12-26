// One thing quoted in the message box (QuotedItem.vue), as jsdom sees it: its
// words, whole or cut, and heard; the field a question has and what is suggested
// at its end; one that asks nothing; its file, by what a press on it opens, or
// no link where it is gone; the control that takes it out; and what is quoted
// isolated from the words round it. What each looks like is held by its page of
// the kit, e2e/kit/quoted-item.mjs, and what the box does with what it says, by
// composer.test.ts.

import { h, nextTick, reactive } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import QuotedItem from '../../src/components/QuotedItem.vue'
import type { Quoted } from '../../src/lib/quoted'
import { mount, settle } from './kit-mount'
import { desktop, media } from './media'

vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  const made = fake()
  return { store: made.store, api: made.api }
})

const NIGHT: Quoted = { panel: 'one', number: 1, revision: 1, words: 'Which night?', file: null, asks: { suggestion: 'Tuesday at 20:00' }, answer: '', accepted: null }
const PLAN = { name: 'day-2.md', path: 'trips/day-2.md', mediaType: 'text/markdown', bytes: 812, changed: null, picture: null }
const CHANGED = '2026-12-23T01:12:44.123456788+00:00'
const MAP = { name: 'map.png', path: 'map.png', mediaType: 'image/png', bytes: 2048, changed: CHANGED, picture: `/api/outputs/map.png?version=${encodeURIComponent(CHANGED)}` }
const LONG = 'The boat can leave from the old harbour or from the new one, and only the second sells its tickets on the day itself, so from which of the two do you want to start? '.repeat(3).trim()

const plain = (text: string | null | undefined) => text?.replace(/[\u2068\u2069]/g, '').replace(/\s+/g, ' ').trim() ?? null
let unmount = () => {}
async function drawn(more: Partial<Quoted> = {}) {
  const item = reactive<Quoted>({ ...NIGHT, ...more })
  const said: unknown[][] = []
  const held: { it: InstanceType<typeof QuotedItem> | null } = { it: null }
  const made = await mount(() => h(QuotedItem, {
    ref: (it) => void (held.it = it as typeof held.it),
    item,
    agent: 'Lark',
    onAnswer: (words: string) => (said.push(['answer', words]), (item.answer = words)),
    onAccept: () => (said.push(['accept']), (item.answer = item.asks!.suggestion!)),
    onRemove: (byKey: boolean) => said.push(['remove', byKey]),
    onView: (file: { address: string }) => said.push(['view', file.address]),
    onRead: (file: { address: string }) => said.push(['read', file.address]),
    onUnopened: (is: boolean) => said.push(['unopened', is]),
  }))
  unmount = made.unmount
  const part = <T extends HTMLElement>(name: string) => made.root.querySelector<T>(`[data-testid=quoted${name && `-${name}`}]`)
  return {
    item,
    said,
    part,
    root: made.root,
    it: () => held.it!,
    press: async (element: Element, more: MouseEventInit = {}) => {
      const event = new MouseEvent('click', { bubbles: true, cancelable: true, detail: 1, ...more })
      element.dispatchEvent(event)
      await settle()
      return event.defaultPrevented
    },
  }
}

beforeEach(() => void media(desktop))
afterEach(() => {
  unmount()
  unmount = () => {}
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

describe('a question quoted', () => {
  it('has its words, a field heard by them that says what goes in it, and what the agent suggests at its end, heard as the agent’s', async () => {
    const { part } = await drawn()
    const field = part<HTMLTextAreaElement>('answer')!
    expect([part('')!.getAttribute('role'), part('')!.getAttribute('aria-label'), plain(part('words')!.textContent), part('words')!.localName]).toEqual(['group', 'Which night?', 'Which night?', 'span'])
    expect([field.getAttribute('aria-label'), field.placeholder, field.value]).toEqual(['Which night?', 'Your answer', ''])
    expect(plain(part('suggestion')!.querySelector(':scope > span:last-child')!.textContent)).toBe('Lark suggests: Tuesday at 20:00')
  })

  it('has what is suggested put in the field by a press, with the caret at its end, and offers it no more while anything stands there', async () => {
    const { part, press, said } = await drawn()
    await press(part('suggestion')!)
    const field = part<HTMLTextAreaElement>('answer')!
    expect([said, field.value, document.activeElement === field, field.selectionStart, part('suggestion')]).toEqual([[['accept']], 'Tuesday at 20:00', true, 16, null])
    field.value = ''
    field.dispatchEvent(new Event('input'))
    await nextTick()
    expect([said.at(-1), Boolean(part('suggestion'))]).toEqual([['answer', ''], true])
  })

  it('that has nothing suggested has its field alone', async () => {
    const { part } = await drawn({ asks: { suggestion: null } })
    expect([Boolean(part('answer')), part('suggestion')]).toEqual([true, null])
  })

  it('says each change of its answer, one that a phone’s keyboard is still composing too', async () => {
    const { part, said } = await drawn()
    const field = part<HTMLTextAreaElement>('answer')!
    for (const value of ['W', 'We']) {
      field.value = value
      field.dispatchEvent(new InputEvent('input', { isComposing: true }))
    }
    expect(said).toEqual([['answer', 'W'], ['answer', 'We']])
  })

  it('isolates what is quoted and what is suggested, so that no mark in either turns the words round it', async () => {
    const turned = 'Which \u202Enight?'
    const { part } = await drawn({ words: turned, asks: { suggestion: '\u202ETuesday' }, file: { ...PLAN, name: 'day\u202E.md' } })
    expect([part('words')!.querySelector('bdi')!.textContent, part('suggestion')!.querySelector('bdi')!.textContent]).toEqual([turned, '\u202ETuesday'])
    expect([part('remove')!.getAttribute('aria-label'), part('file')!.getAttribute('aria-label')]).toEqual([`Remove \u2068${turned}\u2069`, 'Open \u2068day\u202E.md\u2069'])
  })
})

describe('a question at its longest', () => {
  // jsdom lays nothing out: its words stand on as many lines as is said here.
  let lines = 5
  beforeEach(() => {
    lines = 5
    vi.stubGlobal('ResizeObserver', class {
      constructor(private readonly heard: () => void) {}
      observe() {
        this.heard()
      }
      unobserve() {}
      disconnect() {}
    })
    vi.spyOn(Element.prototype, 'scrollHeight', 'get').mockImplementation(() => lines * 20)
    vi.spyOn(Element.prototype, 'clientHeight', 'get').mockImplementation(function (this: Element) {
      return Math.min(lines, this.classList.contains('line-clamp-2') ? 2 : lines) * 20
    })
  })

  it('is cut at two lines, and a press on its words shows them whole, and again cut', async () => {
    const { part, press } = await drawn({ words: LONG })
    await settle()
    const seen = []
    for (let time = 0; time < 3; time += 1) {
      const words = part('words')!
      seen.push([words.localName, words.getAttribute('aria-expanded'), words.querySelector('bdi')!.classList.contains('line-clamp-2'), words.textContent === LONG])
      await press(words)
    }
    expect(seen).toEqual([['button', 'false', true, true], ['button', 'true', false, true], ['button', 'false', true, true]])
  })

  it('is read anew as its words change, though they stand on as many lines cut as before', async () => {
    const { item, part, press } = await drawn({ words: LONG })
    await settle()
    await press(part('words')!)
    lines = 2
    item.words = 'Which night, and at what time?'
    await settle()
    expect([part('words')!.localName, part('words')!.querySelector('bdi')!.classList.contains('line-clamp-2')]).toEqual(['span', true])
    lines = 9
    item.words = LONG
    await settle()
    expect(part('words')!.localName).toBe('button')
  })
})

describe('a thing that asks nothing', () => {
  it('has its words, its file and its cross, and no field', async () => {
    const { root, part } = await drawn({ words: 'A made-up book', asks: null, file: PLAN })
    expect([plain(part('words')!.textContent), Boolean(part('file')), Boolean(part('remove')), root.querySelector('textarea'), part('suggestion')]).toEqual(['A made-up book', true, true, null, null])
  })
})

describe('the file it is about', () => {
  it.each([
    ['a picture in the viewer, at the address it is drawn from', MAP, ['view', MAP.picture]],
    ['Markdown in the reader', PLAN, ['read', '/api/outputs/trips%2Fday-2.md?version=812']],
  ])('is a link to its bytes that opens %s', async (_how, file, says) => {
    const { part, press, said } = await drawn({ file })
    const link = part<HTMLAnchorElement>('file')!
    expect([link.localName, link.getAttribute('href'), link.target, link.rel, plain(link.getAttribute('aria-label')), link.querySelector('img')?.getAttribute('src') ?? null]).toEqual(['a', says[1], '_blank', 'noopener noreferrer', `Open ${file.name}`, file.picture])
    expect(await press(link)).toBe(true)
    expect(said).toEqual([['unopened', false], says])
    // With a key held it is the link's own.
    expect(await press(link, { metaKey: true })).toBe(false)
    expect(said.length).toBe(3)
  })

  it('opens in a new tab where it is of any other kind and the device shares none', async () => {
    const { part, press, said } = await drawn({ file: { ...PLAN, name: 'day-2.pdf', mediaType: 'application/pdf' } })
    const link = part('file')!
    link.addEventListener('click', (event) => (said.push(['stopped', event.defaultPrevented]), event.preventDefault()))
    await press(link)
    expect(said).toEqual([['unopened', false], ['stopped', false]])
  })

  it('is shared where the device shares it, its bytes read as the finger comes down; and says so where they could not be read', async () => {
    media((query) => query.includes('coarse'))
    const shared = vi.fn(async () => {})
    vi.stubGlobal('navigator', Object.assign(Object.create(navigator), { canShare: () => true, share: shared }))
    const answers = [new Response('', { status: 500 }), new Response('%PDF-1.4')]
    const asked = vi.fn(async (_input: string) => answers.shift()!)
    vi.stubGlobal('fetch', asked)
    const { part, press, said } = await drawn({ file: { ...PLAN, name: 'day-2.pdf', path: 'day-2.pdf', mediaType: 'application/pdf' } })
    const link = part('file')!
    for (let time = 0; time < 2; time += 1) {
      link.dispatchEvent(new Event('pointerdown', { bubbles: true }))
      expect([asked.mock.calls.length, shared.mock.calls.length]).toEqual([time + 1, 0])
      expect(await press(link)).toBe(true)
      await settle()
    }
    expect(said).toEqual([['unopened', false], ['unopened', true], ['unopened', false]])
    expect([asked.mock.calls.map(([address]) => address), shared.mock.calls.length]).toEqual([['/api/outputs/day-2.pdf?version=812', '/api/outputs/day-2.pdf?version=812'], 1])
  })

  it.each([
    ['is gone', { ...PLAN, mediaType: null, bytes: null }],
    ['has no path', { ...PLAN, path: null }],
  ])('is no link where it %s: its mark and its name stand there', async (_why, file) => {
    const { root, part } = await drawn({ file })
    expect([part('file'), root.querySelector('a'), plain(part('file-named')!.textContent), Boolean(part('file-named')!.querySelector('svg'))]).toEqual([null, null, 'day-2.md', true])
  })

  it('is none where it is about none', async () => {
    const { part } = await drawn()
    expect([part('file'), part('file-named')]).toEqual([null, null])
  })
})

describe('the control that takes it out', () => {
  it('is named by it, and says so, and whether by a key, and changes nothing by itself', async () => {
    const { part, press, said, item } = await drawn({ answer: 'Tuesday' })
    expect(plain(part('remove')!.getAttribute('aria-label'))).toBe('Remove Which night?')
    await press(part('remove')!)
    await press(part('remove')!, { detail: 0 })
    expect([said, item.answer, Boolean(part(''))]).toEqual([[['remove', false], ['remove', true]], 'Tuesday', true])
  })
})

describe('the focus', () => {
  it('is given to the end of its answer, to its file and to its cross by whoever holds it, and brings all of it into view, then its words, and then what has the focus, which there may be more room for', async () => {
    const into = vi.fn()
    Object.assign(Element.prototype, { scrollIntoView: into })
    const { part, it } = await drawn({ answer: 'Tuesday', file: PLAN })
    const seen = []
    for (const give of [it().toEnd, it().toFile, it().toRemove]) {
      give()
      seen.push((document.activeElement as HTMLElement).dataset.testid)
    }
    expect([seen, part<HTMLTextAreaElement>('answer')!.selectionStart]).toEqual([['quoted-answer', 'quoted-file', 'quoted-remove'], 7])
    const brought = () => into.mock.contexts.map((each) => (each as HTMLElement).dataset.testid ?? (each as HTMLElement).localName)
    const all = ['quoted', 'bdi', 'quoted-answer', 'quoted', 'bdi', 'quoted-file', 'quoted', 'bdi', 'quoted-remove']
    expect(brought()).toEqual(all)
    ;(document.activeElement as HTMLElement).blur()
    it().keepInView()
    expect(brought()).toEqual(all)
  })
})
