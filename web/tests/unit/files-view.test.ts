// The Files view, as jsdom sees it: its title, with the focus on it as it
// opens; while the first page arrives, that it is loading, in a container
// that is a status; with no file yet, what will appear there; a page that
// could not be read, with Retry, which reads it again; each file a row
// under the day it was last changed on, its name, isolated, its folder and
// its facts, a file that opens a link to its bytes that asks the App to
// open it, and one that does not no link, with why; and older files at the
// list's foot. And deleting: the control
// named by its file asks first, its question naming the file and what
// deleting means, its Delete with the focus; Cancel, Escape and the control
// again put it away, the focus back on the control, and Escape takes the
// App nowhere; Delete takes the row out, the focus on the next row, on the
// one before where it was the last, or on the sentence of an empty list; a
// file found gone is deleted; and one not deleted stays, its question
// saying why, with Retry. How it looks is held in a browser, by
// e2e/files-view.mjs.

import { h } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import FilesView from '../../src/components/FilesView.vue'
import type { Result } from '../../src/lib/api'
import type { AttachedFile } from '../../src/lib/files'
import { createOutputs, type RowStanding } from '../../src/lib/outputs'
import { isolated, W } from '../../src/lib/words'
import { mount, pastTheMountingMillisecond, settle as settled } from './kit-mount'

const DAY = Date.UTC(2026, 11, 22, 9, 30)
const idOf = (name: string) => [...name].map((char) => char.charCodeAt(0).toString(16)).join('').padEnd(16, '0').slice(0, 16)
function given(name: string, minutes: number, { folder = '', refused = null as string | null, type = 'text/markdown' } = {}) {
  return {
    id: idOf(name),
    name,
    media_type: refused === null ? type : null,
    bytes: 2048,
    width: type.startsWith('image/') ? 9 : null,
    height: type.startsWith('image/') ? 11 : null,
    direction: 'presented',
    folder,
    changed: new Date(DAY - minutes * 60000).toISOString(),
    cursor: `${BigInt(DAY - minutes * 60000) * 1000000n}.${idOf(name)}`,
    refused,
  }
}
const ok = (data: unknown): Result<unknown> => ({ ok: true, data })
// Lets what a press or an answer does be drawn, and a person's next press
// come later than the millisecond what it drew was mounted in.
async function settle() {
  await settled()
  await settled()
  await pastTheMountingMillisecond()
}

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
  document.body.innerHTML = ''
})

// The view over a list whose reads answer from `pages`, by cursor, and
// whose deletions answer from `deletions`, in turn, each a success past
// them.
async function viewed(pages: Record<string, Result<unknown> | (() => Promise<Result<unknown>>)>, { deletions = [] as Array<Result<unknown> | (() => Promise<Result<unknown>>)> } = {}) {
  const asked: string[] = []
  const deleted: string[] = []
  const list = createOutputs(
    async (before) => {
      asked.push(before ?? '')
      const answer = pages[before ?? ''] ?? ok({ files: [], before: null })
      return typeof answer === 'function' ? answer() : answer
    },
    async (path) => {
      deleted.push(path)
      const answer = deletions.shift() ?? ok({ deleted: path })
      return typeof answer === 'function' ? answer() : answer
    },
  )
  const opened: string[] = []
  list.open()
  const props = { list, onView: (file: AttachedFile) => opened.push(`view ${file.name}`), onRead: (file: AttachedFile, stood: RowStanding) => opened.push(`read ${file.name} ${stood.output}`) }
  made = await mount(() => h(FilesView, props))
  await settle()
  return { root: made.root, list, asked, deleted, opened }
}

const said = (root: Element, testid: string) => root.querySelector(`[data-testid=${testid}]`)?.textContent?.trim() ?? null
const rows = (root: Element) => [...root.querySelectorAll('[data-testid=file-row]')].map((row) => row.querySelector('[data-testid=file-row-name]')?.textContent)
const press = (element: Element | null) => (element as HTMLElement).click()
const control = (root: Element, name: string) => root.querySelector(`#file-${idOf(name)}-delete`) as HTMLButtonElement

