// The kit's Label, as Direction A draws a field's label: its face, size
// and spacing; grey when what it names is held, and never faded; and a
// caller's class taking the place of the part's own.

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
  it('renders a label for its control, in a field label’s face and size', async () => {
    const found = await label()
    expect({ for: found.htmlFor, control: found.control?.id, words: found.textContent, slot: found.dataset.slot }).toEqual({ for: 'named', control: 'named', words: 'Name', slot: 'label' })
    expect(classes(found)).toEqual(expect.arrayContaining(['font-label', 'text-label', 'tracking-label', 'font-medium']))
    expect(classes(found)).not.toContain('leading-none')
  })

  it('goes grey, never faded, when its field or its control is held', async () => {
    const drawn = classes(await label())
    expect(drawn).toEqual(expect.arrayContaining(['group-data-[disabled=true]:text-muted-foreground', 'peer-disabled:text-muted-foreground']))
    expect(drawn.filter((name) => name.includes('opacity'))).toEqual([])
  })

  it('takes a caller’s class in place of its own of the same kind', async () => {
    const drawn = classes(await label({ class: 'text-base gap-3' }))
    expect(drawn).toEqual(expect.arrayContaining(['text-base', 'gap-3']))
    expect(drawn).not.toContain('text-label')
    expect(drawn).not.toContain('gap-2')
  })
})
