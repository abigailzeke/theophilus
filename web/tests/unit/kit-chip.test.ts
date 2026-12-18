// The kit's Chip and ChipRemove, as jsdom sees them: a pill of its words,
// as the element its caller names, and the control that takes it away,
// named by its caller, with its cross hidden from a screen reader. How they
// look is e2e/kit.mjs's to hold.

import { h } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import { Chip, ChipRemove } from '../../src/components/ui/chip'
import { mount, settle } from './kit-mount'

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
})

describe('the kit’s chip', () => {
  it('is the element its caller names, holding its words and its control, a button named by its caller with its cross hidden', async () => {
    made = await mount(() => h('ul', [h(Chip, { as: 'li' }, () => ['Warning', h(ChipRemove, { 'aria-label': 'Remove Warning' })])]))
    const chip = made.root.querySelector('[data-slot=chip]') as HTMLElement
    const control = chip.querySelector('button') as HTMLButtonElement
    expect({
      tag: chip.tagName,
      words: chip.textContent?.trim(),
      type: control.type,
      name: control.getAttribute('aria-label'),
      variant: control.dataset.variant,
      cross: control.querySelector('svg')?.getAttribute('aria-hidden'),
    }).toEqual({ tag: 'LI', words: 'Warning', type: 'button', name: 'Remove Warning', variant: 'ghost', cross: 'true' })
  })

  it('takes a press on its control to its caller', async () => {
    let taken = 0
    made = await mount(() => h(Chip, null, () => ['Warning', h(ChipRemove, { 'aria-label': 'Remove Warning', onClick: () => (taken += 1) })]))
    ;(made.root.querySelector('button') as HTMLButtonElement).click()
    await settle()
    expect(taken).toBe(1)
  })
})
