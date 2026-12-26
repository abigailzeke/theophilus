// The box to type in, on its own: it keeps its place in what is
// written while the focus is elsewhere, and gives it back when it has the
// focus again, as when the permission request's dialog closes. A press on
// the dialog moves the page's selection, after which a browser gives the
// box the focus back with its caret at the start; e2e/modal-edges.mjs
// drives that in Chrome, and here the box's caret is put at the start by
// hand, while the focus is elsewhere. And in its row, the control that opens
// the dashboard: its name, its count, and what a press on it says.

import { createApp, h, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'

vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  const made = fake()
  return { store: made.store, api: made.api }
})

afterEach(() => {
  document.body.innerHTML = ''
})

describe('the box to type in', () => {
  it('gives back its caret, or what was selected, when it has the focus again', async () => {
    const { default: MessageComposer } = await import('../../src/components/MessageComposer.vue')
    const root = document.createElement('div')
    const elsewhere = document.createElement('button')
    document.body.append(root, elsewhere)
    const app = createApp({ render: () => h(MessageComposer, { agent: 'Rowan' }) })
    app.mount(root)
    await nextTick()
    const box = root.querySelector('textarea') as HTMLTextAreaElement
    box.focus()
    box.value = 'and then the trains to Pisa'
    box.dispatchEvent(new Event('input'))
    await nextTick()
    const places: Array<[number, number, string]> = []
    for (const [start, end, direction] of [[9, 9, 'forward'], [4, 8, 'backward']] as const) {
      box.focus()
      box.setSelectionRange(start, end, direction)
      elsewhere.focus()
      box.setSelectionRange(0, 0)
      box.focus()
      places.push([box.selectionStart, box.selectionEnd, box.selectionDirection])
    }
    const text = box.value
    app.unmount()
    expect(text).toBe('and then the trains to Pisa')
    expect(places).toEqual([
      [9, 9, 'forward'],
      [4, 8, 'backward'],
    ])
  })
})

describe('the control that opens the dashboard', () => {
  it('stands after the one that attaches files, says how many things wait, to 99, and is named by how many, whole, or by the dashboard alone where nothing does', async () => {
    const { default: MessageComposer } = await import('../../src/components/MessageComposer.vue')
    const seen = []
    for (const waiting of [0, 3, 128]) {
      const root = document.createElement('div')
      document.body.append(root)
      const app = createApp({ render: () => h(MessageComposer, { agent: 'Rowan', waiting }) })
      app.mount(root)
      await nextTick()
      const controls = [...root.querySelectorAll<HTMLElement>('[data-testid=composer-row] button')]
      const button = root.querySelector<HTMLElement>('#open-dashboard')!
      seen.push([controls.map((control) => control.dataset.testid), button.getAttribute('aria-label'), button.querySelector('[data-slot=count-badge]')?.textContent ?? null, button.title, button.getAttribute('type')])
      app.unmount()
    }
    const ROW = ['composer-attach', 'open-dashboard', 'composer-send']
    expect(seen).toEqual([
      [ROW, 'Dashboard', null, 'Dashboard', 'button'],
      [ROW, 'Dashboard, 3 for you', '3', 'Dashboard', 'button'],
      [ROW, 'Dashboard, 128 for you', '99+', 'Dashboard', 'button'],
    ])
  })

  it('says that it was pressed, once, and leaves the box and what is written as they are', async () => {
    const { default: MessageComposer } = await import('../../src/components/MessageComposer.vue')
    const root = document.createElement('div')
    document.body.append(root)
    const said: string[] = []
    const app = createApp({ render: () => h(MessageComposer, { agent: 'Rowan', waiting: 3, onOpenDashboard: () => said.push('open') }) })
    app.mount(root)
    await nextTick()
    const box = root.querySelector('textarea')!
    box.value = 'and then the trains'
    box.dispatchEvent(new Event('input'))
    await new Promise((resolve) => setTimeout(resolve, 2))
    root.querySelector<HTMLElement>('#open-dashboard')!.click()
    await nextTick()
    const seen = [said, box.value, document.activeElement === box]
    app.unmount()
    expect(seen).toEqual([['open'], 'and then the trains', false])
  })
})