describe('the Files view', () => {
  it('opens with the focus on its title, and says so while the first page arrives, in a container that is a status', async () => {
    let answer: (value: Result<unknown>) => void = () => {}
    const { root } = await viewed({ '': () => new Promise((resolve) => (answer = resolve)) })
    const loading = { said: said(root, 'files-loading'), status: root.querySelector('[data-testid=files-loading]')?.closest('[role=status]') !== null }
    const focused = document.activeElement === root.querySelector('[data-testid=files-title]')
    answer(ok({ files: [given('plan.md', 1)], before: null }))
    await settle()
    expect({ loading, focused, named: root.querySelector('[data-testid=files-view]')?.getAttribute('aria-labelledby'), title: said(root, 'files-title'), rows: rows(root) }).toEqual({
      loading: { said: W.outputs.loading, status: true },
      focused: true,
      named: 'files-title',
      title: 'Files',
      rows: ['plan.md'],
    })
  })

  it('says what will appear there while there is no file, and that the files could not be read, with Retry, which reads them again', async () => {
    const pages: Record<string, Result<unknown>> = { '': { ok: false, kind: 'unreachable' } }
    const { root, asked } = await viewed(pages)
    const failed = { said: root.querySelector('[data-testid=files-failed] [data-slot=alert-description]')?.textContent?.trim(), role: root.querySelector('[data-testid=files-failed]')?.getAttribute('role') }
    pages[''] = ok({ files: [], before: null })
    press([...root.querySelectorAll('[data-testid=files-failed] button')].at(-1)!)
    await settle()
    expect({ failed, empty: said(root, 'files-empty'), asked }).toEqual({ failed: { said: W.outputs.failed, role: 'alert' }, empty: W.outputs.empty, asked: ['', ''] })
  })

  it('draws each file as a row under the day it was last changed on: a file that opens a link to its bytes, and one that does not with why', async () => {
    const { root } = await viewed({
      '': ok({ files: [given('plan.md', 1, { folder: 'week/days' }), given('hill.png', 2, { type: 'image/png' }), given('itinerary.docx', 60 * 30, { refused: 'unsupported_type' })], before: null }),
    })
    const [plan, hill, docx] = [...root.querySelectorAll('[data-testid=file-row]')]
    const link = plan.querySelector('[data-testid=file-link]')!
    // The whole of the line, but for which time it is.
    const factsOf = (row: Element) => said(row, 'file-row-facts')?.replace(/\d\d:\d\d$/, 'its time')
    expect({
      days: [...root.querySelectorAll('[data-testid=files-day-title]')].length,
      link: [link.localName, link.getAttribute('href'), link.getAttribute('target'), link.getAttribute('rel'), link.getAttribute('data-output'), link.getAttribute('data-slot')],
      name: plan.querySelector('[data-testid=file-row-name] bdi')?.textContent,
      folder: said(plan, 'file-row-folder'),
      facts: factsOf(plan),
      picture: hill.querySelector('[data-testid=file-link]') !== null,
      docx: { link: docx.querySelector('a') === null, refused: said(docx, 'file-row-refused'), facts: factsOf(docx) },
    }).toEqual({
      days: 2,
      link: ['a', `/api/outputs/week%2Fdays%2Fplan.md?version=2048-${BigInt(DAY - 60000) * 1000000n}`, '_blank', 'noopener noreferrer', idOf('plan.md'), 'item-link'],
      name: 'plan.md',
      folder: `In ${isolated('week/days')}`,
      facts: 'Markdown · 2 KB · its time',
      picture: true,
      docx: { link: true, refused: W.outputs.refused.unsupported_type, facts: 'File · 2 KB · its time' },
    })
  })

  it.each([
    ['unsupported_type', 'Only JPEG, PNG and WebP images, PDFs and UTF-8 text files can be opened here.'],
    ['too_large', 'Too large to open here. The limit is 20 MB, or 8 MB for an image.'],
    ['unreadable', 'This image cannot be read, so it cannot be opened here.'],
    ['too_many_pixels', 'This image has more than 4,096 pixels on a side, so it cannot be opened here.'],
    ['bad_name', 'The file name contains an unsupported character, so the file cannot be opened here.'],
    ['not_read', 'The server cannot read this file, so it cannot be opened here.'],
    ['a_later_kind', 'This file cannot be opened here.'],
  ])('says why a file refused as %s cannot be opened', async (kind, sentence) => {
    const { root } = await viewed({ '': ok({ files: [given('locked.md', 1, { refused: kind })], before: null }) })
    expect({ link: root.querySelector('[data-testid=file-link]'), said: said(root, 'file-row-refused') }).toEqual({ link: null, said: sentence })
  })

  it('asks the App to open Markdown in the reader, with where its row stood, and a picture in the viewer', async () => {
    const { root, opened } = await viewed({ '': ok({ files: [given('plan.md', 1), given('hill.png', 2, { type: 'image/png' })], before: null }) })
    for (const link of root.querySelectorAll('[data-testid=file-link]')) press(link)
    expect(opened).toEqual([`read plan.md ${idOf('plan.md')}`, 'view hill.png'])
  })

  it('reaches older files by the control at the list’s foot', async () => {
    const { root, asked } = await viewed({ '': ok({ files: [given('a.md', 1)], before: 'p2' }), p2: ok({ files: [given('b.md', 2)], before: null }) })
    const control = { said: said(root, 'files-older') }
    press(root.querySelector('[data-testid=files-older]'))
    await settle()
    expect({ control, rows: rows(root), foot: root.querySelector('[data-testid=files-older]'), asked }).toEqual({ control: { said: W.outputs.older }, rows: ['a.md', 'b.md'], foot: null, asked: ['', 'p2'] })
  })
})

