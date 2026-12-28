// The box's files, as jsdom sees them: the control in the box's row that
// opens the one file input, which takes several files of any type; files
// pasted into the box; the tray above the box, each item with its state,
// its remove control and its retry, and its sentences; Send held until
// every file has arrived, and allowed for files with no words; and a
// message given back, its words before what was typed since. The look and
// a real picker are the drive's, e2e/files.mjs.

import { createApp, h, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Result } from '../../src/lib/api'
import type { AttachedFile } from '../../src/lib/files'
import { W } from '../../src/lib/words'
import { attached } from './attached'
import { pastTheMountingMillisecond } from './kit-mount'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  held.fake = fake()
  return { store: held.fake.store, api: held.fake.api }
})

const flush = async () => {
  for (let round = 0; round < 6; round += 1) {
    await new Promise((resolve) => setTimeout(resolve, 0))
    await nextTick()
  }
}

afterEach(() => {
  document.body.innerHTML = ''
  const tray = held.fake?.store.tray
  for (const item of [...(tray?.state.items ?? [])]) tray?.remove(item.key)
  held.fake?.world.uploads.splice(0)
})

async function composer() {
  await import('../../src/app')
  const { default: MessageComposer } = await import('../../src/components/MessageComposer.vue')
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp({ render: () => h(MessageComposer, { agent: 'Rowan' }) })
  app.mount(root)
  await nextTick()
  await pastTheMountingMillisecond()
  const box = root.querySelector('textarea') as HTMLTextAreaElement
  const type = async (words: string) => {
    box.value = words
    box.dispatchEvent(new Event('input'))
    await nextTick()
  }
  return { root, box, type, made: held.fake!, unmount: () => app.unmount() }
}

const send = (root: Element) => root.querySelector('[data-testid=composer-send]') as HTMLButtonElement
const isHeld = (root: Element) => send(root).getAttribute('aria-disabled') === 'true'
const pdf = () => new File(['%PDF-1.4'], 'itinerary.pdf', { type: 'application/pdf' })

describe('the control that chooses files', () => {
  it('is named, stands in the box’s row before Send, and opens the one input, which takes several files of any type', async () => {
    const { root, unmount } = await composer()
    const control = root.querySelector('[data-testid=composer-attach]') as HTMLButtonElement
    const input = root.querySelector('[data-testid=composer-files]') as HTMLInputElement
    let opened = 0
    input.addEventListener('click', () => (opened += 1))
    control.click()
    const row = root.querySelector('[data-testid=composer-row]')!
    const seen = {
      name: control.textContent?.trim(),
      inRow: row.contains(control) && control.compareDocumentPosition(send(root)) === Node.DOCUMENT_POSITION_FOLLOWING,
      opened,
      input: [input.type, input.multiple, input.hasAttribute('accept'), input.tabIndex, input.getAttribute('aria-hidden')],
    }
    unmount()
    expect(seen).toEqual({ name: W.composer.attach, inRow: true, opened: 1, input: ['file', true, false, -1, 'true'] })
  })

  it('gives what the input chose to the tray, and empties the input, so that the same file can be chosen again', async () => {
    const { root, made, unmount } = await composer()
    const input = root.querySelector('[data-testid=composer-files]') as HTMLInputElement
    Object.defineProperty(input, 'files', { configurable: true, value: [pdf(), new File(['# Notes'], 'notes.md', { type: 'text/markdown' })] })
    input.dispatchEvent(new Event('change'))
    await flush()
    const items = [...root.querySelectorAll('[data-testid=tray-item]')].map((item) => [item.getAttribute('data-state'), item.querySelector('[data-testid=file-name]')?.textContent])
    unmount()
    expect(items).toEqual([
      ['arrived', 'itinerary.pdf'],
      ['arrived', 'notes.md'],
    ])
    expect(made.uploaded.slice(-2)).toEqual(['itinerary.pdf', 'notes.md'])
  })
})

describe('a paste into the box', () => {
  it('of files gives them to the tray and writes nothing in the box; of text alone is the box’s own', async () => {
    const { root, box, unmount } = await composer()
    const paste = (files: File[]) => {
      const event = new Event('paste', { bubbles: true, cancelable: true }) as ClipboardEvent
      Object.defineProperty(event, 'clipboardData', { value: { files } })
      box.dispatchEvent(event)
      return event.defaultPrevented
    }
    const withFiles = paste([pdf()])
    const withText = paste([])
    await flush()
    const items = root.querySelectorAll('[data-testid=tray-item]').length
    unmount()
    expect({ withFiles, withText, items }).toEqual({ withFiles: true, withText: false, items: 1 })
  })
})

describe('Send', () => {
  it('is held while a file is on its way, and sends files with no words once all have arrived', async () => {
    const { root, made, unmount } = await composer()
    let arrive: () => void = () => {}
    made.world.uploads.push(
      (_file, name) =>
        new Promise<Result<AttachedFile>>(
          (resolve) => (arrive = () => resolve({ ok: true, data: attached({ id: 'f9', name, media_type: 'application/pdf', bytes: 8, width: null, height: null, direction: 'sent' }) })),
        ),
    )
    made.store.tray.add([pdf()])
    await flush()
    const before = isHeld(root)
    const progress = root.querySelector('[data-testid=tray-progress]')?.getAttribute('role')
    arrive()
    await flush()
    const after = isHeld(root)
    send(root).click()
    await flush()
    const sent = made.sent.at(-1)
    const emptied = root.querySelectorAll('[data-testid=tray-item]').length
    unmount()
    expect({ before, progress, after, sent, emptied }).toEqual({ before: true, progress: 'progressbar', after: false, sent: { id: expect.any(String), text: '', files: ['f9'] }, emptied: 0 })
  })
})

