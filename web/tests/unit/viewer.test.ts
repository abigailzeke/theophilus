// The picture viewer, as jsdom sees it, which has no modal dialog of its
// own: a stand-in for the browser's showModal and close counts them. The
// viewer opens for a picture, named by its file's name, isolated, which
// it draws nowhere; closes by its
// control and when the browser closes it, as on Escape, and says so; and
// gives the focus back to what held it, the picture's tile, where the
// browser leaves it on the page. Its zoom is lib/zoom.ts's, and its
// pinch, double tap and look are the drive's, e2e/files.mjs.

import { createApp, h, nextTick, ref } from 'vue'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import PictureViewer from '../../src/components/PictureViewer.vue'
import type { AttachedFile } from '../../src/lib/files'
import { isolated, W } from '../../src/lib/words'
import { attached } from './attached'

const kept = { showModal: HTMLDialogElement.prototype.showModal, close: HTMLDialogElement.prototype.close }
const calls = { opened: 0, closed: 0 }
beforeEach(() => {
  calls.opened = 0
  calls.closed = 0
  HTMLDialogElement.prototype.showModal = function (this: HTMLDialogElement) {
    calls.opened += 1
    this.setAttribute('open', '')
  }
  HTMLDialogElement.prototype.close = function (this: HTMLDialogElement) {
    if (!this.open) return
    calls.closed += 1
    this.removeAttribute('open')
    this.dispatchEvent(new Event('close'))
  }
})
afterEach(() => {
  HTMLDialogElement.prototype.showModal = kept.showModal
  HTMLDialogElement.prototype.close = kept.close
  document.body.innerHTML = ''
})

const HILL: AttachedFile = attached({ id: 'hill', name: 'hill.jpg', media_type: 'image/jpeg', bytes: 180_000, width: 1600, height: 1000, direction: 'sent' })

async function viewer() {
  const file = ref<AttachedFile | null>(null)
  const tile = document.createElement('button')
  const root = document.createElement('div')
  document.body.append(tile, root)
  const app = createApp({ render: () => h(PictureViewer, { file: file.value, onClose: () => (file.value = null) }) })
  app.mount(root)
  await nextTick()
  const dialog = root.querySelector('dialog') as HTMLDialogElement
  return { file, tile, dialog, root, unmount: () => app.unmount() }
}

describe('the picture viewer', () => {
  it('opens for a picture, named by its name, and closes by its control, giving the focus back to its tile', async () => {
    const { file, tile, dialog, root, unmount } = await viewer()
    tile.focus()
    file.value = HILL
    await nextTick()
    const opened = {
      open: dialog.open,
      named: document.getElementById(dialog.getAttribute('aria-labelledby') ?? '')?.querySelector('bdi')?.textContent,
      unseen: document.getElementById(dialog.getAttribute('aria-labelledby') ?? '')?.classList.contains('sr-only'),
      picture: [root.querySelector('[data-testid=viewer-picture]')?.getAttribute('src'), root.querySelector('[data-testid=viewer-picture]')?.getAttribute('alt')],
      control: root.querySelector('[data-testid=viewer-close]')?.getAttribute('aria-label'),
    }
    ;(document.activeElement as HTMLElement | null)?.blur()
    ;(root.querySelector('[data-testid=viewer-close]') as HTMLButtonElement).click()
    await nextTick()
    await nextTick()
    const closed = { open: dialog.open, file: file.value, focus: document.activeElement === tile }
    unmount()
    expect(opened).toEqual({ open: true, named: 'hill.jpg', unseen: true, picture: ['/api/files/hill', isolated('hill.jpg')], control: W.files.close })
    expect(closed).toEqual({ open: false, file: null, focus: true })
    expect(calls).toEqual({ opened: 1, closed: 1 })
  })

  it('says it is closed when the browser closes it, as on Escape', async () => {
    const { file, dialog, unmount } = await viewer()
    file.value = HILL
    await nextTick()
    dialog.close()
    await nextTick()
    const after = file.value
    unmount()
    expect(after).toBeNull()
  })
})