describe('deleting a file', () => {
  const three = () => ok({ files: [given('a.md', 1), given('b.md', 2), given('c.md', 3)], before: null })

  it('asks first, by a control named by its file, its question naming the file and what deleting means, with the focus on its Delete', async () => {
    const { root, deleted } = await viewed({ '': three() })
    const button = control(root, 'b.md')
    const before = { name: button.getAttribute('aria-label'), expanded: button.getAttribute('aria-expanded') }
    press(button)
    await settle()
    const ask = root.querySelector('[data-testid=file-ask]')!
    expect({
      before,
      after: { expanded: button.getAttribute('aria-expanded'), controls: button.getAttribute('aria-controls') === ask.id },
      role: ask.getAttribute('role'),
      named: document.getElementById(ask.getAttribute('aria-labelledby')!)?.textContent,
      says: said(ask, 'file-ask-says'),
      focused: document.activeElement?.textContent?.trim(),
      inRow: ask.closest('[data-testid=file-row]')?.querySelector('[data-testid=file-row-name]')?.textContent,
      deleted,
    }).toEqual({
      before: { name: W.outputs.delete('b.md'), expanded: 'false' },
      after: { expanded: 'true', controls: true },
      role: 'group',
      named: W.outputs.deleteAsk('b.md'),
      says: 'The file will be permanently removed from the Workspace.',
      focused: W.outputs.deleteYes,
      inRow: 'b.md',
      deleted: [],
    })
  })

  it('puts the question away by Cancel, by Escape and by its control again, with the focus back on the control, and Escape goes no further', async () => {
    const { root, deleted } = await viewed({ '': three() })
    const outcomes: Array<[boolean, boolean, boolean]> = []
    for (const how of ['cancel', 'escape', 'control'] as const) {
      press(control(root, 'b.md'))
      await settle()
      let passed = true
      if (how === 'cancel') press(root.querySelector('[data-testid=file-cancel]'))
      if (how === 'control') press(control(root, 'b.md'))
      if (how === 'escape') {
        const escape = new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true })
        document.activeElement!.dispatchEvent(escape)
        passed = !escape.defaultPrevented
      }
      await settle()
      outcomes.push([root.querySelector('[data-testid=file-ask]') === null, document.activeElement === control(root, 'b.md'), passed])
    }
    expect({ outcomes, deleted, rows: rows(root) }).toEqual({ outcomes: [[true, true, true], [true, true, false], [true, true, true]], deleted: [], rows: ['a.md', 'b.md', 'c.md'] })
  })

  it('takes the row out on Delete, the focus on the next row, on the one before where it was the last, and on the sentence of an empty list', async () => {
    const { root, deleted } = await viewed({ '': three() })
    const focusAfter = async (name: string) => {
      press(control(root, name))
      await settle()
      press(root.querySelector('[data-testid=file-confirm]'))
      await settle()
      await settle()
      return document.activeElement?.closest('[data-testid=file-row]')?.querySelector('[data-testid=file-row-name]')?.textContent ?? document.activeElement?.getAttribute('data-testid')
    }
    const focused = [await focusAfter('b.md'), await focusAfter('c.md'), await focusAfter('a.md')]
    expect({ focused, deleted, empty: said(root, 'files-empty') }).toEqual({ focused: ['c.md', 'a.md', 'files-empty'], deleted: ['b.md', 'c.md', 'a.md'], empty: W.outputs.empty })
  })

  it('has no delete control for a file whose name no address can carry, and gives the focus past it', async () => {
    const files = [given('a.md', 1), given('caf\uDCE9.md', 2, { refused: 'bad_name' })]
    const { root } = await viewed({ '': ok({ files, before: null }) })
    const controls = [...root.querySelectorAll('[data-testid=file-row]')].map((row) => row.querySelectorAll('button').length)
    press(control(root, 'a.md'))
    await settle()
    press(root.querySelector('[data-testid=file-confirm]'))
    await settle()
    await settle()
    expect({ controls, rows: rows(root), focused: document.activeElement?.getAttribute('data-testid') }).toEqual({ controls: [1, 0], rows: ['caf\uDCE9.md'], focused: 'files-title' })
  })

  it('takes a file found already gone out as deleted', async () => {
    const { root } = await viewed({ '': three() }, { deletions: [{ ok: false, kind: 'refused', status: 410, error: 'gone', message: '' }] })
    press(control(root, 'a.md'))
    await settle()
    press(root.querySelector('[data-testid=file-confirm]'))
    await settle()
    expect(rows(root)).toEqual(['b.md', 'c.md'])
  })

  it.each([
    ['no answer', { ok: false, kind: 'unreachable' }, W.outputs.notDeletedUnreachable('b.md')],
    ['a refusal of what is no file', { ok: false, kind: 'refused', status: 400, error: 'not_a_file', message: '' }, W.outputs.notAFile('b.md')],
    ['a file the server could not remove', { ok: false, kind: 'refused', status: 500, error: 'not_removed', message: '' }, W.outputs.notDeleted('b.md')],
  ])('keeps the row on %s, its question saying why with the focus on Retry, which tries again', async (_what, answer, sentence) => {
    let let_: () => void = () => {}
    const held = () => new Promise<Result<unknown>>((resolve) => (let_ = () => resolve(ok({ deleted: 'b.md' }))))
    const { root, deleted } = await viewed({ '': three() }, { deletions: [answer as Result<unknown>, held] })
    press(control(root, 'b.md'))
    await settle()
    press(root.querySelector('[data-testid=file-confirm]'))
    await settle()
    const failed = { rows: rows(root), said: said(root, 'file-not-deleted'), alert: root.querySelector('[data-testid=file-not-deleted]')?.getAttribute('role'), retry: said(root, 'file-confirm') }
    const focused = document.activeElement === root.querySelector('[data-testid=file-confirm]')
    press(root.querySelector('[data-testid=file-confirm]'))
    await settle()
    const trying = { said: said(root, 'file-confirm'), focused: document.activeElement === root.querySelector('[data-testid=file-confirm]') }
    let_()
    await settle()
    await settle()
    expect({ failed, focused, trying, rows: rows(root), deleted }).toEqual({
      failed: { rows: ['a.md', 'b.md', 'c.md'], said: sentence, alert: 'alert', retry: W.tryAgain },
      focused: true,
      trying: { said: W.outputs.deleting, focused: true },
      rows: ['a.md', 'c.md'],
      deleted: ['b.md', 'b.md'],
    })
  })

  it('holds every control of a deletion while it runs, by aria-disabled with the focus where it was, and Escape with them, and gives the focus to Retry where it failed', async () => {
    let answer: (value: Result<unknown>) => void = () => {}
    const { root, deleted } = await viewed({ '': three() }, { deletions: [() => new Promise((resolve) => (answer = resolve))] })
    press(control(root, 'b.md'))
    await settle()
    press(root.querySelector('[data-testid=file-confirm]'))
    await settle()
    const buttons = [...root.querySelectorAll<HTMLButtonElement>('[data-testid=file-delete], [data-testid=file-confirm], [data-testid=file-cancel]')]
    const held = buttons.map((button) => [button.getAttribute('aria-disabled'), button.disabled])
    // Each pressed meanwhile, and Escape, in the question and outside it.
    for (const button of buttons) press(button)
    const escapes = [document.activeElement!, document.body].map((from) => {
      const escape = new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true })
      from.dispatchEvent(escape)
      return escape.defaultPrevented
    })
    await settle()
    const during = { asking: [...root.querySelectorAll('[data-testid=file-ask]')].map((ask) => ask.closest('[data-testid=file-row]')?.querySelector('[data-testid=file-row-name]')?.textContent), focused: document.activeElement === root.querySelector('[data-testid=file-confirm]') }
    ;(document.activeElement as HTMLElement).blur()
    answer({ ok: false, kind: 'unreachable' })
    await settle()
    expect({ held, escapes, during, after: { focused: document.activeElement?.textContent?.trim(), held: buttons.map((button) => button.getAttribute('aria-disabled')) }, deleted }).toEqual({
      held: Array.from({ length: 5 }, () => ['true', false]),
      escapes: [true, true],
      during: { asking: ['b.md'], focused: true },
      after: { focused: W.tryAgain, held: Array.from({ length: 5 }, () => null) },
      deleted: ['b.md'],
    })
  })

  it.each([
    ['above', 'b.md', 'a.md'],
    ['below', 'a.md', 'b.md'],
  ])('asks of a row %s the one asked of with the focus on the new question’s Delete', async (_where, first, then) => {
    const { root } = await viewed({ '': three() })
    press(control(root, first))
    await settle()
    press(control(root, then))
    await settle()
    const ask = root.querySelector('[data-testid=file-ask]')
    expect({ asking: root.querySelectorAll('[data-testid=file-ask]').length, row: ask?.closest('[data-testid=file-row]')?.querySelector('[data-testid=file-row-name]')?.textContent, focused: ask?.querySelector('[data-testid=file-confirm]') === document.activeElement }).toEqual({ asking: 1, row: then, focused: true })
  })

  it('asks one question at a time, and deletes a file by its path under outputs/', async () => {
    const { root, deleted } = await viewed({ '': ok({ files: [given('a.md', 1, { folder: 'week' }), given('b.md', 2)], before: null }) })
    press(control(root, 'b.md'))
    await settle()
    press(control(root, 'a.md'))
    await settle()
    const asking = [...root.querySelectorAll('[data-testid=file-ask]')].map((ask) => ask.closest('[data-testid=file-row]')?.querySelector('[data-testid=file-row-name]')?.textContent)
    press(root.querySelector('[data-testid=file-confirm]'))
    await settle()
    expect({ asking, deleted }).toEqual({ asking: ['a.md'], deleted: ['week/a.md'] })
  })
})