describe('the tray', () => {
  it('marks a failed item by its state, its face a button named to retry it, which a click does, and says why under it, on a band', async () => {
    const { root, made, unmount } = await composer()
    made.world.uploads.push(() => ({ ok: false, kind: 'unreachable' }))
    made.store.tray.add([pdf()])
    await flush()
    const face = root.querySelector('[data-testid=tray-item] [data-testid=tray-face]') as HTMLElement
    const failed = {
      state: root.querySelector('[data-testid=tray-item]')?.getAttribute('data-state'),
      face: [face.localName, face.getAttribute('aria-label')],
      said: [root.querySelector<HTMLElement>('[data-testid=tray-sentences]')].map((band) => [band?.dataset.slot, band?.textContent?.trim()]).flat(),
      held: isHeld(root),
    }
    face.click()
    await flush()
    const after = root.querySelector('[data-testid=tray-item]')?.getAttribute('data-state')
    unmount()
    expect(failed).toEqual({ state: 'failed', face: ['button', W.files.retry('itinerary.pdf')], said: ['alert', W.files.unreachable('itinerary.pdf')], held: true })
    expect(after).toBe('arrived')
  })

  it('removes an item by its control, named by the item', async () => {
    const { root, made, unmount } = await composer()
    made.store.tray.add([pdf()])
    await flush()
    const remove = root.querySelector('[data-testid=tray-remove]') as HTMLButtonElement
    const name = remove.getAttribute('aria-label')
    remove.click()
    await flush()
    const left = root.querySelectorAll('[data-testid=tray-item]').length
    unmount()
    expect({ name, left }).toEqual({ name: W.files.remove('itinerary.pdf'), left: 0 })
  })
})

describe('a message given back', () => {
  it('puts its words in the box, before any typed since, and of no words adds nothing to them', async () => {
    const { box, type, made, unmount } = await composer()
    await type('And the trains.')
    made.store.tray.giveBack('The itinerary.', [])
    await flush()
    const words = box.value
    made.store.tray.giveBack('', [])
    await flush()
    const after = box.value
    unmount()
    expect([words, after]).toEqual(['The itinerary.\nAnd the trains.', 'The itinerary.\nAnd the trains.'])
  })
})

describe('a message given back that quotes something', () => {
  const thing = (number: number, words: string) => ({ panel: 'one', number, revision: 1, words, file: null, asks: { suggestion: null }, answer: '', accepted: null })
  const quotes = (root: Element) => [...root.querySelectorAll('[data-testid=quoted]')].map((each) => [each.getAttribute('aria-label'), each.querySelector('textarea')?.value])

  it('has its quotes in the box as quotes again, over what has been quoted since, and the user’s own words alone in the message’s own field, before any typed since', async () => {
    const { root, type, made, unmount } = await composer()
    const { quoted } = made.store
    made.world.steps.push(() => ({ kind: 'refused', status: 400, error: 'unknown_file', message: '' }))
    quoted.quote(thing(1, 'Which night?'))
    quoted.answer(thing(1, ''), 'Tuesday')
    await type('The itinerary.')
    made.store.tray.add([pdf()])
    await flush()
    send(root).click()
    quoted.quote(thing(2, 'Which train?'))
    await nextTick()
    const own = () => root.querySelector<HTMLTextAreaElement>('#composer-text')
    const between = [quotes(root), own()?.value ?? null]
    await flush()
    const back = [quotes(root), own()?.value ?? null, root.querySelectorAll('[data-testid=tray-item]').length]
    for (const each of [1, 2]) quoted.remove(thing(each, ''))
    unmount()
    expect({ between, back }).toEqual({
      between: [[['Which train?', '']], null],
      back: [[['Which night?', 'Tuesday'], ['Which train?', '']], 'The itinerary.', 1],
    })
  })

  it('that was an answer alone brings no words back, and its question has one field', async () => {
    const { root, made, unmount } = await composer()
    const { quoted } = made.store
    made.world.steps.push(() => ({ kind: 'refused', status: 400, error: 'unknown_file', message: '' }))
    quoted.quote(thing(1, 'Which night?'))
    quoted.answer(thing(1, ''), 'Tuesday')
    await flush()
    send(root).click()
    await flush()
    const back = [quotes(root), root.querySelector('#composer-text')]
    quoted.remove(thing(1, ''))
    unmount()
    expect(back).toEqual([[['Which night?', 'Tuesday']], null])
  })
})

describe('an item removed by the keyboard', () => {
  it('gives the focus to the next item\'s remove control, else the one before, else the control that attaches files', async () => {
    const { root, made, unmount } = await composer()
    const sentBefore = made.sent.length
    made.store.tray.add([pdf(), new File(['# A'], 'a.md', { type: 'text/markdown' }), new File(['# B'], 'b.md', { type: 'text/markdown' })])
    await flush()
    const removers = () => [...root.querySelectorAll('[data-testid=tray-remove]')] as HTMLButtonElement[]
    // A click of the keyboard's, Enter or Space on a button, has no detail.
    const byKeyboard = (control: HTMLButtonElement) => control.dispatchEvent(new MouseEvent('click', { bubbles: true, detail: 0 }))
    const focusedName = () => document.activeElement?.getAttribute('aria-label') ?? document.activeElement?.getAttribute('data-testid')
    byKeyboard(removers()[0])
    await flush()
    const next = focusedName()
    byKeyboard(removers()[1])
    await flush()
    const before = focusedName()
    byKeyboard(removers()[0])
    await flush()
    const attach = focusedName()
    unmount()
    expect([next, before, attach]).toEqual([W.files.remove('a.md'), W.files.remove('a.md'), 'composer-attach'])
    // The remove control is no submit of the box's form: nothing was sent.
    expect(made.sent.length).toBe(sentBefore)
  })
})
