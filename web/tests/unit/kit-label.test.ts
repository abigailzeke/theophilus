// The kit's Label, as jsdom sees it: a label for its control, with the
// classes of a field's label, and no held look of its own, since a label's
// held look is its field's. How it looks is e2e/kit.mjs's to hold.

import { h } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import { Label } from '../../src/components/ui/label'
import { classes, mount } from './kit-mount'

let made: Awaited<ReturnType<typeof mount>> | null = null
afterEach(() => {
  made?.unmount()
  made = null
})

async function label(props: Record<string, unknown> = {}) {
  made = await mount(() => [h(Label, { for: 'named', ...props }, () => 'Name'), h('input', { id: 'named' })])
  return made.root.querySelector('label') as HTMLLabelElement
}

describe('the kit’s label', () => {
  it('renders a label for its control, with a field label’s face and size classes', async () => {
    const found = await label()
    expect({ for: found.htmlFor, control: found.control?.id, words: found.textContent, slot: found.dataset.slot }).toEqual({ for: 'named', control: 'named', words: 'Name', slot: 'label' })
    expect(classes(found)).toEqual(expect.arrayContaining(['font-label', 'text-label', 'tracking-label', 'font-medium']))
    expect(classes(found)).not.toContain('leading-none')
  })

  it('carries no held look of its own, and no opacity class: a label’s held look is its field’s', async () => {
    const carried = classes(await label())
    expect(carried.filter((name) => /disabled|opacity/.test(name))).toEqual([])
  })

  it('takes a caller’s class in place of its own of the same kind', async () => {
    const drawn = classes(await label({ class: 'text-base gap-3' }))
    expect(drawn).toEqual(expect.arrayContaining(['text-base', 'gap-3']))
    expect(drawn).not.toContain('text-label')
    expect(drawn).not.toContain('gap-2')
  })
})
