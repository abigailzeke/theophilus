// The box to type in, on its own: it keeps its place in what is
// written while the focus is elsewhere, and gives it back when it has the
// focus again, as when the permission request's dialog closes. A press on
// the dialog moves the page's selection, after which a browser gives the
// box the focus back with its caret at the start; e2e/modal-edges.mjs
// drives that in Chrome, and here the box's caret is put at the start by
// hand, while the focus is elsewhere.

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
