// The Files view in the App, as jsdom sees it: opened from the folder
// control in the conversation's top, named Files, beside Settings; the
// frame's way back in its top, named by the view's own words, and back,
// by that control and by Escape, to the conversation, with the focus on
// the folder control, the list let go; a Markdown file of it opened in the
// reader, whose way back is named for the view, and back, by it and by
// Escape, to the view, the list as it was and read no more, with the focus
// on the file's link; a picture of it opened in the viewer, over the view;
// Escape in a question before a deletion putting the question away and
// leaving the view where it is; and the list read again as the count of
// the notices that the files may have changed rises (lib/live.ts, held by
// live.test.ts). jsdom lays nothing out, so
// where the row stands again is held in a browser, by e2e/files-view.mjs.

import { createApp, nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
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
  await new Promise((resolve) => setTimeout(resolve, 2))
}

const idOf = (name: string) => [...name].map((char) => char.charCodeAt(0).toString(16)).join('').padEnd(16, '0').slice(0, 16)
const listed = (name: string, type: string) => ({
  id: idOf(name),
  name,
  media_type: type,
  bytes: 11,
  width: type.startsWith('image/') ? 9 : null,
  height: type.startsWith('image/') ? 11 : null,
  direction: 'presented',
  folder: '',
  changed: '2026-12-21T09:01:00+08:00',
  cursor: `1797814860000000000.${idOf(name)}`,
  refused: null,
})

// The browser's modal dialog, as far as the viewer needs it here.
const kept = { showModal: HTMLDialogElement.prototype.showModal, close: HTMLDialogElement.prototype.close }
beforeEach(() => {
  vi.stubGlobal('fetch', async () => new Response('# The week\n'))
  HTMLDialogElement.prototype.showModal = function (this: HTMLDialogElement) {
    this.setAttribute('open', '')
  }
  HTMLDialogElement.prototype.close = function (this: HTMLDialogElement) {
    this.removeAttribute('open')
  }
})
afterEach(() => {
  vi.unstubAllGlobals()
  HTMLDialogElement.prototype.showModal = kept.showModal
  HTMLDialogElement.prototype.close = kept.close
  document.body.innerHTML = ''
})

async function app() {
  await import('../../src/app')
  const made = held.fake!
  made.store.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines', photo: null }
  made.store.state.earlier = null
  made.world.messages = { session: 's1', messages: [{ id: 'm1', sender: 'user', text: 'Write the week up.', time: '2026-12-21T09:00:00+08:00' }], first_words: false }
  made.world.outputs[''] = { files: [listed('plan.md', 'text/markdown'), listed('hill.png', 'image/png')], before: null }
  made.world.outputsAsked.length = 0
  window.matchMedia = ((query: string) => ({ matches: query.includes('hover') || query.includes('fine'), media: query })) as unknown as typeof window.matchMedia
  const { default: App } = await import('../../src/App.vue')
  const root = document.createElement('div')
  document.body.append(root)
  const mounted = createApp(App)
  mounted.mount(root)
  await flush()
  return { root, mounted, made }
}

const back = (root: Element) => root.querySelector('#back-to-conversation') as HTMLButtonElement
const escape = () => document.activeElement!.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }))
const shown = (root: Element) => (root.querySelector('[data-testid=files-view]') ? 'files' : root.querySelector('[data-testid=reader-view]') ? 'reader' : root.querySelector('main[data-testid=conversation-view]') ? 'conversation' : null)

describe('the Files view in the App', () => {
  it('opens from the folder control, named Files, beside Settings, and goes back by its way back and by Escape, the focus on the control', async () => {
    const { root, mounted, made } = await app()
    const folder = root.querySelector('#open-files') as HTMLButtonElement
    const controls = [...root.querySelectorAll('[data-testid=conversation-top] button')]
    const control = { name: folder.getAttribute('aria-label'), next: controls[controls.indexOf(folder) + 1]?.id }
    const ways: Array<[string | null, string | null, string | null, boolean]> = []
    for (const how of ['control', 'escape'] as const) {
      ;(root.querySelector('#open-files') as HTMLButtonElement).click()
      await flush()
      const opened = shown(root)
      const named = [back(root).getAttribute('aria-label'), back(root).textContent?.trim()].join(' / ')
      if (how === 'control') back(root).click()
      else escape()
      await flush()
      ways.push([opened, named, shown(root), document.activeElement === root.querySelector('#open-files')])
    }
    mounted.unmount()
    expect({ control, ways, asked: made.world.outputsAsked }).toEqual({
      control: { name: W.header.openFiles, next: 'open-settings' },
      ways: [
        ['files', `${W.outputs.back} / ${W.outputs.backShort}`, 'conversation', true],
        ['files', `${W.outputs.back} / ${W.outputs.backShort}`, 'conversation', true],
      ],
      asked: ['', ''],
    })
  })

  it('opens a Markdown file of it in the reader, whose way back, and Escape, return to the view with the focus on the file’s link and the list as it was', async () => {
    const { root, mounted, made } = await app()
    ;(root.querySelector('#open-files') as HTMLButtonElement).click()
    await flush()
    const ways: Array<[string | null, string, string | null, boolean, number]> = []
    for (const how of ['control', 'escape'] as const) {
      ;(root.querySelector(`[data-output="${idOf('plan.md')}"]`) as HTMLAnchorElement).click()
      await flush()
      const opened = shown(root)
      const named = [back(root).getAttribute('aria-label'), back(root).textContent?.trim()].join(' / ')
      if (how === 'control') back(root).click()
      else escape()
      await flush()
      ways.push([opened, named, shown(root), document.activeElement === root.querySelector(`[data-output="${idOf('plan.md')}"]`), made.world.outputsAsked.length])
    }
    mounted.unmount()
    expect(ways).toEqual([
      ['reader', `${W.outputs.backToFiles} / ${W.outputs.backToFilesShort}`, 'files', true, 1],
      ['reader', `${W.outputs.backToFiles} / ${W.outputs.backToFilesShort}`, 'files', true, 1],
    ])
  })

  it('opens a picture of it in the viewer, over the view', async () => {
    const { root, mounted } = await app()
    ;(root.querySelector('#open-files') as HTMLButtonElement).click()
    await flush()
    ;(root.querySelector(`[data-output="${idOf('hill.png')}"]`) as HTMLAnchorElement).click()
    await flush()
    const dialog = document.querySelector('[data-testid=picture-viewer]') as HTMLDialogElement
    const viewer = { open: dialog.open, named: dialog.querySelector('[data-testid=viewer-name]')?.textContent, view: shown(root) }
    mounted.unmount()
    expect(viewer).toEqual({ open: true, named: 'hill.png', view: 'files' })
  })

  it('puts a question before a deletion away by Escape, and stays in the view', async () => {
    const { root, mounted } = await app()
    ;(root.querySelector('#open-files') as HTMLButtonElement).click()
    await flush()
    ;(root.querySelector(`#file-${idOf('plan.md')}-delete`) as HTMLButtonElement).click()
    await flush()
    const asked = root.querySelector('[data-testid=file-ask]') !== null
    escape()
    await flush()
    const after = { asked: root.querySelector('[data-testid=file-ask]') !== null, view: shown(root), focused: document.activeElement?.id }
    mounted.unmount()
    expect({ asked, after }).toEqual({ asked: true, after: { asked: false, view: 'files', focused: `file-${idOf('plan.md')}-delete` } })
  })

  it('reads the list again as the count of notices that the files may have changed rises, while the view is open and while a file of it is in the reader, and not from the conversation', async () => {
    const { root, mounted, made } = await app()
    const names = () => [...root.querySelectorAll('[data-testid=file-row-name]')].map((name) => name.textContent)
    const notice = async (...files: string[]) => {
      made.world.outputs[''] = { files: files.map((name) => listed(name, 'text/markdown')), before: null }
      made.store.state.outputsNoticed += 1
      await flush()
      return made.world.outputsAsked.length
    }
    const conversation = await notice('plan.md')
    ;(root.querySelector('#open-files') as HTMLButtonElement).click()
    await flush()
    const open = [made.world.outputsAsked.length, await notice('week.md', 'plan.md'), names()]
    ;(root.querySelector(`[data-output="${idOf('plan.md')}"]`) as HTMLAnchorElement).click()
    await flush()
    const reading = [shown(root), await notice('fares.md', 'week.md', 'plan.md')]
    back(root).click()
    await flush()
    const after = [shown(root), names(), document.activeElement === root.querySelector(`[data-output="${idOf('plan.md')}"]`)]
    back(root).click()
    await flush()
    const left = await notice('plan.md')
    mounted.unmount()
    expect({ conversation, open, reading, after, left }).toEqual({
      conversation: 0,
      open: [1, 2, ['week.md', 'plan.md']],
      reading: ['reader', 3],
      after: ['files', ['fares.md', 'week.md', 'plan.md'], true],
      left: 3,
    })
  })
})
